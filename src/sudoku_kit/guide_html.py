"""The solve guide as an HTML page: a guide file, which the `/solve-guide`
skill writes, drawn against its step record and the rules file (specs #106
and #127).

`guide_page(rules, record, grids, base, board)` is the whole guide. The guide file,
version 1, is described in `docs/guide-file.md`: an ordered list of entries,
each a key idea or a fill stretch over a run of steps, together covering every
step of the record exactly once, in order. `guide_file.check` refuses one that
does not, or that is malformed, naming the problem. The page opens with the
title, the original image once when given, the rules file's `rules_text` and
the picture of the starting grid.

SudokuPad draws the puzzle once (#204): `guide_grids.grids` checks the guide
file and says what each grid shows, by its place on the page, and `base`
is the one PNG SudokuPad drew, the puzzle with no marks. The page embeds it
once as a data URI so it stays one file, refuses to build without it, and draws every grid as that image with the
marks over it as inline SVG (`guide_overlay`), in a Roboto subset the page
carries. The library's own SVG board (`render`) stays only for `plain_page`,
the import check's side-by-side.

The library numbers key ideas 1..N in file order and shows the break-in label
on the flagged one; every other word is the skill's. A key idea is one card,
never split across a printed page: its before and after pictures side by
side, then its number badge, heading and paragraphs, which sit beside its
supposition picture, in the row under, when it argues one, so about 1 to 2 print
per A4 page. A key idea's unexplained steps, after its explained ones, are
listed in a collapsed "Also in this stretch".

A fill stretch is the skill's one sentence on a light panel over a list,
collapsed behind a "Show all N steps" button, written here (#151). N counts
the steps, and one line covers several: the list is `guide_words.step_lines`,
which words the steps and the constraints. In print the collapsed lists are
hidden: they do nothing on paper. A stuck record ends the guide with the
picture of the stuck point.

`render(rules)` is the plain grid, givens and clues only; `plain_page` puts it
beside the original image for the import comparison.
"""

import html

from sudoku_kit import guide_file, guide_grids, guide_overlay, guide_words, rules_file
from sudoku_kit.guide_file import plural, states

CELL = 48
LINE_COLOURS = {
    "thermo": "#999",
    "slow_thermo": "#999",
    "renban": "#a6c",
    "whisper": "#4a4",
    "lockout": "#e83",
    "arrow": "#555",
}
STYLE = """
:root { --ink: #1e2430; --muted: #6a7280; --line: #b9bfc8; --box: #000;
  --blue: #1d6ae5; --red: #d0342c;
  --card: #f7f8fa; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font-family: "Segoe UI", "Ubuntu Sans", Ubuntu, system-ui, Roboto, Arial, sans-serif;
  color: var(--ink); font-size: 10pt; line-height: 1.5; max-width: 52rem;
  margin: 2rem auto; padding: 0 1.5rem; }
header.intro { display: flex; gap: 1.75rem; align-items: flex-start;
  background: var(--card); border-radius: 12px; padding: 1.25rem 1.4rem;
  margin-bottom: 1.1rem; }
header.intro .introtext { flex: 1; }
.overline { font-size: 8pt; font-weight: 600; letter-spacing: 0.08em;
  text-transform: uppercase; color: var(--blue); }
h1 { font-size: 22pt; font-weight: 700; margin: 0.1rem 0 0.7rem; line-height: 1.15;
  letter-spacing: -0.01em; }
.rules { white-space: pre-line; color: #3a4250; margin: 0; }
header.intro svg.board { width: 14rem; flex: none; }
svg.grid { width: 24rem; height: auto; display: block; }
svg.board { height: auto; display: block; }
svg.defs { position: absolute; }
svg.board text.mark { font-family: GuideRoboto, Roboto, Arial, sans-serif; }
section.key { margin: 0.8rem 0; padding: 1.1rem 1.2rem; background: #fff;
  border: 1px solid #e3e6eb; border-radius: 12px;
  box-shadow: 0 1px 2px rgba(20,30,50,0.06), 0 2px 8px rgba(20,30,50,0.05);
  break-inside: avoid; }
.grids { --gap: 1.25rem; display: flex; gap: var(--gap); margin-bottom: 0.8rem; }
figure { margin: 0; }
section.key figure { flex: none; width: calc((100% - var(--gap)) / 2); }
figcaption { font-size: 8pt; font-weight: 600; color: var(--muted);
  text-align: center; margin-top: 0.35rem; }
section.key svg.board { width: 100%; }
.grids.suppose { margin-top: -0.2rem; margin-bottom: 0; }
.eyebrow { display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.3rem; }
.num { display: inline-flex; min-width: 1.45rem; height: 1.45rem; border-radius: 7px;
  background: var(--blue); color: #fff; align-items: center; justify-content: center;
  font-size: 9.5pt; font-weight: 700; }
.kicker { font-size: 8pt; font-weight: 600; letter-spacing: 0.06em;
  text-transform: uppercase; color: var(--muted); }
.breakin { font-size: 7.5pt; font-weight: 700; letter-spacing: 0.06em;
  text-transform: uppercase; color: #fff; background: var(--red);
  border-radius: 999px; padding: 0.1rem 0.55rem; }
section.key h2 { font-size: 13pt; font-weight: 700; margin: 0 0 0.35rem;
  line-height: 1.3; }
section.key p { margin: 0.4rem 0; }
div.fill { break-inside: avoid; margin: 0.8rem 0; padding: 0.7rem 1.2rem;
  background: var(--card); border-radius: 10px; }
p.fill { break-after: avoid; margin: 0; color: #3a4250; }
details { margin-top: 0.35rem; }
summary { display: inline-block; font-size: 8pt; font-weight: 600; color: var(--blue);
  cursor: pointer; list-style: none; border: 1px solid #c9d8f5; border-radius: 999px;
  padding: 0.05rem 0.6rem; background: #fff; }
summary::-webkit-details-marker { display: none; }
summary::before { content: "▸ "; }
details[open] summary::before { content: "▾ "; }
details ul { font-size: 9pt; color: #3a4250; padding-left: 1.1rem; margin: 0.4rem 0; }
img.original { max-width: 24rem; }
.sidebyside { display: flex; gap: 2rem; align-items: flex-start; }
.cell { fill: #fff; stroke: var(--line); stroke-width: 1; }
.edge { stroke: var(--box); stroke-width: 2.6; }
.border { fill: none; stroke: var(--box); stroke-width: 4; }
.dot { stroke: #000; }
text { font-family: "Segoe UI", "Ubuntu Sans", Ubuntu, Roboto, Arial, sans-serif; }
.given { font-size: 30px; fill: #000; }
@page { size: A4; margin: 15mm; }
@media print {
  body { max-width: none; margin: 0; padding: 0; }
  section.key { margin: 0.5rem 0; padding: 0.8rem 0.85rem; }
  div.fill { margin: 0.5rem 0; }
  .grids { margin-bottom: 0.5rem; }
  details { display: none; }
}
"""


class Grid:
    """The geometry of one board's drawing: every cell, outside ones too."""

    def __init__(self, rules):
        self.rules = rules
        self.n = rules["size"]
        every = rules_file.cells(rules)
        self.top = min(r for r, _ in every)
        self.left = min(c for _, c in every)
        self.rows = max(r for r, _ in every) - self.top + 1
        self.columns = max(c for _, c in every) - self.left + 1
        self.givens = {tuple(g["cell"]): g["digit"] for g in rules["givens"]}
        self.region = {
            tuple(cell): k
            for k, region in enumerate(rules["regions"])
            for cell in region
        }

    def x(self, column):
        return (column - self.left) * CELL

    def y(self, row):
        return (row - self.top) * CELL

    def centre(self, cell):
        return self.x(cell[1]) + CELL / 2, self.y(cell[0]) + CELL / 2


def _text(x, y, cls, text):
    """A centred text."""
    return (
        f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" text-anchor="middle">'
        f"{html.escape(str(text))}</text>"
    )


def _clue(grid, clue):
    """The SVG for one clue's mark."""
    cells = [tuple(c) for c in clue["cells"]]
    rule, values = clue["rule"], clue["values"]
    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in map(grid.centre, cells))
    if rule in ("difference", "ratio"):
        (ax, ay), (bx, by) = grid.centre(cells[0]), grid.centre(cells[1])
        white = rule == "difference"
        fill = "#fff" if white else "#000"
        shown_value = values[0] not in (1, 2)
        mark = (
            f'<circle class="dot" cx="{(ax + bx) / 2:.1f}" cy="{(ay + by) / 2:.1f}" '
            f'r="7.5" fill="{fill}" stroke="#111" stroke-width="1.6" '
            f'data-clue="{html.escape(clue["id"])}"/>'
        )
        if shown_value:
            mark += _text((ax + bx) / 2, (ay + by) / 2 + 4, "dotvalue", values[0])
        return mark
    if rule in LINE_COLOURS:
        bulb = ""
        if rule in ("thermo", "slow_thermo", "arrow"):
            bx, by = grid.centre(cells[0])
            bulb = (
                f'<circle class="bulb" cx="{bx:.1f}" cy="{by:.1f}" r="14" '
                f'fill="none" stroke="{LINE_COLOURS[rule]}" stroke-width="3"/>'
            )
        return (
            f'<polyline class="line {rule}" points="{points}" fill="none" '
            f'stroke="{LINE_COLOURS[rule]}" stroke-width="6" opacity="0.6"/>{bulb}'
        )
    if rule in ("killer_cage", "little_killer"):
        out = [
            f'<rect class="cage" x="{grid.x(cell[1]) + 4}" y="{grid.y(cell[0]) + 4}" '
            f'width="{CELL - 8}" height="{CELL - 8}" fill="none" stroke="#555" '
            'stroke-dasharray="3 2"/>'
            for cell in cells
        ]
        x, y = grid.centre(cells[0])
        out.append(_text(x - 12, y - 10, "cagesum", values[0]))
        return "".join(out)
    if rule in ("skyscraper", "numbered_rooms"):
        # The clue's digit is the solver's to find: its outside cell is drawn
        # empty, like any cell, and fills only through the candidates.
        return ""
    return f'<polyline class="line" points="{points}" fill="none" stroke="#888"/>'


def render(rules):
    """The plain board as an SVG string: its cells, house edges, clues and
    givens, for the import check's side-by-side (`plain_page`). A guide page
    never uses it: it draws its grids over SudokuPad's base image
    (`guide_overlay`)."""
    grid = Grid(rules)
    out = [
        f'<svg class="grid" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {grid.columns * CELL} {grid.rows * CELL}">'
    ]
    out.extend(
        f'<rect class="cell" x="{grid.x(cell[1])}" y="{grid.y(cell[0])}" '
        f'width="{CELL}" height="{CELL}" data-cell="{rules_file.cell_name(cell)}"/>'
        for cell in rules_file.cells(rules)
    )
    out.extend(_house_edges(grid))
    out.append(
        f'<rect class="border" x="0" y="0" width="{grid.columns * CELL}" '
        f'height="{grid.rows * CELL}"/>'
    )
    out.extend(_clue(grid, clue) for clue in rules["clues"])
    for cell, digit in grid.givens.items():
        x, y = grid.centre(cell)
        out.append(_text(x, y + 10, "given", digit))
    out.append("</svg>")
    return "".join(out)


def _house_edges(grid):
    """Thick lines on the board's outline, round its holes and between regions."""
    n, edges = grid.n, []
    holes = rules_file.holes(grid.rules)
    on = lambda r, c: 0 <= r < n and 0 <= c < n and (r, c) not in holes
    for r in range(n):
        for c in range(n):
            if not on(r, c):
                continue
            region = grid.region.get((r, c))
            if not on(r, c + 1) or grid.region.get((r, c + 1)) != region:
                edges.append((c + 1, r, c + 1, r + 1))
            if not on(r + 1, c) or grid.region.get((r + 1, c)) != region:
                edges.append((c, r + 1, c + 1, r + 1))
            if not on(r, c - 1):
                edges.append((c, r, c, r + 1))
            if not on(r - 1, c):
                edges.append((c, r, c + 1, r))
    return [
        f'<line class="edge" x1="{grid.x(a)}" y1="{grid.y(b)}" x2="{grid.x(c)}" '
        f'y2="{grid.y(d)}" stroke-linecap="square"/>'
        for a, b, c, d in edges
    ]


def _step_items(rules, record, before, numbers):
    """A collapsed list's items: one line per run of `numbers`
    (`guide_words.step_lines`)."""
    return "".join(
        f'<li class="step" data-steps="{" ".join(map(str, steps))}">'
        f"{html.escape(line)}</li>"
        for steps, line in guide_words.step_lines(rules, record, before, numbers)
    )


def _fill(rules, entry, record, before):
    """One stretch of fill: the skill's sentence, then its steps' lines."""
    numbers = range(entry["first"], entry["last"] + 1)
    return (
        f'<div class="fill" data-steps="{entry["first"]}-{entry["last"]}">'
        f'<p class="fill">{html.escape(entry["sentence"])}</p><details><summary>'
        f"Show all {plural(len(numbers), 'step')}</summary>"
        f"<ul>{_step_items(rules, record, before, numbers)}</ul></details></div>"
    )


def _page(title, body, css=""):
    return (
        '<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title><style>{STYLE}{css}</style></head>"
        f"<body>{body}</body></html>\n"
    )


def _image(image):
    return (
        f'<img class="original" src="{html.escape(image)}" alt="the original puzzle">'
    )


def plain_page(rules, image=None):
    """The rules file's plain render, beside the original image when given."""
    body = f"<h1>{html.escape(rules.get('title', 'Rules file'))}</h1>"
    pair = (_image(image) if image else "") + render(rules)
    return _page("Rules file render", body + f'<div class="sidebyside">{pair}</div>')


def _key_section(entry, key, pictures, board, steps_also):
    """Key idea `key` as one card: its before and after pictures side by
    side, then its number badge, the break-in label when flagged, its heading
    and its paragraphs, which sit beside its supposition picture, in the row
    under, when it has one. `pictures` is {"before", "after"[, "suppose"]}: the
    grids, drawn over `board`."""
    tag = '<span class="breakin">Break-in</span>' if entry.get("break_in") else ""
    text = (
        f'<div class="text"><div class="eyebrow"><span class="num">{key}</span>'
        f'<span class="kicker">Key idea {key}</span>{tag}</div>'
        f"<h2>{html.escape(entry['heading'])}</h2>"
        + "".join(f"<p>{html.escape(p)}</p>" for p in entry["paragraphs"])
        + f"{steps_also}</div>"
    )
    if "suppose" in pictures:
        cell, digit = entry["supposition"]["assume"]
        words = f"Suppose {rules_file.cell_name(cell)} were {digit}"
        text = (  # the row holding the grid and the words
            '<div class="grids suppose">'
            f"<figure>{guide_overlay.grid_svg(pictures['suppose'], board, words)}"
            f"<figcaption>{html.escape(words)}</figcaption></figure>{text}</div>"
        )
    steps = " ".join(map(str, range(entry["first"], entry["last"] + 1)))
    return (
        f'<section class="key" data-key="{key}" data-steps="{steps}">'
        '<div class="grids">'
        f"<figure>{guide_overlay.grid_svg(pictures['before'], board, f'key idea {key}, before')}"
        "<figcaption>Before</figcaption></figure>"
        f"<figure>{guide_overlay.grid_svg(pictures['after'], board, f'key idea {key}, after')}"
        f"<figcaption>After</figcaption></figure></div>{text}</section>"
    )


def guide_page(rules, record, grids, base, board, image=None):
    """The solve guide `grids["guide"]` laid out for `record`, the image once
    at the top when given. `grids` is `guide_grids.grids` for the guide file,
    `base` is the PNG bytes of the puzzle with no marks (the page embeds it
    once as a data URI, and refuses to build unless it is whole, naming its
    id), and `board` is the `guide_overlay.Board` of where that image sits."""
    if not guide_grids.is_whole_png(base):
        base_id = guide_grids.base_request(rules)["id"]
        raise ValueError(f"no image for the grid {base_id}")
    guide, ideas = grids["guide"], iter(grids["ideas"])
    before = states(rules, record)
    body = [
        f"{guide_overlay.defs(base, board)}"
        '<header class="intro"><div class="introtext">'
        '<div class="overline">Solve guide</div>'
        f"<h1>{html.escape(rules.get('title', 'Solve guide'))}</h1>"
    ]
    if image:
        body.append(_image(image))
    if rules.get("rules_text"):
        body.append(f'<p class="rules">{html.escape(rules["rules_text"])}</p>')
    body.append("</div>")
    body.append(guide_overlay.grid_svg(grids["start"], board, "the starting grid"))
    body.append("</header>")
    keys = 0
    for entry in guide["entries"]:
        if entry["type"] == "fill":
            body.append(_fill(rules, entry, record, before))
            continue
        keys += 1
        numbers = range(entry["first"], entry["last"] + 1)
        explained = guide_file.explained(entry)
        also = [i for i in numbers if i not in explained]
        details = (
            '<details class="also"><summary>Also in this stretch</summary>'
            f"<ul>{_step_items(rules, record, before, also)}</ul></details>"
            if also
            else ""
        )
        body.append(_key_section(entry, keys, next(ideas), board, details))
    if record.get("stuck"):
        why = (
            f"{record['stuck']['timeouts']} proofs ran out of time"
            if record["stuck"].get("timeouts")
            else "no further step was proved"
        )
        body.append(
            f'<section class="stuck"><p>The search is stuck here: {why}. '
            "These are the candidates left.</p>"
            f"{guide_overlay.grid_svg(grids['stuck'], board, 'the stuck point')}</section>"
        )
    return _page("Solve guide", "".join(body), guide_overlay.font_css())
