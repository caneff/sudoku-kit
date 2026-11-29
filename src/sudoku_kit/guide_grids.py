"""The grids a solve guide needs, as requests for SudokuPad to draw (spec
#158).

`requests(rules, record, guide)` returns one request per grid on the page, in
page order: the starting grid, each key idea's before and after, and the stuck
point when the record ends stuck. A request is `{"id", "actions",
"cosmetics"}`: `actions` the SudokuPad action strings that draw the grid on
the puzzle's own board, `cosmetics` the `lines` and `overlays` the idea's marks
add in SudokuPad puzzle field shapes, and `id` a hash of both, so equal
drawings hash equal and a renderer skips a grid it has drawn. A key idea with
a supposition has a third request after its before and after: the
"suppose this cell were X" picture.

What a grid shows (`docs/guide-file.md`):

- A placed digit is `vl:<digit>`; a given is the puzzle's own and is not
  drawn. A cell still holding several digits shows them as centre marks
  (`cd:<digit>`), only in the cells the idea's move uses or changes. Nothing is
  struck out.
- before(k) is the candidates before the idea's first step, with the early
  removals of the ideas before it taken off. Its used cells, the cells of the
  constraints its explained steps name, take solver colour `q`.
- after(k) is before(k) less what the explained steps and the idea's own early
  removals remove. Its changed cells, those the explained steps claim and the
  early removals touch, take solver colour `8`. The idea's other steps, the
  routine ones, are left out, so they first show in before(k + 1).
- A mark of the idea is drawn on both its grids. An `arrow` is a line with an
  arrowhead between two cell centres, a `circle` an overlay with a red border,
  a `label` small grey overlay text along the top edge of its cell, and a
  `highlight` the cell's colour `HIGHLIGHT_COLOUR`, over the move's own shading.
- A supposition grid draws no candidates: the assumed digit entered in a cell
  coloured `7`, each forced digit entered with its place in the order as a
  corner mark (`pm:<n>`), and the clash cells coloured `2`.
- The stuck point is the candidates the search ended with, less every early
  removal, in every cell it has not solved.

Actions come cell by cell in row order: `sl:<cell>`, its value or its centre
marks in ascending digit order, its colour, then `ds`, so each cell's actions
apply to that cell alone.
"""

import hashlib
import json

from sudoku_kit import guide_file, rules_file
from sudoku_kit.guide_state import claim_marks, eliminations, less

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


def _grid(rules, candidates, marked=None, shaded=None, cosmetics=None):
    """One request. `candidates` is {cell: digits}; `marked`, when given, is
    the cells that draw centre marks, a placed digit drawing everywhere;
    `shaded` is {cell: colour}; `cosmetics` the marks' lines and overlays."""
    shaded = shaded or {}
    givens = {tuple(g["cell"]) for g in rules["givens"]}
    actions = []
    for cell in sorted(candidates):
        digits = sorted(candidates[cell])
        here = []
        if cell not in givens and len(digits) == 1:
            here.append(f"vl:{digits[0]}")
        elif cell not in givens and (marked is None or cell in marked):
            here.extend(f"cd:{d}" for d in digits)
        if cell in shaded:
            here.append(f"co:{shaded[cell]}")
        if here:
            actions += [f"sl:{rules_file.cell_name(cell)}", *here, "ds"]
    return _request(actions, cosmetics)


def _request(actions, cosmetics=None):
    cosmetics = cosmetics or {"lines": [], "overlays": []}
    text = json.dumps([actions, cosmetics], separators=(",", ":"))
    return {
        "id": hashlib.sha256(text.encode()).hexdigest()[:16],
        "actions": actions,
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
            overlays.append(
                {
                    "center": [row + LABEL_ROW, column + 0.5],
                    "width": 0,
                    "height": 0,
                    "text": mark["text"],
                    "fontSize": LABEL_SIZE,
                    "color": LABEL_GREY,
                }
            )
        else:
            colours[mark["cell"]] = HIGHLIGHT_COLOUR
    return {"lines": lines, "overlays": overlays}, colours


def _supposition(sup):
    """The "suppose this cell were X" request: no candidates, the assumed
    digit in `ASSUMED_COLOUR`, the forced digits numbered in order and the
    clash cells in `CLASH_COLOUR`."""
    cell, digit = sup["assume"]
    placed = {cell: ([f"vl:{digit}"], ASSUMED_COLOUR)}
    for place, (forced, digit) in enumerate(sup["forces"], 1):
        placed[forced] = ([f"vl:{digit}", f"pm:{place}"], None)
    for clash in sup["breaks"]:
        placed[clash] = (placed.get(clash, ([], None))[0], CLASH_COLOUR)
    actions = []
    for cell in sorted(placed):
        here, colour = placed[cell]
        if colour:
            here = [*here, f"co:{colour}"]
        actions += [f"sl:{rules_file.cell_name(cell)}", *here, "ds"]
    return _request(actions)


def _idea(rules, registry, entry, held, record, early):
    """(before, after, added): key idea `entry`'s two requests, and {cell:
    digits} of the early removals it adds. `held` is the candidates before
    each step less `early`."""
    first, last = entry["first"], entry["last"]
    explained = entry.get("explains") or list(range(first, last + 1))
    steps = [record["steps"][i - 1] for i in explained]
    added = {}
    for cell, digit in entry.get("early_removals", []):
        added.setdefault(cell, set()).add(digit)
    used = {c for step in steps for name in step["named"] for c in registry[name].cells}
    changed = set(added)
    for step in steps:
        changed |= claim_marks(step["claim"])[0]
    removed = eliminations(record, held, explained)
    start = held[first]
    after = {
        cell: digits - removed.get(cell, set()) - added.get(cell, set())
        for cell, digits in start.items()
    }
    marked = used | changed
    cosmetics, highlights = _cosmetics(entry.get("marks", []))
    return (
        _grid(
            rules,
            start,
            marked,
            dict.fromkeys(used, USED_COLOUR) | highlights,
            cosmetics,
        ),
        _grid(
            rules,
            after,
            marked,
            dict.fromkeys(changed, CHANGED_COLOUR) | highlights,
            cosmetics,
        ),
        added,
    )


def requests(rules, record, guide):
    """The grid requests of `guide`, a guide file as JSON parses it, drawn
    for `record`; refused, as `guide_file.check` does, when the guide does not
    hold."""
    guide = guide_file.check(rules, record, guide)
    before = guide_file.states(rules, record)
    registry = rules_file.registry(rules)
    out, early = [_request([])], {}
    for entry in guide["entries"]:
        if entry["type"] != "key":
            continue
        held = {
            i: less(before[i], early) for i in range(entry["first"], entry["last"] + 2)
        }
        first, second, added = _idea(rules, registry, entry, held, record, early)
        out += [first, second]
        if "supposition" in entry:
            out.append(_supposition(entry["supposition"]))
        for cell, digits in added.items():
            early[cell] = early.get(cell, set()) | digits
    if record.get("stuck"):
        stuck = less(guide_file.stuck_candidates(record["stuck"]), early)
        out.append(_grid(rules, stuck))
    return out
