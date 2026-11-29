"""The grids a solve guide needs, as requests for SudokuPad to draw (spec
#158).

`requests(rules, record, guide)` returns one request per grid on the page, in
page order: the starting grid, each key idea's before and after, and the stuck
point when the record ends stuck. A request is `{"id", "actions"}`: `actions`
the SudokuPad action strings that draw the grid on the puzzle's own board, and
`id` a hash of them, so equal states hash equal and a renderer skips a grid it
has drawn.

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
- The stuck point is the candidates the search ended with, less every early
  removal, in every cell it has not solved.

Actions come cell by cell in row order: `sl:<cell>`, its value or its centre
marks in ascending digit order, its colour, then `ds`, so each cell's actions
apply to that cell alone.
"""

import hashlib
import json

from sudoku_kit import guide_file, rules_file
from sudoku_kit.guide_html import _claim_marks, _eliminations, _less

USED_COLOUR = "q"
CHANGED_COLOUR = "8"


def _grid(rules, candidates, marked=None, shaded=(), colour=None):
    """One request. `candidates` is {cell: digits}; `marked`, when given, is
    the cells that draw centre marks, a placed digit drawing everywhere;
    `shaded` takes `colour`."""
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
            here.append(f"co:{colour}")
        if here:
            actions += [f"sl:{rules_file.cell_name(cell)}", *here, "ds"]
    return _request(actions)


def _request(actions):
    text = json.dumps(actions, separators=(",", ":"))
    return {"id": hashlib.sha256(text.encode()).hexdigest()[:16], "actions": actions}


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
        changed |= _claim_marks(step["claim"])[0]
    removed = _eliminations(record, held, explained)
    start = held[first]
    after = {
        cell: digits - removed.get(cell, set()) - added.get(cell, set())
        for cell, digits in start.items()
    }
    marked = used | changed
    return (
        _grid(rules, start, marked, used, USED_COLOUR),
        _grid(rules, after, marked, changed, CHANGED_COLOUR),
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
            i: _less(before[i], early) for i in range(entry["first"], entry["last"] + 2)
        }
        first, second, added = _idea(rules, registry, entry, held, record, early)
        out += [first, second]
        for cell, digits in added.items():
            early[cell] = early.get(cell, set()) | digits
    if record.get("stuck"):
        stuck = _less(guide_file.stuck_candidates(record["stuck"]), early)
        out.append(_grid(rules, stuck))
    return out
