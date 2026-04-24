#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GENERATOR_SCRIPT="$SCRIPT_DIR/generate_commit_message.py"

if command -v python3.11 >/dev/null 2>&1; then
  PYTHON_BIN=python3.11
elif command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN=python3
else
  echo "Error: python3.11/python3 is required but not found in PATH." >&2
  exit 1
fi

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Error: current directory is not a Git repository." >&2
  exit 1
fi

START_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [[ "$START_BRANCH" == "HEAD" ]]; then
  echo "Error: detached HEAD is not supported. Please checkout a branch first." >&2
  exit 1
fi

EXPECTED_BRANCH="${GIT_SMART_COMMIT_EXPECT_BRANCH:-}"
if [[ -n "$EXPECTED_BRANCH" && "$START_BRANCH" != "$EXPECTED_BRANCH" ]]; then
  echo "Error: current branch is [$START_BRANCH], expected [$EXPECTED_BRANCH]." >&2
  exit 1
fi

UPSTREAM_BRANCH=""
if git rev-parse --abbrev-ref --symbolic-full-name "@{u}" >/dev/null 2>&1; then
  UPSTREAM_BRANCH="$(git rev-parse --abbrev-ref --symbolic-full-name "@{u}")"
fi

if [[ -n "$UPSTREAM_BRANCH" ]]; then
  REMOTE_BRANCH_NAME="${UPSTREAM_BRANCH#*/}"
  echo "Current local branch : $START_BRANCH"
  echo "Current remote branch: $UPSTREAM_BRANCH"

  if [[ "$START_BRANCH" != "$REMOTE_BRANCH_NAME" ]]; then
    read -r -p "本地分支[$START_BRANCH]与远程跟踪分支[$UPSTREAM_BRANCH]不一致，是否继续仅本地提交？(y/n) " CONFIRM_BRANCH_DIFF
    if [[ ! "$CONFIRM_BRANCH_DIFF" =~ ^[Yy]$ ]]; then
      echo "Commit canceled by user."
      exit 0
    fi
  fi
else
  echo "Current local branch : $START_BRANCH"
  echo "Current remote branch: (none)"
  read -r -p "未检测到远程跟踪分支，是否继续仅本地提交？(y/n) " CONFIRM_NO_UPSTREAM
  if [[ ! "$CONFIRM_NO_UPSTREAM" =~ ^[Yy]$ ]]; then
    echo "Commit canceled by user."
    exit 0
  fi
fi

if [[ "$#" -eq 0 ]]; then
  TARGETS=(.)
else
  TARGETS=("$@")
fi

EXCLUDE_PATTERNS=(
  ":(glob)**/.idea"
  ":(glob)**/.idea/**"
  ":(glob)**/.vscode"
  ":(glob)**/.vscode/**"
  ":(glob)**/.DS_Store"
  ":(glob)**/*.iml"
)

is_clang_format_target() {
  local file="$1"
  case "$file" in
    *.c|*.cc|*.cpp|*.cxx|*.h|*.hh|*.hpp|*.hxx|*.cu|*.cuh)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

collect_staged_files() {
  local -n out_arr="$1"
  out_arr=()
  while IFS= read -r -d '' file; do
    out_arr+=("$file")
  done < <(git diff --staged --name-only --no-renames -z)
}

find_clang_format() {
  if [[ -n "${CLANG_FORMAT_BIN:-}" ]]; then
    if [[ ! -x "$CLANG_FORMAT_BIN" ]]; then
      echo "Error: CLANG_FORMAT_BIN is set but not executable: $CLANG_FORMAT_BIN" >&2
      return 1
    fi
    printf '%s\n' "$CLANG_FORMAT_BIN"
    return 0
  fi

  if command -v clang-format >/dev/null 2>&1; then
    command -v clang-format
    return 0
  fi

  local pattern candidate
  for pattern in \
    "$HOME/.vscode/extensions/ms-vscode.cpptools-*/LLVM/bin/clang-format" \
    "$HOME/.cursor/extensions/ms-vscode.cpptools-*/LLVM/bin/clang-format" \
    "$HOME/.local/share/JetBrains/Toolbox/apps/clion/plugins/clion-radler/DotFiles/linux-*/clang-format"; do
    for candidate in $pattern; do
      if [[ -x "$candidate" ]]; then
        printf '%s\n' "$candidate"
        return 0
      fi
    done
  done

  return 1
}

slugify() {
  local value="$1"
  value="${value//\\/\/}"
  value="$(printf '%s' "$value" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9._-]+/-/g; s/^-+//; s/-+$//; s/-+/-/g')"
  printf '%s\n' "${value:-core}"
}

infer_group_key() {
  local file="$1"
  local path="${file#./}"
  local lower
  lower="$(printf '%s' "$path" | tr '[:upper:]' '[:lower:]')"
  local base="${path##*/}"
  local base_lower
  base_lower="$(printf '%s' "$base" | tr '[:upper:]' '[:lower:]')"
  local stem="${base%.*}"
  local p1="" p2="" p3=""
  IFS='/' read -r p1 p2 p3 _ <<< "$path"

  case "$lower" in
    docs/*|doc/*|readme*|changelog*|*.md|*.rst|*.adoc|*.txt)
      echo "docs"
      return
      ;;
    scripts/*|script/*|tools/*|tooling/*)
      echo "scripts"
      return
      ;;
    tests/*|test/*|spec/*|specs/*|__tests__/*|*.test.*|*.spec.*)
      if [[ -n "$p2" && "$p2" != "$base" ]]; then
        echo "test-$(slugify "$p2")"
      else
        echo "test-$(slugify "$stem")"
      fi
      return
      ;;
  esac

  case "$base_lower" in
    cmakelists.txt|makefile|package.json|package-lock.json|pnpm-lock.yaml|yarn.lock|cargo.toml|cargo.lock|go.mod|go.sum|pyproject.toml|requirements.txt|dockerfile|docker-compose*.yml|vite.config.*|webpack.config.*|tsconfig*.json|eslint.config.*|prettier.config.*)
      echo "build-config"
      return
      ;;
  esac

  case "$p1" in
    src|app|apps)
      case "${p2:-}" in
        main|renderer|preload|shared|common|server|client|ui|api)
          if [[ -n "${p3:-}" ]]; then
            echo "$(slugify "$p2-$p3")"
          else
            echo "$(slugify "$p2")"
          fi
          ;;
        "")
          echo "src"
          ;;
        *)
          echo "$(slugify "src-$p2")"
          ;;
      esac
      ;;
    packages|libs|modules|crates)
      if [[ -n "${p2:-}" ]]; then
        echo "$(slugify "$p1-$p2")"
      else
        echo "$(slugify "$p1")"
      fi
      ;;
    *)
      if [[ -n "${p1:-}" && "$p1" != "$base" ]]; then
        echo "$(slugify "$p1")"
      else
        echo "$(slugify "$stem")"
      fi
      ;;
  esac
}

write_default_plan() {
  local plan_file="$1"
  {
    echo "# 每行格式：功能分组<TAB>文件路径"
    echo "# 修改分组名即可把多个文件合并到同一个功能提交；不要删除文件路径。"
    echo "# 示例：renderer-login<TAB>src/renderer/login.tsx"
    for file in "${STAGED_FILES[@]}"; do
      printf '%s\t%s\n' "$(infer_group_key "$file")" "$file"
    done
  } > "$plan_file"
}

declare -a GROUP_ORDER=()
declare -A GROUP_FILES=()

parse_plan() {
  local plan_file="$1"
  GROUP_ORDER=()
  GROUP_FILES=()
  declare -A seen_files=()
  declare -A valid_files=()
  local file
  for file in "${STAGED_FILES[@]}"; do
    valid_files["$file"]=1
  done

  local line group path
  while IFS= read -r line || [[ -n "$line" ]]; do
    [[ -z "$line" || "$line" =~ ^[[:space:]]*# ]] && continue
    if [[ "$line" != *$'\t'* ]]; then
      echo "Error: invalid plan line, expected TAB separator: $line" >&2
      return 1
    fi

    group="${line%%$'\t'*}"
    path="${line#*$'\t'}"
    group="$(slugify "$group")"

    if [[ -z "${valid_files[$path]+x}" ]]; then
      echo "Error: plan references a file outside staged targets: $path" >&2
      return 1
    fi
    if [[ -n "${seen_files[$path]+x}" ]]; then
      echo "Error: plan references a file more than once: $path" >&2
      return 1
    fi
    seen_files["$path"]=1

    if [[ -z "${GROUP_FILES[$group]+x}" ]]; then
      GROUP_ORDER+=("$group")
      GROUP_FILES["$group"]=""
    fi
    GROUP_FILES["$group"]+="$path"$'\n'
  done < "$plan_file"

  for file in "${STAGED_FILES[@]}"; do
    if [[ -z "${seen_files[$file]+x}" ]]; then
      echo "Error: plan is missing staged file: $file" >&2
      return 1
    fi
  done
}

print_plan() {
  local group files count
  echo "========================================="
  echo "将按功能分组提交（共 ${#GROUP_ORDER[@]} 组）："
  echo "========================================="
  for group in "${GROUP_ORDER[@]}"; do
    files="${GROUP_FILES[$group]}"
    count="$(printf '%s' "$files" | sed '/^$/d' | wc -l | tr -d ' ')"
    echo "[$group] $count file(s)"
    while IFS= read -r file; do
      [[ -z "$file" ]] && continue
      echo "  - $file"
    done <<< "$files"
  done
  echo "========================================="
}

edit_plan() {
  local plan_file="$1"
  local editor="${EDITOR:-vi}"
  "$editor" "$plan_file"
}

commit_message_file() {
  local message="$1"
  local msg_file
  msg_file="$(mktemp -t git-smart-commit-message.XXXXXX)"
  printf '%s\n' "$message" > "$msg_file"
  printf '%s\n' "$msg_file"
}

stage_group_files() {
  local -n files_ref="$1"
  git reset -q
  git add -A -- "${files_ref[@]}"
  git restore --staged -- "${EXCLUDE_PATTERNS[@]}" 2>/dev/null || true
}

git add -A -- "${TARGETS[@]}"
git restore --staged -- "${EXCLUDE_PATTERNS[@]}" 2>/dev/null || true

declare -a STAGED_FILES=()
collect_staged_files STAGED_FILES

if [[ "${#STAGED_FILES[@]}" -eq 0 ]]; then
  echo "No staged changes to commit after applying exclusions."
  exit 0
fi

declare -a FORMAT_FILES=()
for file in "${STAGED_FILES[@]}"; do
  if is_clang_format_target "$file" && [[ -f "$file" ]]; then
    FORMAT_FILES+=("$file")
  fi
done

if [[ "${#FORMAT_FILES[@]}" -gt 0 ]]; then
  if ! CLANG_FORMAT_CMD="$(find_clang_format)"; then
    echo "Error: clang-format not found, but C/C++ files need formatting. Install it or set CLANG_FORMAT_BIN=/path/to/clang-format." >&2
    exit 1
  fi

  echo "Using clang-format: $CLANG_FORMAT_CMD"
  for file in "${FORMAT_FILES[@]}"; do
    "$CLANG_FORMAT_CMD" -i -- "$file"
    git add -- "$file"
  done
  echo "clang-format completed for ${#FORMAT_FILES[@]} file(s)."
  collect_staged_files STAGED_FILES
fi

PLAN_FILE="${GIT_SMART_COMMIT_PLAN_FILE:-}"
REMOVE_PLAN_FILE=0
if [[ -z "$PLAN_FILE" ]]; then
  PLAN_FILE="$(mktemp -t git-smart-commit-plan.XXXXXX)"
  REMOVE_PLAN_FILE=1
  write_default_plan "$PLAN_FILE"
elif [[ ! -f "$PLAN_FILE" ]]; then
  echo "Error: GIT_SMART_COMMIT_PLAN_FILE does not exist: $PLAN_FILE" >&2
  exit 1
fi

while true; do
  if ! parse_plan "$PLAN_FILE"; then
    read -r -p "功能分组计划无效，是否编辑后重试？(e=编辑, q=退出) " CONFIRM_INVALID_PLAN
    case "$CONFIRM_INVALID_PLAN" in
      [Ee]*)
        edit_plan "$PLAN_FILE"
        continue
        ;;
      *)
        echo "Commit canceled by user. Plan file: $PLAN_FILE"
        exit 0
        ;;
    esac
  fi

  print_plan
  read -r -p "确认功能分组？(y=继续, e=编辑分组, q=退出) " CONFIRM_PLAN
  case "$CONFIRM_PLAN" in
    [Yy]*)
      break
      ;;
    [Ee]*)
      edit_plan "$PLAN_FILE"
      ;;
    *)
      echo "Commit canceled by user. Plan file: $PLAN_FILE"
      exit 0
      ;;
  esac
done

if [[ "$REMOVE_PLAN_FILE" -eq 1 ]]; then
  rm -f "$PLAN_FILE"
fi

git reset -q

committed_count=0
skipped_count=0

for group in "${GROUP_ORDER[@]}"; do
  mapfile -t GROUP_FILE_ARRAY < <(printf '%s' "${GROUP_FILES[$group]}" | sed '/^$/d')
  if [[ "${#GROUP_FILE_ARRAY[@]}" -eq 0 ]]; then
    continue
  fi

  stage_group_files GROUP_FILE_ARRAY

  if [[ -z "$(git diff --staged --name-only -- "${GROUP_FILE_ARRAY[@]}")" ]]; then
    echo "Skipping group with no stageable changes: $group"
    skipped_count=$((skipped_count + 1))
    continue
  fi

  GROUP_DIFF="$(git diff --staged -- "${GROUP_FILE_ARRAY[@]}")"
  if [[ -z "$GROUP_DIFF" ]]; then
    GROUP_DIFF="$(git diff --staged --binary -- "${GROUP_FILE_ARRAY[@]}")"
  fi

  if [[ -z "$GROUP_DIFF" ]]; then
    echo "Skipping group with empty diff payload: $group"
    git reset -q
    skipped_count=$((skipped_count + 1))
    continue
  fi

  export GIT_SMART_COMMIT_GROUP_NAME="$group"
  export GIT_SMART_COMMIT_FILE_LIST
  GIT_SMART_COMMIT_FILE_LIST="$(printf '%s\n' "${GROUP_FILE_ARRAY[@]}")"
  COMMIT_MSG="$(printf '%s' "$GROUP_DIFF" | "$PYTHON_BIN" "$GENERATOR_SCRIPT")"
  unset GIT_SMART_COMMIT_GROUP_NAME
  unset GIT_SMART_COMMIT_FILE_LIST

  echo "========================================="
  echo "🤖 功能分组: $group"
  echo "文件列表:"
  for file in "${GROUP_FILE_ARRAY[@]}"; do
    echo "  - $file"
  done
  echo "生成的 Commit Message（中文，标准化模板）:"
  echo "-----------------------------------------"
  echo "$COMMIT_MSG"
  echo "========================================="

  while true; do
    read -r -p "提交该功能分组？(y=提交, e=编辑信息, n=跳过, q=结束) " CONFIRM_GROUP_COMMIT
    case "$CONFIRM_GROUP_COMMIT" in
      [Yy]*)
        if [[ -z "${COMMIT_MSG//[[:space:]]/}" ]]; then
          echo "Commit message is empty; please edit it before committing."
          continue
        fi

        CURRENT_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
        if [[ "$CURRENT_BRANCH" != "$START_BRANCH" ]]; then
          echo "Error: branch changed unexpectedly from [$START_BRANCH] to [$CURRENT_BRANCH]. Abort." >&2
          exit 1
        fi

        MSG_FILE="$(commit_message_file "$COMMIT_MSG")"
        git commit -F "$MSG_FILE"
        rm -f "$MSG_FILE"
        echo "✅ 已提交功能分组: $group"
        committed_count=$((committed_count + 1))
        break
        ;;
      [Ee]*)
        MSG_FILE="$(commit_message_file "$COMMIT_MSG")"
        edit_plan "$MSG_FILE"
        COMMIT_MSG="$(cat "$MSG_FILE")"
        rm -f "$MSG_FILE"
        if [[ -z "${COMMIT_MSG//[[:space:]]/}" ]]; then
          echo "Commit message is empty after editing; please edit again or skip."
        else
          echo "-----------------------------------------"
          echo "$COMMIT_MSG"
          echo "-----------------------------------------"
        fi
        ;;
      [Qq]*)
        git reset -q
        echo "Stop committing by user request."
        echo "Committed groups: $committed_count"
        echo "Skipped groups: $skipped_count"
        exit 0
        ;;
      *)
        git reset -q
        echo "Skipped group: $group"
        skipped_count=$((skipped_count + 1))
        break
        ;;
    esac
  done
done

git reset -q

echo "Committed groups: $committed_count"
echo "Skipped groups: $skipped_count"

if [[ "$committed_count" -eq 0 ]]; then
  echo "No commits created. Skipping push."
  exit 0
fi

read -r -p "是否推送到远端？(y/n) " CONFIRM_PUSH
if [[ ! "$CONFIRM_PUSH" =~ ^[Yy]$ ]]; then
  echo "Skipping push."
  exit 0
fi

if [[ -n "$UPSTREAM_BRANCH" ]]; then
  git push
else
  git push -u origin "$START_BRANCH"
fi

echo "✅ Push 完成（分支: $START_BRANCH）。"
