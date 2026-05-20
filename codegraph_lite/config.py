"""CodeGraph-Lite 配置管理

管理扫描路径、排除规则、语言设置等配置项。
"""

import json
import os
from typing import Dict, List, Optional, Set


# 默认排除的目录和文件
DEFAULT_EXCLUDES = [
    ".git", ".svn", ".hg", "__pycache__", "node_modules",
    "venv", ".venv", "env", ".env", "dist", "build",
    ".tox", ".mypy_cache", ".pytest_cache", ".idea",
    ".vscode", "target", "vendor", "Pods",
]

# 支持的文件扩展名映射
DEFAULT_LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
}


class Config:
    """项目配置管理器"""

    def __init__(self):
        """初始化默认配置"""
        self.root_path: str = "."
        self.exclude_dirs: Set[str] = set(DEFAULT_EXCLUDES)
        self.exclude_files: Set[str] = set()
        self.language_map: Dict[str, str] = dict(DEFAULT_LANGUAGE_MAP)
        self.max_file_size: int = 1024 * 1024  # 1MB
        self.max_context_tokens: int = 4096
        self.output_dir: str = ".codegraph"
        self.verbose: bool = False

    @classmethod
    def from_file(cls, config_path: str) -> "Config":
        """从JSON配置文件加载

        Args:
            config_path: 配置文件路径

        Returns:
            Config实例
        """
        config = cls()
        if not os.path.exists(config_path):
            return config

        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        if "root_path" in data:
            config.root_path = data["root_path"]
        if "exclude_dirs" in data:
            config.exclude_dirs = set(data["exclude_dirs"])
        if "exclude_files" in data:
            config.exclude_files = set(data["exclude_files"])
        if "language_map" in data:
            config.language_map.update(data["language_map"])
        if "max_file_size" in data:
            config.max_file_size = data["max_file_size"]
        if "max_context_tokens" in data:
            config.max_context_tokens = data["max_context_tokens"]
        if "output_dir" in data:
            config.output_dir = data["output_dir"]
        if "verbose" in data:
            config.verbose = data["verbose"]

        return config

    def to_file(self, config_path: str) -> None:
        """将配置保存到JSON文件

        Args:
            config_path: 配置文件路径
        """
        data = {
            "root_path": self.root_path,
            "exclude_dirs": sorted(self.exclude_dirs),
            "exclude_files": sorted(self.exclude_files),
            "language_map": self.language_map,
            "max_file_size": self.max_file_size,
            "max_context_tokens": self.max_context_tokens,
            "output_dir": self.output_dir,
            "verbose": self.verbose,
        }
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def detect_language(self, file_path: str) -> Optional[str]:
        """根据文件扩展名检测编程语言

        Args:
            file_path: 文件路径

        Returns:
            语言名称，未知则返回None
        """
        _, ext = os.path.splitext(file_path)
        return self.language_map.get(ext.lower())

    def should_exclude(self, path: str) -> bool:
        """判断路径是否应被排除

        Args:
            path: 文件或目录路径

        Returns:
            是否排除
        """
        basename = os.path.basename(path)
        if basename in self.exclude_dirs:
            return True
        if basename in self.exclude_files:
            return True
        # 排除隐藏文件（以.开头但不是当前目录和上级目录）
        if basename.startswith(".") and basename not in (".", ".."):
            return True
        return False
