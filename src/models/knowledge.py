"""
知识条目模型
功能描述: 定义知识库条目的数据结构，用于语义搜索
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import uuid


class KnowledgeSourceType(str, Enum):
    """
    功能描述: 知识来源类型枚举
    """
    GIT_HISTORY = "git_history"      # 从Git历史提取
    CODE_ANALYSIS = "code_analysis"  # 从代码分析提取
    USER_INPUT = "user_input"        # 用户输入
    DOCUMENTATION = "documentation"  # 从文档提取
    COMMIT_MESSAGE = "commit_message"  # 从提交信息提取


@dataclass
class KnowledgeEntry:
    """
    功能描述: 知识库条目，用于语义搜索
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    
    # 内容
    title: str = ""
    content: str = ""
    summary: Optional[str] = None
    
    # 来源
    source_type: KnowledgeSourceType = KnowledgeSourceType.CODE_ANALYSIS
    source_reference: str = ""  # 来源引用（如文件路径、commit hash等）
    
    # 关联
    related_files: List[str] = field(default_factory=list)
    related_commits: List[str] = field(default_factory=list)
    related_entries: List[str] = field(default_factory=list)  # 关联的其他知识条目ID
    
    # 标签和分类
    tags: List[str] = field(default_factory=list)
    category: str = ""
    
    # 元数据
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    # 重要性评分
    importance_score: float = 0.5  # 0-1
    
    # 向量嵌入（存储在ChromaDB中，这里只保留引用）
    embedding_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 知识条目字典
        """
        return {
            "id": self.id,
            "project_id": self.project_id,
            "title": self.title,
            "content": self.content,
            "summary": self.summary,
            "source_type": self.source_type.value,
            "source_reference": self.source_reference,
            "related_files": self.related_files,
            "related_commits": self.related_commits,
            "related_entries": self.related_entries,
            "tags": self.tags,
            "category": self.category,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "importance_score": self.importance_score,
            "embedding_id": self.embedding_id,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeEntry":
        """
        功能描述: 从字典创建实例
        Args:
            data: 知识条目字典
        Returns:
            KnowledgeEntry: 知识条目实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            project_id=data.get("project_id", ""),
            title=data.get("title", ""),
            content=data.get("content", ""),
            summary=data.get("summary"),
            source_type=KnowledgeSourceType(data.get("source_type", "code_analysis")),
            source_reference=data.get("source_reference", ""),
            related_files=data.get("related_files", []),
            related_commits=data.get("related_commits", []),
            related_entries=data.get("related_entries", []),
            tags=data.get("tags", []),
            category=data.get("category", ""),
            created_at=datetime.fromisoformat(data["created_at"]) if data.get("created_at") else datetime.now(),
            updated_at=datetime.fromisoformat(data["updated_at"]) if data.get("updated_at") else datetime.now(),
            importance_score=data.get("importance_score", 0.5),
            embedding_id=data.get("embedding_id"),
        )
    
    def get_searchable_text(self) -> str:
        """
        功能描述: 获取用于搜索的文本
        Returns:
            str: 可搜索文本
        """
        parts = [self.title, self.content]
        if self.summary:
            parts.append(self.summary)
        if self.tags:
            parts.append(" ".join(self.tags))
        return " ".join(parts)
    
    def update(self, **kwargs) -> None:
        """
        功能描述: 更新知识条目
        Args:
            **kwargs: 要更新的字段
        """
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.updated_at = datetime.now()
    
    def __str__(self) -> str:
        return f"KnowledgeEntry({self.title})"
    
    def __repr__(self) -> str:
        return self.__str__()


@dataclass
class KnowledgeSearchResult:
    """
    功能描述: 知识搜索结果
    """
    entry: KnowledgeEntry
    score: float  # 相似度分数 (0-1)
    highlights: List[str] = field(default_factory=list)  # 高亮片段
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 搜索结果字典
        """
        return {
            "entry": self.entry.to_dict(),
            "score": self.score,
            "highlights": self.highlights,
        }