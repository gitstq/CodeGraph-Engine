"""主题配色方案

定义TUI仪表盘的颜色主题。
"""

from typing import Dict, Tuple


class ThemeColor:
    """颜色常量（curses颜色对索引）"""

    # 基础颜色对
    DEFAULT = 0       # 默认
    TITLE = 1         # 标题
    HIGHLIGHT = 2     # 高亮
    SUCCESS = 3       # 成功/绿色
    WARNING = 4       # 警告/黄色
    ERROR = 5         # 错误/红色
    INFO = 6          # 信息/蓝色
    DIM = 7           # 暗淡
    BORDER = 8        # 边框
    SELECTED = 9      # 选中项


class Theme:
    """TUI主题基类"""

    def __init__(self, name: str):
        """初始化主题

        Args:
            name: 主题名称
        """
        self.name = name
        self.colors: Dict[int, Tuple[int, int]] = {}
        self.charsets: Dict[str, str] = {}

    def get_color(self, color_id: int) -> Tuple[int, int]:
        """获取颜色对（前景色, 背景色）

        Args:
            color_id: 颜色ID

        Returns:
            (前景色, 背景色) 元组
        """
        return self.colors.get(color_id, (-1, -1))

    def get_charset(self) -> Dict[str, str]:
        """获取字符集"""
        return self.charsets


class DarkTheme(Theme):
    """暗色主题"""

    def __init__(self):
        super().__init__("dark")
        self.colors = {
            ThemeColor.DEFAULT: (-1, -1),
            ThemeColor.TITLE: (7, 0),        # 白色
            ThemeColor.HIGHLIGHT: (3, 0),    # 黄色
            ThemeColor.SUCCESS: (2, 0),      # 绿色
            ThemeColor.WARNING: (6, 0),      # 青色
            ThemeColor.ERROR: (1, 0),        # 红色
            ThemeColor.INFO: (4, 0),         # 蓝色
            ThemeColor.DIM: (8, 0),          # 灰色
            ThemeColor.BORDER: (8, 0),       # 灰色
            ThemeColor.SELECTED: (0, 3),     # 黑底黄字
        }
        self.charsets = {
            "top_left": "+",
            "top_right": "+",
            "bottom_left": "+",
            "bottom_right": "+",
            "horizontal": "-",
            "vertical": "|",
            "cross": "+",
            "title_left": "[",
            "title_right": "]",
        }


class LightTheme(Theme):
    """亮色主题"""

    def __init__(self):
        super().__init__("light")
        self.colors = {
            ThemeColor.DEFAULT: (0, -1),
            ThemeColor.TITLE: (4, -1),       # 蓝色
            ThemeColor.HIGHLIGHT: (1, -1),   # 红色
            ThemeColor.SUCCESS: (2, -1),     # 绿色
            ThemeColor.WARNING: (3, -1),     # 黄色
            ThemeColor.ERROR: (1, -1),       # 红色
            ThemeColor.INFO: (4, -1),        # 蓝色
            ThemeColor.DIM: (8, -1),         # 灰色
            ThemeColor.BORDER: (0, -1),      # 黑色
            ThemeColor.SELECTED: (7, 4),     # 白底蓝字
        }
        self.charsets = {
            "top_left": "+",
            "top_right": "+",
            "bottom_left": "+",
            "bottom_right": "+",
            "horizontal": "-",
            "vertical": "|",
            "cross": "+",
            "title_left": "[",
            "title_right": "]",
        }


def get_theme(name: str = "dark") -> Theme:
    """根据名称获取主题

    Args:
        name: 主题名称（"dark" 或 "light"）

    Returns:
        主题实例
    """
    themes = {
        "dark": DarkTheme,
        "light": LightTheme,
    }
    theme_cls = themes.get(name.lower(), DarkTheme)
    return theme_cls()
