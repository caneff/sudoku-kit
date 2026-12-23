"""The grids a solve guide needs, as drawings over one SudokuPad image (specs
#158 and #204).

`grids(rules, record, guide)` checks the guide file and names each grid by
its place on the page: `start`, then per key idea its `before`, `after` and,
when it argues one, `suppose`, then `stuck` when the record ends stuck.
`page_order(grids)` is the same grids as one list in page order. A grid is
`{"id", "actions", "cosmetics"}`: `actions` the SudokuPad action strings that
draw it on the puzzle's own board, `cosmetics` the `lines` and `overlays` the
idea's marks add in SudokuPad puzzle field shapes, and `id` a hash of both and
of the rules file. `guide_overlay` draws a grid as SVG marks over SudokuPad's
base image.

SudokuPad draws only the base image, the puzzle with no actions and no
cosmetics, which is the `start` grid. `requests(...)` is that one grid, as
`grids.json` holds it, and `missing(requests, images)` is the ids with no whole
PNG among `images`.

What a grid shows (`docs/guide-file.md`):

- A placed digit is `vl:<digit>`; a given is the puzzle's own and is not
  drawn. A cell still holding several digits shows them as centre marks
  (`cd:<digit>`), only in the cells the idea's move uses or changes. Nothing is
  struck out.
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

Actions come cell by cell in row order: `sl:<cell>`, its value or its centre
marks in ascending digit order, its colour, then `ds`, so each cell's actions
apply to that cell alone.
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
    """One request. `candidates` is {cell: digits}; `marked`, when given, is
    the cells that draw centre marks, a placed digit drawing everywhere;
    `shaded` is {cell: [colours]}; `cosmetics` the marks' lines and overlays."""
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
        here.extend(f"co:{colour}" for colour in shaded.get(cell, []))
        if here:
            actions += [f"sl:{rules_file.cell_name(cell)}", *here, "ds"]
    return _request(rules, actions, cosmetics)


def _request(rules, actions, cosmetics=None):
    cosmetics = cosmetics or {"lines": [], "overlays": []}
    text = json.dumps(
        [rules, actions, cosmetics], separators=(",", ":"), sort_keys=True
    )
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


def _supposition(rules, sup):
    """The "suppose this cell were X" request: no candidates, the assumed
    digit in `ASSUMED_COLOUR`, the forced digits numbered in order (overlay
    text in the cell's top-left corner, which shows over an entered digit) and
    the clash cells in `CLASH_COLOUR`."""
    cell, digit = sup["assume"]
    placed = {cell: ([f"vl:{digit}"], ASSUMED_COLOUR)}
    overlays = []
    for place, (forced, digit) in enumerate(sup["forces"], 1):
        placed[forced] = ([f"vl:{digit}"], None)
        overlays.append(
            _overlay_text(str(place), forced[0] + ORDER_ROW, forced[1] + ORDER_COLUMN)
        )
    for clash in sup["breaks"]:
        placed[clash] = (placed.get(clash, ([], None))[0], CLASH_COLOUR)
    actions = []
    for cell in sorted(placed):
        here, colour = placed[cell]
        if colour:
            here = [*here, f"co:{colour}"]
        actions += [f"sl:{rules_file.cell_name(cell)}", *here, "ds"]
    return _request(rules, actions, {"lines": [], "overlays": overlays})


def _shading(cells, colour, highlights):
    """{cell: [colours]}: `colour` on `cells`, a highlight's colour added."""
    out = {cell: [colour] for cell in cells}
    for cell, extra in highlights.items():
        out[cell] = [*out.get(cell, []), extra]
    return out


def _idea(rules, registry, entry, held, record):
    """(before, after, added): key idea `entry`'s two requests, and {cell:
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
    and its grid requests by place: `ideas` one {"before", "after"[,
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
            idea["suppose"] = _supposition(rules, entry["supposition"])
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
        "start": _request(rules, []),
        "ideas": ideas,
        "stuck": stuck,
    }


def page_order(grids):
    """The requests of `grids` as one list in page order."""
    out = [grids["start"]]
    for idea in grids["ideas"]:
        out += [
            idea[place] for place in ("before", "after", "suppose") if place in idea
        ]
    return out + ([grids["stuck"]] if grids["stuck"] else [])


def requests(rules, record, guide):
    """The requests for SudokuPad to draw: just the base image, `start`. The
    guide file is checked first, as `grids` does."""
    return render_requests(grids(rules, record, guide))


def render_requests(grids):
    """The requests for SudokuPad to draw, from `grids`: just `start`."""
    return [grids["start"]]


def missing(requests, images):
    """The ids among `requests`, in order and once each, with no whole PNG in
    `images`, {id: bytes}: none at all, or a file that does not open and
    close as a PNG does (an empty or half-written one)."""
    return list(
        dict.fromkeys(
            r["id"]
            for r in requests
            if not (
                images.get(r["id"], b"").startswith(PNG_START)
                and images[r["id"]].endswith(PNG_END)
            )
        )
    )
