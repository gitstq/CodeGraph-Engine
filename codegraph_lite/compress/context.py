"""上下文压缩器

给定查询，从图谱中提取最相关的代码片段，按相关性排序，
控制总token数在指定范围内，输出可直接粘贴到LLM对话中的优化上下文。
"""

import os
from typing import Dict, List, Optional, Set, Tuple

from codegraph_lite.compress.tokenizer import Tokenizer
from codegraph_lite.models import CodeGraph, EdgeType, Node, NodeType


class ContextCompressor:
    """上下文压缩器，为LLM优化代码上下文"""

    def __init__(self, graph: CodeGraph):
        """初始化压缩器

        Args:
            graph: 代码图谱
        """
        self.graph = graph
        self.tokenizer = Tokenizer

    def compress(
        self,
        query: str,
        max_tokens: int = 4096,
        include_metadata: bool = True,
    ) -> str:
        """根据查询压缩代码上下文

        Args:
            query: 查询文本（如函数名、类名、功能描述）
            max_tokens: 最大token数限制
            include_metadata: 是否包含元数据（文件路径、行号等）

        Returns:
            压缩后的代码上下文字符串
        """
        # 1. 搜索相关节点
        scored_nodes = self._score_nodes(query)

        # 2. 选择节点（贪心算法，在token预算内选择最相关的）
        selected = self._select_nodes(scored_nodes, max_tokens, include_metadata)

        # 3. 格式化输出
        return self._format_context(selected, include_metadata)

    def _score_nodes(self, query: str) -> List[Tuple[Node, float]]:
        """对图谱中的节点按与查询的相关性打分

        评分规则：
        - 名称完全匹配: 100分
        - 名称包含查询: 80分
        - 查询包含名称: 60分
        - 源代码包含查询: 40分
        - 邻居节点匹配加分: 20分
        - 类型权重: 函数/类 > 变量 > 导入

        Args:
            query: 查询文本

        Returns:
            (节点, 分数)列表，按分数降序排列
        """
        query_lower = query.lower()
        results: List[Tuple[Node, float]] = []

        # 类型权重
        type_weights = {
            NodeType.FUNCTION: 1.5,
            NodeType.METHOD: 1.5,
            NodeType.CLASS: 1.3,
            NodeType.INTERFACE: 1.2,
            NodeType.STRUCT: 1.2,
            NodeType.TRAIT: 1.2,
            NodeType.MODULE: 0.8,
            NodeType.VARIABLE: 0.6,
            NodeType.IMPORT: 0.3,
            NodeType.ANNOTATION: 0.4,
        }

        for node in self.graph.nodes.values():
            score = 0.0
            name_lower = node.name.lower()

            # 名称匹配评分
            if name_lower == query_lower:
                score += 100
            elif query_lower in name_lower:
                score += 80
            elif name_lower in query_lower:
                score += 60

            # 源代码匹配评分
            if query_lower in node.source_code.lower():
                score += 40

            # 元数据匹配
            for key, value in node.metadata.items():
                if isinstance(value, str) and query_lower in value.lower():
                    score += 20
                elif isinstance(value, list):
                    for item in value:
                        if isinstance(item, str) and query_lower in item.lower():
                            score += 15

            # 邻居匹配加分
            neighbors = self.graph.get_neighbors(node.id)
            for neighbor in neighbors:
                if query_lower in neighbor.name.lower():
                    score += 20

            if score > 0:
                # 应用类型权重
                weight = type_weights.get(node.node_type, 1.0)
                score *= weight
                results.append((node, score))

        # 按分数降序排列
        results.sort(key=lambda x: x[1], reverse=True)
        return results

    def _select_nodes(
        self,
        scored_nodes: List[Tuple[Node, float]],
        max_tokens: int,
        include_metadata: bool,
    ) -> List[Tuple[Node, float]]:
        """在token预算内选择最相关的节点

        使用贪心算法：每次选择能放入预算中分数最高的节点。
        同时考虑依赖关系，自动包含被调用函数的签名。

        Args:
            scored_nodes: 评分后的节点列表
            max_tokens: 最大token数
            include_metadata: 是否包含元数据

        Returns:
            选中的节点列表
        """
        selected: List[Tuple[Node, float]] = []
        selected_ids: Set[str] = set()
        used_tokens = 0

        # 预留元数据token
        overhead = 100 if include_metadata else 20

        for node, score in scored_nodes:
            if node.id in selected_ids:
                continue

            # 估算该节点需要的token数
            node_tokens = self._estimate_node_tokens(node, include_metadata)

            if used_tokens + node_tokens + overhead <= max_tokens:
                selected.append((node, score))
                selected_ids.add(node.id)
                used_tokens += node_tokens

                # 自动包含直接依赖（仅签名，不包含完整代码）
                if used_tokens < max_tokens * 0.8:
                    deps = self._get_dependency_signatures(node)
                    for dep in deps:
                        if dep.id not in selected_ids:
                            dep_tokens = self._estimate_node_tokens(
                                dep, include_metadata, signature_only=True,
                            )
                            if used_tokens + dep_tokens + overhead <= max_tokens:
                                selected.append((dep, score * 0.5))
                                selected_ids.add(dep.id)
                                used_tokens += dep_tokens

        return selected

    def _get_dependency_signatures(self, node: Node) -> List[Node]:
        """获取节点的直接依赖（仅签名）

        Args:
            node: 目标节点

        Returns:
            依赖节点列表
        """
        deps = []
        for edge in self.graph.get_edges_for(node.id):
            if edge.edge_type in (EdgeType.CALLS, EdgeType.REFERENCES):
                dep_id = edge.target_id if edge.source_id == node.id else edge.source_id
                dep_node = self.graph.get_node(dep_id)
                if dep_node:
                    deps.append(dep_node)
        return deps[:5]  # 限制依赖数量

    def _estimate_node_tokens(
        self,
        node: Node,
        include_metadata: bool,
        signature_only: bool = False,
    ) -> int:
        """估算节点输出所需的token数

        Args:
            node: 节点
            include_metadata: 是否包含元数据
            signature_only: 是否仅输出签名

        Returns:
            估算的token数
        """
        if signature_only:
            # 仅签名：取源代码的第一行
            first_line = node.source_code.split("\n")[0] if node.source_code else node.name
            tokens = self.tokenizer.count_tokens(first_line)
            if include_metadata:
                tokens += self.tokenizer.count_tokens(
                    f"// {node.file_path}:{node.line_start}"
                )
            return tokens + 5  # 额外开销

        tokens = self.tokenizer.count_tokens(node.source_code)
        if include_metadata:
            tokens += self.tokenizer.count_tokens(
                f"// File: {node.file_path}, Lines: {node.line_start}-{node.line_end}"
            )
        return tokens + 10

    def _format_context(
        self,
        selected: List[Tuple[Node, float]],
        include_metadata: bool,
    ) -> str:
        """格式化选中的节点为可读的上下文

        Args:
            selected: 选中的节点列表
            include_metadata: 是否包含元数据

        Returns:
            格式化后的上下文字符串
        """
        if not selected:
            return "// 未找到相关代码"

        parts = []
        parts.append("```")
        parts.append("// CodeGraph-Lite 上下文压缩输出")
        parts.append(f"// 包含 {len(selected)} 个代码片段")
        parts.append("")

        for i, (node, score) in enumerate(selected):
            if include_metadata:
                parts.append(f"// [{i + 1}] {node.node_type.value}: {node.name}")
                parts.append(f"// 文件: {node.file_path}")
                parts.append(f"// 行号: {node.line_start}-{node.line_end}")
                parts.append(f"// 相关度: {score:.1f}")
                parts.append("// " + "-" * 40)

            if node.source_code:
                parts.append(node.source_code)
            else:
                parts.append(f"{node.node_type.value} {node.name}")

            parts.append("")

        parts.append("```")
        return "\n".join(parts)
