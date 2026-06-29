"""
语义搜索工具
功能描述: 提供基于知识库的检索 LangChain 工具，供 chat 工作流的 coordinator 调用，
          实现 RAG（检索增强生成）。向量检索优先，缺失时降级为 SQLite 关键词检索。
"""

from typing import Optional, Dict, Any

from langchain_core.tools import tool


@tool
def search_project_knowledge(
    project_path: str,
    query: str,
    n_results: int = 5,
) -> Dict[str, Any]:
    """
    功能描述: 在已分析项目的知识库中进行语义检索，返回最相关的知识条目

    适用于回答关于项目的综合性问题（架构、技术债务、代码化石、贡献者、循环依赖等）。
    若该项目尚未分析过，知识库为空，会返回提示。

    Args:
        project_path: 被分析项目的路径（与分析时一致）
        query: 检索问题或关键词
        n_results: 返回结果数量，默认5

    Returns:
        包含检索结果列表的字典: {"query","count","results","backend"}
    """
    try:
        from ..storage.persistence import AnalysisPersistence

        persistence = AnalysisPersistence(project_path)
        persistence._lookup_project_id()

        if not persistence.project_id:
            return {
                "query": query,
                "count": 0,
                "results": [],
                "backend": "none",
                "hint": "该项目尚未分析或知识库为空，请先运行 analyze 生成知识库。",
            }

        results = persistence.search(query, n_results=n_results)
        backend = "vector" if persistence.vector_available else "sqlite_keyword"

        # 精简返回，避免把超长 document 全量塞回 LLM 上下文
        trimmed = []
        for r in results:
            doc = r.get("document", "")
            trimmed.append({
                "title": r.get("metadata", {}).get("title", ""),
                "category": r.get("metadata", {}).get("category", ""),
                "content": doc[:800],
                "score": r.get("score", 0),
                "source": r.get("metadata", {}).get("source_reference", ""),
            })

        return {
            "query": query,
            "count": len(trimmed),
            "results": trimmed,
            "backend": backend,
        }
    except Exception as e:
        return {"query": query, "count": 0, "results": [], "error": str(e)}
