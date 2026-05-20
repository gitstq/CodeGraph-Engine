"""ASCII图谱可视化

将代码图谱以ASCII字符画的形式输出到终端。
"""

import os
from collections import defaultdict
from typing import Dict, List, Optional, Set

from codegraph_lite.models import CodeGraph, EdgeType, Node, NodeType


class GraphVisualizer:
    """ASCII图谱可视化器"""

    # 节点类型对应的符号
    NODE_SYMBOLS = {
        NodeType.FUNCTION: "[F]",
        NodeType.METHOD: "[M]",
        NodeType.CLASS: "[C]",
        NodeType.MODULE: "[=]",
        NodeType.STRUCT: "[S]",
        NodeType.INTERFACE: "[I]",
        NodeType.TRAIT: "[T]",
        NodeType.IMPORT: "[>]",
        NodeType.VARIABLE: "[V]",
        NodeType.ANNOTATION: "[@]",
    }

    # 边类型对应的符号
    EDGE_SYMBOLS = {
        EdgeType.CALLS: "-->",
        EdgeType.INHERITS: "-|>",
        EdgeType.IMPORTS: "-+>",
        EdgeType.CONTAINS: "-#>",
        EdgeType.REFERENCES: "-.>",
        EdgeType.IMPLEMENTS: "-~>",
        EdgeType.EMBEDS: "-@>",
    }

    def __init__(self, graph: CodeGraph):
        """初始化可视化器

        Args:
            graph: 要可视化的代码图谱
        """
        self.graph = graph

    def visualize_node(self, node_name: str, max_depth: int = 2) -> str:
        """可视化指定节点及其关系

        Args:
            node_name: 节点名称（模糊匹配）
            max_depth: 最大遍历深度

        Returns:
            ASCII可视化字符串
        """
        # 查找匹配的节点
        target = self._find_node_by_name(node_name)
        if not target:
            return f"未找到节点: {node_name}"

        lines = []
        lines.append("=" * 60)
        lines.append(f"  节点: {target.name} ({target.node_type.value})")
        lines.append(f"  文件: {os.path.basename(target.file_path)}:{target.line_start}")
        lines.append("=" * 60)

        # 显示源代码
        if target.source_code:
            lines.append("")
            lines.append("  源代码:")
            lines.append("-" * 40)
            for code_line in target.source_code.split("\n")[:15]:
                lines.append(f"  {code_line}")
            if len(target.source_code.split("\n")) > 15:
                lines.append("  ... (已截断)")
            lines.append("-" * 40)

        # 显示关系
        lines.append("")
        lines.append("  关系图谱:")
        lines.append("-" * 40)

        visited: Set[str] = {target.id}
        self._render_relations(target.id, lines, visited, max_depth, 0, "")

        lines.append("-" * 40)

        # 显示元数据
        if target.metadata:
            lines.append("")
            lines.append("  元数据:")
            for key, value in target.metadata.items():
                lines.append(f"    {key}: {value}")

        return "\n".join(lines)

    def visualize_overview(self) -> str:
        """可视化项目概览

        Returns:
            ASCII概览字符串
        """
        lines = []
        lines.append("=" * 60)
        lines.append("  CodeGraph-Lite 项目概览")
        lines.append("=" * 60)

        # 按文件分组统计
        file_nodes: Dict[str, List[Node]] = defaultdict(list)
        for node in self.graph.nodes.values():
            file_nodes[node.file_path].append(node)

        for file_path, nodes in sorted(file_nodes.items()):
            basename = os.path.basename(file_path)
            lines.append("")
            lines.append(f"  [{basename}]")

            # 按类型分组
            type_groups: Dict[str, List[Node]] = defaultdict(list)
            for node in nodes:
                type_groups[node.node_type.value].append(node)

            for node_type, type_nodes in sorted(type_groups.items()):
                symbol = self.NODE_SYMBOLS.get(
                    NodeType(node_type), "[?]"
                )
                names = [n.name for n in type_nodes[:8]]
                suffix = f" ... (+{len(type_nodes) - 8})" if len(type_nodes) > 8 else ""
                lines.append(f"    {symbol} {', '.join(names)}{suffix}")

        # 统计摘要
        lines.append("")
        lines.append("=" * 60)
        lines.append(f"  总节点: {self.graph.node_count()}  |  总边: {self.graph.edge_count()}")

        return "\n".join(lines)

    def _find_node_by_name(self, name: str) -> Optional[Node]:
        """根据名称查找节点（支持模糊匹配）

        Args:
            name: 节点名称

        Returns:
            匹配的节点，未找到返回None
        """
        # 精确匹配
        for node in self.graph.nodes.values():
            if node.name == name:
                return node

        # 模糊匹配（包含关系）
        for node in self.graph.nodes.values():
            if name.lower() in node.name.lower():
                return node

        return None

    def _render_relations(
        self,
        node_id: str,
        lines: List[str],
        visited: Set[str],
        max_depth: int,
        current_depth: int,
        prefix: str,
    ) -> None:
        """递归渲染节点关系

        Args:
            node_id: 当前节点ID
            lines: 输出行列表
            visited: 已访问节点集合
            max_depth: 最大深度
            current_depth: 当前深度
            prefix: 行前缀（用于缩进）
        """
        if current_depth >= max_depth:
            return

        node = self.graph.get_node(node_id)
        if not node:
            return

        # 获取所有相关边
        edges = self.graph.get_edges_for(node_id)

        # 按类型分组
        outgoing: Dict[EdgeType, List[str]] = defaultdict(list)
        incoming: Dict[EdgeType, List[str]] = defaultdict(list)

        for edge in edges:
            if edge.source_id == node_id:
                target = self.graph.get_node(edge.target_id)
                if target and edge.target_id not in visited:
                    outgoing[edge.edge_type].append(edge.target_id)
            else:
                source = self.graph.get_node(edge.source_id)
                if source and edge.source_id not in visited:
                    incoming[edge.edge_type].append(edge.source_id)

        # 渲染传出关系
        for edge_type, target_ids in outgoing.items():
            symbol = self.EDGE_SYMBOLS.get(edge_type, "-->")
            for tid in target_ids:
                target = self.graph.get_node(tid)
                if not target:
                    continue

                visited.add(tid)
                type_symbol = self.NODE_SYMBOLS.get(target.node_type, "[?]")
                lines.append(
                    f"  {prefix}{symbol} {type_symbol} {target.name}"
                    f" ({target.node_type.value})"
                )

                # 递归渲染子节点
                new_prefix = prefix + "      "
                self._render_relations(
                    tid, lines, visited, max_depth,
                    current_depth + 1, new_prefix,
                )

        # 渲染传入关系
        for edge_type, source_ids in incoming.items():
            symbol = self.EDGE_SYMBOLS.get(edge_type, "<--")
            # 反转箭头方向
            reversed_symbol = symbol[::-1]
            for sid in source_ids:
                source = self.graph.get_node(sid)
                if not source:
                    continue

                visited.add(sid)
                type_symbol = self.NODE_SYMBOLS.get(source.node_type, "[?]")
                lines.append(
                    f"  {prefix}{reversed_symbol} {type_symbol} {source.name}"
                    f" ({source.node_type.value})"
                )
