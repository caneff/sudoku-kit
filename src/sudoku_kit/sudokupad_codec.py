"""The reader for SudokuPad puzzle links: https://sudokupad.app/<form><body>

`read_puzzle` returns the puzzle JSON that a link, a short id, a bare encoded
string or a file holding one stands for. `decode` takes the encoded string and
returns a `Decoded`: the puzzle and the `form` (`scl`, `ctc`, `fpuzzles` or
`fpuz`) the link carried. Both name the input in the `ValueError` they raise.

The reader itself lives in `sudokupad_render.codec`, its one home; this module
re-exports its public names so callers import them from here. A missing node or
recording is a `RuntimeError`, the environment's, never a bad link. A `ctc` or
f-puzzles body runs in `node` over the recording of SudokuPad's app, which
render's loader finds through a `sudokupad-scripts` checkout (with `npm
install`) in a directory above the installed package.
"""

from sudokupad_render import render_real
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
    """The recording of SudokuPad's app, by the rule render's loader follows
    (`$SUDOKUPAD_HAR`, else sudokupad-scripts' shared file). Only the tests read
    it, to skip when it is missing."""
    return str(render_real.default_har())


def read_puzzle(source):
    """The puzzle JSON that `source` stands for: a short id, a SudokuPad URL
    (a `?setting-…` query is dropped, a `?puzzle=scl…` one decodes offline), an
    `scl…`/`ctc…`/`fpuzzles…`/`fpuz…` string, or a `.scl`/`.txt` file holding one of those."""
    return decode(encoded_string(source), source).puzzle
