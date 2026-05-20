"""JSON格式导出器

将代码图谱导出为JSON格式。
"""

import json
from typing import Optional

from codegraph_lite.models import CodeGraph


class JsonExporter:
    """JSON格式导出器"""

    def export(self, graph: CodeGraph, output_path: Optional[str] = None) -> str:
        """导出图谱为JSON格式

        Args:
            graph: 代码图谱
            output_path: 输出文件路径，为None时返回字符串

        Returns:
            JSON字符串
        """
        data = graph.to_dict()
        json_str = json.dumps(data, indent=2, ensure_ascii=False)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_str)

        return json_str
