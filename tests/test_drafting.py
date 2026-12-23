#!/usr/bin/env python3
"""drafting 底座的回归测试: 图幅/尺寸/引线/剖面线/确定性.

运行: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))

from svgkit import Svg  # noqa: E402
from svgkit.drafting import (  # noqa: E402
    circle,
    dim_h,
    dim_v,
    hatch_rect,
    leader,
)

NS = "{http://www.w3.org/2000/svg}"


class DraftingTests(unittest.TestCase):
    def test_sheet_units_and_viewbox(self) -> None:
        markup = Svg("297mm", "210mm", viewbox="0 0 297 210").render()
        root = ET.fromstring(markup)
        self.assertEqual(root.attrib["width"], "297mm")
        self.assertEqual(root.attrib["height"], "210mm")
        self.assertEqual(root.attrib["viewBox"], "0 0 297 210")

    def test_dim_h_has_arrowheads_and_label(self) -> None:
        svg = Svg("297mm", "210mm", viewbox="0 0 297 210").add(
            dim_h(20, 80, 30, 20, 20, "60")
        )
        markup = svg.render()
        ET.fromstring(markup)
        self.assertIn(">60</text>", markup)
        self.assertEqual(markup.count("<polygon"), 2)

    def test_dim_v_rotates_text(self) -> None:
        svg = Svg("297mm", "210mm", viewbox="0 0 297 210").add(
            dim_v(30, 20, 70, 40, 40, "50")
        )
        markup = svg.render()
        ET.fromstring(markup)
        self.assertIn("rotate(-90", markup)
        self.assertIn(">50</text>", markup)

    def test_leader_arrow_points_at_feature(self) -> None:
        svg = Svg("297mm", "210mm", viewbox="0 0 297 210").add(
            leader([(40, 50), (60, 40)], "R2")
        )
        markup = svg.render()
        ET.fromstring(markup)
        # 引线首点就是箭头尖端, 后面才是折线和文字.
        polygon = ET.fromstring(markup).find(f".//{NS}polygon")
        self.assertIsNotNone(polygon)
        points = polygon.attrib["points"]
        self.assertTrue(points.startswith("40,50"), points)
        self.assertIn(">R2</text>", markup)

    def test_hatch_lines_stay_inside_rectangle(self) -> None:
        box = (10.0, 20.0, 40.0, 30.0)
        svg = Svg("297mm", "210mm", viewbox="0 0 297 210").add(
            hatch_rect(*box, spacing=5.0, angle=45.0)
        )
        root = ET.fromstring(svg.render())
        lines = root.findall(f".//{NS}line")
        self.assertGreater(len(lines), 4)
        for element in lines:
            x1, y1 = float(element.attrib["x1"]), float(element.attrib["y1"])
            x2, y2 = float(element.attrib["x2"]), float(element.attrib["y2"])
            for x, y in ((x1, y1), (x2, y2)):
                self.assertGreaterEqual(x, box[0] - 1e-6)
                self.assertLessEqual(x, box[0] + box[2] + 1e-6)
                self.assertGreaterEqual(y, box[1] - 1e-6)
                self.assertLessEqual(y, box[1] + box[3] + 1e-6)

    def test_hatch_is_deterministic(self) -> None:
        def build() -> str:
            return Svg("297mm", "210mm", viewbox="0 0 297 210").add(
                hatch_rect(10, 20, 40, 30, spacing=4.0, angle=30.0)
            ).render()

        self.assertEqual(build(), build())

    def test_circle_fill_none_remains_unfilled(self) -> None:
        markup = Svg("297mm", "210mm", viewbox="0 0 297 210").add(
            circle(20, 30, 5, fill=None)
        ).render()
        root = ET.fromstring(markup)
        element = root.find(f".//{NS}circle")
        self.assertEqual(element.attrib["fill"], "none")


if __name__ == "__main__":
    unittest.main()
