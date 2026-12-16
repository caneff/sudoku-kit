"""The import boundaries in `pyproject.toml`, checked by import-linter.

A module whose name starts with an underscore is private to its parent package.
Each test lints a copy of the tree, so a deliberate breaking import never
touches the real one.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]


@pytest.fixture
def tree(tmp_path):
    ignore = shutil.ignore_patterns("__pycache__")
    for name in ("src", "tests"):
        shutil.copytree(ROOT / name, tmp_path / name, ignore=ignore)
    shutil.copy(ROOT / "pyproject.toml", tmp_path)
    return tmp_path


def lint(tree):
    """Run `lint-imports` on `tree`, which shadows the installed package."""
    done = subprocess.run(
        [str(Path(sys.executable).with_name("lint-imports")), "--no-cache"],
        cwd=tree,
        env={**os.environ, "PYTHONPATH": str(tree / "src")},
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    return done.returncode, done.stdout + done.stderr


def append_line(path, line):
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as file:
        file.write(f"\n{line}\n")


def test_the_tree_as_it_stands_keeps_the_contract(tree):
    code, output = lint(tree)
    assert code == 0, output
    assert "1 kept, 0 broken" in output


def test_a_private_module_imported_from_outside_its_package_breaks_it(tree):
    package = tree / "src" / "sudoku_kit" / "probe"
    append_line(package / "__init__.py", "")
    append_line(package / "_secret.py", "")
    append_line(
        tree / "src" / "sudoku_kit" / "solve_guide.py",
        "from sudoku_kit.probe import _secret",
    )
    code, output = lint(tree)
    assert code == 1, output
    assert "sudoku_kit.solve_guide -> sudoku_kit.probe._secret" in output


def test_a_test_importing_a_private_module_breaks_it(tree):
    append_line(
        tree / "tests" / "test_cell_list.py", "from sudoku_kit import _guide_state"
    )
    code, output = lint(tree)
    assert code == 1, output
    assert "tests.test_cell_list -> sudoku_kit._guide_state" in output
