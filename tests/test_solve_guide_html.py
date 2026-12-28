"""The solve guide's HTML: `guide_page(rules, record, guide)` and the command
line that writes it.

Key ideas, fill and every refusal of a guide file are pinned on `TOY`, a
made-up 4x4 board, with records and guide files written by hand, so no test
pins a step of a published puzzle. Diagonal Dots (Logic Masters 000HUJ,
`tests/solve_guide/`) is read only where no guide file is needed: the plain
render, and a stuck point drawn on a guide whose one fill entry is built here
from the session's record (`diagonal_dots_run` in `conftest.py`; neither is
ever committed). The page is read back as parsed markup, and the expected
highlights are rebuilt here from the rules file and the record, not from the
renderer.
"""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from guide_helpers import (
    SIX,
    TOY,
    build_page,
    cell_name,
    guided,
    make_record,
    make_step,
)
from guide_helpers import fill_entry as _fill
from guide_helpers import guide_file as _guide
from guide_helpers import key_entry as _key
from link_helpers import DIAMOND

from sudoku_kit import (
    clue_rules,
    guide_grids,
    guide_html,
    rules_file,
    step_search,
    sudokupad_import,
)
from sudoku_kit.solve_guide import main

FIXTURES = Path(__file__).parent / "solve_guide"
PUZZLE = FIXTURES / "diagonal-dots-000HUJ.json"
SKYSCRAPER = FIXTURES / "skyscraper-nextdoor-000N2S.json"


class Page(HTMLParser):
    """The guide's elements, in order: (tag, attributes, text, svg index)."""

    def __init__(self, html):
        super().__init__()
        self.elements = []
        self._svg = -1
        self._open = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "svg":
            self._svg += 1
        element = [tag, dict(attrs), "", self._svg]
        self.elements.append(element)
        self._open.append(element)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self._open.pop()

    def handle_endtag(self, tag):
        while self._open:
            if self._open.pop()[0] == tag:
                return

    def handle_data(self, data):
        if self._open:
            self._open[-1][2] += data

    def find(self, tag=None, cls=None):
        return [
            e
            for e in self.elements
            if tag in (None, e[0])
            and (cls is None or cls in e[1].get("class", "").split())
        ]


def _toy(steps, *entries, rules=TOY, image=None):
    return Page(build_page(rules, make_record(*steps), _guide(*entries), image))


def _keys(page):
    """[(key number, its step numbers)] for each key idea, in page order."""
    return [
        (int(e[1]["data-key"]), e[1]["data-steps"]) for e in page.find("section", "key")
    ]


def _lines(page):
    """[(data-steps, text)] of each step line, in page order."""
    return [(e[1]["data-steps"], e[2]) for e in page.find("li", "step")]


def _covered(page):
    """The step numbers the step lines cover, sorted."""
    return sorted(int(n) for steps, _ in _lines(page) for n in steps.split())


CELLS = r"r[\d,]+c[\d,]+"
CHANGE = rf"{CELLS}(, {CELLS})*( and {CELLS})? (loses?|is|are) \d( and \d|, \d)*"
LOSE = rf"{CHANGE}(; {CHANGE})*, from .+\."
GIVEN = rf"The \d in {CELLS}: .+ lose \d(, so .+)?\."


def _grouped(*steps):
    """The step numbers of each deduction, in guide order."""
    return [g["steps"] for g in guide_html.deductions(TOY, make_record(*steps))]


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


def test_key_ideas_are_numbered_1_to_n_in_file_order_with_their_words():
    page = _toy(
        SIX,
        _fill(1, 1),
        _key(2, 3, "The dot and the pair", ["First this.", "Then that."]),
        _fill(4, 4),
        _key(5, 6, "Round the cage"),
    )

    assert _keys(page) == [(1, "2 3"), (2, "5 6")]
    assert [e[2] for e in page.find("h2")] == ["The dot and the pair", "Round the cage"]
    assert [e[2] for e in page.find("span", "num")] == ["1", "2"]
    assert [e[2] for e in page.find("span", "kicker")] == ["Key idea 1", "Key idea 2"]
    first = page.find("section", "key")[0]
    at = page.elements.index
    inside = page.elements[at(first) : at(page.find("section", "key")[1])]
    paragraphs = [e[2] for e in inside if e[0] == "p" and not e[1].get("class")]
    assert paragraphs == ["First this.", "Then that."]


def test_each_key_idea_draws_its_grid_above_its_text_and_never_splits():
    page = _toy(SIX[:3], _key(1, 1), _key(2, 2), _key(3, 3))

    sections = page.find("section", "key")
    at = page.elements.index
    assert len(sections) == 3
    for k, section in enumerate(sections):
        end = at(sections[k + 1]) if k + 1 < len(sections) else len(page.elements)
        inside = page.elements[at(section) : end]
        divs = [e[1]["class"] for e in inside if e[0] == "div"]
        assert divs[:2] == ["grids", "text"]
        pictures = [e for e in inside if e[0] == "svg"]
        assert [e[1]["aria-label"] for e in pictures] == [
            f"key idea {k + 1}, before",
            f"key idea {k + 1}, after",
        ]
    css = _stylesheet()
    card = _rules(css, "section.key")
    assert "break-inside: avoid" in card
    assert "display: flex" not in card or "flex-direction: column" in card


def test_the_break_in_label_shows_on_the_flagged_idea_only():
    page = _toy(SIX, _key(1, 2), _key(3, 4, break_in=True), _key(5, 6))

    breakin = page.find("span", "breakin")
    sections = page.find("section", "key")
    at = page.elements.index
    assert len(breakin) == 1
    assert at(sections[1]) < at(breakin[0]) < at(sections[2])


def test_a_guide_with_no_flag_has_no_break_in_label():
    page = _toy(SIX, _key(1, 6))

    assert not page.find(cls="breakin")


def test_each_fill_stretch_is_its_sentence_and_a_collapsed_line_per_step():
    page = _toy(
        SIX,
        _fill(1, 3, "Singles in the top rows."),
        _key(4, 4),
        _fill(5, 6, "The cage finishes the corner."),
    )

    fills = page.find("div", "fill")
    assert [e[2] for e in page.find("p", "fill")] == [
        "Singles in the top rows.",
        "The cage finishes the corner.",
    ]
    assert len(fills) == len(page.find("details")) == 2
    assert [e[2] for e in page.find("summary")] == [
        "Show all 3 steps",
        "Show all 2 steps",
    ]
    assert _lines(page) == [
        ("1", "r1c3 loses 4, from row 1."),
        ("2", "r1c1 loses 4, from white dot r1c1-r1c2."),
        ("3", "r2c3 loses 3 and 4, from row 2 and column 3."),
        ("5", "r3c3 loses 4, from white dot r3c3-r3c4."),
        (
            "6",
            "r3c4 loses 1 and 4, from white dot r3c3-r3c4, row 3, column 3 and box 4.",
        ),
    ]


def test_a_placement_reads_as_the_digit_it_places():
    page = _toy([make_step(["black-a"], (3, 0), [4])], _fill(1, 1))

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

    words = guide_html.constraint_words(rules, "zz-secret-id")

    assert rules_file.cell_name(cells[0]) in words
    assert "zz-secret-id" not in words


def test_the_page_fetches_no_font_and_falls_back_to_sans_serif():
    css = _stylesheet()
    assert "@import" not in css
    # the one font is the Roboto subset, carried in the page (#204)
    assert re.findall(r"url\(([^)]*)\)", css) == [
        re.search(r'url\(("data:font/woff2;base64,[^"]*")\)', css).group(1)
    ]
    assert re.search(r"font-family:[^;]*sans-serif;", _rules(css, "body"))


@pytest.mark.parametrize(
    ("entries", "cause"),
    [
        ([_fill(1, 2), _key(4, 6)], r"skips step 3"),
        ([_key(1, 3), _fill(3, 6)], r"repeats step 3"),
        ([_fill(1, 2), _fill(5, 6), _key(3, 4)], r"out of order.*steps 3-4"),
        ([_key(1, 5)], r"skips step 6"),
        ([_key(1, 7)], r"step 7.*6 steps"),
        (
            [_key(1, 2, break_in=True), _key(3, 6, break_in=True)],
            r"entries 1 and 2.*break-in",
        ),
        ([_key(3, 2), _fill(1, 6)], r"entry 1.*first 3.*after.*last 2"),
    ],
    ids=["skip", "repeat", "reorder", "short", "past-end", "two-break-ins", "backward"],
)
def test_a_guide_file_that_does_not_fit_the_record_is_refused_naming_why(
    entries, cause
):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SIX), _guide(*entries))


@pytest.mark.parametrize(
    ("guide", "cause"),
    [
        ([], r"not a JSON object"),
        ({"entries": []}, r"version.*1"),
        ({"version": 2, "entries": []}, r"version 2.*1"),
        ({"version": True, "entries": []}, r"version True.*1"),
        ({"version": 1.0, "entries": []}, r"version 1\.0.*1"),
        ({"version": 1}, r"entries"),
        (
            _guide(_fill(1, 6)) | {"titel": "x", "entires": []},
            r"guide file.*unknown fields \['entires', 'titel'\]",
        ),
        ({"version": 1, "entires": []}, r"unknown fields \['entires'\]"),
        (_guide({"type": "note", "first": 1, "last": 6}), r"entry 1.*type 'note'"),
        (_guide(_fill(1, 6) | {"heading": "x"}), r"entry 1.*heading"),
        (_guide(_key(1, 6) | {"paragraphs": "one"}), r"entry 1.*paragraphs"),
        (_guide({"type": "fill", "first": 1, "last": 6}), r"entry 1.*sentence"),
        (_guide(_fill("1", 6)), r"entry 1.*first"),
    ],
    ids=[
        "not-object",
        "no-version",
        "wrong-version",
        "bool-version",
        "float-version",
        "no-entries",
        "unknown-top-field",
        "misspelt-entries",
        "bad-type",
        "unknown-field",
        "bad-paragraphs",
        "missing-sentence",
        "bad-first",
    ],
)
def test_a_malformed_guide_file_is_refused_naming_the_field(guide, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SIX), guide)


def test_the_page_opens_with_the_title_the_rules_text_and_the_starting_grid():
    rules = dict(
        TOY,
        title="Toy dots",
        rules_text="Normal sudoku rules apply.\nWhite dots join consecutive digits.",
        givens=[{"cell": [3, 3], "digit": 2}],
    )
    page = _toy(
        [make_step(["white-a"], (0, 0), [1, 2, 3])],
        _key(1, 1),
        rules=rules,
        image="original.png",
    )

    heading, text, start = (
        page.find("h1"),
        page.find("p", "rules"),
        page.find("svg", "board")[0],
    )
    assert [e[2] for e in heading] == ["Toy dots"]
    assert [e[2] for e in text] == [rules["rules_text"]]
    assert [e[1]["src"] for e in page.find("img", "original")] == ["original.png"]
    first_key = page.elements.index(page.find("section", "key")[0])
    assert (
        page.elements.index(heading[0])
        < page.elements.index(page.find("img", "original")[0])
        < page.elements.index(text[0])
        < page.elements.index(start)
        < first_key
    )
    assert start[1]["aria-label"] == "the starting grid"


def test_without_an_image_the_page_shows_none():
    page = _toy([make_step(["white-a"], (0, 0), [1, 2, 3])], _key(1, 1))

    assert not page.find("img", "original")


@pytest.fixture(scope="module")
def dots_rules(diagonal_dots_run):
    return json.loads((diagonal_dots_run[0] / "rules.json").read_text())


def test_a_stuck_guide_ends_with_the_picture_of_the_stuck_point(
    dots_rules, diagonal_dots_record
):
    record = json.loads(json.dumps(diagonal_dots_record))
    record["steps"] = record["steps"][:41]
    state = step_search.State(dots_rules)
    for step in record["steps"]:
        state.apply(step_search.claim_from_json(step["claim"]))
    record["stuck"] = state.snapshot()

    page = Page(build_page(dots_rules, record, _guide(_fill(1, 41))))

    stuck = page.find("section", "stuck")
    assert len(stuck) == 1
    assert [e[1]["aria-label"] for e in page.find("svg", "board")][-1] == (
        "the stuck point"
    )
    assert page.elements.index(stuck[0]) > page.elements.index(
        page.find("div", "fill")[0]
    )


def test_no_step_line_of_a_diagonal_dots_guide_shows_a_bare_clue_id(
    dots_rules, diagonal_dots_record
):
    steps = diagonal_dots_record["steps"]
    guide = _guide(_fill(1, len(steps)))

    page = Page(build_page(dots_rules, diagonal_dots_record, guide))

    lines = [text for _, text in _lines(page)]
    ids = [c["id"] for c in dots_rules["clues"]]
    assert _covered(page) == list(range(1, len(steps) + 1))
    assert len(lines) < len(steps)
    assert all(re.fullmatch(f"({LOSE}|{GIVEN})", s) for s in lines)
    assert not [s for s in lines for clue_id in ids if clue_id in s]
    assert not [s for s in lines if "region" in s]


def test_outside_clue_cells_start_empty_in_the_render_and_the_starting_grid(tmp_path):
    """Nextdoor (000N2S): the four skyscraper digits are the solver's to find,
    so the render and the starting grid draw nothing in those cells. A step
    grid draws an outside cell like any other (`test_guide_grids.py`, #170)."""
    out = tmp_path / "out"
    main([str(SKYSCRAPER), str(out), "--max-steps", "0"])
    rules = json.loads((out / "rules.json").read_text())

    assert rules["solution_outside"]
    page = Page((out / "render.html").read_text())
    assert not page.find("text", "clue")
    assert [e[2] for e in page.find("text", "given")] == [
        str(g["digit"]) for g in rules["givens"]
    ]
    assert not page.find("text", "solved")
    assert len(page.find("rect", "cell")) == 16 + len(rules["solution_outside"])

    (out / "steps.json").unlink()
    main([str(SKYSCRAPER), str(out), "--max-steps", "1"])
    record = json.loads((out / "steps.json").read_text())
    guide = _guide(_key(1, len(record["steps"])))
    assert guide_grids.grids(rules, record, guide)["start"]["cells"] == {}


def test_the_command_line_writes_a_plain_render_beside_the_original(tmp_path):
    out = tmp_path / "out"
    main([str(PUZZLE), str(out), "--max-steps", "0", "--image", "original.png"])
    page = Page((out / "render.html").read_text())

    assert [e[1]["src"] for e in page.find("img")] == ["original.png"]
    svg = page.find("svg")[0][3]
    assert page.find("svg", "grid")
    # The given and every clue drawn: 6x6 cells, one 4 given, the dots.
    assert len([e for e in page.find("rect", "cell") if e[3] == svg]) == 36
    assert [e[2] for e in page.find("text", "given")] == ["4"]
    assert len(page.find("circle", "dot")) == len(
        json.loads((out / "rules.json").read_text())["clues"]
    )
    assert not page.find("rect", "used")


def test_the_render_is_written_even_when_a_check_fails(tmp_path, dots_rules):
    rules = dict(dots_rules, clues=[], givens=[])
    source = tmp_path / "bare.json"
    source.write_text(json.dumps(rules))
    out = tmp_path / "second"

    assert main([str(source), str(out)]) == 1
    assert (out / "render.html").exists()
    assert not (out / "guide.html").exists()


DIAMOND_BOARD = FIXTURES / "lockout-tessellation-000PT1.json"


def test_a_board_with_holes_draws_only_its_cells_and_outlines_them():
    """The diamond of Logic Masters 000PT1: the plain render draws
    the 41 cells of the diamond and a thick edge wherever a cell meets a hole
    or the sheet's edge."""
    rules = sudokupad_import.rules_file(json.loads(DIAMOND_BOARD.read_text()))
    page = Page(guide_html.plain_page(rules))

    stuck = page.find("svg", "grid")[-1][3]
    drawn = {e[1]["data-cell"] for e in page.find("rect", "cell") if e[3] == stuck}
    assert drawn == {cell_name(c) for c in DIAMOND}
    drawn_edges = {
        tuple(int(float(e[1][k]) // guide_html.CELL) for k in ("x1", "y1", "x2", "y2"))
        for e in page.find("line", "edge")
        if e[3] == stuck
    }
    # Where a cell meets a hole: the cell's own side, as (x1, y1, x2, y2) in
    # cell units. The diamond's perimeter is 36 edges, as a 9x9 square's is, so
    # the count alone cannot tell the two outlines apart.
    sides = {(0, 1): (1, 0, 1, 1), (0, -1): (0, 0, 0, 1)}
    sides |= {(1, 0): (0, 1, 1, 1), (-1, 0): (0, 0, 1, 0)}
    expected = {
        (c + a, r + b, c + x, r + y)
        for r, c in DIAMOND
        for (dr, dc), (a, b, x, y) in sides.items()
        if (r + dr, c + dc) not in DIAMOND
    }
    assert drawn_edges == expected


def _guide_file(tmp_path, guide):
    path = tmp_path / "guide.json"
    path.write_text(json.dumps(guide))
    return path


def test_the_command_line_renders_the_guide_file_it_is_given(
    tmp_path, diagonal_dots_steps, diagonal_dots_record
):
    out = tmp_path / "out"
    out.mkdir()
    (out / "steps.json").write_bytes(diagonal_dots_steps.read_bytes())
    steps = len(diagonal_dots_record["steps"])
    path = _guide_file(tmp_path, _guide(_fill(1, steps, "Every step, as fill.")))

    code = guided(main, [str(PUZZLE), str(out), "--guide", str(path)], tmp_path / "g")

    page = Page((out / "guide.html").read_text())
    assert code == 0
    assert [e[2] for e in page.find("p", "fill")] == ["Every step, as fill."]
    assert _covered(page) == list(range(1, steps + 1))


def test_a_guide_file_that_is_not_json_is_refused_before_anything_is_written(
    tmp_path, capsys
):
    path = tmp_path / "guide.json"
    path.write_text("{not json")
    out = tmp_path / "out"

    assert (
        main(
            [
                str(PUZZLE),
                str(out),
                "--guide",
                str(path),
                "--grids",
                str(tmp_path / "g"),
            ]
        )
        == 2
    )
    assert "guide.json" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    ("guide", "named"),
    [
        ({"version": 2, "entries": []}, "version 2"),
        ({"version": 1, "entries": [], "titel": "x"}, "unknown fields ['titel']"),
    ],
    ids=["version", "top-level-field"],
)
def test_a_guide_file_of_the_wrong_shape_is_refused_before_the_search(
    tmp_path, capsys, guide, named
):
    path = _guide_file(tmp_path, guide)
    out = tmp_path / "out"

    assert (
        main(
            [
                str(PUZZLE),
                str(out),
                "--guide",
                str(path),
                "--grids",
                str(tmp_path / "g"),
            ]
        )
        == 2
    )
    assert named in capsys.readouterr().err
    assert not out.exists()


def test_a_guide_file_that_skips_a_step_is_refused_and_no_guide_is_written(
    tmp_path, capsys
):
    path = _guide_file(tmp_path, _guide(_fill(2, 2)))
    out = tmp_path / "out"

    code = main(
        [
            *[str(PUZZLE), str(out), "--max-steps", "2"],
            *["--guide", str(path), "--grids", str(tmp_path / "g")],
        ]
    )

    assert code == 2
    assert "skips step 1" in capsys.readouterr().err
    assert not (out / "guide.html").exists()
    assert (out / "steps.json").exists()


SUBSET_STEPS = [
    make_step(["white-a"], (0, 0), [1, 2, 3]),
    make_step(["white-b"], (2, 2), [1, 2, 3]),
    make_step(["white-a"], (0, 1), [1, 2, 3]),
]


def test_unexplained_steps_after_an_ideas_first_explained_step_are_accepted():
    _toy(SUBSET_STEPS, _key(1, 3, explains=[1]))


def test_the_unexplained_steps_are_listed_under_also_in_this_stretch():
    page = _toy(SUBSET_STEPS, _key(1, 3, explains=[1, 3]))

    details = page.find("details", "also")
    assert len(details) == 1
    summary = page.find("summary")
    assert [e[2] for e in summary] == ["Also in this stretch"]
    assert _lines(page) == [("2", "r3c3 loses 4, from white dot r3c3-r3c4.")]


def test_an_idea_with_no_list_explains_its_whole_run_and_lists_nothing_else():
    page = _toy(SUBSET_STEPS, _key(1, 3))

    assert not page.find("details")


@pytest.mark.parametrize(
    ("entry", "cause"),
    [
        (_key(1, 3, explains=[4]), r"entry 1.*step 4.*outside.*steps 1-3"),
        (_key(2, 3, explains=[1]), r"entry 1.*step 1.*outside.*steps 2-3"),
        (_key(1, 3, explains=[2, 2]), r"entry 1.*repeats step 2"),
        (_key(1, 3, explains="1"), r"entry 1.*explains.*list"),
        (_key(1, 3, explains=[]), r"entry 1.*explains.*empty"),
        (
            _key(1, 3, explains=[2, 3]),
            r"entry 1.*key idea.*first explained step is 2.*are fill",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "r5c1"}]),
            r"entry 1.*mark 1.*r5c1.*outside the grid",
        ),
        (
            _key(1, 3, marks=[{"type": "arrow", "from": "r1c1", "to": "r1c9"}]),
            r"entry 1.*mark 1.*r1c9.*outside the grid",
        ),
        (
            _key(1, 3, marks=[{"type": "star", "cell": "r1c1"}]),
            r"entry 1.*mark 1.*type 'star'",
        ),
        (
            _key(1, 3, marks=[{"type": "label", "cell": "r1c1"}]),
            r"entry 1.*mark 1.*text",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "x"}]),
            r"entry 1.*mark 1 cell.*'x'",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "r1c1", "colour": "red"}]),
            r"entry 1.*mark 1.*unknown fields.*colour",
        ),
    ],
    ids=[
        "past-run",
        "before-run",
        "repeated",
        "not-a-list",
        "empty",
        "fill-before-first-explained",
        "circle-outside",
        "arrow-outside",
        "unknown-type",
        "label-no-text",
        "not-a-cell-name",
        "unknown-mark-field",
    ],
)
def test_a_bad_explained_step_or_mark_is_refused_naming_its_cause(entry, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SUBSET_STEPS), _guide(entry))


def _suppose(assume=("r1c1", 4), forces=(("r1c2", 3), ("r2c2", 2)), breaks=("r2c1",)):
    return {
        "assume": {"cell": assume[0], "digit": assume[1]},
        "forces": [{"cell": c, "digit": d} for c, d in forces],
        "breaks": list(breaks),
    }


@pytest.mark.parametrize(
    ("supposition", "cause"),
    [
        ("r1c1", r"entry 1.*supposition.*object"),
        ({"assume": {"cell": "r1c1", "digit": 4}}, r"entry 1.*supposition.*no"),
        (
            {**_suppose(), "extra": 1},
            r"entry 1.*supposition.*unknown fields.*extra",
        ),
        (_suppose(assume=("r9c1", 4)), r"entry 1.*r9c1.*outside the grid"),
        (_suppose(assume=("r1c1", 9)), r"entry 1.*digit 9"),
        (_suppose(forces=(("r1c9", 1),)), r"entry 1.*r1c9.*outside the grid"),
        (_suppose(breaks=("r7c7",)), r"entry 1.*r7c7.*outside the grid"),
        (_suppose(breaks=()), r"entry 1.*breaks.*empty"),
    ],
    ids=[
        "not-object",
        "missing",
        "unknown",
        "assume-outside",
        "digit-range",
        "force-outside",
        "break-outside",
        "no-break",
    ],
)
def test_a_malformed_supposition_is_refused_naming_its_cause(supposition, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(
            TOY,
            make_record(*SUBSET_STEPS[:1]),
            _guide(_key(1, 1, supposition=supposition)),
        )


def _stylesheet():
    page = build_page(TOY, make_record(*SIX), _guide(_fill(1, 6)))
    return re.search(r"<style>(.*?)</style>", page, re.S).group(1)


def _rules(css, selector):
    """The declarations of every top-level rule whose selector list names
    `selector` exactly."""
    found = [
        body
        for names, body in re.findall(r"([^{}@]+)\{([^{}]*)\}", css)
        if selector in [n.strip() for n in names.split(",")]
    ]
    return " ".join(found)


def test_the_print_stylesheet_sets_an_a4_page_with_margins_about_15_mm():
    page_rule = re.search(r"@page\s*\{([^}]*)\}", _stylesheet())
    assert page_rule, "no @page rule"
    assert re.search(r"size:\s*A4", page_rule.group(1))
    margin = re.search(r"margin:\s*(\d+)mm\s*;", page_rule.group(1))
    assert margin and 12 <= int(margin.group(1)) <= 18


def test_in_print_the_body_has_no_fixed_width_wider_than_the_printable_area():
    css = _stylesheet()
    print_css = re.search(r"@media print\s*\{(.*)\}", css, re.S).group(1)
    body = _rules(print_css, "body")
    assert re.search(r"max-width:\s*none", body), body


def test_the_screen_layout_keeps_a_centred_column():
    body = _rules(_stylesheet().split("@media print")[0], "body")
    assert "max-width: 52rem" in body
    assert re.search(r"margin:\s*2rem auto", body)


def test_the_closing_fill_line_is_kept_with_what_it_belongs_to():
    css = _stylesheet()
    assert "break-inside: avoid" in _rules(css, "div.fill")
    assert "break-after: avoid" in _rules(css, "p.fill")


# TOY with a solution that keeps its three dots: 1-2 and 2-1 consecutive,
# 2-1 doubled.
SOLVED_TOY = TOY | {
    "solution": [[1, 2, 3, 4], [3, 4, 1, 2], [4, 3, 2, 1], [2, 1, 4, 3]]
}


def _early(*removals):
    return [{"cell": cell, "digits": list(digits)} for cell, digits in removals]


@pytest.mark.parametrize(
    ("entries", "rules", "cause"),
    [
        (
            [_key(1, 1, early_removals=_early(("r1c2", [2])))],
            SOLVED_TOY,
            r"key idea 1 \(entry 1\).*2 from r1c2.*2 is the solution digit",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c1", [4])))],
            SOLVED_TOY,
            r"key idea 1.*4 from r1c1.*not a candidate",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c2", [4]), ("r1c2", [4])))],
            SOLVED_TOY,
            r"key idea 1.*4 from r1c2.*not a candidate",
        ),
        (
            [
                _key(1, 1, early_removals=_early(("r2c1", [4]))),
                _fill(2, 2),
                _key(3, 3, early_removals=_early(("r2c1", [4]))),
            ],
            SOLVED_TOY,
            r"key idea 2 \(entry 3\).*4 from r2c1.*not a candidate",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c2", [4])))],
            TOY,
            r"key idea 1.*4 from r1c2.*solution digit there is not known",
        ),
    ],
    ids=["solution-digit", "not-a-candidate", "twice", "earlier-idea", "no-solution"],
)
def test_an_early_removal_that_does_not_hold_is_refused_naming_it(
    entries, rules, cause
):
    with pytest.raises(ValueError, match=cause):
        build_page(
            rules, make_record(*SUBSET_STEPS[: entries[-1]["last"]]), _guide(*entries)
        )


def test_an_early_removal_the_record_solves_is_checked_against_the_record():
    steps = [*SUBSET_STEPS[:1], make_step(["white-a"], (0, 1), [2])]
    guide = _guide(_key(1, 1, early_removals=_early(("r1c2", [2]))), _fill(2, 2))

    with pytest.raises(ValueError, match=r"2 is the solution digit"):
        build_page(TOY, make_record(*steps), guide)


@pytest.mark.parametrize(
    ("removals", "cause"),
    [
        ("r1c2", r"entry 1's early_removals is not a list"),
        (["r1c2"], r"entry 1's early removal 'r1c2'.*cell and its digits"),
        ([{"cell": "r1c2", "digit": 4}], r"entry 1's early removal.*cell and"),
        (_early(("r5c1", [4])), r"entry 1.*r5c1.*outside the grid"),
        (_early(("r1c2", [])), r"entry 1.*r1c2 has no digits"),
        (_early(("r1c2", [5])), r"entry 1.*digit 5 for r1c2, not 1-4"),
    ],
    ids=["not-a-list", "not-object", "wrong-field", "outside", "empty", "range"],
)
def test_a_malformed_early_removal_is_refused_naming_its_cause(removals, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(
            SOLVED_TOY,
            make_record(*SUBSET_STEPS[:1]),
            _guide(_key(1, 1, early_removals=removals)),
        )


# A made-up 6x6 board, regions two rows by three columns, with no clue.
SIX_BY_SIX = {
    "size": 6,
    "regions": [
        [[r, c] for r in range(top, top + 2) for c in range(left, left + 3)]
        for top in (0, 2, 4)
        for left in (0, 3)
    ],
    "givens": [],
    "clues": [],
}


def _print_css():
    return re.search(r"@media print\s*\{(.*)\}", _stylesheet(), re.S).group(1)


def _rem(declarations, prop):
    """The rem values of `prop` in `declarations`, as floats."""
    found = re.search(rf"(?<![\w-]){prop}:\s*([^;]+);", declarations + ";")
    assert found, f"no {prop} in {declarations!r}"
    return [float(v) for v in re.findall(r"([\d.]+)rem", found.group(1))]


def test_in_print_cards_and_fill_panels_pack_tighter_so_two_cards_share_a_page():
    """Chromium A4 printing: two cards of just under half a page, with a fill
    panel between them, overflowed the page by a few pixels, so each sat
    alone. The print rules trim the spacing around them; the card itself still
    never splits."""
    css, print_css = _stylesheet(), _print_css()
    assert "break-inside: avoid" in _rules(css, "section.key")
    card, fill = _rules(print_css, "section.key"), _rules(print_css, "div.fill")
    assert max(_rem(card, "margin")) <= 0.5
    assert max(_rem(card, "padding")) <= 0.85
    assert max(_rem(fill, "margin")) <= 0.5
    assert max(_rem(_rules(print_css, ".grids"), "margin-bottom")) <= 0.5


def test_a_run_of_steps_from_one_constraint_is_one_line_naming_what_goes():
    page = _toy(
        [
            make_step(["row 1"], (0, 0), [1, 2, 3]),
            make_step(["row 1"], (0, 1), [1, 2, 3]),
            make_step(["row 1"], (0, 2), [3]),
            make_step(["column 4"], (1, 3), [1, 2]),
        ],
        _fill(1, 4),
    )

    assert [e[2] for e in page.find("summary")] == ["Show all 4 steps"]
    assert _lines(page) == [
        ("1 2 3", "r1c12 lose 4; r1c3 is 3, from row 1."),
        ("4", "r2c4 loses 3 and 4, from column 4."),
    ]


def test_a_given_clearing_its_row_column_and_box_is_one_line():
    rules = dict(TOY, givens=[{"cell": [1, 1], "digit": 4}])
    page = _toy(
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

    assert _lines(page) == [
        ("1 2 3 4 5 6 7", "The 4 in r2c2: r2c134, r134c2 and r1c1 lose 4."),
    ]


def test_a_given_run_that_places_a_digit_says_so():
    rules = dict(TOY, givens=[{"cell": [0, 3], "digit": 4}])
    page = _toy(
        [
            make_step(["column 3"], (1, 2), [2, 4]),
            make_step(["row 1"], (0, 0), [1, 2, 3]),
            make_step(["column 4"], (1, 3), [1, 2, 3]),
            make_step(["region 2"], (1, 2), [2]),
        ],
        _fill(1, 4),
        rules=rules,
    )

    assert _lines(page) == [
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
    page = _toy(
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


def test_in_print_the_collapsed_step_lists_are_hidden_and_on_screen_they_stay():
    """Chris's ruling on #151: the HTML is the guide and the PDF only a
    printout, where a "Show all N steps" button does nothing."""
    page = _toy(SIX, _fill(1, 3), _key(4, 6, explains=[4]))

    assert page.find("details") and page.find("details", "also")
    assert "display: none" in _rules(_print_css(), "details")
    screen = _stylesheet().split("@media print")[0]
    assert "display: none" not in _rules(screen, "details")


def test_a_chain_and_a_cell_step_from_the_same_constraint_keep_their_own_lines():
    chain = {"claim": {"chain": [[0, 0], [0, 1]]}, "named": ["white-a"]}
    page = _toy([chain, make_step(["white-a"], (0, 0), [1, 2, 3])], _fill(1, 2))

    assert _lines(page) == [
        ("1", "chain r1c1 < r1c2, from white dot r1c1-r1c2."),
        ("2", "r1c1 loses 4, from white dot r1c1-r1c2."),
    ]


def test_steps_from_one_constraint_share_a_line_across_steps_between_them():
    """Chris on #151: a stretch whose steps alternate between constraints
    reads as one line per constraint set, where that set first appears."""
    page = _toy(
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
    assert _lines(page) == [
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
    page = _toy(
        [
            make_step(["w1"], (1, 3), [1, 2, 3]),
            make_step(["w2"], (0, 3), [1, 2, 3]),
        ],
        _fill(1, 2),
        rules=rules,
    )

    assert _lines(page) == [("1 2", "r12c4 lose 4, from white dot at r12c34.")]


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
    page = _toy(
        [
            make_step(["w1"], (1, 3), [1, 2, 3]),
            make_step(["w2"], (0, 3), [1, 2, 3]),
        ],
        _fill(1, 2),
        rules=rules,
    )

    assert _lines(page) == [
        ("1", "r2c4 loses 4, from white dot 2 r1c3-r2c4."),
        ("2", "r1c4 loses 4, from white dot r1c4-r2c3."),
    ]
