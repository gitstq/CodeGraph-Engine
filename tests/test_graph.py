"""图谱模块测试

测试图谱构建、分析和可视化功能。
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from codegraph_lite.models import (
    Node, Edge, NodeType, EdgeType, CodeGraph,
)
from codegraph_lite.graph.builder import GraphBuilder
from codegraph_lite.graph.analyzer import GraphAnalyzer
from codegraph_lite.graph.visualizer import GraphVisualizer
from codegraph_lite.config import Config


class TestNode(unittest.TestCase):
    """节点测试"""

    def test_create_node(self):
        """测试节点创建"""
        node = Node(
            node_id="test:func1:1",
            name="func1",
            node_type=NodeType.FUNCTION,
            file_path="test.py",
            line_start=1,
            line_end=10,
            source_code="def func1():\n    pass",
        )
        self.assertEqual(node.name, "func1")
        self.assertEqual(node.node_type, NodeType.FUNCTION)

    def test_node_serialization(self):
        """测试节点序列化和反序列化"""
        node = Node(
            node_id="test:func1:1",
            name="func1",
            node_type=NodeType.FUNCTION,
            file_path="test.py",
            line_start=1,
            line_end=10,
            metadata={"complexity": 5},
        )
        data = node.to_dict()
        restored = Node.from_dict(data)
        self.assertEqual(restored.name, "func1")
        self.assertEqual(restored.metadata["complexity"], 5)


class TestEdge(unittest.TestCase):
    """边测试"""

    def test_create_edge(self):
        """测试边创建"""
        edge = Edge("a", "b", EdgeType.CALLS)
        self.assertEqual(edge.source_id, "a")
        self.assertEqual(edge.target_id, "b")
        self.assertEqual(edge.edge_type, EdgeType.CALLS)

    def test_edge_serialization(self):
        """测试边序列化和反序列化"""
        edge = Edge("a", "b", EdgeType.INHERITS)
        data = edge.to_dict()
        restored = Edge.from_dict(data)
        self.assertEqual(restored.edge_type, EdgeType.INHERITS)


class TestCodeGraph(unittest.TestCase):
    """图谱测试"""

    def test_add_node(self):
        """测试添加节点"""
        graph = CodeGraph()
        node = Node("test:func1:1", "func1", NodeType.FUNCTION, "test.py")
        graph.add_node(node)
        self.assertEqual(graph.node_count(), 1)

    def test_add_duplicate_node(self):
        """测试添加重复节点"""
        graph = CodeGraph()
        node1 = Node("test:func1:1", "func1", NodeType.FUNCTION, "test.py")
        node2 = Node("test:func1:1", "func1", NodeType.FUNCTION, "test.py")
        graph.add_node(node1)
        graph.add_node(node2)
        self.assertEqual(graph.node_count(), 1)

    def test_add_edge(self):
        """测试添加边"""
        graph = CodeGraph()
        graph.add_node(Node("a", "A", NodeType.FUNCTION, "a.py"))
        graph.add_node(Node("b", "B", NodeType.FUNCTION, "b.py"))
        graph.add_edge(Edge("a", "b", EdgeType.CALLS))
        self.assertEqual(graph.edge_count(), 1)

    def test_add_duplicate_edge(self):
        """测试添加重复边"""
        graph = CodeGraph()
        graph.add_node(Node("a", "A", NodeType.FUNCTION, "a.py"))
        graph.add_node(Node("b", "B", NodeType.FUNCTION, "b.py"))
        graph.add_edge(Edge("a", "b", EdgeType.CALLS))
        graph.add_edge(Edge("a", "b", EdgeType.CALLS))
        self.assertEqual(graph.edge_count(), 1)

    def test_get_neighbors(self):
        """测试获取邻居节点"""
        graph = CodeGraph()
        graph.add_node(Node("a", "A", NodeType.FUNCTION, "a.py"))
        graph.add_node(Node("b", "B", NodeType.FUNCTION, "b.py"))
        graph.add_node(Node("c", "C", NodeType.FUNCTION, "c.py"))
        graph.add_edge(Edge("a", "b", EdgeType.CALLS))
        graph.add_edge(Edge("a", "c", EdgeType.CALLS))
        neighbors = graph.get_neighbors("a")
        self.assertEqual(len(neighbors), 2)

    def test_merge(self):
        """测试图谱合并"""
        graph1 = CodeGraph()
        graph1.add_node(Node("a", "A", NodeType.FUNCTION, "a.py"))

        graph2 = CodeGraph()
        graph2.add_node(Node("b", "B", NodeType.FUNCTION, "b.py"))
        graph2.add_edge(Edge("a", "b", EdgeType.CALLS))

        graph1.merge(graph2)
        self.assertEqual(graph1.node_count(), 2)
        self.assertEqual(graph1.edge_count(), 1)

    def test_serialization(self):
        """测试图谱序列化和反序列化"""
        graph = CodeGraph()
        graph.add_node(Node("a", "A", NodeType.FUNCTION, "a.py"))
        graph.add_node(Node("b", "B", NodeType.CLASS, "b.py"))
        graph.add_edge(Edge("a", "b", EdgeType.CALLS))

        data = graph.to_dict()
        restored = CodeGraph.from_dict(data)
        self.assertEqual(restored.node_count(), 2)
        self.assertEqual(restored.edge_count(), 1)


class TestGraphBuilder(unittest.TestCase):
    """图谱构建器测试"""

    def test_build_python(self):
        """测试构建Python图谱"""
        import tempfile
        code = '''
def foo():
    bar()

def bar():
    pass
'''
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "test.py")
            with open(test_file, "w") as f:
                f.write(code)

            config = Config()
            builder = GraphBuilder(config)
            graph = builder.build(tmpdir)

            self.assertGreater(graph.node_count(), 0)

    def test_build_empty_dir(self):
        """测试构建空目录"""
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            config = Config()
            builder = GraphBuilder(config)
            graph = builder.build(tmpdir)
            self.assertEqual(graph.node_count(), 0)

    def test_build_nonexistent(self):
        """测试构建不存在的路径"""
        config = Config()
        builder = GraphBuilder(config)
        with self.assertRaises(FileNotFoundError):
            builder.build("/nonexistent/path")


class TestGraphAnalyzer(unittest.TestCase):
    """图谱分析器测试"""

    def _create_test_graph(self) -> CodeGraph:
        """创建测试图谱"""
        graph = CodeGraph()
        graph.add_node(Node("a:foo:1", "foo", NodeType.FUNCTION, "a.py",
                            metadata={"complexity": 5}))
        graph.add_node(Node("a:bar:5", "bar", NodeType.FUNCTION, "a.py",
                            metadata={"complexity": 15}))
        graph.add_node(Node("a:MyClass:10", "MyClass", NodeType.CLASS, "a.py"))
        graph.add_node(Node("b:util:1", "util", NodeType.FUNCTION, "b.py",
                            metadata={"complexity": 3}))
        graph.add_edge(Edge("a:foo:1", "a:bar:5", EdgeType.CALLS))
        graph.add_edge(Edge("a:foo:1", "b:util:1", EdgeType.CALLS))
        return graph

    def test_get_overview(self):
        """测试概览统计"""
        graph = self._create_test_graph()
        analyzer = GraphAnalyzer(graph)
        overview = analyzer.get_overview()
        self.assertEqual(overview["total_nodes"], 4)
        self.assertEqual(overview["total_edges"], 2)
        self.assertGreater(overview["avg_complexity"], 0)

    def test_get_hotspots(self):
        """测试热点检测"""
        graph = self._create_test_graph()
        analyzer = GraphAnalyzer(graph)
        hotspots = analyzer.get_hotspots()
        self.assertEqual(len(hotspots), 3)
        # 最复杂的函数应该在前面
        self.assertEqual(hotspots[0]["name"], "bar")

    def test_coupling(self):
        """测试耦合度计算"""
        graph = self._create_test_graph()
        analyzer = GraphAnalyzer(graph)
        coupling = analyzer.compute_coupling()
        self.assertIn("a.py", coupling)
        self.assertIn("b.py", coupling)


class TestGraphVisualizer(unittest.TestCase):
    """图谱可视化测试"""

    def test_visualize_node(self):
        """测试节点可视化"""
        graph = CodeGraph()
        graph.add_node(Node("a:foo:1", "foo", NodeType.FUNCTION, "a.py",
                            line_start=1, line_end=5,
                            source_code="def foo():\n    pass"))
        graph.add_node(Node("a:bar:6", "bar", NodeType.FUNCTION, "a.py",
                            line_start=6, line_end=10,
                            source_code="def bar():\n    pass"))
        graph.add_edge(Edge("a:foo:1", "a:bar:6", EdgeType.CALLS))

        viz = GraphVisualizer(graph)
        result = viz.visualize_node("foo")
        self.assertIn("foo", result)
        self.assertIn("bar", result)

    def test_visualize_nonexistent(self):
        """测试可视化不存在的节点"""
        graph = CodeGraph()
        viz = GraphVisualizer(graph)
        result = viz.visualize_node("nonexistent")
        self.assertIn("未找到", result)

    def test_visualize_overview(self):
        """测试概览可视化"""
        graph = CodeGraph()
        graph.add_node(Node("a:foo:1", "foo", NodeType.FUNCTION, "a.py"))
        graph.add_node(Node("b:bar:1", "bar", NodeType.CLASS, "b.py"))

        viz = GraphVisualizer(graph)
        result = viz.visualize_overview()
        self.assertIn("foo", result)
        self.assertIn("bar", result)


if __name__ == "__main__":
    unittest.main()
