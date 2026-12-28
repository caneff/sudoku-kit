"""Every refusal of a guide file, pinned on the made-up board `TOY`."""

import pytest
from guide_helpers import (
    PUZZLE,
    SIX,
    SUBSET_STEPS,
    TOY,
    build_page,
    make_record,
    make_step,
    toy_page,
    write_guide,
)
from guide_helpers import fill_entry as _fill
from guide_helpers import guide_file as _guide
from guide_helpers import key_entry as _key

from sudoku_kit.solve_guide import main


@pytest.mark.parametrize(
    ("entries", "cause"),
    [
        ([_fill(1, 2), _key(4, 6)], r"skips step 3"),
        ([_key(1, 3), _fill(3, 6)], r"repeats step 3"),
        ([_fill(1, 2), _fill(5, 6), _key(3, 4)], r"out of order.*steps 3-4"),
        ([_key(1, 5)], r"skips step 6"),
        ([_key(1, 7)], r"step 7.*6 steps"),
        (
            [_key(1, 2, break_in=True), _key(3, 6, break_in=True)],
            r"entries 1 and 2.*break-in",
        ),
        ([_key(3, 2), _fill(1, 6)], r"entry 1.*first 3.*after.*last 2"),
    ],
    ids=["skip", "repeat", "reorder", "short", "past-end", "two-break-ins", "backward"],
)
def test_a_guide_file_that_does_not_fit_the_record_is_refused_naming_why(
    entries, cause
):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SIX), _guide(*entries))


@pytest.mark.parametrize(
    ("guide", "cause"),
    [
        ([], r"not a JSON object"),
        ({"entries": []}, r"version.*1"),
        ({"version": 2, "entries": []}, r"version 2.*1"),
        ({"version": True, "entries": []}, r"version True.*1"),
        ({"version": 1.0, "entries": []}, r"version 1\.0.*1"),
        ({"version": 1}, r"entries"),
        (
            _guide(_fill(1, 6)) | {"titel": "x", "entires": []},
            r"guide file.*unknown fields \['entires', 'titel'\]",
        ),
        ({"version": 1, "entires": []}, r"unknown fields \['entires'\]"),
        (_guide({"type": "note", "first": 1, "last": 6}), r"entry 1.*type 'note'"),
        (_guide(_fill(1, 6) | {"heading": "x"}), r"entry 1.*heading"),
        (_guide(_key(1, 6) | {"paragraphs": "one"}), r"entry 1.*paragraphs"),
        (_guide({"type": "fill", "first": 1, "last": 6}), r"entry 1.*sentence"),
        (_guide(_fill("1", 6)), r"entry 1.*first"),
    ],
    ids=[
        "not-object",
        "no-version",
        "wrong-version",
        "bool-version",
        "float-version",
        "no-entries",
        "unknown-top-field",
        "misspelt-entries",
        "bad-type",
        "unknown-field",
        "bad-paragraphs",
        "missing-sentence",
        "bad-first",
    ],
)
def test_a_malformed_guide_file_is_refused_naming_the_field(guide, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SIX), guide)


def test_a_guide_file_that_is_not_json_is_refused_before_anything_is_written(
    tmp_path, capsys
):
    path = tmp_path / "guide.json"
    path.write_text("{not json")
    out = tmp_path / "out"

    assert (
        main(
            [
                str(PUZZLE),
                str(out),
                "--guide",
                str(path),
                "--grids",
                str(tmp_path / "g"),
            ]
        )
        == 2
    )
    assert "guide.json" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    ("guide", "named"),
    [
        ({"version": 2, "entries": []}, "version 2"),
        ({"version": 1, "entries": [], "titel": "x"}, "unknown fields ['titel']"),
    ],
    ids=["version", "top-level-field"],
)
def test_a_guide_file_of_the_wrong_shape_is_refused_before_the_search(
    tmp_path, capsys, guide, named
):
    path = write_guide(tmp_path, guide)
    out = tmp_path / "out"

    assert (
        main(
            [
                str(PUZZLE),
                str(out),
                "--guide",
                str(path),
                "--grids",
                str(tmp_path / "g"),
            ]
        )
        == 2
    )
    assert named in capsys.readouterr().err
    assert not out.exists()


def test_a_guide_file_that_skips_a_step_is_refused_and_no_guide_is_written(
    tmp_path, capsys
):
    path = write_guide(tmp_path, _guide(_fill(2, 2)))
    out = tmp_path / "out"

    code = main(
        [
            *[str(PUZZLE), str(out), "--max-steps", "2"],
            *["--guide", str(path), "--grids", str(tmp_path / "g")],
        ]
    )

    assert code == 2
    assert "skips step 1" in capsys.readouterr().err
    assert not (out / "guide.html").exists()
    assert (out / "steps.json").exists()


def test_unexplained_steps_after_an_ideas_first_explained_step_are_accepted():
    toy_page(SUBSET_STEPS, _key(1, 3, explains=[1]))


@pytest.mark.parametrize(
    ("entry", "cause"),
    [
        (_key(1, 3, explains=[4]), r"entry 1.*step 4.*outside.*steps 1-3"),
        (_key(2, 3, explains=[1]), r"entry 1.*step 1.*outside.*steps 2-3"),
        (_key(1, 3, explains=[2, 2]), r"entry 1.*repeats step 2"),
        (_key(1, 3, explains="1"), r"entry 1.*explains.*list"),
        (_key(1, 3, explains=[]), r"entry 1.*explains.*empty"),
        (
            _key(1, 3, explains=[2, 3]),
            r"entry 1.*key idea.*first explained step is 2.*are fill",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "r5c1"}]),
            r"entry 1.*mark 1.*r5c1.*outside the grid",
        ),
        (
            _key(1, 3, marks=[{"type": "arrow", "from": "r1c1", "to": "r1c9"}]),
            r"entry 1.*mark 1.*r1c9.*outside the grid",
        ),
        (
            _key(1, 3, marks=[{"type": "star", "cell": "r1c1"}]),
            r"entry 1.*mark 1.*type 'star'",
        ),
        (
            _key(1, 3, marks=[{"type": "label", "cell": "r1c1"}]),
            r"entry 1.*mark 1.*text",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "x"}]),
            r"entry 1.*mark 1 cell.*'x'",
        ),
        (
            _key(1, 3, marks=[{"type": "circle", "cell": "r1c1", "colour": "red"}]),
            r"entry 1.*mark 1.*unknown fields.*colour",
        ),
    ],
    ids=[
        "past-run",
        "before-run",
        "repeated",
        "not-a-list",
        "empty",
        "fill-before-first-explained",
        "circle-outside",
        "arrow-outside",
        "unknown-type",
        "label-no-text",
        "not-a-cell-name",
        "unknown-mark-field",
    ],
)
def test_a_bad_explained_step_or_mark_is_refused_naming_its_cause(entry, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(TOY, make_record(*SUBSET_STEPS), _guide(entry))


def _suppose(assume=("r1c1", 4), forces=(("r1c2", 3), ("r2c2", 2)), breaks=("r2c1",)):
    return {
        "assume": {"cell": assume[0], "digit": assume[1]},
        "forces": [{"cell": c, "digit": d} for c, d in forces],
        "breaks": list(breaks),
    }


@pytest.mark.parametrize(
    ("supposition", "cause"),
    [
        ("r1c1", r"entry 1.*supposition.*object"),
        ({"assume": {"cell": "r1c1", "digit": 4}}, r"entry 1.*supposition.*no"),
        (
            {**_suppose(), "extra": 1},
            r"entry 1.*supposition.*unknown fields.*extra",
        ),
        (_suppose(assume=("r9c1", 4)), r"entry 1.*r9c1.*outside the grid"),
        (_suppose(assume=("r1c1", 9)), r"entry 1.*digit 9"),
        (_suppose(forces=(("r1c9", 1),)), r"entry 1.*r1c9.*outside the grid"),
        (_suppose(breaks=("r7c7",)), r"entry 1.*r7c7.*outside the grid"),
        (_suppose(breaks=()), r"entry 1.*breaks.*empty"),
    ],
    ids=[
        "not-object",
        "missing",
        "unknown",
        "assume-outside",
        "digit-range",
        "force-outside",
        "break-outside",
        "no-break",
    ],
)
def test_a_malformed_supposition_is_refused_naming_its_cause(supposition, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(
            TOY,
            make_record(*SUBSET_STEPS[:1]),
            _guide(_key(1, 1, supposition=supposition)),
        )


# TOY with a solution that keeps its three dots: 1-2 and 2-1 consecutive,
# 2-1 doubled.
SOLVED_TOY = TOY | {
    "solution": [[1, 2, 3, 4], [3, 4, 1, 2], [4, 3, 2, 1], [2, 1, 4, 3]]
}


def _early(*removals):
    return [{"cell": cell, "digits": list(digits)} for cell, digits in removals]


@pytest.mark.parametrize(
    ("entries", "rules", "cause"),
    [
        (
            [_key(1, 1, early_removals=_early(("r1c2", [2])))],
            SOLVED_TOY,
            r"key idea 1 \(entry 1\).*2 from r1c2.*2 is the solution digit",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c1", [4])))],
            SOLVED_TOY,
            r"key idea 1.*4 from r1c1.*not a candidate",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c2", [4]), ("r1c2", [4])))],
            SOLVED_TOY,
            r"key idea 1.*4 from r1c2.*not a candidate",
        ),
        (
            [
                _key(1, 1, early_removals=_early(("r2c1", [4]))),
                _fill(2, 2),
                _key(3, 3, early_removals=_early(("r2c1", [4]))),
            ],
            SOLVED_TOY,
            r"key idea 2 \(entry 3\).*4 from r2c1.*not a candidate",
        ),
        (
            [_key(1, 1, early_removals=_early(("r1c2", [4])))],
            TOY,
            r"key idea 1.*4 from r1c2.*solution digit there is not known",
        ),
    ],
    ids=["solution-digit", "not-a-candidate", "twice", "earlier-idea", "no-solution"],
)
def test_an_early_removal_that_does_not_hold_is_refused_naming_it(
    entries, rules, cause
):
    with pytest.raises(ValueError, match=cause):
        build_page(
            rules, make_record(*SUBSET_STEPS[: entries[-1]["last"]]), _guide(*entries)
        )


def test_an_early_removal_the_record_solves_is_checked_against_the_record():
    steps = [*SUBSET_STEPS[:1], make_step(["white-a"], (0, 1), [2])]
    guide = _guide(_key(1, 1, early_removals=_early(("r1c2", [2]))), _fill(2, 2))

    with pytest.raises(ValueError, match=r"2 is the solution digit"):
        build_page(TOY, make_record(*steps), guide)


@pytest.mark.parametrize(
    ("removals", "cause"),
    [
        ("r1c2", r"entry 1's early_removals is not a list"),
        (["r1c2"], r"entry 1's early removal 'r1c2'.*cell and its digits"),
        ([{"cell": "r1c2", "digit": 4}], r"entry 1's early removal.*cell and"),
        (_early(("r5c1", [4])), r"entry 1.*r5c1.*outside the grid"),
        (_early(("r1c2", [])), r"entry 1.*r1c2 has no digits"),
        (_early(("r1c2", [5])), r"entry 1.*digit 5 for r1c2, not 1-4"),
    ],
    ids=["not-a-list", "not-object", "wrong-field", "outside", "empty", "range"],
)
def test_a_malformed_early_removal_is_refused_naming_its_cause(removals, cause):
    with pytest.raises(ValueError, match=cause):
        build_page(
            SOLVED_TOY,
            make_record(*SUBSET_STEPS[:1]),
            _guide(_key(1, 1, early_removals=removals)),
        )
