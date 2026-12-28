"""A guide whose grids SudokuPad draws, as before and after per key idea, end
to end at the command line.

One invented board, its step record from the search, and a guide file with a
fill, a key idea with an unexplained step after its move, an early removal, every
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

from guide_helpers import (
    BOARD,
    drawings,
    grid_cells,
    guide_for,
    png,
    write_base,
)

from sudoku_kit.solve_guide import main


def _guide(record):
    guide = guide_for(record)
    idea = guide["entries"][1]
    # the black dot r3c1-r4c1 is step 9; step 10 (r3c2 is 1) is unexplained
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

    # first run: SudokuPad is asked for one render, the page waits for it
    capsys.readouterr()
    assert main([*argv, "--grids", str(grids)]) == 6
    sent = json.loads((grids / "grids.json").read_text())
    ids = [r["id"] for r in sent]
    missing = capsys.readouterr().out.split("missing grid images:")[1].split()
    assert missing == ids and len(ids) == 1
    assert (sent[0]["actions"], sent[0]["cosmetics"]) == (
        [],
        {"lines": [], "overlays": []},
    )
    assert not (out / "guide.html").exists()
    # the six grids the page draws over it
    drawn = drawings(BOARD, record, _guide(record))
    start, before1, after1, suppose, before2, _ = map(grid_cells, drawn)

    assert start == {}

    # before shades the cells the move uses q, after the cells it changed 8
    assert before1["r4c1"] == {"digit": 4, "colours": ["q"]}
    assert after1["r3c1"]["digit"] == 2
    assert "8" in after1["r2c2"]["colours"]
    assert not any("q" in c.get("colours", []) for c in after1.values())
    assert not any("8" in c.get("colours", []) for c in before1.values())
    # a highlight colours its cell
    assert "5" in before1["r3c1"]["colours"]

    # the unexplained step after the move is out of after(1), in before(2)
    assert "r3c2" not in after1
    assert before2["r3c2"]["digit"] == 1

    # the early removal shows in after(1) and carries into before(2)
    assert 1 in before1["r2c2"]["marks"] and 1 not in after1["r2c2"]["marks"]
    assert before2["r2c2"]["marks"] == [2, 3, 4]

    # the supposition: assumed digit coloured 7, clash cell 2, no candidates
    assert suppose == {
        "r3c1": {"digit": 1, "colours": ["7"]},
        "r4c1": {"colours": ["2"]},
    }

    # marks are cosmetics in SudokuPad's puzzle fields, on the idea's grids
    cosmetics = drawn[1]["cosmetics"]
    assert cosmetics == drawn[2]["cosmetics"]
    (arrow,) = cosmetics["lines"]
    assert arrow["wayPoints"] == [[0.5, 0.5], [1.5, 1.5]] and arrow["headLength"]
    circle, label = cosmetics["overlays"]
    assert circle["center"] == [0.5, 1.5] and circle["borderColor"]
    assert label["text"] == "pair" and label["center"][0] < 0.5
    assert drawn[4]["cosmetics"] == {"lines": [], "overlays": []}

    # the same puzzle gives the same id
    assert main([*argv, "--grids", str(grids)]) == 6
    assert json.loads((grids / "grids.json").read_text()) == sent

    # the base image, its viewBox and board.json present: one image, six grids
    write_base(grids, sent[0], shade=40)
    assert main([*argv, "--grids", str(grids)]) == 0
    page = (out / "guide.html").read_text()
    assert page.count(base64.b64encode(png(40)).decode()) == 1
    assert page.count("data:image/png;base64,") == 1
    assert page.count('<svg class="board"') == 6
    assert page.count("<img") == 0

    # the base image gone again: no page, the code names its id
    (grids / f"{ids[0]}.png").unlink()
    capsys.readouterr()
    assert main([*argv, "--grids", str(grids)]) == 6
    assert capsys.readouterr().out.split()[-1] == ids[0]
    assert not (out / "guide.html").exists()


def test_a_key_idea_opening_with_unexplained_steps_is_refused(tmp_path, capsys):
    board, out = tmp_path / "board.json", tmp_path / "out"
    board.write_text(json.dumps(BOARD))
    assert main([str(board), str(out)]) == 0
    guide = guide_for(json.loads((out / "steps.json").read_text()))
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
