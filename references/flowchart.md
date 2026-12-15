# 程序流程图: 标准符号 + 自动布局

`svgkit.flowchart.Flowchart` 把"控制流怎么走"画成 SVG。调用方只给节点和连线,
分层、分支左右展开、回路走线、文字折行都由底座算出; 输出仍是 `Svg`, 可以 `.save()`
或内嵌到 HTML 里。

## 符号映射

| 图形 | 调用 | 元素 | 用途 |
| --- | --- | --- | --- |
| 平行四边形(起止) | `start()` / `end()` | `<polygon>` 4 点 | 开始 / 结束(默认) |
| 圆角矩形(终止符) | `start()` / `end()` + `terminator_shape="stadium"` | `<rect rx="h/2">` | 可选的起止样式 |
| 矩形 | `step()` | `<rect rx="4">` | 处理步骤 |
| 菱形 | `decision()` | `<polygon>` 4 点 | 判断 |
| 平行四边形 | `io()` | `<polygon>` 4 点 | 输入 / 输出 |

起止框默认是平行四边形,与 `io()` 形状相同,靠位置/标签区分。需要经典圆角矩形起止时,
构造时给 `terminator_shape="stadium"`。

节点/连线/连线标签分别落在 `<g id="edges">`、`<g id="nodes">`、`<g id="edge-labels">`。
多张图内嵌进同一个 HTML 时,用 `id_prefix="x-"` 把 id 变成 `x-edges` / `x-node-1`,
避免文档内 id 重复。

## 最小用法

```python
from svgkit.flowchart import Flowchart

chart = Flowchart(title="来料检验", subtitle="K 型装配式热电偶")
start = chart.start("来料")
check = chart.decision("合格？")
ok = chart.end("入库")
bad = chart.end("隔离")

chart.connect(start, check)
chart.connect(check, ok, label="是")
chart.connect(check, bad, label="否")
chart.save("incoming.svg")
```

回路不需要显式标记: `connect()` 加一条指回前面节点的边,布局会识别为回边并走右侧走廊。

```python
chart.connect(check, rework, label="否")
chart.connect(rework, process)   # process 在上游: 自动按回边处理
```

## 参数

`Flowchart(...)` 的构造参数(全部有默认值):

| 参数 | 默认 | 作用 |
| --- | --- | --- |
| `title` / `subtitle` | `None` | 左上角标题与副标题 |
| `width` | `900` | 最小画布宽; 节点/走廊放不下时自动加宽 |
| `margin` | `28` | 画布四边留白 |
| `font_size` | `17` | 节点文字字号 |
| `title_size` / `subtitle_size` | `24` / `13` | 标题/副标题字号 |
| `label_size` | `13` | 连线标签字号 |
| `max_text_width` | `250` | 节点文字折行宽度(决定节点宽) |
| `decision_text_width` | `200` | 判断框文字折行宽度 |
| `gap_x` / `gap_y` | `34` / `42` | 同层水平间距 / 层间垂直间距 |
| `side_gap` | `22` | 判断框左右顶点出线的水平伸出量 |
| `terminator_shape` | `"parallelogram"` | `"parallelogram"` 平行四边形 / `"stadium"` 圆角矩形 |
| `id_prefix` | `""` | 内嵌多图时给 id 加前缀 |
| `theme` | 内置浅色 | 覆盖背景/描边/各类节点底色等颜色键 |

节点/连线接口: `start(label)`、`end(label)`、`step(label)`、`decision(label)`、
`io(label)` 返回节点句柄; `connect(src, dst, label=None)` 添加有向边;
`build()` 返回 `Svg`; `save(path)` 写成 SVG 文件。标签里的 `\n` 是强制换行。

## 布局规则

- **分层**: DFS 识别回边后,前向边按最长路径分层; 同层节点不重叠。
- **分支**: 判断框有两个及以上同层差 1 的后继时,按目标 x 序从左右顶点出线;
  更远的分支从右顶点进右侧走廊; 其余从底边出线。侧向子节点会被推到菱形左右
  顶点之外; 目标在出线一侧且横线不穿过同层节点时,从顶点横出后直接落到目标
  上方,最多只留一个拐点(目标恰在顶点正下方时直接垂直落下)。需要折返避让时
  仍走侧向走廊。
- **回路/跨层边**: 统一走画布右侧走廊,每条边一条竖线,避免穿过中间节点。
  回边源节点若不在本层最右,先从层底绕出再进走廊,不横穿同层节点。
- **水平位置**: 每层先按父/子平均位置给期望 x,再用保序回归(PAVA)在保持层内顺序
  的前提下最小位移,使分叉的两支尽量围绕父节点对称。
- **文字**: 按字符类别估算宽度(CJK 1em、ASCII 约 0.3~0.6em)后折行,不在行首放
  句读标点、不让开括号留在行尾。这是估算,不同字体回退可能有出入。
- **箭头**: 折线末端用三角 `<polygon>` 画箭头,不依赖 marker/defs。

## 限制

- 文字宽度是估算,不是字体测量; 换到字宽差异很大的字体时可能溢出,此时缩短标签
  或调大 `max_text_width`/`width`。
- 不支持自环(`connect(a, a)`)、节点内部小图、RichText; 同一对节点之间多条边
  也会重叠。
- 多个判断共用一个终点时,终点层深取最长路径,较早判断的边会变成跨层边并从右侧
  走廊绕行; 想让失败分支就近落地,就给每个判断一个独立的终止节点。
- 不支持手工指定坐标: 需要精确位置时用通用图元自己摆,或改完 SVG 后在编辑器里手调。
- 不做渲染器/像素级目检; 结构测试在 `tests/test_flowchart.py`:
  `python3 -m unittest discover -s tests`。

## 与普通图元的关系

流程图底座只负责"控制流符号与布局",底层仍用 `Rect` / `Polygon` / `Polyline` /
`Text` 这些通用图元; 所以生成物和手写 SVG 一样可编辑。需要更自由的装饰或示意图时,
用普通图元在项目脚本里加背景/注释,不要往流程图底座里塞项目专用常量。
