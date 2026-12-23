# Splitting solve-guide out of sudoku-kit

sudoku-kit stays one package. The solve-guide app (`rules_file`, `clue_rules`,
`sudokupad_import`, `step_search`, `step_prover`, the `guide_*` modules) lives
beside the shared library modules its consumers import (`cpsat`, `link_codec`,
`uniqueness`). It does not move to its own repo, a `uv` workspace member, or
behind an optional extra.

## Why this is out of scope

The split's case rests on costs that do not reach the consumers:

- **Install footprint.** A consumer installs sudoku-kit's runtime
  dependencies only: `lzstring` and `ortools`. Playwright and Chromium are a
  dev dependency, used by the print test, and never install downstream.
- **Churn.** grid-hunts and sudokumaker-custom-constraints each lock a
  sudoku-kit commit in `uv.lock`. A solve-guide change on `main` reaches them
  only when they choose to upgrade.

The one cost that does reach them is that sudokupad-render becomes a runtime
dependency once sudoku-kit reads SudokuPad links through it (#177). That adds
one git source to each consumer's lock. Removing it would mean a second
package with its own `pyproject.toml`, lock and seam, or an extra whose
absence makes `solve-guide` fail at import. Both cost more to keep than the
dependency they remove.

Measured 2026-12-23: solve-guide was about 87% of `src/sudoku_kit/`. 3 of the
19 commits since 2026-11-15 touched the modules consumers import.

Revisit only if a consumer is harmed by what it installs: a dependency
conflict, an install it cannot do, or a size it cannot afford.

## Prior requests

- #186 — "Evaluate extracting solve-guide application out of sudoku-kit shared library"
