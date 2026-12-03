"""流程 DSL：节点与边、DAG 分层约束、真实双向 PNG 渲染。"""

from PIL import Image
import pytest

from astrbot_plugin_mindmap.core.flowchart import (
    FlowchartError,
    _layout,
    _make_box,
    parse_flowchart,
    render_flowchart_png,
)
from astrbot_plugin_mindmap.core.fonts import FontManager
from astrbot_plugin_mindmap.core.theme import get_theme

BRANCHING_DAG = """# 材料审核
start [start] 收到材料
check [decision] 材料完整？
supplement [process] 补充材料
review 审核材料
finish [end] 完成归档
start -> check
check -> supplement: 否
check -> review: 是
supplement -> finish
review -> finish
"""


def test_arrows_in_node_text_and_edge_labels():
    doc = parse_flowchart(
        "a [start] Convert JSON -> CSV\nb CSV -> table\nc [end] Finish\n"
        "a->b: JSON -> CSV\nb -> c"
    )
    assert [node.text for node in doc.nodes.values()] == [
        "Convert JSON -> CSV",
        "CSV -> table",
        "Finish",
    ]
    assert [(edge.source, edge.target, edge.label) for edge in doc.edges] == [
        ("a", "b", "JSON -> CSV"),
        ("b", "c", ""),
    ]
    with pytest.raises(FlowchartError, match="连线格式"):
        parse_flowchart("a [start] Start\na ->")


def test_parse_branching_dag_with_merge_and_labels():
    doc = parse_flowchart(BRANCHING_DAG)
    nodes = doc.nodes

    assert doc.title == "材料审核"
    assert set(nodes) == {"start", "check", "supplement", "review", "finish"}
    assert nodes["start"].kind == "start"
    assert nodes["check"].kind == "decision"
    assert nodes["review"].kind == "process"
    assert nodes["finish"].kind == "end"
    assert {(edge.source, edge.target) for edge in doc.edges} == {
        ("start", "check"),
        ("check", "supplement"),
        ("check", "review"),
        ("supplement", "finish"),
        ("review", "finish"),
    }
    assert any(edge.label == "否" for edge in doc.edges)
    assert any(edge.label == "是" for edge in doc.edges)


@pytest.mark.parametrize(
    ("spec", "keyword"),
    [
        ("   \n\n", "空"),
        (
            "a [start] 开始\nb [process] 处理\nc [end] 结束\na -> b\nb -> a\nb -> c",
            "回环",
        ),
        (
            "a [start] 开始\nb [process] 处理\nc [process] 复核\nd [end] 结束\n"
            "a -> b\nb -> c\na -> c\nc -> d",
            "跨层",
        ),
        ("a [start] 开始\nb [end] 结束\norphan [process] 孤立\na -> b", "不可达"),
        ("a [start] 开始\nb [end] 结束\na -> missing", "未声明"),
        ("a [start] 开始\na [end] 结束\na -> a", "重复"),
        ("a [start] 开始\nb [end] 结束\na -> b\n# 注释", "行"),
        ("1a [start] 开始\nb [end] 结束\n1a -> b", "ID"),
        ("a 开始\nb [end] 结束\na -> b", "start"),
        ("a [start] 开始\nb [process] 结束\na -> b", "end"),
        ("a [start] 开始\nb [end] 结束\nc [process] 后续\na -> b\nb -> c", "出边"),
        ("a [start] 开始\nb [end] 结束\na -> b: 是\na -> b: 否", "重复"),
    ],
)
def test_reject_invalid_flowchart(spec, keyword):
    with pytest.raises(FlowchartError, match=keyword) as exc_info:
        parse_flowchart(spec)
    assert isinstance(exc_info.value, ValueError)


def test_reject_more_than_thirty_nodes():
    nodes = ["n0 [start] 开始"]
    nodes.extend(f"n{i} [process] 节点{i}" for i in range(1, 30))
    nodes.append("n30 [end] 结束")
    edges = [f"n{i} -> n{i + 1}" for i in range(30)]
    with pytest.raises(FlowchartError, match="30") as exc_info:
        parse_flowchart("\n".join([*nodes, *edges]))
    assert isinstance(exc_info.value, ValueError)


@pytest.mark.parametrize(("direction", "scale"), [("vertical", 1), ("horizontal", 2)])
def test_render_real_png_in_both_directions(direction, scale, tmp_path):
    doc = parse_flowchart(BRANCHING_DAG)
    fm = FontManager()
    layout = _layout(doc, direction, fm)
    rr = render_flowchart_png(
        doc, direction, get_theme(""), fm, tmp_path / "flow.png", output_scale=scale
    )

    assert (rr.width, rr.height) == (layout.width * scale, layout.height * scale)
    with Image.open(rr.png_path) as image:
        image.load()
        assert image.format == "PNG"
        assert image.size == (rr.width, rr.height)
        assert image.convert("RGB").getcolors(maxcolors=2) is None


def test_long_decision_text_stays_inside_diamond():
    fm = FontManager()
    node = parse_flowchart(
        "a [start] 开始\nb [decision] " + "判" * 30 + "\nc [end] 结束\na -> b\nb -> c"
    ).nodes["b"]
    box = _make_box(node, 1, fm)
    font = fm.get(32, False)
    text_h = len(box.lines) * 44
    for index, line in enumerate(box.lines):
        text_w = font.getlength(line)
        available_ratio = 1 - abs((index + 0.5) * 44 - text_h / 2) / (box.h / 2)
        assert text_w + 28 <= box.w * available_ratio


def test_long_title_wraps_in_both_directions():
    doc = parse_flowchart(
        "# " + "流程标题" * 10 + "\na [start] 开始\nb [end] 结束\na -> b"
    )
    fm = FontManager()
    for direction in ("vertical", "horizontal"):
        layout = _layout(doc, direction, fm)
        assert layout.width >= 1000
        assert layout.title_h > 100
        assert layout.height > layout.title_h


@pytest.mark.parametrize("direction", ["vertical", "horizontal"])
def test_dense_routes_and_condition_labels(direction):
    label = "核" * 20
    spec = (
        "s [start] S\na A\nb B\nc C\nd D\ne [end] E\n"
        "s -> a\ns -> b\na -> c\na -> d\nb -> c\nb -> d\nc -> e\nd -> e"
    )
    doc = parse_flowchart(spec.replace("a -> c", f"a -> c: {label}"))
    layout = _layout(doc, direction, FontManager())
    middle = [r for r in layout.routes if r.edge.source in ("a", "b")]
    assert len(middle) == 4
    cross = 0 if direction == "vertical" else 1
    # 所有斜线在同一对截面之间直连，各自拥有唯一的起点和终点。
    for i in (1, 2):
        assert len({r.points[i][1 - cross] for r in middle}) == 1
        assert len({r.points[i][cross] for r in middle}) == 4
    for r in middle:
        src, dst = layout.boxes[r.edge.source], layout.boxes[r.edge.target]
        p, q = r.points[0], r.points[-1]
        assert src.x <= p[0] <= src.x + src.w and src.y <= p[1] <= src.y + src.h
        assert dst.x <= q[0] <= dst.x + dst.w and dst.y <= q[1] <= dst.y + dst.h
        assert r.points[1][cross] == p[cross] and r.points[2][cross] == q[cross]
    route = next(r for r in middle if r.edge.label)
    assert "".join(route.lines) == label
    x, y = route.label_center
    assert route.label_w / 2 <= x <= layout.width - route.label_w / 2
    assert route.label_h / 2 <= y <= layout.height - route.label_h / 2
    src = layout.boxes[route.edge.source]
    if direction == "vertical":
        assert (
            src.y + src.h
            < y - route.label_h / 2
            < y + route.label_h / 2
            < route.points[1][1]
        )
    else:
        assert (
            src.x + src.w
            < x - route.label_w / 2
            < x + route.label_w / 2
            < route.points[1][0]
        )


def test_title_length_limit():
    with pytest.raises(FlowchartError, match="80"):
        parse_flowchart("# " + "题" * 81 + "\na [start] 开始\nb [end] 结束\na -> b")
