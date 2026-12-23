"""The solve guide as an HTML page: a guide file, which the `/solve-guide`
skill writes, drawn against its step record and the rules file (specs #106
and #127).

`deductions(rules, record)` groups the record's steps into deductions. A step
joins an earlier deduction naming the same set of constraints, adjacent or
not, unless a step between them changed a cell that deduction uses (a cell of
its named constraints or of its claims). A step whose claim is a chain or an
`either` is a deduction of its own. A deduction sits at its last step's
position. Grouping is computed from the record alone, so two runs over the
same record group its steps the same way.

`guide_page(rules, record, grids, images)` is the whole guide. The guide file,
version 1, is described in `docs/guide-file.md`: an ordered list of entries,
each a key idea or a fill stretch over a run of steps, together covering every
step of the record exactly once, in order. `guide_file.check` refuses one that
does not, or that is malformed, naming the problem. The page opens with the
title, the original image once when given, the rules file's `rules_text` and
the picture of the starting grid.

SudokuPad draws the puzzle once (#204): `guide_grids.grids` checks the guide
file and says what each grid shows, by its place on the page, and `images`
holds the one PNG SudokuPad drew, the puzzle with no marks, by the id of the
`start` request. The page embeds it once as a data URI so it stays one file,
refuses to build without it, and draws every grid as that image with the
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
the steps, and one line covers several: the list's steps proved by the same
set of constraints share a line where that set first appears, saying what
goes and from what ("r1c12 lose 4; r1c3 is 3, from row 1."), and neighbouring
lines of single houses that each remove the digit of one solved cell in all
those houses become one line naming that cell first ("The 4 in r2c2: r2c134,
r134c2 and r1c1 lose 4."). Constraints are in words (`constraint_words`), a region as a
box, never a clue id. In print the collapsed lists are hidden: they do nothing
on paper. A stuck record ends the guide with the picture of the stuck point.

`render(rules)` is the plain grid, givens and clues only; `plain_page` puts it
beside the original image for the import comparison.
"""

import html

from sudoku_kit import guide_file, guide_grids, guide_overlay, rules_file
from sudoku_kit._guide_state import claim_marks
from sudoku_kit.guide_file import join_words, plural, states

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


def deductions(rules, record):
    """The record's deductions in guide order, each `{"named", "steps"}`:
    `steps` its step numbers from 1."""
    registry = rules_file.registry(rules)
    groups, open_groups = [], {}
    for number, step in enumerate(record["steps"], 1):
        claim = step["claim"]
        key = frozenset(step["named"]) if "cell" in claim else None
        group = open_groups.get(key)
        if group is None:
            group = {"named": step["named"], "steps": [], "cells": set()}
            groups.append(group)
            if key is not None:
                open_groups[key] = group
        group["steps"].append(number)
        changed, _ = claim_marks(claim)
        group["cells"] |= changed
        for name in step["named"]:
            group["cells"].update(registry[name].cells)
        if "cell" in claim:
            open_groups = {
                k: g
                for k, g in open_groups.items()
                if g is group or tuple(claim["cell"]) not in g["cells"]
            }
    return sorted(
        ({k: g[k] for k in ("named", "steps")} for g in groups),
        key=lambda g: g["steps"][-1],
    )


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
    never uses it: SudokuPad draws those grids (`guide_grids`)."""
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


def describe_claim(claim):
    """A claim on no cell in words: a chain, or an `either`."""
    if "chain" in claim:
        return "chain " + " < ".join(rules_file.cell_name(c) for c in claim["chain"])
    return "at least one of several patterns holds"


def _cell_words(cells):
    """Cells as a list of blocks in words: r2c134, r134c2 and r1c1."""
    return join_words(rules_file.cell_list(cells).split(", "))


def _digit_words(digits):
    return join_words([str(d) for d in sorted(digits)])


def _changes(record, before, numbers):
    """{cell: (digits removed, digits left)} over the cell claims of steps
    `numbers`, in order of each cell's first claim."""
    out = {}
    for i in numbers:
        claim = record["steps"][i - 1]["claim"]
        if "cell" not in claim:
            continue
        cell = tuple(claim["cell"])
        gone, _ = out.get(cell, (frozenset(), None))
        out[cell] = (
            gone | (before[i][cell] - before[i + 1][cell]),
            before[i + 1][cell],
        )
    return out


def _change_words(changes, record, numbers, left=False):
    """What `changes` does in words, joined by `;`: cells losing the same
    digits share one phrase (r1c12 lose 4), a placed cell reads as its digit
    (r1c3 is 3), and one that loses nothing by what it keeps. A claim on no
    cell reads as `describe_claim` gives it. With `left`, a losing phrase also
    says what its cells have left (r1c12 lose 4 (left: 1 2)), and only cells
    left with the same digits share it."""
    phrases = {}
    for cell, (gone, rest) in changes.items():
        if len(rest) == 1:
            key = ("is", next(iter(rest)), None)
        elif gone:
            key = ("loses", gone, rest if left else None)
        else:
            key = ("keeps", rest, None)
        phrases.setdefault(key, []).append(cell)
    out = []
    for (verb, digits, rest), cells in phrases.items():
        one = len(cells) == 1
        if verb == "is":
            out.append(f"{_cell_words(cells)} {'is' if one else 'are'} {digits}")
        elif verb == "loses":
            words = _digit_words(digits)
            phrase = f"{_cell_words(cells)} {'loses' if one else 'lose'} {words}"
            if rest is not None:
                phrase += f" (left: {' '.join(map(str, sorted(rest)))})"
            out.append(phrase)
        else:
            out.append(
                f"{_cell_words(cells)} {'keeps' if one else 'keep'} "
                + " ".join(map(str, sorted(digits)))
            )
    for i in numbers:
        claim = record["steps"][i - 1]["claim"]
        if "cell" not in claim:
            out.append(describe_claim(claim))
    return "; ".join(out)


def describe_steps(record, before, numbers, left=False):
    """What steps `numbers` of `record` do, in words: the digits each cell
    loses, or the digit it is, cells with the same change in one phrase.
    `before` is `states(rules, record)`. `left` adds what each losing cell has
    left, as `solve-deductions` prints it (`_change_words`)."""
    return _change_words(_changes(record, before, numbers), record, numbers, left)


CLUE_WORDS = {
    "difference": lambda v: "white dot" if v == 1 else f"white dot {v}",
    "ratio": lambda v: "black dot" if v == 2 else f"black dot {v}",
    "thermo": lambda v: "thermometer",
    "slow_thermo": lambda v: "slow thermometer",
    "renban": lambda v: "renban line",
    "whisper": lambda v: "whisper line",
    "lockout": lambda v: "lockout line",
    "arrow": lambda v: "arrow",
    "killer_cage": lambda v: f"killer cage {v}",
    "little_killer": lambda v: f"little killer {v}",
    "skyscraper": lambda v: "skyscraper",
    "numbered_rooms": lambda v: "numbered room",
    "anti_knight": lambda v: "knight's move",
    "tessellation": lambda v: "tessellation edge",
    "consecutive_set": lambda v: "consecutive set",
}
OUTSIDE_RULES = ("skyscraper", "numbered_rooms")


def _corner_partner(rules, clue):
    """The clue that crosses `clue` at one corner, a dot of the same kind and
    value on the other diagonal of the same 2x2 block, or None."""
    if clue["rule"] not in ("difference", "ratio") or len(clue["cells"]) != 2:
        return None
    (r1, c1), (r2, c2) = clue["cells"]
    if abs(r1 - r2) != 1 or abs(c1 - c2) != 1:
        return None
    other = {(r1, c2), (r2, c1)}
    return next(
        (
            c
            for c in rules["clues"]
            if c["rule"] == clue["rule"]
            and c["values"] == clue["values"]
            and {tuple(x) for x in c["cells"]} == other
        ),
        None,
    )


def constraint_words(rules, name):
    """A named constraint as a solver reads it: a row or column by its name, a
    region as a box, a clue by its kind and its cells (first to last, or the
    outside cell of a clue read from outside), never by its id. Two diagonal
    dots that cross at one corner are one dot at their 2x2 block, as the
    picture draws them."""
    if name in rules_file.house_names(rules):
        return name.replace("region", "box")
    clue = next(c for c in rules["clues"] if c["id"] == name)
    value = clue["values"][0] if clue["values"] else None
    kind = CLUE_WORDS[clue["rule"]](value)
    partner = _corner_partner(rules, clue)
    if partner is not None:
        return f"{kind} at {rules_file.cell_list(clue['cells'] + partner['cells'])}"
    cells = [rules_file.cell_name(c) for c in clue["cells"]]
    if clue["rule"] in OUTSIDE_RULES or len(cells) == 1:
        where = cells[0]
    else:
        where = f"{cells[0]}-{cells[-1]}"
    return f"{kind} {where}"


def named_words(rules, named):
    """A step's named constraints in words, each once, joined."""
    return join_words(list(dict.fromkeys(constraint_words(rules, n) for n in named)))


def constraint_names(rules, names):
    """`names` as the rules file names constraints: a house or clue name is
    kept, and a name in the words `constraint_words` gives (box 5, black dot
    at r12c12) stands for every constraint that reads as it, so a corner dot
    gives both its diagonal clues. A name that is neither is kept, for the
    caller to refuse. Each name once, in order."""
    registry = rules_file.registry(rules)
    by_words = {}
    for name in registry:
        by_words.setdefault(constraint_words(rules, name), []).append(name)
    out = []
    for name in names:
        out += [name] if name in registry else by_words.get(name, [name])
    return list(dict.fromkeys(out))


def _removes_one(record, before, i):
    """The one digit step `i` removes from its cell, or None."""
    claim = record["steps"][i - 1]["claim"]
    if "cell" not in claim:
        return None
    cell = tuple(claim["cell"])
    gone = before[i][cell] - before[i + 1][cell]
    return next(iter(gone)) if len(gone) == 1 else None


def _sources(houses, record, before, i):
    """(digit, cells): the one digit step `i` removes and the solved cells
    holding it in the one house the step names, other than its own cell; or
    (None, empty) when the step removes more or names more than one house."""
    step = record["steps"][i - 1]
    digit = _removes_one(record, before, i)
    house = houses.get(step["named"][0]) if len(set(step["named"])) == 1 else None
    if digit is None or house is None:
        return None, set()
    cell = tuple(step["claim"]["cell"])
    return digit, {c for c in house if c != cell and before[i][c] == {digit}}


def _runs(rules, record, before, numbers):
    """Steps `numbers` as runs for one line each (Chris on #151). Cell claims
    proved by the same set of constraints share a run, wherever they fall in
    the list, placed where the set first appears; a claim on no cell is a run
    of its own. Then neighbouring runs of single houses that each remove only
    the digit of one solved cell in all of them join (a given clearing its
    row, column and box). A set of constraints is the words it reads as
    (`constraint_words`), so the two diagonal clues of one corner dot are one
    set (#153). Each run is `{"steps", "named", "sources", "digit"}`: `named`
    the one set of constraints' words, or None once the run spans houses;
    `sources` the solved cells holding `digit` in every house of the run,
    empty when there is none."""
    houses = rules_file.house_names(rules)
    runs, by_named = [], {}
    for i in numbers:
        step = record["steps"][i - 1]
        named = frozenset(constraint_words(rules, n) for n in step["named"])
        digit, sources = _sources(houses, record, before, i)
        run = by_named.get(named) if "cell" in step["claim"] else None
        if run is None:
            run = {"steps": [], "named": named, "sources": sources, "digit": digit}
            runs.append(run)
            if "cell" in step["claim"]:
                by_named[named] = run
        elif run["digit"] == digit:
            run["sources"] = run["sources"] & sources
        else:
            run["sources"] = set()
        run["steps"].append(i)
    joined = []
    for run in runs:
        last = joined[-1] if joined else None
        shared = (
            last["sources"] & run["sources"]
            if last is not None and last["digit"] == run["digit"]
            else set()
        )
        if shared:
            last["steps"] += run["steps"]
            last["named"] = None
            last["sources"] = shared
        else:
            joined.append(dict(run))
    return joined


def _run_line(rules, record, before, run):
    """One run's line: a constraint's run says what goes and from what; a
    solved cell clearing its houses names the cell and its digit first."""
    steps = run["steps"]
    if run["named"] is not None:
        named = record["steps"][steps[0] - 1]["named"]
        what = describe_steps(record, before, steps)
        return f"{what}, from {named_words(rules, named)}."
    source = min(run["sources"])
    digit = run["digit"]
    by_house = {}
    for i in steps:
        step = record["steps"][i - 1]
        by_house.setdefault(step["named"][0], []).append(step["claim"]["cell"])
    blocks = [
        b
        for cells in by_house.values()
        for b in rules_file.cell_list(cells).split(", ")
    ]
    changes = _changes(record, before, steps)
    placed = [
        f"{rules_file.cell_name(c)} is {next(iter(left))}"
        for c, (_, left) in changes.items()
        if len(left) == 1
    ]
    then = f", so {join_words(placed)}" if placed else ""
    return (
        f"The {digit} in {rules_file.cell_name(source)}: "
        f"{join_words(blocks)} lose {digit}{then}."
    )


def _step_items(rules, record, before, numbers):
    """A collapsed list's items: one line per run of `numbers` (`_runs`)."""
    return "".join(
        f'<li class="step" data-steps="{" ".join(map(str, run["steps"]))}">'
        f"{html.escape(_run_line(rules, record, before, run))}</li>"
        for run in _runs(rules, record, before, numbers)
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


def _picture(request, board, alt):
    return guide_overlay.grid_svg(request, board, alt)


def _key_section(entry, key, pictures, board, steps_also):
    """Key idea `key` as one card: its before and after pictures side by
    side, then its number badge, the break-in label when flagged, its heading
    and its paragraphs, which sit beside its supposition picture, in the row
    under, when it has one. `pictures` is {"before", "after"[, "suppose"]}: the
    grid requests, drawn over `board`."""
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
            f"<figure>{_picture(pictures['suppose'], board, words)}"
            f"<figcaption>{html.escape(words)}</figcaption></figure>{text}</div>"
        )
    steps = " ".join(map(str, range(entry["first"], entry["last"] + 1)))
    return (
        f'<section class="key" data-key="{key}" data-steps="{steps}">'
        '<div class="grids">'
        f"<figure>{_picture(pictures['before'], board, f'key idea {key}, before')}"
        "<figcaption>Before</figcaption></figure>"
        f"<figure>{_picture(pictures['after'], board, f'key idea {key}, after')}"
        f"<figcaption>After</figcaption></figure></div>{text}</section>"
    )


def guide_page(rules, record, grids, images, board, image=None):
    """The solve guide `grids["guide"]` laid out for `record`, the image once
    at the top when given. `grids` is `guide_grids.grids` for the guide file,
    `images` is {grid id: PNG bytes} holding a whole PNG for the `start`
    request, the puzzle with no marks (the page embeds it once as a data URI,
    and refuses to build without it, naming its id), and `board` is the
    `guide_overlay.Board` of where that image sits."""
    missing = guide_grids.missing([grids["start"]], images)
    if missing:
        raise ValueError(f"no image for the grids {', '.join(missing)}")
    guide, ideas = grids["guide"], iter(grids["ideas"])
    before = states(rules, record)
    body = [
        f"{guide_overlay.defs(images[grids['start']['id']], board)}"
        '<header class="intro"><div class="introtext">'
        '<div class="overline">Solve guide</div>'
        f"<h1>{html.escape(rules.get('title', 'Solve guide'))}</h1>"
    ]
    if image:
        body.append(_image(image))
    if rules.get("rules_text"):
        body.append(f'<p class="rules">{html.escape(rules["rules_text"])}</p>')
    body.append("</div>")
    body.append(_picture(grids["start"], board, "the starting grid"))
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
            f"{_picture(grids['stuck'], board, 'the stuck point')}</section>"
        )
    return _page("Solve guide", "".join(body), guide_overlay.font_css())
