#!/usr/bin/env python3
"""工程图用的 SVG 制图底座：线型、箭头、尺寸、引线、剖面线。

是什么：把机械制图里重复出现的尺寸线、延长线、箭头、引线、中心线和剖面线封装成
返回 svgkit 图元的纯函数。
为什么：尺寸和线型的默认值分散在各视图里时，改纸张、比例或字号一定会漏改；这里只
负责页面几何，不负责读取模型，数值由调用方按图纸比例换算后再传入。
"""

from __future__ import annotations

import math

from .serialize import fmt
from .shapes import Circle, Group, Line, Polygon, Polyline, Text

INK = "#14181f"
ACCENT = "#17364d"
MUTED = "#4b5563"
PAPER = "#ffffff"

FONT_STACK = "Noto Sans CJK SC, Source Han Sans SC, Noto Sans CJK JP, sans-serif"

LW_OUTLINE = 0.5
LW_THIN = 0.25
LW_HIDDEN = 0.25
LW_CENTER = 0.18
LW_HATCH = 0.17
LW_FRAME = 0.7

DIM_SIZE = 2.5


def _dash_attrs(dash: str | None) -> dict[str, str] | None:
    return {"stroke-dasharray": dash} if dash else None


def line(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    *,
    width: float = LW_THIN,
    color: str = INK,
    dash: str | None = None,
) -> Line:
    return Line(
        x1,
        y1,
        x2,
        y2,
        fill="none",
        stroke=color,
        stroke_width=width,
        stroke_linecap="round",
        attrs=_dash_attrs(dash),
    )


def polyline(
    points: list[tuple[float, float]],
    *,
    width: float = LW_THIN,
    color: str = INK,
    dash: str | None = None,
    closed: bool = False,
    fill: str | None = None,
) -> Polygon | Polyline:
    style = dict(
        fill=fill if fill is not None else "none",
        stroke=color,
        stroke_width=width,
        stroke_linecap="round",
        stroke_linejoin="round",
        attrs=_dash_attrs(dash),
    )
    if closed:
        return Polygon(points, **style)
    return Polyline(points, **style)


def text(
    x: float,
    y: float,
    value: str,
    *,
    size: float = DIM_SIZE,
    color: str = INK,
    anchor: str = "start",
    weight: str | int | None = None,
    extra: dict[str, str] | None = None,
) -> Text:
    return Text(
        x,
        y,
        value,
        font_family=FONT_STACK,
        font_size=size,
        font_weight=weight,
        text_anchor=anchor,
        fill=color,
        attrs=extra,
    )


def text_mid(
    x: float,
    y: float,
    value: str,
    *,
    size: float = DIM_SIZE,
    color: str = INK,
    weight: str | int | None = None,
) -> Text:
    """以 y 为文字视觉中心放一行字。"""
    return text(x, y + size * 0.35, value, size=size, color=color, anchor="middle", weight=weight)


def arrowhead(
    x: float,
    y: float,
    dx: float,
    dy: float,
    *,
    length: float = 3.0,
    width: float = 1.0,
    color: str = INK,
) -> Polygon:
    magnitude = math.hypot(dx, dy)
    ux, uy = dx / magnitude, dy / magnitude
    px, py = -uy, ux
    bx = x - ux * length
    by = y - uy * length
    return Polygon(
        [
            (x, y),
            (bx + px * width / 2, by + py * width / 2),
            (bx - px * width / 2, by - py * width / 2),
        ],
        fill=color,
        stroke="none",
    )


def extension(
    x: float,
    y_anchor: float,
    y_dim: float,
    *,
    gap: float = 1.0,
    over: float = 2.0,
) -> Line:
    sign = 1.0 if y_dim >= y_anchor else -1.0
    return line(x, y_anchor + sign * gap, x, y_dim + sign * over)


def dim_h(
    x1: float,
    x2: float,
    y: float,
    anchor_y1: float,
    anchor_y2: float,
    value: str,
    *,
    above: bool = True,
    size: float = DIM_SIZE,
    gap: float = 1.0,
    over: float = 2.0,
) -> Group:
    elements = [
        extension(x1, anchor_y1, y, gap=gap, over=over),
        extension(x2, anchor_y2, y, gap=gap, over=over),
        line(x1, y, x2, y),
        arrowhead(x1, y, -1, 0),
        arrowhead(x2, y, 1, 0),
    ]
    baseline = y - 1.2 if above else y + size * 0.85 + 1.0
    elements.append(text((x1 + x2) / 2, baseline, value, size=size, anchor="middle"))
    return Group(*elements)


def dim_v(
    x: float,
    y1: float,
    y2: float,
    anchor_x1: float,
    anchor_x2: float,
    value: str,
    *,
    size: float = DIM_SIZE,
    gap: float = 1.0,
    over: float = 2.0,
    text_left: bool = True,
) -> Group:
    elements = []
    for anchor_x, y in ((anchor_x1, y1), (anchor_x2, y2)):
        sign = 1.0 if x >= anchor_x else -1.0
        elements.append(line(anchor_x + sign * gap, y, x + sign * over, y))
    elements.extend(
        [
            line(x, y1, x, y2),
            arrowhead(x, y1, 0, -1),
            arrowhead(x, y2, 0, 1),
        ]
    )
    baseline_x = x - 1.2 if text_left else x + size * 0.85 + 1.0
    label = text(baseline_x, (y1 + y2) / 2, value, size=size, anchor="middle")
    elements.append(
        Group(label, transform=f"rotate(-90 {fmt(baseline_x)} {fmt((y1 + y2) / 2)})")
    )
    return Group(*elements)


def leader(
    points: list[tuple[float, float]],
    value: str,
    *,
    text_pos: tuple[float, float] | None = None,
    anchor: str = "start",
    size: float = DIM_SIZE,
    color: str = INK,
) -> Group:
    """折线引线；第一点为被指特征，箭头指向第一点。"""
    elements: list = []
    feature, second = points[0], points[1]
    elements.append(arrowhead(feature[0], feature[1], second[0] - feature[0], second[1] - feature[1]))
    elements.append(polyline(points))
    tx, ty = text_pos if text_pos is not None else points[-1]
    elements.append(text(tx, ty, value, size=size, color=color, anchor=anchor))
    return Group(*elements)


def centerline(x1: float, y1: float, x2: float, y2: float) -> Line:
    return line(
        x1,
        y1,
        x2,
        y2,
        width=LW_CENTER,
        dash="8 2 0.8 2",
    )


def hidden_line(x1: float, y1: float, x2: float, y2: float) -> Line:
    return line(x1, y1, x2, y2, width=LW_HIDDEN, dash="2 1.2")


def break_line_h(
    x1: float,
    x2: float,
    y: float,
    *,
    amplitude: float = 0.7,
    wavelength: float = 12.0,
) -> Polyline:
    count = max(8, int((x2 - x1) / 1.5))
    points = []
    for index in range(count + 1):
        x = x1 + (x2 - x1) * index / count
        points.append((x, y + amplitude * math.sin(2 * math.pi * (x - x1) / wavelength)))
    return polyline(points, width=LW_THIN)


def hatch_rect(
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    spacing: float = 3.0,
    angle: float = 45.0,
) -> Group:
    """在矩形内画平行剖面线；角度制，SVG 的 y 轴向下。"""
    theta = math.radians(angle)
    dx, dy = math.cos(theta), math.sin(theta)
    # 旋转坐标，把剖面线变成水平线，再裁剪回矩形。
    corners = [(x, y), (x + width, y), (x, y + height), (x + width, y + height)]
    u_values = [cx * dx + cy * dy for cx, cy in corners]
    v_values = [-cx * dy + cy * dx for cx, cy in corners]
    v_start, v_end = min(v_values), max(v_values)
    u_min, u_max = min(u_values), max(u_values)
    elements = []
    v = math.floor(v_start / spacing) * spacing
    while v <= v_end:
        # 参数式反变换回 x,y。
        start = ((u_min) * dx - v * dy, (u_min) * dy + v * dx)
        end = ((u_max) * dx - v * dy, (u_max) * dy + v * dx)
        # 用矩形裁剪线段。
        (x1, y1), (x2, y2) = start, end
        t_min, t_max = 0.0, 1.0
        for p, q in (
            (-(x2 - x1), x1 - x),
            (x2 - x1, x + width - x1),
            (-(y2 - y1), y1 - y),
            (y2 - y1, y + height - y1),
        ):
            if abs(p) < 1e-12:
                if q < 0:
                    t_min, t_max = 1.0, 0.0
                continue
            r = q / p
            if p < 0:
                t_min = max(t_min, r)
            else:
                t_max = min(t_max, r)
        if t_min < t_max:
            sx1, sy1 = x1 + (x2 - x1) * t_min, y1 + (y2 - y1) * t_min
            sx2, sy2 = x1 + (x2 - x1) * t_max, y1 + (y2 - y1) * t_max
            elements.append(line(sx1, sy1, sx2, sy2, width=LW_HATCH, color=INK))
        v += spacing
    return Group(*elements)


def circle(
    cx: float,
    cy: float,
    r: float,
    *,
    width: float = LW_THIN,
    dash: str | None = None,
    fill: str | None = PAPER,
    color: str = INK,
) -> Circle:
    return Circle(
        cx,
        cy,
        r,
        fill=fill if fill is not None else "none",
        stroke=color,
        stroke_width=width,
        attrs=_dash_attrs(dash),
    )
