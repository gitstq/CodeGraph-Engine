"""DOT格式导出器

将代码图谱导出为Graphviz兼容的DOT格式。
"""

import os
from typing import Dict, List, Optional, Set

from codegraph_lite.models import CodeGraph, EdgeType, NodeType


class DotExporter:
    """DOT格式导出器（Graphviz兼容）"""

    # 节点类型对应的形状
    NODE_SHAPES = {
        NodeType.FUNCTION: "box",
        NodeType.METHOD: "box",
        NodeType.CLASS: "ellipse",
        NodeType.MODULE: "folder",
        NodeType.STRUCT: "diamond",
        NodeType.INTERFACE: "ellipse",
        NodeType.TRAIT: "ellipse",
        NodeType.IMPORT: "note",
        NodeType.VARIABLE: "box",
        NodeType.ANNOTATION: "note",
    }

    # 节点类型对应的颜色
    NODE_COLORS = {
        NodeType.FUNCTION: "#4CAF50",
        NodeType.METHOD: "#66BB6A",
        NodeType.CLASS: "#2196F3",
        NodeType.MODULE: "#9C27B0",
        NodeType.STRUCT: "#FF9800",
        NodeType.INTERFACE: "#00BCD4",
        NodeType.TRAIT: "#009688",
        NodeType.IMPORT: "#9E9E9E",
        NodeType.VARIABLE: "#795548",
        NodeType.ANNOTATION: "#607D8B",
    }

    # 边类型对应的样式
    EDGE_STYLES = {
        EdgeType.CALLS: {"color": "#4CAF50", "style": "solid"},
        EdgeType.INHERITS: {"color": "#2196F3", "style": "bold"},
        EdgeType.IMPORTS: {"color": "#9E9E9E", "style": "dashed"},
        EdgeType.CONTAINS: {"color": "#9C27B0", "style": "dotted"},
        EdgeType.REFERENCES: {"color": "#FF9800", "style": "solid"},
        EdgeType.IMPLEMENTS: {"color": "#00BCD4", "style": "bold,dashed"},
        EdgeType.EMBEDS: {"color": "#FF5722", "style": "bold"},
    }

    def export(
        self,
        graph: CodeGraph,
        output_path: Optional[str] = None,
        include_modules: bool = False,
        include_imports: bool = False,
    ) -> str:
        """导出图谱为DOT格式

        Args:
            graph: 代码图谱
            output_path: 输出文件路径，为None时返回字符串
            include_modules: 是否包含模块节点
            include_imports: 是否包含导入节点

        Returns:
            DOT格式字符串
        """
        lines = []
        lines.append('digraph CodeGraph {')
        lines.append('  rankdir=LR;')
        lines.append('  fontname="Helvetica";')
        lines.append('  fontsize=12;')
        lines.append('  node [fontname="Helvetica", fontsize=10];')
        lines.append('  edge [fontname="Helvetica", fontsize=8];')

        # 按文件分组（子图）
        file_nodes: Dict[str, List] = {}
        for node in graph.nodes.values():
            if not include_modules and node.node_type == NodeType.MODULE:
                continue
            if not include_imports and node.node_type == NodeType.IMPORT:
                continue
            if node.file_path not in file_nodes:
                file_nodes[node.file_path] = []
            file_nodes[node.file_path].append(node)

        # 生成子图
        for file_path, nodes in sorted(file_nodes.items()):
            basename = os.path.basename(file_path)
            safe_name = self._safe_id(basename)

            lines.append(f'  subgraph cluster_{safe_name} {{')
            lines.append(f'    label="{basename}";')
            lines.append(f'    style=filled;')
            lines.append(f'    color="#ECEFF1";')

            for node in nodes:
                node_id = self._safe_id(node.id)
                shape = self.NODE_SHAPES.get(node.node_type, "box")
                color = self.NODE_COLORS.get(node.node_type, "#FFFFFF")
                label = node.name

                lines.append(
                    f'    {node_id} [shape={shape}, color="{color}", '
                    f'label="{label}"];'
                )

            lines.append('  }')

        # 生成边
        for edge in graph.edges:
            source = graph.get_node(edge.source_id)
            target = graph.get_node(edge.target_id)
            if not source or not target:
                continue

            if not include_modules and (
                source.node_type == NodeType.MODULE
                or target.node_type == NodeType.MODULE
            ):
                continue
            if not include_imports and (
                source.node_type == NodeType.IMPORT
                or target.node_type == NodeType.IMPORT
            ):
                continue

            src_id = self._safe_id(edge.source_id)
            tgt_id = self._safe_id(edge.target_id)
            style = self.EDGE_STYLES.get(edge.edge_type, {"color": "#000000", "style": "solid"})

            lines.append(
                f'  {src_id} -> {tgt_id} '
                f'[color="{style["color"]}", style="{style["style"]}"];'
            )

        lines.append('}')

        result = "\n".join(lines)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(result)

        return result

    def _safe_id(self, text: str) -> str:
        """将文本转换为DOT安全的标识符

        Args:
            text: 原始文本

        Returns:
            安全的标识符字符串
        """
        # 替换非字母数字字符为下划线
        result = ""
        for ch in text:
            if ch.isalnum() or ch == "_":
                result += ch
            else:
                result += "_"
        # 确保以字母开头
        if result and result[0].isdigit():
            result = "n" + result
        return result or "unknown"
