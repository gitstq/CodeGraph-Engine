"""JavaScript/TypeScript 正则解析器

使用正则表达式解析JS/TS源代码，提取函数、类、导入、导出、调用关系等。
"""

import os
import re
from typing import Dict, List, Optional, Set, Tuple

from codegraph_lite.models import (
    CodeGraph, Edge, EdgeType, Node, NodeType,
)
from codegraph_lite.parser.base import BaseParser


class JavaScriptParser(BaseParser):
    """JavaScript/TypeScript语言解析器，基于正则表达式实现"""

    def supported_extensions(self) -> List[str]:
        """返回支持的文件扩展名"""
        return [".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"]

    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析JavaScript/TypeScript源代码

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

        # 提取导入
        self._extract_imports(lines, graph, file_path, module_node.id, defined_names)

        # 提取导出
        self._extract_exports(lines, graph, file_path, module_node.id, defined_names)

        # 提取函数
        self._extract_functions(lines, graph, file_path, source_code,
                                module_node.id, defined_names)

        # 提取类
        self._extract_classes(lines, graph, file_path, source_code,
                              module_node.id, defined_names)

        # 提取接口（TypeScript）
        self._extract_interfaces(lines, graph, file_path, source_code,
                                 module_node.id, defined_names)

        # 提取调用关系
        self._extract_calls(lines, graph, file_path, defined_names)

        return graph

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
        # import ... from '...'
        import_re = re.compile(
            r"^\s*import\s+(?:(?:\{([^}]+)\})|(\w+))\s+from\s+['\"]([^'\"]+)['\"]"
        )
        # import '...'
        side_import_re = re.compile(r"^\s*import\s+['\"]([^'\"]+)['\"]")
        # require(...)
        require_re = re.compile(r"(?:const|let|var)\s+(\w+)\s*=\s*require\s*\(['\"]([^'\"]+)['\"]\)")

        for i, line in enumerate(lines):
            # ES模块导入
            match = import_re.match(line)
            if match:
                named_imports = match.group(1)
                default_import = match.group(2)
                module_path = match.group(3)

                if named_imports:
                    for name in named_imports.split(","):
                        name = name.strip().split(" as ")[-1].strip()
                        if name:
                            self._add_import_node(
                                graph, file_path, name, i + 1, line,
                                module_path, parent_id, defined_names,
                            )
                if default_import:
                    self._add_import_node(
                        graph, file_path, default_import, i + 1, line,
                        module_path, parent_id, defined_names,
                    )
                continue

            # 副作用导入
            match = side_import_re.match(line)
            if match:
                module_path = match.group(1)
                name = os.path.basename(module_path).split(".")[0]
                self._add_import_node(
                    graph, file_path, name, i + 1, line,
                    module_path, parent_id, defined_names,
                )
                continue

            # CommonJS require
            match = require_re.match(line)
            if match:
                name = match.group(1)
                module_path = match.group(2)
                self._add_import_node(
                    graph, file_path, name, i + 1, line,
                    module_path, parent_id, defined_names,
                )

    def _add_import_node(
        self,
        graph: CodeGraph,
        file_path: str,
        name: str,
        line: int,
        source: str,
        module_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """添加导入节点

        Args:
            graph: 代码图谱
            file_path: 文件路径
            name: 导入名称
            line: 行号
            source: 源代码行
            module_path: 模块路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        import_id = self._make_node_id(file_path, name, line)
        import_node = Node(
            node_id=import_id,
            name=name,
            node_type=NodeType.IMPORT,
            file_path=file_path,
            line_start=line,
            line_end=line,
            source_code=source.strip(),
            metadata={"module": module_path},
        )
        graph.add_node(import_node)
        defined_names[name] = import_id
        graph.add_edge(Edge(parent_id, import_id, EdgeType.CONTAINS))

    def _extract_exports(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取export语句（记录但不单独建节点，与函数/类合并）

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        export_re = re.compile(r"^\s*export\s+(?:default\s+)?(?:function|class|const|let|var)\s+(\w+)")

        for i, line in enumerate(lines):
            match = export_re.match(line)
            if match:
                name = match.group(1)
                defined_names[f"export:{name}"] = name

    def _extract_functions(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取函数定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        # function name(...) / const name = (...) => / const name = function
        func_re = re.compile(
            r"^\s*(?:export\s+(?:default\s+)?)?"
            r"(?:async\s+)?function\s+(\w+)\s*\(([^)]*)\)"
        )
        arrow_re = re.compile(
            r"^\s*(?:export\s+(?:default\s+)?)?"
            r"(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?(?:\([^)]*\)|(\w+))\s*=>"
        )
        expr_re = re.compile(
            r"^\s*(?:export\s+(?:default\s+)?)?"
            r"(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s+)?function"
        )

        for i, line in enumerate(lines):
            match = func_re.match(line)
            if not match:
                match = arrow_re.match(line)
            if not match:
                match = expr_re.match(line)
            if not match:
                continue

            name = match.group(1)
            func_id = self._make_node_id(file_path, name, i + 1)

            # 估算函数结束行
            end_line = self._find_block_end(lines, i)
            func_code = self._extract_source_lines(source_code, i + 1, end_line)

            # 计算圈复杂度
            block = lines[i:end_line]
            complexity = self._compute_complexity(block)

            func_node = Node(
                node_id=func_id,
                name=name,
                node_type=NodeType.FUNCTION,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=func_code,
                metadata={
                    "complexity": complexity,
                    "is_async": "async" in line,
                },
            )
            graph.add_node(func_node)
            defined_names[name] = func_id
            graph.add_edge(Edge(parent_id, func_id, EdgeType.CONTAINS))

    def _extract_classes(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取类定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        class_re = re.compile(
            r"^\s*(?:export\s+(?:default\s+)?)?"
            r"class\s+(\w+)(?:\s+extends\s+(\w+))?"
        )

        for i, line in enumerate(lines):
            match = class_re.match(line)
            if not match:
                continue

            name = match.group(1)
            parent_class = match.group(2)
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
                    "extends": parent_class or "",
                    "method_count": 0,
                },
            )
            graph.add_node(class_node)
            defined_names[name] = class_id
            graph.add_edge(Edge(parent_id, class_id, EdgeType.CONTAINS))

            # 继承关系
            if parent_class:
                parent_id_inherit = self._make_node_id(file_path, parent_class, 0)
                graph.add_edge(Edge(class_id, parent_id_inherit, EdgeType.INHERITS))

            # 提取类方法
            method_count = 0
            for j in range(i + 1, end_line):
                method_re = re.compile(
                    r"^\s+(?:(?:async|static|get|set|private|protected|public|#)\s+)*"
                    r"(?:(\w+)\s*\([^)]*\))"
                )
                method_match = method_re.match(lines[j])
                if method_match:
                    method_name = method_match.group(1)
                    # 过滤关键字
                    if method_name in ("if", "for", "while", "switch", "catch"):
                        continue
                    method_id = self._make_node_id(file_path, method_name, j + 1)
                    method_node = Node(
                        node_id=method_id,
                        name=method_name,
                        node_type=NodeType.METHOD,
                        file_path=file_path,
                        line_start=j + 1,
                        line_end=j + 1,
                        source_code=lines[j].strip(),
                        metadata={},
                    )
                    graph.add_node(method_node)
                    defined_names[f"{name}.{method_name}"] = method_id
                    graph.add_edge(Edge(class_id, method_id, EdgeType.CONTAINS))
                    method_count += 1

            class_node.metadata["method_count"] = method_count

    def _extract_interfaces(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取TypeScript接口定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        interface_re = re.compile(
            r"^\s*(?:export\s+)?interface\s+(\w+)(?:\s+extends\s+([\w,\s]+))?"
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
        call_re = re.compile(r"(?:^|[^\w.])\b(\w+)\s*\(")

        for i, line in enumerate(lines):
            # 跳过定义行和注释
            stripped = line.strip()
            if (stripped.startswith("//") or stripped.startswith("*")
                    or stripped.startswith("/*")
                    or re.match(r"^\s*(?:function|class|const|let|var|import|export)\b", line)):
                continue

            caller_id = self._find_caller_by_line(graph, file_path, i + 1)
            if not caller_id:
                continue

            for match in call_re.finditer(line):
                callee_name = match.group(1)
                # 过滤语言关键字
                if callee_name in ("if", "for", "while", "switch", "catch",
                                   "return", "new", "typeof", "instanceof",
                                   "delete", "throw", "await", "yield"):
                    continue

                callee_id = defined_names.get(callee_name)
                if callee_id and callee_id != caller_id:
                    graph.add_edge(Edge(caller_id, callee_id, EdgeType.CALLS))

    def _find_caller_by_line(
        self, graph: CodeGraph, file_path: str, line: int
    ) -> Optional[str]:
        """根据行号查找调用者函数节点

        Args:
            graph: 代码图谱
            file_path: 文件路径
            line: 行号

        Returns:
            调用者节点ID
        """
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
        """查找代码块的结束行

        Args:
            lines: 代码行列表
            start_idx: 起始行索引（0-based）

        Returns:
            结束行号（1-based）
        """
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
        """计算圈复杂度

        Args:
            lines: 代码行列表

        Returns:
            圈复杂度值
        """
        complexity = 1
        for line in lines:
            stripped = line.strip()
            # 移除字符串内容以避免误判
            stripped = re.sub(r"'[^']*'", '""', stripped)
            stripped = re.sub(r'"[^"]*"', '""', stripped)
            stripped = re.sub(r"`[^`]*`", '""', stripped)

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
            if re.search(r"\?\.", stripped):
                complexity += 1
        return complexity
