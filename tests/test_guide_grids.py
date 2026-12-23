"""The grids a guide needs (specs #158 and #204): every grid in page order is a
content-hash `id` and the SudokuPad `actions` that draw it, and `solve-guide
--guide --grids` writes `grids.json` with just the base image, the puzzle with
no marks. The board is the made-up 4x4 `TOY`; the step record is `SIX`.

Blind to: SudokuPad itself. Nothing here renders an action, so whether
`sl:`, `vl:`, `cd:` and `co:` draw what they are meant to is sudokupad-render's
suite and a run by hand.
"""

import base64
import json

import pytest
from guide_helpers import (
    BOARD,
    RECORD,
    RULES,
    SIX,
    TOY,
    build_page,
    drawings,
    fill_entry,
    grid_cells,
    guide_file,
    key_entry,
    make_record,
    make_step,
    png,
    toy_requests,
    two_ideas,
    write_base,
)

from sudoku_kit import guide_file as guide_file_module
from sudoku_kit import guide_grids, step_search
from sudoku_kit.solve_guide import main


def test_one_request_per_grid_in_page_order():
    requests = toy_requests(two_ideas())

    # the starting grid, each idea's before and after
    assert len(requests) == 5
    assert requests[0]["actions"] == []
    assert all(set(r) == {"id", "actions", "cosmetics"} for r in requests)


def test_a_before_grid_shades_the_cells_the_move_uses_and_marks_only_them():
    before = grid_cells(toy_requests(two_ideas())[1])

    # white-a's cells, row 2 and column 3 are used; the idea changes r1c1 and r2c3
    used = {"r1c1", "r1c2", "r2c1", "r2c2", "r2c3", "r2c4"}
    used |= {"r1c3", "r3c3", "r4c3"}
    assert {c for c, v in before.items() if v.get("co") == "q"} == used
    assert all(v.get("co") in (None, "q") for v in before.values())
    assert {c for c, v in before.items() if "cd" in v} == used
    # step 1 left r1c3 with 1, 2, 3
    assert before["r1c3"]["cd"] == [1, 2, 3]


def test_an_after_grid_shades_the_cells_the_move_changed():
    after = grid_cells(toy_requests(two_ideas())[2])

    assert {c for c, v in after.items() if v.get("co") == "8"} == {"r1c1", "r2c3"}
    assert after["r1c1"]["cd"] == [1, 2, 3]
    assert after["r2c3"]["cd"] == [1, 2]
    assert "q" not in {v.get("co") for v in after.values()}


def test_a_placed_digit_is_a_value_and_a_given_is_not_drawn():
    solved = make_record(make_step(["white-a"], (0, 0), [1]))
    rules = RULES | {"givens": [{"cell": [0, 1], "digit": 2}]}
    before, after = toy_requests(guide_file(key_entry(1, 1)), solved, rules)[1:]

    assert grid_cells(before)["r1c1"] == {"cd": [1, 2, 3, 4], "co": "q"}
    assert grid_cells(after)["r1c1"] == {"vl": 1, "co": "8"}
    assert grid_cells(before)["r1c2"] == {"co": "q"}
    assert "r1c2" not in grid_cells(after)


def test_an_unexplained_steps_removal_is_in_the_next_before_grid_not_the_after_grid():
    # step 2 is unexplained: it takes 4 off r1c2, which white-a (step 1) uses and
    # row 1 (step 3) uses
    record = make_record(
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["row 1"], (0, 1), [1, 2, 3]),
        make_step(["row 1"], (0, 2), [1, 2, 3]),
    )
    guide = guide_file(key_entry(1, 2, explains=[1]), key_entry(3, 3))

    before_first, after_first, before_second, _ = (
        grid_cells(r) for r in toy_requests(guide, record)[1:]
    )

    assert before_first["r1c2"]["cd"] == [1, 2, 3, 4]
    assert after_first["r1c2"]["cd"] == [1, 2, 3, 4]
    assert before_second["r1c2"]["cd"] == [1, 2, 3]


def test_a_claimed_cell_narrowed_by_a_routine_step_in_the_run_draws_as_the_record_leaves_it():
    # step 2 (routine, inside the run) takes 4 off r1c1; step 3 (explained)
    # places 1 there. The after grid shows the 1 alone, not the pair 1, 4.
    record = make_record(
        make_step(["white-a"], (0, 1), [1, 2, 3]),
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["white-a"], (0, 0), [1]),
    )
    guide = guide_file(key_entry(1, 3, explains=[1, 3]))

    before, after = (grid_cells(r) for r in toy_requests(guide, record)[1:])

    assert before["r1c1"]["cd"] == [1, 2, 3, 4]
    assert after["r1c1"] == {"vl": 1, "co": "8"}


def test_a_claimed_cell_has_the_ideas_early_removals_taken_off():
    record = make_record(make_step(["white-a"], (0, 0), [1, 2, 3]))
    guide = guide_file(
        key_entry(1, 1, early_removals=[{"cell": "r1c1", "digits": [3]}])
    )

    after = grid_cells(toy_requests(guide, record)[2])

    assert after["r1c1"]["cd"] == [1, 2]


def test_a_cell_no_explained_step_claims_keeps_the_routine_steps_out_of_the_after_grid():
    record = make_record(
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["white-a"], (0, 1), [1, 2, 3]),
        make_step(["white-a"], (0, 0), [1]),
    )
    guide = guide_file(key_entry(1, 3, explains=[1, 3]))

    after = grid_cells(toy_requests(guide, record)[2])

    assert after["r1c2"]["cd"] == [1, 2, 3, 4]


def test_early_removals_carry_into_every_later_grid():
    plain = toy_requests(two_ideas())
    early = toy_requests(
        guide_file(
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
    assert grid_cells(early[1])["r3c4"] == {"cd": [1, 2, 3, 4]}
    assert "r3c4" not in grid_cells(plain[1])
    after = grid_cells(early[2])
    assert after["r3c4"] == {"cd": [1, 2, 3], "co": "8"}
    # the later idea uses r3c4 and starts without the 4
    assert grid_cells(plain[3])["r3c4"]["cd"] == [1, 2, 3, 4]
    assert grid_cells(early[3])["r3c4"]["cd"] == [1, 2, 3]
    assert grid_cells(early[4])["r3c4"]["cd"] == [1, 2, 3]


def test_the_stuck_point_ends_the_grids_without_the_early_removals():
    state = step_search.State(RULES)
    for step in SIX:
        state.apply(step_search.claim_from_json(step["claim"]))
    record = RECORD | {"stuck": state.snapshot()}
    guide = guide_file(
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

    requests = toy_requests(guide, record)
    stuck = grid_cells(requests[-1])

    assert len(requests) == 6
    assert stuck["r1c4"]["cd"] == [2, 3, 4]
    # r2c1 still holds every digit: blank, as the old stuck grid drew it
    assert "r2c1" not in stuck
    assert all("co" not in v for v in stuck.values())


def test_the_same_state_gives_the_same_id():
    one = toy_requests(two_ideas())
    again = toy_requests(two_ideas())
    # step 4 in the idea's run or in a fill after it: the same state before
    # the next idea
    split = toy_requests(
        guide_file(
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

    before, after = toy_requests(guide_file(key_entry(1, 1)), record)[1:]

    assert before["actions"] == [
        *["sl:r1c1", "cd:1", "cd:2", "cd:3", "cd:4", "co:q", "ds"],
        *["sl:r1c2", "cd:1", "cd:2", "cd:3", "cd:4", "co:q", "ds"],
    ]
    assert after["actions"] == [
        *["sl:r1c1", "cd:1", "cd:2", "co:8", "ds"],
        *["sl:r1c2", "cd:1", "cd:2", "cd:3", "cd:4", "ds"],
    ]


def test_the_guide_file_is_checked_before_a_request_is_written():
    with pytest.raises(ValueError, match="skips step 6"):
        toy_requests(guide_file(fill_entry(1, 5)))


def _command(tmp_path, *extra):
    board = tmp_path / "board.json"
    board.write_text(json.dumps(BOARD))
    return main([str(board), str(tmp_path / "out"), *extra])


def _whole_run_guide(tmp_path):
    assert _command(tmp_path) == 0
    record = json.loads((tmp_path / "out" / "steps.json").read_text())
    guide = tmp_path / "guide.json"
    guide.write_text(json.dumps(guide_file(key_entry(1, len(record["steps"])))))
    return record, guide


def test_the_command_asks_for_one_render_the_puzzle_with_no_marks(tmp_path):
    record, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"

    assert _command(tmp_path, "--guide", str(guide), "--grids", str(grids)) == 6

    written = json.loads((grids / "grids.json").read_text())
    checked = guide_file_module.check(BOARD, record, json.loads(guide.read_text()))
    assert written == guide_grids.requests(BOARD, record, checked)
    assert len(guide_grids.page_order(guide_grids.grids(BOARD, record, checked))) == 3
    assert [(r["actions"], r["cosmetics"]) for r in written] == [
        ([], {"lines": [], "overlays": []})
    ]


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


def _base_id(tmp_path):
    """Run once for `grids.json`; return (guide flags, the base image's id)."""
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    (request,) = _requests_written(grids)
    return flags, request


def _listed(capsys):
    return capsys.readouterr().out.split("missing grid images:")[1].split()


def test_a_missing_png_exits_6_listing_the_base_image(tmp_path, capsys):
    flags, request = _base_id(tmp_path)
    capsys.readouterr()

    assert _command(tmp_path, *flags) == 6

    assert _listed(capsys) == [request["id"]]
    assert not (tmp_path / "out" / "guide.html").exists()


@pytest.mark.parametrize("broken", [b"", png(1)[:-12]], ids=["empty", "cut-short"])
def test_a_png_that_is_not_whole_counts_as_missing(tmp_path, capsys, broken):
    flags, request = _base_id(tmp_path)
    write_base(tmp_path / "grids", request)
    (tmp_path / "grids" / f"{request['id']}.png").write_bytes(broken)
    capsys.readouterr()

    assert _command(tmp_path, *flags) == 6

    assert _listed(capsys) == [request["id"]]
    assert not (tmp_path / "out" / "guide.html").exists()


@pytest.mark.parametrize("gone", ["{id}.viewbox", "board.json"])
def test_a_missing_viewbox_or_board_file_exits_6_like_a_missing_png(
    tmp_path, capsys, gone
):
    flags, request = _base_id(tmp_path)
    grids = tmp_path / "grids"
    write_base(grids, request)
    (grids / gone.format(id=request["id"])).unlink()
    capsys.readouterr()

    assert _command(tmp_path, *flags) == 6

    assert _listed(capsys) == [request["id"]]
    assert not (tmp_path / "out" / "guide.html").exists()


@pytest.mark.parametrize(
    ("name", "text", "complaint"),
    [
        ("{id}.viewbox", "-16 -16 608\n", "viewBox"),
        ("{id}.viewbox", "-16 -16 0 608\n", "viewBox"),
        ("{id}.viewbox", "a b c d\n", "viewBox"),
        ("board.json", "not json", "board.json"),
        ("board.json", '{"top": 0, "left": 0}', "board.json"),
        ("board.json", '{"top": 0, "left": 0, "cellSize": 0}', "board.json"),
        ("board.json", '{"top": 0.5, "left": 0, "cellSize": 50}', "board.json"),
    ],
)
def test_a_viewbox_or_board_file_that_does_not_read_exits_2_naming_it(
    tmp_path, capsys, name, text, complaint
):
    flags, request = _base_id(tmp_path)
    grids = tmp_path / "grids"
    write_base(grids, request)
    (grids / name.format(id=request["id"])).write_text(text)
    capsys.readouterr()

    assert _command(tmp_path, *flags) == 2

    assert complaint in capsys.readouterr().err
    assert not (tmp_path / "out" / "guide.html").exists()


def test_another_puzzles_grids_have_other_ids():
    other = RULES | {"givens": [{"cell": [3, 3], "digit": 3}]}
    ours = toy_requests(two_ideas())
    theirs = toy_requests(two_ideas(), rules=other)

    assert ours[0]["actions"] == theirs[0]["actions"] == []
    assert not {r["id"] for r in ours} & {r["id"] for r in theirs}


def test_an_earlier_page_is_removed_while_the_base_image_is_missing(tmp_path):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    (request,) = _requests_written(grids)
    write_base(grids, request)
    assert _command(tmp_path, *flags) == 0
    assert (tmp_path / "out" / "guide.html").exists()

    (grids / f"{request['id']}.png").unlink()

    assert _command(tmp_path, *flags) == 6
    assert not (tmp_path / "out" / "guide.html").exists()


def test_with_the_base_image_present_the_page_embeds_it_once_for_every_grid(tmp_path):
    _, guide = _whole_run_guide(tmp_path)
    grids = tmp_path / "grids"
    flags = ("--guide", str(guide), "--grids", str(grids))
    assert _command(tmp_path, *flags) == 6
    (request,) = _requests_written(grids)
    write_base(grids, request, shade=40)

    assert _command(tmp_path, *flags) == 0

    page = (tmp_path / "out" / "guide.html").read_text()
    assert page.count(base64.b64encode(png(40)).decode()) == 1
    assert page.count("data:image/png;base64,") == 1
    assert page.count('<svg class="board"') == 3  # the start, the idea's two


# two skyscrapers whose clue cells, r3c0 and r0c4, sit beside the grid (#170)
OUTSIDE_RULES = TOY | {
    "clues": [
        *TOY["clues"],
        {
            "id": "sky-row",
            "rule": "skyscraper",
            "cells": [[2, -1], [2, 0], [2, 1], [2, 2], [2, 3]],
            "values": [],
        },
        {
            "id": "sky-column",
            "rule": "skyscraper",
            "cells": [[-1, 3], [0, 3], [1, 3], [2, 3], [3, 3]],
            "values": [],
        },
    ]
}


def _outside_before_after(step):
    guide = guide_file(key_entry(1, 1, explains=[1]))
    return drawings(OUTSIDE_RULES, make_record(step), guide)[1:]


def test_an_outside_cell_that_is_solved_shows_its_digit_and_colours():
    before, after = _outside_before_after(make_step(["sky-row"], (2, -1), [1]))

    assert grid_cells(before)["r3c0"] == {"cd": [1, 2, 3, 4], "co": "q"}
    assert grid_cells(after)["r3c0"] == {"vl": 1, "co": "8"}


def test_an_outside_cell_that_is_narrowed_shows_centre_marks_above_the_grid():
    before, after = _outside_before_after(make_step(["sky-column"], (-1, 3), [3, 4]))

    assert grid_cells(after)["r0c4"] == {"cd": [3, 4], "co": "8"}
    assert grid_cells(before)["r0c4"]["co"] == "q"


def test_a_mark_supposition_or_early_removal_can_name_a_cell_left_of_or_above_the_grid():
    # column 0 is the cell left of column 1, row 0 the cell above row 1 (#180)
    entry = key_entry(
        1,
        1,
        marks=[{"type": "arrow", "from": "r3c0", "to": "r0c4"}],
        supposition={
            "assume": {"cell": "r3c0", "digit": 2},
            "forces": [{"cell": "r0c4", "digit": 3}],
            "breaks": ["r0c4"],
        },
        early_removals=[{"cell": "r0c4", "digits": [1]}],
    )

    (read,) = guide_file_module.parse(OUTSIDE_RULES, guide_file(entry))["entries"]

    assert read["marks"] == [{"type": "arrow", "from": (2, -1), "to": (-1, 3)}]
    assert read["supposition"] == {
        "assume": ((2, -1), 2),
        "forces": [((-1, 3), 3)],
        "breaks": [(-1, 3)],
    }
    assert read["early_removals"] == [((-1, 3), 1)]


def test_the_grids_and_the_page_write_an_outside_cells_name_back(monkeypatch):
    monkeypatch.setattr(guide_file_module, "_check_chain", lambda *args: None)
    record = make_record(make_step(["sky-row"], (2, -1), [1]))
    supposition = {
        "assume": {"cell": "r3c0", "digit": 2},
        "forces": [],
        "breaks": ["r0c4"],
    }
    guide = guide_file(key_entry(1, 1, supposition=supposition))

    suppose = drawings(OUTSIDE_RULES, record, guide)[3]
    page = build_page(OUTSIDE_RULES, record, guide)

    assert grid_cells(suppose) == {"r3c0": {"vl": 2, "co": "7"}, "r0c4": {"co": "2"}}
    assert "Suppose r3c0 were 2" in page


@pytest.mark.parametrize("name", ["r0c0", "r0c1", "r1c0"])
def test_a_row_or_column_0_name_on_no_cell_is_refused_as_outside_the_grid(name):
    entry = key_entry(1, 1, marks=[{"type": "circle", "cell": name}])

    with pytest.raises(ValueError, match=f"{name}, outside the grid"):
        guide_file_module.parse(OUTSIDE_RULES, guide_file(entry))
