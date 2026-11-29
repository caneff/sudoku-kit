"""What the guide tests share: `TOY`, a made-up 4x4 board with three dots,
and the builders of a step and a step record on it written by hand."""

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
    import struct
    import zlib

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


def images_for(rules, record, guide):
    """{grid id: made-up PNG} for every grid request of `guide`, each its own
    shade so a page that embeds one twice or swaps two shows it."""
    from sudoku_kit import guide_grids

    ids = list(
        dict.fromkeys(r["id"] for r in guide_grids.requests(rules, record, guide))
    )
    return {grid_id: png(shade=(k * 7) % 256) for k, grid_id in enumerate(ids)}


def build_page(rules, record, guide, image=None):
    """`guide_html.guide_page` over made-up images of every grid."""
    from sudoku_kit import guide_html

    return guide_html.guide_page(
        rules, record, guide, images_for(rules, record, guide), image
    )


def guided(main, argv, grids):
    """Run the command with `--grids <grids>` the way the skill does: once for
    `grids.json`, then again with a made-up PNG for every request. Returns
    the first run's code when it is not the missing-images exit 6."""
    import json

    flags = [*argv, "--grids", str(grids)]
    code = main(flags)
    if code != 6:
        return code
    for k, request in enumerate(json.loads((grids / "grids.json").read_text())):
        (grids / f"{request['id']}.png").write_bytes(png(k))
    return main(flags)
