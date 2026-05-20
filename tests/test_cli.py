"""CLI模块测试"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from codegraph_lite.cli import create_parser, main


class TestCLI(unittest.TestCase):
    """CLI测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = create_parser()

    def test_no_args(self):
        """测试无参数"""
        args = self.parser.parse_args([])
        self.assertIsNone(args.command)

    def test_scan_command(self):
        """测试scan命令"""
        args = self.parser.parse_args(["scan", "."])
        self.assertEqual(args.command, "scan")
        self.assertEqual(args.path, ".")

    def test_search_command(self):
        """测试search命令"""
        args = self.parser.parse_args(["search", "hello"])
        self.assertEqual(args.command, "search")
        self.assertEqual(args.query, "hello")

    def test_compress_command(self):
        """测试compress命令"""
        args = self.parser.parse_args(["compress", "hello", "--tokens", "2048"])
        self.assertEqual(args.command, "compress")
        self.assertEqual(args.query, "hello")
        self.assertEqual(args.tokens, 2048)

    def test_export_json(self):
        """测试JSON导出命令"""
        args = self.parser.parse_args(["export", "json"])
        self.assertEqual(args.command, "export")
        self.assertEqual(args.format, "json")

    def test_export_markdown(self):
        """测试Markdown导出命令"""
        args = self.parser.parse_args(["export", "markdown"])
        self.assertEqual(args.command, "export")
        self.assertEqual(args.format, "markdown")

    def test_export_dot(self):
        """测试DOT导出命令"""
        args = self.parser.parse_args(["export", "dot"])
        self.assertEqual(args.command, "export")
        self.assertEqual(args.format, "dot")

    def test_stats_command(self):
        """测试stats命令"""
        args = self.parser.parse_args(["stats", "--detail"])
        self.assertEqual(args.command, "stats")
        self.assertTrue(args.detail)

    def test_tui_command(self):
        """测试tui命令"""
        args = self.parser.parse_args(["tui", "--theme", "light"])
        self.assertEqual(args.command, "tui")
        self.assertEqual(args.theme, "light")

    def test_viz_command(self):
        """测试viz命令"""
        args = self.parser.parse_args(["viz", "foo", "--depth", "3"])
        self.assertEqual(args.command, "viz")
        self.assertEqual(args.name, "foo")
        self.assertEqual(args.depth, 3)

    def test_main_no_args(self):
        """测试main无参数"""
        exit_code = main([])
        self.assertEqual(exit_code, 0)

    def test_main_scan_nonexistent(self):
        """测试main扫描不存在的路径"""
        exit_code = main(["scan", "/nonexistent/path_xyz"])
        self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
