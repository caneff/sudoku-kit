# The guide file, version 1

The guide file holds every word of a solve guide. The `/solve-guide` skill
writes it after reading the step record. `solve-guide --guide <file> --grids <dir>`
checks it against the step record, writes `<dir>/grids.json`, the one request
SudokuPad is sent (`sudoku_kit.guide_grids`, below), and draws the page as
`guide.html` (`sudoku_kit.guide_file` checks it, `sudoku_kit.guide_html` draws
it) once SudokuPad's picture of the bare puzzle is in `<dir>`. The library works every grid out from the
step record, so a grid never shows an elimination the search did not prove.
The words can still be wrong, but they never change what a grid shows.

A guide file for a published puzzle is a solution path. Keep it outside
this repo and never publish it (`AGENTS.md`). The example below is for an
invented board.

## Shape

A JSON object:

- `version`: `1`.
- `entries`: an ordered list. Each entry is a key idea or a fill stretch and
  covers a run of steps from `first` to `last`, both counted from 1 as the
  step record lists them. Together the entries cover every step of the record
  exactly once, in order: entry 1 starts at step 1, each entry starts at the
  step after the previous one ends, and the last entry ends at the record's
  last step. A record with no steps takes an empty list.

A **key idea** entry:

- `type`: `"key"`.
- `first`, `last`: its run of steps.
- `heading`: its heading, without a number. The library numbers key ideas
  1..N in file order and writes the number in a badge, `Key idea <k>` beside
  it, and the heading below.
- `paragraphs`: a list of strings, each one paragraph of explanation.
- `break_in` (optional): `true` on the break-in. At most one entry has it;
  the library shows the break-in label on that entry.
- `explains` (optional): a non-empty list of the step numbers in the run that
  the idea explains. The idea's before and after grids differ by only those
  steps, except that the cell of an explained step's cell claim shows the record's
  candidates for it at the end of the run (less the early removals), so a
  routine step that narrowed it first leaves no pair beside a placed digit.
  The run's other steps, its unexplained steps, appear as a change in
  no grid: their effect first shows in the next idea's before grid. They are
  listed under the idea in a collapsed "Also in this stretch", in lines
  as a fill's list writes them. Omitted, the idea explains its whole run.
  The lowest explained step is the run's `first`: steps that come before a
  key move are fill and belong to a fill entry ahead of the idea, so a key
  idea never opens with unexplained steps. Unexplained steps after the
  explained ones may stay in the run.
- `marks` (optional): extra marks drawn on both of the idea's grids, each an object
  with a `type` and cells named as `r<row>c<column>`:
  `{"type": "arrow", "from": "r1c1", "to": "r2c2"}`,
  `{"type": "circle", "cell": "r1c1"}`,
  `{"type": "label", "cell": "r1c1", "text": "pair"}` and
  `{"type": "highlight", "cell": "r1c1"}`. An arrow is a line with an
  arrowhead between the two cell centres, a circle an overlay with a red
  border, a label small grey text along the top edge of its cell (never
  SudokuPad's digit blue), and a highlight adds a colour to its cell beside
  the move's own shading. An outside cell (a clue cell beside the grid) is
  named the same way, one row or column past the grid: row 0 is above row 1,
  column 0 left of column 1, and on a 4x4 row or column 5 is below or right
  of it (`r3c0`, `r0c4`, `r5c1`). Marks, `supposition` and `early_removals`
  take these names. A chain claim's arrows and an `either` claim's
  circles among the explained steps are drawn the same way.
- `supposition` (optional): the idea argues "suppose this cell were X". An
  object with `assume`, `forces` and `breaks`. `assume` is `{"cell": "r1c1",
  "digit": 4}`, a digit the idea's explained steps eliminate. `forces` is a
  list of `{"cell", "digit"}` in the order the assumption forces them (it may
  be empty). `breaks` is a non-empty list of the cells where the assumption
  clashes. Each forced digit must follow by propagation from the assumed digit
  and the forced digits before it, and the `breaks` cells must be where
  propagation clashes (see Refusals). The library draws a third grid in the row under the
  idea's before and after, beside the idea's words, with no candidates: the assumed digit entered in
  a cell coloured `7`, each forced digit entered with its place in the order
  as small overlay text in the cell's top-left corner, and the clash cells
  coloured `2`. Every digit drawn must be among the candidates in its cell in
  the idea's before grid.
- `early_removals` (optional): digits the idea's words rule out before the
  step record does, a list of `{"cell": "r1c2", "digits": [4]}`, each a cell
  and a non-empty list of digits 1 to the board size. Each digit must be a
  candidate in its cell after the idea's run of steps, with the early
  removals before it (this idea's earlier ones and every earlier idea's)
  already taken off, and must not be the cell's solution digit: the rules
  file's stored `solution` (or `solution_outside`) when it has one, else the
  digit the step record solves the cell to. The idea's after grid is without
  them, as it is without its explained steps' removals, and shades their cells
  as changed; every later grid, the stuck-point grid included, starts without
  them, so a later step that removes the same digit draws nothing for it.

A **fill** entry:

- `type`: `"fill"`.
- `first`, `last`: its run of steps.
- `sentence`: one sentence summing up the stretch.

The library writes the collapsed list under a fill sentence itself, one line
per set of constraints, wherever in the list its steps fall, such as
`r1c12 lose 4; r1c3 is 3, from row 1`, or from one solved cell clearing its
houses, such as `The 4 in r2c2: r2c134, r134c2 and r1c1 lose 4.` Its "Show
all N steps" button still counts the steps. Print hides the list.

A field the version does not name is refused, so a misspelt field fails
loudly rather than going missing from the page.

## What the library draws

- A key idea is one card, never split across a printed page. It shows two
  grids, before and after its move, then its text. Nothing is struck out: a
  grid shows placed digits and the candidates that remain.
  - **Before** is the state before the run's first step, less every earlier
    idea's early removals. The cells the idea's explained steps use are
    shaded.
  - **After** is before less what the explained steps and the idea's own early
    removals remove. The cells those steps claim and the early removals touch
    are shaded.
  - A grid draws candidates as centre marks only in the cells the move uses or
    changes. Every other cell shows its placed digit or stays blank. An
    outside cell (a clue cell beside the grid) is drawn like any other cell.
  - A supposition's grid sits in the row under before and after, beside the
    idea's words. It draws no candidates.
  - Unexplained steps appear as a change in no grid. The unexplained steps
    after the move, and any fill entries between the ideas, show up in the
    next idea's before grid.
- A fill stretch is its sentence over the list of step lines, collapsed
  behind a "Show all N steps" button.
- The page opens with the title, the original image when given, the rules
  text and the starting grid. A stuck record ends with the stuck-point grid,
  centre marks in every unsolved cell it has narrowed; a cell still holding
  every digit stays blank.

## Grids and the one request

The library works out every grid of the page: the starting grid, each key
idea's before and after (then its supposition's grid when it has one), and the
stuck point when the record ends stuck. A grid is `{"id", "actions",
"cosmetics"}`. `actions` are the SudokuPad action strings that draw the
grid: `sl:<cell>` selects a cell, `vl:<digit>` places a digit, `cd:<digit>`
adds a centre mark, `co:<colour>` shades it and `ds` deselects. A given is the
puzzle's own and is not drawn. Cells come in row order, a cell's centre marks
in ascending order, so equal states give equal actions. `cosmetics` is
`{"lines": [...], "overlays": [...]}` in SudokuPad's puzzle field shapes,
empty when the idea has no arrow, circle or label: cells are `[row, column]`
from 0, a cell's centre at +0.5. `id` is a hash of the actions, the
cosmetics and the rules file together, so grids that differ only in their
marks get different ids, and one puzzle's picture never stands in for
another's. Before grids shade used cells with solver colour `q` and after
grids shade changed cells with `8`; a highlight mark's cell adds colour `5`
on both. A supposition's grid enters the assumed digit with colour `7`, enters
each forced digit and writes its order as overlay text in the cell's top-left
corner (in `cosmetics`; SudokuPad hides a corner mark under an entered value),
and colours the clash cells `2`.

SudokuPad draws none of them. `solve-guide --guide <file> --grids <dir>` writes
`<dir>/grids.json` with one request, the starting grid: the puzzle with no
actions and no cosmetics. The page holds that image once, as a data URI, and
draws every grid as SVG over it (`sudoku_kit.guide_overlay`): the shading of
a cell goes through the image as a mask, so the clue lines stay on top of it
(a thin pale seam beside a line is accepted); digits, centre marks, arrows,
circles and labels are drawn in SudokuPad's own sizes and colours, in a
Roboto subset the page carries, so no mark depends on the reader's fonts. The
sizes of an arrow's line, a circle's border and a label are in the puzzle's own
pixels and scale by 64 over its `cellSize`, which is 50 when the puzzle states
none.
`--grids` and `--guide` go together: either alone exits 2. A refused guide file
removes the `grids.json` an earlier run left.

The skill renders the request (`render_grids.py`) and gets three files beside
each other: `<dir>/<id>.png`, `<dir>/<id>.viewbox` (the board's viewBox,
`x y w h`, 64 units per cell) and `<dir>/board.json` (`{"top", "left",
"cellSize"}`: the regions' corner on SudokuPad's sheet, in cells, and the
puzzle's stated cell size, `null` for none). The page reads the last two to
place its marks, a board drawn inside a ring of outside cells included. The page
is written only when all three are there. A PNG that is not whole (empty, or
cut short before its end chunk) counts as missing. While one is missing no page is
written, an earlier `guide.html` is removed, and the command exits 6 listing
the image's id, so the skill renders it and runs the command again. A
`.viewbox` or `board.json` that is there but unreadable exits 2 naming the file.

## Refusals

The command writes no `guide.html` and exits 2, naming the problem, when the
guide file fails one of the checks below. A file that is wrong whatever the
step record holds (all but the coverage, supposition and early-removal
checks) is refused before the search; the others after it. Either way a `guide.html`
an earlier run left is removed. The guide file:

- is not JSON, or is not an object with `version` 1 (the integer) and an
  `entries` list;
- has a top-level field other than `version` and `entries`. The message lists
  the unknown ones;
- has an entry of another type, a field the type does not take, a missing
  field, or a field of the wrong kind;
- skips, repeats or reorders a step, or reaches past the record's last step;
- flags more than one break-in;
- explains a step outside its own run, or repeats one, or gives an empty list;
- has a key idea whose lowest explained step is not its `first`, so
  unexplained steps open the idea. The message names the entry and the step;
- has a mark of another type, a field the type does not take, or a cell
  outside the grid;
- has a supposition that is not an object with `assume`, `forces` and
  `breaks`, names a cell outside the grid or a digit outside 1 to the board
  size, or has an empty `breaks`;
- has a supposition that draws a digit which is not a candidate in its cell
  in the idea's before grid (the candidates before its first step, less every
  earlier idea's early removals), or whose assumed digit the idea's explained
  steps do not eliminate. The message names the key idea, cell and digit;
- has a supposition whose chain does not follow by propagation, always
  checked on the idea's before grid over every constraint of the rules file:
  a forced digit that does not follow from the assumed digit and the forced
  digits before it (the message names the key idea, the link's position, its
  cell and digit); a chain that reaches no contradiction, meaning no cell
  left with no candidate (names the key
  idea); or a `breaks` cell outside that contradiction (names the cell). An
  empty `forces` passes when the assumed digit alone clashes. A solve that
  spends `--proof-limit` leaves the supposition unchecked: the command exits
  5 naming the key idea, and writes no `guide.html`;
- has an early removal that is not an object with `cell` and `digits`, names
  a cell outside the grid, or has an empty `digits` or a digit outside 1 to
  the board size;
- has an early removal whose digit is not a candidate in its cell after the
  idea's steps and the early removals before it, is the cell's solution
  digit, or falls in a cell whose solution digit neither the rules file nor
  the step record gives. The message names the key idea, its entry, the cell
  and the digit.

Without `--guide` the command still checks the rules file and runs the
search, but it writes no guide, removes a `guide.html` an earlier run left,
and says so.

## Example

For a 4x4 board whose record has five steps:

```json
{
  "version": 1,
  "entries": [
    {"type": "fill", "first": 1, "last": 2,
     "sentence": "Row 1's singles place the first two digits."},
    {"type": "key", "first": 3, "last": 4, "break_in": true,
     "heading": "The white dot on r1c1-r1c2",
     "paragraphs": [
       "The dot needs two consecutive digits.",
       "With 1 and 4 placed in the row, the pair must be 2 and 3."
     ]},
    {"type": "fill", "first": 5, "last": 5,
     "sentence": "The last cell of the box follows."}
  ]
}
```
