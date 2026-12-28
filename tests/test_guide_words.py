"""The guide's words: how steps group into deductions and lines, and how a
constraint reads."""

import re

import pytest
from guide_helpers import (
    TOY,
    Page,
    build_page,
    covered_steps,
    make_record,
    make_step,
    step_lines_of,
    toy_page,
)
from guide_helpers import fill_entry as _fill
from guide_helpers import guide_file as _guide

from sudoku_kit import clue_rules, guide_words, rules_file

CELLS = r"r[\d,]+c[\d,]+"


CHANGE = rf"{CELLS}(, {CELLS})*( and {CELLS})? (loses?|is|are) \d( and \d|, \d)*"


LOSE = rf"{CHANGE}(; {CHANGE})*, from .+\."


GIVEN = rf"The \d in {CELLS}: .+ lose \d(, so .+)?\."


def _grouped(*steps):
    """The step numbers of each deduction, in guide order."""
    return [g["steps"] for g in guide_words.deductions(TOY, make_record(*steps))]


def test_steps_on_the_same_constraints_merge_across_a_step_elsewhere():
    grouped = _grouped(
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["row 4"], (3, 3), [1, 2, 3]),
        make_step(["white-a"], (0, 1), [1, 2, 3]),
    )

    assert grouped == [[2], [1, 3]]


def test_a_step_changing_a_cell_the_group_uses_keeps_them_apart():
    grouped = _grouped(
        make_step(["white-a"], (0, 0), [1, 2, 3]),
        make_step(["row 1"], (0, 1), [1, 2, 3]),
        make_step(["white-a"], (0, 0), [1, 2]),
    )

    assert grouped == [[1], [2], [3]]


def test_a_placement_reads_as_the_digit_it_places():
    page = toy_page([make_step(["black-a"], (3, 0), [4])], _fill(1, 1))

    assert [e[2] for e in page.find("li", "step")] == [
        "r4c1 is 4, from black dot r4c1-r4c2."
    ]


PAIRS = {"difference", "ratio", "anti_knight", "tessellation"}


@pytest.mark.parametrize("rule", sorted(clue_rules.RULES))
def test_every_rule_types_constraint_is_named_by_its_cells_and_never_its_id(rule):
    cells = [[0, 0], [0, 1]] if rule in PAIRS else [[0, 0], [0, 1], [0, 2]]
    rules = dict(
        TOY,
        clues=[{"id": "zz-secret-id", "rule": rule, "cells": cells, "values": [1]}],
    )

    words = guide_words.constraint_words(rules, "zz-secret-id")

    assert rules_file.cell_name(cells[0]) in words
    assert "zz-secret-id" not in words


def test_no_step_line_of_a_diagonal_dots_guide_shows_a_bare_clue_id(
    dots_rules, diagonal_dots_record
):
    steps = diagonal_dots_record["steps"]
    guide = _guide(_fill(1, len(steps)))

    page = Page(build_page(dots_rules, diagonal_dots_record, guide))

    lines = [text for _, text in step_lines_of(page)]
    ids = [c["id"] for c in dots_rules["clues"]]
    assert covered_steps(page) == list(range(1, len(steps) + 1))
    assert len(lines) < len(steps)
    assert all(re.fullmatch(f"({LOSE}|{GIVEN})", s) for s in lines)
    assert not [s for s in lines for clue_id in ids if clue_id in s]
    assert not [s for s in lines if "region" in s]


def test_a_run_of_steps_from_one_constraint_is_one_line_naming_what_goes():
    page = toy_page(
        [
            make_step(["row 1"], (0, 0), [1, 2, 3]),
            make_step(["row 1"], (0, 1), [1, 2, 3]),
            make_step(["row 1"], (0, 2), [3]),
            make_step(["column 4"], (1, 3), [1, 2]),
        ],
        _fill(1, 4),
    )

    assert [e[2] for e in page.find("summary")] == ["Show all 4 steps"]
    assert step_lines_of(page) == [
        ("1 2 3", "r1c12 lose 4; r1c3 is 3, from row 1."),
        ("4", "r2c4 loses 3 and 4, from column 4."),
    ]


def test_a_given_clearing_its_row_column_and_box_is_one_line():
    rules = dict(TOY, givens=[{"cell": [1, 1], "digit": 4}])
    page = toy_page(
        [
            make_step(["row 2"], (1, 0), [1, 2, 3]),
            make_step(["row 2"], (1, 2), [1, 2, 3]),
            make_step(["row 2"], (1, 3), [1, 2, 3]),
            make_step(["column 2"], (0, 1), [1, 2, 3]),
            make_step(["column 2"], (2, 1), [1, 2, 3]),
            make_step(["column 2"], (3, 1), [1, 2, 3]),
            make_step(["region 1"], (0, 0), [1, 2, 3]),
        ],
        _fill(1, 7),
        rules=rules,
    )

    assert step_lines_of(page) == [
        ("1 2 3 4 5 6 7", "The 4 in r2c2: r2c134, r134c2 and r1c1 lose 4."),
    ]


def test_a_given_run_that_places_a_digit_says_so():
    rules = dict(TOY, givens=[{"cell": [0, 3], "digit": 4}])
    page = toy_page(
        [
            make_step(["column 3"], (1, 2), [2, 4]),
            make_step(["row 1"], (0, 0), [1, 2, 3]),
            make_step(["column 4"], (1, 3), [1, 2, 3]),
            make_step(["region 2"], (1, 2), [2]),
        ],
        _fill(1, 4),
        rules=rules,
    )

    assert step_lines_of(page) == [
        ("1", "r2c3 loses 1 and 3, from column 3."),
        ("2 3 4", "The 4 in r1c4: r1c1, r2c4 and r2c3 lose 4, so r2c3 is 2."),
    ]


def test_step_lines_say_box_and_name_a_corner_dot_of_two_diagonal_clues_once():
    rules = dict(
        TOY,
        clues=[
            {"id": "x1", "rule": "ratio", "cells": [[0, 0], [1, 1]], "values": [2]},
            {"id": "x2", "rule": "ratio", "cells": [[0, 1], [1, 0]], "values": [2]},
            {"id": "x3", "rule": "ratio", "cells": [[2, 2], [3, 3]], "values": [2]},
        ],
    )
    page = toy_page(
        [
            make_step(["region 4"], (2, 2), [1, 2, 3]),
            make_step(["x1", "x2"], (0, 0), [1, 2, 4]),
            make_step(["x3"], (3, 3), [1, 2, 4]),
        ],
        _fill(1, 3),
        rules=rules,
    )

    assert [e[2] for e in page.find("li", "step")] == [
        "r3c3 loses 4, from box 4.",
        "r1c1 loses 3, from black dot at r12c12.",
        "r4c4 loses 3, from black dot r3c3-r4c4.",
    ]


def test_a_chain_and_a_cell_step_from_the_same_constraint_keep_their_own_lines():
    chain = {"claim": {"chain": [[0, 0], [0, 1]]}, "named": ["white-a"]}
    page = toy_page([chain, make_step(["white-a"], (0, 0), [1, 2, 3])], _fill(1, 2))

    assert step_lines_of(page) == [
        ("1", "chain r1c1 < r1c2, from white dot r1c1-r1c2."),
        ("2", "r1c1 loses 4, from white dot r1c1-r1c2."),
    ]


def test_steps_from_one_constraint_share_a_line_across_steps_between_them():
    """Chris on #151: a stretch whose steps alternate between constraints
    reads as one line per constraint set, where that set first appears."""
    page = toy_page(
        [
            make_step(["region 3", "column 1"], (0, 0), [1, 2, 3]),
            make_step(["white-a"], (0, 1), [1, 2, 3]),
            make_step(["region 3", "column 1"], (1, 0), [1, 2]),
            make_step(["white-a"], (0, 1), [1, 2]),
            make_step(["region 3", "column 1"], (0, 0), [1, 2]),
            make_step(["black-a"], (3, 0), [1, 2, 4]),
        ],
        _fill(1, 6),
    )

    assert [e[2] for e in page.find("summary")] == ["Show all 6 steps"]
    assert step_lines_of(page) == [
        ("1 3 5", "r12c1 lose 3 and 4, from box 3 and column 1."),
        ("2 4", "r1c2 loses 3 and 4, from white dot r1c1-r1c2."),
        ("6", "r4c1 loses 3, from black dot r4c1-r4c2."),
    ]


def test_steps_from_the_two_clues_of_one_corner_dot_are_one_line():
    """Two diagonal clues crossing at one corner are one drawn dot, so steps
    from each that remove the same digits read as one line (#153)."""
    rules = dict(
        TOY,
        clues=[
            {
                "id": "w1",
                "rule": "difference",
                "cells": [[0, 2], [1, 3]],
                "values": [1],
            },
            {
                "id": "w2",
                "rule": "difference",
                "cells": [[0, 3], [1, 2]],
                "values": [1],
            },
        ],
    )
    page = toy_page(
        [
            make_step(["w1"], (1, 3), [1, 2, 3]),
            make_step(["w2"], (0, 3), [1, 2, 3]),
        ],
        _fill(1, 2),
        rules=rules,
    )

    assert step_lines_of(page) == [("1 2", "r12c4 lose 4, from white dot at r12c34.")]


def test_two_crossing_dots_of_different_values_are_two_dots():
    rules = dict(
        TOY,
        clues=[
            {
                "id": "w1",
                "rule": "difference",
                "cells": [[0, 2], [1, 3]],
                "values": [2],
            },
            {
                "id": "w2",
                "rule": "difference",
                "cells": [[0, 3], [1, 2]],
                "values": [1],
            },
        ],
    )
    page = toy_page(
        [
            make_step(["w1"], (1, 3), [1, 2, 3]),
            make_step(["w2"], (0, 3), [1, 2, 3]),
        ],
        _fill(1, 2),
        rules=rules,
    )

    assert step_lines_of(page) == [
        ("1", "r2c4 loses 4, from white dot 2 r1c3-r2c4."),
        ("2", "r1c4 loses 4, from white dot r1c4-r2c3."),
    ]
