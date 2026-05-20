"""Rust语言正则解析器

使用正则表达式解析Rust源代码，提取fn、struct、impl、trait、mod、use等。
"""

import os
import re
from typing import Dict, List, Optional

from codegraph_lite.models import (
    CodeGraph, Edge, EdgeType, Node, NodeType,
)
from codegraph_lite.parser.base import BaseParser


class RustParser(BaseParser):
    """Rust语言解析器，基于正则表达式实现"""

    def supported_extensions(self) -> List[str]:
        """返回支持的文件扩展名"""
        return [".rs"]

    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析Rust源代码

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

        # 提取use语句
        self._extract_uses(lines, graph, file_path, module_node.id, defined_names)

        # 提取mod声明
        self._extract_mods(lines, graph, file_path, module_node.id, defined_names)

        # 提取trait定义
        self._extract_traits(lines, graph, file_path, source_code,
                             module_node.id, defined_names)

        # 提取struct定义
        self._extract_structs(lines, graph, file_path, source_code,
                              module_node.id, defined_names)

        # 提取impl块
        self._extract_impls(lines, graph, file_path, source_code,
                            module_node.id, defined_names)

        # 提取函数
        self._extract_functions(lines, graph, file_path, source_code,
                                module_node.id, defined_names)

        # 提取调用关系
        self._extract_calls(lines, graph, file_path, defined_names)

        return graph

    def _extract_uses(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取use语句

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        use_re = re.compile(r"^\s*use\s+(.+?)\s*;")

        for i, line in enumerate(lines):
            match = use_re.match(line)
            if not match:
                continue

            use_path = match.group(1).strip()
            # 提取最后的名称（可能带 as 别名）
            as_match = re.search(r"(\w+)\s+as\s+(\w+)", use_path)
            if as_match:
                name = as_match.group(2)
            else:
                # 取路径最后一段
                parts = use_path.split("::")
                name = parts[-1].strip().rstrip(";").strip()
                if name == "{":
                    # use crate::module::{A, B} 形式
                    brace_content = re.search(r"\{([^}]+)\}", use_path)
                    if brace_content:
                        for item in brace_content.group(1).split(","):
                            item = item.strip()
                            if item:
                                self._add_use_node(
                                    graph, file_path, item, i + 1, line,
                                    use_path, parent_id, defined_names,
                                )
                        continue

            self._add_use_node(
                graph, file_path, name, i + 1, line,
                use_path, parent_id, defined_names,
            )

    def _add_use_node(
        self,
        graph: CodeGraph,
        file_path: str,
        name: str,
        line: int,
        source: str,
        use_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """添加use导入节点"""
        use_id = self._make_node_id(file_path, name, line)
        use_node = Node(
            node_id=use_id,
            name=name,
            node_type=NodeType.IMPORT,
            file_path=file_path,
            line_start=line,
            line_end=line,
            source_code=source.strip(),
            metadata={"module": use_path},
        )
        graph.add_node(use_node)
        defined_names[name] = use_id
        graph.add_edge(Edge(parent_id, use_id, EdgeType.CONTAINS))

    def _extract_mods(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取mod声明

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        mod_re = re.compile(r"^\s*mod\s+(\w+)")

        for i, line in enumerate(lines):
            match = mod_re.match(line)
            if not match:
                continue

            name = match.group(1)
            mod_id = self._make_node_id(file_path, name, i + 1)
            mod_node = Node(
                node_id=mod_id,
                name=name,
                node_type=NodeType.MODULE,
                file_path=file_path,
                line_start=i + 1,
                line_end=i + 1,
                source_code=line.strip(),
                metadata={"kind": "mod"},
            )
            graph.add_node(mod_node)
            defined_names[name] = mod_id
            graph.add_edge(Edge(parent_id, mod_id, EdgeType.CONTAINS))

    def _extract_traits(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取trait定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        trait_re = re.compile(r"^\s*(?:pub\s+)?trait\s+(\w+)(?:<[^>]+>)?(?:\s*:\s*([^{]+))?\s*\{")

        for i, line in enumerate(lines):
            match = trait_re.match(line)
            if not match:
                continue

            name = match.group(1)
            super_traits = match.group(2)
            trait_id = self._make_node_id(file_path, name, i + 1)

            end_line = self._find_block_end(lines, i)
            trait_code = self._extract_source_lines(source_code, i + 1, end_line)

            trait_node = Node(
                node_id=trait_id,
                name=name,
                node_type=NodeType.TRAIT,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=trait_code,
                metadata={
                    "super_traits": [t.strip() for t in super_traits.split("+")] if super_traits else [],
                },
            )
            graph.add_node(trait_node)
            defined_names[name] = trait_id
            graph.add_edge(Edge(parent_id, trait_id, EdgeType.CONTAINS))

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
        struct_re = re.compile(r"^\s*(?:pub\s+)?struct\s+(\w+)(?:<[^>]+>)?\s*(\{|;)")

        for i, line in enumerate(lines):
            match = struct_re.match(line)
            if not match:
                continue

            name = match.group(1)
            brace = match.group(2)
            struct_id = self._make_node_id(file_path, name, i + 1)

            if brace == "{":
                end_line = self._find_block_end(lines, i)
            else:
                end_line = i + 1

            struct_code = self._extract_source_lines(source_code, i + 1, end_line)

            struct_node = Node(
                node_id=struct_id,
                name=name,
                node_type=NodeType.STRUCT,
                file_path=file_path,
                line_start=i + 1,
                line_end=end_line,
                source_code=struct_code,
                metadata={},
            )
            graph.add_node(struct_node)
            defined_names[name] = struct_id
            graph.add_edge(Edge(parent_id, struct_id, EdgeType.CONTAINS))

    def _extract_impls(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取impl块及其中的方法

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        impl_re = re.compile(
            r"^\s*(?:pub\s+)?impl(?:<[^>]+>)?\s+(?:(\w+)\s+for\s+)?(\w+)"
        )

        for i, line in enumerate(lines):
            match = impl_re.match(line)
            if not match:
                continue

            trait_name = match.group(1)
            struct_name = match.group(2)

            end_line = self._find_block_end(lines, i)

            # 如果是为struct实现trait，添加IMPLEMENTS关系
            if trait_name:
                trait_id = defined_names.get(trait_name)
                struct_id = defined_names.get(struct_name)
                if trait_id and struct_id:
                    graph.add_edge(Edge(struct_id, trait_id, EdgeType.IMPLEMENTS))

            # 提取impl中的方法
            method_re = re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*[<(]")
            for j in range(i + 1, end_line):
                method_match = method_re.match(lines[j])
                if method_match:
                    method_name = method_match.group(1)
                    method_id = self._make_node_id(file_path, method_name, j + 1)

                    method_end = self._find_block_end(lines, j)
                    method_code = self._extract_source_lines(
                        source_code, j + 1, method_end
                    )

                    method_node = Node(
                        node_id=method_id,
                        name=method_name,
                        node_type=NodeType.METHOD,
                        file_path=file_path,
                        line_start=j + 1,
                        line_end=method_end,
                        source_code=method_code,
                        metadata={
                            "impl_for": struct_name,
                            "impl_trait": trait_name or "",
                        },
                    )
                    graph.add_node(method_node)
                    defined_names[f"{struct_name}.{method_name}"] = method_id
                    graph.add_edge(Edge(parent_id, method_id, EdgeType.CONTAINS))

    def _extract_functions(
        self,
        lines: List[str],
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """提取顶层函数定义

        Args:
            lines: 代码行列表
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        func_re = re.compile(r"^\s*(?:pub\s+)?(?:async\s+)?fn\s+(\w+)\s*[<(]")

        for i, line in enumerate(lines):
            match = func_re.match(line)
            if not match:
                continue

            name = match.group(1)
            # 跳过已经在impl中处理的方法
            if f".{name}" in defined_names:
                # 检查是否为顶层函数（不在impl块内）
                is_in_impl = False
                for j in range(i - 1, -1, -1):
                    if re.match(r"^\s*impl\b", lines[j]):
                        is_in_impl = True
                        break
                    if lines[j].strip() == "}":
                        break
                if is_in_impl:
                    continue

            func_id = self._make_node_id(file_path, name, i + 1)
            end_line = self._find_block_end(lines, i)
            func_code = self._extract_source_lines(source_code, i + 1, end_line)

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
        call_re = re.compile(r"\b(\w+)::(\w+)\s*\(|\b(\w+)\s*\(")

        for i, line in enumerate(lines):
            stripped = line.strip()
            if (stripped.startswith("//") or stripped.startswith("/*")
                    or stripped.startswith("*")
                    or re.match(r"^\s*(?:fn|struct|impl|trait|mod|use|enum|type|pub)\b", line)):
                continue

            caller_id = self._find_caller_by_line(graph, file_path, i + 1)
            if not caller_id:
                continue

            for match in call_re.finditer(line):
                # 优先使用模块::函数形式
                callee_name = match.group(2) or match.group(3)
                if not callee_name:
                    continue

                if callee_name in ("if", "for", "while", "loop", "match",
                                   "return", "let", "mut", "ref", "move",
                                   "true", "false", "self", "Self", "super",
                                   "Some", "None", "Ok", "Err", "Vec",
                                   "String", "Box", "println", "eprintln",
                                   "format", "panic", "unwrap", "expect",
                                   "clone", "to_string", "as_ref", "as_mut"):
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
            stripped = re.sub(r'"[^"]*"', '""', stripped)

            if re.search(r"\bif\b", stripped):
                complexity += 1
            if re.search(r"\belse\s+if\b", stripped):
                complexity += 1
            if re.search(r"\bfor\b", stripped):
                complexity += 1
            if re.search(r"\bwhile\b", stripped):
                complexity += 1
            if re.search(r"\bloop\b", stripped):
                complexity += 1
            if re.search(r"\bmatch\b", stripped):
                complexity += 1
            if re.search(r"\&\&", stripped):
                complexity += 1
            if re.search(r"\|\|", stripped):
                complexity += 1
        return complexity
