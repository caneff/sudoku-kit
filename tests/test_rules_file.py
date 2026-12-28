"""The rules file: its two checks, its refusals and a board with holes."""

import json

import pytest
from import_helpers import (
    DIAGONAL_DOTS,
    SKYSCRAPER,
    clue_of,
    import_changed,
    import_only,
    run_import,
)

from sudoku_kit import rules_file


def _edited_rules(tmp_path, source, edit, name):
    """`source`'s rules file after `edit(rules)`, written to `tmp_path / name`."""
    run_import(source, tmp_path / "first")
    rules = json.loads((tmp_path / "first" / "rules.json").read_text())
    edit(rules)
    path = tmp_path / name
    path.write_text(json.dumps(rules))
    return path


def test_a_rules_file_with_one_dot_flipped_fails_a_check_naming_the_clue(tmp_path):
    def flip(rules):
        clue_of(rules, "difference", [0, 2], [1, 3]).update(rule="ratio", values=[2])

    source = _edited_rules(tmp_path, DIAGONAL_DOTS, flip, "flipped.json")

    code, rules, checks = run_import(source, tmp_path / "second")

    flipped = clue_of(rules, "ratio", [0, 2], [1, 3])
    assert code == 1
    assert checks["solution_fits"] == {"passed": False, "failing": [flipped["id"]]}


def test_a_rules_file_with_no_single_solution_fails_the_uniqueness_check(tmp_path):
    source = _edited_rules(
        tmp_path,
        DIAGONAL_DOTS,
        lambda rules: rules.update(clues=[], givens=[]),
        "bare.json",
    )

    code, _, checks = run_import(source, tmp_path / "second")

    assert code == 1
    assert checks["unique"]["status"] == "not_unique"
    assert not checks["unique"]["passed"]


def test_a_wrong_outside_digit_fails_the_check_naming_the_clue(tmp_path):
    source = _edited_rules(
        tmp_path,
        SKYSCRAPER,
        lambda rules: rules["solution_outside"][0].update(digit=4),
        "wrong.json",
    )

    code, _, checks = run_import(source, tmp_path / "second")

    assert code == 1
    assert checks["solution_fits"]["failing"] == [
        "renban-r0c4-r1c5",
        "skyscraper-r0c4-r4c4",
    ]


def test_a_rules_file_with_a_solution_and_no_outside_digit_is_refused(tmp_path, capsys):
    source = _edited_rules(
        tmp_path,
        SKYSCRAPER,
        lambda rules: rules.pop("solution_outside"),
        "missing.json",
    )

    assert import_only([str(source), str(tmp_path / "second")]) == 2
    assert "solution_outside" in capsys.readouterr().err


def test_a_clue_cell_two_steps_off_the_grid_is_refused(tmp_path, capsys):
    def far(rules):
        rules["clues"][-1]["cells"][0] = [-2, 3]

    source = _edited_rules(tmp_path, SKYSCRAPER, far, "far.json")

    assert import_only([str(source), str(tmp_path / "second")]) == 2
    assert "[-2, 3]" in capsys.readouterr().err


def test_a_given_the_stored_solution_breaks_fails_the_check_naming_the_cell(tmp_path):
    def wrong_given(puzzle):
        puzzle["cells"][4][5]["value"] = 1  # the stored solution holds 4 here

    code, _ = import_changed(tmp_path, DIAGONAL_DOTS, wrong_given)
    checks = json.loads((tmp_path / "out" / "checks.json").read_text())

    assert code == 1
    assert checks["solution_fits"]["failing"] == ["given r5c6"]


def _holed():
    """A 3x3 rules file with its middle cell a hole, no clues."""
    return {
        "size": 3,
        "regions": [],
        "givens": [],
        "clues": [],
        "holes": [[1, 1]],
        "solution": [[1, 2, 3], [2, None, 1], [3, 1, 2]],
    }


def test_a_holed_rules_file_validates_and_its_houses_leave_the_hole_out():
    rules = _holed()
    rules_file.validate(rules)
    houses = rules_file.house_names(rules)
    assert houses["row 2"] == [(1, 0), (1, 2)]
    assert (1, 1) not in rules_file.cells(rules)


def test_a_row_of_holes_is_no_house():
    rules = _holed()
    rules["holes"] = [[0, 0], [0, 1], [0, 2]]
    rules["solution"][0] = [None, None, None]
    assert "row 1" not in rules_file.house_names(rules)


@pytest.mark.parametrize(
    ("edit", "message"),
    [
        (lambda r: r.update(holes=[[3, 0]]), "holes names cell"),
        (lambda r: r.update(givens=[{"cell": [1, 1], "digit": 2}]), "on a hole"),
        (
            lambda r: r.update(
                clues=[
                    {
                        "id": "k",
                        "rule": "anti_knight",
                        "cells": [[1, 1], [0, 0]],
                        "values": [],
                    }
                ]
            ),
            "a hole",
        ),
        (lambda r: r.update(regions=[[[0, 0], [1, 1]]]), "region 1 names cell"),
        (lambda r: r["solution"][1].__setitem__(1, 2), "null at the holes"),
        (lambda r: r["solution"][0].__setitem__(0, None), "null at the holes"),
    ],
    ids=[
        "hole off the grid",
        "given on a hole",
        "clue on a hole",
        "region on a hole",
        "digit on a hole",
        "null off a hole",
    ],
)
def test_a_holed_rules_file_that_contradicts_itself_is_refused(edit, message):
    rules = _holed()
    edit(rules)
    with pytest.raises(ValueError, match=message):
        rules_file.validate(rules)
