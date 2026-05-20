"""Python AST解析器

使用Python内置ast模块解析Python源代码，提取函数、类、导入、调用关系等。
"""

import ast
import os
from typing import Dict, List, Optional, Set, Tuple

from codegraph_lite.models import (
    CodeGraph, Edge, EdgeType, Node, NodeType,
)
from codegraph_lite.parser.base import BaseParser


class PythonParser(BaseParser):
    """Python语言解析器，基于ast模块实现"""

    def supported_extensions(self) -> List[str]:
        """返回支持的文件扩展名"""
        return [".py"]

    def parse(self, file_path: str, source_code: str) -> CodeGraph:
        """解析Python源代码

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

        try:
            tree = ast.parse(source_code, filename=file_path)
        except SyntaxError:
            # 源代码有语法错误，返回仅包含模块节点的图谱
            return graph

        # 收集所有定义的名称，用于后续的调用关系解析
        defined_names: Dict[str, str] = {}  # name -> node_id

        # 第一遍：提取顶层定义
        for node in ast.iter_child_nodes(tree):
            self._process_node(node, graph, file_path, source_code,
                               module_node.id, defined_names)

        # 第二遍：提取调用关系
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                self._process_call(node, graph, file_path, defined_names)

        return graph

    def _process_node(
        self,
        node: ast.AST,
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理单个AST节点

        Args:
            node: AST节点
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        if isinstance(node, ast.FunctionDef) or isinstance(node, ast.AsyncFunctionDef):
            self._process_function(node, graph, file_path, source_code,
                                   parent_id, defined_names)
        elif isinstance(node, ast.ClassDef):
            self._process_class(node, graph, file_path, source_code,
                                parent_id, defined_names)
        elif isinstance(node, ast.Import):
            self._process_import(node, graph, file_path, defined_names)
        elif isinstance(node, ast.ImportFrom):
            self._process_import_from(node, graph, file_path, defined_names)

    def _process_function(
        self,
        node: ast.FunctionDef,
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理函数定义

        Args:
            node: FunctionDef AST节点
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        # 提取函数签名信息
        args = []
        for arg in node.args.args:
            args.append(arg.arg)
        if node.args.vararg:
            args.append(f"*{node.args.vararg.arg}")
        if node.args.kwarg:
            args.append(f"**{node.args.kwarg.arg}")

        # 提取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))

        # 计算圈复杂度
        complexity = self._compute_complexity(node)

        func_id = self._make_node_id(file_path, node.name, node.lineno)
        func_code = self._extract_source_lines(source_code, node.lineno, node.end_lineno or node.lineno)

        func_node = Node(
            node_id=func_id,
            name=node.name,
            node_type=NodeType.FUNCTION,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            source_code=func_code,
            metadata={
                "args": args,
                "decorators": decorators,
                "is_async": isinstance(node, ast.AsyncFunctionDef),
                "complexity": complexity,
                "returns": self._get_return_annotation(node),
            },
        )
        graph.add_node(func_node)
        defined_names[node.name] = func_id

        # 添加包含关系
        graph.add_edge(Edge(parent_id, func_id, EdgeType.CONTAINS))

        # 处理函数内部的类和嵌套函数
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self._process_node(child, graph, file_path, source_code,
                                   func_id, defined_names)

    def _process_class(
        self,
        node: ast.ClassDef,
        graph: CodeGraph,
        file_path: str,
        source_code: str,
        parent_id: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理类定义

        Args:
            node: ClassDef AST节点
            graph: 代码图谱
            file_path: 文件路径
            source_code: 源代码
            parent_id: 父节点ID
            defined_names: 已定义名称映射
        """
        # 提取基类
        bases = []
        for base in node.bases:
            if isinstance(base, ast.Name):
                bases.append(base.id)
            elif isinstance(base, ast.Attribute):
                bases.append(self._get_attribute_name(base))

        # 提取装饰器
        decorators = []
        for dec in node.decorator_list:
            if isinstance(dec, ast.Name):
                decorators.append(dec.id)
            elif isinstance(dec, ast.Attribute):
                decorators.append(self._get_attribute_name(dec))

        class_id = self._make_node_id(file_path, node.name, node.lineno)
        class_code = self._extract_source_lines(source_code, node.lineno, node.end_lineno or node.lineno)

        class_node = Node(
            node_id=class_id,
            name=node.name,
            node_type=NodeType.CLASS,
            file_path=file_path,
            line_start=node.lineno,
            line_end=node.end_lineno or node.lineno,
            source_code=class_code,
            metadata={
                "bases": bases,
                "decorators": decorators,
                "method_count": 0,
            },
        )
        graph.add_node(class_node)
        defined_names[node.name] = class_id

        # 添加包含关系
        graph.add_edge(Edge(parent_id, class_id, EdgeType.CONTAINS))

        # 添加继承关系
        for base_name in bases:
            base_id = self._make_node_id(file_path, base_name, 0)
            graph.add_edge(Edge(class_id, base_id, EdgeType.INHERITS))

        # 处理类方法
        method_count = 0
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # 方法节点类型设为METHOD
                method_id = self._make_node_id(file_path, child.name, child.lineno)
                method_code = self._extract_source_lines(
                    source_code, child.lineno, child.end_lineno or child.lineno
                )

                args = [arg.arg for arg in child.args.args]
                complexity = self._compute_complexity(child)

                method_node = Node(
                    node_id=method_id,
                    name=child.name,
                    node_type=NodeType.METHOD,
                    file_path=file_path,
                    line_start=child.lineno,
                    line_end=child.end_lineno or child.lineno,
                    source_code=method_code,
                    metadata={
                        "args": args,
                        "is_async": isinstance(child, ast.AsyncFunctionDef),
                        "complexity": complexity,
                    },
                )
                graph.add_node(method_node)
                defined_names[f"{node.name}.{child.name}"] = method_id
                graph.add_edge(Edge(class_id, method_id, EdgeType.CONTAINS))
                method_count += 1

        class_node.metadata["method_count"] = method_count

    def _process_import(
        self,
        node: ast.Import,
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理import语句

        Args:
            node: Import AST节点
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            import_id = self._make_node_id(file_path, name, node.lineno)

            import_node = Node(
                node_id=import_id,
                name=name,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=node.lineno,
                line_end=node.lineno,
                source_code=f"import {alias.name}",
                metadata={"module": alias.name, "alias": alias.asname},
            )
            graph.add_node(import_node)
            defined_names[name] = import_id

    def _process_import_from(
        self,
        node: ast.ImportFrom,
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理from...import语句

        Args:
            node: ImportFrom AST节点
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        module = node.module or ""
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            import_id = self._make_node_id(file_path, name, node.lineno)

            import_node = Node(
                node_id=import_id,
                name=name,
                node_type=NodeType.IMPORT,
                file_path=file_path,
                line_start=node.lineno,
                line_end=node.lineno,
                source_code=f"from {module} import {alias.name}",
                metadata={
                    "module": module,
                    "alias": alias.asname,
                    "full_name": f"{module}.{alias.name}",
                },
            )
            graph.add_node(import_node)
            defined_names[name] = import_id

    def _process_call(
        self,
        node: ast.Call,
        graph: CodeGraph,
        file_path: str,
        defined_names: Dict[str, str],
    ) -> None:
        """处理函数调用，建立CALLS关系

        Args:
            node: Call AST节点
            graph: 代码图谱
            file_path: 文件路径
            defined_names: 已定义名称映射
        """
        # 获取调用栈中的当前函数（通过行号近似匹配）
        caller_id = self._find_caller_by_line(graph, file_path, node.lineno)
        if not caller_id:
            return

        # 提取被调用函数名
        callee_name = self._get_call_name(node)
        if not callee_name:
            return

        # 查找被调用函数的节点
        callee_id = defined_names.get(callee_name)
        if not callee_id:
            # 尝试模糊匹配
            for name, nid in defined_names.items():
                if callee_name.endswith(name) or name.endswith(callee_name):
                    callee_id = nid
                    break

        if callee_id and callee_id != caller_id:
            graph.add_edge(Edge(caller_id, callee_id, EdgeType.CALLS))

    def _find_caller_by_line(
        self, graph: CodeGraph, file_path: str, line: int
    ) -> Optional[str]:
        """根据行号查找包含该调用的函数节点

        Args:
            graph: 代码图谱
            file_path: 文件路径
            line: 调用所在行号

        Returns:
            调用者节点ID
        """
        candidates = []
        for node in graph.nodes.values():
            if (node.file_path == file_path
                    and node.node_type in (NodeType.FUNCTION, NodeType.METHOD)
                    and node.line_start <= line <= node.line_end):
                candidates.append(node)

        # 选择范围最小的（最内层的函数）
        if not candidates:
            return None
        candidates.sort(key=lambda n: (n.line_end - n.line_start))
        return candidates[0].id

    def _get_call_name(self, node: ast.Call) -> Optional[str]:
        """从Call节点提取被调用函数名称

        Args:
            node: Call AST节点

        Returns:
            函数名字符串
        """
        func = node.func
        if isinstance(func, ast.Name):
            return func.id
        elif isinstance(func, ast.Attribute):
            return func.attr
        return None

    def _get_attribute_name(self, node: ast.Attribute) -> str:
        """递归获取Attribute节点的完整名称

        Args:
            node: Attribute AST节点

        Returns:
            完整属性路径（如 os.path.join）
        """
        parts = []
        current = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        parts.reverse()
        return ".".join(parts)

    def _get_return_annotation(self, node: ast.FunctionDef) -> str:
        """获取函数的返回类型注解

        Args:
            node: FunctionDef AST节点

        Returns:
            返回类型注解字符串
        """
        if node.returns is None:
            return ""
        if isinstance(node.returns, ast.Name):
            return node.returns.id
        if isinstance(node.returns, ast.Constant):
            return str(node.returns.value)
        return ast.unparse(node.returns) if hasattr(ast, "unparse") else ""

    def _compute_complexity(self, node: ast.AST) -> int:
        """计算圈复杂度（McCabe）

        通过统计决策点数量来计算：
        - if, elif, except, for, while, and, or, with, assert 各加1
        - 函数入口加1

        Args:
            node: AST节点

        Returns:
            圈复杂度值
        """
        complexity = 1  # 函数入口

        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.IfExp)):
                complexity += 1
            elif isinstance(child, ast.For):
                complexity += 1
            elif isinstance(child, ast.While):
                complexity += 1
            elif isinstance(child, ast.ExceptHandler):
                complexity += 1
            elif isinstance(child, ast.With):
                complexity += 1
            elif isinstance(child, ast.Assert):
                complexity += 1
            elif isinstance(child, ast.BoolOp):
                # and/or 每个操作数加1
                complexity += len(child.values) - 1

        return complexity
