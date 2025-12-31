"""
技术债务模型
功能描述: 定义技术债务的数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
import uuid


class DebtType(str, Enum):
    """
    功能描述: 技术债务类型枚举
    """
    COMPLEXITY = "complexity"        # 复杂度过高
    DUPLICATION = "duplication"      # 代码重复
    SMELL = "smell"                  # 代码异味
    OUTDATED = "outdated"            # 过时代码
    SECURITY = "security"            # 安全问题
    DOCUMENTATION = "documentation"  # 文档缺失
    TEST = "test"                    # 测试缺失
    DEPENDENCY = "dependency"        # 依赖问题
    ARCHITECTURE = "architecture"    # 架构问题


class Severity(str, Enum):
    """
    功能描述: 严重程度枚举
    """
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    
    @property
    def weight(self) -> float:
        """
        功能描述: 获取严重程度权重
        Returns:
            float: 权重值
        """
        weights = {
            Severity.LOW: 1.0,
            Severity.MEDIUM: 2.0,
            Severity.HIGH: 4.0,
            Severity.CRITICAL: 8.0,
        }
        return weights.get(self, 1.0)


@dataclass
class TechDebt:
    """
    功能描述: 技术债务模型
    """
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str = ""
    
    # 位置信息
    file_path: str = ""
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    
    # 债务信息
    debt_type: DebtType = DebtType.SMELL
    severity: Severity = Severity.MEDIUM
    title: str = ""
    description: str = ""
    suggestion: str = ""
    
    # 工作量估算
    estimated_effort: str = ""  # 如: "30min", "2h", "1d"
    estimated_hours: float = 0.0
    
    # 状态
    detected_at: datetime = field(default_factory=datetime.now)
    is_resolved: bool = False
    resolved_at: Optional[datetime] = None
    
    # 关联信息
    related_commits: List[str] = field(default_factory=list)
    related_files: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 技术债务字典
        """
        return {
            "id": self.id,
            "project_id": self.project_id,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "debt_type": self.debt_type.value,
            "severity": self.severity.value,
            "title": self.title,
            "description": self.description,
            "suggestion": self.suggestion,
            "estimated_effort": self.estimated_effort,
            "estimated_hours": self.estimated_hours,
            "detected_at": self.detected_at.isoformat() if self.detected_at else None,
            "is_resolved": self.is_resolved,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "related_commits": self.related_commits,
            "related_files": self.related_files,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TechDebt":
        """
        功能描述: 从字典创建实例
        Args:
            data: 技术债务字典
        Returns:
            TechDebt: 技术债务实例
        """
        return cls(
            id=data.get("id", str(uuid.uuid4())),
            project_id=data.get("project_id", ""),
            file_path=data.get("file_path", ""),
            line_start=data.get("line_start"),
            line_end=data.get("line_end"),
            debt_type=DebtType(data.get("debt_type", "smell")),
            severity=Severity(data.get("severity", "medium")),
            title=data.get("title", ""),
            description=data.get("description", ""),
            suggestion=data.get("suggestion", ""),
            estimated_effort=data.get("estimated_effort", ""),
            estimated_hours=data.get("estimated_hours", 0.0),
            detected_at=datetime.fromisoformat(data["detected_at"]) if data.get("detected_at") else datetime.now(),
            is_resolved=data.get("is_resolved", False),
            resolved_at=datetime.fromisoformat(data["resolved_at"]) if data.get("resolved_at") else None,
            related_commits=data.get("related_commits", []),
            related_files=data.get("related_files", []),
        )
    
    @property
    def debt_score(self) -> float:
        """
        功能描述: 计算债务评分
        Returns:
            float: 债务评分
        """
        return self.severity.weight * self.estimated_hours if self.estimated_hours > 0 else self.severity.weight
    
    def resolve(self) -> None:
        """
        功能描述: 标记为已解决
        """
        self.is_resolved = True
        self.resolved_at = datetime.now()
    
    def __str__(self) -> str:
        return f"TechDebt({self.debt_type.value}: {self.title})"
    
    def __repr__(self) -> str:
        return self.__str__()


@dataclass
class TechDebtReport:
    """
    功能描述: 技术债务报告
    """
    project_id: str = ""
    generated_at: datetime = field(default_factory=datetime.now)
    
    # 债务列表
    debts: List[TechDebt] = field(default_factory=list)
    
    # 统计信息
    total_count: int = 0
    resolved_count: int = 0
    
    # 按类型统计
    count_by_type: Dict[str, int] = field(default_factory=dict)
    
    # 按严重程度统计
    count_by_severity: Dict[str, int] = field(default_factory=dict)
    
    # 总体评分
    total_score: float = 0.0
    health_score: float = 100.0  # 健康评分 (0-100)
    
    def calculate_stats(self) -> None:
        """
        功能描述: 计算统计信息
        """
        self.total_count = len(self.debts)
        self.resolved_count = len([d for d in self.debts if d.is_resolved])
        
        # 按类型统计
        self.count_by_type = {}
        for debt in self.debts:
            debt_type = debt.debt_type.value
            self.count_by_type[debt_type] = self.count_by_type.get(debt_type, 0) + 1
        
        # 按严重程度统计
        self.count_by_severity = {}
        for debt in self.debts:
            severity = debt.severity.value
            self.count_by_severity[severity] = self.count_by_severity.get(severity, 0) + 1
        
        # 计算总评分
        self.total_score = sum(d.debt_score for d in self.debts if not d.is_resolved)
        
        # 计算健康评分（简化版）
        unresolved = self.total_count - self.resolved_count
        if unresolved == 0:
            self.health_score = 100.0
        else:
            # 根据未解决债务数量和严重程度计算
            critical_count = self.count_by_severity.get("critical", 0)
            high_count = self.count_by_severity.get("high", 0)
            medium_count = self.count_by_severity.get("medium", 0)
            
            penalty = critical_count * 20 + high_count * 10 + medium_count * 5
            self.health_score = max(0, 100 - penalty)
    
    def get_priority_debts(self, limit: int = 10) -> List[TechDebt]:
        """
        功能描述: 获取优先级最高的债务
        Args:
            limit: 返回数量限制
        Returns:
            List[TechDebt]: 优先债务列表
        """
        unresolved = [d for d in self.debts if not d.is_resolved]
        sorted_debts = sorted(unresolved, key=lambda d: d.debt_score, reverse=True)
        return sorted_debts[:limit]
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 转换为字典
        Returns:
            Dict: 报告字典
        """
        return {
            "project_id": self.project_id,
            "generated_at": self.generated_at.isoformat(),
            "debts": [d.to_dict() for d in self.debts],
            "total_count": self.total_count,
            "resolved_count": self.resolved_count,
            "count_by_type": self.count_by_type,
            "count_by_severity": self.count_by_severity,
            "total_score": self.total_score,
            "health_score": self.health_score,
        }