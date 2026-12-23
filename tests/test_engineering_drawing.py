#!/usr/bin/env python3
"""工程图示例的回归测试: A4 图幅、标题栏和确定性.

运行: python3 -m unittest discover -s tests
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = SKILL_ROOT / "examples" / "engineering_drawing"


def _load_builder():
    sys.path.insert(0, str(SKILL_ROOT / "scripts"))
    sys.path.insert(0, str(EXAMPLE))
    spec = importlib.util.spec_from_file_location("engineering_drawing_build", EXAMPLE / "build.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class EngineeringDrawingTests(unittest.TestCase):
    def test_a4_and_deterministic(self) -> None:
        builder = _load_builder()
        first = builder.build().render()
        second = builder.build().render()
        self.assertEqual(first, second)
        root = ET.fromstring(first)
        self.assertEqual(root.attrib["width"], "297mm")
        self.assertEqual(root.attrib["height"], "210mm")
        self.assertIn("A-A", first.replace("A–A", "A-A"))
        self.assertIn("B 沉孔 2:1", first)
        self.assertIn("第一角", first)
        self.assertIn("A4", first)


if __name__ == "__main__":
    unittest.main()
