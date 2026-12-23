# 安装底板 A4 工程图示例

`build.py` 生成一张 A4 横向（297×210 mm）的安装底板工程图，输出到
`../../assets/engineering_drawing.svg`。它只用 `svgkit` 图元和 `svgkit.drafting`
的尺寸/剖面线辅助函数，不依赖渲染器或外部字体测量。

演示内容：

- 主视图 1:1：120×60×12 底板，4 个 Ø8 通孔 + Ø14×4 沉孔（销孔段用虚线）；
- 俯视图 1:1（第一角投影，放在主视图下方）：孔位 ±45/±20、90 孔距、A–A 剖切符号；
- A–A 剖视 1:2：剖面线、被孔打断的顶/底面轮廓、沉孔台阶；
- B 局部放大 2:1：Ø14/Ø8/深 4；
- 技术要求与标题栏（材料 SUS304、A4、1:1、第一角投影、技能示例状态）。

```sh
cd examples/engineering_drawing
python3 build.py
```

尺寸参数集中在 `constants.py`；页面坐标、比例和每张视图的摆放位置也都在那里。
改尺寸后重新生成，拿 `xmllint --noout ../../assets/engineering_drawing.svg` 和
Inkscape 渲染图检查一遍。流程与 A1→A4 的检查单见
`../../references/engineering-drawing.md`。
