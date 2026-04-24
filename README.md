# Her Skills

这个仓库用于保存可复用的 Codex skills。当前包含：

- `git-smart-commit`：按功能分组提交 Git 改动，并生成中文 Conventional Commit 信息。

## 安装到 Codex

将仓库中的 skill 目录复制或同步到本机 Codex skills 目录：

```bash
cp -a git-smart-commit ~/.codex/skills/
```

如果目标目录已存在，可以先删除旧版本再复制：

```bash
rm -rf ~/.codex/skills/git-smart-commit
cp -a git-smart-commit ~/.codex/skills/
```

## git-smart-commit

`git-smart-commit` 用于把一批 Git 改动拆成一个或多个功能完整的 commit：

- 以功能/变更意图为提交单位。
- 不默认把所有改动合成一次提交。
- 不默认按文件逐个提交。
- 支持生成可编辑的功能分组计划。
- 每个功能分组单独生成中文 Conventional Commit 信息。
- 提交完成后再询问是否推送到远端。

### 基本用法

在目标 Git 仓库根目录运行：

```bash
bash ~/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

只处理指定路径：

```bash
bash ~/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh src test README.md
```

使用分支保护：

```bash
GIT_SMART_COMMIT_EXPECT_BRANCH=main \
bash ~/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

预先提供分组计划：

```bash
GIT_SMART_COMMIT_PLAN_FILE=/tmp/commit-plan.tsv \
bash ~/.codex/skills/git-smart-commit/scripts/run_smart_commit.sh
```

计划文件格式：

```text
功能分组<TAB>文件路径
```

相同功能分组会进入同一个 commit。

## 目录结构

```text
her_skills/
├── README.md
└── git-smart-commit/
    ├── SKILL.md
    ├── agents/openai.yaml
    ├── references/conventional_commits_spec.md
    └── scripts/
        ├── generate_commit_message.py
        └── run_smart_commit.sh
```
