"""TUI UI组件

提供终端UI中常用的组件，如面板、列表、进度条等。
"""

from typing import Callable, Dict, List, Optional, Tuple


class Panel:
    """面板组件，用于在终端中绘制带边框的矩形区域"""

    def __init__(
        self,
        x: int,
        y: int,
        width: int,
        height: int,
        title: str = "",
    ):
        """初始化面板

        Args:
            x: 左上角x坐标
            y: 左上角y坐标
            width: 宽度
            height: 高度
            title: 面板标题
        """
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.title = title

    def draw(self, stdscr, charset: Dict[str, str]) -> None:
        """绘制面板边框

        Args:
            stdscr: curses窗口对象
            charset: 字符集
        """
        if self.width < 2 or self.height < 2:
            return

        # 上下边框
        for i in range(self.x + 1, self.x + self.width - 1):
            try:
                stdscr.addch(self.y, i, charset["horizontal"])
                stdscr.addch(self.y + self.height - 1, i, charset["horizontal"])
            except Exception:
                pass

        # 左右边框
        for j in range(self.y + 1, self.y + self.height - 1):
            try:
                stdscr.addch(j, self.x, charset["vertical"])
                stdscr.addch(j, self.x + self.width - 1, charset["vertical"])
            except Exception:
                pass

        # 四个角
        corners = [
            (self.y, self.x, charset["top_left"]),
            (self.y, self.x + self.width - 1, charset["top_right"]),
            (self.y + self.height - 1, self.x, charset["bottom_left"]),
            (self.y + self.height - 1, self.x + self.width - 1, charset["bottom_right"]),
        ]
        for cy, cx, ch in corners:
            try:
                stdscr.addch(cy, cx, ch)
            except Exception:
                pass

        # 标题
        if self.title:
            title_str = f" {self.title} "
            title_x = self.x + 2
            try:
                stdscr.addstr(self.y, title_x, title_str)
            except Exception:
                pass


class SelectList:
    """可选择的列表组件"""

    def __init__(
        self,
        x: int,
        y: int,
        width: int,
        height: int,
        items: Optional[List[str]] = None,
    ):
        """初始化列表

        Args:
            x: 左上角x坐标
            y: 左上角y坐标
            width: 宽度
            height: 高度（显示行数）
            items: 初始项目列表
        """
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.items = items or []
        self.selected_index = 0
        self.scroll_offset = 0

    def set_items(self, items: List[str]) -> None:
        """设置列表项目

        Args:
            items: 项目列表
        """
        self.items = items
        self.selected_index = 0
        self.scroll_offset = 0

    def move_up(self) -> None:
        """向上移动选中项"""
        if self.selected_index > 0:
            self.selected_index -= 1
            if self.selected_index < self.scroll_offset:
                self.scroll_offset = self.selected_index

    def move_down(self) -> None:
        """向下移动选中项"""
        if self.selected_index < len(self.items) - 1:
            self.selected_index += 1
            max_visible = self.scroll_offset + self.height
            if self.selected_index >= max_visible:
                self.scroll_offset = self.selected_index - self.height + 1

    def get_selected(self) -> Optional[str]:
        """获取当前选中项"""
        if 0 <= self.selected_index < len(self.items):
            return self.items[self.selected_index]
        return None

    def draw(self, stdscr) -> None:
        """绘制列表

        Args:
            stdscr: curses窗口对象
        """
        visible_items = self.items[self.scroll_offset:self.scroll_offset + self.height]

        for i, item in enumerate(visible_items):
            actual_index = self.scroll_offset + i
            display_y = self.y + i

            # 截断过长的文本
            if len(item) > self.width - 2:
                display_text = item[:self.width - 5] + "..."
            else:
                display_text = item

            try:
                if actual_index == self.selected_index:
                    # 选中项高亮
                    stdscr.addstr(display_y, self.x, ">", 2)
                    stdscr.addstr(display_y, self.x + 1, display_text, 2)
                else:
                    stdscr.addstr(display_y, self.x + 1, display_text)
            except Exception:
                pass


class ProgressBar:
    """进度条组件"""

    def __init__(self, x: int, y: int, width: int, total: int = 100):
        """初始化进度条

        Args:
            x: x坐标
            y: y坐标
            width: 宽度
            total: 总量
        """
        self.x = x
        self.y = y
        self.width = width
        self.total = total
        self.current = 0

    def set_progress(self, current: int) -> None:
        """设置当前进度

        Args:
            current: 当前进度值
        """
        self.current = min(current, self.total)

    def draw(self, stdscr) -> None:
        """绘制进度条

        Args:
            stdscr: curses窗口对象
        """
        if self.total == 0:
            ratio = 1.0
        else:
            ratio = self.current / self.total

        filled = int(self.width * ratio)
        empty = self.width - filled

        bar = "[" + "=" * filled + " " * empty + "]"
        percent = f" {ratio * 100:.0f}%"

        try:
            stdscr.addstr(self.y, self.x, bar + percent)
        except Exception:
            pass


class InputBox:
    """输入框组件"""

    def __init__(self, x: int, y: int, width: int, placeholder: str = ""):
        """初始化输入框

        Args:
            x: x坐标
            y: y坐标
            width: 宽度
            placeholder: 占位文本
        """
        self.x = x
        self.y = y
        self.width = width
        self.placeholder = placeholder
        self.text = ""
        self.cursor_pos = 0

    def handle_key(self, key: int) -> bool:
        """处理按键输入

        Args:
            key: 按键值

        Returns:
            是否处理了该按键
        """
        if key == 127 or key == 263:  # Backspace
            if self.cursor_pos > 0:
                self.text = self.text[:self.cursor_pos - 1] + self.text[self.cursor_pos:]
                self.cursor_pos -= 1
            return True
        elif key == 330:  # Delete
            if self.cursor_pos < len(self.text):
                self.text = self.text[:self.cursor_pos] + self.text[self.cursor_pos + 1:]
            return True
        elif key == 260:  # Left
            if self.cursor_pos > 0:
                self.cursor_pos -= 1
            return True
        elif key == 261:  # Right
            if self.cursor_pos < len(self.text):
                self.cursor_pos += 1
            return True
        elif key == 262:  # Home
            self.cursor_pos = 0
            return True
        elif key == 360:  # End
            self.cursor_pos = len(self.text)
            return True
        elif 32 <= key <= 126:  # 可打印字符
            if len(self.text) < self.width - 2:
                self.text = self.text[:self.cursor_pos] + chr(key) + self.text[self.cursor_pos:]
                self.cursor_pos += 1
            return True
        return False

    def get_text(self) -> str:
        """获取输入文本"""
        return self.text

    def clear(self) -> None:
        """清空输入"""
        self.text = ""
        self.cursor_pos = 0

    def draw(self, stdscr) -> None:
        """绘制输入框

        Args:
            stdscr: curses窗口对象
        """
        display_text = self.text
        if not display_text and self.placeholder:
            display_text = self.placeholder

        try:
            stdscr.addstr(self.y, self.x, "> ")
            stdscr.addstr(self.y, self.x + 2, display_text)
        except Exception:
            pass
