"""Markdown格式导出器

将代码图谱导出为可读性强的Markdown报告。
"""

import os
from collections import defaultdict
from typing import Optional

from codegraph_lite.models import CodeGraph, EdgeType, NodeType


class MarkdownExporter:
    """Markdown格式导出器"""

    def export(self, graph: CodeGraph, output_path: Optional[str] = None) -> str:
        """导出图谱为Markdown格式

        Args:
            graph: 代码图谱
            output_path: 输出文件路径，为None时返回字符串

        Returns:
            Markdown字符串
        """
        parts = []

        # 标题
        parts.append("# CodeGraph-Lite 分析报告")
        parts.append("")
        parts.append(f"**节点总数**: {graph.node_count()}  ")
        parts.append(f"**边总数**: {graph.edge_count()}")
        parts.append("")

        # 按文件分组
        file_nodes = defaultdict(list)
        for node in graph.nodes.values():
            file_nodes[node.file_path].append(node)

        # 文件概览
        parts.append("## 文件概览")
        parts.append("")
        parts.append("| 文件 | 函数/方法 | 类 | 导入 |")
        parts.append("|------|----------|-----|------|")

        for file_path, nodes in sorted(file_nodes.items()):
            basename = os.path.basename(file_path)
            funcs = sum(
                1 for n in nodes
                if n.node_type in (NodeType.FUNCTION, NodeType.METHOD)
            )
            classes = sum(1 for n in nodes if n.node_type == NodeType.CLASS)
            imports = sum(1 for n in nodes if n.node_type == NodeType.IMPORT)
            parts.append(f"| {basename} | {funcs} | {classes} | {imports} |")

        parts.append("")

        # 按类型列出节点
        type_names = {
            NodeType.FUNCTION: "函数",
            NodeType.METHOD: "方法",
            NodeType.CLASS: "类",
            NodeType.INTERFACE: "接口",
            NodeType.STRUCT: "结构体",
            NodeType.TRAIT: "特征",
            NodeType.MODULE: "模块",
            NodeType.IMPORT: "导入",
            NodeType.VARIABLE: "变量",
            NodeType.ANNOTATION: "注解",
        }

        for node_type in [
            NodeType.CLASS, NodeType.INTERFACE, NodeType.STRUCT,
            NodeType.TRAIT, NodeType.FUNCTION, NodeType.METHOD,
        ]:
            nodes = graph.get_nodes_by_type(node_type)
            if not nodes:
                continue

            type_label = type_names.get(node_type, node_type.value)
            parts.append(f"## {type_label}")
            parts.append("")

            for node in sorted(nodes, key=lambda n: n.name):
                parts.append(f"### `{node.name}`")
                parts.append("")
                parts.append(f"- **文件**: `{node.file_path}:{node.line_start}`")
                parts.append(f"- **行范围**: {node.line_start} - {node.line_end}")

                # 显示元数据
                if node.metadata:
                    for key, value in node.metadata.items():
                        if key == "complexity" and isinstance(value, (int, float)):
                            emoji = "🔴" if value > 10 else ("🟡" if value > 5 else "🟢")
                            parts.append(f"- **复杂度**: {emoji} {value}")
                        elif isinstance(value, list) and value:
                            parts.append(f"- **{key}**: {', '.join(str(v) for v in value)}")
                        elif value:
                            parts.append(f"- **{key}**: {value}")

                # 显示源代码
                if node.source_code:
                    parts.append("")
                    parts.append("```")
                    # 限制显示行数
                    code_lines = node.source_code.split("\n")
                    if len(code_lines) > 20:
                        parts.extend(code_lines[:10])
                        parts.append(f"// ... 省略 {len(code_lines) - 20} 行 ...")
                        parts.extend(code_lines[-10:])
                    else:
                        parts.append(node.source_code)
                    parts.append("```")

                parts.append("")

        # 关系列表
        parts.append("## 关系概览")
        parts.append("")

        edge_type_names = {
            EdgeType.CALLS: "调用",
            EdgeType.INHERITS: "继承",
            EdgeType.IMPORTS: "导入",
            EdgeType.CONTAINS: "包含",
            EdgeType.REFERENCES: "引用",
            EdgeType.IMPLEMENTS: "实现",
            EdgeType.EMBEDS: "嵌入",
        }

        for edge_type in [
            EdgeType.CALLS, EdgeType.INHERITS, EdgeType.IMPLEMENTS,
            EdgeType.REFERENCES,
        ]:
            edges = [e for e in graph.edges if e.edge_type == edge_type]
            if not edges:
                continue

            type_label = edge_type_names.get(edge_type, edge_type.value)
            parts.append(f"### {type_label}关系 ({len(edges)})")
            parts.append("")

            for edge in edges[:30]:
                source = graph.get_node(edge.source_id)
                target = graph.get_node(edge.target_id)
                if source and target:
                    parts.append(
                        f"- `{source.name}` → `{target.name}` "
                        f"({os.path.basename(source.file_path)} → "
                        f"{os.path.basename(target.file_path)})"
                    )

            if len(edges) > 30:
                parts.append(f"- ... 还有 {len(edges) - 30} 条关系")
            parts.append("")

        result = "\n".join(parts)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(result)

        return result
