"""The solve guide's HTML: `guide_page(rules, record, grids, base, board)`, its
stylesheet and the command line that writes it.

Key ideas and fill are pinned on `TOY`, a made-up 4x4 board, with records and
guide files written by hand, so no test pins a step of a published puzzle.
Diagonal Dots (Logic Masters 000HUJ, `tests/solve_guide/`) is read only where
no guide file is needed: the plain render, and a stuck point drawn on a guide
whose one fill entry is built here from the session's record
(`diagonal_dots_run` in `conftest.py`; neither is ever committed). The page is
read back as parsed markup, and the expected highlights are rebuilt here from
the rules file and the record, not from the renderer."""

import json
import re

from guide_helpers import (
    PUZZLE,
    SIX,
    SUBSET_STEPS,
    TOY,
    Page,
    build_page,
    cell_name,
    covered_steps,
    guided,
    make_record,
    make_step,
    step_lines_of,
    toy_page,
    write_guide,
)
from guide_helpers import fill_entry as _fill
from guide_helpers import guide_file as _guide
from guide_helpers import key_entry as _key
from import_helpers import FIXTURES
from link_helpers import DIAMOND

from sudoku_kit import guide_grids, guide_html, step_search, sudokupad_import
from sudoku_kit.solve_guide import main

SKYSCRAPER = FIXTURES / "skyscraper-nextdoor-000N2S.json"


def _keys(page):
    """[(key number, its step numbers)] for each key idea, in page order."""
    return [
        (int(e[1]["data-key"]), e[1]["data-steps"]) for e in page.find("section", "key")
    ]


def test_key_ideas_are_numbered_1_to_n_in_file_order_with_their_words():
    page = toy_page(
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
    page = toy_page(SIX[:3], _key(1, 1), _key(2, 2), _key(3, 3))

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
    page = toy_page(SIX, _key(1, 2), _key(3, 4, break_in=True), _key(5, 6))

    breakin = page.find("span", "breakin")
    sections = page.find("section", "key")
    at = page.elements.index
    assert len(breakin) == 1
    assert at(sections[1]) < at(breakin[0]) < at(sections[2])


def test_a_guide_with_no_flag_has_no_break_in_label():
    page = toy_page(SIX, _key(1, 6))

    assert not page.find(cls="breakin")


def test_each_fill_stretch_is_its_sentence_and_a_collapsed_line_per_step():
    page = toy_page(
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
    assert step_lines_of(page) == [
        ("1", "r1c3 loses 4, from row 1."),
        ("2", "r1c1 loses 4, from white dot r1c1-r1c2."),
        ("3", "r2c3 loses 3 and 4, from row 2 and column 3."),
        ("5", "r3c3 loses 4, from white dot r3c3-r3c4."),
        (
            "6",
            "r3c4 loses 1 and 4, from white dot r3c3-r3c4, row 3, column 3 and box 4.",
        ),
    ]


def test_the_page_fetches_no_font_and_falls_back_to_sans_serif():
    css = _stylesheet()
    assert "@import" not in css
    # the one font is the Roboto subset, carried in the page (#204)
    assert re.findall(r"url\(([^)]*)\)", css) == [
        re.search(r'url\(("data:font/woff2;base64,[^"]*")\)', css).group(1)
    ]
    assert re.search(r"font-family:[^;]*sans-serif;", _rules(css, "body"))


def test_the_page_opens_with_the_title_the_rules_text_and_the_starting_grid():
    rules = dict(
        TOY,
        title="Toy dots",
        rules_text="Normal sudoku rules apply.\nWhite dots join consecutive digits.",
        givens=[{"cell": [3, 3], "digit": 2}],
    )
    page = toy_page(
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
    page = toy_page([make_step(["white-a"], (0, 0), [1, 2, 3])], _key(1, 1))

    assert not page.find("img", "original")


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


def test_the_command_line_renders_the_guide_file_it_is_given(
    tmp_path, diagonal_dots_steps, diagonal_dots_record
):
    out = tmp_path / "out"
    out.mkdir()
    (out / "steps.json").write_bytes(diagonal_dots_steps.read_bytes())
    steps = len(diagonal_dots_record["steps"])
    path = write_guide(tmp_path, _guide(_fill(1, steps, "Every step, as fill.")))

    code = guided(main, [str(PUZZLE), str(out), "--guide", str(path)], tmp_path / "g")

    page = Page((out / "guide.html").read_text())
    assert code == 0
    assert [e[2] for e in page.find("p", "fill")] == ["Every step, as fill."]
    assert covered_steps(page) == list(range(1, steps + 1))


def test_the_unexplained_steps_are_listed_under_also_in_this_stretch():
    page = toy_page(SUBSET_STEPS, _key(1, 3, explains=[1, 3]))

    details = page.find("details", "also")
    assert len(details) == 1
    summary = page.find("summary")
    assert [e[2] for e in summary] == ["Also in this stretch"]
    assert step_lines_of(page) == [("2", "r3c3 loses 4, from white dot r3c3-r3c4.")]


def test_an_idea_with_no_list_explains_its_whole_run_and_lists_nothing_else():
    page = toy_page(SUBSET_STEPS, _key(1, 3))

    assert not page.find("details")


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


def test_in_print_the_collapsed_step_lists_are_hidden_and_on_screen_they_stay():
    """Chris's ruling on #151: the HTML is the guide and the PDF only a
    printout, where a "Show all N steps" button does nothing."""
    page = toy_page(SIX, _fill(1, 3), _key(4, 6, explains=[4]))

    assert page.find("details") and page.find("details", "also")
    assert "display: none" in _rules(_print_css(), "details")
    screen = _stylesheet().split("@media print")[0]
    assert "display: none" not in _rules(screen, "details")
