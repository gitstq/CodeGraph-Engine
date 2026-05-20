"""解析器注册表

管理所有语言解析器的注册和查找。
"""

from typing import Dict, Optional

from codegraph_lite.parser.base import BaseParser


class ParserRegistry:
    """解析器注册表，维护语言名称到解析器的映射"""

    def __init__(self):
        """初始化空注册表"""
        self._parsers: Dict[str, BaseParser] = {}

    def register(self, language: str, parser: BaseParser) -> None:
        """注册一个语言解析器

        Args:
            language: 语言名称（如 "python", "javascript"）
            parser: 解析器实例
        """
        self._parsers[language.lower()] = parser

    def get(self, language: str) -> Optional[BaseParser]:
        """根据语言名称获取解析器

        Args:
            language: 语言名称

        Returns:
            对应的解析器实例，未注册则返回None
        """
        return self._parsers.get(language.lower())

    def supported_languages(self) -> list:
        """返回所有已注册的语言名称列表"""
        return list(self._parsers.keys())

    def has_parser(self, language: str) -> bool:
        """检查是否已注册指定语言的解析器"""
        return language.lower() in self._parsers
