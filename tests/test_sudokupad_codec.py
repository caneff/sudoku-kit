"""The SudokuPad link reader: every link form decodes to the puzzle JSON that
the SudokuPad loader produced for the same link (`tests/sudokupad/*.json`, one
golden per fixture link; the links are made-up puzzles). The reader itself is
`sudokupad_render`'s, and its own tests cover it there."""

import contextlib
import io
import json
import subprocess
from pathlib import Path

import pytest
from link_helpers import needs_app
from lzstring import LZString

from sudoku_kit import sudokupad_codec

FIXTURES = Path(__file__).parent / "sudokupad"
HAR = Path(sudokupad_codec.default_har())
GOLDEN = [
    "scl-with-solution",
    "ctc-link",
    "fpuz-link",
    "fpuzzles-link",
    "compact-link",
]
# The forms that need no loader: SudokuPad's own scl body is plain JSON.
PLAIN = {"lines": [{"color": "#000f", "thickness": 1, "d": "M0 0 L1 1"}]}


def link(name):
    return (FIXTURES / f"{name}.txt").read_text().strip()


def golden(name):
    return json.loads((FIXTURES / f"{name}.json").read_text())


def scl(puzzle):
    return "scl" + LZString().compressToBase64(
        json.dumps(puzzle, separators=(",", ":"))
    )


def serve(monkeypatch, payload):
    seen = []

    def fake(url, timeout=None):
        seen.append((url, timeout))
        return contextlib.closing(io.BytesIO(payload.encode()))

    monkeypatch.setattr("urllib.request.urlopen", fake)
    return seen


def test_a_scl_link_with_a_stored_solution_decodes_without_node(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("node was started")

    monkeypatch.setattr(subprocess, "run", refuse)
    want = golden("scl-with-solution")

    got = sudokupad_codec.decode(link("scl-with-solution"), "src")

    assert got == (want["puzzle"], want["form"])
    assert got.puzzle["metadata"]["solution"].startswith("6712")


@needs_app
@pytest.mark.parametrize("name", GOLDEN)
def test_every_fixture_link_decodes_to_its_golden_json(name):
    want = golden(name)

    got = sudokupad_codec.decode(link(name), name)

    assert got.puzzle == want["puzzle"] and got.form == want["form"]


@needs_app
@pytest.mark.parametrize("name", GOLDEN)
def test_read_puzzle_takes_a_url_a_query_url_a_bare_string_and_a_file(name, tmp_path):
    want = golden(name)["puzzle"]
    text = link(name)
    (tmp_path / "p.scl.txt").write_text(text + "\n")
    (tmp_path / "p.txt").write_text(text + "\n")
    (tmp_path / "p.scl").write_text(text + "\n")

    for source in (
        text,
        f"https://sudokupad.app/{text}",
        f"https://sudokupad.app/?puzzle={text}",
        str(tmp_path / "p.scl.txt"),
        str(tmp_path / "p.txt"),
        str(tmp_path / "p.scl"),
    ):
        assert sudokupad_codec.read_puzzle(source) == want, source


def test_a_short_link_on_www_is_resolved_with_one_get_of_the_api(monkeypatch):
    seen = serve(monkeypatch, scl(PLAIN))

    got = sudokupad_codec.read_puzzle("https://www.sudokupad.app/some/path/og8j5c3tiw")

    assert got == PLAIN
    assert seen == [
        (
            "https://sudokupad.app/api/puzzle/og8j5c3tiw",
            sudokupad_codec.FETCH_TIMEOUT_SECONDS,
        )
    ]


SHARED_HAR = Path("sudokupad-scripts") / "live" / "sudokupad.har"


@pytest.mark.parametrize(
    "xdg, cache_home", [("xdg", "xdg"), (None, ".cache"), ("", ".cache")]
)
def test_the_default_recording_is_the_shared_one_in_the_cache_home(
    xdg, cache_home, tmp_path, monkeypatch
):
    monkeypatch.delenv("SUDOKUPAD_HAR", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    if xdg is None:
        monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    else:
        monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / xdg) if xdg else "")

    assert sudokupad_codec.default_har() == str(tmp_path / cache_home / SHARED_HAR)


def test_sudokupad_har_wins_over_the_cache_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("SUDOKUPAD_HAR", str(tmp_path / "mine.har"))

    assert sudokupad_codec.default_har() == str(tmp_path / "mine.har")
