"""
向量存储模块
功能描述: 提供ChromaDB向量数据库的存储和语义搜索功能
"""

from typing import Optional, List, Dict, Any
from pathlib import Path

try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False

from ..models.knowledge import KnowledgeEntry, KnowledgeSearchResult
from ..utils.config import get_config


class VectorStore:
    """
    功能描述: ChromaDB向量存储类，用于语义搜索
    """
    
    # 集合名称常量
    COLLECTION_KNOWLEDGE = "knowledge_entries"
    COLLECTION_CODE = "code_snippets"
    COLLECTION_COMMITS = "commit_messages"
    
    def __init__(self, persist_dir: Optional[str] = None, embedding_model: Optional[str] = None):
        """
        功能描述: 初始化向量存储

        Args:
            persist_dir: 持久化目录，如果为None则使用配置中的路径
            embedding_model: 向量化模型名称，如果为None则使用配置中的模型。
                             若模型加载失败则降级为ChromaDB默认embedding。
        """
        if not CHROMADB_AVAILABLE:
            raise ImportError("chromadb is not installed. Please install it with: pip install chromadb")

        config = get_config()
        if persist_dir is None:
            persist_dir = str(config.chroma_persist_dir)
        if embedding_model is None:
            embedding_model = config.embedding_model

        self.persist_dir = persist_dir
        self.embedding_model_name = embedding_model
        Path(persist_dir).mkdir(parents=True, exist_ok=True)

        # 构建embedding函数（接入config中配置的sentence-transformers模型）
        self.embedding_function = self._build_embedding_function(embedding_model)

        # 初始化ChromaDB客户端
        self.client = chromadb.PersistentClient(
            path=persist_dir,
            settings=Settings(
                anonymized_telemetry=False,
                allow_reset=True,
            )
        )

        # 初始化集合
        self._init_collections()

    @staticmethod
    def _build_embedding_function(embedding_model: str):
        """
        功能描述: 根据配置构建ChromaDB embedding函数

        优先使用config中配置的本地sentence-transformers模型；若依赖缺失或模型
        加载失败，返回None让ChromaDB回退到内置默认embedding，保证存储仍可用。

        Args:
            embedding_model: 模型名称（如 sentence-transformers/all-MiniLM-L6-v2）

        Returns:
            ChromaDB embedding函数实例，或None（降级到默认）
        """
        # "openai" 等特殊值或空值时，交由ChromaDB默认处理
        if not embedding_model or embedding_model.lower() == "openai":
            return None

        try:
            from chromadb.utils import embedding_functions

            return embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name=embedding_model
            )
        except Exception:
            # sentence-transformers未安装或模型下载/加载失败 → 降级
            return None

    def _init_collections(self) -> None:
        """
        功能描述: 初始化向量集合（统一使用配置的embedding函数）
        """
        # embedding_function=None 时ChromaDB使用其内置默认模型
        ef = self.embedding_function

        # 知识条目集合
        self.knowledge_collection = self.client.get_or_create_collection(
            name=self.COLLECTION_KNOWLEDGE,
            embedding_function=ef,
            metadata={"description": "代码库知识条目的向量存储"}
        )

        # 代码片段集合
        self.code_collection = self.client.get_or_create_collection(
            name=self.COLLECTION_CODE,
            embedding_function=ef,
            metadata={"description": "代码片段的向量存储"}
        )

        # 提交信息集合
        self.commit_collection = self.client.get_or_create_collection(
            name=self.COLLECTION_COMMITS,
            embedding_function=ef,
            metadata={"description": "提交信息的向量存储"}
        )

    @property
    def uses_default_embedding(self) -> bool:
        """
        功能描述: 是否回退到了ChromaDB默认embedding（配置的模型未生效）
        Returns:
            bool: True表示配置的sentence-transformers模型未加载成功
        """
        return self.embedding_function is None
    
    # ==================== 知识条目操作 ====================
    
    def add_knowledge_entry(self, entry: KnowledgeEntry, embedding: Optional[List[float]] = None) -> str:
        """
        功能描述: 添加知识条目到向量存储
        Args:
            entry: 知识条目
            embedding: 预计算的向量嵌入，如果为None则由ChromaDB自动计算
        Returns:
            str: 条目ID
        """
        metadata = {
            "project_id": entry.project_id,
            "title": entry.title,
            "source_type": entry.source_type.value,
            "category": entry.category,
            "importance_score": entry.importance_score,
            "tags": ",".join(entry.tags) if entry.tags else "",
        }
        
        # 获取可搜索文本
        document = entry.get_searchable_text()
        
        if embedding:
            self.knowledge_collection.add(
                ids=[entry.id],
                embeddings=[embedding],
                documents=[document],
                metadatas=[metadata]
            )
        else:
            self.knowledge_collection.add(
                ids=[entry.id],
                documents=[document],
                metadatas=[metadata]
            )
        
        return entry.id
    
    def add_knowledge_entries(self, entries: List[KnowledgeEntry], embeddings: Optional[List[List[float]]] = None) -> List[str]:
        """
        功能描述: 批量添加知识条目
        Args:
            entries: 知识条目列表
            embeddings: 预计算的向量嵌入列表
        Returns:
            List[str]: 条目ID列表
        """
        if not entries:
            return []
        
        ids = [e.id for e in entries]
        documents = [e.get_searchable_text() for e in entries]
        metadatas = [
            {
                "project_id": e.project_id,
                "title": e.title,
                "source_type": e.source_type.value,
                "category": e.category,
                "importance_score": e.importance_score,
                "tags": ",".join(e.tags) if e.tags else "",
            }
            for e in entries
        ]
        
        if embeddings:
            self.knowledge_collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas
            )
        else:
            self.knowledge_collection.add(
                ids=ids,
                documents=documents,
                metadatas=metadatas
            )
        
        return ids
    
    def search_knowledge(
        self,
        query: str,
        project_id: Optional[str] = None,
        n_results: int = 10,
        category: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        功能描述: 语义搜索知识条目
        Args:
            query: 搜索查询
            project_id: 项目ID过滤
            n_results: 返回结果数量
            category: 类别过滤
        Returns:
            List[Dict]: 搜索结果列表
        """
        # 构建过滤条件
        where = {}
        if project_id:
            where["project_id"] = project_id
        if category:
            where["category"] = category
        
        # 执行搜索
        results = self.knowledge_collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where if where else None,
        )
        
        # 格式化结果
        search_results = []
        if results and results["ids"] and results["ids"][0]:
            for i, id_ in enumerate(results["ids"][0]):
                result = {
                    "id": id_,
                    "document": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0,
                }
                # 计算相似度分数 (距离越小越相似)
                result["score"] = 1 / (1 + result["distance"])
                search_results.append(result)
        
        return search_results
    
    def delete_knowledge_entry(self, entry_id: str) -> None:
        """
        功能描述: 删除知识条目
        Args:
            entry_id: 条目ID
        """
        self.knowledge_collection.delete(ids=[entry_id])
    
    def delete_project_knowledge(self, project_id: str) -> None:
        """
        功能描述: 删除项目的所有知识条目
        Args:
            project_id: 项目ID
        """
        # 查询项目的所有条目
        results = self.knowledge_collection.get(
            where={"project_id": project_id}
        )
        
        if results and results["ids"]:
            self.knowledge_collection.delete(ids=results["ids"])
    
    # ==================== 代码片段操作 ====================
    
    def add_code_snippet(
        self,
        snippet_id: str,
        code: str,
        file_path: str,
        project_id: str,
        language: str = "",
        function_name: str = "",
        class_name: str = "",
        embedding: Optional[List[float]] = None,
    ) -> str:
        """
        功能描述: 添加代码片段到向量存储
        Args:
            snippet_id: 片段ID
            code: 代码内容
            file_path: 文件路径
            project_id: 项目ID
            language: 编程语言
            function_name: 函数名
            class_name: 类名
            embedding: 预计算的向量嵌入
        Returns:
            str: 片段ID
        """
        metadata = {
            "project_id": project_id,
            "file_path": file_path,
            "language": language,
            "function_name": function_name,
            "class_name": class_name,
        }
        
        if embedding:
            self.code_collection.add(
                ids=[snippet_id],
                embeddings=[embedding],
                documents=[code],
                metadatas=[metadata]
            )
        else:
            self.code_collection.add(
                ids=[snippet_id],
                documents=[code],
                metadatas=[metadata]
            )
        
        return snippet_id
    
    def search_similar_code(
        self,
        query: str,
        project_id: Optional[str] = None,
        language: Optional[str] = None,
        n_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        功能描述: 搜索相似代码
        Args:
            query: 搜索查询（代码或描述）
            project_id: 项目ID过滤
            language: 语言过滤
            n_results: 返回结果数量
        Returns:
            List[Dict]: 搜索结果列表
        """
        where = {}
        if project_id:
            where["project_id"] = project_id
        if language:
            where["language"] = language
        
        results = self.code_collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where if where else None,
        )
        
        search_results = []
        if results and results["ids"] and results["ids"][0]:
            for i, id_ in enumerate(results["ids"][0]):
                result = {
                    "id": id_,
                    "code": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0,
                }
                result["score"] = 1 / (1 + result["distance"])
                search_results.append(result)
        
        return search_results
    
    # ==================== 提交信息操作 ====================
    
    def add_commit_message(
        self,
        commit_id: str,
        message: str,
        project_id: str,
        author: str = "",
        date: str = "",
        embedding: Optional[List[float]] = None,
    ) -> str:
        """
        功能描述: 添加提交信息到向量存储
        Args:
            commit_id: 提交ID
            message: 提交信息
            project_id: 项目ID
            author: 作者
            date: 日期
            embedding: 预计算的向量嵌入
        Returns:
            str: 提交ID
        """
        metadata = {
            "project_id": project_id,
            "author": author,
            "date": date,
        }
        
        if embedding:
            self.commit_collection.add(
                ids=[commit_id],
                embeddings=[embedding],
                documents=[message],
                metadatas=[metadata]
            )
        else:
            self.commit_collection.add(
                ids=[commit_id],
                documents=[message],
                metadatas=[metadata]
            )
        
        return commit_id
    
    def search_commits(
        self,
        query: str,
        project_id: Optional[str] = None,
        author: Optional[str] = None,
        n_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        功能描述: 语义搜索提交信息
        Args:
            query: 搜索查询
            project_id: 项目ID过滤
            author: 作者过滤
            n_results: 返回结果数量
        Returns:
            List[Dict]: 搜索结果列表
        """
        where = {}
        if project_id:
            where["project_id"] = project_id
        if author:
            where["author"] = author
        
        results = self.commit_collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where if where else None,
        )
        
        search_results = []
        if results and results["ids"] and results["ids"][0]:
            for i, id_ in enumerate(results["ids"][0]):
                result = {
                    "id": id_,
                    "message": results["documents"][0][i] if results["documents"] else "",
                    "metadata": results["metadatas"][0][i] if results["metadatas"] else {},
                    "distance": results["distances"][0][i] if results["distances"] else 0,
                }
                result["score"] = 1 / (1 + result["distance"])
                search_results.append(result)
        
        return search_results
    
    # ==================== 工具方法 ====================
    
    def get_collection_stats(self) -> Dict[str, int]:
        """
        功能描述: 获取集合统计信息
        Returns:
            Dict: 各集合的文档数量
        """
        return {
            "knowledge_entries": self.knowledge_collection.count(),
            "code_snippets": self.code_collection.count(),
            "commit_messages": self.commit_collection.count(),
        }
    
    def reset(self) -> None:
        """
        功能描述: 重置所有集合（删除所有数据）
        """
        self.client.delete_collection(self.COLLECTION_KNOWLEDGE)
        self.client.delete_collection(self.COLLECTION_CODE)
        self.client.delete_collection(self.COLLECTION_COMMITS)
        self._init_collections()