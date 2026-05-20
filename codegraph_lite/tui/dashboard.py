"""TUI仪表盘

基于curses库的交互式终端仪表盘，显示项目概览、图谱统计和搜索功能。
"""

import os
import sys
from typing import Optional

from codegraph_lite.models import CodeGraph
from codegraph_lite.graph.analyzer import GraphAnalyzer
from codegraph_lite.graph.visualizer import GraphVisualizer
from codegraph_lite.search.engine import SearchEngine
from codegraph_lite.tui.themes import get_theme, ThemeColor
from codegraph_lite.tui.widgets import Panel, SelectList, InputBox


class Dashboard:
    """TUI交互式仪表盘"""

    def __init__(self, graph: CodeGraph, theme_name: str = "dark"):
        """初始化仪表盘

        Args:
            graph: 代码图谱
            theme_name: 主题名称
        """
        self.graph = graph
        self.analyzer = GraphAnalyzer(graph)
        self.visualizer = GraphVisualizer(graph)
        self.search_engine = SearchEngine(graph)
        self.theme = get_theme(theme_name)
        self.running = True
        self.current_view = "overview"  # overview, search, stats, detail
        self.selected_node_name: Optional[str] = None
        self.search_results: list = []
        self.status_message = ""

    def run(self) -> None:
        """启动TUI仪表盘"""
        try:
            import curses
            curses.wrapper(self._run)
        except ImportError:
            # curses不可用时，回退到简单终端输出
            self._run_fallback()
        except Exception as e:
            print(f"\nTUI启动失败: {e}")
            print("请使用 'codegraph stats' 或 'codegraph search' 命令代替。")

    def _run(self, stdscr) -> None:
        """curses主循环

        Args:
            stdscr: curses标准屏幕
        """
        import curses

        # 初始化颜色
        curses.start_color()
        curses.use_default_colors()
        curses.curs_set(0)  # 隐藏光标

        # 注册颜色对
        for color_id, (fg, bg) in self.theme.colors.items():
            try:
                curses.init_pair(color_id, fg, bg)
            except Exception:
                pass

        # 初始化搜索框
        input_box = InputBox(2, 0, 60, "输入搜索词...")
        input_box_active = False

        while self.running:
            max_y, max_x = stdscr.getmaxyx()

            # 清屏
            stdscr.clear()

            # 绘制标题栏
            self._draw_title_bar(stdscr, max_x)

            # 根据当前视图绘制内容
            if self.current_view == "overview":
                self._draw_overview(stdscr, max_x, max_y)
            elif self.current_view == "search":
                self._draw_search(stdscr, max_x, max_y, input_box)
            elif self.current_view == "stats":
                self._draw_stats(stdscr, max_x, max_y)
            elif self.current_view == "detail":
                self._draw_detail(stdscr, max_x, max_y)

            # 绘制状态栏
            self._draw_status_bar(stdscr, max_x, max_y)

            # 刷新
            stdscr.refresh()

            # 处理输入
            if input_box_active:
                try:
                    key = stdscr.getch()
                except Exception:
                    key = -1

                if key == 10:  # Enter
                    query = input_box.get_text()
                    if query:
                        self.search_results = self.search_engine.search(query)
                        self.current_view = "search"
                    input_box_active = False
                    input_box.clear()
                elif key == 27:  # Escape
                    input_box_active = False
                    input_box.clear()
                else:
                    input_box.handle_key(key)
            else:
                try:
                    key = stdscr.getch()
                except Exception:
                    key = -1

                if key == ord("q") or key == ord("Q"):
                    self.running = False
                elif key == ord("1"):
                    self.current_view = "overview"
                elif key == ord("2"):
                    self.current_view = "search"
                elif key == ord("3"):
                    self.current_view = "stats"
                elif key == ord("/"):
                    input_box_active = True
                    input_box.clear()
                elif key == ord("j") or key == 258:  # j or Down
                    if self.current_view == "search" and self.search_results:
                        pass  # TODO: 列表导航
                elif key == ord("k") or key == 259:  # k or Up
                    if self.current_view == "search" and self.search_results:
                        pass  # TODO: 列表导航

    def _draw_title_bar(self, stdscr, max_x: int) -> None:
        """绘制标题栏

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
        """
        import curses
        title = " CodeGraph-Lite "
        try:
            stdscr.addstr(0, 0, title, curses.color_pair(ThemeColor.TITLE) | curses.A_BOLD)
            # 版本信息
            version = "v1.0.0"
            stdscr.addstr(0, max_x - len(version) - 2, version, curses.color_pair(ThemeColor.DIM))
        except Exception:
            pass

    def _draw_status_bar(self, stdscr, max_x: int, max_y: int) -> None:
        """绘制底部状态栏

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
            max_y: 最大高度
        """
        import curses
        status_y = max_y - 1

        try:
            # 快捷键提示
            help_text = "[1]概览 [2]搜索 [3]统计 [/]搜索 [/]输入 [Q]退出"
            stdscr.addstr(status_y, 0, help_text, curses.color_pair(ThemeColor.DIM))

            # 状态消息
            if self.status_message:
                msg_x = max_x - len(self.status_message) - 2
                if msg_x > len(help_text):
                    stdscr.addstr(
                        status_y, msg_x,
                        self.status_message,
                        curses.color_pair(ThemeColor.INFO),
                    )
        except Exception:
            pass

    def _draw_overview(self, stdscr, max_x: int, max_y: int) -> None:
        """绘制概览视图

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
            max_y: 最大高度
        """
        import curses
        overview = self.analyzer.get_overview()

        y = 2

        # 基本统计
        stats_lines = [
            f"  节点总数: {overview['total_nodes']}",
            f"  边总数:   {overview['total_edges']}",
            f"  文件数:   {len(overview['files'])}",
            f"  语言:     {', '.join(overview['languages']) or '未知'}",
            f"  平均复杂度: {overview['avg_complexity']}",
            f"  复杂函数:   {overview['complex_functions']}",
        ]

        try:
            stdscr.addstr(y, 1, "项目概览", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 1
            for line in stats_lines:
                if y < max_y - 2:
                    stdscr.addstr(y, 1, line)
                    y += 1
        except Exception:
            pass

        # 节点类型分布
        y += 1
        try:
            stdscr.addstr(y, 1, "节点类型分布:", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 1
            for ntype, count in sorted(overview["node_types"].items()):
                if y < max_y - 2:
                    bar_len = min(count * 2, max_x - 25)
                    bar = "#" * bar_len
                    stdscr.addstr(y, 3, f"{ntype:12s} {count:4d} {bar}")
                    y += 1
        except Exception:
            pass

        # 边类型分布
        y += 1
        try:
            stdscr.addstr(y, 1, "关系类型分布:", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 1
            for etype, count in sorted(overview["edge_types"].items()):
                if y < max_y - 2:
                    bar_len = min(count * 2, max_x - 25)
                    bar = "#" * bar_len
                    stdscr.addstr(y, 3, f"{etype:12s} {count:4d} {bar}")
                    y += 1
        except Exception:
            pass

        # 热点函数
        y += 1
        try:
            stdscr.addstr(y, 1, "代码热点 (Top 5):", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 1
            hotspots = self.analyzer.get_hotspots(5)
            for hs in hotspots:
                if y < max_y - 2:
                    name = hs["name"]
                    fname = os.path.basename(hs["file"])
                    stdscr.addstr(
                        y, 3,
                        f"{name:20s} 复杂度:{hs['complexity']:3d}  {fname}:{hs['line']}",
                    )
                    y += 1
        except Exception:
            pass

    def _draw_search(self, stdscr, max_x: int, max_y: int, input_box: InputBox) -> None:
        """绘制搜索结果视图

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
            max_y: 最大高度
            input_box: 输入框
        """
        import curses
        y = 2

        try:
            stdscr.addstr(y, 1, f"搜索结果 ({len(self.search_results)} 个)", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 2
        except Exception:
            pass

        for result in self.search_results:
            if y >= max_y - 2:
                break

            name = result["name"]
            ntype = result["type"]
            fname = os.path.basename(result["file"])
            score = result["score"]
            preview = result.get("preview", "")

            try:
                stdscr.addstr(y, 1, f"[{ntype}]", curses.color_pair(ThemeColor.INFO))
                stdscr.addstr(y, 10, name, curses.color_pair(ThemeColor.TITLE))
                stdscr.addstr(y, 10 + len(name), f"  ({score:.1f})", curses.color_pair(ThemeColor.DIM))
                y += 1
                stdscr.addstr(y, 3, f"{fname}:{result['line']}", curses.color_pair(ThemeColor.DIM))
                y += 1
                if preview and y < max_y - 2:
                    display_preview = preview[:max_x - 5]
                    stdscr.addstr(y, 3, display_preview)
                    y += 1
                y += 1
            except Exception:
                pass

    def _draw_stats(self, stdscr, max_x: int, max_y: int) -> None:
        """绘制统计视图

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
            max_y: 最大高度
        """
        import curses
        y = 2

        try:
            stdscr.addstr(y, 1, "文件统计", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 2
        except Exception:
            pass

        file_stats = self.analyzer.get_file_stats()
        sorted_files = sorted(file_stats.items())

        for file_path, stats in sorted_files:
            if y >= max_y - 2:
                break

            fname = os.path.basename(file_path)
            try:
                stdscr.addstr(y, 1, fname, curses.color_pair(ThemeColor.TITLE))
                y += 1
                stdscr.addstr(
                    y, 3,
                    f"节点:{stats['node_count']}  "
                    f"函数:{stats['functions']}  "
                    f"类:{stats['classes']}  "
                    f"导入:{stats['imports']}  "
                    f"复杂度:{stats['total_complexity']}",
                )
                y += 2
            except Exception:
                pass

        # 耦合度分析
        y += 1
        try:
            stdscr.addstr(y, 1, "耦合度分析 (Top 10)", curses.color_pair(ThemeColor.HIGHLIGHT))
            y += 2
        except Exception:
            pass

        coupling = self.analyzer.compute_coupling()
        sorted_coupling = sorted(
            coupling.items(), key=lambda x: x[1]["instability"], reverse=True
        )[:10]

        for file_path, metrics in sorted_coupling:
            if y >= max_y - 2:
                break

            fname = os.path.basename(file_path)
            try:
                stdscr.addstr(y, 1, fname)
                stdscr.addstr(
                    y, max(30, len(fname) + 2),
                    f"Ca:{metrics['afferent_coupling']}  "
                    f"Ce:{metrics['efferent_coupling']}  "
                    f"I:{metrics['instability']:.2f}",
                    curses.color_pair(ThemeColor.DIM),
                )
                y += 1
            except Exception:
                pass

    def _draw_detail(self, stdscr, max_x: int, max_y: int) -> None:
        """绘制节点详情视图

        Args:
            stdscr: curses窗口对象
            max_x: 最大宽度
            max_y: 最大高度
        """
        import curses
        y = 2

        if not self.selected_node_name:
            try:
                stdscr.addstr(y, 1, "未选择节点", curses.color_pair(ThemeColor.WARNING))
            except Exception:
                pass
            return

        # 获取可视化输出
        viz_text = self.visualizer.visualize_node(self.selected_node_name)
        for line in viz_text.split("\n"):
            if y >= max_y - 2:
                break
            # 截断过长行
            display_line = line[:max_x - 2] if len(line) > max_x - 2 else line
            try:
                stdscr.addstr(y, 1, display_line)
            except Exception:
                pass
            y += 1

    def _run_fallback(self) -> None:
        """curses不可用时的回退模式（纯文本输出）"""
        print("\n" + "=" * 60)
        print("  CodeGraph-Lite 交互式仪表盘")
        print("  (curses不可用，使用简化模式)")
        print("=" * 60)

        overview = self.analyzer.get_overview()
        print(f"\n  节点总数: {overview['total_nodes']}")
        print(f"  边总数:   {overview['total_edges']}")
        print(f"  文件数:   {len(overview['files'])}")
        print(f"  语言:     {', '.join(overview['languages']) or '未知'}")
        print(f"  平均复杂度: {overview['avg_complexity']}")

        print("\n  节点类型分布:")
        for ntype, count in sorted(overview["node_types"].items()):
            bar = "#" * min(count * 2, 40)
            print(f"    {ntype:12s} {count:4d} {bar}")

        print("\n  代码热点 (Top 5):")
        hotspots = self.analyzer.get_hotspots(5)
        for hs in hotspots:
            fname = os.path.basename(hs["file"])
            print(f"    {hs['name']:20s} 复杂度:{hs['complexity']:3d}  {fname}:{hs['line']}")

        print("\n" + "=" * 60)
