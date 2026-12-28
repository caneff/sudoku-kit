# sudoku-kit

A small library of sudoku tooling, written to be shared by
[sudokumaker-custom-constraints](https://github.com/caneff/sudokumaker-custom-constraints)
and grid-hunts. Neither imports the step prover.

- `sudoku_kit.cpsat`: the CP-SAT calls every generator and uniqueness proof
  makes. `solver`, `forbid`, `has_second_solution`, `boxes`, `sudoku_model`,
  `solve_unique` and `check_valid`.
- `sudoku_kit.link_codec`: the SudokuMaker link codec. `decode_puzzle`,
  `encode_link`, `read_puzzle`, `read_link` and `shorten_link`. `read_puzzle` returns the
  document a file, link, bare payload or short link holds in one call (`read_link` then
  `decode_puzzle`). `decode_puzzle` reads both payload formats
  the app writes (`D`, base64url of deflate-raw, and the older lz-string `N`);
  `encode_link` writes `N` and refuses a document whose link does not decode
  back to it. `read_link` also resolves a short link
  (`https://sudokumaker.app/p/<id>`) with one GET of the app's API. `shorten_link` mints one from a full link
  (or a file holding one) with one POST and checks it resolves back to the
  payload sent; `uv run --directory <repo> python -m sudoku_kit.link_codec
  shorten <link-or-file>...` prints one per source.
- `sudoku_kit.sudokupad_codec`: the SudokuPad link reader. `read_puzzle` returns the puzzle
  JSON (cells, regions, cages, lines, arrows, overlays, underlays, metadata including any
  stored solution) that a SudokuPad link, short id, bare `scl`/`ctc`/`fpuzzles`/`fpuz` string
  or a file holding one stands for; `decode` also returns the form the link carried. A short
  id is resolved with one GET of `sudokupad.app/api/puzzle/<id>`. A plain `scl` body decodes
  in Python; the other forms run SudokuPad's own loader in `node` over a recording of the app
  (`$SUDOKUPAD_HAR`, else `${XDG_CACHE_HOME:-~/.cache}/sudokupad-scripts/live/sudokupad.har`,
  which sudokupad-scripts' live harness and sudokupad-render keep fresh), so they need `node`,
  that recording, and a `sudokupad-scripts` checkout (with `npm install`) in a directory
  above the install, where sudokupad-render's loader looks for the recording. The reader is
  sudokupad-render's; this module re-exports it.
- `sudoku_kit.step_prover`: `prove`, which reports whether a step's claim
  (`Chain`, `Place` or `Either`) is `proved` from its named constraints,
  `refuted` with a witness, `contradictory` or `timeout`. `irreducible`
  shrinks a proved step to an irreducible set of constraints, and `settle`
  gives the candidates that propagation alone leaves. `house` and `table`
  build the constraints; a caller registers its own with `Poster`.
- `sudoku_kit.rules_file`: the rules file, the one puzzle format the solve
  guide reads: grid size, regions, givens, an optional solution and clues.
  `load`, `validate`, `registry` (every house and clue as a named constraint
  for the step prover) and `check` (exactly one solution; the stored solution
  fits every named constraint).
- `sudoku_kit.clue_rules`: per-clue rule functions, each turning one clue into
  a step prover `Poster`: `difference` and `ratio` (Kropki dots), the line
  rules (thermo, slow thermo, renban, whisper, lockout), and the sum and
  outside-clue rules (arrow, killer cage, little killer, skyscraper, numbered
  rooms, anti-knight), ported from gridfind where it has a layer.
- `sudoku_kit.sudokupad_import`: `rules_file`, a SudokuPad puzzle as a rules
  file: Kropki dots, coloured lines, arrows, killer cages, little killers,
  skyscrapers, numbered rooms and anti-knight, the rules text picking each
  reading. A sheet with a ring of outside cells is read by its regions;
  an outside cell is one step off the grid in the rules file. It refuses any
  shape it does not read.
- `sudoku_kit.solve_guide`: the command line, `uv run solve-guide <input>
  <output directory>`: imports a SudokuPad link or a `.json` of its puzzle JSON,
  or reads a rules `.json`, writes `rules.json`, `checks.json` and
  `render.html`, then runs the step search (`steps.json`, resumed when
  present) and writes `grids.json` and `guide.html` from the guide file `--guide`
  names with `--grids <dir>` (`docs/guide-file.md`, written by the
  `/solve-guide` skill); `guide.html` waits for SudokuPad's one render of the bare puzzle in that
  directory (`<id>.png`, `<id>.viewbox` and `board.json`) and draws every grid as SVG over it; without `--guide`, no guide is written. `--hint`/`--named` add a checked step and `--image`
  puts the original beside the render. Exit codes are in its docstring: 0
  done, 1 a check failed, 2 unreadable input or a refused guide file, 3
  stuck, 4 a hint refuted or not provable, 5 a time limit, 6 the base image or its position files missing.
- `sudoku_kit.deduction_lines`: `uv run solve-deductions <output directory>`
  prints a `solve-guide` run's step record as one line per deduction (its
  steps, what each cell loses or is and what it has left, and its constraints
  in words), for the `/solve-guide` skill to read. `solve-guide --named` takes
  those words too.
- `sudoku_kit.step_search`: the step search and the step record.
- `sudoku_kit.guide_file`: the guide file the `/solve-guide` skill writes
  (`docs/guide-file.md`): reading it and checking it against the step record.
- `sudoku_kit.guide_words`: the guide's words: a step record grouped into
  deductions, and steps and constraints as text, read back into rules-file names.
- `sudoku_kit.guide_html`: the solve guide page, built from one SudokuPad base
  image with each grid's marks as SVG over it (`sudoku_kit.guide_overlay`), and
  the plain render for the import check.
- `sudoku_kit.uniqueness`: `check_uniqueness`, which reports `unique`,
  `not_unique`, `infeasible`, `timeout` or `invalid`.

A module whose name starts with an underscore is private: only its own package
imports it, tests included, and import-linter fails the gate on any other import.

A timeout is never read as a proof: `solve_unique` and `has_second_solution`
raise `TimeoutError`, and `check_uniqueness` reports `timeout`.

## Install

Use `main` as a uv git source, with no tag. This repo cuts no release tags.

```toml
[project]
dependencies = ["sudoku-kit"]

[tool.uv.sources]
sudoku-kit = { git = "https://github.com/caneff/sudoku-kit" }
```

`uv.lock` holds the exact commit. `uv lock --upgrade-package sudoku-kit` moves
it to the latest `main`.

## Develop

`just check` runs the uv lock check, ruff, import-linter and the tests. It needs only `uv`, and runs on Python
3.11, the floor, which `.python-version` pins. CI runs it on 3.11 and 3.14.
