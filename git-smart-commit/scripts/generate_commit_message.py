#!/usr/bin/env python3
import os
import re
import sys
from pathlib import PurePosixPath
from typing import List, Optional, Tuple


def uniq_keep_order(items: List[str]) -> List[str]:
    seen = set()
    out: List[str] = []
    for item in items:
        key = item.strip()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(key)
    return out


def shorten(text: str, limit: int = 34) -> str:
    clean = re.sub(r"\s+", " ", text).strip(" ，。；;:")
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def summarize_ini_keys(keys: List[str], limit: int = 3) -> str:
    if not keys:
        return ""
    if len(keys) <= limit:
        return ", ".join(keys)
    return f"{', '.join(keys[:limit])} 等{len(keys)}项"


def infer_scope(file_path: str) -> str:
    if not file_path:
        return "core"

    path = PurePosixPath(file_path)
    parts = [p for p in path.parts if p not in (".", "")]
    if not parts:
        return "core"

    raw_scope = parts[0] if len(parts) > 1 else (path.stem or "core")
    normalized = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_scope).strip("-").lower()
    return normalized or "core"


def normalize_scope(raw_scope: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw_scope).strip("-").lower()
    return normalized or "core"


def infer_scope_from_context(group_name: str, file_path: str, files: List[str]) -> str:
    if group_name:
        return normalize_scope(group_name)
    if len(files) == 1:
        return infer_scope(files[0])
    if files:
        first_parts = [PurePosixPath(path).parts[0] for path in files if PurePosixPath(path).parts]
        first_parts = uniq_keep_order(first_parts)
        if len(first_parts) == 1:
            return normalize_scope(first_parts[0])
    return infer_scope(file_path)


def infer_change_kind(diff_content: str) -> str:
    if "new file mode" in diff_content:
        return "new"
    if "deleted file mode" in diff_content or "delete mode" in diff_content:
        return "delete"
    if "rename from" in diff_content and "rename to" in diff_content:
        return "rename"
    return "modify"


def diff_stats(diff_content: str) -> Tuple[int, int]:
    added = 0
    deleted = 0
    for line in diff_content.splitlines():
        if line.startswith(("+++", "---")):
            continue
        if line.startswith("+"):
            added += 1
        elif line.startswith("-"):
            deleted += 1
    return added, deleted


def is_build_file(file_path: str) -> bool:
    lower = file_path.lower()
    base = os.path.basename(lower)
    build_bases = {
        "cmakelists.txt",
        "makefile",
        "dockerfile",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "cargo.toml",
        "cargo.lock",
        "go.mod",
        "go.sum",
        "pyproject.toml",
        "requirements.txt",
    }
    return base in build_bases or lower.endswith((".cmake", ".config.js", ".config.ts"))


def is_docs_file(file_path: str) -> bool:
    lower = file_path.lower()
    base = os.path.basename(lower)
    return lower.startswith(("docs/", "doc/")) or base.startswith(("readme", "changelog")) or lower.endswith(
        (".md", ".rst", ".txt", ".adoc")
    )


def is_test_file(file_path: str) -> bool:
    lower = file_path.lower()
    return (
        "/test" in lower
        or lower.startswith(("test", "tests/", "spec/", "specs/"))
        or "/__tests__/" in lower
        or lower.endswith(("_test.cpp", "_test.c", ".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx"))
    )


def is_source_like(file_path: str) -> bool:
    lower = file_path.lower()
    return lower.endswith((".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx"))


def is_model_file(file_path: str) -> bool:
    return file_path.lower().endswith(".rknn")


def is_reports_file(file_path: str) -> bool:
    lower = file_path.lower()
    return lower.startswith("reports/") or "/reports/" in lower


def parse_file_list(value: str) -> List[str]:
    return uniq_keep_order(value.splitlines())


def extract_paths_from_diff(diff_content: str) -> List[str]:
    paths: List[str] = []
    for line in diff_content.splitlines():
        if not line.startswith("diff --git "):
            continue
        parts = line.split()
        if len(parts) >= 4:
            raw = parts[3]
            if raw.startswith("b/"):
                raw = raw[2:]
            paths.append(raw)
    return uniq_keep_order(paths)


def display_group_name(group_name: str) -> str:
    return group_name.replace("_", "-").strip("-") or "core"


def detect_group_change_points(group_name: str, files: List[str], diff_content: str) -> List[str]:
    points: List[str] = []
    group_display = display_group_name(group_name)

    if len(files) > 1:
        points.append(f"按功能聚合 {group_display} 相关的 {len(files)} 个文件改动")

    if files and all(is_docs_file(path) for path in files):
        points.append("同步更新文档内容，保持说明与实现一致")
    elif files and all(is_test_file(path) for path in files):
        points.append("补充或调整测试用例，覆盖关联功能路径")
    elif files and all(is_build_file(path) for path in files):
        points.append("调整构建与依赖配置，保持工程入口一致")

    fix_keywords = ("fix", "bug", "error", "crash", "segfault", "leak", "fail", "invalid", "异常")
    if re.search(r"\b(" + "|".join(fix_keywords) + r")\b", diff_content, re.IGNORECASE):
        points.append("修复异常路径或失败场景，提升运行稳定性")

    return uniq_keep_order(points)[:3]


def extract_functions(diff_content: str) -> Tuple[List[str], List[str]]:
    added: List[str] = []
    removed: List[str] = []
    func_pattern = re.compile(
        r"^[+-]\s*(?:static\s+)?(?:inline\s+)?(?:[\w:<>~*&\s]+?)\s+([A-Za-z_][\w:]*)\s*\([^;]*\)\s*(?:\{|$)"
    )
    control_keywords = {"if", "for", "while", "switch", "return", "catch", "sizeof", "alignof"}

    for raw in diff_content.splitlines():
        if raw.startswith(("+++", "---")):
            continue
        if not raw.startswith(("+", "-")):
            continue

        match = func_pattern.match(raw)
        if not match:
            continue

        name = match.group(1).split("::")[-1]
        if name in control_keywords:
            continue

        if raw.startswith("+"):
            added.append(name)
        else:
            removed.append(name)

    return uniq_keep_order(added), uniq_keep_order(removed)


def extract_includes(diff_content: str) -> Tuple[List[str], List[str]]:
    add_inc: List[str] = []
    rm_inc: List[str] = []
    inc_re = re.compile(r'^[+-]\s*#include\s+[<"]([^">]+)[">]')

    for raw in diff_content.splitlines():
        if raw.startswith(("+++", "---")):
            continue
        match = inc_re.match(raw)
        if not match:
            continue

        header = match.group(1)
        if raw.startswith("+"):
            add_inc.append(header)
        else:
            rm_inc.append(header)

    return uniq_keep_order(add_inc), uniq_keep_order(rm_inc)


def extract_type_names(diff_content: str) -> List[str]:
    names: List[str] = []
    for raw in diff_content.splitlines():
        if raw.startswith(("+++", "---")) or not raw.startswith("+"):
            continue
        match = re.match(r"^\+\s*(?:class|struct|enum(?:\s+class)?)\s+([A-Za-z_][\w]*)", raw)
        if match:
            names.append(match.group(1))
    return uniq_keep_order(names)


def extract_ini_keys(diff_content: str) -> List[str]:
    keys: List[str] = []
    key_re = re.compile(r"^[+-]\s*([A-Za-z_][A-Za-z0-9_\-.]*)\s*=")
    for raw in diff_content.splitlines():
        if raw.startswith(("+++", "---")):
            continue
        match = key_re.match(raw)
        if match:
            keys.append(match.group(1))
    return uniq_keep_order(keys)


def detect_change_points(file_path: str, diff_content: str) -> List[str]:
    points: List[str] = []
    lower = file_path.lower()
    base = os.path.basename(lower)
    kind = infer_change_kind(diff_content)

    if kind == "new":
        if is_model_file(file_path):
            points.append("补充 RKNN 模型资产，完善设备侧推理输入")
        elif is_reports_file(file_path):
            points.append("补充实验结果产物，完善回归与性能复盘数据")
        else:
            points.append("新增文件并纳入现有工程结构")
    elif kind == "delete":
        points.append("移除旧实现并清理对应入口")

    if is_build_file(file_path):
        if "add_library(" in diff_content or "add_executable(" in diff_content:
            points.append("调整构建目标，明确可执行文件与库的边界")
        if "target_link_libraries(" in diff_content:
            points.append("梳理链接依赖，避免运行时缺失库")
        if "target_include_directories(" in diff_content or "target_compile_options(" in diff_content:
            points.append("统一 target 级头文件与编译选项配置")

    if base == "run.sh":
        if "functional" in diff_content and "bench" in diff_content:
            points.append("统一功能测试与性能压测入口参数")
        if "print_usage" in diff_content or "run_selected_test" in diff_content:
            points.append("重构脚本入口，降低测试命令使用门槛")

    if is_test_file(file_path):
        if "std::thread" in diff_content or "workers" in diff_content:
            points.append("引入并发执行逻辑，补充吞吐统计")
        if "warmup" in diff_content and "loops" in diff_content:
            points.append("补充 warmup/loops 配置，稳定压测结果")
        if "run_functional" in diff_content or "run_bench" in diff_content:
            points.append("拆分功能与压测路径，便于定位回归问题")
        if "reverse_" in diff_content:
            points.append("接入逆行检测相关测试配置与校验流程")

    if "OPENCV_IO_ENABLE_GDAL" in diff_content:
        points.append("关闭 GDAL 读取路径，规避退出阶段崩溃")
    if "YOLOV8_FORCE_EXIT" in diff_content or "std::_Exit(" in diff_content:
        points.append("增加快速退出分支，降低析构期异常风险")

    if is_source_like(file_path):
        add_funcs, rm_funcs = extract_functions(diff_content)
        if add_funcs:
            names = ", ".join(add_funcs[:3])
            points.append(f"实现或重写 {names} 等函数逻辑")
        elif rm_funcs:
            names = ", ".join(rm_funcs[:3])
            points.append(f"移除 {names} 等旧函数实现")

        type_names = extract_type_names(diff_content)
        if type_names:
            points.append(f"新增或调整 {', '.join(type_names[:3])} 等类型定义")

        add_inc, rm_inc = extract_includes(diff_content)
        if add_inc and rm_inc:
            points.append("同步清理并补齐头文件依赖")
        elif add_inc:
            points.append("补充必要头文件依赖，保证编译通过")
        elif rm_inc:
            points.append("移除冗余头文件依赖")

    ini_keys = extract_ini_keys(diff_content)
    if ini_keys:
        key_summary = summarize_ini_keys(ini_keys)
        points.append(f"补充并校准配置项：{key_summary}")

    if not points:
        points.append("调整实现细节并保持既有行为兼容")

    return uniq_keep_order(points)[:3]


def infer_type(file_path: str, diff_content: str, files: Optional[List[str]] = None) -> str:
    files = files or ([file_path] if file_path else [])
    if files:
        if all(os.path.basename(path.lower()) == ".clang-format" for path in files):
            return "style"
        if all(is_build_file(path) for path in files):
            return "build"
        if all(is_docs_file(path) for path in files):
            return "docs"
        if all(is_test_file(path) for path in files):
            return "test"

    lower_path = file_path.lower()
    base = os.path.basename(lower_path)

    if base == ".clang-format":
        return "style"
    if is_build_file(file_path):
        return "build"
    if is_docs_file(file_path):
        return "docs"
    if is_test_file(file_path):
        return "test"

    kind = infer_change_kind(diff_content)
    if kind == "new":
        return "feat"
    if kind == "delete":
        return "chore"

    fix_keywords = ("fix", "bug", "error", "crash", "segfault", "leak", "fail", "invalid", "异常")
    if re.search(r"\b(" + "|".join(fix_keywords) + r")\b", diff_content, re.IGNORECASE):
        return "fix"

    added, deleted = diff_stats(diff_content)
    if added and deleted:
        return "refactor"
    if added and not deleted:
        return "feat"
    return "chore"


def infer_reason(file_path: str, diff_content: str, ctype: str, files: Optional[List[str]] = None) -> str:
    files = files or ([file_path] if file_path else [])

    if files and all(is_model_file(path) for path in files):
        return "支持 RK3588 部署与推理验证"
    if files and all(is_reports_file(path) for path in files):
        return "沉淀实验结果，便于复盘与横向对比"
    if ctype == "fix":
        return "提升运行稳定性并减少边界场景故障"
    if ctype == "test" or (files and all(is_test_file(path) for path in files)):
        return "提升测试可观测性，便于回归验证"
    if ctype == "build" or (files and all(is_build_file(path) for path in files)):
        return "统一构建行为，降低集成与部署风险"
    if ctype == "docs":
        return "完善文档交付质量，降低协作沟通成本"
    if infer_change_kind(diff_content) == "new":
        return "补齐交付要素，提升工程完整性"
    if ctype == "refactor":
        return "减少重复实现，提升后续维护效率"
    return "明确实现职责并提升代码可读性"


def infer_subject(file_path: str, diff_content: str, ctype: str, points: List[str]) -> str:
    target = os.path.basename(file_path) if file_path else "代码"
    lower = file_path.lower()
    kind = infer_change_kind(diff_content)
    path = PurePosixPath(file_path) if file_path else PurePosixPath("")

    if is_model_file(file_path):
        model_name = path.stem or target
        if kind == "new":
            return f"新增 {model_name} RKNN 模型"
        return f"更新 {model_name} RKNN 模型"

    if is_reports_file(file_path) and kind == "new":
        parent = path.parent.name
        if target == "summary.csv":
            return "新增 reverse bench 汇总报告"
        if target == "metrics.csv" and parent:
            return f"新增 {parent} 指标明细"
        if target == "run.log" and parent:
            return f"新增 {parent} 运行日志"
        if target in {"system_pre.txt", "system_post.txt"} and parent:
            return f"新增 {parent} 环境快照"

    if kind == "new":
        return f"新增 {target}"
    if kind == "delete":
        return f"移除 {target}"
    if kind == "rename":
        return f"重命名 {target}"

    if points:
        first = points[0]
        if "：" in first:
            first = first.split("：", 1)[0]
        first = shorten(first, 32)
        if first:
            return first

    if ctype == "fix":
        return f"修复 {target} 关键行为"
    if ctype == "refactor":
        return f"重构 {target} 实现"
    return f"更新 {target} 实现"


def infer_group_subject(group_name: str, files: List[str], diff_content: str, ctype: str, points: List[str]) -> str:
    target = display_group_name(group_name)
    if target == "core" and files:
        target = infer_scope_from_context("", files[0], files)

    for point in points:
        first = point
        if "：" in first:
            first = first.split("：", 1)[0]
        first = re.sub(r"相关的 \d+ 个文件改动", "相关改动", first)
        first = shorten(first, 32)
        if first and not first.startswith("按功能聚合"):
            return first

    kind = infer_change_kind(diff_content)
    if ctype == "docs":
        return f"更新 {target} 文档"
    if ctype == "test":
        return f"完善 {target} 测试"
    if ctype == "build":
        return f"调整 {target} 构建配置"
    if ctype == "fix":
        return f"修复 {target} 相关功能"
    if ctype == "refactor":
        return f"重构 {target} 实现"
    if kind == "new":
        return f"新增 {target} 功能"
    if kind == "delete":
        return f"移除 {target} 旧实现"
    return f"更新 {target} 功能"


def format_standard_body(points: List[str], reason: str) -> str:
    def to_sentence(text: str, limit: int = 80) -> str:
        clean = shorten(text, limit).strip(" ，。；;:")
        return f"{clean}。"

    lines: List[str] = []
    if points:
        lines.append(f"- {to_sentence(points[0])}")
    if len(points) > 1:
        lines.append(f"- {to_sentence('；'.join(points[1:]))}")
    lines.append(f"- {to_sentence(reason)}")
    return "\n".join(lines)


def local_fallback_message(diff_content: str, file_path: str, group_name: str, files: List[str]) -> str:
    files = files or ([file_path] if file_path else extract_paths_from_diff(diff_content))
    effective_file = file_path or (files[0] if files else "")

    if len(files) > 1 or group_name:
        group_points = detect_group_change_points(group_name, files, diff_content)
        file_points = detect_change_points(effective_file, diff_content) if effective_file else []
        points = uniq_keep_order(group_points + file_points)[:3]
        ctype = infer_type(effective_file, diff_content, files)
        scope = infer_scope_from_context(group_name, effective_file, files)
        subject = infer_group_subject(group_name or scope, files, diff_content, ctype, points)
        reason = infer_reason(effective_file, diff_content, ctype, files)
    else:
        points = detect_change_points(effective_file, diff_content)
        ctype = infer_type(effective_file, diff_content, files)
        scope = infer_scope_from_context(group_name, effective_file, files)
        subject = infer_subject(effective_file, diff_content, ctype, points)
        reason = infer_reason(effective_file, diff_content, ctype, files)

    header = f"{ctype}({scope}): {subject}"
    body = format_standard_body(points, reason)
    return f"{header}\n\n{body}"


def normalize_commit_labels(message: str) -> str:
    # 强制替换不允许的栏目标题，避免出现“做了什么”。
    return message.replace("做了什么", "概览")


def openai_message(diff_content: str, file_path: str, group_name: str, files: List[str]) -> Tuple[Optional[str], Optional[str]]:
    if os.getenv("GIT_SMART_COMMIT_USE_OPENAI", "0") != "1":
        return None, "未启用 OpenAI 生成（设置 GIT_SMART_COMMIT_USE_OPENAI=1 可启用）。"

    if not os.getenv("OPENAI_API_KEY"):
        return None, "OPENAI_API_KEY 未设置，使用本地规则生成提交信息。"

    try:
        from openai import OpenAI
    except Exception as exc:
        return None, f"无法导入 openai 包（{exc}），使用本地规则生成提交信息。"

    file_list = "\n".join(f"- {path}" for path in files) or "- (unknown)"
    prompt = f"""
As an expert in Git commits, generate a Conventional Commit message from this functional change group diff.

Hard requirements:
1) Output language: Simplified Chinese.
2) Header format: <type>(<scope>): <description>.
3) Body style in Chinese (1-3 short bullet lines):
   - concise technical summary and impact
   - professional tone, no口语化标签
   - If a section label is needed, use “概览” only; DO NOT use “做了什么/补充/目的”
4) Do not include file path, line counts, +/-, or git statistics.
5) Only output final commit message text.

Functional group: {group_name or "core"}
Files in this group:
{file_list}
Diff:\n```diff\n{diff_content}\n```
"""

    try:
        client = OpenAI()
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[
                {"role": "system", "content": "你是资深工程团队的代码审阅者，擅长生成专业、简洁的 Conventional Commit。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=260,
            temperature=0.2,
        )
        commit_message = (response.choices[0].message.content or "").strip()
        if not commit_message:
            return None, "模型返回空内容，使用本地规则生成提交信息。"
        return normalize_commit_labels(commit_message), None
    except Exception as exc:
        return None, f"调用 OpenAI 失败（{exc}），使用本地规则生成提交信息。"


def main() -> int:
    diff_content = sys.stdin.read().strip()
    if not diff_content:
        print("Error: empty diff input.", file=sys.stderr)
        return 1

    file_path = os.getenv("GIT_SMART_COMMIT_FILE_PATH", "").strip()
    group_name = os.getenv("GIT_SMART_COMMIT_GROUP_NAME", "").strip()
    files = parse_file_list(os.getenv("GIT_SMART_COMMIT_FILE_LIST", ""))
    if not files and file_path:
        files = [file_path]
    if not files:
        files = extract_paths_from_diff(diff_content)

    commit_message, warn = openai_message(diff_content, file_path, group_name, files)
    if commit_message:
        print(normalize_commit_labels(commit_message))
        return 0

    if warn:
        print(f"[git-smart-commit] {warn}", file=sys.stderr)

    print(normalize_commit_labels(local_fallback_message(diff_content, file_path, group_name, files)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
