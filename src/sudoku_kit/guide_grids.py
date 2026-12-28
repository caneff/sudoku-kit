"""The grids a solve guide needs, as drawings over one SudokuPad image (specs
#158 and #204).

`grids(rules, record, guide)` checks the guide file and names each grid by
its place on the page: `start`, then per key idea its `before`, `after` and,
when it argues one, `suppose`, then `stuck` when the record ends stuck. A grid
is `{"cells", "cosmetics"}`: `cells` is {cell: {"digit" or "marks",
"colours"}}, holding only the cells that show something, and `cosmetics` the
`lines` and `overlays` the idea's marks add in SudokuPad puzzle field shapes.
`guide_overlay` draws a grid as SVG marks over SudokuPad's base image.

SudokuPad draws only the base image, the puzzle with no actions and no
cosmetics. `base_request(rules)` is that one request, as `grids.json` holds
it, and `is_whole_png(data)` says whether a render of it is whole.

What a grid shows (`docs/guide-file.md`):

- A placed digit is `digit`; a given is the puzzle's own and is not drawn. A
  cell still holding several digits shows them as centre `marks`, ascending,
  only in the cells the idea's move uses or changes. Nothing is struck out.
- before(k) is the candidates before the idea's first step, with the early
  removals of the ideas before it taken off. Its used cells, the cells of the
  constraints its explained steps name, take solver colour `q`.
- after(k) is before(k) less the idea's own early removals, except that a
  cell an explained step's cell claim names shows the record's candidates for
  it at the end of the idea's run (less the early removals), so a routine step
  that narrowed it first does not leave a pair beside the placed digit. Its
  changed cells, those the explained steps claim and the early removals touch,
  take solver colour `8`. The idea's unexplained steps
  are left out, so they first show in before(k + 1).
- A mark of the idea is drawn on both its grids, as are the arrows along a
  chain claim and the circles round an `either` claim its explained steps
  make. An `arrow` is a line with an arrowhead between two cell centres, a
  `circle` an overlay with a red border, a `label` small grey overlay text
  along the top edge of its cell, and a `highlight` adds the cell colour
  `HIGHLIGHT_COLOUR` beside the move's own shading.
- A supposition grid draws no candidates: the assumed digit entered in a cell
  coloured `7`, each forced digit entered with its place in the order as small
  overlay text in the cell's top-left corner (SudokuPad hides a corner mark
  under an entered value), and the clash cells coloured `2`.
- The stuck point is the candidates the search ended with, less every early
  removal, in every cell it has not solved and has narrowed; a cell still
  holding every digit is left blank.
- An outside cell (a clue cell beside the grid) is drawn like any other: its
  entered digit, its centre marks when the move uses or changes it, its
  colours.
"""

import hashlib
import json

from sudoku_kit import guide_file, rules_file
from sudoku_kit._guide_state import claim_marks, less, stuck_candidates

USED_COLOUR = "q"
CHANGED_COLOUR = "8"
HIGHLIGHT_COLOUR = "5"
ASSUMED_COLOUR = "7"
CLASH_COLOUR = "2"
MARK_RED = "#d0342c"
LABEL_GREY = "#6a7280"  # not SudokuPad's digit blue, `#1d6ae5`
ARROW_THICKNESS = 4
ARROW_HEAD = 0.3  # in cells
LABEL_SIZE = 12  # units of a 64-unit cell, under a centre mark's 19.2
LABEL_ROW = 0.18  # in cells from the cell's top edge
ORDER_ROW = 0.18  # in cells from the cell's top edge, an order number's centre
ORDER_COLUMN = 0.2  # in cells from the cell's left edge, an order number's centre
PNG_START = b"\x89PNG\r\n\x1a\n"
PNG_END = b"IEND\xaeB`\x82"  # the IEND chunk's type and CRC: a whole file ends so


def _grid(rules, candidates, marked=None, shaded=None, cosmetics=None):
    """One grid. `candidates` is {cell: digits}; `marked`, when given, is
    the cells that draw centre marks, a placed digit drawing everywhere;
    `shaded` is {cell: [colours]}; `cosmetics` the marks' lines and overlays."""
    shaded = shaded or {}
    givens = {tuple(g["cell"]) for g in rules["givens"]}
    cells = {}
    for cell, digits in candidates.items():
        here = {}
        if cell not in givens and len(digits) == 1:
            (here["digit"],) = digits
        elif cell not in givens and digits and (marked is None or cell in marked):
            here["marks"] = sorted(digits)
        if cell in shaded:
            here["colours"] = shaded[cell]
        if here:
            cells[cell] = here
    return {"cells": cells, "cosmetics": cosmetics or _no_cosmetics()}


def _no_cosmetics():
    return {"lines": [], "overlays": []}


def base_request(rules):
    """The one request SudokuPad is sent: the puzzle with no actions and no
    cosmetics, its `id` a hash of that and the rules file."""
    cosmetics = _no_cosmetics()
    text = json.dumps([rules, [], cosmetics], separators=(",", ":"), sort_keys=True)
    return {
        "id": hashlib.sha256(text.encode()).hexdigest()[:16],
        "actions": [],
        "cosmetics": cosmetics,
    }


def _centre(cell):
    return [cell[0] + 0.5, cell[1] + 0.5]


def _cosmetics(marks):
    """({"lines", "overlays"}, {cell: colour}): what an idea's marks add to
    each of its grids, in SudokuPad's puzzle fields. A line's `wayPoints` and
    an overlay's `center` are [row, column] in cells, a cell's centre at
    +0.5."""
    lines, overlays, colours = [], [], {}
    for mark in marks:
        kind = mark["type"]
        if kind == "arrow":
            lines.append(
                {
                    "wayPoints": [_centre(mark["from"]), _centre(mark["to"])],
                    "color": MARK_RED,
                    "thickness": ARROW_THICKNESS,
                    "headLength": ARROW_HEAD,
                }
            )
        elif kind == "circle":
            overlays.append(
                {
                    "center": _centre(mark["cell"]),
                    "width": 0.9,
                    "height": 0.9,
                    "rounded": True,
                    "backgroundColor": "#00000000",
                    "borderColor": MARK_RED,
                }
            )
        elif kind == "label":
            row, column = mark["cell"]
            overlays.append(_overlay_text(mark["text"], row + LABEL_ROW, column + 0.5))
        elif kind == "highlight":
            colours[mark["cell"]] = HIGHLIGHT_COLOUR
    return {"lines": lines, "overlays": overlays}, colours


def _overlay_text(text, row, column):
    """A zero-size overlay of `text` centred at ([row], [column]) in cells."""
    return {
        "center": [row, column],
        "width": 0,
        "height": 0,
        "text": text,
        "fontSize": LABEL_SIZE,
        "color": LABEL_GREY,
    }


def _supposition(sup):
    """The "suppose this cell were X" grid: no candidates, the assumed
    digit in `ASSUMED_COLOUR`, the forced digits numbered in order (overlay
    text in the cell's top-left corner, which shows over an entered digit) and
    the clash cells in `CLASH_COLOUR`."""
    cell, digit = sup["assume"]
    cells = {cell: {"digit": digit, "colours": [ASSUMED_COLOUR]}}
    overlays = []
    for place, (forced, digit) in enumerate(sup["forces"], 1):
        cells[forced] = {"digit": digit}
        overlays.append(
            _overlay_text(str(place), forced[0] + ORDER_ROW, forced[1] + ORDER_COLUMN)
        )
    for clash in sup["breaks"]:
        cells.setdefault(clash, {})["colours"] = [CLASH_COLOUR]
    return {"cells": cells, "cosmetics": {"lines": [], "overlays": overlays}}


def _shading(cells, colour, highlights):
    """{cell: [colours]}: `colour` on `cells`, a highlight's colour added."""
    out = {cell: [colour] for cell in cells}
    for cell, extra in highlights.items():
        out[cell] = [*out.get(cell, []), extra]
    return out


def _idea(rules, registry, entry, held, record):
    """(before, after, added): key idea `entry`'s two grids, and {cell:
    digits} of the early removals it adds. `held` is the candidates before
    each step less the earlier ideas' early removals."""
    explained = guide_file.explained(entry)
    steps = [record["steps"][i - 1] for i in explained]
    added = {}
    for cell, digit in entry.get("early_removals", []):
        added.setdefault(cell, set()).add(digit)
    used = {c for step in steps for name in step["named"] for c in registry[name].cells}
    changed, marks = set(added), list(entry.get("marks", []))
    for step in steps:
        cells, claimed = claim_marks(step["claim"])
        changed |= cells
        marks += claimed
    start = held[entry["first"]]
    end = held[entry["last"] + 1]
    placed = {tuple(step["claim"]["cell"]) for step in steps if "cell" in step["claim"]}
    after = {
        cell: (end[cell] if cell in placed else digits) - added.get(cell, set())
        for cell, digits in start.items()
    }
    marked = used | changed
    cosmetics, highlights = _cosmetics(marks)
    return (
        _grid(rules, start, marked, _shading(used, USED_COLOUR, highlights), cosmetics),
        _grid(
            rules,
            after,
            marked,
            _shading(changed, CHANGED_COLOUR, highlights),
            cosmetics,
        ),
        added,
    )


def grids(rules, record, guide, proof_limit=guide_file.PROOF_LIMIT):
    """{"guide", "start", "ideas", "stuck"}: `guide`, a guide file as JSON
    parses it, checked against `record` (refused as `guide_file.check` does),
    and its grids by place: `ideas` one {"before", "after"[,
    "suppose"]} per key idea in file order, `stuck` None unless the record
    ends stuck."""
    guide = guide_file.check(rules, record, guide, proof_limit)
    before = guide_file.states(rules, record)
    registry = rules_file.registry(rules)
    ideas, early = [], {}
    for entry in guide["entries"]:
        if entry["type"] != "key":
            continue
        held = {
            i: less(before[i], early) for i in range(entry["first"], entry["last"] + 2)
        }
        first, second, added = _idea(rules, registry, entry, held, record)
        idea = {"before": first, "after": second}
        if "supposition" in entry:
            idea["suppose"] = _supposition(entry["supposition"])
        ideas.append(idea)
        for cell, digits in added.items():
            early[cell] = early.get(cell, set()) | digits
    stuck = None
    if record.get("stuck"):
        left = less(stuck_candidates(record["stuck"]), early)
        narrowed = {
            cell for cell, digits in left.items() if len(digits) < rules["size"]
        }
        stuck = _grid(rules, left, narrowed)
    return {
        "guide": guide,
        "start": _grid(rules, {}),
        "ideas": ideas,
        "stuck": stuck,
    }


def is_whole_png(data):
    """Whether `data` opens and closes as a PNG does: not an empty or
    half-written file."""
    return data.startswith(PNG_START) and data.endswith(PNG_END)
