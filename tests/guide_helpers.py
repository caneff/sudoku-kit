"""What the guide tests share: `TOY`, a made-up 4x4 board with three dots,
and the builders of a step and a step record on it written by hand; `RULES`
and `RECORD`, `TOY` with its solution and the record `SIX`; `BOARD`, an
invented 4x4 board the command line searches, with `guide_for`, a guide file
for its record; made-up PNGs and the page built from them."""

import json
import struct
import zlib

from sudoku_kit import guide_grids, guide_html, guide_overlay, step_search

TOY = {
    "size": 4,
    "regions": [
        [[0, 0], [0, 1], [1, 0], [1, 1]],
        [[0, 2], [0, 3], [1, 2], [1, 3]],
        [[2, 0], [2, 1], [3, 0], [3, 1]],
        [[2, 2], [2, 3], [3, 2], [3, 3]],
    ],
    "givens": [],
    "clues": [
        {
            "id": "white-a",
            "rule": "difference",
            "cells": [[0, 0], [0, 1]],
            "values": [1],
        },
        {
            "id": "white-b",
            "rule": "difference",
            "cells": [[2, 2], [2, 3]],
            "values": [1],
        },
        {"id": "black-a", "rule": "ratio", "cells": [[3, 0], [3, 1]], "values": [2]},
    ],
}


def cell_name(cell):
    return f"r{cell[0] + 1}c{cell[1] + 1}"


def make_step(named, cell, digits):
    """A made-up step on the 4x4 `TOY`: the cell keeps `digits`."""
    return {
        "claim": {"cell": list(cell), "digits": digits},
        "named": named,
        "hard": len(named) > 3,
        "by": "search",
    }


def make_record(*steps):
    return {"steps": list(steps), "timeouts": [], "stuck": None}


def key_entry(first, last, heading="An idea", paragraphs=("Why it holds.",), **extra):
    return {
        "type": "key",
        "first": first,
        "last": last,
        "heading": heading,
        "paragraphs": list(paragraphs),
        **extra,
    }


def fill_entry(first, last, sentence="The grid fills on."):
    return {"type": "fill", "first": first, "last": last, "sentence": sentence}


def guide_file(*entries):
    return {"version": 1, "entries": list(entries)}


SIX = [
    make_step(["row 1"], (0, 2), [1, 2, 3]),
    make_step(["white-a"], (0, 0), [1, 2, 3]),
    make_step(["row 2", "column 3"], (1, 2), [1, 2]),
    make_step(["black-a"], (3, 0), [1, 2, 4]),
    make_step(["white-b"], (2, 2), [1, 2, 3]),
    make_step(["white-b", "row 3", "column 3", "region 4"], (2, 3), [2, 3]),
]


def png(shade=0, size=8):
    """A made-up square PNG of one grey `shade`, built by hand: a real image
    for a browser, no SudokuPad recording."""

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    rows = b"".join(b"\0" + bytes([shade]) * size for _ in range(size))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 0, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


VIEWBOX = "-16 -16 608 608"  # a 9x9 board as SudokuPad reports it, 64 a cell
BOARD_FILE = {"top": 0, "left": 0, "cellSize": 50}


def toy_board(**changes):
    """A `guide_overlay.Board`, a 9x9 sheet at SudokuPad's default cell size."""
    return guide_overlay.Board(
        (-16.0, -16.0, 608.0, 608.0),
        **({"top": 0, "left": 0, "cell_size": 50} | changes),
    )


def build_page(rules, record, guide, image=None, board=None, base=None):
    """`guide_html.guide_page` over a made-up base image and `board`."""
    grids = guide_grids.grids(rules, record, guide)
    images = {grids["start"]["id"]: base or png(90)}
    return guide_html.guide_page(
        rules, record, grids, images, board or toy_board(), image
    )


def write_base(grids, request, shade=0, board=BOARD_FILE):
    """The three files `render_grids.py` writes for the base request."""
    (grids / f"{request['id']}.png").write_bytes(png(shade))
    (grids / f"{request['id']}.viewbox").write_text(VIEWBOX + "\n")
    (grids / "board.json").write_text(json.dumps(board) + "\n")


def guided(main, argv, grids):
    """Run the command with `--grids <grids>` the way the skill does: once for
    `grids.json`, then again with the base image, its viewBox and `board.json`.
    Returns the first run's code when it is not the missing-images exit 6."""
    flags = [*argv, "--grids", str(grids)]
    code = main(flags)
    if code != 6:
        return code
    for request in json.loads((grids / "grids.json").read_text()):
        write_base(grids, request)
    return main(flags)


BOARD = {
    "size": 4,
    "title": "Invented dots",
    "rules_text": "Normal 4x4 sudoku rules apply.\nWhite dots join consecutive digits.",
    "regions": [
        [[0, 0], [0, 1], [1, 0], [1, 1]],
        [[0, 2], [0, 3], [1, 2], [1, 3]],
        [[2, 0], [2, 1], [3, 0], [3, 1]],
        [[2, 2], [2, 3], [3, 2], [3, 3]],
    ],
    "givens": [
        {"cell": [1, 2], "digit": 1},
        {"cell": [2, 3], "digit": 3},
        {"cell": [3, 1], "digit": 3},
        {"cell": [0, 3], "digit": 4},
        {"cell": [3, 2], "digit": 2},
    ],
    "clues": [
        {
            "id": "white-top",
            "rule": "difference",
            "cells": [[0, 0], [0, 1]],
            "values": [1],
        },
        {"id": "black-left", "rule": "ratio", "cells": [[2, 0], [3, 0]], "values": [2]},
        {
            "id": "white-mid",
            "rule": "difference",
            "cells": [[2, 2], [2, 3]],
            "values": [1],
        },
    ],
    "solution": [[1, 2, 3, 4], [3, 4, 1, 2], [2, 1, 4, 3], [4, 3, 2, 1]],
}
CLUE_IDS = {clue["id"] for clue in BOARD["clues"]}


def guide_for(record):
    """A guide file for `record` as the skill would write one: fill up to the
    first step naming a clue, a break-in idea there that explains only that
    step and argues it by supposition, a second idea, then fill to the end."""
    steps = record["steps"]
    k = next(i for i, s in enumerate(steps, 1) if CLUE_IDS & set(s["named"]))
    claim = steps[k - 1]["claim"]
    state = step_search.State(BOARD)
    for step in steps[: k - 1]:
        state.apply(step_search.claim_from_json(step["claim"]))
    assumed = min(state.candidates[tuple(claim["cell"])] - set(claim["digits"]))
    cell = cell_name(claim["cell"])
    return {
        "version": 1,
        "entries": [
            {"type": "fill", "first": 1, "last": k - 1, "sentence": "Singles open it."},
            {
                "type": "key",
                "first": k,
                "last": k + 1,
                "explains": [k],
                "break_in": True,
                "heading": "The black dot",
                "paragraphs": ["The first paragraph.", "The second paragraph."],
                "marks": [{"type": "highlight", "cell": cell}],
                "supposition": {
                    "assume": {"cell": cell, "digit": assumed},
                    "forces": [],
                    "breaks": [cell],
                },
            },
            {
                "type": "key",
                "first": k + 2,
                "last": k + 3,
                "heading": "The next idea",
                "paragraphs": ["Its paragraph."],
            },
            {
                "type": "fill",
                "first": k + 4,
                "last": len(steps),
                "sentence": "It ends.",
            },
        ],
    }


RULES = TOY | {"solution": [[1, 2, 3, 4], [3, 4, 1, 2], [4, 3, 2, 1], [2, 1, 4, 3]]}
RECORD = make_record(*SIX)


def grid_cells(request):
    """{cell name: {"vl": digit, "cd" / "pm": [digits], "co": colours}} of a request's
    actions, each action applying to the cell selected before it; a cell's
    colours run together in order ("q5")."""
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
            here["co"] = here.get("co", "") + arg
        else:
            assert kind == "ds", action
    return cells


def two_ideas(**first):
    """Fill 1, an idea explaining steps 2 and 3 with unexplained step 4 after
    its move, an idea on step 5, and a fill for step 6."""
    return guide_file(
        fill_entry(1, 1),
        key_entry(2, 4, explains=[2, 3], **first),
        key_entry(5, 5),
        fill_entry(6, 6),
    )


def drawings(rules, record, guide):
    """Every grid of `guide` in page order: the drawings, not the one request
    SudokuPad is sent."""
    return guide_grids.page_order(guide_grids.grids(rules, record, guide))


def toy_drawings(guide, record=RECORD, rules=RULES):
    return drawings(rules, record, guide)
