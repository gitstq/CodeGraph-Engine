"""CodeGraph-Lite 命令行接口

提供scan、search、compress、export、stats、tui、viz等命令。
"""

import argparse
import json
import os
import sys
from typing import Optional

from codegraph_lite import __version__
from codegraph_lite.config import Config
from codegraph_lite.graph.builder import GraphBuilder
from codegraph_lite.graph.analyzer import GraphAnalyzer
from codegraph_lite.graph.visualizer import GraphVisualizer
from codegraph_lite.compress.context import ContextCompressor
from codegraph_lite.compress.tokenizer import Tokenizer
from codegraph_lite.search.engine import SearchEngine
from codegraph_lite.export.json_export import JsonExporter
from codegraph_lite.export.markdown_export import MarkdownExporter
from codegraph_lite.export.dot_export import DotExporter
from codegraph_lite.tui.dashboard import Dashboard
from codegraph_lite.utils.stats import StatsCollector


def create_parser() -> argparse.ArgumentParser:
    """创建命令行参数解析器

    Returns:
        配置好的ArgumentParser实例
    """
    parser = argparse.ArgumentParser(
        prog="codegraph",
        description="CodeGraph-Lite: 轻量级本地代码语义图谱构建与AI上下文优化引擎",
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"CodeGraph-Lite v{__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # scan 命令
    scan_parser = subparsers.add_parser("scan", help="扫描代码仓库，构建语义图谱")
    scan_parser.add_argument("path", nargs="?", default=".", help="要扫描的目录路径")
    scan_parser.add_argument("-o", "--output", help="输出文件路径（JSON格式）")
    scan_parser.add_argument("--exclude", nargs="*", help="额外排除的目录")
    scan_parser.add_argument("--verbose", action="store_true", help="显示详细输出")

    # search 命令
    search_parser = subparsers.add_parser("search", help="搜索代码实体")
    search_parser.add_argument("query", help="搜索关键词")
    search_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    search_parser.add_argument("-n", "--limit", type=int, default=20, help="结果数量限制")
    search_parser.add_argument("-t", "--type", help="限定节点类型（如 Function, Class）")

    # compress 命令
    compress_parser = subparsers.add_parser("compress", help="压缩代码上下文（为LLM优化）")
    compress_parser.add_argument("query", help="查询关键词")
    compress_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    compress_parser.add_argument("--tokens", type=int, default=4096, help="最大token数")
    compress_parser.add_argument("-o", "--output", help="输出文件路径")

    # export 命令
    export_parser = subparsers.add_parser("export", help="导出图谱")
    export_parser.add_argument("format", choices=["json", "markdown", "md", "dot"], help="导出格式")
    export_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    export_parser.add_argument("-o", "--output", help="输出文件路径")

    # stats 命令
    stats_parser = subparsers.add_parser("stats", help="显示统计信息")
    stats_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    stats_parser.add_argument("--detail", action="store_true", help="显示详细信息")

    # tui 命令
    tui_parser = subparsers.add_parser("tui", help="启动交互式仪表盘")
    tui_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    tui_parser.add_argument("--theme", choices=["dark", "light"], default="dark", help="主题")

    # viz 命令
    viz_parser = subparsers.add_parser("viz", help="可视化某个实体的关系")
    viz_parser.add_argument("name", help="实体名称")
    viz_parser.add_argument("-p", "--path", default=".", help="代码目录路径")
    viz_parser.add_argument("-d", "--depth", type=int, default=2, help="遍历深度")

    return parser


def _build_graph(path: str, config: Optional[Config] = None) -> "CodeGraph":
    """构建图谱的辅助函数

    Args:
        path: 代码目录路径
        config: 配置对象

    Returns:
        构建完成的代码图谱
    """
    from codegraph_lite.models import CodeGraph

    cfg = config or Config()
    cfg.root_path = path

    builder = GraphBuilder(cfg)
    return builder.build(path)


def cmd_scan(args: argparse.Namespace) -> int:
    """执行scan命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    config = Config()
    config.verbose = args.verbose

    if args.exclude:
        config.exclude_dirs.update(args.exclude)

    print(f"正在扫描: {os.path.abspath(args.path)}")

    try:
        graph = _build_graph(args.path, config)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    print(f"扫描完成: {graph.node_count()} 个节点, {graph.edge_count()} 条边")

    # 输出结果
    if args.output:
        exporter = JsonExporter()
        exporter.export(graph, args.output)
        print(f"图谱已保存到: {args.output}")
    elif args.verbose:
        # 详细输出
        analyzer = GraphAnalyzer(graph)
        overview = analyzer.get_overview()
        print(f"\n文件数: {len(overview['files'])}")
        print(f"语言: {', '.join(overview['languages']) or '未知'}")
        print(f"平均复杂度: {overview['avg_complexity']}")
        print(f"复杂函数数: {overview['complex_functions']}")

        print("\n节点类型分布:")
        for ntype, count in sorted(overview["node_types"].items(), key=lambda x: -x[1]):
            print(f"  {ntype}: {count}")

    return 0


def cmd_search(args: argparse.Namespace) -> int:
    """执行search命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    engine = SearchEngine(graph)

    node_types = [args.type] if args.type else None
    results = engine.search(args.query, limit=args.limit, node_types=node_types)

    if not results:
        print(f"未找到与 '{args.query}' 相关的结果")
        return 0

    print(f"找到 {len(results)} 个结果:\n")

    for i, result in enumerate(results, 1):
        name = result["name"]
        ntype = result["type"]
        fname = os.path.basename(result["file"])
        score = result["score"]
        preview = result.get("preview", "")

        print(f"  {i}. [{ntype}] {name} (相关度: {score:.2f})")
        print(f"     文件: {fname}:{result['line']}")
        if preview:
            print(f"     预览: {preview}")
        print()

    return 0


def cmd_compress(args: argparse.Namespace) -> int:
    """执行compress命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    compressor = ContextCompressor(graph)
    context = compressor.compress(args.query, max_tokens=args.tokens)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(context)
        print(f"上下文已保存到: {args.output}")
    else:
        print(context)

    # 显示token统计
    token_count = Tokenizer.count_tokens(context)
    print(f"\n[Token统计] 总计约 {token_count} tokens (上限: {args.tokens})")

    return 0


def cmd_export(args: argparse.Namespace) -> int:
    """执行export命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    fmt = args.format.lower()
    output_path = args.output

    if fmt == "json":
        exporter = JsonExporter()
        if not output_path:
            output_path = "codegraph.json"
        result = exporter.export(graph, output_path)
        if not args.output:
            print(result)

    elif fmt in ("markdown", "md"):
        exporter = MarkdownExporter()
        if not output_path:
            output_path = "codegraph.md"
        exporter.export(graph, output_path)

    elif fmt == "dot":
        exporter = DotExporter()
        if not output_path:
            output_path = "codegraph.dot"
        exporter.export(graph, output_path)

    print(f"已导出到: {output_path}")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    """执行stats命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    analyzer = GraphAnalyzer(graph)
    overview = analyzer.get_overview()

    print("=" * 50)
    print("  CodeGraph-Lite 统计信息")
    print("=" * 50)
    print(f"\n  节点总数:     {StatsCollector.format_number(overview['total_nodes'])}")
    print(f"  边总数:       {StatsCollector.format_number(overview['total_edges'])}")
    print(f"  文件数:       {len(overview['files'])}")
    print(f"  语言:         {', '.join(overview['languages']) or '未知'}")
    print(f"  平均复杂度:   {overview['avg_complexity']}")
    print(f"  复杂函数数:   {overview['complex_functions']}")

    print("\n  节点类型分布:")
    for ntype, count in sorted(overview["node_types"].items(), key=lambda x: -x[1]):
        bar = "#" * min(count, 30)
        print(f"    {ntype:12s} {StatsCollector.format_number(count):>8s}  {bar}")

    print("\n  关系类型分布:")
    for etype, count in sorted(overview["edge_types"].items(), key=lambda x: -x[1]):
        bar = "#" * min(count, 30)
        print(f"    {etype:12s} {StatsCollector.format_number(count):>8s}  {bar}")

    if args.detail:
        print("\n  代码热点 (Top 10):")
        hotspots = analyzer.get_hotspots(10)
        for hs in hotspots:
            fname = os.path.basename(hs["file"])
            print(
                f"    {hs['name']:25s} 复杂度:{hs['complexity']:3d}  "
                f"行数:{hs['lines']:4d}  {fname}:{hs['line']}"
            )

        print("\n  耦合度分析:")
        coupling = analyzer.compute_coupling()
        sorted_coupling = sorted(
            coupling.items(), key=lambda x: x[1]["instability"], reverse=True
        )[:10]
        for file_path, metrics in sorted_coupling:
            fname = os.path.basename(file_path)
            print(
                f"    {fname:30s} "
                f"Ca:{metrics['afferent_coupling']:3d}  "
                f"Ce:{metrics['efferent_coupling']:3d}  "
                f"I:{metrics['instability']:.2f}"
            )

    print("\n" + "=" * 50)
    return 0


def cmd_tui(args: argparse.Namespace) -> int:
    """执行tui命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    dashboard = Dashboard(graph, theme_name=args.theme)
    dashboard.run()
    return 0


def cmd_viz(args: argparse.Namespace) -> int:
    """执行viz命令

    Args:
        args: 命令行参数

    Returns:
        退出码
    """
    try:
        graph = _build_graph(args.path)
    except FileNotFoundError as e:
        print(f"错误: {e}", file=sys.stderr)
        return 1

    visualizer = GraphVisualizer(graph)
    result = visualizer.visualize_node(args.name, max_depth=args.depth)
    print(result)
    return 0


def main(argv: Optional[list] = None) -> int:
    """CLI主入口函数

    Args:
        argv: 命令行参数列表，为None时使用sys.argv

    Returns:
        退出码
    """
    parser = create_parser()
    args = parser.parse_args(argv)

    if not args.command:
        parser.print_help()
        return 0

    # 命令分发
    commands = {
        "scan": cmd_scan,
        "search": cmd_search,
        "compress": cmd_compress,
        "export": cmd_export,
        "stats": cmd_stats,
        "tui": cmd_tui,
        "viz": cmd_viz,
    }

    handler = commands.get(args.command)
    if handler:
        return handler(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    sys.exit(main())
