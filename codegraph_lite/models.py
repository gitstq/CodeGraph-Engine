"""CodeGraph-Lite 数据模型定义

定义图谱中的节点、边、图谱等核心数据结构。
"""

from enum import Enum
from typing import Dict, List, Optional, Any


class NodeType(Enum):
    """节点类型枚举"""
    FUNCTION = "Function"      # 函数
    CLASS = "Class"            # 类
    MODULE = "Module"          # 模块/文件
    VARIABLE = "Variable"      # 变量
    IMPORT = "Import"          # 导入
    INTERFACE = "Interface"    # 接口
    STRUCT = "Struct"          # 结构体
    TRAIT = "Trait"            # 特征
    METHOD = "Method"          # 方法
    ANNOTATION = "Annotation"  # 注解


class EdgeType(Enum):
    """边类型枚举，表示节点间的关系"""
    CALLS = "CALLS"                # 调用关系
    INHERITS = "INHERITS"          # 继承关系
    IMPORTS = "IMPORTS"            # 导入关系
    CONTAINS = "CONTAINS"          # 包含关系（如类包含方法）
    REFERENCES = "REFERENCES"      # 引用关系
    IMPLEMENTS = "IMPLEMENTS"      # 实现关系
    EMBEDS = "EMBEDS"              # 嵌入关系（Go的struct嵌入）


class Node:
    """图谱节点，代表代码中的一个实体"""

    def __init__(
        self,
        node_id: str,
        name: str,
        node_type: NodeType,
        file_path: str,
        line_start: int = 0,
        line_end: int = 0,
        source_code: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化节点

        Args:
            node_id: 节点唯一标识符
            name: 实体名称
            node_type: 节点类型
            file_path: 所在文件路径
            line_start: 起始行号
            line_end: 结束行号
            source_code: 源代码片段
            metadata: 额外元数据（如参数列表、返回类型等）
        """
        self.id = node_id
        self.name = name
        self.node_type = node_type
        self.file_path = file_path
        self.line_start = line_start
        self.line_end = line_end
        self.source_code = source_code
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "type": self.node_type.value,
            "file_path": self.file_path,
            "line_start": self.line_start,
            "line_end": self.line_end,
            "source_code": self.source_code,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Node":
        """从字典反序列化"""
        return cls(
            node_id=data["id"],
            name=data["name"],
            node_type=NodeType(data["type"]),
            file_path=data["file_path"],
            line_start=data.get("line_start", 0),
            line_end=data.get("line_end", 0),
            source_code=data.get("source_code", ""),
            metadata=data.get("metadata", {}),
        )

    def __repr__(self) -> str:
        return f"Node({self.name}, {self.node_type.value}, {self.file_path})"


class Edge:
    """图谱边，代表两个节点之间的关系"""

    def __init__(
        self,
        source_id: str,
        target_id: str,
        edge_type: EdgeType,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """初始化边

        Args:
            source_id: 源节点ID
            target_id: 目标节点ID
            edge_type: 边类型
            metadata: 额外元数据
        """
        self.source_id = source_id
        self.target_id = target_id
        self.edge_type = edge_type
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            "source": self.source_id,
            "target": self.target_id,
            "type": self.edge_type.value,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Edge":
        """从字典反序列化"""
        return cls(
            source_id=data["source"],
            target_id=data["target"],
            edge_type=EdgeType(data["type"]),
            metadata=data.get("metadata", {}),
        )

    def __repr__(self) -> str:
        return f"Edge({self.source_id} -[{self.edge_type.value}]-> {self.target_id})"


class CodeGraph:
    """代码语义图谱，存储所有节点和边"""

    def __init__(self):
        """初始化空图谱"""
        self.nodes: Dict[str, Node] = {}
        self.edges: List[Edge] = []

    def add_node(self, node: Node) -> None:
        """添加节点，若已存在则跳过"""
        if node.id not in self.nodes:
            self.nodes[node.id] = node

    def add_edge(self, edge: Edge) -> None:
        """添加边，自动去重"""
        for existing in self.edges:
            if (existing.source_id == edge.source_id
                    and existing.target_id == edge.target_id
                    and existing.edge_type == edge.edge_type):
                return
        self.edges.append(edge)

    def get_node(self, node_id: str) -> Optional[Node]:
        """根据ID获取节点"""
        return self.nodes.get(node_id)

    def get_edges_for(self, node_id: str) -> List[Edge]:
        """获取与指定节点相关的所有边"""
        return [
            e for e in self.edges
            if e.source_id == node_id or e.target_id == node_id
        ]

    def get_neighbors(self, node_id: str) -> List[Node]:
        """获取相邻节点"""
        neighbors = []
        for edge in self.get_edges_for(node_id):
            neighbor_id = (
                edge.target_id if edge.source_id == node_id
                else edge.source_id
            )
            neighbor = self.get_node(neighbor_id)
            if neighbor:
                neighbors.append(neighbor)
        return neighbors

    def get_nodes_by_type(self, node_type: NodeType) -> List[Node]:
        """按类型获取节点列表"""
        return [n for n in self.nodes.values() if n.node_type == node_type]

    def get_nodes_by_file(self, file_path: str) -> List[Node]:
        """按文件路径获取节点列表"""
        return [n for n in self.nodes.values() if n.file_path == file_path]

    def node_count(self) -> int:
        """返回节点总数"""
        return len(self.nodes)

    def edge_count(self) -> int:
        """返回边总数"""
        return len(self.edges)

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [e.to_dict() for e in self.edges],
            "stats": {
                "node_count": self.node_count(),
                "edge_count": self.edge_count(),
            },
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CodeGraph":
        """从字典反序列化"""
        graph = cls()
        for node_data in data.get("nodes", []):
            graph.add_node(Node.from_dict(node_data))
        for edge_data in data.get("edges", []):
            graph.add_edge(Edge.from_dict(edge_data))
        return graph

    def merge(self, other: "CodeGraph") -> None:
        """合并另一个图谱"""
        for node in other.nodes.values():
            self.add_node(node)
        for edge in other.edges:
            self.add_edge(edge)

    def __repr__(self) -> str:
        return f"CodeGraph(nodes={self.node_count()}, edges={self.edge_count()})"
