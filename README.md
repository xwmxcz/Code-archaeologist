# 🔬 代码考古学家 Agent (Code Archaeologist)

基于 LangChain/LangGraph 的智能代码分析助手，帮助开发者快速理解遗留代码库。

## 🧭 项目总结（简版）

代码考古学家是一个面向遗留项目的智能分析 Agent，核心价值是把「难以理解的大型代码库」转化为结构化、可解释的结论。  
它通过 Git 历史、AST 结构、复杂度与代码异味等多维度分析，输出可行动的技术债务和重构建议，适合新成员 onboarding、架构梳理和风险排查场景。

## ✨ 功能特性

- 🔍 **Git历史分析**：追踪代码演变，识别关键变更点
- 🦴 **代码化石检测**：发现长期未修改的"死代码"
- 🌳 **代码结构分析**：AST解析，生成依赖图和调用图
- 💸 **技术债务评估**：复杂度计算，代码异味识别
- 📊 **智能报告生成**：可视化图表，Markdown文档
- 💬 **智能问答**：基于分析结果回答关于代码库的任何问题
- 👥 **贡献者分析**：识别模块专家，追踪代码所有权

## 🤖 Claude Code / Codex Skills

仓库内已新增可复用技能模板：`skills/code-archaeologist-cross-platform.md`  
该模板是一个跨 Claude Code 与 Codex 的通用技能说明，包含：

- 统一的技能目标与输入输出规范
- 可直接复制的执行流程（快速分析 / 深度分析）
- 标准化报告模板（概览、技术债、风险、建议）

你可以把它作为两类工具的基础 prompt/skill 直接使用，或按团队规范进行裁剪。

## 🚀 快速开始

### 1. 安装依赖

```bash
cd code-archaeologist
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入你的 API Key
```

### 3. 运行

#### CLI 命令

```bash
# 查看帮助
python run.py --help

# 完整分析项目
python run.py analyze /path/to/project

# 保存报告到文件
python run.py analyze /path/to/project -o report.md

# 交互式对话
python run.py chat /path/to/project

# 技术债务分析
python run.py tech-debt /path/to/project

# 代码结构分析
python run.py structure /path/to/project

# Git历史分析
python run.py history /path/to/project --max 100

# 代码化石检测
python run.py fossils /path/to/project --days 365

# 单文件分析
python run.py file /path/to/project src/main.py
```

## 📖 使用指南

### CLI 命令详解

| 命令 | 说明 | 示例 |
|------|------|------|
| `analyze` | 完整分析项目 | `python run.py analyze ./myproject` |
| `chat` | 交互式对话 | `python run.py chat ./myproject` |
| `tech-debt` | 技术债务分析 | `python run.py tech-debt ./myproject` |
| `structure` | 代码结构分析 | `python run.py structure ./myproject` |
| `history` | Git历史分析 | `python run.py history ./myproject` |
| `fossils` | 代码化石检测 | `python run.py fossils ./myproject` |
| `file` | 单文件分析 | `python run.py file ./myproject src/main.py` |

### 交互式对话命令

| 命令 | 说明 |
|------|------|
| `help` | 显示帮助信息 |
| `exit` / `quit` / `q` | 退出程序 |

### 使用示例

#### 🔍 全面分析项目

```
你: 分析这个项目，帮我快速了解整体架构

代码考古学家: 
# 📊 项目分析报告

## 🏗️ 项目概览
- 主要语言: Python (85%)
- 代码行数: 45,230 行
- 提交历史: 1,247 次提交
...
```

#### 💸 技术债务评估

```
你: 评估这个项目的技术债务

代码考古学家:
# 💸 技术债务评估报告

## 📊 总体评分: 6.5/10 (中等)

## 🔴 高优先级债务
1. 循环依赖: src/core/ ↔ src/models/
2. 超高复杂度函数: processor.py:process_data()
...
```

#### 📜 代码历史追溯

```
你: 为什么 processor.py 这么复杂？

代码考古学家:
# 📜 文件历史分析

## 演变时间线
2022-03: 初始版本 (200行)
2022-06: 重大扩展 (450行) - 添加批量处理
2023-01: 紧急修复 (850行) - 性能优化
...
```

#### 👥 查找模块专家

```
你: 谁最了解用户认证模块？

代码考古学家:
# 👥 模块专家分析

1. Alice (65% 贡献) - 推荐联系
2. Bob (25% 贡献)
...
```

## 🏗️ 项目结构

```
code-archaeologist/
├── src/
│   ├── main.py              # 主入口
│   ├── agents/              # Agent定义
│   ├── tools/               # 工具定义
│   ├── graph/               # LangGraph工作流
│   ├── storage/             # 存储层
│   ├── models/              # 数据模型
│   ├── analyzers/           # 分析器
│   └── utils/               # 工具函数
├── data/                    # 数据目录
├── reports/                 # 生成的报告
├── tests/                   # 测试
└── run.py                   # 启动脚本
```

## 🔧 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| Agent框架 | LangChain + LangGraph | 核心框架 |
| LLM | OpenAI / DeepSeek | 可配置 |
| Git分析 | GitPython | Git操作 |
| AST解析 | tree-sitter | 多语言支持 |
| 复杂度分析 | radon + lizard | 代码度量 |
| 向量数据库 | ChromaDB | 语义搜索 |
| 图分析 | NetworkX | 依赖图 |
| 可视化 | Matplotlib + Graphviz | 图表生成 |
| CLI | Rich + Typer | 终端界面 |

## 🌐 支持的编程语言

| 语言 | AST解析 | 复杂度分析 | 依赖分析 |
|------|---------|------------|----------|
| Python | ✅ | ✅ | ✅ |
| JavaScript/TypeScript | ✅ | ✅ | ✅ |
| Java | ✅ | ✅ | ✅ |
| Go | ✅ | ✅ | ✅ |
| Rust | ✅ | ✅ | ⚠️ |
| C/C++ | ✅ | ✅ | ⚠️ |

## 📄 License

MIT License
