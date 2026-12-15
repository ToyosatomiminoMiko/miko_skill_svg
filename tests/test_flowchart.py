#!/usr/bin/env python3
"""flowchart 底座的回归测试: 符号/布局/回路/确定性/文本折行.

运行: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from svgkit.flowchart import Flowchart, estimate_text_width, wrap_text  # noqa: E402


def _branch_chart(terminator_shape: str = "parallelogram") -> Flowchart:
    chart = Flowchart(
        title="示例",
        subtitle="flowchart 自检",
        id_prefix="t-",
        terminator_shape=terminator_shape,
    )
    start = chart.start("开始")
    process = chart.step("处理一：读取输入并校验")
    check = chart.decision("合格？")
    ok = chart.end("结束")
    bad = chart.end("不合格")
    chart.connect(start, process)
    chart.connect(process, check)
    chart.connect(check, ok, label="是")
    chart.connect(check, bad, label="否")
    return chart


def _edge_vertex_counts(markup: str, prefix: str = "t-") -> list[int]:
    root = ET.fromstring(markup)
    ns = "{http://www.w3.org/2000/svg}"
    edges = root.find(f"{ns}g[@id='{prefix}edges']")
    assert edges is not None
    return [
        len(polyline.attrib["points"].split())
        for polyline in edges.findall(f"{ns}polyline")
    ]


class FlowchartTests(unittest.TestCase):
    def test_build_is_deterministic_and_parses(self) -> None:
        chart = _branch_chart()
        first = chart.build().render()
        second = chart.build().render()
        self.assertEqual(first, second)
        ET.fromstring(first)

    def test_standard_symbols_are_used(self) -> None:
        markup = _branch_chart().build().render()
        # 起止框用平行四边形, 处理框用矩形, 判断框用菱形, 箭头用折线 + polygon.
        self.assertIn("<rect", markup)
        self.assertIn("<polygon", markup)
        self.assertIn("<polyline", markup)
        # 两个起止框都是终止符填色的 4 点 polygon, 不是圆角矩形.
        self.assertGreaterEqual(markup.count('fill="#e8f1fb"'), 2)
        self.assertNotRegex(markup, r'<rect[^>]*fill="#e8f1fb"')
        # 判断框是 4 个顶点的 polygon.
        self.assertRegex(
            markup,
            r'<polygon points="[^"]*" fill="#fff7e0"',
        )

    def test_prefix_keeps_group_ids_unique(self) -> None:
        markup = _branch_chart().build().render()
        self.assertIn('id="t-edges"', markup)
        self.assertIn('id="t-nodes"', markup)
        self.assertIn('id="t-node-1"', markup)

    def test_io_uses_parallelogram(self) -> None:
        chart = Flowchart(title="输入输出")
        start = chart.start("开始")
        data = chart.io("输入：毛坯")
        chart.connect(start, data)
        chart.connect(data, chart.end("结束"))
        markup = chart.build().render()
        ET.fromstring(markup)
        self.assertIn('fill="#eaf5ea"', markup)

    def test_stadium_terminator_is_opt_in(self) -> None:
        chart = _branch_chart("stadium")
        markup = chart.build().render()
        ET.fromstring(markup)
        # 指定 stadium 时起止框是终止符填色的圆角矩形.
        self.assertRegex(markup, r'<rect[^>]*fill="#e8f1fb"')
        self.assertNotRegex(markup, r'<polygon[^>]*fill="#e8f1fb"')

    def test_side_branch_uses_one_bend_when_path_is_clear(self) -> None:
        vertex_counts = _edge_vertex_counts(_branch_chart().build().render())
        # 两个判断分支都在出线侧且横线无遮挡: 各只保留一个拐点, 不应再有五点的折返.
        self.assertEqual(vertex_counts.count(3), 2)
        self.assertNotIn(5, vertex_counts)

    def test_wide_decision_spreads_children_outside_for_one_bend(self) -> None:
        chart = Flowchart(title="宽判断")
        start = chart.start("开始")
        check = chart.decision("这是一个很长很宽需要判断的节点吗？")
        no = chart.end("否")
        yes = chart.end("是")
        chart.connect(start, check)
        chart.connect(check, no, label="否")
        chart.connect(check, yes, label="是")
        vertex_counts = _edge_vertex_counts(chart.build().render(), prefix="")
        # 宽菱形下方的孩子被推到两侧顶点之外, 两条分支都不需要折返.
        self.assertLessEqual(max(vertex_counts), 3)
        self.assertNotIn(5, vertex_counts)

    def test_loop_is_layouted_without_error(self) -> None:
        chart = Flowchart(title="回路")
        start = chart.start("开始")
        process = chart.step("校直")
        check = chart.decision("直线度合格？")
        chart.connect(start, process)
        chart.connect(process, check)
        chart.connect(check, chart.end("结束"), label="是")
        chart.connect(check, process, label="否")
        markup = chart.build().render()
        ET.fromstring(markup)
        self.assertIn('id="edge-labels"', markup)

    def test_skip_edge_keeps_nodes_separate(self) -> None:
        chart = Flowchart(title="跨层")
        start = chart.start("开始")
        check = chart.decision("需焊接？")
        weld = chart.step("焊接")
        finish = chart.end("结束")
        chart.connect(start, check)
        chart.connect(check, weld, label="是")
        chart.connect(check, finish, label="否")
        chart.connect(weld, finish)
        markup = chart.build().render()
        ET.fromstring(markup)
        self.assertGreaterEqual(markup.count("<polyline"), 4)

    def test_wrap_text_never_starts_with_closing_punctuation(self) -> None:
        text = "车一凸一凹止口；TIG + ER316L 对接焊，焊后车外壁焊缝余高"
        lines = wrap_text(text, 120, 17)
        self.assertGreater(len(lines), 1)
        for line in lines:
            self.assertFalse(line.startswith(("，", "。", "；", "）")), line)
            self.assertLessEqual(
                estimate_text_width(line, 17), 120 + 17, line
            )

    def test_empty_chart_raises(self) -> None:
        with self.assertRaises(ValueError):
            Flowchart().build()


if __name__ == "__main__":
    unittest.main()
