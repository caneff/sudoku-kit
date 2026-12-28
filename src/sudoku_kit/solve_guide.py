"""The solve-guide command line:

    python -m sudoku_kit.solve_guide <input> <output directory>

`<input>` is a SudokuPad link, short id, encoded string or link file, or a
`.json` file holding the puzzle JSON `sudokupad_codec.read_puzzle` returns
(each imported by `sudokupad_import`), or a `.json` rules file. A `.json`
holding `cells` is puzzle JSON; one holding `size` is a rules file. Writes
`rules.json` and `checks.json` (`rules_file.check`) into the output
directory. When the checks pass it runs the step search (`step_search`),
saving `steps.json`, the step record, after every step. A `steps.json`
already there is resumed from once every step in it proves again on this
rules file; one that does not (left by another puzzle, or by this one before
a clue changed) is refused. `--hint` gives a claim, as the step record
writes one, and `--named` each constraint it uses (at least one), by its
rules-file name or as `solve-deductions` prints it (box 5, a corner dot's
words for both its clues): the hint is proved from those alone and appended before the search goes on; a hint
not proved is reported (a refuted one with its witness) and nothing is
searched.

Writes `render.html` as soon as the checks have run: the plain render
(givens and clues, no step) beside the original image when `--image` names
one, for the import comparison. After the search, whether it solved, stopped
or got stuck, it writes `grids.json` and `guide.html` (`guide_html`) from the
guide file `--guide` names (`docs/guide-file.md`); `--guide` and `--grids
<dir>` go together, and either alone is refused (exit 2). `<dir>/grids.json`
holds one request, the base image: the puzzle with no actions and no
cosmetics (`guide_grids`). SudokuPad draws it, and the page is written only
once `<dir>/<id>.png`, `<dir>/<id>.viewbox` and `<dir>/board.json` exist, the
last two as `render_grids.py` writes them beside the PNG (`guide_overlay`). The
page holds that image once, as a data URI, and draws each key idea's before and
after side by side, and the rest of the grids, as SVG marks over it, with the
fill between them as the guide file words it and the original image once at
the top. While the PNG, the `.viewbox` or `board.json` is missing no page is
written and the command exits 6 listing the id of the base image, so the skill
renders it and runs it again. The `/solve-guide` skill writes the guide file, so without `--guide`
the command still checks and searches but writes no guide, and says so. A
`guide.html` or `grids.json` an earlier run left is removed as soon as this
run writes anything, or when it refuses the guide file, so the directory never
holds a guide drawn from another step record or guide file. An
`--image` path that exists is written into the HTML relative to the output
directory; a URL, or a path not found, is written as given.

Exit codes:

- 0: the search reached the solution or stopped at `--max-steps`.
- 1: a check failed: the puzzle is not unique, or the stored solution breaks
  a clue.
- 2: the input, the step record already there, a hint or the guide file
  cannot be read, imported or used, including SudokuPad's loader failing (no
  node, or no recording of its app), or the guide file's shape is wrong
  whatever the record holds (`guide_file.parse`), or `--guide` and `--grids`
  are not given together (refused before anything is read). Nothing is
  written. A guide file that is well formed but does not cover the step
  record, or whose supposition or early removals do not fit it, is refused
  after the search: every file but `guide.html` and `grids.json` is written.
  So is a `.viewbox` or `board.json` beside the base image that is present but
  does not read (`guide_overlay.load_board`): every file but `guide.html` is
  written.
- 3: the search is stuck: no claim proved and no proof timed out.
- 4: a hint was refuted or is not provable from the named constraints (a
  timed-out proof is not included: it is 5).
- 5: a time limit stopped it before a verdict: a hint's proof hit
  `--proof-limit` (raise it), the uniqueness check timed out
  (`checks.json` says so; nothing is searched), the stored-solution check or
  proving the step record again timed out (nothing is written), or the search
  found no step but some proof timed out (`steps.json` holds the stuck point
  and the timeouts; a higher `--proof-limit` may go on), or checking a
  supposition's chain by propagation hit `--proof-limit` (no `guide.html`).
- 6: the guide is not built: the base image's `<dir>/<id>.png` is missing, or
  is not a whole PNG (empty or cut short), or its `<dir>/<id>.viewbox` or
  `<dir>/board.json` is missing.
  The id prints on a line after `missing grid images:`, and `grids.json` holds
  its request. Every other file is written, and the
  code outranks 3 when the search is also stuck.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from sudoku_kit import (
    guide_file,
    guide_grids,
    guide_html,
    guide_overlay,
    guide_words,
    rules_file,
    step_search,
    sudokupad_codec,
    sudokupad_import,
)


def _read(source):
    if source.endswith(".json"):
        data = rules_file.read_json(source)
        if isinstance(data, dict) and "cells" in data:
            return sudokupad_import.rules_file(data)
        if isinstance(data, dict) and "size" in data:
            return rules_file.load(source)
        raise ValueError(
            f"{source} is neither SudokuPad puzzle JSON (no cells) nor a rules "
            "file (no size)"
        )
    if source.endswith((".txt", ".scl")):
        try:  # a link file: its own read failing is the input's fault, exit 2
            Path(source).read_text()
        except (OSError, UnicodeDecodeError) as e:
            raise ValueError(f"cannot read {source}: {e}") from e
    try:
        puzzle = sudokupad_codec.read_puzzle(source)
    except RuntimeError as e:
        raise ValueError(f"SudokuPad's loader failed on {source[:60]!r}: {e}") from e
    return sudokupad_import.rules_file(puzzle)


def _image_src(image, output):
    """`image` as the HTML in `output` reaches it."""
    if image is None or "://" in image or not Path(image).exists():
        return image
    return os.path.relpath(Path(image).resolve(), output.resolve())


def _write(path, data):
    path.write_text(json.dumps(data, indent=1) + "\n")


def _parser():
    parser = argparse.ArgumentParser(prog="solve-guide", description=__doc__)
    parser.add_argument("input", help="SudokuPad link or file, or a rules .json")
    parser.add_argument("output", type=Path, help="directory to write into")
    parser.add_argument(
        "--time-limit", type=float, default=60.0, help="seconds per check solve"
    )
    parser.add_argument(
        "--proof-limit", type=float, default=60.0, help="seconds per search proof"
    )
    parser.add_argument("--max-steps", type=int, help="stop after this many new steps")
    parser.add_argument("--hint", help="a claim as JSON, proved before the search")
    parser.add_argument(
        "--named",
        action="append",
        default=[],
        help="a constraint the hint uses; repeat for each",
    )
    parser.add_argument(
        "--image", help="the original puzzle image, shown at the top of the guide"
    )
    parser.add_argument(
        "--guide", help="the guide file to draw, as the /solve-guide skill writes it"
    )
    parser.add_argument(
        "--grids",
        type=Path,
        help="a directory to write grids.json into: the base image request",
    )
    return parser


def _page_path(args):
    return args.output / "guide.html"


def _grids_path(args):
    return args.grids / "grids.json"


def _drawn(args):
    """The files a guide is drawn into: guide.html, and grids.json when
    `--grids` names a directory."""
    grids = [] if args.grids is None else [_grids_path(args)]
    return [_page_path(args), *grids]


def _check(args):
    """Read every input and run the checks, writing nothing: (rules, hint,
    named, guide, search, checks). Raises ValueError on an input that
    cannot be used, TimeoutError when a time limit stops it."""
    if (args.grids is None) != (args.guide is None):
        raise ValueError("--guide and --grids go together: give both or neither")
    rules = _read(args.input)
    hint = _hint(args)
    named = guide_words.constraint_names(rules, args.named)
    guide = None if args.guide is None else _guide(args.guide, rules, _drawn(args))
    path = args.output / "steps.json"
    record = step_search.load_record(path)
    search = step_search.Search(rules, record, path, args.proof_limit)
    if hint is not None:
        search.check_hint(hint, named)
    checks = rules_file.check(rules, args.time_limit)
    return rules, hint, named, guide, search, checks


def _report_checks(args, rules, checks, image):
    """Write rules.json, checks.json and render.html and print the checks: the
    exit code they end the run with, or None to go on."""
    args.output.mkdir(parents=True, exist_ok=True)
    for old in _drawn(args):
        old.unlink(missing_ok=True)
    _write(args.output / "rules.json", rules)
    _write(args.output / "checks.json", checks)
    (args.output / "render.html").write_text(guide_html.plain_page(rules, image))
    unique, fits = checks["unique"], checks["solution_fits"]
    print(f"unique: {unique['status']}")
    if fits["passed"] is None:
        print("solution fits: no stored solution")
    else:
        print(f"solution fits: {'yes' if fits['passed'] else 'no'}")
        for name in fits["failing"]:
            print(f"  the stored solution breaks {name}")
    if unique["status"] == "timeout":
        print(f"the uniqueness check hit --time-limit {args.time_limit}s: no verdict")
        return 5
    if not rules_file.passed(checks):
        return 1
    return None


def _prove_hint(search, hint, named):
    """Prove `hint` from `named` and append it: the exit code when it is not
    proved, else None."""
    result = search.hint(hint, named)
    if result.status == "proved":
        return None
    print(f"hint: {result.status}")
    if result.witness:
        print(f"witness: {rules_file.witness_words(result.witness)}")
    return 5 if result.status == "timeout" else 4


def _search(args, search):
    """Run the step search and print how it ended: its exit code."""
    outcome = search.run(args.max_steps)
    record = search.record
    steps = record["steps"]
    hard = sum(step["hard"] for step in steps)
    print(f"search: {outcome} after {len(steps)} steps ({hard} hard)")
    if outcome == "timeout":
        print(
            f"{record['stuck']['timeouts']} proofs hit --proof-limit "
            f"{args.proof_limit}s: no verdict on whether a step exists"
        )
    return {"stuck": 3, "timeout": 5}.get(outcome, 0)


def _draw_guide(args, rules, record, guide, image):
    """Write grids.json and guide.html: the exit code when the guide is not
    built, else None."""
    try:
        grids = guide_grids.grids(rules, record, guide, args.proof_limit)
    except ValueError as e:
        print(f"solve-guide: guide file {args.guide}: {e}", file=sys.stderr)
        return 2
    except TimeoutError as e:
        print(f"solve-guide: guide file {args.guide}: {e}", file=sys.stderr)
        return 5
    base_request = guide_grids.base_request(rules)
    base_id = base_request["id"]
    args.grids.mkdir(parents=True, exist_ok=True)
    _write(_grids_path(args), [base_request])
    # the base image is three files: the PNG, and the two render_grids.py
    # writes beside it
    names = (f"{base_id}.png", f"{base_id}.viewbox", "board.json")
    files = [args.grids / name for name in names]
    base = files[0].read_bytes() if all(f.is_file() for f in files) else b""
    if not guide_grids.is_whole_png(base):
        print(f"missing grid images:\n  {base_id}")
        return 6
    try:
        board = guide_overlay.load_board(args.grids, base_id)
    except ValueError as e:
        print(f"solve-guide: {e}", file=sys.stderr)
        return 2
    _page_path(args).write_text(
        guide_html.guide_page(rules, record, grids, base, board, image)
    )
    return None


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        rules, hint, named, guide, search, checks = _check(args)
    except ValueError as e:
        print(f"solve-guide: {e}", file=sys.stderr)
        return 2
    except TimeoutError as e:
        print(f"solve-guide: {e}", file=sys.stderr)
        return 5
    image = _image_src(args.image, args.output)
    code = _report_checks(args, rules, checks, image)
    if code is None and hint is not None:
        code = _prove_hint(search, hint, named)
    if code is not None:
        return code
    code = _search(args, search)
    if guide is None:
        print(
            "solve-guide: no guide.html written: give --guide <file>, the guide "
            "file the /solve-guide skill writes (docs/guide-file.md)",
            file=sys.stderr,
        )
        return code
    return _draw_guide(args, rules, search.record, guide, image) or code


def _guide(path, rules, stale):
    """The guide file at `path` as JSON parses it, refused before the search
    when it cannot be read or its shape is wrong whatever the step record
    holds; a refusal removes the files of `stale`, the guide.html and
    grids.json an earlier run drew."""
    try:
        guide = rules_file.read_json(path)
        guide_file.parse(rules, guide)
    except ValueError as e:
        for old in stale:
            old.unlink(missing_ok=True)
        raise ValueError(f"guide file {path}: {e}") from e
    return guide


def _hint(args):
    """The hint's claim, or None when there is none."""
    if args.hint is None:
        if args.named:
            raise ValueError("--named is given with no --hint")
        return None
    return step_search.claim_from_json(_hint_json(args.hint))


def _hint_json(text):
    try:
        return json.loads(text)
    except ValueError as e:
        raise ValueError(f"hint {text[:60]!r} is not JSON: {e}") from e


if __name__ == "__main__":
    sys.exit(main())
