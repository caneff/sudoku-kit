# SudokuPad's solver marks: measured style values

Why: solve guide grids are moving to a SudokuPad board screenshot with
sudoku-kit's solving state drawn on top (grilling, 2026-11-28). Chris ruled
that full-size digits, centre marks and corner marks must look like
SudokuPad's own. These are the values to match.

Source: the offline recording of the SudokuPad app (v0.611.0) that
sudokupad-art's renderer replays, read on 2026-11-28 from `style.css`,
`sudokupad-colors.css`, the main app bundle, `feature-conflictchecker.js` and
`feature-compactmarks.js`. Only values are recorded here. SudokuPad's code is
closed and never goes in this repo.

Units: SudokuPad's board SVG uses 64 units per cell. The root font size is not
set, so 1rem is taken as 16 units. That was read from the CSS and has not been
checked in a browser.

## Colours and sizes (default light theme)

| Mark | Font size | Fill | Dark mode fill |
|---|---|---|---|
| Given digit | 3rem = 48 units (75% of a cell) | `#000` | `#eee` |
| Entered digit | 48 units | `#1d6ae5` | `#5f95ec` |
| Centre mark | 1.2rem = 19.2 units | `#1d6ae5` | `#5f95ec` |
| Corner mark | 1.1rem = 17.6 units | `#1d6ae5` | `#5f95ec` |

All cell text is Roboto (falling back to Arial, then sans-serif), normal weight
and no stroke. It is centred on its anchor both ways (`text-anchor: middle`,
`dominant-baseline: middle`).

## Centre marks

The marks are one row at the cell centre, in ascending order, and never wrap.
At most 9 are shown. The font shrinks with the count:

| Count | Font size |
|---|---|
| 1 to 5 | 100% |
| 6 | 97% |
| 7 | 90% |
| 8 | 80% |
| 9 | 70% |

A "compact pencilmarks" setting writes a run of 5 or more as a range ("1-5").
It is off by default.

## Corner marks

The marks are sorted ascending. The Nth mark takes the Nth slot, whatever its
digit. Offsets are in units from the cell centre:

| Mark | Position | Offset |
|---|---|---|
| 1st | top left | (-15, -15) |
| 2nd | top right | (+15, -15) |
| 3rd | bottom left | (-15, +15) |
| 4th | bottom right | (+15, +15) |
| 5th | top centre | (0, -15) |
| 6th | bottom centre | (0, +15) |
| 7th | middle left | (-15, 0) |
| 8th | middle right | (+15, 0) |
| 9th | (-5, 0) | |
| 10th | (+5, 0) | |

Corner marks do not shrink. Two settings that are off by default change all
this: "large digits" (centre and corner marks at 1.3rem, offsets of 20) and
"alternative marks" (each digit in a fixed place on a 3x3 layout).

## Other colours

- Conflicting cell: `rgba(179, 58, 58, 0.5)`.
- Conflicting pencil mark (only with the pencil-mark checker on):
  `rgba(179, 58, 58, 1)`.
- Selected cell: `rgba(255, 215, 0, 0.5)` (gold).

## Not found

- The code that places a main digit's anchor. Centring both ways implies the
  cell centre.
- An explicit font weight for cell text.
- Whether the conflict fill sits under or over the digit.
- How the theme setting picks dark mode by default.
