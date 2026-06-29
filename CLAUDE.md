# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目简介

代码考古学家（Code Archaeologist）：基于 LangChain/LangGraph 的代码库分析 Agent。对目标项目执行 Git 历史分析、AST 结构解析、技术债务/复杂度评估、代码化石检测，并提供交互式问答。注意：本工具分析的是**用户传入的目标项目路径**，而非本仓库自身。

## 常用命令

```bash
# 依赖与配置
pip install -r requirements.txt
cp .env.example .env          # 填入 OPENAI_API_KEY / OPENAI_API_BASE / MODEL_NAME

# CLI（入口 run.py → Typer app）
python run.py --help
python run.py analyze   <目标项目路径> [-o report.md] [-f markdown|json]
python run.py chat      <目标项目路径>          # 交互式问答
python run.py tech-debt <目标项目路径>          # 注意：命令名用连字符，非下划线
python run.py structure <目标项目路径>
python run.py history   <目标项目路径> [--max 100]
python run.py fossils   <目标项目路径> [--days 365]
python run.py file      <目标项目路径> <相对文件路径>

# 库 API 用法示例
python examples/quick_start.py
```

无测试套件、无 lint 配置、无 build 步骤。`tests/` 目录在 README 中提及但实际不存在。

### Python 执行环境（重要）

本机禁止使用裸 `python`/`python3`/`py`（会命中 Windows Store stub，退出码 49/103）。先激活 conda 环境 `only`：

```bash
source activate only && python run.py --help
# 若非交互 shell 激活失败，直接用解释器：
"/f/miniconda/envs/only/python.exe" run.py --help
```

## 架构

数据流分两条独立路径，都从 `CodeArchaeologist`（`src/graph/workflow.py`）这个高层门面进入。

### 1. 完整分析工作流 `create_analysis_workflow()`
线性 LangGraph 管道，按 `AnalysisPhase` 顺序推进，不经过 LLM 工具调用循环：

```
init → history_analysis → structure_analysis → quality_analysis → report_generation → END
```

- `init_node` 校验路径、`classify_query` 分类、`os.walk` 收集待分析文件（上限 500，跳过 `.git/node_modules/__pycache__` 等）。
- 各分析节点**直接调用工具函数**（`tool.invoke({...})`），把结果塞进状态，不让 LLM 决定调哪个工具。
- 仅 `report_generation_node` 调 LLM 把聚合结果写成 Markdown 报告；`_generate_recommendations` 用纯规则（健康分、文档覆盖率、化石数量阈值）生成建议。

### 2. 交互式聊天工作流 `create_chat_workflow()`
标准 ReAct 循环，LLM 自主决定调用哪些工具：

```
init → coordinator ⇄ tools   （should_continue 判断是否还有 tool_calls）
```

`coordinator_node` 用绑定了 `CHAT_TOOLS`（16 个分析工具 + `search_project_knowledge` 语义检索工具，共 17 个）的 LLM；`tool_node` 用 LangGraph `ToolNode` 执行。LLM 可调用 `search_project_knowledge` 检索已落库的知识库实现 RAG。

### 状态 `src/graph/state.py`
`ArchaeologistState`（`TypedDict, total=False`）是贯穿两条工作流的唯一状态。`messages` 与 `warnings` 用 `Annotated[..., operator.add]` 做 reducer（追加而非覆盖）。`AnalysisPhase` 驱动线性管道，`QueryType` 由关键词匹配（中英文）分类查询。

### 工具层 `src/tools/`（17 个 `@tool`，是真正干活的地方）
- `git_tools.py` — GitPython：`analyze_git_history`、`get_file_blame`、`find_major_changes`、`get_contributor_stats`、`detect_code_fossils`、`get_file_history`。GitPython 缺失时降级（`GIT_AVAILABLE` 标志）。
- `ast_tools.py` — Python `ast` 模块：`analyze_python_file`、`extract_dependencies`、`analyze_code_structure`、`find_function_callers`、`find_class_hierarchy`、`get_function_signature`。
- `quality_tools.py` — radon/lizard：`calculate_complexity`（圈复杂度、维护性指数）、`detect_duplications`、`identify_code_smells`、`estimate_tech_debt`（产出 `health_score`、`total_debt_hours`）。
- `search_tools.py` — `search_project_knowledge`：在已落库的知识库中语义检索（向量优先，降级 SQLite 关键词）。仅绑定给 chat 工作流（`CHAT_TOOLS`），不在 `ALL_TOOLS` 内。

工具按用途分组为 `ALL_TOOLS`/`HISTORY_TOOLS`/`STRUCTURE_TOOLS`/`QUALITY_TOOLS`，分配给对应的子 Agent。

### 配置 `src/utils/config.py`
`Config` dataclass + `get_config()` 单例，从 `.env` 加载。`__post_init__` 会自动创建 `data/`、`reports/`、`chroma/` 目录。 `embedding_model`（默认 `sentence-transformers/all-MiniLM-L6-v2`）已接入 `VectorStore`，通过 ChromaDB 的 `SentenceTransformerEmbeddingFunction` 生效；模型/依赖加载失败时降级为 ChromaDB 默认 embedding。

## 需要注意的事项

- **LLM 用的是 OpenAI 兼容接口，不是 Anthropic。** 本子项目通过 `ChatOpenAI` + `OPENAI_API_KEY`/`OPENAI_API_BASE`/`MODEL_NAME` 工作（可指向 DeepSeek、SiliconFlow 等）。这与上层 `AI-agent/CLAUDE.md` 描述的 `ANTHROPIC_API_KEY`/`LLM_PROVIDER` 不一致——以本目录的 `.env.example` 为准。
- **存储层已接入工作流（通过 `src/storage/persistence.py` 桥接）。** `analyze()` 末尾调用 `AnalysisPersistence.persist_all(state)`：把工作流产出的 dict 转成 `CodeFile`/`Commit`/`TechDebt`/`Dependency` 落 SQLite，用 `GraphStore` 检测循环依赖/核心模块，并**规则化**（非 LLM）提取 `KnowledgeEntry`（项目概览/高债务文件/代码化石/循环依赖/核心模块/贡献者/报告摘要）写入 SQLite + ChromaDB 向量库。chat 工作流可经 `search_project_knowledge` 做语义检索。**桥接层是 dict↔model 的唯一转换点**：`persistence.py` 严格按各 `@tool` 的真实返回字段取值——改工具返回结构时务必同步它。数据落到 `config.data_dir/archaeologist.db` 与 `config.chroma_persist_dir`。`models/` 是 dataclass（非 Pydantic）。
- **README 的目录结构与实际不符。** README 列出的 `src/agents/`、`src/analyzers/`、`reports/`、`tests/` 均不存在。真实结构为 `src/{graph,tools,storage,models,utils}/`。
- `run.py` 既 `sys.path.insert` 了 `src/` 又 `from src.main import main`，路径处理略冗余；改入口时留意。
- 全程注释、docstring、用户输出均为中文，保持一致。
- **已知既有 bug（持久化层未依赖、也未修复，改 CLI 显示时留意）**：`main.py` 的 `history` 命令读 `result['stats']`，但 `analyze_git_history` 把 `total_commits`/`contributors` 直接放在顶层（无 `stats` 键）；`fossils` 命令与部分代码读 `fossil_count`，而 `detect_code_fossils` 实际返回 `fossils_count`（复数）。`persistence.py` 用的是工具真实字段，不受影响。
- Windows 控制台默认 GBK，`print_banner()` 的 emoji 会触发 `UnicodeEncodeError`；运行 CLI 前建议设 `PYTHONIOENCODING=utf-8`（或 `PYTHONUTF8=1`）。
- 运行需 `chromadb`/`sentence-transformers`/`networkx`/`gitpython`/`radon`/`lizard`；缺失时对应能力按 `*_AVAILABLE` 标志或 try/except 降级，不会崩溃。
