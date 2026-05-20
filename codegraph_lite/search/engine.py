"""搜索引擎

实现TF-IDF + BM25混合评分的代码实体搜索。
"""

import math
import re
from typing import Dict, List, Optional, Tuple

from codegraph_lite.models import CodeGraph, Node, NodeType
from codegraph_lite.search.indexer import SearchIndexer


class SearchEngine:
    """搜索引擎，支持TF-IDF + BM25混合评分"""

    # BM25参数
    K1 = 1.5   # 词频饱和参数
    B = 0.75   # 文档长度归一化参数

    def __init__(self, graph: CodeGraph):
        """初始化搜索引擎

        Args:
            graph: 代码图谱
        """
        self.graph = graph
        self.indexer = SearchIndexer(graph)
        self._index_built = False

    def search(
        self,
        query: str,
        limit: int = 20,
        node_types: Optional[List[str]] = None,
    ) -> List[Dict]:
        """搜索代码实体

        Args:
            query: 搜索查询
            limit: 返回结果数量限制
            node_types: 限定节点类型列表（如 ["Function", "Class"]）

        Returns:
            搜索结果列表，每个结果包含节点信息和评分
        """
        if not self._index_built:
            self.indexer.build_index()
            self._index_built = True

        # 分词
        query_terms = self._tokenize_query(query)
        if not query_terms:
            return []

        # 计算每个文档的BM25分数
        scores: Dict[str, float] = {}

        for term in query_terms:
            # 查找包含该词的文档
            matching_docs = self.indexer.search_terms(term)

            for doc_id in matching_docs:
                tf = self.indexer.get_tf(doc_id, term)
                idf = self.indexer.get_idf(term)
                doc_len = self.indexer.get_doc_length(doc_id)
                avg_len = self.indexer.get_avg_doc_length()

                # BM25评分
                numerator = tf * (self.K1 + 1)
                denominator = tf + self.K1 * (
                    1 - self.B + self.B * doc_len / (avg_len + 1e-10)
                )
                bm25_score = idf * numerator / (denominator + 1e-10)

                scores[doc_id] = scores.get(doc_id, 0.0) + bm25_score

        # 添加精确匹配加分
        query_lower = query.lower()
        for node_id, score in scores.items():
            node = self.graph.get_node(node_id)
            if node:
                if node.name.lower() == query_lower:
                    scores[node_id] += 50.0
                elif query_lower in node.name.lower():
                    scores[node_id] += 20.0

        # 排序
        sorted_results = sorted(scores.items(), key=lambda x: x[1], reverse=True)

        # 格式化结果
        results = []
        for node_id, score in sorted_results[:limit]:
            node = self.graph.get_node(node_id)
            if not node:
                continue

            # 类型过滤
            if node_types and node.node_type.value not in node_types:
                continue

            results.append({
                "name": node.name,
                "type": node.node_type.value,
                "file": node.file_path,
                "line": node.line_start,
                "score": round(score, 4),
                "preview": self._get_preview(node),
            })

        return results

    def search_by_type(
        self,
        node_type: str,
        limit: int = 50,
    ) -> List[Dict]:
        """按类型搜索节点

        Args:
            node_type: 节点类型名称
            limit: 返回数量限制

        Returns:
            匹配的节点列表
        """
        try:
            nt = NodeType(node_type)
        except ValueError:
            return []

        nodes = self.graph.get_nodes_by_type(nt)
        results = []
        for node in nodes[:limit]:
            results.append({
                "name": node.name,
                "type": node.node_type.value,
                "file": node.file_path,
                "line": node.line_start,
                "score": 1.0,
                "preview": self._get_preview(node),
            })
        return results

    def search_by_file(
        self,
        file_path: str,
        limit: int = 50,
    ) -> List[Dict]:
        """按文件搜索节点

        Args:
            file_path: 文件路径（支持模糊匹配）
            limit: 返回数量限制

        Returns:
            匹配的节点列表
        """
        results = []
        file_path_lower = file_path.lower()

        for node in self.graph.nodes.values():
            if file_path_lower in node.file_path.lower():
                results.append({
                    "name": node.name,
                    "type": node.node_type.value,
                    "file": node.file_path,
                    "line": node.line_start,
                    "score": 1.0,
                    "preview": self._get_preview(node),
                })

        return results[:limit]

    def _tokenize_query(self, query: str) -> List[str]:
        """分词查询文本

        Args:
            query: 查询文本

        Returns:
            词元列表
        """
        # 使用与索引器相同的分词逻辑
        text = query.lower()
        text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
        text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)
        text = text.replace("_", " ").replace("-", " ").replace(".", " ")
        tokens = re.findall(r"[a-z0-9]+", text)
        return [t for t in tokens if len(t) > 1]

    def _get_preview(self, node: Node, max_len: int = 80) -> str:
        """获取节点的预览文本

        Args:
            node: 节点
            max_len: 最大长度

        Returns:
            预览字符串
        """
        if node.source_code:
            first_line = node.source_code.split("\n")[0].strip()
            if len(first_line) > max_len:
                return first_line[:max_len] + "..."
            return first_line
        return f"{node.node_type.value} {node.name}"
