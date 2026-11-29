"""The suppositions and marks of a guide, as SudokuPad requests (spec #158,
ticket #162). The board is `TOY`, the record `SIX`; see `test_guide_grids`.

Blind to: SudokuPad. Whether the cosmetics draw as meant is sudokupad-render's
suite and a run by hand.
"""

import pytest
from guide_helpers import build_page
from test_guide_grids import RECORD, RULES, _grid, _guide, _requests, _two_ideas

from sudoku_kit import guide_grids

# the idea explains steps 2 and 3: step 2 takes 4 off r1c1
SUPPOSE = {
    "assume": {"cell": "r1c1", "digit": 4},
    "forces": [{"cell": "r1c2", "digit": 3}, {"cell": "r2c1", "digit": 2}],
    "breaks": ["r2c2", "r1c2"],
}


def _supposed(**changes):
    return _two_ideas(supposition=SUPPOSE | changes)


def test_a_supposition_is_its_own_request_after_the_ideas_before_and_after():
    plain = _requests(_two_ideas())
    requests = _requests(_supposed())

    assert len(requests) == len(plain) + 1
    assert [r["id"] for r in requests[:3]] == [r["id"] for r in plain[:3]]
    assert [r["id"] for r in requests[4:]] == [r["id"] for r in plain[3:]]


def test_the_supposition_grid_has_the_assumed_forced_and_clash_cells_only():
    grid = _grid(_requests(_supposed())[3])

    assert grid == {
        "r1c1": {"vl": 4, "co": "7"},
        "r1c2": {"vl": 3, "pm": [1], "co": "2"},
        "r2c1": {"vl": 2, "pm": [2]},
        "r2c2": {"co": "2"},
    }


def test_a_given_is_the_puzzles_own_and_is_not_drawn_in_a_supposition():
    rules = RULES | {"givens": [{"cell": [3, 3], "digit": 1}]}
    grid = _grid(guide_grids.requests(rules, RECORD, _supposed())[3])

    assert "r4c4" not in grid


@pytest.mark.parametrize(
    ("changes", "cell", "digit"),
    [
        # step 2 does not take a 1 off r1c1
        ({"assume": {"cell": "r1c1", "digit": 1}}, "r1c1", 1),
        # r1c3 has lost its 4 in step 1, before the idea
        ({"forces": [{"cell": "r1c3", "digit": 4}]}, "r1c3", 4),
    ],
    ids=["assumed", "forced"],
)
def test_a_digit_that_is_not_a_candidate_in_the_before_grid_is_refused(
    changes, cell, digit
):
    with pytest.raises(ValueError, match=rf"{cell}.*{digit}|{digit}.*{cell}"):
        _requests(_supposed(**changes))


def test_the_before_grid_has_the_ideas_earlier_early_removals_off():
    # the first idea removes 3 from r1c2 early; the second may not force it
    guide = _guide(
        _two_ideas()["entries"][0],
        _two_ideas()["entries"][1]
        | {"early_removals": [{"cell": "r1c2", "digits": [4]}]},
        _two_ideas()["entries"][2]
        | {
            "supposition": {
                "assume": {"cell": "r3c3", "digit": 4},
                "forces": [{"cell": "r1c2", "digit": 4}],
                "breaks": ["r2c2"],
            }
        },
        _two_ideas()["entries"][3],
    )

    with pytest.raises(ValueError, match="r1c2"):
        _requests(guide)


def _marked(*marks):
    return _requests(_two_ideas(marks=list(marks)))


def test_an_arrow_is_a_line_with_an_arrowhead_from_cell_centre_to_cell_centre():
    before, after = _marked({"type": "arrow", "from": "r1c1", "to": "r2c2"})[1:3]

    for request in (before, after):
        (line,) = request["cosmetics"]["lines"]
        assert line["wayPoints"] == [[0.5, 0.5], [1.5, 1.5]]
        assert line["headLength"] > 0
        assert line["color"] and line["thickness"] > 0
        assert request["cosmetics"]["overlays"] == []


def test_a_circle_is_an_overlay_with_a_red_border():
    before = _marked({"type": "circle", "cell": "r2c3"})[1]

    (overlay,) = before["cosmetics"]["overlays"]
    assert overlay["center"] == [1.5, 2.5]
    assert overlay["rounded"] is True
    assert overlay["borderColor"].lower() in ("#d0342c", "#ff0000")
    assert "text" not in overlay


def test_a_label_is_small_text_on_the_top_edge_of_its_cell_not_digit_blue():
    # r1c1 draws pencil marks; the label never moves for them
    before = _marked({"type": "label", "cell": "r1c1", "text": "pair"})[1]

    (overlay,) = before["cosmetics"]["overlays"]
    assert overlay["text"] == "pair"
    row, column = overlay["center"]
    assert column == 0.5
    assert 0 < row < 0.3  # in the top part of row 1
    assert overlay["fontSize"] < 19.2  # smaller than a centre mark
    assert overlay["color"].lower() != "#1d6ae5"


def test_a_highlight_colours_its_cell_over_the_move_s_shading():
    before, after = _marked({"type": "highlight", "cell": "r1c1"})[1:3]

    assert _grid(before)["r1c1"]["co"] not in (None, "q")
    assert _grid(after)["r1c1"]["co"] == _grid(before)["r1c1"]["co"]


def test_a_request_without_marks_has_empty_cosmetics():
    assert _requests(_two_ideas())[1]["cosmetics"] == {"lines": [], "overlays": []}


def test_two_grids_that_differ_only_in_marks_have_different_ids():
    plain = _requests(_two_ideas())[1]
    marked = _marked({"type": "circle", "cell": "r4c4"})[1]
    other = _marked({"type": "circle", "cell": "r4c3"})[1]

    assert plain["actions"] == marked["actions"] == other["actions"]
    assert len({plain["id"], marked["id"], other["id"]}) == 3


def test_a_label_over_a_full_pencil_cell_is_no_longer_refused():
    # r1c1 shows four centre marks; the old placement rule needed room
    _marked({"type": "label", "cell": "r1c1", "text": "a long label here"})


def test_the_page_puts_the_supposition_picture_on_its_own_row_under_the_grids():
    page = build_page(RULES, RECORD, _supposed())
    card = page.split('data-key="1"')[1].split("</section>")[0]

    grids = card.index('<div class="grids">')
    suppose = card.index('class="grids suppose"')
    text = card.index('<div class="text">')
    assert grids < suppose < text
    assert card.count("<img") == 3
    assert "r1c1" in card[suppose:text]
