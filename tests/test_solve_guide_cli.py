"""The solve-guide command line's refusals of an input and their exit codes."""

import json

import pytest
from import_helpers import _import_only

from sudoku_kit.solve_guide import main


def test_a_json_file_that_is_neither_a_puzzle_nor_a_rules_file_is_refused(
    tmp_path, capsys
):
    source = tmp_path / "other.json"
    source.write_text(json.dumps({"hello": 1}))
    assert _import_only([str(source), str(tmp_path / "out")]) == 2
    assert str(source) in capsys.readouterr().err


@pytest.mark.parametrize("name", ["puzzle.txt", "puzzle.scl"])
@pytest.mark.parametrize("content", [None, b"scl\xff\xfe"], ids=["missing", "not-utf8"])
def test_a_link_file_that_cannot_be_read_exits_2_naming_it(
    name, content, tmp_path, capsys
):
    path = tmp_path / name
    if content is not None:
        path.write_bytes(content)

    assert main([str(path), str(tmp_path / "out")]) == 2
    assert f"cannot read {path}" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_short_link_fetch_that_times_out_still_exits_5(tmp_path, monkeypatch, capsys):
    def time_out(url, timeout=None):
        raise TimeoutError

    monkeypatch.setattr("urllib.request.urlopen", time_out)

    assert main(["og8j5c3tiw", str(tmp_path / "out")]) == 5
    assert "og8j5c3tiw" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
