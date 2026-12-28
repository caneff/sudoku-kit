"""The step record as one line per deduction, for the `/solve-guide` skill to
read before it writes the guide file (spec #127):

    python -m sudoku_kit.deduction_lines <output directory>

The directory is a `solve-guide` output directory: it reads `rules.json` and
`steps.json`. Each line is `D<k> (steps <numbers>): <changes>, from <constraints>.`
with the deductions of `guide_words.deductions` in guide order, so every step
of the record appears on exactly one line. The changes are the guide's step
lines' words (`guide_words.describe_steps`: the digits a cell loses, or the
digit it is), each loss followed by what its cells have left
(`r2c4 loses 6 (left: 1 2 3 4 5)`), and the constraints are `guide_words.named_words`, never a clue
id.

Exit codes: 0 printed, 2 `rules.json` or `steps.json` missing, unreadable or
malformed: a rules file `rules_file.load` refuses, a step record
`step_search.load_record` refuses, or a step naming a constraint `rules.json`
lacks or a cell off its board.
"""

import argparse
import sys
from pathlib import Path

from sudoku_kit import guide_words, rules_file, step_search
from sudoku_kit._guide_state import claim_marks
from sudoku_kit.guide_file import states


def lines(rules, record):
    """One line per deduction of `record`, in guide order."""
    out = []
    before = states(rules, record)
    for k, group in enumerate(guide_words.deductions(rules, record), 1):
        steps = ", ".join(map(str, group["steps"]))
        changes = guide_words.describe_steps(record, before, group["steps"], left=True)
        named = guide_words.named_words(rules, group["named"])
        label = "steps" if len(group["steps"]) > 1 else "step"
        out.append(f"D{k} ({label} {steps}): {changes}, from {named}.")
    return out


def _record(path, rules):
    """The step record at `path`, refused when there is none, or when a step
    names a constraint `rules` lacks or claims a cell off its board."""
    if not path.exists():
        raise ValueError(f"{path} does not exist")
    record = step_search.load_record(path)
    names = set(rules_file.registry(rules))
    cells = set(rules_file.cells(rules))
    for k, step in enumerate(record["steps"], 1):
        unknown = [name for name in step["named"] if name not in names]
        if unknown:
            raise ValueError(f"{path} step {k} names {unknown}, not in rules.json")
        off = sorted(claim_marks(step["claim"])[0] - cells)
        if off:
            raise ValueError(f"{path} step {k} claims {off}, off the board")
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(prog="solve-deductions", description=__doc__)
    parser.add_argument("directory", type=Path, help="a solve-guide output directory")
    args = parser.parse_args(argv)
    try:
        rules = rules_file.load(args.directory / "rules.json")
        record = _record(args.directory / "steps.json", rules)
        text = lines(rules, record)
    except ValueError as e:
        print(f"solve-deductions: {e}", file=sys.stderr)
        return 2
    print("\n".join(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
