"""统计工具

提供代码统计相关的辅助函数。
"""

import os
from collections import defaultdict
from typing import Dict, List, Tuple

from codegraph_lite.models import CodeGraph, NodeType


class StatsCollector:
    """代码统计收集器"""

    @staticmethod
    def count_lines_of_code(file_path: str) -> Dict[str, int]:
        """统计文件的代码行数

        Args:
            file_path: 文件路径

        Returns:
            包含各类行数统计的字典
        """
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except (IOError, OSError):
            return {"total": 0, "code": 0, "comment": 0, "blank": 0}

        total = len(lines)
        code = 0
        comment = 0
        blank = 0
        in_block_comment = False

        for line in lines:
            stripped = line.strip()

            if not stripped:
                blank += 1
                continue

            if in_block_comment:
                comment += 1
                if "*/" in stripped:
                    in_block_comment = False
                continue

            if stripped.startswith("/*"):
                comment += 1
                if "*/" not in stripped[2:]:
                    in_block_comment = True
                continue

            if stripped.startswith("//") or stripped.startswith("#"):
                comment += 1
                continue

            code += 1

        return {
            "total": total,
            "code": code,
            "comment": comment,
            "blank": blank,
        }

    @staticmethod
    def format_number(n: int) -> str:
        """格式化数字，添加千位分隔符

        Args:
            n: 数字

        Returns:
            格式化后的字符串
        """
        return f"{n:,}"

    @staticmethod
    def format_percentage(value: float) -> str:
        """格式化百分比

        Args:
            value: 0-1之间的小数

        Returns:
            百分比字符串
        """
        return f"{value * 100:.1f}%"

    @staticmethod
    def get_graph_summary(graph: CodeGraph) -> str:
        """生成图谱的摘要文本

        Args:
            graph: 代码图谱

        Returns:
            摘要文本
        """
        if graph.node_count() == 0:
            return "图谱为空，未发现任何代码实体。"

        lines = []
        lines.append(f"图谱包含 {graph.node_count()} 个节点和 {graph.edge_count()} 条边。")

        # 按类型统计
        type_counts = defaultdict(int)
        file_set = set()
        for node in graph.nodes.values():
            type_counts[node.node_type.value] += 1
            file_set.add(node.file_path)

        lines.append(f"涉及 {len(file_set)} 个文件。")

        for ntype, count in sorted(type_counts.items(), key=lambda x: -x[1]):
            lines.append(f"  - {ntype}: {count}")

        return "\n".join(lines)
