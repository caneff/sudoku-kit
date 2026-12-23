"""A guide grid drawn as SVG marks over SudokuPad's base image (#204).

SudokuPad draws the puzzle once, with no actions and no cosmetics: the base
PNG. Every grid of the guide is then that image with the solver's marks over it
as inline SVG, so a guide of 30 grids holds one picture and 30 small drawings
(`docs/research/2026-12-23-svg-overlay-prototype.md`).

`render_grids.py` writes two things beside the base PNG, and the page reads
both: `<grids dir>/<id>.viewbox`, the board's viewBox as `x y w h` in
SudokuPad's units (64 per cell), and `<grids dir>/board.json`, `{"top", "left",
"cellSize"}`, the corner of the puzzle's regions on SudokuPad's sheet (cells)
and the puzzle's stated cell size (`null` when it states none). A request's
cells are the rules file's; the sheet counts from its own corner, so every
cell and overlay point moves by (`top`, `left`), a board inside a ring of
outside cells included.

A grid is drawn, in order, as: the base image; each shaded cell's colour, laid
through the base image as a mask so it stays off the clue lines (a plain
overlay hides them, and `multiply` tints them; the thin pale seam this leaves
is accepted); placed digits and centre marks; the idea's arrows, circles and
label text. Sizes of an overlay's lines and text are in the puzzle's own
pixels, so they scale by 64 / `cellSize`. The values were measured against
SudokuPad's own PNGs (`2026-11-28-sudokupad-mark-styles.md`, the prototype
note), and the font is a Roboto subset the page carries, so no mark depends on
the reader's fonts.
"""

import html
import json
import math
from base64 import b64encode
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

CELL = 64  # SudokuPad's units per cell
DEFAULT_CELL_SIZE = 50  # SudokuPad's own, for a puzzle that states none
ENTERED = "#1d6ae5"
DIGIT_SIZE = 48
MARK_SIZE = 19.2
MARK_DROP = 2.8  # a centre mark sits this far below the centre, in units
MARK_SCALE = {6: 0.84, 7: 0.75, 8: 0.67, 9: 0.585}  # of MARK_SIZE; none for 1 to 5
HALO = 'stroke="#fff" stroke-opacity=".55" stroke-width="1.2" paint-order="stroke"'
LINE_SCALE = 0.68  # an overlay line's width, against its thickness in units
BORDER_PX = 2  # an overlay's border, in the puzzle's pixels
HEAD_SPREAD = math.pi / 4  # an arrowhead's wings, from the line's back
WEDGE_TURN = 22 / 360
COLOURS = {
    "q": "rgb(197,224,252)",
    "8": "rgb(253,243,139)",
    "7": "rgb(249,137,135)",
    "2": "rgb(176,176,176)",
    "5": "rgb(241,176,246)",
}
FONT = "GuideRoboto"
BASE = "guide-base"
SHADE = "guide-shade"
SHADE_SLOPE = (
    4  # the mask's steepness: the base's pixels below 1 - 1/slope shade nothing
)


@dataclass(frozen=True)
class Board:
    """Where the base image sits: its viewBox `x y w h`, and the sheet's
    `top` and `left` of the rules file's r1c1 in cells, and `cell_size`."""

    viewbox: tuple
    top: int
    left: int
    cell_size: float

    @property
    def scale(self):
        """Units of an overlay's pixel."""
        return CELL / self.cell_size


def _read(path, what):
    try:
        return path.read_text()
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"cannot read {what} {path}: {e}") from e


def missing_files(grids, ids):
    """The ids of `ids` whose `<id>.viewbox` is not in `grids`, or all of them
    when `board.json` is not: the files `render_grids.py` writes with a PNG."""
    grids = Path(grids)
    if not (grids / "board.json").is_file():
        return list(ids)
    return [i for i in ids if not (grids / f"{i}.viewbox").is_file()]


def load_board(grids, base_id):
    """The `Board` the files beside base image `base_id` in `grids` give,
    refused as a `ValueError` naming the file when one does not read."""
    grids = Path(grids)
    path = grids / f"{base_id}.viewbox"
    words = _read(path, "viewbox").split()
    try:
        viewbox = tuple(float(w) for w in words)
        if len(viewbox) != 4 or not all(math.isfinite(v) for v in viewbox):
            raise ValueError
        if viewbox[2] <= 0 or viewbox[3] <= 0:
            raise ValueError
    except ValueError:
        raise ValueError(
            f"{path} is not a viewBox `x y w h`: {' '.join(words)[:60]!r}"
        ) from None
    path = grids / "board.json"
    try:
        data = json.loads(_read(path, "board file"))
        top, left, size = data["top"], data["left"], data["cellSize"]
        if size is None:
            size = DEFAULT_CELL_SIZE
        numbers = (top, left, size)
        if any(isinstance(n, bool) or not isinstance(n, int | float) for n in numbers):
            raise ValueError
        if not all(math.isfinite(n) for n in numbers):
            raise ValueError
        if size <= 0 or top != int(top) or left != int(left):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise ValueError(
            f'{path} is not {{"top", "left", "cellSize"}} (cells, cells, pixels or '
            "null)"
        ) from None
    return Board(viewbox, int(top), int(left), size)


def font_css():
    """The `@font-face` of the Roboto subset, as a data URI."""
    data = (
        resources.files("sudoku_kit") / "fonts" / "Roboto-subset.woff2"
    ).read_bytes()
    return (
        f'@font-face {{ font-family: "{FONT}"; font-weight: 400; '
        f'src: url("data:font/woff2;base64,{b64encode(data).decode()}") '
        'format("woff2"); }'
    )


def defs(png, board):
    """The base image once, and the mask of it that shading goes through, in a
    zero-size SVG at the top of the page: every grid's SVG draws from it."""
    x, y, w, h = board.viewbox
    data = b64encode(png).decode()
    return (
        '<svg class="defs" width="0" height="0" aria-hidden="true"><defs>'
        f'<image id="{BASE}" x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
        f'href="data:image/png;base64,{data}"/>'
        f'<filter id="{SHADE}-steep" color-interpolation-filters="sRGB" '
        f'x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" '
        'filterUnits="userSpaceOnUse"><feColorMatrix type="matrix" values="'
        + " ".join([".2126 .7152 .0722 0 0"] * 3 + ["0 0 0 1 0"])
        + '"/><feComponentTransfer>'
        + "".join(
            f'<feFunc{c} type="linear" slope="{SHADE_SLOPE}" '
            f'intercept="{1 - SHADE_SLOPE}"/>'
            for c in "RGB"
        )
        + "</feComponentTransfer></filter>"
        f'<mask id="{SHADE}" maskUnits="userSpaceOnUse" x="{x:g}" y="{y:g}" '
        f'width="{w:g}" height="{h:g}"><g filter="url(#{SHADE}-steep)">'
        f'<use href="#{BASE}"/></g></mask>'
        "</defs></svg>"
    )


def _cells(actions):
    """{cell: {"vl", "cd", "co"}} of SudokuPad actions, each applying to the
    cell selected before it; a cell is (row, column) from 0 in the rules
    file's count."""
    out, here = {}, None
    for action in actions:
        kind, _, arg = action.partition(":")
        if kind == "sl":
            row, _, column = arg[1:].partition("c")
            here = out.setdefault((int(row) - 1, int(column) - 1), {})
        elif kind == "vl":
            here["vl"] = arg
        elif kind == "cd":
            here.setdefault("cd", []).append(arg)
        elif kind == "co":
            here.setdefault("co", []).append(arg)
        elif kind != "ds":
            raise ValueError(f"cannot draw the action {action!r}")
    return out


def _point(board, row, column):
    """(x, y) in units of a point at ([row], [column]) in cells."""
    return (column + board.left) * CELL, (row + board.top) * CELL


def _wedge(corners, k, of):
    """The points of the `k`th of `of` equal wedges of the square with
    `corners` (x0, y0, x1, y1), from its centre. SudokuPad splits a cell
    between its colours in turn, anticlockwise, the first ending `WEDGE_TURN`
    of a turn clockwise of straight up."""
    x0, y0, x1, y1 = corners
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2

    def edge(turn):  # the square's edge at `turn` of a full turn from straight up
        angle = turn * 2 * math.pi
        dx, dy = math.sin(angle), -math.cos(angle)
        reach = (x1 - x0) / 2 / max(abs(dx), abs(dy))
        return cx + dx * reach, cy + dy * reach

    start = (WEDGE_TURN - (k + 1) / of) % 1
    end = start + 1 / of
    corners = [c for c in (1 / 8, 3 / 8, 5 / 8, 7 / 8, 9 / 8) if start < c < end]
    return [(cx, cy), edge(start), *map(edge, corners), edge(end)]


def _shading(board, cells):
    """The cell colours, behind a mask of the base image. A cell with several
    colours is split into equal wedges, one each."""
    out = []
    for (row, column), state in sorted(cells.items()):
        unknown = [c for c in state.get("co", []) if c not in COLOURS]
        if unknown:
            raise ValueError(f"cannot draw the cell colour {unknown[0]!r}")
        colours = [COLOURS[c] for c in state.get("co", [])]
        x, y = _point(board, row, column)
        for k, colour in enumerate(colours):
            if len(colours) == 1:
                out.append(
                    f'<rect x="{x:g}" y="{y:g}" width="{CELL}" height="{CELL}" '
                    f'fill="{colour}"/>'
                )
            else:
                points = " ".join(
                    f"{px:.2f},{py:.2f}"
                    for px, py in _wedge((x, y, x + CELL, y + CELL), k, len(colours))
                )
                out.append(f'<polygon points="{points}" fill="{colour}"/>')
    return f'<g mask="url(#{SHADE})">{"".join(out)}</g>' if out else ""


def _text(x, y, size, fill, text, halo=""):
    return (
        f'<text class="mark" x="{x:.2f}" y="{y:.2f}" font-size="{size:.2f}" '
        f'fill="{fill}" text-anchor="middle" dominant-baseline="central"'
        f"{' ' + halo if halo else ''}>{html.escape(str(text))}</text>"
    )


def _digits(board, cells):
    out = []
    for (row, column), state in sorted(cells.items()):
        x, y = _point(board, row, column)
        x, y = x + CELL / 2, y + CELL / 2
        if "vl" in state:
            out.append(_text(x, y, DIGIT_SIZE, ENTERED, state["vl"], HALO))
        elif state.get("cd"):
            marks = sorted(state["cd"], key=int)
            # past nine marks the row keeps shrinking to stay inside the cell
            scale = MARK_SCALE.get(len(marks), MARK_SCALE[9] * 9 / len(marks))
            size = MARK_SIZE * (scale if len(marks) > 5 else 1)
            out.append(_text(x, y + MARK_DROP, size, ENTERED, "".join(marks), HALO))
    return out


def _arrow(board, line):
    """A line, and its two wings at the end when it has a `headLength`."""
    points = [_point(board, r, c) for r, c in line["wayPoints"]]
    width = line["thickness"] * board.scale * LINE_SCALE
    out = [
        f'<g stroke="{line["color"]}" stroke-width="{width:.2f}" fill="none" '
        'stroke-linecap="butt">'
        f'<polyline points="{" ".join(f"{x:.2f},{y:.2f}" for x, y in points)}"/>'
    ]
    if "headLength" in line:
        (px, py), (x, y) = points[-2], points[-1]
        back = math.atan2(py - y, px - x)
        reach = line["headLength"] * CELL
        wings = [
            (x + reach * math.cos(back + turn), y + reach * math.sin(back + turn))
            for turn in (-HEAD_SPREAD, HEAD_SPREAD)
        ]
        out.append(
            f'<polyline points="{wings[0][0]:.2f},{wings[0][1]:.2f} {x:.2f},{y:.2f} '
            f'{wings[1][0]:.2f},{wings[1][1]:.2f}"/>'
        )
    out.append("</g>")
    return "".join(out)


def _overlay(board, overlay):
    x, y = _point(board, *overlay["center"])
    if "text" in overlay:
        size = overlay["fontSize"] * board.scale
        return _text(x, y, size, overlay["color"], overlay["text"])
    border = BORDER_PX * board.scale
    rx = overlay["width"] * CELL / 2 - border / 2  # a border is drawn inside
    ry = overlay["height"] * CELL / 2 - border / 2
    return (
        f'<ellipse cx="{x:.2f}" cy="{y:.2f}" rx="{rx:.2f}" ry="{ry:.2f}" fill="none" '
        f'stroke="{overlay["borderColor"]}" stroke-width="{border:.2f}"/>'
    )


def grid_svg(request, board, label):
    """One grid of the guide: `request`'s actions and cosmetics (`guide_grids`)
    drawn over the base image, as an `<svg>` labelled `label`."""
    cells = _cells(request["actions"])
    cosmetics = request["cosmetics"]
    x, y, w, h = board.viewbox
    parts = [
        f'<use href="#{BASE}"/>',
        _shading(board, cells),
        *_digits(board, cells),
        *(_arrow(board, line) for line in cosmetics["lines"]),
        *(_overlay(board, o) for o in cosmetics["overlays"]),
    ]
    return (
        f'<svg class="board" viewBox="{x:g} {y:g} {w:g} {h:g}" role="img" '
        f'aria-label="{html.escape(label)}">{"".join(parts)}</svg>'
    )
