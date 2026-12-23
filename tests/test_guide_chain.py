"""A supposition's forcing chain is checked by propagation (#190): each forced
digit must follow from the assumed digit and the forced digits before it, and
the chain must reach a contradiction at every `breaks` cell.

Two boards: `BOARD`, the invented one the command line searches, whose step
record the search writes, and `TOY` with its made-up record `SIX`, whose
white dot r1c1-r1c2 gives a link and whose grid has no contradiction.

Blind to: the guide's drawing (`test_guide_marks.py`) and to a supposition on
a real puzzle's long chain, whose propagation time is only as fast as CP-SAT.
"""

import json

import pytest
from guide_helpers import (
    BOARD,
    RECORD,
    RULES,
    fill_entry,
    guide_for,
    guided,
    key_entry,
    make_record,
    make_step,
    two_ideas,
)
from guide_helpers import guide_file as guide_file_of

from sudoku_kit import guide_file, step_prover
from sudoku_kit.solve_guide import main


@pytest.fixture(scope="module")
def record(tmp_path_factory):
    """The step record of the invented `BOARD`, searched once."""
    tmp = tmp_path_factory.mktemp("chain")
    (tmp / "board.json").write_text(json.dumps(BOARD))
    assert main([str(tmp / "board.json"), str(tmp / "out")]) == 0
    return json.loads((tmp / "out" / "steps.json").read_text())


def _supposing(record, **changes):
    """`guide_for`'s guide with its supposition's fields replaced: it assumes
    1 in r3c1, which row 3's black dot and column 1 rule out."""
    guide = guide_for(record)
    guide["entries"][1]["supposition"] |= changes
    return guide


def _force(cell, digit):
    return {"cell": cell, "digit": digit}


def test_a_chain_that_follows_by_propagation_passes(record):
    forces = [_force("r1c1", 2), _force("r2c1", 3)]
    guide = _supposing(record, forces=forces)

    checked = guide_file.check(BOARD, record, guide)

    assert checked["entries"][1]["supposition"]["forces"] == [
        ((0, 0), 2),
        ((1, 0), 3),
    ]


def test_an_empty_forces_passes_when_the_assumed_digit_alone_clashes(record):
    guide_file.check(BOARD, record, _supposing(record, forces=[]))


def test_a_link_that_does_not_follow_is_refused_naming_its_position(record):
    # r1c1 is 2 after the assumption, so 2 follows; r2c2 is not 1
    guide = _supposing(record, forces=[_force("r1c1", 2), _force("r2c2", 1)])

    with pytest.raises(ValueError, match=r"key idea 1.*link 2, 1 in r2c2"):
        guide_file.check(BOARD, record, guide)


def test_a_first_link_that_does_not_follow_is_refused(record):
    guide = _supposing(record, forces=[_force("r1c1", 3)])

    with pytest.raises(ValueError, match=r"key idea 1.*link 1, 3 in r1c1"):
        guide_file.check(BOARD, record, guide)


def test_a_breaks_cell_outside_the_contradiction_is_refused_naming_it(record):
    guide = _supposing(record, breaks=["r3c1", "r2c4"])

    with pytest.raises(ValueError, match=r"key idea 1.*r2c4.*outside"):
        guide_file.check(BOARD, record, guide)


def test_a_breaks_cell_of_the_emptied_constraint_passes(record):
    # the black dot r3c1-r4c1 has no completion: both its cells are emptied
    guide_file.check(BOARD, record, _supposing(record, breaks=["r4c1"]))


def test_a_chain_that_reaches_no_contradiction_is_refused():
    # the white dot r1c1-r1c2 gives r1c2 = 3, and nothing clashes on TOY
    suppose = {
        "assume": {"cell": "r1c1", "digit": 4},
        "forces": [_force("r1c2", 3)],
        "breaks": ["r1c2"],
    }

    with pytest.raises(ValueError, match=r"key idea 1.*no contradiction"):
        guide_file.check(RULES, RECORD, two_ideas(supposition=suppose))


def test_a_chain_given_by_an_earlier_step_is_a_constraint_of_the_propagation():
    # step 1 gives r1c1 < r1c2, so 4 in r1c1 empties r1c2; without it the white
    # dot only makes r1c2 3 (no clash)
    chain = {"claim": {"chain": [[0, 0], [0, 1]]}, "named": [], "hard": False}
    record = make_record(chain, make_step(["row 1"], (0, 0), [1, 2, 3]))
    suppose = {"assume": {"cell": "r1c1", "digit": 4}, "forces": [], "breaks": ["r1c2"]}
    guide = guide_file_of(fill_entry(1, 1), key_entry(2, 2, supposition=suppose))

    guide_file.check(RULES, record, guide)


def test_a_supposition_the_solver_cannot_settle_is_refused_as_unchecked(record):
    with pytest.raises(TimeoutError, match=r"key idea 1.*unchecked"):
        guide_file.check(BOARD, record, guide_for(record), proof_limit=0.0)


def test_the_command_exits_5_when_the_chain_check_hits_the_proof_limit(
    tmp_path, capsys, monkeypatch
):
    out = tmp_path / "out"
    board = tmp_path / "board.json"
    board.write_text(json.dumps(BOARD))
    assert main([str(board), str(out)]) == 0
    record = json.loads((out / "steps.json").read_text())
    guide = tmp_path / "guide.json"
    guide.write_text(json.dumps(guide_for(record)))
    capsys.readouterr()
    limits = []

    def spent(*args, time_limit, **kwargs):
        limits.append(time_limit)
        raise TimeoutError("CP-SAT hit the limit")

    monkeypatch.setattr(step_prover, "settle", spent)
    argv = [str(board), str(out), "--guide", str(guide), "--proof-limit", "7.5"]
    assert guided(main, argv, tmp_path / "grids") == 5

    assert limits == [7.5]
    assert "key idea 1's supposition is unchecked" in capsys.readouterr().err
    assert not (out / "guide.html").exists()


def test_the_command_refuses_a_chain_that_does_not_follow(tmp_path, capsys):
    out = tmp_path / "out"
    board = tmp_path / "board.json"
    board.write_text(json.dumps(BOARD))
    assert main([str(board), str(out)]) == 0
    record = json.loads((out / "steps.json").read_text())
    guide = tmp_path / "guide.json"
    guide.write_text(json.dumps(_supposing(record, forces=[_force("r2c2", 1)])))
    capsys.readouterr()

    argv = [str(board), str(out), "--guide", str(guide)]
    assert guided(main, argv, tmp_path / "grids") == 2

    assert "key idea 1's supposition link 1, 1 in r2c2" in capsys.readouterr().err
    assert not (out / "guide.html").exists()
