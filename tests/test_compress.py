"""上下文压缩模块测试"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from codegraph_lite.models import Node, Edge, NodeType, EdgeType, CodeGraph
from codegraph_lite.compress.tokenizer import Tokenizer
from codegraph_lite.compress.context import ContextCompressor


class TestTokenizer(unittest.TestCase):
    """Token估算器测试"""

    def test_empty_string(self):
        """测试空字符串"""
        self.assertEqual(Tokenizer.count_tokens(""), 0)

    def test_english_text(self):
        """测试英文文本"""
        tokens = Tokenizer.count_tokens("hello world")
        self.assertGreater(tokens, 0)

    def test_code_text(self):
        """测试代码文本"""
        code = "def hello(name):\n    return f'Hello {name}'"
        tokens = Tokenizer.count_tokens(code)
        self.assertGreater(tokens, 0)

    def test_chinese_text(self):
        """测试中文文本"""
        tokens = Tokenizer.count_tokens("你好世界")
        self.assertGreater(tokens, 0)

    def test_approx_count(self):
        """测试近似计数"""
        text = "hello world this is a test"
        approx = Tokenizer.count_tokens_approx(text)
        self.assertGreater(approx, 0)

    def test_consistency(self):
        """测试一致性：多次调用结果相同"""
        text = "def foo(): return 42"
        t1 = Tokenizer.count_tokens(text)
        t2 = Tokenizer.count_tokens(text)
        self.assertEqual(t1, t2)


class TestContextCompressor(unittest.TestCase):
    """上下文压缩器测试"""

    def _create_test_graph(self) -> CodeGraph:
        """创建测试图谱"""
        graph = CodeGraph()
        graph.add_node(Node("a:hello:1", "hello", NodeType.FUNCTION, "a.py",
                            line_start=1, line_end=5,
                            source_code="def hello(name):\n    print(f'Hello {name}')\n    return True"))
        graph.add_node(Node("a:goodbye:6", "goodbye", NodeType.FUNCTION, "a.py",
                            line_start=6, line_end=10,
                            source_code="def goodbye(name):\n    print(f'Goodbye {name}')\n    return False"))
        graph.add_node(Node("a:Greeter:11", "Greeter", NodeType.CLASS, "a.py",
                            line_start=11, line_end=20,
                            source_code="class Greeter:\n    def __init__(self, name):\n        self.name = name\n    def greet(self):\n        return self.hello(self.name)"))
        graph.add_node(Node("b:calculate:1", "calculate", NodeType.FUNCTION, "b.py",
                            line_start=1, line_end=3,
                            source_code="def calculate(x, y):\n    return x + y"))
        graph.add_edge(Edge("a:Greeter:11", "a:hello:1", EdgeType.CONTAINS))
        graph.add_edge(Edge("a:Greeter:11", "a:goodbye:1", EdgeType.CONTAINS))
        graph.add_edge(Edge("a:Greeter:11", "a:hello:1", EdgeType.CALLS))
        return graph

    def test_compress_basic(self):
        """测试基本压缩功能"""
        graph = self._create_test_graph()
        compressor = ContextCompressor(graph)
        result = compressor.compress("hello")
        self.assertIn("hello", result)
        self.assertGreater(len(result), 0)

    def test_compress_with_token_limit(self):
        """测试带token限制的压缩"""
        graph = self._create_test_graph()
        compressor = ContextCompressor(graph)
        result = compressor.compress("hello", max_tokens=100)
        tokens = Tokenizer.count_tokens(result)
        # 应该在限制范围内（允许一定误差）
        self.assertLess(tokens, 200)

    def test_compress_no_match(self):
        """测试无匹配结果"""
        graph = self._create_test_graph()
        compressor = ContextCompressor(graph)
        result = compressor.compress("xyznonexistent12345")
        self.assertIn("未找到", result)

    def test_compress_class(self):
        """测试压缩类"""
        graph = self._create_test_graph()
        compressor = ContextCompressor(graph)
        result = compressor.compress("Greeter")
        self.assertIn("Greeter", result)


if __name__ == "__main__":
    unittest.main()
