#!/usr/bin/env python3
"""安装底板 A4 工程图示例的冻结参数.

是什么：一张 120×60×12 底板，四角附近有 4 个 Ø8 通孔和 Ø14×4 沉孔。
为什么：示例只演示图纸流程，尺寸故意保持小而对称；数值集中在这个文件里，方便改图。
"""

PLATE_X = 120.0
PLATE_Y = 60.0
PLATE_Z = 12.0

HOLE_X = 45.0
HOLE_Y = 20.0
THROUGH_D = 8.0
CBORE_D = 14.0
CBORE_DEPTH = 4.0

SHEET_W = 297.0
SHEET_H = 210.0
FRAME = (20.0, 10.0, 267.0, 190.0)

# A4 横向布局：(x, z) 与 (x, y) 的页面原点；所有视图都把模型 mm 乘 1:1 或 1:2。
MAIN_X0 = 45.0
MAIN_Z0 = 52.0
TOP_X0 = 45.0
TOP_Y0 = 70.0
SECTION_X0 = 195.0
SECTION_TOP = 78.0
SECTION_SCALE = 0.5
DETAIL_CX = 225.0
DETAIL_TOP = 112.0
DETAIL_SCALE = 2.0
