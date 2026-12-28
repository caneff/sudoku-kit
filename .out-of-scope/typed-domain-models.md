# Typed domain models for rules, step records and guide files

The rules file, the step record and the guide file stay as parsed JSON:
dicts and lists, checked by the hand-written validation in `rules_file.py`
and `guide_file.py`. They are not replaced by frozen `@dataclass` models (or
pydantic) parsed once at the command line.

## Why this is out of scope

The refactor's case is cell-shape conversions, a rebuilt registry, and
schema fields that touch many files. Measured on 2026-12-23, none of these
costs anything that matters:

- **Conversions:** about 20 `tuple(cell)`-style sites and 20 `cell_name` or
  `_cell` calls. No commit in the history fixes a bug from a mismatch
  between `[r, c]`, `(r, c)` and `"r1c1"`.
- **The rebuilt registry** in `guide_words.deductions()` takes 0.3 ms on the
  largest fixture (000PT1, 121 clues).
- **Schema fields** (`early_removals`, `supposition`, `holes`,
  `solution_outside`) each landed inside a feature spec that changed those
  files anyway (#155, `bfdaff0`, #121). A model would save a line per file,
  not a file.

Meanwhile, the hand-written checks produce the exact refusals the tests pin,
such as "entry 3's supposition has unknown fields". A model layer would have
to reproduce each one, across the four busiest modules.

Revisit if a bug from a cell-shape or field mismatch ships.

## Prior requests

- #188 — "Evaluate replacing hand-rolled dict validation with frozen @dataclass domain models"
