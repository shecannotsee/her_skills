---
name: git-smart-commit
description: 在目标仓库执行安全的功能分组提交：先按变更意图、目录边界和运行链路形成一个或多个功能提交，再逐组生成中文 Conventional Commit 并确认提交；适用于“按功能提交”“拆分提交”“规范提交信息”“本地提交后可选 push”等场景，不默认单次提交，也不默认逐文件提交。
---

# Git Smart Commit

该技能用于把一批改动拆成**一个或多个功能完整的 commit**，并为每组生成标准化中文提交信息。

## 默认策略

- 以**功能/变更意图**为最小提交单位。
- 既不把所有改动强行合成一次提交，也不把每个文件强行拆成单独提交。
- 同一功能涉及多个文件时合并为同一组；不同功能即使在同一文件中也应提示人工确认拆分方式。

## 行为要点

1. 保持当前分支，不执行 `git checkout`。
2. 显示本地分支与上游分支；分支名不一致时先确认。
3. 先按目标路径暂存，再排除默认噪音（`.idea/.vscode/.DS_Store/*.iml`）。
4. 仅当暂存中存在 C/C++ 文件时执行 `clang-format` 并回暂存。
5. 生成可编辑的功能分组计划，确认后逐功能分组提交。
6. 每个分组单独生成 commit message，并确认提交/编辑/跳过/停止。
7. 提交结束后再询问是否 push。

## 分组规则

优先按以下顺序判断是否应拆成不同 commit：

1. 不同用户可感知功能。
2. 不同运行链路：主进程 / 渲染层 / 文档 / 脚本。
3. 不同风险级别：行为修复、重构、样式调整不要混在一起。
4. 是否能在回滚时保持语义完整。

禁止：

- 把多个独立功能打包成一次提交。
- 把同一功能链路拆成没有独立价值的逐文件提交。
- 仅因“都改了同一个文件”就强行合并提交。
- 把纯文档、生成物、工作区产物混入功能提交。

## 提交信息模板

默认使用本地规则生成（可预测、稳定）：

```text
<type>(<scope>): <description>

- <技术变更摘要>
- <影响或结果>
- <工程价值/风险控制>
```

说明：
- 默认不调用 OpenAI；若需启用，设置 `GIT_SMART_COMMIT_USE_OPENAI=1` 且配置 `OPENAI_API_KEY`。
- 即使启用 OpenAI，也要求输出上述结构。
- 若使用栏目标题，统一使用“概览”，禁止出现“做了什么/补充/目的”等口语化标签。
- 提交信息不包含文件路径、行数统计或 diff 统计。

## 使用方式

在仓库根目录执行：

```bash
bash /home/shecannotsee/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

只提交指定路径：

```bash
bash /home/shecannotsee/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh src test CMakeLists.txt
```

可选分支保护：

```bash
GIT_SMART_COMMIT_EXPECT_BRANCH=develop \
bash /home/shecannotsee/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

复用或预先编写分组计划：

```bash
GIT_SMART_COMMIT_PLAN_FILE=/tmp/commit-plan.tsv \
bash /home/shecannotsee/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

计划文件格式为每行 `功能分组<TAB>文件路径`。相同功能分组会进入同一个 commit。

## 依赖

- `git`
- `python3.11` 或 `python3`
- `clang-format`（仅当提交 C/C++ 文件时需要，或设置 `CLANG_FORMAT_BIN=/path/to/clang-format`）

## 资源

- `scripts/run_smart_commit.sh`：功能分组提交主流程
- `scripts/generate_commit_message.py`：提交信息生成器
- `references/conventional_commits_spec.md`：规范参考
