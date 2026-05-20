"""Go语言正则解析器

使用正则表达式解析Go源代码，提取func、struct、interface、import等。
"""

import os
import re
from typing import Dict, List, Optional

from codegraph_lite.models import (
    CodeGraph, Edge, EdgeType, Node, NodeType,
)
from codegraph_lite.parser.base import BaseParser


class GoParser(BaseParser):
    """Go语言解析器，基于正则表达式实现"""

    def supported_extensions(self) -> List[str]:
        """返回支持的文件扩展名"""
        return [".go"]

    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析Go源代码

        Args:
            file_path: 文件路径
            source_code: 源代码文本

        Returns:
            包含提取到的节点和边的CodeGraph
        """
        graph = CodeGraph()
        module_name = os.path.splitext(os.path.basename(file_path))[0]

        # 创建模块节点
        module_node = Node(
            node_id=self._make_node_id(file_path, module_name, 0),
            name=module_name,
            node_type=NodeType.MODULE,
            file_path=file_path,
            line_start=1,
            line_end=source_code.count("\n") + 1,
            source_code=source_code,
        )
        graph.add_node(module_node)

        lines = source_code.split("\n")
        defined_names: Dict[str, str] = {}

        # 提取package声明
        self._extract_package(lines, graph, file_path, defined_names)

        # 提取import
        self._extract_imports(lines, graph, file_path, module_node.id, defined_names)

        # 提取struct
        self._extract_structs(lines, graph, file_path, source_code,
                              module_node.id, defined_names)

        # 提取interface
        self._extract_interfaces(lines, graph, file_path, source_code,
                                 module_node.id, defined_names)

        # 提取func
        self._extract_functions(lines, graph, file_path, source_code,
                                module_node.id, defined_names)

        # 提取调用关系
        self._extract_calls(lines, graph, file_path, defined_names)

        return graph

    def _extract_package(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取package声明

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        for i, line in enumerate(lines):
            match = re.match(r"^\s*package\s+(\w+)", line)
            if match:
                pkg_name = match.group(1)
                pkg_id = self._make_node_id(file_path, pkg_name, i + 1)
                pkg_node = Node(
                    node_id=pkg_id,
                    name=pkg_name,
                    node_type=NodeType.MODULE,
                    file_path=file_path,
                    line_start=i + 1,
                    line_end=i + 1,
                    source_code=line.strip(),
                    metadata={"kind": "package"},
                )
                graph.add_node(pkg_node)
                defined_names[pkg_name] = pkg_id
                break

    def _extract_imports(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取import语句

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        in_import_block = False
        for i, line in enumerate(lines):
            # import块开始
            if re.match(r"^\s*import\s*\(", line):
                in_import_block = True
                continue
            # import块结束
            if in_import_block and re.match(r"^\s*\)", line):
                in_import_block = False
                continue
            # 单行import
            if re.match(r"^\s*import\s+", line) or in_import_block:
                # 匹配 import "path" 或 import alias "path"
                match = re.match(
                    r"^\s*(?:(\w+)\s+)?\"([^\"]+)\"",
                    line.strip()
                )
                if match:
                    alias = match.group(1)
                    import_path = match.group(2)
                    name = alias or import_path.split("/")[-1]
                    import_id = self._make_node_id(file_path, name, i + 1)
                    import_node = Node(
                        node_id=import_id,
                        name=name,
                        node_type=NodeType.IMPORT,
                        file_path=file_path,
                        line_start=i + 1,
                        line_end=i + 1,
                        source_code=line.strip(),
                        metadata={"module": import_path, "alias": alias},
                    )
                    graph.add_node(import_node)
                    defined_names[name] = import_id
                    graph.add_edge(Edge(parent_id, import_id, EdgeType.CONTAINS))

    def _extract_structs(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取struct定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        struct_re = re.compile(r"^\s*type\s+(\w+)\s+struct\s*\{")

        for i, line in enumerate(lines):
            match = struct_re.match(line)
            if not match:
                continue

            name = match.group(1)
            struct_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            struct_code = self._extract_source_lines(source_code, i + 1, end_line)

            # 提取嵌入字段
            embed_re = re.compile(r"^\s+(\w+)\s*$")
            embedded = []
            for j in range(i + 1, end_line):
                embed_match = embed_re.match(lines[j])
                if embed_match:
                    embedded.append(embed_match.group(1))

            struct_node = Node(
                node_id=struct_id,
                name=name,
                node_type=NodeType.STRUCT,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=struct_code,
                metadata={"embedded": embedded},
            )
            graph.add_node(struct_node)
            defined_names[name] = struct_id
            graph.add_edge(Edge(parent_id, struct_id, EdgeType.CONTAINS))

            # 嵌入关系
            for emb_name in embedded:
                emb_id = self._make_node_id(file_path, emb_name, 0)
                graph.add_edge(Edge(struct_id, emb_id, EdgeType.EMBEDS))

    def _extract_interfaces(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取interface定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        interface_re = re.compile(r"^\s*type\s+(\w+)\s+interface\s*\{")

        for i, line in enumerate(lines):
            match = interface_re.match(line)
            if not match:
                continue

            name = match.group(1)
            interface_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            interface_code = self._extract_source_lines(source_code, i + 1, end_line)

            interface_node = Node(
                node_id=interface_id,
                name=name,
                node_type=NodeType.INTERFACE,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=interface_code,
                metadata={},
            )
            graph.add_node(interface_node)
            defined_names[name] = interface_id
            graph.add_edge(Edge(parent_id, interface_id, EdgeType.CONTAINS))

    def _extract_functions(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取func定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        # func Name(...) / func (receiver) Name(...)
        func_re = re.compile(
            r"^\s*func\s+(?:\([^)]+\)\s+)?(\w+)\s*\(([^)]*)\)"
        )

        for i, line in enumerate(lines):
            match = func_re.match(line)
            if not match:
                continue

            name = match.group(1)
            # 过滤类型转换函数名
            if name in ("type", "var", "const", "import"):
                continue

            func_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            func_code = self._extract_source_lines(source_code, i + 1, end_line)

            # 检测是否是方法（有接收者）
            receiver_match = re.match(r"^\s*func\s+\(([^)]+)\)", line)
            is_method = receiver_match is not None
            node_type = NodeType.METHOD if is_method else NodeType.FUNCTION

            # 计算圈复杂度
            block = lines[i:end_line]
            complexity = self._compute_complexity(block)

            func_node = Node(
                node_id=func_id,
                name=name,
                node_type=node_type,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=func_code,
                metadata={
                    "complexity": complexity,
                    "receiver": receiver_match.group(1).strip() if is_method else "",
                },
            )
            graph.add_node(func_node)
            defined_names[name] = func_id
            graph.add_edge(Edge(parent_id, func_id, EdgeType.CONTAINS))

    def _extract_calls(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取函数调用关系

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        call_re = re.compile(r"\b(\w+)\s*\(")

        for i, line in enumerate(lines):
            stripped = line.strip()
            # 跳过定义行和注释
            if (stripped.startswith("//") or stripped.startswith("/*")
                    or stripped.startswith("*")
                    or re.match(r"^\s*(?:func|type|var|const|import|package)\b", line)):
                continue

            caller_id = self._find_caller_by_line(graph, file_path, i + 1)
            if not caller_id:
                continue

            for match in call_re.finditer(line):
                callee_name = match.group(1)
                # 过滤语言内置函数
                if callee_name in ("if", "for", "range", "switch", "case",
                                   "return", "go", "defer", "chan",
                                   "make", "new", "len", "cap", "append",
                                   "copy", "delete", "close", "panic",
                                   "recover", "print", "println", "fmt",
                                   "true", "false", "nil"):
                    continue

                callee_id = defined_names.get(callee_name)
                if callee_id and callee_id != caller_id:
                    graph.add_edge(Edge(caller_id, callee_id, EdgeType.CALLS))

    def _find_caller_by_line(
        self, graph: CodeGraph, file_path: str, line: int
    ) -> Optional[str]:
        """根据行号查找调用者函数节点"""
        candidates = []
        for node in graph.nodes.values():
            if (node.file_path == file_path
                    and node.node_type in (NodeType.FUNCTION, NodeType.METHOD)
                    and node.line_start <= line <= node.line_end):
                candidates.append(node)

        if not candidates:
            return None
        candidates.sort(key=lambda n: (n.line_end - n.line_start))
        return candidates[0].id

    def _find_block_end(self, lines: List[str], start_idx: int) -> int:
        """查找代码块的结束行"""
        depth = 0
        found_brace = False
        for i in range(start_idx, len(lines)):
            for ch in lines[i]:
                if ch == "{":
                    depth += 1
                    found_brace = True
                elif ch == "}":
                    depth -= 1
                    if depth == 0 and found_brace:
                        return i + 1
        return len(lines)

    def _compute_complexity(self, lines: List[str]) -> int:
        """计算圈复杂度"""
        complexity = 1
        for line in lines:
            stripped = line.strip()
            # 移除字符串
            stripped = re.sub(r'"[^"]*"', '""', stripped)
            stripped = re.sub(r"`[^`]*`", '""', stripped)

            if re.search(r"\bif\b", stripped):
                complexity += 1
            if re.search(r"\bfor\b", stripped):
                complexity += 1
            if re.search(r"\bcase\b", stripped):
                complexity += 1
            if re.search(r"\bselect\b", stripped):
                complexity += 1
            if re.search(r"\&\&", stripped):
                complexity += 1
            if re.search(r"\|\|", stripped):
                complexity += 1
        return complexity
