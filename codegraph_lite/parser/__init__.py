"""CodeGraph-Lite 解析器模块

提供多语言代码解析能力，提取代码实体和关系。
"""

from codegraph_lite.parser.registry import ParserRegistry
from codegraph_lite.parser.python_parser import PythonParser
from codegraph_lite.parser.js_parser import JavaScriptParser
from codegraph_lite.parser.go_parser import GoParser
from codegraph_lite.parser.rust_parser import RustParser
from codegraph_lite.parser.java_parser import JavaParser

# 创建全局解析器注册表
registry = ParserRegistry()


def init_parsers() -> None:
    """初始化所有内置解析器"""
    registry.register("python", PythonParser())
    registry.register("javascript", JavaScriptParser())
    registry.register("typescript", JavaScriptParser())
    registry.register("go", GoParser())
    registry.register("rust", RustParser())
    registry.register("java", JavaParser())


# 模块加载时自动初始化
init_parsers()

__all__ = ["registry", "init_parsers"]
