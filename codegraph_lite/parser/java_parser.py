"""Java语言正则解析器

使用正则表达式解析Java源代码，提取class、interface、method、import、annotation等。
"""

import os
import re
from typing import Dict, List, Optional

from codegraph_lite.models import (
    CodeGraph, Edge, EdgeType, Node, NodeType,
)
from codegraph_lite.parser.base import BaseParser


class JavaParser(BaseParser):
    """Java语言解析器，基于正则表达式实现"""

    def supported_extensions(self) -> List[str]:
        """返回支持的文件扩展名"""
        return [".java"]

    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析Java源代码

        Args:
            file_path: 文件路径
            source_code: 源代码文本

        Returns:
            包含提取到的节点和边的CodeGraph
        """
        graph = CodeGraph()
        class_name = os.path.splitext(os.path.basename(file_path))[0]

        # 创建模块节点
        module_node = Node(
            node_id=self._make_node_id(file_path, class_name, 0),
            name=class_name,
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

        # 提取注解
        self._extract_annotations(lines, graph, file_path, module_node.id, defined_names)

        # 提取接口
        self._extract_interfaces(lines, graph, file_path, source_code,
                                 module_node.id, defined_names)

        # 提取类
        self._extract_classes(lines, graph, file_path, source_code,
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
            match = re.match(r"^\s*package\s+([\w.]+)\s*;", line)
            if match:
                pkg = match.group(1)
                pkg_name = pkg.split(".")[-1]
                pkg_id = self._make_node_id(file_path, pkg_name, i + 1)
                pkg_node = Node(
                    node_id=pkg_id,
                    name=pkg_name,
                    node_type=NodeType.MODULE,
                    file_path=file_path,
                    line_start=i + 1,
                    line_end=i + 1,
                    source_code=line.strip(),
                    metadata={"full_package": pkg},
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
        import_re = re.compile(r"^\s*import\s+(?:static\s+)?([\w.*]+)\s*;")

        for i, line in enumerate(lines):
            match = import_re.match(line)
            if not match:
                continue

            import_path = match.group(1)
            # 提取类名
            if import_path.endswith(".*"):
                name = import_path.split(".")[-2]
            else:
                name = import_path.split(".")[-1]

            import_id = self._make_node_id(file_path, name, i + 1)
            import_node = Node(
                node_id=import_id,
                name=name,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=i + 1,
                line_end=i + 1,
                source_code=line.strip(),
                metadata={"module": import_path},
            )
            graph.add_node(import_node)
            defined_names[name] = import_id
            graph.add_edge(Edge(parent_id, import_id, EdgeType.CONTAINS))

    def _extract_annotations(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取注解定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        annotation_re = re.compile(r"^\s*public\s+@interface\s+(\w+)")

        for i, line in enumerate(lines):
            match = annotation_re.match(line)
            if not match:
                continue

            name = match.group(1)
            ann_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            ann_code = self._extract_source_lines(source_code="", line_start=i + 1, line_end=end_line)

            ann_node = Node(
                node_id=ann_id,
                name=name,
                node_type=NodeType.ANNOTATION,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=ann_code,
                metadata={},
            )
            graph.add_node(ann_node)
            defined_names[name] = ann_id
            graph.add_edge(Edge(parent_id, ann_id, EdgeType.CONTAINS))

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
        interface_re = re.compile(
            r"^\s*(?:public\s+)?(?:@\w+\s+)*interface\s+(\w+)"
            r"(?:\s+extends\s+([\w,\s]+))?\s*\{"
        )

        for i, line in enumerate(lines):
            match = interface_re.match(line)
            if not match:
                continue

            name = match.group(1)
            extends = match.group(2)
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
                metadata={
                    "extends": [e.strip() for e in extends.split(",")] if extends else [],
                },
            )
            graph.add_node(interface_node)
            defined_names[name] = interface_id
            graph.add_edge(Edge(parent_id, interface_id, EdgeType.CONTAINS))

            # 继承关系
            if extends:
                for ext_name in extends.split(","):
                    ext_name = ext_name.strip()
                    if ext_name:
                        ext_id = self._make_node_id(file_path, ext_name, 0)
                        graph.add_edge(Edge(interface_id, ext_id, EdgeType.INHERITS))

    def _extract_classes(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取class定义及其方法

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        class_re = re.compile(
            r"^\s*(?:public|private|protected)?\s*(?:static\s+)?(?:abstract\s+)?(?:final\s+)?"
            r"(?:@\w+\s+)*class\s+(\w+)"
            r"(?:<[^>]+>)?"
            r"(?:\s+extends\s+(\w+))?"
            r"(?:\s+implements\s+([\w,\s]+))?"
            r"\s*\{"
        )

        for i, line in enumerate(lines):
            match = class_re.match(line)
            if not match:
                continue

            name = match.group(1)
            extends = match.group(2)
            implements = match.group(3)
            class_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            class_code = self._extract_source_lines(source_code, i + 1, end_line)

            class_node = Node(
                node_id=class_id,
                name=name,
                node_type=NodeType.CLASS,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=class_code,
                metadata={
                    "extends": extends or "",
                    "implements": [impl.strip() for impl in implements.split(",")] if implements else [],
                    "method_count": 0,
                },
            )
            graph.add_node(class_node)
            defined_names[name] = class_id
            graph.add_edge(Edge(parent_id, class_id, EdgeType.CONTAINS))

            # 继承关系
            if extends:
                ext_id = self._make_node_id(file_path, extends, 0)
                graph.add_edge(Edge(class_id, ext_id, EdgeType.INHERITS))

            # 实现关系
            if implements:
                for impl_name in implements.split(","):
                    impl_name = impl_name.strip()
                    if impl_name:
                        impl_id = self._make_node_id(file_path, impl_name, 0)
                        graph.add_edge(Edge(class_id, impl_id, EdgeType.IMPLEMENTS))

            # 提取方法
            method_count = 0
            method_re = re.compile(
                r"^\s*(?:(?:public|private|protected)\s+)?"
                r"(?:(?:static|final|abstract|synchronized|native)\s+)*"
                r"(?:<[^>]+>\s+)?"
                r"([\w<>\[\]]+)\s+(\w+)\s*\(([^)]*)\)"
            )
            for j in range(i + 1, end_line):
                method_match = method_re.match(lines[j])
                if not method_match:
                    continue

                return_type = method_match.group(1)
                method_name = method_match.group(2)
                params = method_match.group(3)

                # 过滤关键字
                if method_name in ("if", "for", "while", "switch", "catch",
                                   "return", "new", "class", "interface",
                                   "else", "try", "throw", "case"):
                    continue

                method_id = self._make_node_id(file_path, method_name, j + 1)
                method_end = self._find_block_end(lines, j)
                method_code = self._extract_source_lines(source_code, j + 1, method_end)

                block = lines[j:method_end]
                complexity = self._compute_complexity(block)

                method_node = Node(
                    node_id=method_id,
                    name=method_name,
                    node_type=NodeType.METHOD,
                    file_path=file_path,
                    line_start=j + 1,
                    line_end=method_end,
                    source_code=method_code,
                    metadata={
                        "return_type": return_type,
                        "params": [p.strip().split()[-1] for p in params.split(",") if p.strip()],
                        "complexity": complexity,
                    },
                )
                graph.add_node(method_node)
                defined_names[f"{name}.{method_name}"] = method_id
                graph.add_edge(Edge(class_id, method_id, EdgeType.CONTAINS))
                method_count += 1

            class_node.metadata["method_count"] = method_count

    def _extract_calls(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取方法调用关系

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        call_re = re.compile(r"\b(\w+)\s*\(")

        for i, line in enumerate(lines):
            stripped = line.strip()
            if (stripped.startswith("//") or stripped.startswith("/*")
                    or stripped.startswith("*")
                    or re.match(r"^\s*(?:import|package|public|private|protected|class|interface|@)\b", line)):
                continue

            caller_id = self._find_caller_by_line(graph, file_path, i + 1)
            if not caller_id:
                continue

            for match in call_re.finditer(line):
                callee_name = match.group(1)
                if callee_name in ("if", "for", "while", "switch", "case",
                                   "return", "new", "else", "try", "catch",
                                   "throw", "synchronized", "instanceof",
                                   "this", "super", "true", "false", "null",
                                   "System", "String", "Integer", "Boolean",
                                   "List", "Map", "Set", "ArrayList", "HashMap"):
                    continue

                callee_id = defined_names.get(callee_name)
                if callee_id and callee_id != caller_id:
                    graph.add_edge(Edge(caller_id, callee_id, EdgeType.CALLS))

    def _find_caller_by_line(
        self, graph: CodeGraph, file_path: str, line: int
    ) -> Optional[str]:
        """根据行号查找调用者方法节点"""
        candidates = []
        for node in graph.nodes.values():
            if (node.file_path == file_path
                    and node.node_type in (NodeType.METHOD, NodeType.FUNCTION)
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
            stripped = re.sub(r'"[^"]*"', '""', stripped)

            if re.search(r"\bif\b", stripped):
                complexity += 1
            if re.search(r"\belse\s+if\b", stripped):
                complexity += 1
            if re.search(r"\bfor\b", stripped):
                complexity += 1
            if re.search(r"\bwhile\b", stripped):
                complexity += 1
            if re.search(r"\bcase\b", stripped):
                complexity += 1
            if re.search(r"\bcatch\b", stripped):
                complexity += 1
            if re.search(r"\&\&", stripped):
                complexity += 1
            if re.search(r"\|\|", stripped):
                complexity += 1
        return complexity
