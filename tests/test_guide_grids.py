"""The grid requests a guide needs (spec #158): `solve-guide --guide --grids`
writes `grids.json`, one request per grid in page order, each a content-hash
`id` and the SudokuPad `actions` that draw it. The board is the made-up 4x4
`TOY`; the step record is `SIX`.

Blind to: SudokuPad itself. Nothing here renders an action, so whether
`sl:`, `vl:`, `cd:` and `co:` draw what they are meant to is sudokupad-render's
suite and a run by hand.
"""

import base64
import json

from guide_helpers import (
    SIX,
    TOY,
    fill_entry,
    guide_file,
    key_entry,
    make_record,
    make_step,
    png,
)
from test_guide_file_end_to_end import BOARD

from sudoku_kit import guide_file as guide_file_module
from sudoku_kit import guide_grids, step_search
from sudoku_kit.solve_guide import main

RULES = TOY | {"solution": [[1, 2, 3, 4], [3, 4, 1, 2], [4, 3, 2, 1], [2, 1, 4, 3]]}
RECORD = make_record(*SIX)


def _grid(request):
    """{cell name: {"vl": digit, "cd" / "pm": [digits], "co": colour}} of a request's
    actions, each action applying to the cell selected before it."""
    cells, here = {}, None
    for action in request["actions"]:
        kind, _, arg = action.partition(":")
        if kind == "sl":
            here = cells.setdefault(arg, {})
        elif kind == "vl":
            here["vl"] = int(arg)
        elif kind in ("cd", "pm"):
            here.setdefault(kind, []).append(int(arg))
        elif kind == "co":
            here["co"] = arg
        else:
            assert kind == "ds", action
    return cells


def _guide(*entries):
    return guide_file(*entries)


def _two_ideas(**first):
    """Fill 1, an idea explaining steps 2 and 3 with routine step 4 after its
    move, an idea on step 5, and a fill for step 6."""
    return _guide(
        fill_entry(1, 1),
        key_entry(2, 4, explains=[2, 3], **first),
        key_entry(5, 5),
        fill_entry(6, 6),
    )


def _requests(guide, record=RECORD, rules=RULES):
    return guide_grids.requests(rules, record, guide)


def test_one_request_per_grid_in_page_order():
    requests = _requests(_two_ideas())

    # the starting grid, each idea's before and after
    assert len(requests) == 5
    assert requests[0]["actions"] == []
    assert all(set(r) == {"id", "actions", "cosmetics"} for r in requests)


def test_a_before_grid_shades_the_cells_the_move_uses_and_marks_only_them():
    before = _grid(_requests(_two_ideas())[1])

    # white-a's cells, row 2 and column 3 are used; the idea changes r1c1 and r2c3
    used = {"r1c1", "r1c2", "r2c1", "r2c2", "r2c3", "r2c4"}
    used |= {"r1c3", "r3c3", "r4c3"}
    assert {c for c, v in before.items() if v.get("co") == "q"} == used
    assert all(v.get("co") in (None, "q") for v in before.values())
    assert {c for c, v in before.items() if "cd" in v} == used
    # step 1 left r1c3 with 1, 2, 3
    assert before["r1c3"]["cd"] == [1, 2, 3]


def test_an_after_grid_shades_the_cells_the_move_changed():
    after = _grid(_requests(_two_ideas())[2])

    assert {c for c, v in after.items() if v.get("co") == "8"} == {"r1c1", "r2c3"}
    assert after["r1c1"]["cd"] == [1, 2, 3]
    assert after["r2c3"]["cd"] == [1, 2]
    assert "q" not in {v.get("co") for v in after.values()}


def test_a_placed_digit_is_a_value_and_a_given_is_not_drawn():
    solved = make_record(make_step(["white-a"], (0, 0), [1]))
    rules = RULES | {"givens": [{"cell": [0, 1], "digit": 2}]}
    before, after = _requests(_guide(key_entry(1, 1)), solved, rules)[1:]

    assert _grid(before)["r1c1"] == {"cd": [1, 2, 3, 4], "co": "q"}
    assert _grid(after)["r1c1"] == {"vl": 1, "co": "8"}
    assert _grid(before)["r1c2"] == {"co": "q"}
    assert "r1c2" not in _grid(after)


def test_a_routine_steps_removal_is_in_the_next_before_grid_not_the_after_grid():
    # step 2 is routine: it takes 4 off r1c2, which white-a (step 1) uses and
    # row 1 (step 3) uses
    record = make_record(
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["row 1"], (0, 1), [1, 2, 3]),
        make_step(["row 1"], (0, 2), [1, 2, 3]),
    )
    guide = _guide(key_entry(1, 2, explains=[1]), key_entry(3, 3))

    before_first, after_first, before_second, _ = (
        _grid(r) for r in _requests(guide, record)[1:]
    )

    assert before_first["r1c2"]["cd"] == [1, 2, 3, 4]
    assert after_first["r1c2"]["cd"] == [1, 2, 3, 4]
    assert before_second["r1c2"]["cd"] == [1, 2, 3]


def test_early_removals_carry_into_every_later_grid():
    plain = _requests(_two_ideas())
    early = _requests(
        _guide(
            fill_entry(1, 1),
            key_entry(
                2,
                4,
                explains=[2, 3],
                early_removals=[{"cell": "r3c4", "digits": [4]}],
            ),
            key_entry(5, 5),
            fill_entry(6, 6),
        )
    )

    # the idea's before grid shows the cell it will change, unshaded; its after
    # grid shades it
    assert _grid(early[1])["r3c4"] == {"cd": [1, 2, 3, 4]}
    assert "r3c4" not in _grid(plain[1])
    after = _grid(early[2])
    assert after["r3c4"] == {"cd": [1, 2, 3], "co": "8"}
    # the later idea uses r3c4 and starts without the 4
    assert _grid(plain[3])["r3c4"]["cd"] == [1, 2, 3, 4]
    assert _grid(early[3])["r3c4"]["cd"] == [1, 2, 3]
    assert _grid(early[4])["r3c4"]["cd"] == [1, 2, 3]


def test_the_stuck_point_ends_the_grids_without_the_early_removals():
    state = step_search.State(RULES)
    for step in SIX:
        state.apply(step_search.claim_from_json(step["claim"]))
    record = RECORD | {"stuck": state.snapshot()}
    guide = _guide(
        fill_entry(1, 1),
        key_entry(
            2,
            4,
            explains=[2, 3],
            early_removals=[{"cell": "r1c4", "digits": [1]}],
        ),
        key_entry(5, 5),
        fill_entry(6, 6),
    )

    requests = _requests(guide, record)
    stuck = _grid(requests[-1])

    assert len(requests) == 6
    assert stuck["r1c4"]["cd"] == [2, 3, 4]
    assert stuck["r2c1"]["cd"] == [1, 2, 3, 4]
    assert all("co" not in v for v in stuck.values())


def test_the_same_state_gives_the_same_id():
    one = _requests(_two_ideas())
    again = _requests(_two_ideas())
    # step 4 in the idea's run or in a fill after it: the same state before
    # the next idea
    split = _requests(
        _guide(
            fill_entry(1, 1),
            key_entry(2, 3, explains=[2, 3]),
            fill_entry(4, 4),
            key_entry(5, 5),
            fill_entry(6, 6),
        )
    )

    assert [r["id"] for r in one] == [r["id"] for r in again]
    assert one[3]["id"] == split[3]["id"]
    assert len({r["id"] for r in one}) == len(one)
    assert one[1]["id"] != one[2]["id"]


def test_actions_come_in_a_fixed_order():
    record = make_record(make_step(["white-a"], (0, 0), [1, 2]))

    before, after = _requests(_guide(key_entry(1, 1)), record)[1:]

    assert before["actions"] == [
        *["sl:r1c1", "cd:1", "cd:2", "cd:3", "cd:4", "co:q", "ds"],
        *["sl:r1c2", "cd:1", "cd:2", "cd:3", "cd:4", "co:q", "ds"],
    ]
    assert after["actions"] == [
        *["sl:r1c1", "cd:1", "cd:2", "co:8", "ds"],
        *["sl:r1c2", "cd:1", "cd:2", "cd:3", "cd:4", "ds"],
    ]


def test_the_guide_file_is_checked_before_a_request_is_written():
    try:
        _requests(_guide(fill_entry(1, 5)))
    except ValueError as e:
        assert "skips step 6" in str(e)
    else:
        raise AssertionError("a guide that skips a step was drawn")


def _command(tmp_path, *extra):
    board = tmp_path / "board.json"
    board.write_text(json.dumps(BOARD))
    return main([str(board), str(tmp_path / "out"), *extra])


def _whole_run_guide(tmp_path):
    assert _command(tmp_path) == 0
    record = json.loads((tmp_path / "out" / "steps.json").read_text())
    guide = tmp_path / "guide.json"
    guide.write_text(json.dumps(_guide(key_entry(1, len(record["steps"])))))
    return record, guide


def test_the_command_writes_grids_json(tmp_path):
    record, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"

    assert _command(tmp_path, "--guide", str(guide), "--grids", str(grids)) == 6

    written = json.loads((grids / "grids.json").read_text())
    checked = guide_file_module.check(BOARD, record, json.loads(guide.read_text()))
    assert written == guide_grids.requests(BOARD, record, checked)
    assert len(written) == 3


def test_grids_without_a_guide_is_refused_and_a_refused_guide_removes_grids_json(
    tmp_path, capsys
):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    assert _command(tmp_path, "--guide", str(guide), "--grids", str(grids)) == 6
    capsys.readouterr()

    assert _command(tmp_path, "--grids", str(grids)) == 2
    assert "--grids" in capsys.readouterr().err
    assert (grids / "grids.json").exists()

    guide.write_text(json.dumps({"version": 2, "entries": []}))
    assert _command(tmp_path, "--guide", str(guide), "--grids", str(grids)) == 2
    assert not (grids / "grids.json").exists()


def _requests_written(grids):
    return json.loads((grids / "grids.json").read_text())


def test_a_guide_without_grids_is_refused(tmp_path, capsys):
    _, guide = _whole_run_guide(tmp_path)

    assert _command(tmp_path, "--guide", str(guide)) == 2
    assert "--guide and --grids go together" in capsys.readouterr().err
    assert not (tmp_path / "out" / "guide.html").exists()


def test_missing_images_exit_6_listing_exactly_the_missing_ids(tmp_path, capsys):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    ids = [r["id"] for r in _requests_written(grids)]
    (grids / f"{ids[0]}.png").write_bytes(png(1))
    capsys.readouterr()

    assert _command(tmp_path, *flags) == 6

    listed = capsys.readouterr().out.split("missing grid images:")[1].split()
    assert listed == ids[1:]
    assert not (tmp_path / "out" / "guide.html").exists()


def test_an_earlier_page_is_removed_while_an_image_is_missing(tmp_path):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    for k, request in enumerate(_requests_written(grids)):
        (grids / f"{request['id']}.png").write_bytes(png(k))
    assert _command(tmp_path, *flags) == 0
    assert (tmp_path / "out" / "guide.html").exists()

    (grids / f"{_requests_written(grids)[0]['id']}.png").unlink()

    assert _command(tmp_path, *flags) == 6
    assert not (tmp_path / "out" / "guide.html").exists()


def test_with_every_image_present_the_page_embeds_each_once(tmp_path):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    pictures = {}
    for k, request in enumerate(_requests_written(grids)):
        pictures[request["id"]] = png(k * 40)
        (grids / f"{request['id']}.png").write_bytes(pictures[request["id"]])

    assert _command(tmp_path, *flags) == 0

    page = (tmp_path / "out" / "guide.html").read_text()
    for data in pictures.values():
        assert page.count(base64.b64encode(data).decode()) == 1
    assert page.count("data:image/png;base64,") == len(pictures)
