"""Spec #158's closing check, end to end at the command line: a guide whose
grids SudokuPad draws, as before and after per key idea.

One invented board, its step record from the search, and a guide file with a
fill, a key idea with a routine step after its move, an early removal, every
mark type and a supposition, then a second key idea. The command is run the
way the /solve-guide skill runs it: once for `grids.json` and the missing ids,
then again once a made-up PNG exists for every request.

Blind to: the consumers. grid-hunts and sudokumaker-custom-constraints both
track main and each lock a commit in `uv.lock`, so a change here never runs
against their code until one of them runs
`uv lock --upgrade-package sudoku-kit`. Blind also to SudokuPad itself: the
PNGs here are made up, so whether sudokupad-render draws these requests as
the spec means is checked by one open of a real guide, by hand.
"""

import base64
import json
import re

from guide_helpers import png
from test_guide_file_end_to_end import BOARD, _guide_for

from sudoku_kit.solve_guide import main

ACTION = re.compile(r"(sl:r\d+c\d+|vl:\d|cd:\d|pm:\d|co:[0-9a-z]|ds)")


def _cells(actions):
    """{cell name: [its actions]} of one request."""
    out, cell = {}, None
    for action in actions:
        if action.startswith("sl:"):
            cell = action[3:]
            out[cell] = []
        elif action != "ds":
            out[cell].append(action)
    return out


def _guide(record):
    guide = _guide_for(record)
    idea = guide["entries"][1]
    # the black dot r3c1-r4c1 is step 9; step 10 (r3c2 is 1) is routine
    assert (idea["first"], idea["last"], idea["explains"]) == (9, 10, [9])
    idea["marks"] += [
        {"type": "arrow", "from": "r1c1", "to": "r2c2"},
        {"type": "circle", "cell": "r1c2"},
        {"type": "label", "cell": "r1c1", "text": "pair"},
    ]
    idea["supposition"]["breaks"] = ["r4c1"]
    # r2c2 solves to 4 and still holds 1 after step 9
    idea["early_removals"] = [{"cell": "r2c2", "digits": [1]}]
    return guide


def test_a_guide_is_built_from_sudokupad_grids_before_and_after(tmp_path, capsys):
    board, out, grids = tmp_path / "board.json", tmp_path / "out", tmp_path / "grids"
    board.write_text(json.dumps(BOARD))
    assert main([str(board), str(out)]) == 0
    record = json.loads((out / "steps.json").read_text())
    guide = tmp_path / "guide.json"
    guide.write_text(json.dumps(_guide(record)))
    argv = [str(board), str(out), "--guide", str(guide)]

    # --guide alone is refused
    assert main(argv) == 2

    # first run: every grid is a request, the page waits for its PNGs
    capsys.readouterr()
    assert main([*argv, "--grids", str(grids)]) == 6
    requests = json.loads((grids / "grids.json").read_text())
    ids = [r["id"] for r in requests]
    missing = capsys.readouterr().out.split("missing grid images:")[1].split()
    assert missing == list(dict.fromkeys(ids))
    assert not (out / "guide.html").exists()
    start, before1, after1, suppose, before2, after2 = (
        _cells(r["actions"]) for r in requests
    )

    # only SudokuPad actions, nothing struck, no corner marks but the order
    for r in requests:
        assert all(ACTION.fullmatch(a) for a in r["actions"])
    assert start == {}
    assert not [
        a
        for g in (before1, after1, before2, after2)
        for c in g.values()
        for a in c
        if a.startswith("pm:")
    ]

    # before shades the cells the move uses q, after the cells it changed 8
    assert before1["r4c1"] == ["vl:4", "co:q"]
    assert after1["r3c1"][0] == "vl:2"
    assert "co:8" in after1["r2c2"]
    assert "co:q" not in str(after1) and "co:8" not in str(before1)
    # a highlight colours its cell
    assert "co:5" in before1["r3c1"]

    # the routine step after the move is out of after(1), in before(2)
    assert "r3c2" not in after1
    assert before2["r3c2"][0] == "vl:1"

    # the early removal shows in after(1) and carries into before(2)
    assert "cd:1" in before1["r2c2"] and "cd:1" not in after1["r2c2"]
    assert [a for a in before2["r2c2"] if a.startswith("cd:")] == [
        "cd:2",
        "cd:3",
        "cd:4",
    ]

    # the supposition: assumed digit coloured 7, clash cell 2, no candidates
    assert suppose == {"r3c1": ["vl:1", "co:7"], "r4c1": ["co:2"]}

    # marks are cosmetics in SudokuPad's puzzle fields, on the idea's grids
    cosmetics = requests[1]["cosmetics"]
    assert cosmetics == requests[2]["cosmetics"]
    (arrow,) = cosmetics["lines"]
    assert arrow["wayPoints"] == [[0.5, 0.5], [1.5, 1.5]] and arrow["headLength"]
    circle, label = cosmetics["overlays"]
    assert circle["center"] == [0.5, 1.5] and circle["borderColor"]
    assert label["text"] == "pair" and label["center"][0] < 0.5
    assert requests[4]["cosmetics"] == {"lines": [], "overlays": []}

    # the same state gives the same ids
    assert main([*argv, "--grids", str(grids)]) == 6
    assert json.loads((grids / "grids.json").read_text()) == requests

    # every PNG present: the page embeds each, before and after side by side
    pictures = {grid_id: png(k * 40) for k, grid_id in enumerate(dict.fromkeys(ids))}
    for grid_id, data in pictures.items():
        (grids / f"{grid_id}.png").write_bytes(data)
    assert main([*argv, "--grids", str(grids)]) == 0
    page = (out / "guide.html").read_text()
    for data in pictures.values():
        assert base64.b64encode(data).decode() in page
    assert page.count("data:image/png;base64,") == len(ids)
    assert "<svg" not in page.split("</header>", 1)[-1]

    # one missing again: no page, the code names just that id
    (grids / f"{ids[3]}.png").unlink()
    capsys.readouterr()
    assert main([*argv, "--grids", str(grids)]) == 6
    assert capsys.readouterr().out.split()[-1] == ids[3]
    assert not (out / "guide.html").exists()


def test_a_key_idea_opening_with_routine_steps_is_refused(tmp_path, capsys):
    board, out = tmp_path / "board.json", tmp_path / "out"
    board.write_text(json.dumps(BOARD))
    assert main([str(board), str(out)]) == 0
    guide = _guide_for(json.loads((out / "steps.json").read_text()))
    first, second = guide["entries"][1], guide["entries"][2]
    first["last"], second["first"] = 9, 10
    second["explains"] = [11, 12]
    path = tmp_path / "guide.json"
    path.write_text(json.dumps(guide))
    capsys.readouterr()
    code = main(
        [str(board), str(out), "--guide", str(path), "--grids", str(tmp_path / "grids")]
    )
    assert code == 2
    assert "entry 3" in capsys.readouterr().err
