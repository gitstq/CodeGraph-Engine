"""搜索索引构建器

构建倒排索引，支持TF-IDF计算。
"""

import math
import re
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

from codegraph_lite.models import CodeGraph, Node


class SearchIndexer:
    """搜索索引构建器

    构建倒排索引并计算IDF值，为搜索引擎提供数据支持。
    """

    def __init__(self, graph: CodeGraph):
        """初始化索引器

        Args:
            graph: 代码图谱
        """
        self.graph = graph
        self._inverted_index: Dict[str, Set[str]] = defaultdict(set)  # term -> node_ids
        self._term_freq: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))  # node_id -> term -> count
        self._doc_len: Dict[str, int] = {}  # node_id -> 文档长度
        self._avg_doc_len: float = 0.0
        self._idf: Dict[str, float] = {}  # term -> IDF值
        self._total_docs: int = 0

    def build_index(self) -> None:
        """构建搜索索引"""
        self._inverted_index.clear()
        self._term_freq.clear()
        self._doc_len.clear()
        self._idf.clear()

        nodes = list(self.graph.nodes.values())
        self._total_docs = len(nodes)

        if self._total_docs == 0:
            return

        total_len = 0

        for node in nodes:
            # 组合文本：名称 + 类型 + 源代码 + 元数据
            text = self._node_to_text(node)
            terms = self._tokenize(text)

            self._doc_len[node.id] = len(terms)
            total_len += len(terms)

            # 计算词频
            term_count: Dict[str, int] = defaultdict(int)
            for term in terms:
                term_count[term] += 1
                self._inverted_index[term].add(node.id)

            self._term_freq[node.id] = dict(term_count)

        self._avg_doc_len = total_len / self._total_docs if self._total_docs > 0 else 0.0

        # 计算IDF
        for term, doc_ids in self._inverted_index.items():
            df = len(doc_ids)
            self._idf[term] = math.log(
                (self._total_docs - df + 0.5) / (df + 0.5) + 1.0
            )

    def get_idf(self, term: str) -> float:
        """获取词的IDF值

        Args:
            term: 词语

        Returns:
            IDF值
        """
        return self._idf.get(term, 0.0)

    def get_tf(self, node_id: str, term: str) -> int:
        """获取词在文档中的词频

        Args:
            node_id: 节点ID
            term: 词语

        Returns:
            词频
        """
        return self._term_freq.get(node_id, {}).get(term, 0)

    def get_doc_length(self, node_id: str) -> int:
        """获取文档长度

        Args:
            node_id: 节点ID

        Returns:
            文档长度（词数）
        """
        return self._doc_len.get(node_id, 0)

    def get_avg_doc_length(self) -> float:
        """获取平均文档长度"""
        return self._avg_doc_len

    def get_total_docs(self) -> int:
        """获取文档总数"""
        return self._total_docs

    def search_terms(self, term: str) -> Set[str]:
        """搜索包含指定词的文档ID集合

        Args:
            term: 搜索词

        Returns:
            匹配的节点ID集合
        """
        # 精确匹配
        if term in self._inverted_index:
            return self._inverted_index[term]

        # 模糊匹配：查找以该词开头的所有词
        result: Set[str] = set()
        for indexed_term, doc_ids in self._inverted_index.items():
            if indexed_term.startswith(term) or term.startswith(indexed_term):
                result.update(doc_ids)

        return result

    def _node_to_text(self, node: Node) -> str:
        """将节点转换为可搜索的文本

        Args:
            node: 节点

        Returns:
            组合后的文本
        """
        parts = [
            node.name,
            node.node_type.value,
            node.source_code,
        ]

        # 添加元数据文本
        for key, value in node.metadata.items():
            if isinstance(value, str):
                parts.append(value)
            elif isinstance(value, list):
                parts.extend(str(v) for v in value)
            elif isinstance(value, (int, float)):
                parts.append(str(value))

        return " ".join(parts)

    def _tokenize(self, text: str) -> List[str]:
        """文本分词

        将文本拆分为小写词元，支持驼峰命名和下划线命名的拆分。

        Args:
            text: 输入文本

        Returns:
            词元列表
        """
        # 转小写
        text = text.lower()

        # 拆分驼峰命名（如 camelCase -> camel case）
        text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
        text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", text)

        # 拆分下划线和连字符
        text = text.replace("_", " ").replace("-", " ")

        # 提取单词（字母数字）
        tokens = re.findall(r"[a-z0-9]+", text)

        # 过滤过短的词和停用词
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "must", "shall",
            "can", "to", "of", "in", "for", "on", "with", "at", "by",
            "from", "as", "into", "through", "during", "before", "after",
            "and", "but", "or", "nor", "not", "so", "yet", "both",
            "either", "neither", "each", "every", "all", "any", "few",
            "more", "most", "other", "some", "such", "no", "only",
            "own", "same", "than", "too", "very", "just", "because",
            "if", "then", "else", "when", "where", "how", "what",
            "which", "who", "whom", "this", "that", "these", "those",
        }

        return [t for t in tokens if len(t) > 1 and t not in stop_words]
