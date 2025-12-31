"""
图存储模块
功能描述: 提供NetworkX图数据库的存储和分析功能
"""

from typing import Optional, List, Dict, Any, Set, Tuple
from pathlib import Path
import json

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False

from ..models.dependency import Dependency, DependencyGraph, DependencyType


class GraphStore:
    """
    功能描述: NetworkX图存储类，用于依赖关系分析
    """
    
    def __init__(self):
        """
        功能描述: 初始化图存储
        """
        if not NETWORKX_AVAILABLE:
            raise ImportError("networkx is not installed. Please install it with: pip install networkx")
        
        # 依赖图（有向图）
        self.dependency_graph: nx.DiGraph = nx.DiGraph()
        
        # 调用图（有向图）
        self.call_graph: nx.DiGraph = nx.DiGraph()
        
        # 项目ID
        self.project_id: Optional[str] = None
    
    def clear(self) -> None:
        """
        功能描述: 清空所有图数据
        """
        self.dependency_graph.clear()
        self.call_graph.clear()
        self.project_id = None
    
    # ==================== 依赖图操作 ====================
    
    def add_dependency(self, dep: Dependency) -> None:
        """
        功能描述: 添加依赖关系到图中
        Args:
            dep: 依赖关系
        """
        # 添加节点（如果不存在）
        if not self.dependency_graph.has_node(dep.source_file):
            self.dependency_graph.add_node(dep.source_file, type="file")
        if not self.dependency_graph.has_node(dep.target_file):
            self.dependency_graph.add_node(dep.target_file, type="file")
        
        # 添加边
        self.dependency_graph.add_edge(
            dep.source_file,
            dep.target_file,
            dependency_type=dep.dependency_type.value,
            strength=dep.strength,
            line_number=dep.line_number,
        )
    
    def add_dependencies(self, deps: List[Dependency]) -> None:
        """
        功能描述: 批量添加依赖关系
        Args:
            deps: 依赖关系列表
        """
        for dep in deps:
            self.add_dependency(dep)
    
    def build_from_dependency_graph(self, dep_graph: DependencyGraph) -> None:
        """
        功能描述: 从DependencyGraph模型构建NetworkX图
        Args:
            dep_graph: 依赖图模型
        """
        self.clear()
        self.project_id = dep_graph.project_id
        self.add_dependencies(dep_graph.dependencies)
    
    def get_dependencies(self, file_path: str) -> List[str]:
        """
        功能描述: 获取指定文件依赖的所有文件
        Args:
            file_path: 文件路径
        Returns:
            List[str]: 被依赖的文件列表
        """
        if not self.dependency_graph.has_node(file_path):
            return []
        return list(self.dependency_graph.successors(file_path))
    
    def get_dependents(self, file_path: str) -> List[str]:
        """
        功能描述: 获取依赖指定文件的所有文件
        Args:
            file_path: 文件路径
        Returns:
            List[str]: 依赖此文件的文件列表
        """
        if not self.dependency_graph.has_node(file_path):
            return []
        return list(self.dependency_graph.predecessors(file_path))
    
    def find_circular_dependencies(self) -> List[List[str]]:
        """
        功能描述: 查找所有循环依赖
        Returns:
            List[List[str]]: 循环依赖链列表
        """
        try:
            cycles = list(nx.simple_cycles(self.dependency_graph))
            return cycles
        except nx.NetworkXError:
            return []
    
    def find_hub_modules(self, threshold: int = 5) -> List[Tuple[str, int]]:
        """
        功能描述: 查找核心模块（被大量依赖的模块）
        Args:
            threshold: 依赖数量阈值
        Returns:
            List[Tuple[str, int]]: (模块路径, 被依赖次数) 列表
        """
        in_degrees = dict(self.dependency_graph.in_degree())
        hubs = [(node, degree) for node, degree in in_degrees.items() if degree >= threshold]
        return sorted(hubs, key=lambda x: x[1], reverse=True)
    
    def find_orphan_modules(self) -> List[str]:
        """
        功能描述: 查找孤立模块（无依赖关系的模块）
        Returns:
            List[str]: 孤立模块列表
        """
        orphans = []
        for node in self.dependency_graph.nodes():
            in_degree = self.dependency_graph.in_degree(node)
            out_degree = self.dependency_graph.out_degree(node)
            if in_degree == 0 and out_degree == 0:
                orphans.append(node)
        return orphans
    
    def calculate_coupling(self, file_path: str) -> Dict[str, float]:
        """
        功能描述: 计算指定文件的耦合度
        Args:
            file_path: 文件路径
        Returns:
            Dict: 包含传入耦合(Ca)、传出耦合(Ce)、不稳定性(I)
        """
        if not self.dependency_graph.has_node(file_path):
            return {"afferent_coupling": 0, "efferent_coupling": 0, "instability": 0.0}
        
        # 传入耦合：依赖此文件的文件数
        ca = self.dependency_graph.in_degree(file_path)
        
        # 传出耦合：此文件依赖的文件数
        ce = self.dependency_graph.out_degree(file_path)
        
        # 不稳定性：Ce / (Ca + Ce)
        instability = ce / (ca + ce) if (ca + ce) > 0 else 0.0
        
        return {
            "afferent_coupling": ca,
            "efferent_coupling": ce,
            "instability": instability,
        }
    
    def get_dependency_depth(self, file_path: str) -> int:
        """
        功能描述: 获取文件的依赖深度（最长依赖链长度）
        Args:
            file_path: 文件路径
        Returns:
            int: 依赖深度
        """
        if not self.dependency_graph.has_node(file_path):
            return 0
        
        try:
            # 获取从该节点出发的所有路径长度
            lengths = nx.single_source_shortest_path_length(self.dependency_graph, file_path)
            return max(lengths.values()) if lengths else 0
        except nx.NetworkXError:
            return 0
    
    def get_all_transitive_dependencies(self, file_path: str) -> Set[str]:
        """
        功能描述: 获取文件的所有传递依赖
        Args:
            file_path: 文件路径
        Returns:
            Set[str]: 所有传递依赖的文件集合
        """
        if not self.dependency_graph.has_node(file_path):
            return set()
        
        return set(nx.descendants(self.dependency_graph, file_path))
    
    # ==================== 调用图操作 ====================
    
    def add_call(
        self,
        caller: str,
        callee: str,
        caller_file: str = "",
        callee_file: str = "",
        line_number: int = 0,
    ) -> None:
        """
        功能描述: 添加函数调用关系
        Args:
            caller: 调用者（函数名）
            callee: 被调用者（函数名）
            caller_file: 调用者所在文件
            callee_file: 被调用者所在文件
            line_number: 调用发生的行号
        """
        # 添加节点
        if not self.call_graph.has_node(caller):
            self.call_graph.add_node(caller, type="function", file=caller_file)
        if not self.call_graph.has_node(callee):
            self.call_graph.add_node(callee, type="function", file=callee_file)
        
        # 添加边
        self.call_graph.add_edge(
            caller,
            callee,
            caller_file=caller_file,
            callee_file=callee_file,
            line_number=line_number,
        )
    
    def get_callers(self, function_name: str) -> List[str]:
        """
        功能描述: 获取调用指定函数的所有函数
        Args:
            function_name: 函数名
        Returns:
            List[str]: 调用者列表
        """
        if not self.call_graph.has_node(function_name):
            return []
        return list(self.call_graph.predecessors(function_name))
    
    def get_callees(self, function_name: str) -> List[str]:
        """
        功能描述: 获取指定函数调用的所有函数
        Args:
            function_name: 函数名
        Returns:
            List[str]: 被调用者列表
        """
        if not self.call_graph.has_node(function_name):
            return []
        return list(self.call_graph.successors(function_name))
    
    # ==================== 分析方法 ====================
    
    def get_graph_metrics(self) -> Dict[str, Any]:
        """
        功能描述: 获取图的整体指标
        Returns:
            Dict: 图指标
        """
        metrics = {
            "dependency_graph": {
                "nodes": self.dependency_graph.number_of_nodes(),
                "edges": self.dependency_graph.number_of_edges(),
                "density": nx.density(self.dependency_graph) if self.dependency_graph.number_of_nodes() > 0 else 0,
                "is_dag": nx.is_directed_acyclic_graph(self.dependency_graph),
            },
            "call_graph": {
                "nodes": self.call_graph.number_of_nodes(),
                "edges": self.call_graph.number_of_edges(),
                "density": nx.density(self.call_graph) if self.call_graph.number_of_nodes() > 0 else 0,
            },
        }
        
        # 计算依赖图的额外指标
        if self.dependency_graph.number_of_nodes() > 0:
            # 平均入度和出度
            in_degrees = [d for n, d in self.dependency_graph.in_degree()]
            out_degrees = [d for n, d in self.dependency_graph.out_degree()]
            metrics["dependency_graph"]["avg_in_degree"] = sum(in_degrees) / len(in_degrees)
            metrics["dependency_graph"]["avg_out_degree"] = sum(out_degrees) / len(out_degrees)
            
            # 循环依赖数量
            cycles = self.find_circular_dependencies()
            metrics["dependency_graph"]["circular_dependencies"] = len(cycles)
        
        return metrics
    
    def get_module_ranking(self, metric: str = "in_degree") -> List[Tuple[str, float]]:
        """
        功能描述: 获取模块排名
        Args:
            metric: 排名指标 (in_degree/out_degree/pagerank/betweenness)
        Returns:
            List[Tuple[str, float]]: (模块, 分数) 列表
        """
        if self.dependency_graph.number_of_nodes() == 0:
            return []
        
        if metric == "in_degree":
            scores = dict(self.dependency_graph.in_degree())
        elif metric == "out_degree":
            scores = dict(self.dependency_graph.out_degree())
        elif metric == "pagerank":
            scores = nx.pagerank(self.dependency_graph)
        elif metric == "betweenness":
            scores = nx.betweenness_centrality(self.dependency_graph)
        else:
            scores = dict(self.dependency_graph.in_degree())
        
        return sorted(scores.items(), key=lambda x: x[1], reverse=True)
    
    # ==================== 导出方法 ====================
    
    def to_dict(self) -> Dict[str, Any]:
        """
        功能描述: 将图数据导出为字典
        Returns:
            Dict: 图数据字典
        """
        return {
            "project_id": self.project_id,
            "dependency_graph": {
                "nodes": list(self.dependency_graph.nodes(data=True)),
                "edges": list(self.dependency_graph.edges(data=True)),
            },
            "call_graph": {
                "nodes": list(self.call_graph.nodes(data=True)),
                "edges": list(self.call_graph.edges(data=True)),
            },
        }
    
    def to_json(self) -> str:
        """
        功能描述: 将图数据导出为JSON字符串
        Returns:
            str: JSON字符串
        """
        return json.dumps(self.to_dict(), indent=2)
    
    def save_to_file(self, file_path: str) -> None:
        """
        功能描述: 将图数据保存到文件
        Args:
            file_path: 文件路径
        """
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(self.to_json())
    
    def load_from_file(self, file_path: str) -> None:
        """
        功能描述: 从文件加载图数据
        Args:
            file_path: 文件路径
        """
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        self.clear()
        self.project_id = data.get("project_id")
        
        # 加载依赖图
        dep_data = data.get("dependency_graph", {})
        for node, attrs in dep_data.get("nodes", []):
            self.dependency_graph.add_node(node, **attrs)
        for source, target, attrs in dep_data.get("edges", []):
            self.dependency_graph.add_edge(source, target, **attrs)
        
        # 加载调用图
        call_data = data.get("call_graph", {})
        for node, attrs in call_data.get("nodes", []):
            self.call_graph.add_node(node, **attrs)
        for source, target, attrs in call_data.get("edges", []):
            self.call_graph.add_edge(source, target, **attrs)
    
    def export_to_graphviz(self, graph_type: str = "dependency") -> str:
        """
        功能描述: 导出为Graphviz DOT格式
        Args:
            graph_type: 图类型 (dependency/call)
        Returns:
            str: DOT格式字符串
        """
        graph = self.dependency_graph if graph_type == "dependency" else self.call_graph
        
        try:
            from networkx.drawing.nx_pydot import to_pydot
            pydot_graph = to_pydot(graph)
            return pydot_graph.to_string()
        except ImportError:
            # 手动生成DOT格式
            lines = ["digraph G {"]
            lines.append("  rankdir=LR;")
            lines.append("  node [shape=box];")
            
            for node in graph.nodes():
                # 简化节点名称
                label = Path(node).name if "/" in node or "\\" in node else node
                lines.append(f'  "{node}" [label="{label}"];')
            
            for source, target in graph.edges():
                lines.append(f'  "{source}" -> "{target}";')
            
            lines.append("}")
            return "\n".join(lines)