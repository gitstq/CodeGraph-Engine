"""解析器基类

定义所有语言解析器的统一接口。
"""

from abc import ABC, abstractmethod
from typing import List, Tuple

from codegraph_lite.models import CodeGraph, Node


class BaseParser(ABC):
    """解析器抽象基类

    所有语言解析器必须继承此类并实现parse方法。
    """

    @abstractmethod
    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析源代码文件，提取实体和关系

        Args:
            file_path: 文件路径（用于生成节点ID和存储元数据）
            source_code: 源代码文本

        Returns:
            包含提取到的节点和边的CodeGraph实例
        """
        pass

    @abstractmethod
    def supported_extensions(self) -> List[str]:
        """返回该解析器支持的文件扩展名列表"""
        pass

    def _make_node_id(self, file_path: str, name: str, line: int) -> str:
        """生成节点唯一ID

        Args:
            file_path: 文件路径
            name: 实体名称
            line: 行号

        Returns:
            唯一标识符字符串
        """
        return f"{file_path}:{name}:{line}"

    def _extract_source_lines(
        self, source_code: str, line_start: int, line_end: int
    ) -> str:
        """从源代码中提取指定行范围的代码

        Args:
            source_code: 完整源代码
            line_start: 起始行号（1-based）
            line_end: 结束行号（1-based）

        Returns:
            提取的代码字符串
        """
        lines = source_code.split("\n")
        if line_start < 1:
            line_start = 1
        if line_end > len(lines):
            line_end = len(lines)
        extracted = lines[line_start - 1:line_end]
        return "\n".join(extracted)

    def _find_matching_brace(
        self, lines: List[str], start_line: int, start_col: int
    ) -> Tuple[int, int]:
        """查找匹配的右花括号位置

        Args:
            lines: 代码行列表
            start_line: 起始行索引（0-based）
            start_col: 起始列索引（0-based）

        Returns:
            (结束行索引, 结束列索引)
        """
        depth = 0
        for i in range(start_line, len(lines)):
            line = lines[i]
            start = start_col if i == start_line else 0
            for j in range(start, len(line)):
                if line[j] == "{":
                    depth += 1
                elif line[j] == "}":
                    depth -= 1
                    if depth == 0:
                        return (i, j)
        return (len(lines) - 1, len(lines[-1]))
