"""搜索引擎测试"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from codegraph_lite.models import Node, NodeType, EdgeType, CodeGraph
from codegraph_lite.search.engine import SearchEngine
from codegraph_lite.search.indexer import SearchIndexer


class TestSearchIndexer(unittest.TestCase):
    """搜索索引测试"""

    def _create_test_graph(self) -> CodeGraph:
        """创建测试图谱"""
        graph = CodeGraph()
        graph.add_node(Node("a:hello:1", "hello", NodeType.FUNCTION, "a.py",
                            source_code="def hello(name):\n    print(f'Hello {name}')"))
        graph.add_node(Node("a:goodbye:5", "goodbye", NodeType.FUNCTION, "a.py",
                            source_code="def goodbye(name):\n    print(f'Goodbye {name}')"))
        graph.add_node(Node("a:Greeter:10", "Greeter", NodeType.CLASS, "a.py",
                            source_code="class Greeter:\n    pass"))
        graph.add_node(Node("b:util:1", "calculate", NodeType.FUNCTION, "b.py",
                            source_code="def calculate(x, y):\n    return x + y"))
        return graph

    def test_build_index(self):
        """测试索引构建"""
        graph = self._create_test_graph()
        indexer = SearchIndexer(graph)
        indexer.build_index()
        self.assertGreater(indexer.get_total_docs(), 0)

    def test_search_terms(self):
        """测试词搜索"""
        graph = self._create_test_graph()
        indexer = SearchIndexer(graph)
        indexer.build_index()

        results = indexer.search_terms("hello")
        self.assertGreater(len(results), 0)

    def test_idf(self):
        """测试IDF计算"""
        graph = self._create_test_graph()
        indexer = SearchIndexer(graph)
        indexer.build_index()

        idf = indexer.get_idf("hello")
        self.assertGreater(idf, 0)


class TestSearchEngine(unittest.TestCase):
    """搜索引擎测试"""

    def _create_test_graph(self) -> CodeGraph:
        """创建测试图谱"""
        graph = CodeGraph()
        graph.add_node(Node("a:hello:1", "hello", NodeType.FUNCTION, "a.py",
                            source_code="def hello(name):\n    print(f'Hello {name}')"))
        graph.add_node(Node("a:goodbye:5", "goodbye", NodeType.FUNCTION, "a.py",
                            source_code="def goodbye(name):\n    print(f'Goodbye {name}')"))
        graph.add_node(Node("a:Greeter:10", "Greeter", NodeType.CLASS, "a.py",
                            source_code="class Greeter:\n    def greet(self):\n        pass"))
        graph.add_node(Node("b:calculate:1", "calculate", NodeType.FUNCTION, "b.py",
                            source_code="def calculate(x, y):\n    return x + y"))
        return graph

    def test_search_by_name(self):
        """测试按名称搜索"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search("hello")
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["name"], "hello")

    def test_search_by_content(self):
        """测试按内容搜索"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search("print")
        self.assertGreater(len(results), 0)

    def test_search_by_type(self):
        """测试按类型搜索"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search_by_type("Class")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Greeter")

    def test_search_by_file(self):
        """测试按文件搜索"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search_by_file("a.py")
        self.assertEqual(len(results), 3)

    def test_search_with_type_filter(self):
        """测试带类型过滤的搜索"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search("hello", node_types=["Function"])
        self.assertGreater(len(results), 0)

    def test_empty_query(self):
        """测试空查询"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search("")
        self.assertEqual(len(results), 0)

    def test_no_results(self):
        """测试无结果"""
        graph = self._create_test_graph()
        engine = SearchEngine(graph)
        results = engine.search("xyznonexistent")
        self.assertEqual(len(results), 0)


if __name__ == "__main__":
    unittest.main()
