"""The reader for SudokuPad puzzle links: https://sudokupad.app/<form><body>

`read_puzzle` returns the puzzle JSON that a link, a short id, a bare encoded
string or a file holding one stands for. `decode` takes the encoded string and
returns a `Decoded`: the puzzle and the `form` (`scl`, `ctc`, `fpuzzles` or
`fpuz`) the link carried. Both name the input in the `ValueError` they raise.

The reader itself lives in `sudokupad_render.codec`, its one home; this module
re-exports its public names so callers import them from here. A missing node or
recording is a `RuntimeError`, the environment's, never a bad link. The
recording is the HAR file at `$SUDOKUPAD_HAR`, else
`${XDG_CACHE_HOME:-~/.cache}/sudokupad-scripts/live/sudokupad.har` (`default_har`).
"""

import os
from pathlib import Path

from sudokupad_render.codec import (
    ENCODED_PREFIXES,
    FETCH_TIMEOUT_SECONDS,
    Decoded,
    decode,
    encoded_string,
    link_token,
)

__all__ = [
    "ENCODED_PREFIXES",
    "FETCH_TIMEOUT_SECONDS",
    "Decoded",
    "decode",
    "default_har",
    "encoded_string",
    "link_token",
    "read_puzzle",
]


def default_har():
    """Where the recording of SudokuPad's app is read from."""
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return os.environ.get("SUDOKUPAD_HAR") or str(
        Path(cache) / "sudokupad-scripts" / "live" / "sudokupad.har"
    )


def read_puzzle(source):
    """The puzzle JSON that `source` stands for: a short id, a SudokuPad URL
    (a `?setting-…` query is dropped, a `?puzzle=scl…` one decodes offline), an
    `scl…`/`ctc…`/`fpuzzles…`/`fpuz…` string, or a `.scl`/`.txt` file holding one of those."""
    return decode(encoded_string(source), source).puzzle
