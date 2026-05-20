"""图谱分析器

提供代码图谱的统计分析功能，包括复杂度、耦合度、内聚度、依赖深度等。
"""

import math
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from codegraph_lite.models import CodeGraph, EdgeType, NodeType


class GraphAnalyzer:
    """图谱分析器，计算各种代码度量指标"""

    def __init__(self, graph: CodeGraph):
        """初始化分析器

        Args:
            graph: 要分析的代码图谱
        """
        self.graph = graph

    def get_overview(self) -> Dict:
        """获取项目概览统计

        Returns:
            包含各类统计信息的字典
        """
        stats = {
            "total_nodes": self.graph.node_count(),
            "total_edges": self.graph.edge_count(),
            "files": set(),
            "languages": set(),
            "node_types": defaultdict(int),
            "edge_types": defaultdict(int),
            "total_complexity": 0,
            "avg_complexity": 0.0,
            "complex_functions": 0,
        }

        complexity_sum = 0
        complexity_count = 0

        for node in self.graph.nodes.values():
            stats["files"].add(node.file_path)
            stats["node_types"][node.node_type.value] += 1

            # 提取语言
            ext = node.file_path.rsplit(".", 1)[-1] if "." in node.file_path else ""
            if ext:
                stats["languages"].add(ext)

            # 统计复杂度
            complexity = node.metadata.get("complexity", 0)
            if complexity > 0:
                complexity_sum += complexity
                complexity_count += 1
                if complexity > 10:
                    stats["complex_functions"] += 1

        for edge in self.graph.edges:
            stats["edge_types"][edge.edge_type.value] += 1

        stats["files"] = sorted(stats["files"])
        stats["languages"] = sorted(stats["languages"])
        stats["node_types"] = dict(stats["node_types"])
        stats["edge_types"] = dict(stats["edge_types"])
        stats["avg_complexity"] = (
            round(complexity_sum / complexity_count, 2)
            if complexity_count > 0 else 0.0
        )
        stats["total_complexity"] = complexity_sum

        return stats

    def get_file_stats(self) -> Dict[str, Dict]:
        """获取每个文件的统计信息

        Returns:
            文件路径到统计信息的映射
        """
        file_stats: Dict[str, Dict] = {}

        for node in self.graph.nodes.values():
            fp = node.file_path
            if fp not in file_stats:
                file_stats[fp] = {
                    "node_count": 0,
                    "functions": 0,
                    "classes": 0,
                    "imports": 0,
                    "total_complexity": 0,
                }

            file_stats[fp]["node_count"] += 1
            if node.node_type == NodeType.FUNCTION or node.node_type == NodeType.METHOD:
                file_stats[fp]["functions"] += 1
                file_stats[fp]["total_complexity"] += node.metadata.get("complexity", 0)
            elif node.node_type == NodeType.CLASS:
                file_stats[fp]["classes"] += 1
            elif node.node_type == NodeType.IMPORT:
                file_stats[fp]["imports"] += 1

        return file_stats

    def compute_coupling(self) -> Dict[str, float]:
        """计算模块间耦合度

        使用传入耦合（Afferent Coupling）和传出耦合（Efferent Coupling）来衡量。
        传入耦合 = 被其他模块引用的次数
        传出耦合 = 引用其他模块的次数

        Returns:
            文件路径到耦合度值的映射
        """
        file_ca: Dict[str, int] = defaultdict(int)  # 传入耦合
        file_ce: Dict[str, int] = defaultdict(int)  # 传出耦合

        for edge in self.graph.edges:
            if edge.edge_type not in (EdgeType.IMPORTS, EdgeType.CALLS, EdgeType.REFERENCES):
                continue

            source_node = self.graph.get_node(edge.source_id)
            target_node = self.graph.get_node(edge.target_id)
            if not source_node or not target_node:
                continue

            # 跨文件的关系才计入耦合
            if source_node.file_path != target_node.file_path:
                file_ce[source_node.file_path] += 1
                file_ca[target_node.file_path] += 1

        # 计算不稳定性 = Ce / (Ca + Ce)
        result = {}
        all_files = set(file_ca.keys()) | set(file_ce.keys())
        for fp in all_files:
            ca = file_ca.get(fp, 0)
            ce = file_ce.get(fp, 0)
            total = ca + ce
            instability = ce / total if total > 0 else 0.0
            result[fp] = {
                "afferent_coupling": ca,
                "efferent_coupling": ce,
                "instability": round(instability, 4),
            }

        return result

    def compute_dependency_depth(self) -> Dict[str, int]:
        """计算每个模块的依赖深度

        依赖深度 = 从该模块出发的最长依赖链长度。

        Returns:
            文件路径到依赖深度的映射
        """
        # 构建文件级别的依赖图
        file_deps: Dict[str, set] = defaultdict(set)
        for edge in self.graph.edges:
            if edge.edge_type not in (EdgeType.IMPORTS, EdgeType.CALLS):
                continue

            source_node = self.graph.get_node(edge.source_id)
            target_node = self.graph.get_node(edge.target_id)
            if not source_node or not target_node:
                continue

            if source_node.file_path != target_node.file_path:
                file_deps[source_node.file_path].add(target_node.file_path)

        # 计算每个文件的最大依赖深度（DFS）
        depths: Dict[str, int] = {}
        visited: Dict[str, bool] = {}

        def dfs(file_path: str) -> int:
            """递归计算依赖深度"""
            if file_path in depths:
                return depths[file_path]
            if file_path in visited:
                return 0  # 循环依赖

            visited[file_path] = True
            max_depth = 0

            for dep in file_deps.get(file_path, set()):
                depth = dfs(dep)
                max_depth = max(max_depth, depth + 1)

            visited[file_path] = False
            depths[file_path] = max_depth
            return max_depth

        for fp in file_deps:
            dfs(fp)

        # 补充没有依赖的文件
        for node in self.graph.nodes.values():
            if node.file_path not in depths:
                depths[node.file_path] = 0

        return depths

    def get_hotspots(self, top_n: int = 10) -> List[Dict]:
        """获取代码热点（最复杂的函数/方法）

        Args:
            top_n: 返回前N个热点

        Returns:
            按复杂度排序的热点列表
        """
        hotspots = []
        for node in self.graph.nodes.values():
            if node.node_type in (NodeType.FUNCTION, NodeType.METHOD):
                complexity = node.metadata.get("complexity", 0)
                if complexity > 0:
                    hotspots.append({
                        "name": node.name,
                        "type": node.node_type.value,
                        "file": node.file_path,
                        "line": node.line_start,
                        "complexity": complexity,
                        "lines": node.line_end - node.line_start + 1,
                    })

        hotspots.sort(key=lambda x: x["complexity"], reverse=True)
        return hotspots[:top_n]

    def get_most_connected(self, top_n: int = 10) -> List[Dict]:
        """获取连接最多的节点（中心性分析）

        Args:
            top_n: 返回前N个节点

        Returns:
            按连接数排序的节点列表
        """
        connection_count: Dict[str, int] = defaultdict(int)
        for edge in self.graph.edges:
            connection_count[edge.source_id] += 1
            connection_count[edge.target_id] += 1

        result = []
        for node_id, count in connection_count.items():
            node = self.graph.get_node(node_id)
            if node:
                result.append({
                    "name": node.name,
                    "type": node.node_type.value,
                    "file": node.file_path,
                    "connections": count,
                })

        result.sort(key=lambda x: x["connections"], reverse=True)
        return result[:top_n]
