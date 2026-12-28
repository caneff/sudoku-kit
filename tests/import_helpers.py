"""What the solve-guide import and rules-file tests share: the committed
puzzles, and running the command line on one, edited or not."""

import json
from pathlib import Path

from sudoku_kit.solve_guide import main

FIXTURES = Path(__file__).parent / "solve_guide"
DIAGONAL_DOTS = FIXTURES / "diagonal-dots-000HUJ.json"
SKYSCRAPER = FIXTURES / "skyscraper-nextdoor-000N2S.json"


def import_only(args):
    """The command line with no search step: these cases check the import and
    the checks, and a search on every fixture would take minutes."""
    return main([*args, "--max-steps", "0"])


def run_import(source, out):
    code = import_only([str(source), str(out)])
    rules = json.loads((out / "rules.json").read_text())
    checks = json.loads((out / "checks.json").read_text())
    return code, rules, checks


def clue_of(rules, rule, a, b):
    """The clue of `rule` joining cells `a` and `b`, in either order."""
    pair = {tuple(a), tuple(b)}
    found = [
        c
        for c in rules["clues"]
        if c["rule"] == rule and {tuple(cell) for cell in c["cells"]} == pair
    ]
    assert len(found) == 1, (rule, a, b, rules["clues"])
    return found[0]


def write_changed(tmp_path, source, change, name="changed.json"):
    """`source`'s puzzle JSON, written to a file after `change(puzzle)`."""
    puzzle = json.loads(source.read_text())
    change(puzzle)
    path = tmp_path / name
    path.write_text(json.dumps(puzzle))
    return path


def import_changed(tmp_path, source, change):
    """Run the command line on `source` after `change(puzzle)`."""
    code = import_only(
        [str(write_changed(tmp_path, source, change)), str(tmp_path / "out")]
    )
    out = tmp_path / "out" / "rules.json"
    return code, json.loads(out.read_text()) if out.exists() else None
