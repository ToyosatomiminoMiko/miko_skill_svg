#!/usr/bin/env python3
"""程序流程图底座: 标准流程图符号 + 自动分层布局 + 正交箭头连线.

是什么:
    - Flowchart: 收集节点与连线, 自动分层、排布并输出 Svg 文档;
    - 节点符号: start/end(终止框) / step(处理框) / decision(判断框) / io(输入输出框);
    - 布局: 按前向边最长路径分层, 分支同层左右展开, 回路与跨层边走右侧走廊;
    - 连线: 正交折线 + 三角箭头, 节点图形画在连线之上, 挡住线头.

为什么:
    - 调用方只描述"谁连谁"; 坐标由分层与避让算出, 改一个节点不用手工挪下游;
    - 流程图文字宽度只能估算(不同环境的字体回退不同), 因此节点尺寸按字符宽度估算
      并换行; 极端字体下可能溢出, 需要精确排版时应给更短的标签;
    - 回路与跨层边统一走右侧走廊, 避免穿过中间节点; 同层差 1 的分支才从判断框
      左右顶点出线.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .doc import Svg
from .shapes import Group, Line, Polygon, Polyline, Rect, Text

__all__ = ["Flowchart", "Node", "estimate_text_width", "wrap_text"]

_FONT_FAMILY = (
    '"Noto Sans CJK SC", "Source Han Sans SC", "Noto Sans SC", '
    '"Microsoft YaHei", "PingFang SC", sans-serif'
)

# 画布配色: 四类节点用很浅的底色区分, 线/文字保持深色, 黑白打印仍可读.
DEFAULT_THEME = {
    "background": "#ffffff",
    "stroke": "#333333",
    "text": "#1a1a1a",
    "process_fill": "#ffffff",
    "terminator_fill": "#e8f1fb",
    "decision_fill": "#fff7e0",
    "io_fill": "#eaf5ea",
    "edge": "#333333",
    "edge_label": "#333333",
    "title": "#111111",
    "subtitle": "#555555",
    "rule": "#cccccc",
}


def _char_em(char: str) -> float:
    """单个字符的估算宽度(以字号为 1em); 只用于换行与节点尺寸, 不是字体测量."""
    if char == " ":
        return 0.28
    if char == "\t":
        return 0.28 * 4
    if char.isascii():
        if char.isupper():
            return 0.62
        if char.isdigit():
            return 0.56
        if char in "il.,:;!|'`":
            return 0.28
        if char in "()[]{}":
            return 0.38
        return 0.55
    if char in "\u3000":
        return 1.0
    return 1.0


def estimate_text_width(text: str, font_size: float) -> float:
    """按字符类别估算一行文字的宽度(px); 只求不溢出, 不承诺像素级精确."""
    return sum(_char_em(char) for char in text) * font_size


def _is_wide(char: str) -> bool:
    """CJK 全角字符按单字切行, 其余连续字符按词切行."""
    code = ord(char)
    return (
        0x2E80 <= code <= 0x9FFF
        or 0xF900 <= code <= 0xFAFF
        or 0xFE30 <= code <= 0xFE4F
        or 0xFF00 <= code <= 0xFFEF
        or 0x3000 <= code <= 0x303F
        or code >= 0x20000
    )


def _tokens(line: str) -> list[str]:
    """把一行拆成可换行的最小单位: 全角单字 / 连续半角词 / 空格."""
    result: list[str] = []
    buffer: list[str] = []
    for char in line:
        if char == " ":
            if buffer:
                result.append("".join(buffer))
                buffer = []
            result.append(" ")
        elif _is_wide(char):
            if buffer:
                result.append("".join(buffer))
                buffer = []
            result.append(char)
        else:
            buffer.append(char)
    if buffer:
        result.append("".join(buffer))
    return result


def wrap_text(text: str, max_width: float, font_size: float) -> list[str]:
    """把标签按估算宽度折行; 显式换行符优先, 超长半角词按字符硬切."""
    lines: list[str] = []
    closing = "，。；：、）》」』】！？,.;:!?)"
    opening = "（《「『【("
    for raw_line in text.split("\n"):
        current = ""
        for token in _tokens(raw_line):
            if not current:
                current = token
                if estimate_text_width(current, font_size) > max_width:
                    # 单个词就超宽: 按字符硬切, 保证每行不超过估算宽度.
                    pieces = _split_wide(current, max_width, font_size)
                    lines.extend(pieces[:-1])
                    current = pieces[-1]
                continue
            if estimate_text_width(current + token, font_size) <= max_width:
                current += token
                continue
            if token in closing:
                # 标点不甩到下一行开头; 允许行尾略微超宽.
                current += token
                continue
            carry = ""
            if current[-1] in opening:
                # 开括号不留在行尾, 跟着下一行的内容一起走.
                carry = current[-1]
                current = current[:-1]
            if current.strip():
                lines.append(current.rstrip())
            current = carry + (token.lstrip() if token != " " else "")
            if estimate_text_width(current, font_size) > max_width:
                pieces = _split_wide(current, max_width, font_size)
                lines.extend(pieces[:-1])
                current = pieces[-1]
        lines.append(current.rstrip())
    if not lines:
        return [""]
    return lines


def _split_wide(text: str, max_width: float, font_size: float) -> list[str]:
    """把放不进一行的字符串按字符切成若干段, 最后一段可能为空."""
    pieces: list[str] = []
    current = ""
    for char in text:
        if current and estimate_text_width(current + char, font_size) > max_width:
            pieces.append(current)
            current = char
        else:
            current += char
    pieces.append(current)
    return pieces


@dataclass(eq=False)
class Node:
    """一个流程图节点; 创建后由 Flowchart 布局, 调用方只需保留句柄.

    为什么 eq=False:
        节点在布局里要当字典键(按对象身份区分), 两个标签相同的节点也是两个节点.
    """

    uid: int
    kind: str
    label: str
    lines: list[str] = field(default_factory=list)
    text_w: float = 0.0
    text_h: float = 0.0
    width: float = 0.0
    height: float = 0.0
    rank: int = 0
    x: float = 0.0
    y: float = 0.0
    right_exit_used: bool = False


@dataclass
class _Edge:
    src: Node
    dst: Node
    label: str | None = None
    is_back: bool = False
    rank_gap: int = 0
    start_side: str | None = None
    label_side: str = "right"
    label_slot: int = 0
    lane_x: float = 0.0


def _isotonic(values: list[float]) -> list[float]:
    """把一组期望坐标投影到"相邻间距已由调用方扣除"的非递减序列上.

    为什么用保序回归:
        分支的两个孩子都希望落在父节点正下方, 朴素地向左挤会让它们偏到一侧;
        PAVA 把两个冲突的期望值合并成同一个块, 再按各自偏移还原, 得到围绕
        父节点对称的左右位置, 且尽量少移动.
    """
    blocks: list[list[float]] = []
    for value in values:
        blocks.append([value, 1.0])
        while len(blocks) >= 2:
            left = blocks[-2]
            right = blocks[-1]
            if left[0] / left[1] <= right[0] / right[1]:
                break
            blocks.pop()
            left[0] += right[0]
            left[1] += right[1]
    result: list[float] = []
    for total, count in blocks:
        result.extend([total / count] * int(count))
    return result


def _place_layer(entries: list[tuple[float, Node]], gap: float) -> None:
    """给定每节点的期望 x, 在保持层内顺序的前提下求最小位移位置."""
    nodes = [node for _, node in entries]
    desired = [value for value, _ in entries]
    offsets = [0.0]
    for index in range(1, len(nodes)):
        offsets.append(
            offsets[-1]
            + nodes[index - 1].width / 2
            + gap
            + nodes[index].width / 2
        )
    projected = _isotonic([want - offsets[index] for index, want in enumerate(desired)])
    for node, value, offset in zip(nodes, projected, offsets):
        node.x = value + offset


class Flowchart:
    """程序流程图的构建与绘制入口.

    用法:
        chart = Flowchart(title="来料检验")
        start = chart.start("来料")
        check = chart.decision("合格？")
        chart.connect(start, check)
        chart.connect(check, chart.end("入库"), label="是")
        chart.save("incoming.svg")
    """

    def __init__(
        self,
        *,
        title: str | None = None,
        subtitle: str | None = None,
        width: float = 900,
        margin: float = 28,
        font_size: float = 17,
        title_size: float = 24,
        subtitle_size: float = 13,
        label_size: float = 13,
        line_height: float = 1.35,
        max_text_width: float = 250,
        decision_text_width: float = 200,
        gap_x: float = 34,
        gap_y: float = 42,
        side_gap: float = 22,
        terminator_shape: str = "parallelogram",
        id_prefix: str = "",
        theme: dict[str, str] | None = None,
    ) -> None:
        if terminator_shape not in ("stadium", "parallelogram"):
            raise ValueError("terminator_shape 只能是 'stadium' 或 'parallelogram'")
        self.title = title
        self.subtitle = subtitle
        self.width = float(width)
        self.margin = float(margin)
        self.font_size = float(font_size)
        self.title_size = float(title_size)
        self.subtitle_size = float(subtitle_size)
        self.label_size = float(label_size)
        self.line_height = float(line_height)
        self.max_text_width = float(max_text_width)
        self.decision_text_width = float(decision_text_width)
        self.gap_x = float(gap_x)
        self.gap_y = float(gap_y)
        self.side_gap = float(side_gap)
        self.terminator_shape = terminator_shape
        # 多张图内嵌进同一个 HTML 时, 用前缀保证 g/node 的 id 不重复.
        self.id_prefix = id_prefix
        self.theme = {**DEFAULT_THEME, **(theme or {})}
        self._nodes: list[Node] = []
        self._edges: list[_Edge] = []
        self._forward_in: dict[Node, list[_Edge]] = {}
        self._forward_out: dict[Node, list[_Edge]] = {}
        self._layers: list[list[Node]] = []
        self._external_edges: list[_Edge] = []

    # -- 建图 --------------------------------------------------------------- #

    def start(self, label: str) -> Node:
        """创建起止框(终止符); 分支失败等终止节点同样可用 end()."""
        return self._add("terminator", label)

    def end(self, label: str) -> Node:
        """创建起止框(终止符)."""
        return self._add("terminator", label)

    def step(self, label: str) -> Node:
        """创建处理框(矩形)."""
        return self._add("process", label)

    def decision(self, label: str) -> Node:
        """创建判断框(菱形)."""
        return self._add("decision", label)

    def io(self, label: str) -> Node:
        """创建输入/输出框(平行四边形)."""
        return self._add("io", label)

    def connect(self, src: Node, dst: Node, label: str | None = None) -> None:
        """添加有向连线; 指向已访问祖先的边由布局自动识别为回路."""
        if src not in self._nodes or dst not in self._nodes:
            raise ValueError("connect() 的端点必须来自同一个 Flowchart")
        self._edges.append(_Edge(src=src, dst=dst, label=label))

    def _add(self, kind: str, label: str) -> Node:
        node = Node(uid=len(self._nodes) + 1, kind=kind, label=label)
        self._measure(node)
        self._nodes.append(node)
        return node

    def _measure(self, node: Node) -> None:
        if node.kind == "decision":
            max_width = self.decision_text_width
        else:
            max_width = self.max_text_width
        node.lines = wrap_text(node.label, max_width, self.font_size)
        node.text_w = max(
            (estimate_text_width(line, self.font_size) for line in node.lines),
            default=0.0,
        )
        line_h = self.font_size * self.line_height
        node.text_h = len(node.lines) * line_h
        if node.kind == "decision":
            height = max(64.0, node.text_h + 36.0)
            denominator = 1.0 - node.text_h / height
            node.height = height
            node.width = max(130.0, (node.text_w + 10.0) / denominator)
        elif node.kind == "terminator":
            node.width = max(150.0, node.text_w + 56.0)
            node.height = max(54.0, node.text_h + 24.0)
        elif node.kind == "io":
            node.width = max(160.0, node.text_w + 64.0)
            node.height = max(54.0, node.text_h + 24.0)
        else:
            node.width = max(150.0, node.text_w + 32.0)
            node.height = max(54.0, node.text_h + 24.0)

    # -- 布局 --------------------------------------------------------------- #

    def _layout(self) -> None:
        if not self._nodes:
            raise ValueError("空流程图没有可绘制的内容")
        self._rank_edges()
        self._order_layers()
        self._assign_x()
        self._assign_y()

    def _rank_edges(self) -> None:
        state: dict[Node, int] = {}
        back: set[int] = set()
        outgoing: dict[Node, list[tuple[int, _Edge]]] = {node: [] for node in self._nodes}
        for index, edge in enumerate(self._edges):
            outgoing[edge.src].append((index, edge))

        def visit(node: Node) -> None:
            state[node] = 1
            for index, edge in outgoing[node]:
                target = edge.dst
                target_state = state.get(target, 0)
                if target_state == 1:
                    back.add(index)
                elif target_state == 0:
                    visit(target)
            state[node] = 2

        for node in self._nodes:
            if state.get(node, 0) == 0:
                visit(node)

        self._forward_in = {node: [] for node in self._nodes}
        self._forward_out = {node: [] for node in self._nodes}
        for index, edge in enumerate(self._edges):
            edge.is_back = index in back
            edge.rank_gap = 0
            edge.start_side = None
            edge.label_side = "right"
            edge.label_slot = 0
            if edge.is_back:
                continue
            self._forward_in[edge.dst].append(edge)
            self._forward_out[edge.src].append(edge)

        indegree = {node: len(self._forward_in[node]) for node in self._nodes}
        queue = [node for node in self._nodes if indegree[node] == 0]
        for node in self._nodes:
            node.rank = 0
        cursor = 0
        visited = 0
        while cursor < len(queue):
            node = queue[cursor]
            cursor += 1
            visited += 1
            for edge in self._forward_out[node]:
                target = edge.dst
                if target.rank < node.rank + 1:
                    target.rank = node.rank + 1
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if visited != len(self._nodes):
            raise ValueError("流程图仍有未识别的有向环, 无法分层")

        max_rank = max(node.rank for node in self._nodes)
        self._layers = [[] for _ in range(max_rank + 1)]
        for node in self._nodes:
            self._layers[node.rank].append(node)
        for edge in self._edges:
            edge.rank_gap = edge.dst.rank - edge.src.rank
        self._external_edges = [
            edge for edge in self._edges if edge.is_back or edge.rank_gap > 1
        ]

    def _order_layers(self) -> None:
        for _ in range(4):
            for rank in range(1, len(self._layers)):
                previous = {node: index for index, node in enumerate(self._layers[rank - 1])}
                current = {node: index for index, node in enumerate(self._layers[rank])}

                def key_down(node: Node) -> tuple[float, int]:
                    parents = [edge.src for edge in self._forward_in[node]]
                    indices = [previous[parent] for parent in parents if parent in previous]
                    barycenter = (
                        sum(indices) / len(indices) if indices else float(current[node])
                    )
                    return (barycenter, current[node])

                self._layers[rank].sort(key=key_down)

            for rank in range(len(self._layers) - 2, -1, -1):
                following = {node: index for index, node in enumerate(self._layers[rank + 1])}
                current = {node: index for index, node in enumerate(self._layers[rank])}

                def key_up(node: Node) -> tuple[float, int]:
                    children = [edge.dst for edge in self._forward_out[node]]
                    indices = [
                        following[child] for child in children if child in following
                    ]
                    barycenter = (
                        sum(indices) / len(indices) if indices else float(current[node])
                    )
                    return (barycenter, current[node])

                self._layers[rank].sort(key=key_up)

    def _assign_x(self) -> None:
        for layer in self._layers:
            total = sum(node.width for node in layer)
            total += self.gap_x * max(0, len(layer) - 1)
            cursor = -total / 2
            for node in layer:
                node.x = cursor + node.width / 2
                cursor += node.width + self.gap_x

        for _ in range(6):
            for rank in range(1, len(self._layers)):
                entries: list[tuple[float, Node]] = []
                for node in self._layers[rank]:
                    parents = [edge.src for edge in self._forward_in[node]]
                    desired = (
                        sum(parent.x for parent in parents) / len(parents)
                        if parents
                        else node.x
                    )
                    entries.append((desired, node))
                _place_layer(entries, self.gap_x)

            for rank in range(len(self._layers) - 2, -1, -1):
                entries = []
                for node in self._layers[rank]:
                    children = [edge.dst for edge in self._forward_out[node]]
                    desired = (
                        sum(child.x for child in children) / len(children)
                        if children
                        else node.x
                    )
                    entries.append((desired, node))
                _place_layer(entries, self.gap_x)
        self._spread_side_children()

    def _spread_side_children(self) -> None:
        """把判断框两侧分支的目标推到左右顶点之外, 让侧向分支能一次折弯到位."""
        for rank in range(len(self._layers) - 1):
            for node in self._layers[rank]:
                if node.kind != "decision":
                    continue
                forward = self._forward_out[node]
                if len(forward) < 2 or any(edge.rank_gap != 1 for edge in forward):
                    continue
                children = sorted(
                    {edge.dst for edge in forward},
                    key=lambda child: (child.x, child.uid),
                )
                if len(children) < 2:
                    continue
                left_bound = node.x - node.width / 2
                if children[0].x > left_bound:
                    self._move_in_layer(children[0], left_bound - children[0].x)
                right_bound = node.x + node.width / 2
                if children[-1].x < right_bound:
                    self._move_in_layer(children[-1], right_bound - children[-1].x)

    def _move_in_layer(self, node: Node, delta: float) -> None:
        """平移节点并推开相邻节点, 保持层内顺序与 gap_x."""
        if abs(delta) < 1e-9:
            return
        layer = self._layers[node.rank]
        index = layer.index(node)
        node.x += delta
        if delta < 0:
            while index > 0:
                previous = layer[index - 1]
                current = layer[index]
                overlap = (
                    previous.x
                    + previous.width / 2
                    + self.gap_x
                    + current.width / 2
                    - current.x
                )
                if overlap <= 0:
                    break
                previous.x -= overlap
                index -= 1
        else:
            while index < len(layer) - 1:
                current = layer[index]
                following = layer[index + 1]
                overlap = (
                    current.x
                    + current.width / 2
                    + self.gap_x
                    + following.width / 2
                    - following.x
                )
                if overlap <= 0:
                    break
                following.x += overlap
                index += 1

    def _assign_y(self) -> None:
        top = 0.0
        for layer in self._layers:
            layer_height = max(node.height for node in layer)
            for node in layer:
                node.y = top + layer_height / 2
            top += layer_height + self.gap_y

    # -- 出线与画布 --------------------------------------------------------- #

    def _back_uses_bottom(self, edge: _Edge) -> bool:
        """回边在本层最右侧时才从右顶点直进走廊; 否则从层底绕出."""
        src = edge.src
        if src.kind == "decision" and src.right_exit_used:
            return True
        return not self._is_rightmost(src)

    def _assign_exits(self) -> None:
        for node in self._nodes:
            node.right_exit_used = False
            forward = [edge for edge in self._edges if edge.src is node and not edge.is_back]
            for edge in forward:
                edge.start_side = None
                edge.label_slot = 0
            if node.kind == "decision" and len(forward) >= 2:
                all_adjacent = all(
                    edge.dst.rank - node.rank == 1 for edge in forward
                )
                if all_adjacent:
                    ordered = sorted(
                        forward, key=lambda edge: (edge.dst.x, edge.dst.uid)
                    )
                    ordered[0].start_side = "left"
                    ordered[-1].start_side = "right"
                elif len(forward) == 2:
                    # 一近一远: 远的那条从右顶点直接进右侧走廊, 避免与近边在
                    # 菱形底部的出口标签挤在一起.
                    adjacent = [
                        edge for edge in forward
                        if edge.dst.rank - node.rank == 1
                    ]
                    skips = [
                        edge for edge in forward
                        if edge.dst.rank - node.rank > 1
                    ]
                    if (
                        len(adjacent) == 1
                        and len(skips) == 1
                        and self._is_rightmost(node)
                    ):
                        skips[0].start_side = "right"
            if any(edge.start_side == "right" for edge in forward):
                node.right_exit_used = True

        # 底部出线的前向边与走层底的回边共用同一个出口; 把标签左右错开,
        # 超过两个时再上下分层, 避免"是/否"叠字.
        for node in self._nodes:
            outgoing = [edge for edge in self._edges if edge.src is node]
            bottom: list[_Edge] = []
            for edge in outgoing:
                if edge.is_back:
                    if self._back_uses_bottom(edge):
                        bottom.append(edge)
                    else:
                        edge.label_side = "right"
                elif edge.start_side is None:
                    bottom.append(edge)
                else:
                    edge.label_side = edge.start_side
            bottom.sort(key=lambda edge: (edge.dst.x, edge.dst.uid))
            if len(bottom) == 1:
                bottom[0].label_side = "right"
                bottom[0].label_slot = 0
            else:
                for index, edge in enumerate(bottom):
                    edge.label_side = "left" if index % 2 == 0 else "right"
                    edge.label_slot = index // 2

    def _header_geometry(self) -> tuple[float, float | None, float | None, float | None]:
        if not self.title:
            return (self.margin, None, None, None)
        title_y = self.margin + self.title_size
        if self.subtitle:
            subtitle_y: float | None = title_y + self.subtitle_size + 8
            bottom = subtitle_y
        else:
            subtitle_y = None
            bottom = title_y
        content_top = bottom + 24
        return (content_top, title_y, subtitle_y, content_top - 12)

    def build(self) -> Svg:
        """完成布局并返回 Svg; 重复调用结果逐字节一致."""
        self._layout()
        node_left = min(node.x - node.width / 2 for node in self._nodes)
        node_right = max(node.x + node.width / 2 for node in self._nodes)
        node_top = min(node.y - node.height / 2 for node in self._nodes)
        node_bottom = max(node.y + node.height / 2 for node in self._nodes)
        node_span = node_right - node_left

        external = self._external_edges
        lane_span = 0.0
        if external:
            lane_span = 22.0 + (len(external) - 1) * 18.0 + 64.0
        canvas_width = max(
            self.width, 2.0 * self.margin + node_span + lane_span
        )
        content_width = node_span + lane_span
        offset_x = (canvas_width - content_width) / 2 - node_left

        content_top, title_y, subtitle_y, rule_y = self._header_geometry()
        offset_y = content_top - node_top
        for node in self._nodes:
            node.x += offset_x
            node.y += offset_y
        node_right_abs = node_right + offset_x
        for index, edge in enumerate(external):
            edge.lane_x = node_right_abs + 22.0 + index * 18.0

        canvas_height = content_top + (node_bottom - node_top) + self.margin
        self._assign_exits()

        theme = self.theme
        svg = Svg(canvas_width, canvas_height)
        svg.add(Rect(0, 0, canvas_width, canvas_height, fill=theme["background"]))
        if self.title:
            svg.add(
                Text(
                    self.margin,
                    title_y,
                    self.title,
                    font_family=_FONT_FAMILY,
                    font_size=self.title_size,
                    font_weight="bold",
                    text_anchor="start",
                    fill=theme["title"],
                )
            )
            if self.subtitle and subtitle_y is not None:
                svg.add(
                    Text(
                        self.margin,
                        subtitle_y,
                        self.subtitle,
                        font_family=_FONT_FAMILY,
                        font_size=self.subtitle_size,
                        text_anchor="start",
                        fill=theme["subtitle"],
                    )
                )
            if rule_y is not None:
                svg.add(
                    Line(
                        self.margin,
                        rule_y,
                        canvas_width - self.margin,
                        rule_y,
                        stroke=theme["rule"],
                        stroke_width=1,
                    )
                )

        edge_elements: list = []
        label_elements: list = []
        for edge in self._edges:
            points, label_position, label_anchor = self._route(edge)
            edge_elements.append(
                Polyline(
                    points,
                    fill="none",
                    stroke=theme["edge"],
                    stroke_width=2,
                    stroke_linecap="round",
                    stroke_linejoin="round",
                )
            )
            edge_elements.append(
                Polygon(self._arrow_points(points), fill=theme["edge"])
            )
            if edge.label:
                label_elements.append(
                    Text(
                        label_position[0],
                        label_position[1],
                        edge.label,
                        font_family=_FONT_FAMILY,
                        font_size=self.label_size,
                        text_anchor=label_anchor,
                        fill=theme["edge_label"],
                    )
                )
        svg.add(Group(*edge_elements, id=f"{self.id_prefix}edges"))

        node_elements: list = []
        for node in self._nodes:
            node_elements.append(self._node_group(node))
        svg.add(Group(*node_elements, id=f"{self.id_prefix}nodes"))
        if label_elements:
            svg.add(Group(*label_elements, id=f"{self.id_prefix}edge-labels"))
        return svg

    def save(self, path: str) -> None:
        """按确定性序列化写出 SVG 文件."""
        self.build().save(path)

    # -- 连线走线 ----------------------------------------------------------- #

    def _side_route_is_clear(
        self,
        edge: _Edge,
        start: tuple[float, float],
        outward: float,
    ) -> bool:
        """判断能否从侧顶点一次折弯直达目标: 目标在出线侧, 且横线不穿同层节点."""
        src = edge.src
        dst = edge.dst
        if outward * (dst.x - start[0]) < -0.01:
            return False
        left, right = sorted((start[0], dst.x))
        if right - left <= 0.01:
            return True
        for node in self._nodes:
            if node is src or node is dst:
                continue
            if (
                node.y - node.height / 2 <= src.y <= node.y + node.height / 2
                and node.x - node.width / 2 < right
                and node.x + node.width / 2 > left
            ):
                return False
        return True

    def _route(
        self, edge: _Edge
    ) -> tuple[list[tuple[float, float]], tuple[float, float], str]:
        if edge.is_back:
            return self._route_back(edge)
        src = edge.src
        dst = edge.dst
        bottom_y = src.y + src.height / 2
        target_top = dst.y - dst.height / 2
        if edge.rank_gap == 1 and edge.start_side in ("left", "right"):
            outward = -1.0 if edge.start_side == "left" else 1.0
            start = (src.x + outward * src.width / 2, src.y)
            label_x = start[0] + outward * 6
            label_anchor = "end" if outward < 0 else "start"
            if self._side_route_is_clear(edge, start, outward):
                # 目标就在出线一侧时直接横出再下折, 避免为了回到目标 x 产生多余的折返.
                if abs(dst.x - start[0]) <= 0.01:
                    points = [start, (dst.x, target_top)]
                else:
                    points = [start, (dst.x, start[1]), (dst.x, target_top)]
            else:
                out_x = start[0] + outward * self.side_gap
                middle_y = (bottom_y + target_top) / 2
                points = [
                    start,
                    (out_x, start[1]),
                    (out_x, middle_y),
                    (dst.x, middle_y),
                    (dst.x, target_top),
                ]
            return (points, (label_x, start[1] - 8), label_anchor)
        if edge.rank_gap > 1 and edge.start_side == "right":
            lane = edge.lane_x
            start = (src.x + src.width / 2, src.y)
            points = [
                start,
                (lane, src.y),
                (lane, target_top - 14),
                (dst.x, target_top - 14),
                (dst.x, target_top),
            ]
            return (points, (start[0] + 6, src.y - 7), "start")
        if edge.rank_gap > 1:
            lane = edge.lane_x
            points = [
                (src.x, bottom_y),
                (src.x, bottom_y + 14),
                (lane, bottom_y + 14),
                (lane, target_top - 14),
                (dst.x, target_top - 14),
                (dst.x, target_top),
            ]
            label_x, label_anchor = self._bottom_label(src, edge)
            label_y = bottom_y + 12 + edge.label_slot * 14
            return (points, (label_x, label_y), label_anchor)
        if abs(src.x - dst.x) < 0.01:
            points = [(src.x, bottom_y), (dst.x, target_top)]
        else:
            middle_y = (bottom_y + target_top) / 2
            points = [
                (src.x, bottom_y),
                (src.x, middle_y),
                (dst.x, middle_y),
                (dst.x, target_top),
            ]
        label_x, label_anchor = self._bottom_label(src, edge)
        label_y = bottom_y + 12 + edge.label_slot * 14
        return (points, (label_x, label_y), label_anchor)

    def _bottom_label(self, src: Node, edge: _Edge) -> tuple[float, str]:
        if edge.label_side == "left":
            return (src.x - 6, "end")
        return (src.x + 6, "start")

    def _is_rightmost(self, node: Node) -> bool:
        """节点是否在所在层的最右侧; 右侧走廊的横线不能穿过同层别的节点."""
        layer = self._layers[node.rank]
        edge = node.x + node.width / 2
        return all(
            other is node or other.x + other.width / 2 <= edge + 1e-9
            for other in layer
        )

    def _layer_bottom(self, rank: int) -> float:
        return max(node.y + node.height / 2 for node in self._layers[rank])

    def _route_back(
        self, edge: _Edge
    ) -> tuple[list[tuple[float, float]], tuple[float, float], str]:
        src = edge.src
        dst = edge.dst
        lane = edge.lane_x
        label_anchor = "start"
        if (src.kind == "decision" and src.right_exit_used) or not self._is_rightmost(src):
            start = (src.x, src.y + src.height / 2)
            exit_y = self._layer_bottom(src.rank) + 14
            points = [
                start,
                (start[0], exit_y),
                (lane, exit_y),
            ]
            label_x = src.x - 6 if edge.label_side == "left" else src.x + 6
            label_anchor = "end" if edge.label_side == "left" else "start"
            label = (label_x, start[1] + 12 + edge.label_slot * 14)
        else:
            start = (src.x + src.width / 2, src.y)
            points = [start, (lane, src.y)]
            label = (start[0] + 6, src.y - 7)
        if self._is_rightmost(dst):
            points.append((lane, dst.y))
            points.append((dst.x + dst.width / 2, dst.y))
        else:
            top = dst.y - dst.height / 2
            points.extend(
                [
                    (lane, top - 14),
                    (dst.x, top - 14),
                    (dst.x, top),
                ]
            )
        return (points, label, label_anchor)

    @staticmethod
    def _arrow_points(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
        """在折线末端画三角箭头; 箭尖正好落在最后一点."""
        (prev_x, prev_y), (tip_x, tip_y) = points[-2], points[-1]
        dx, dy = tip_x - prev_x, tip_y - prev_y
        length = math.hypot(dx, dy)
        if length == 0:
            return [(tip_x, tip_y), (tip_x, tip_y), (tip_x, tip_y)]
        ux, uy = dx / length, dy / length
        base_x = tip_x - ux * 10
        base_y = tip_y - uy * 10
        perp_x, perp_y = -uy, ux
        return [
            (tip_x, tip_y),
            (base_x + perp_x * 4.5, base_y + perp_y * 4.5),
            (base_x - perp_x * 4.5, base_y - perp_y * 4.5),
        ]

    # -- 节点图形 ----------------------------------------------------------- #

    def _node_group(self, node: Node) -> Group:
        theme = self.theme
        x = node.x
        y = node.y
        width = node.width
        height = node.height
        left, top = x - width / 2, y - height / 2
        if node.kind == "decision":
            shape = Polygon(
                [
                    (x, top),
                    (x + width / 2, y),
                    (x, y + height / 2),
                    (x - width / 2, y),
                ],
                fill=theme["decision_fill"],
                stroke=theme["stroke"],
                stroke_width=2,
                stroke_linejoin="round",
            )
        elif node.kind == "io":
            slant = 16.0
            shape = Polygon(
                [
                    (left + slant, top),
                    (left + width, top),
                    (left + width - slant, top + height),
                    (left, top + height),
                ],
                fill=theme["io_fill"],
                stroke=theme["stroke"],
                stroke_width=2,
                stroke_linejoin="round",
            )
        elif node.kind == "terminator":
            if self.terminator_shape == "parallelogram":
                slant = min(18.0, height * 0.32)
                shape = Polygon(
                    [
                        (left + slant, top),
                        (left + width, top),
                        (left + width - slant, top + height),
                        (left, top + height),
                    ],
                    fill=theme["terminator_fill"],
                    stroke=theme["stroke"],
                    stroke_width=2,
                    stroke_linejoin="round",
                )
            else:
                shape = Rect(
                    left,
                    top,
                    width,
                    height,
                    rx=height / 2,
                    fill=theme["terminator_fill"],
                    stroke=theme["stroke"],
                    stroke_width=2,
                )
        else:
            shape = Rect(
                left,
                top,
                width,
                height,
                rx=4,
                fill=theme["process_fill"],
                stroke=theme["stroke"],
                stroke_width=2,
            )

        line_h = self.font_size * self.line_height
        first_baseline = y - (len(node.lines) - 1) * line_h / 2 + self.font_size * 0.36
        texts = [
            Text(
                x,
                first_baseline + index * line_h,
                line,
                font_family=_FONT_FAMILY,
                font_size=self.font_size,
                text_anchor="middle",
                fill=theme["text"],
            )
            for index, line in enumerate(node.lines)
        ]
        return Group(shape, *texts, id=f"{self.id_prefix}node-{node.uid}")
