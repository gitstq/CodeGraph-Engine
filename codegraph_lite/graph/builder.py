"""图谱构建器

负责遍历文件系统，调用解析器构建完整的代码图谱。
"""

import os
from typing import Optional

from codegraph_lite.config import Config
from codegraph_lite.models import CodeGraph
from codegraph_lite.parser import registry
from codegraph_lite.utils.file_walker import FileWalker


class GraphBuilder:
    """图谱构建器，将代码文件解析为语义图谱"""

    def __init__(self, config: Optional[Config] = None):
        """初始化构建器

        Args:
            config: 项目配置，为None时使用默认配置
        """
        self.config = config or Config()
        self._file_walker = FileWalker(self.config)

    def build(self, path: Optional[str] = None) -> CodeGraph:
        """构建指定路径的代码图谱

        Args:
            path: 要扫描的根路径，为None时使用配置中的root_path

        Returns:
            构建完成的CodeGraph实例
        """
        scan_path = path or self.config.root_path
        scan_path = os.path.abspath(scan_path)

        if not os.path.exists(scan_path):
            raise FileNotFoundError(f"路径不存在: {scan_path}")

        graph = CodeGraph()
        files = self._file_walker.walk(scan_path)

        for file_path in files:
            language = self.config.detect_language(file_path)
            if not language:
                continue

            parser = registry.get(language)
            if not parser:
                continue

            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    source_code = f.read()

                # 跳过空文件
                if not source_code.strip():
                    continue

                # 跳过超大文件
                if len(source_code) > self.config.max_file_size:
                    continue

                file_graph = parser.parse(file_path, source_code)
                graph.merge(file_graph)

            except (IOError, OSError) as e:
                if self.config.verbose:
                    print(f"[警告] 无法读取文件 {file_path}: {e}")

        return graph
