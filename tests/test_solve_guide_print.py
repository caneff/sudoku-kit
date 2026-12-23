"""The solve guide printed through a real Chromium (#156).

`test_solve_guide_html.py` pins the print CSS by reading the stylesheet; these
tests print the page and read the PDF Chromium writes. The board is the
invented 4x4 `TOY`. Each key idea card gets a distinct flat colour so the
PDF's drawing commands say which page it landed on, and the page's clip
rectangle gives the margins. Chromium comes from the Playwright cache
(`playwright install chromium`); a missing build fails the run, never a skip.
"""

import re
import zlib

import pytest
from guide_helpers import (
    RECORD,
    RULES,
    SIX,
    TOY,
    build_page,
    fill_entry,
    guide_file,
    key_entry,
    make_record,
    two_ideas,
)
from playwright.sync_api import sync_playwright

from sudoku_kit import guide_file as guide_file_module

A4_POINTS = (595.28, 841.89)
MARGIN_POINTS = 15 / 25.4 * 72
CARDS = 5
# step 2 takes 4 off r1c1
SUPPOSE = {"assume": {"cell": "r1c1", "digit": 4}, "forces": [], "breaks": ["r1c2"]}
A4_CONTENT_PX = (680, 1009)  # the printable box at 96 dpi, 15 mm margins
OLD_GRID_PX = 16 * 16  # the fixed 16rem width #171 replaced
LONG_WORDS = tuple(("Because the pair must differ. " * 13).strip() for _ in range(3))
CLIP = re.compile(rb"([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) re\nW\* n")
FILL = re.compile(rb"([\d.]+) ([\d.]+) ([\d.]+) rg")


def _card_colour(k):
    return (k * 20, 0, 0)


def _guide_html():
    # card 2 argues by supposition with three long paragraphs: the tallest card shape (#173)
    entries = [
        key_entry(
            k,
            k,
            **({"supposition": SUPPOSE, "paragraphs": LONG_WORDS} if k == 2 else {}),
        )
        for k in (1, 2, 3, 4)
    ] + [fill_entry(5, 5), key_entry(6, 6)]
    return build_page(TOY, make_record(*SIX), guide_file(*entries))


def _tint_cards(page):
    rules = "".join(
        f"section.key:nth-of-type({k}) {{ background: rgb{_card_colour(k)} !important }}"
        for k in range(1, CARDS + 1)
    )
    return page.replace("</head>", f"<style>{rules}</style></head>")


@pytest.fixture(scope="module", autouse=True)
def chain_unchecked_for_module():
    """These tests draw made-up suppositions: skip the chain check."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(guide_file_module, "_check_chain", lambda *args: None)
        yield


@pytest.fixture(scope="module")
def chromium():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


_DISPLAYS = (
    "() => [...document.querySelectorAll('details')]"
    ".map(d => getComputedStyle(d).display)"
)


@pytest.fixture(scope="module")
def printed(chromium):
    """(the PDF, each `details` display on screen, each one in print)."""
    page = chromium.new_page()
    page.set_content(_tint_cards(_guide_html()))
    pdf = page.pdf(prefer_css_page_size=True, print_background=True)
    on_screen = page.evaluate(_DISPLAYS)
    page.emulate_media(media="print")
    in_print = page.evaluate(_DISPLAYS)
    page.close()
    return pdf, on_screen, in_print


def _pages(pdf):
    """Each page's content stream, decompressed, in page order."""
    streams = []
    for m in re.finditer(rb"stream\r?\n(.*?)endstream", pdf, re.S):
        try:
            streams.append(zlib.decompress(m.group(1)))
        except zlib.error:
            continue
    return [s for s in streams if CLIP.search(s)]


def _cards_on(stream):
    """The numbers of the tinted cards a page draws."""
    wanted = {_card_colour(k): k for k in range(1, CARDS + 1)}
    found = set()
    for m in FILL.finditer(stream):
        rgb = tuple(round(float(v) * 255) for v in m.groups())
        if rgb in wanted:
            found.add(wanted[rgb])
    return found


def test_the_guide_prints_on_an_a4_page_with_15mm_margins(printed):
    pdf, _, _ = printed
    box = [
        float(v)
        for v in re.search(rb"/MediaBox \[0 0 ([\d.]+) ([\d.]+)\]", pdf).groups()
    ]
    assert box == pytest.approx(A4_POINTS, abs=0.5)
    pages = _pages(pdf)
    # every page was read: a clip this reader misses must fail here, not pass
    assert len(pages) == len(re.findall(rb"/Type\s*/Page\b", pdf)) >= 1
    for stream in pages:
        # the page's content is drawn under a .24 scale, in 1/.24-point units
        x, y, width, height = (float(v) * 0.24 for v in CLIP.search(stream).groups())
        assert x == pytest.approx(MARGIN_POINTS, abs=0.5)
        assert y == pytest.approx(MARGIN_POINTS, abs=0.5)
        assert width == pytest.approx(A4_POINTS[0] - 2 * MARGIN_POINTS, abs=0.5)
        assert height == pytest.approx(A4_POINTS[1] - 2 * MARGIN_POINTS, abs=0.5)


def test_two_cards_share_a_page_when_they_fit(printed):
    pages = _pages(printed[0])
    assert len(pages) >= 2
    assert max(len(_cards_on(p)) for p in pages) >= 2


def test_no_card_is_split_across_pages(printed):
    pages = [_cards_on(p) for p in _pages(printed[0])]
    assert set().union(*pages) == set(range(1, CARDS + 1))
    for k in range(1, CARDS + 1):
        assert sum(k in on for on in pages) == 1, f"card {k} is on several pages"


def test_collapsed_lists_show_on_screen_and_vanish_in_print(printed):
    _, on_screen, in_print = printed
    assert on_screen and set(on_screen) != {"none"}
    assert set(in_print) == {"none"}


_GRID_WIDTHS = (
    "() => [...document.querySelectorAll('section.key')].map(card => ({"
    "row: card.querySelector('.grids').getBoundingClientRect().width,"
    "gap: parseFloat(getComputedStyle(card.querySelector('.grids')).columnGap),"
    "images: [...card.querySelectorAll('img.grid')]"
    ".map(img => img.getBoundingClientRect().width)}))"
)


@pytest.mark.parametrize("media", ["screen", "print"])
def test_each_key_idea_grid_is_half_the_card_width_less_the_gap(chromium, media):
    """#171: before, after and a supposition's grid each take half the row's
    width less the gap, so a row of centre marks stays readable."""
    guide = two_ideas(supposition=SUPPOSE)
    width, height = A4_CONTENT_PX
    page = chromium.new_page(viewport={"width": width, "height": height})
    page.set_content(build_page(RULES, RECORD, guide))
    page.emulate_media(media=media)
    cards = page.evaluate(_GRID_WIDTHS)
    page.close()

    assert [len(c["images"]) for c in cards] == [3, 2]
    for card in cards:
        half = (card["row"] - card["gap"]) / 2
        assert card["images"] == pytest.approx([half] * len(card["images"]), abs=1)
        assert half > OLD_GRID_PX


_SUPPOSE_ROW = (
    "() => { const card = document.querySelector('section.key');"
    "const box = el => el.getBoundingClientRect();"
    "return {card: box(card).height,"
    "grid: box(card.querySelector('.suppose img.grid')),"
    "text: box(card.querySelector('.text'))}; }"
)


@pytest.mark.parametrize("media", ["screen", "print"])
def test_a_supposition_grid_sits_beside_the_words_and_a_long_card_fits_a_page(
    chromium, media
):
    """#173: the words sit beside the supposition grid, top-aligned with it,
    so three long paragraphs no longer push the card past one A4 page."""
    guide = guide_file(
        fill_entry(1, 1),
        key_entry(2, 4, paragraphs=LONG_WORDS, explains=[2, 3], supposition=SUPPOSE),
        key_entry(5, 5),
        fill_entry(6, 6),
    )
    width, height = A4_CONTENT_PX
    page = chromium.new_page(viewport={"width": width, "height": height})
    page.set_content(build_page(RULES, RECORD, guide))
    page.emulate_media(media=media)
    row = page.evaluate(_SUPPOSE_ROW)
    page.close()

    assert row["text"]["left"] >= row["grid"]["right"]
    assert row["text"]["top"] == pytest.approx(row["grid"]["top"], abs=1)
    if media == "print":  # screen padding is larger, and only print owes one page
        assert row["card"] <= height
