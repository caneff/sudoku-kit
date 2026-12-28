"""The solve guide's words (spec #216): a step record grouped into deductions,
steps and constraints as a solver reads them, and those constraint words read
back into rules-file names. `solve-deductions` prints them, `solve-guide
--named` reads them back, and the guide page (`guide_html`) only escapes and
places them.

`deductions(rules, record)` groups the record's steps into deductions. A step
joins an earlier deduction naming the same set of constraints, adjacent or
not, unless a step between them changed a cell that deduction uses (a cell of
its named constraints or of its claims). A step whose claim is a chain or an
`either` is a deduction of its own. A deduction sits at its last step's
position. Grouping is computed from the record alone, so two runs over the
same record group its steps the same way.

`step_lines(rules, record, before, numbers)` is the guide's collapsed lists:
one line covers several steps. The steps proved by the same set of constraints
share a line where that set first appears, saying what goes and from what
("r1c12 lose 4; r1c3 is 3, from row 1."), and neighbouring lines of single
houses that each remove the digit of one solved cell in all those houses
become one line naming that cell first ("The 4 in r2c2: r2c134, r134c2 and
r1c1 lose 4."). Constraints are in words (`constraint_words`), a region as a
box, never a clue id.
"""

from sudoku_kit import rules_file
from sudoku_kit._guide_state import claim_marks, eliminations
from sudoku_kit.guide_file import join_words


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
    last = {}
    for i in numbers:
        for cell in eliminations(record, before, [i]):
            last[cell] = i
    return {
        cell: (frozenset(gone), before[last[cell] + 1][cell])
        for cell, gone in eliminations(record, before, numbers).items()
    }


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
    gone = [d for ds in eliminations(record, before, [i]).values() for d in ds]
    return gone[0] if len(gone) == 1 else None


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


def step_lines(rules, record, before, numbers):
    """(step numbers, line) for each run of steps `numbers` (`_runs`)."""
    return [
        (run["steps"], _run_line(rules, record, before, run))
        for run in _runs(rules, record, before, numbers)
    ]
