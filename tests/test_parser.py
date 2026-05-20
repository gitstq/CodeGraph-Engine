"""解析器模块测试

测试各语言解析器的正确性。
"""

import os
import sys
import unittest

# 确保可以导入项目模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from codegraph_lite.models import NodeType, EdgeType, CodeGraph
from codegraph_lite.parser.python_parser import PythonParser
from codegraph_lite.parser.js_parser import JavaScriptParser
from codegraph_lite.parser.go_parser import GoParser
from codegraph_lite.parser.rust_parser import RustParser
from codegraph_lite.parser.java_parser import JavaParser


class TestPythonParser(unittest.TestCase):
    """Python解析器测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = PythonParser()

    def test_supported_extensions(self):
        """测试支持的扩展名"""
        self.assertIn(".py", self.parser.supported_extensions())

    def test_parse_function(self):
        """测试函数解析"""
        code = '''
def hello(name):
    """Say hello."""
    print(f"Hello, {name}!")
    return True
'''
        graph = self.parser.parse("test.py", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].name, "hello")
        self.assertIn("name", funcs[0].metadata["args"])

    def test_parse_class(self):
        """测试类解析"""
        code = '''
class Animal:
    def speak(self):
        pass

class Dog(Animal):
    def bark(self):
        print("Woof!")
'''
        graph = self.parser.parse("test.py", code)
        classes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(classes), 2)

        # 检查继承关系
        dog_class = [c for c in classes if c.name == "Dog"][0]
        self.assertIn("Animal", dog_class.metadata["bases"])

    def test_parse_import(self):
        """测试导入解析"""
        code = '''
import os
from sys import argv
from collections import defaultdict as dd
'''
        graph = self.parser.parse("test.py", code)
        imports = graph.get_nodes_by_type(NodeType.IMPORT)
        self.assertGreaterEqual(len(imports), 2)

    def test_parse_calls(self):
        """测试调用关系解析"""
        code = '''
def foo():
    bar()

def bar():
    pass
'''
        graph = self.parser.parse("test.py", code)
        call_edges = [e for e in graph.edges if e.edge_type == EdgeType.CALLS]
        self.assertGreaterEqual(len(call_edges), 1)

    def test_complexity(self):
        """测试圈复杂度计算"""
        code = '''
def complex_func(x):
    if x > 0:
        for i in range(x):
            if i % 2 == 0:
                pass
    elif x < 0:
        while x < 0:
            x += 1
    return x
'''
        graph = self.parser.parse("test.py", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertGreater(funcs[0].metadata["complexity"], 1)

    def test_syntax_error(self):
        """测试语法错误处理"""
        code = "def broken(\n"
        graph = self.parser.parse("test.py", code)
        # 应该返回仅包含模块节点的图谱
        self.assertGreaterEqual(graph.node_count(), 1)


class TestJavaScriptParser(unittest.TestCase):
    """JavaScript/TypeScript解析器测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = JavaScriptParser()

    def test_supported_extensions(self):
        """测试支持的扩展名"""
        for ext in [".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"]:
            self.assertIn(ext, self.parser.supported_extensions())

    def test_parse_function(self):
        """测试函数解析"""
        code = '''function greet(name) {
    console.log("Hello, " + name);
    return true;
}
'''
        graph = self.parser.parse("test.js", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].name, "greet")

    def test_parse_arrow_function(self):
        """测试箭头函数解析"""
        code = '''const add = (a, b) => a + b;
'''
        graph = self.parser.parse("test.js", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].name, "add")

    def test_parse_class(self):
        """测试类解析"""
        code = '''class Animal {
    constructor(name) {
        this.name = name;
    }
    speak() {
        return this.name;
    }
}
'''
        graph = self.parser.parse("test.js", code)
        classes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0].name, "Animal")

    def test_parse_import(self):
        """测试导入解析"""
        code = '''import React from 'react';
import { useState } from 'react';
'''
        graph = self.parser.parse("test.js", code)
        imports = graph.get_nodes_by_type(NodeType.IMPORT)
        self.assertGreaterEqual(len(imports), 1)

    def test_parse_interface(self):
        """测试TypeScript接口解析"""
        code = '''interface Shape {
    area(): number;
    perimeter(): number;
}
'''
        graph = self.parser.parse("test.ts", code)
        interfaces = graph.get_nodes_by_type(NodeType.INTERFACE)
        self.assertEqual(len(interfaces), 1)
        self.assertEqual(interfaces[0].name, "Shape")


class TestGoParser(unittest.TestCase):
    """Go语言解析器测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = GoParser()

    def test_supported_extensions(self):
        """测试支持的扩展名"""
        self.assertIn(".go", self.parser.supported_extensions())

    def test_parse_function(self):
        """测试函数解析"""
        code = '''package main

func add(a int, b int) int {
    return a + b
}
'''
        graph = self.parser.parse("main.go", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].name, "add")

    def test_parse_struct(self):
        """测试结构体解析"""
        code = '''package main

type Person struct {
    Name string
    Age  int
}
'''
        graph = self.parser.parse("main.go", code)
        structs = graph.get_nodes_by_type(NodeType.STRUCT)
        self.assertEqual(len(structs), 1)
        self.assertEqual(structs[0].name, "Person")

    def test_parse_interface(self):
        """测试接口解析"""
        code = '''package main

type Speaker interface {
    Speak() string
}
'''
        graph = self.parser.parse("main.go", code)
        interfaces = graph.get_nodes_by_type(NodeType.INTERFACE)
        self.assertEqual(len(interfaces), 1)
        self.assertEqual(interfaces[0].name, "Speaker")

    def test_parse_import(self):
        """测试导入解析"""
        code = '''package main

import "fmt"
import "os"

func main() {
    fmt.Println("hello")
}
'''
        graph = self.parser.parse("main.go", code)
        imports = graph.get_nodes_by_type(NodeType.IMPORT)
        self.assertGreaterEqual(len(imports), 1)


class TestRustParser(unittest.TestCase):
    """Rust语言解析器测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = RustParser()

    def test_supported_extensions(self):
        """测试支持的扩展名"""
        self.assertIn(".rs", self.parser.supported_extensions())

    def test_parse_function(self):
        """测试函数解析"""
        code = '''fn main() {
    println!("Hello, world!");
}
'''
        graph = self.parser.parse("main.rs", code)
        funcs = graph.get_nodes_by_type(NodeType.FUNCTION)
        self.assertEqual(len(funcs), 1)
        self.assertEqual(funcs[0].name, "main")

    def test_parse_struct(self):
        """测试结构体解析"""
        code = '''struct Point {
    x: i32,
    y: i32,
}
'''
        graph = self.parser.parse("main.rs", code)
        structs = graph.get_nodes_by_type(NodeType.STRUCT)
        self.assertEqual(len(structs), 1)
        self.assertEqual(structs[0].name, "Point")

    def test_parse_trait(self):
        """测试特征解析"""
        code = '''trait Drawable {
    fn draw(&self);
}
'''
        graph = self.parser.parse("main.rs", code)
        traits = graph.get_nodes_by_type(NodeType.TRAIT)
        self.assertEqual(len(traits), 1)
        self.assertEqual(traits[0].name, "Drawable")

    def test_parse_impl(self):
        """测试impl块解析"""
        code = '''struct Circle {
    radius: f64,
}

impl Circle {
    fn area(&self) -> f64 {
        3.14 * self.radius * self.radius
    }
}
'''
        graph = self.parser.parse("main.rs", code)
        methods = graph.get_nodes_by_type(NodeType.METHOD)
        self.assertGreaterEqual(len(methods), 1)

    def test_parse_use(self):
        """测试use语句解析"""
        code = '''use std::io;
use std::collections::HashMap;

fn main() {}
'''
        graph = self.parser.parse("main.rs", code)
        imports = graph.get_nodes_by_type(NodeType.IMPORT)
        self.assertGreaterEqual(len(imports), 1)


class TestJavaParser(unittest.TestCase):
    """Java语言解析器测试"""

    def setUp(self):
        """初始化解析器"""
        self.parser = JavaParser()

    def test_supported_extensions(self):
        """测试支持的扩展名"""
        self.assertIn(".java", self.parser.supported_extensions())

    def test_parse_class(self):
        """测试类解析"""
        code = '''public class Animal {
    private String name;

    public void speak() {
        System.out.println(name);
    }
}
'''
        graph = self.parser.parse("Animal.java", code)
        classes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0].name, "Animal")

    def test_parse_interface(self):
        """测试接口解析"""
        code = '''public interface Shape {
    double area();
    double perimeter();
}
'''
        graph = self.parser.parse("Shape.java", code)
        interfaces = graph.get_nodes_by_type(NodeType.INTERFACE)
        self.assertEqual(len(interfaces), 1)
        self.assertEqual(interfaces[0].name, "Shape")

    def test_parse_import(self):
        """测试导入解析"""
        code = '''import java.util.List;
import java.util.ArrayList;

public class Main {}
'''
        graph = self.parser.parse("Main.java", code)
        imports = graph.get_nodes_by_type(NodeType.IMPORT)
        self.assertGreaterEqual(len(imports), 1)

    def test_parse_inheritance(self):
        """测试继承关系"""
        code = '''public class Dog extends Animal {
    public void bark() {}
}
'''
        graph = self.parser.parse("Dog.java", code)
        classes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(classes), 1)
        self.assertEqual(classes[0].metadata.get("extends"), "Animal")

    def test_parse_implements(self):
        """测试实现关系"""
        code = '''public class Circle implements Shape {
    public double area() { return 0; }
    public double perimeter() { return 0; }
}
'''
        graph = self.parser.parse("Circle.java", code)
        classes = graph.get_nodes_by_type(NodeType.CLASS)
        self.assertEqual(len(classes), 1)
        self.assertIn("Shape", classes[0].metadata.get("implements", []))


if __name__ == "__main__":
    unittest.main()
