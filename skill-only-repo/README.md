# Code Archaeologist Skill（Claude Code + Codex）

这个目录是一个“可直接发布为新仓库”的最小模板，内容只包含：

- `README.md`（本文件）
- `code-archaeologist-skill.md`（技能定义）

## 如何发布为一个新的 GitHub 仓库

1. 在 GitHub 新建空仓库（例如：`code-archaeologist-skill`）
2. 把本目录中的两个文件复制到新仓库根目录
3. 提交并推送

示例命令（在新仓库本地目录执行）：

```bash
git init
git add README.md code-archaeologist-skill.md
git commit -m "init: add Code Archaeologist skill and README"
git branch -M main
git remote add origin <YOUR_NEW_REPO_URL>
git push -u origin main
```

## 使用方式

- 在 **Claude Code**：将 `code-archaeologist-skill.md` 作为自定义 skill / system prompt 使用
- 在 **Codex**：将 `code-archaeologist-skill.md` 作为任务前置指令（task preamble）使用
