"""布局引擎：树状（根在左，水平展开）与时间线（竖轴左右交替）。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .fonts import FontManager
from .parser import Node, OutlineError, split_label

PAD = 80
H_GAP = 180  # 树状层间距
V_GAP = 52  # 树状兄弟间距
TL_GAP = 68  # 时间线节点间距
MAX_TEXT_W = 440  # 树状节点文字最大像素宽
MAX_TEXT_W_TL = 520  # 时间线
ROOT_FS = 52
D1_FS = 42
D2_FS = 36
DEEP_FS = 32
BOX_PAD_X = 28  # 盒内文字左右 padding（每侧）
LINE_GAP = 16  # 行距增量（行高 = 字号 + LINE_GAP）
BOX_PAD_Y = 36  # 盒纵向 padding 合计
TL_TITLE_PAD_X = 36  # 时间线标题文字左右 padding（每侧）
TL_TITLE_PAD_Y = 52  # 时间线标题高度增量
TL_TITLE_GAP = 92  # 标题与首个事件的纵向间距
TL_AXIS_OFFSET = 60  # 事件盒离轴水平距离
TL_LABEL_W_PAD = 36  # 时间标签宽度余量
TL_LABEL_H = 20  # 时间标签行高增量
TL_BODY_WRAP_INSET = 48  # 时间线正文折行宽缩减量


@dataclass
class Box:
    node: Node
    depth: int
    x: float = 0.0
    yc: float = 0.0
    w: int = 0
    h: int = 0
    lines: list[str] = field(default_factory=list)
    fs: int = DEEP_FS
    bold: bool = False
    label: str = ""
    children: list["Box"] = field(default_factory=list)

    @property
    def top(self) -> float:
        return self.yc - self.h / 2

    @property
    def bottom(self) -> float:
        return self.yc + self.h / 2


@dataclass
class LayoutResult:
    kind: str  # tree | timeline
    root: Box
    width: int
    height: int
    axis_x: float = 0.0  # 仅 timeline 使用


def _fs_for(depth: int) -> tuple[int, bool]:
    if depth == 0:
        return ROOT_FS, True
    if depth == 1:
        return D1_FS, True
    if depth == 2:
        return D2_FS, False
    return DEEP_FS, False


def _units(text: str) -> list[str]:
    """排版单元：ASCII 词为单元，CJK 单字为单元，空白吸收进词。"""
    out: list[str] = []
    buf = ""
    for ch in text:
        if ord(ch) < 128 and not ch.isspace():
            buf += ch
        else:
            if buf:
                out.append(buf)
                buf = ""
            if ch.isspace():
                if out and not out[-1].endswith(" "):
                    out[-1] += " "
            else:
                out.append(ch)
    if buf:
        out.append(buf)
    return out


def wrap_text(
    text: str, fm: FontManager, size: int, bold: bool, max_w: int
) -> list[str]:
    """贪心折行：逐排版单元试探，超宽硬切。空文本返回 ['']。"""
    fnt = fm.get(size, bold)
    lines: list[str] = []
    for raw in text.split("\n"):
        cur = ""
        for u in _units(raw):
            trial = cur + u
            if cur and fnt.getlength(trial) > max_w:
                lines.append(cur.rstrip())
                trial = u.lstrip()
            cur = trial
            if fnt.getlength(cur) > max_w:
                cur = ""
                for ch in trial:
                    if cur and fnt.getlength(cur + ch) > max_w:
                        lines.append(cur.rstrip())
                        cur = ""
                    cur += ch
        lines.append(cur.rstrip())
    return [line for line in lines if line] or [""]


def _measure_box(node: Node, fm: FontManager, depth: int, max_w: int) -> Box:
    fs, bold = _fs_for(depth)
    lines = wrap_text(node.text, fm, fs, bold, max_w)
    fnt = fm.get(fs, bold)
    lw = max((fnt.getlength(line) for line in lines), default=0)
    box = Box(
        node=node,
        depth=depth,
        lines=lines,
        fs=fs,
        bold=bold,
        w=int(math.ceil(lw)) + 2 * BOX_PAD_X,
        h=len(lines) * (fs + LINE_GAP) + BOX_PAD_Y,
    )
    box.children = [_measure_box(c, fm, depth + 1, max_w) for c in node.children]
    return box


# ---------------- 树状布局 ----------------


def layout_tree(doc_root: Node, fm: FontManager) -> tuple[Box, int, int]:
    root = _measure_box(doc_root, fm, 0, MAX_TEXT_W)
    level_w: dict[int, int] = {}

    subtree_h: dict[int, int] = {}

    def _collect(b: Box) -> int:
        level_w[b.depth] = max(level_w.get(b.depth, 0), b.w)
        children_h = sum(_collect(c) for c in b.children)
        children_h += max(0, len(b.children) - 1) * V_GAP
        height = max(b.h, children_h)
        subtree_h[id(b)] = height
        return height

    height = _collect(root)
    x_of: dict[int, float] = {}
    acc = PAD
    for d in sorted(level_w):
        x_of[d] = acc
        acc += level_w[d] + H_GAP

    def _place(b: Box, top: float) -> None:
        b.x = x_of[b.depth]
        b.yc = top + subtree_h[id(b)] / 2
        if b.children:
            children_h = sum(subtree_h[id(c)] for c in b.children)
            children_h += (len(b.children) - 1) * V_GAP
            child_top = b.yc - children_h / 2
            for c in b.children:
                _place(c, child_top)
                child_top += subtree_h[id(c)] + V_GAP

    _place(root, PAD)
    return root, acc - H_GAP + PAD, height + 2 * PAD


# ---------------- 时间线布局 ----------------


def layout_timeline(doc_root: Node, fm: FontManager) -> tuple[Box, int, int, float]:
    # 时间线只承载一层事件；深层节点在此显式拒绝（不静默裁剪内容）。
    if any(c.children for c in doc_root.children):
        raise OutlineError(
            "timeline 布局仅支持一层事件节点；大纲中存在带下级的事件，"
            "请改用 tree 布局（layout='tree'），或把深层条目并入其父节点的描述。"
        )
    title = Box(
        node=doc_root,
        depth=0,
        fs=ROOT_FS,
        bold=True,
        w=int(fm.get(ROOT_FS, True).getlength(doc_root.text)) + 2 * TL_TITLE_PAD_X,
        h=ROOT_FS + TL_TITLE_PAD_Y,
    )
    title.yc = PAD + title.h / 2

    x_left = x_right = 0.0
    y = PAD + title.h + TL_TITLE_GAP
    side = -1  # -1 左, 1 右
    for i, n in enumerate(doc_root.children):
        box = _measure_tl_box(n, fm, i)
        box.yc = y + box.h / 2
        if side < 0:
            box.x = -box.w - TL_AXIS_OFFSET
            x_left = min(x_left, box.x)
        else:
            box.x = TL_AXIS_OFFSET
            x_right = max(x_right, box.x + box.w)
        y += box.h + TL_GAP
        side = -side
        title.children.append(box)

    offset = PAD - x_left
    for b in title.children:
        b.x += offset
    axis_x = offset
    title.x = max(axis_x - title.w / 2, PAD)
    bottom = title.children[-1].bottom if title.children else title.bottom
    width = int(max(x_right + offset, title.x + title.w) + PAD)
    return title, width, int(bottom + PAD), axis_x


def _measure_tl_box(node: Node, fm: FontManager, index: int) -> Box:
    label, body_text = split_label(node.text)
    label_fnt = fm.get(D2_FS, True)
    body_fnt = fm.get(DEEP_FS, False)
    body = wrap_text(body_text, fm, DEEP_FS, False, MAX_TEXT_W_TL - TL_BODY_WRAP_INSET)
    label_w = label_fnt.getlength(label) + TL_LABEL_W_PAD if label else 0
    lw = max([label_w] + [body_fnt.getlength(line) for line in body], default=0)
    return Box(
        node=node,
        depth=1,
        lines=body,
        fs=DEEP_FS,
        bold=False,
        label=label,
        w=int(math.ceil(lw)) + 2 * BOX_PAD_X,
        h=(D2_FS + TL_LABEL_H if label else 0)
        + len(body) * (DEEP_FS + LINE_GAP)
        + BOX_PAD_Y,
    )


def build_layout(
    doc_root: Node,
    kind: str,
    fm: FontManager,
) -> LayoutResult:
    if kind == "timeline":
        root, w, h, axis = layout_timeline(doc_root, fm)
        return LayoutResult(kind="timeline", root=root, width=w, height=h, axis_x=axis)
    root, w, h = layout_tree(doc_root, fm)
    return LayoutResult(kind="tree", root=root, width=w, height=h)
