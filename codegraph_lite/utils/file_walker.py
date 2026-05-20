"""文件遍历器

递归遍历目录，根据配置过滤文件。
"""

import os
from typing import List, Optional

from codegraph_lite.config import Config


class FileWalker:
    """文件遍历器，支持排除规则和大小限制"""

    def __init__(self, config: Optional[Config] = None):
        """初始化遍历器

        Args:
            config: 项目配置
        """
        self.config = config or Config()

    def walk(self, root_path: str) -> List[str]:
        """递归遍历目录，返回符合条件的文件路径列表

        Args:
            root_path: 根目录路径

        Returns:
            文件绝对路径列表
        """
        result = []
        root_path = os.path.abspath(root_path)

        if not os.path.isdir(root_path):
            # 如果是单个文件，直接返回
            if os.path.isfile(root_path):
                return [root_path]
            return []

        for dirpath, dirnames, filenames in os.walk(root_path):
            # 过滤排除的目录（原地修改dirnames以阻止递归）
            dirnames[:] = [
                d for d in dirnames
                if not self.config.should_exclude(os.path.join(dirpath, d))
            ]

            for filename in filenames:
                file_path = os.path.join(dirpath, filename)

                # 检查排除规则
                if self.config.should_exclude(file_path):
                    continue

                # 检查文件大小
                try:
                    file_size = os.path.getsize(file_path)
                    if file_size > self.config.max_file_size:
                        continue
                except OSError:
                    continue

                # 检查是否为支持的文件类型
                if self.config.detect_language(file_path):
                    result.append(file_path)

        return result
