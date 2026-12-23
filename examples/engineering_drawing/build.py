#!/usr/bin/env python3
"""拼装 A4 安装底板工程图示例：主/俯视、A–A 剖视、B 沉孔放大和标题栏。

是什么：一张 297×210 mm 横向底板的少尺寸示例，演示真实物理图幅、比例换算、
第一角投影、剖面线、局部放大和沿页面的尺寸标注。
为什么：工程图最容易错的是“图元画对了但比例/尺寸/标题栏不一致”；这里把页面映射、
尺寸数值和图纸文字放在同一份可运行的代码里，方便对照 references/engineering-drawing.md。
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
sys.path.insert(0, str(HERE))

from constants import (  # noqa: E402
    CBORE_D,
    CBORE_DEPTH,
    DETAIL_CX,
    DETAIL_SCALE,
    DETAIL_TOP,
    FRAME,
    HOLE_X,
    HOLE_Y,
    MAIN_X0,
    MAIN_Z0,
    PLATE_X,
    PLATE_Y,
    PLATE_Z,
    SECTION_SCALE,
    SECTION_TOP,
    SECTION_X0,
    SHEET_H,
    SHEET_W,
    THROUGH_D,
    TOP_X0,
    TOP_Y0,
)
from svgkit import Group, Polygon, Rect, Svg  # noqa: E402
from svgkit.drafting import (  # noqa: E402
    ACCENT,
    FONT_STACK,
    INK,
    LW_FRAME,
    LW_OUTLINE,
    MUTED,
    PAPER,
    arrowhead,
    centerline,
    circle,
    dim_h,
    dim_v,
    hatch_rect,
    hidden_line,
    line,
    text,
)

OUT_SVG = SKILL_ROOT / "assets" / "engineering_drawing.svg"


def _segments(start: float, end: float, cuts: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """返回 [start,end] 去掉 cuts 后的剩余线段，用于画被孔打断的轮廓。"""
    clipped = sorted(
        (max(start, a), min(end, b))
        for a, b in cuts
        if b > start and a < end
    )
    result = []
    cursor = start
    for a, b in clipped:
        if a > cursor + 1e-9:
            result.append((cursor, a))
        cursor = max(cursor, b)
    if cursor < end - 1e-9:
        result.append((cursor, end))
    return result


def _counterbored_section(
    left: float,
    right: float,
    top: float,
    thickness: float,
    holes: list[float],
    scale: float,
    *,
    hatch_spacing: float,
) -> list:
    r_cb = CBORE_D / 2 * scale
    r_th = THROUGH_D / 2 * scale
    depth = CBORE_DEPTH * scale
    bottom = top + thickness

    elements: list = [hatch_rect(left, top, right - left, thickness, spacing=hatch_spacing, angle=45)]
    for cx in holes:
        elements.append(
            Polygon(
                [
                    (cx - r_cb, top),
                    (cx + r_cb, top),
                    (cx + r_cb, top + depth),
                    (cx + r_th, top + depth),
                    (cx + r_th, bottom),
                    (cx - r_th, bottom),
                    (cx - r_th, top + depth),
                    (cx - r_cb, top + depth),
                ],
                fill=PAPER,
                stroke="none",
            )
        )
    # 顶面和底面轮廓被沉孔/通孔打断。
    for x1, x2 in _segments(left, right, [(cx - r_cb, cx + r_cb) for cx in holes]):
        elements.append(line(x1, top, x2, top, width=LW_OUTLINE))
    for x1, x2 in _segments(left, right, [(cx - r_th, cx + r_th) for cx in holes]):
        elements.append(line(x1, bottom, x2, bottom, width=LW_OUTLINE))
    elements.append(line(left, top, left, bottom, width=LW_OUTLINE))
    elements.append(line(right, top, right, bottom, width=LW_OUTLINE))

    for cx in holes:
        elements += [
            line(cx - r_cb, top, cx - r_cb, top + depth, width=LW_OUTLINE),
            line(cx + r_cb, top, cx + r_cb, top + depth, width=LW_OUTLINE),
            line(cx - r_cb, top + depth, cx - r_th, top + depth, width=LW_OUTLINE),
            line(cx + r_th, top + depth, cx + r_cb, top + depth, width=LW_OUTLINE),
            line(cx - r_th, top + depth, cx - r_th, bottom, width=LW_OUTLINE),
            line(cx + r_th, top + depth, cx + r_th, bottom, width=LW_OUTLINE),
            centerline(cx, top - 2.0, cx, bottom + 2.0),
        ]
    return elements


def sheet_frame() -> Group:
    elements: list = [Rect(*FRAME, fill=PAPER, stroke=INK, stroke_width=LW_FRAME)]
    left, top, width, height = FRAME
    cols, rows = 6, 4
    col_w, row_h = width / cols, height / rows
    for index in range(1, cols):
        x = left + col_w * index
        elements.append(line(x, 6.0, x, 10.0, width=0.25))
        elements.append(line(x, 200.0, x, 204.0, width=0.25))
    for index in range(1, rows):
        y = top + row_h * index
        elements.append(line(16.0, y, 20.0, y, width=0.25))
        elements.append(line(287.0, y, 291.0, y, width=0.25))
    for index in range(cols):
        x = left + col_w * (index + 0.5)
        elements.append(text(x, 8.3, str(index + 1), size=1.8, color=MUTED, anchor="middle"))
        elements.append(text(x, 203.0, str(index + 1), size=1.8, color=MUTED, anchor="middle"))
    for index in range(rows):
        y = top + row_h * (index + 0.5) + 0.6
        elements.append(text(10.0, y, chr(ord("A") + index), size=1.8, color=MUTED, anchor="middle"))
        elements.append(text(292.0, y, chr(ord("A") + index), size=1.8, color=MUTED, anchor="middle"))
    return Group(*elements, id="sheet-frame")


def header() -> Group:
    return Group(
        text(26, 18.3, "安装底板", size=3.5, color=INK, weight="bold"),
        text(52, 18.3, "A4 工程图示例", size=2.3, color=ACCENT, weight="bold"),
        line(26, 21.0, 170, 21.0, width=0.5, color=ACCENT),
        text(
            26,
            25.4,
            "120 × 60 × 12 · 4× Ø8 通孔 / Ø14×4 沉孔 · 孔位 ±45 / ±20"
            " · 主/俯 1:1 · A–A 1:2 · B 2:1",
            size=1.8,
            color=MUTED,
        ),
        id="header",
    )


def main_view() -> Group:
    top = MAIN_Z0 - PLATE_Z
    bottom = MAIN_Z0
    elements = [
        text(45, 32.5, "主视图 1:1", size=2.8, color=ACCENT, weight="bold"),
        Rect(MAIN_X0, top, PLATE_X, PLATE_Z, fill=PAPER, stroke=INK, stroke_width=LW_OUTLINE),
    ]
    for cx in (MAIN_X0 + PLATE_X / 2 - HOLE_X, MAIN_X0 + PLATE_X / 2 + HOLE_X):
        # 沉孔段 Ø14 从顶面到深 4；通孔段 Ø8 从沉孔底到下表面。
        for x in (cx - CBORE_D / 2, cx + CBORE_D / 2):
            elements.append(hidden_line(x, top, x, top + CBORE_DEPTH))
        for x in (cx - THROUGH_D / 2, cx + THROUGH_D / 2):
            elements.append(hidden_line(x, top + CBORE_DEPTH, x, bottom))
        elements.append(hidden_line(cx - CBORE_D / 2, top + CBORE_DEPTH, cx - THROUGH_D / 2, top + CBORE_DEPTH))
        elements.append(hidden_line(cx + THROUGH_D / 2, top + CBORE_DEPTH, cx + CBORE_D / 2, top + CBORE_DEPTH))
        elements.append(centerline(cx, top - 2.0, cx, bottom + 2.0))

    elements.append(dim_h(MAIN_X0, MAIN_X0 + PLATE_X, 37.0, top, top, "120"))
    elements.append(
        dim_v(
            x=38.5,
            y1=top,
            y2=bottom,
            anchor_x1=MAIN_X0,
            anchor_x2=MAIN_X0,
            value="12",
        )
    )
    return Group(*elements, id="main-view")


def top_view() -> Group:
    elements = [
        text(45, 63.0, "俯视图 1:1", size=2.8, color=ACCENT, weight="bold"),
        Rect(TOP_X0, TOP_Y0, PLATE_X, PLATE_Y, fill=PAPER, stroke=INK, stroke_width=LW_OUTLINE),
    ]
    cx0 = TOP_X0 + PLATE_X / 2
    cy0 = TOP_Y0 + PLATE_Y / 2
    for x_off in (-HOLE_X, HOLE_X):
        for y_off in (-HOLE_Y, HOLE_Y):
            px, py = cx0 + x_off, cy0 + y_off
            elements.append(circle(px, py, CBORE_D / 2, width=0.35, fill=None))
            elements.append(circle(px, py, THROUGH_D / 2, width=LW_OUTLINE, fill=None))
            elements.append(centerline(px - 9.5, py, px + 9.5, py))
            elements.append(centerline(px, py - 9.5, px, py + 9.5))

    # 60 整体宽度放在左侧；孔位 ±45/±20 写入技术要求，避免尺寸和剖切符号挤在一起。
    elements.append(dim_h(60.0, 150.0, 136.0, TOP_Y0 + PLATE_Y, TOP_Y0 + PLATE_Y, "90"))
    elements.append(
        dim_v(
            x=31.0,
            y1=TOP_Y0,
            y2=TOP_Y0 + PLATE_Y,
            anchor_x1=TOP_X0,
            anchor_x2=TOP_X0,
            value="60",
        )
    )

    # A–A 剖切面过上方孔排；箭头向下，剖视图放在右侧。
    cut_y = cy0 - HOLE_Y
    elements.append(line(42.0, cut_y, 168.0, cut_y, width=0.5, dash="6 1.5 1 1.5"))
    for x in (42.0, 168.0):
        elements.append(line(x, cut_y, x, cut_y + 6.0, width=0.5))
        elements.append(arrowhead(x, cut_y + 6.0, 0, 1, length=2.6, width=0.9))
        elements.append(text(x, cut_y - 2.0, "A", size=2.5, color=ACCENT, weight="bold", anchor="middle"))
    return Group(*elements, id="top-view")


def section_a() -> Group:
    elements: list = [
        text(SECTION_X0, 62.5, "A–A 1:2", size=2.8, color=ACCENT, weight="bold")
    ]
    top = SECTION_TOP
    thickness = PLATE_Z * SECTION_SCALE
    left = SECTION_X0
    right = left + PLATE_X * SECTION_SCALE
    cx = (left + right) / 2
    holes = [cx - HOLE_X * SECTION_SCALE, cx + HOLE_X * SECTION_SCALE]
    elements.extend(_counterbored_section(left, right, top, thickness, holes, SECTION_SCALE, hatch_spacing=1.5))
    elements.append(dim_h(holes[0], holes[1], 70.0, top, top, "90"))
    elements.append(
        dim_v(
            x=188.5,
            y1=top,
            y2=top + thickness,
            anchor_x1=left,
            anchor_x2=left,
            value="12",
        )
    )
    # B 详图取自右侧沉孔；局部放大在右下。
    elements.append(circle(holes[1], top, 4.5, width=0.25, fill=None))
    elements.append(text(holes[1] + 5.5, top - 1.5, "B", size=2.5, color=ACCENT, weight="bold"))
    return Group(*elements, id="section-a")


def detail_b() -> Group:
    elements: list = [text(205, 101.5, "B 沉孔 2:1", size=2.8, color=ACCENT, weight="bold")]
    top = DETAIL_TOP
    thickness = PLATE_Z * DETAIL_SCALE
    left = DETAIL_CX - 10 * DETAIL_SCALE
    right = DETAIL_CX + 10 * DETAIL_SCALE
    elements.extend(
        _counterbored_section(
            left,
            right,
            top,
            thickness,
            [DETAIL_CX],
            DETAIL_SCALE,
            hatch_spacing=2.4,
        )
    )
    elements.append(
        dim_h(
            DETAIL_CX - CBORE_D / 2 * DETAIL_SCALE,
            DETAIL_CX + CBORE_D / 2 * DETAIL_SCALE,
            106.5,
            top,
            top,
            "Ø14",
        )
    )
    elements.append(
        dim_h(
            DETAIL_CX - THROUGH_D / 2 * DETAIL_SCALE,
            DETAIL_CX + THROUGH_D / 2 * DETAIL_SCALE,
            142.0,
            top + thickness,
            top + thickness,
            "Ø8",
        )
    )
    elements.append(
        dim_v(
            x=250.0,
            y1=top,
            y2=top + CBORE_DEPTH * DETAIL_SCALE,
            anchor_x1=DETAIL_CX + CBORE_D / 2 * DETAIL_SCALE,
            anchor_x2=DETAIL_CX + CBORE_D / 2 * DETAIL_SCALE,
            value="4",
        )
    )
    return Group(*elements, id="detail-b")


def notes() -> Group:
    elements: list = []
    x, y = 24.0, 166.0
    elements.append(text(x, y, "技术要求", size=2.6, color=ACCENT, weight="bold"))
    elements.append(line(x, y + 1.7, x + 22.0, y + 1.7, width=0.5, color=ACCENT))
    lines = [
        "1. 尺寸单位 mm；未注公差按 GB/T 1804-m。",
        "2. 4× Ø8 通孔；顶部 Ø14×4 沉孔；孔位 X=±45、Y=±20。",
        "3. 去毛刺，锐边倒钝；未注圆角 R2。",
        "4. 材料 SUS304；本图为技能示例，尺寸仅作演示。",
    ]
    for index, value in enumerate(lines):
        elements.append(text(x, y + 6.0 + index * 4.0, value, size=2.0, color=INK))
    return Group(*elements, id="notes")


def title_block() -> Group:
    x0, y0, w, h = 180.0, 172.0, 107.0, 28.0
    elements: list = [Rect(x0, y0, w, h, fill=PAPER, stroke=INK, stroke_width=0.6)]
    row1_h = 9.0
    elements.append(line(x0, y0 + row1_h, x0 + w, y0 + row1_h, width=0.5))
    elements.append(line(x0 + 61, y0, x0 + 61, y0 + row1_h, width=0.35))
    elements.append(text(x0 + 3.5, y0 + 6.3, "安装底板", size=3.2, color=INK, weight="bold"))
    elements.append(text(x0 + 64, y0 + 3.1, "图号", size=1.8, color=MUTED))
    elements.append(text(x0 + 64, y0 + 7.0, "EX-A4-01", size=1.9, color=ACCENT, weight="bold"))

    row_h = (h - row1_h) / 3
    col_w = w / 3
    for index in range(1, 3):
        elements.append(line(x0 + col_w * index, y0 + row1_h, x0 + col_w * index, y0 + h, width=0.35))
    rows = [
        ("材料", "SUS304", "比例", "1:1", "图幅", "A4"),
        ("单位", "mm", "投影", "第一角", "页", "1/1"),
        ("版本", "A", "日期", "2026-12-23", "状态", "技能示例"),
    ]
    for row_index, row in enumerate(rows):
        top = y0 + row1_h + row_h * row_index
        if row_index:
            elements.append(line(x0, top, x0 + w, top, width=0.35))
        for col_index in range(3):
            label, value = row[col_index * 2], row[col_index * 2 + 1]
            cx = x0 + col_w * col_index + 3.0
            elements.append(text(cx, top + 2.2, label, size=1.8, color=MUTED))
            elements.append(text(cx, top + 5.0, value, size=1.9, color=INK))
    return Group(*elements, id="title-block")


def build() -> Svg:
    svg = Svg(
        f"{SHEET_W:g}mm",
        f"{SHEET_H:g}mm",
        viewbox=f"0 0 {SHEET_W:g} {SHEET_H:g}",
        attrs={"font-family": FONT_STACK},
    )
    svg.add(
        Rect(0, 0, SHEET_W, SHEET_H, fill=PAPER),
        sheet_frame(),
        header(),
        main_view(),
        top_view(),
        section_a(),
        detail_b(),
        notes(),
        title_block(),
    )
    return svg


def main() -> None:
    svg = build()
    svg.save(OUT_SVG)
    print(f"wrote {OUT_SVG} ({OUT_SVG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
