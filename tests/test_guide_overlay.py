"""A guide grid drawn as SVG over one SudokuPad base image (#204).

`guide_overlay` turns a grid's actions and cosmetics (`guide_grids`) into SVG
marks over the base image; the positions come from the `.viewbox` and
`board.json` files `render_grids.py` writes beside the PNG. The shapes are read
back as markup, and the shading mask is checked in Chromium (Playwright cache;
a missing build fails the run).

Blind to: SudokuPad. Whether these sizes match its own PNG was measured by hand
against sudokupad-render's state renders (`docs/research/2026-12-23-svg-overlay-
build-checks.md`), not here.
"""

import base64
import json
import re
import struct
import zlib

import pytest
from guide_helpers import png, toy_board
from playwright.sync_api import sync_playwright

from sudoku_kit import guide_overlay

NO_MARKS = {"lines": [], "overlays": []}


def _grid(actions=(), lines=(), overlays=(), board=None, label="grid"):
    request = {
        "id": "x",
        "actions": list(actions),
        "cosmetics": {"lines": list(lines), "overlays": list(overlays)},
    }
    return guide_overlay.grid_svg(request, board or toy_board(), label)


def _marks(svg):
    return [
        (text, float(x), float(y), float(size))
        for x, y, size, text in re.findall(
            r'<text class="mark" x="(-?[\d.]+)" y="(-?[\d.]+)" font-size="([\d.]+)"'
            r"[^>]*>([^<]*)</text>",
            svg,
        )
    ]


def test_a_placed_digit_is_drawn_at_its_cells_centre_in_sudokupads_size():
    svg = _grid(["sl:r2c3", "vl:7", "ds"])

    assert _marks(svg) == [("7", 2 * 64 + 32, 1 * 64 + 32, 48.0)]
    assert 'fill="#1d6ae5"' in svg


def test_a_board_inside_a_ring_of_outside_cells_moves_every_mark_by_its_corner():
    actions = ["sl:r1c1", "vl:4", "ds", "sl:r0c2", "cd:1", "cd:2", "ds"]
    arrow = {
        "wayPoints": [[0.5, 0.5], [1.5, 0.5]],
        "color": "#d0342c",
        "thickness": 4,
    }
    label = {"center": [0.18, 0.5], "text": "ab", "fontSize": 12, "color": "#6a7280"}
    plain = _grid(actions, [arrow], [label])
    ringed = _grid(actions, [arrow], [label], board=toy_board(top=1, left=2))

    moved = lambda svg: [(t, x, y) for t, x, y, _ in _marks(svg)]
    assert [(t, x + 128, y + 64) for t, x, y in moved(plain)] == moved(ringed)
    assert 'points="160.00,96.00 160.00,160.00"' in ringed  # the arrow's line
    # the outside cell above the grid has row -1 in the rules file's count: it
    # sits on the sheet's first row once the corner is added
    assert ("12", 224.0, pytest.approx(34.8)) in moved(ringed)


@pytest.mark.parametrize(
    ("count", "scale"),
    [(1, 1), (5, 1), (6, 0.84), (7, 0.75), (8, 0.67), (9, 0.585)],
)
def test_centre_marks_shrink_with_their_count_and_sit_below_the_centre(count, scale):
    digits = "".join(map(str, range(1, count + 1)))
    actions = ["sl:r1c1", *(f"cd:{d}" for d in digits), "ds"]

    ((text, x, y, size),) = _marks(_grid(actions))

    assert text == digits
    assert (x, y) == (32, pytest.approx(34.8))
    assert size == pytest.approx(19.2 * scale, abs=0.01)


def test_overlay_marks_are_the_same_whatever_cell_size_the_puzzle_states(tmp_path):
    label = {"center": [0.5, 0.5], "text": "ab", "fontSize": 12, "color": "#6a7280"}
    arrow = {"wayPoints": [[0, 0], [0, 1]], "color": "#d0342c", "thickness": 4}
    circle = {
        "center": [0.5, 0.5],
        "width": 0.9,
        "height": 0.9,
        "rounded": True,
        "borderColor": "#d0342c",
    }
    (tmp_path / "abc.viewbox").write_text("-16 -16 608 608\n")
    drawn = {}
    for stated in (25, 50, 75, None, "absent"):
        data = {"top": 0, "left": 0} | (
            {} if stated == "absent" else {"cellSize": stated}
        )
        (tmp_path / "board.json").write_text(json.dumps(data))
        board = guide_overlay.load_board(tmp_path, "abc")
        drawn[stated] = _grid([], [arrow], [label, circle], board=board)

    assert len(set(drawn.values())) == 1
    svg = drawn[50]
    ((_, _, _, font),) = _marks(svg)
    line = float(re.search(r'<g stroke="[^"]*" stroke-width="([\d.]+)"', svg)[1])
    border = float(re.search(r'<ellipse[^>]*stroke-width="([\d.]+)"', svg)[1])
    assert (font, line, border) == pytest.approx((12 * 64 / 50, 3.49, 2.56), abs=0.02)


def test_an_arrow_is_a_line_with_two_wings_at_its_tip_and_a_circle_an_ellipse():
    arrow = {
        "wayPoints": [[1.5, 0.5], [0.5, 0.5]],  # straight up
        "color": "#d0342c",
        "thickness": 4,
        "headLength": 0.3,
    }
    circle = {
        "center": [2.5, 2.5],
        "width": 0.9,
        "height": 0.9,
        "rounded": True,
        "borderColor": "#d0342c",
    }

    svg = _grid([], [arrow], [circle])

    assert 'points="32.00,96.00 32.00,32.00"' in svg
    # wings: 19.2 units back from the tip, a quarter turn apart (0.3 of 64)
    assert 'points="45.58,45.58 32.00,32.00 18.42,45.58"' in svg
    assert re.search(r'<ellipse cx="160.00" cy="160.00" rx="27.\d+" ry="27.\d+"', svg)


def test_shading_goes_through_the_base_images_mask_and_a_second_colour_splits_the_cell():
    one = _grid(["sl:r1c1", "co:q", "ds"])
    two = _grid(["sl:r1c1", "co:q", "co:5", "ds"])

    assert f'<g mask="url(#{guide_overlay.SHADE})">' in one
    assert '<rect x="0" y="0" width="64" height="64" fill="rgb(197,224,252)"/>' in one
    assert one.count("<polygon") == 0 and two.count("<polygon") == 2
    assert "rgb(197,224,252)" in two and "rgb(241,176,246)" in two
    assert "<g mask" not in _grid(["sl:r1c1", "vl:3", "ds"])


def test_the_page_defs_hold_the_base_image_once_and_the_font_is_a_small_subset():
    board = toy_board()
    defs = guide_overlay.defs(png(5), board)
    css = guide_overlay.font_css()

    assert defs.count("data:image/png;base64,") == 1
    assert f'<image id="{guide_overlay.BASE}" x="-16" y="-16" width="608"' in defs
    assert f'<mask id="{guide_overlay.SHADE}"' in defs
    font = base64.b64decode(re.search(r"base64,([^\"]*)\"", css)[1])
    assert font[:4] == b"wOF2" and len(font) < 20_000
    assert f'font-family: "{guide_overlay.FONT}"' in css


def test_a_board_reads_the_two_files_beside_the_png(tmp_path):
    (tmp_path / "abc.viewbox").write_text("-16 -16 416 416\n")
    (tmp_path / "board.json").write_text('{"top": 1, "left": 2}\n')

    board = guide_overlay.load_board(tmp_path, "abc")

    assert board == guide_overlay.Board((-16.0, -16.0, 416.0, 416.0), 1, 2)
    assert guide_overlay.missing_files(tmp_path, ["abc", "def"]) == ["def"]
    (tmp_path / "board.json").unlink()
    assert guide_overlay.missing_files(tmp_path, ["abc", "def"]) == ["abc", "def"]


def test_an_action_it_cannot_draw_is_refused_naming_it():
    with pytest.raises(ValueError, match="pm:3"):
        _grid(["sl:r1c1", "pm:3", "ds"])


def _striped_png(size=64):
    """A made-up RGB PNG: white, with a black vertical line down its middle."""

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    row = bytearray(b"\xff" * (3 * size))
    for x in range(size // 2 - 2, size // 2 + 2):
        row[3 * x : 3 * x + 3] = b"\x00\x00\x00"
    rows = b"".join(b"\0" + bytes(row) for _ in range(size))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def test_a_cells_colour_stays_off_the_clue_line_drawn_in_the_base_image():
    """Chromium draws the page: the shaded cell is blue where the base is white
    and still black on the base's black line."""
    board = guide_overlay.Board((0.0, 0.0, 64.0, 64.0), 0, 0)
    request = {"id": "x", "actions": ["sl:r1c1", "co:q", "ds"], "cosmetics": NO_MARKS}
    page = (
        "<html><body style='margin:0'>"
        + guide_overlay.defs(_striped_png(), board)
        + guide_overlay.grid_svg(request, board, "cell").replace(
            'class="board"', 'width="64" height="64"'
        )
        + "</body></html>"
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        shot = browser.new_page(viewport={"width": 64, "height": 64})
        shot.set_content(page)
        image = base64.b64encode(shot.screenshot()).decode()
        # read the screenshot's pixels back through a canvas
        read = browser.new_page()
        pixels = read.evaluate(
            """async (data) => {
                const img = new Image();
                img.src = 'data:image/png;base64,' + data;
                await img.decode();
                const canvas = document.createElement('canvas');
                canvas.width = canvas.height = 64;
                const context = canvas.getContext('2d');
                context.drawImage(img, 0, 0);
                const at = (x, y) => [...context.getImageData(x, y, 1, 1).data];
                return {shaded: at(10, 32), line: at(32, 32)};
            }""",
            image,
        )
        browser.close()

    assert pixels["shaded"][:3] == pytest.approx((197, 224, 252), abs=3)
    assert max(pixels["line"][:3]) < 40


def test_a_colour_it_has_no_value_for_is_refused_naming_it():
    with pytest.raises(ValueError, match="'z'"):
        _grid(["sl:r1c1", "co:z", "ds"])


def test_more_than_nine_centre_marks_stay_in_numeric_order_and_keep_shrinking():
    digits = list(range(1, 13))
    actions = ["sl:r1c1", *(f"cd:{d}" for d in digits), "ds"]

    ((text, _, _, size),) = _marks(_grid(actions))

    assert text == "123456789101112"
    assert size == pytest.approx(19.2 * 0.585 * 9 / 12, abs=0.01)


@pytest.mark.parametrize("bad", ["Infinity", "NaN"])
def test_a_board_file_with_a_value_that_is_not_finite_is_refused(tmp_path, bad):
    (tmp_path / "abc.viewbox").write_text("-16 -16 416 416\n")
    data = {"top": float(bad), "left": 0}
    (tmp_path / "board.json").write_text(json.dumps(data))
    with pytest.raises(ValueError, match=r"board\.json"):
        guide_overlay.load_board(tmp_path, "abc")
