# SudokuPad base image plus SVG overlay, against a SudokuPad PNG per grid

Why: ticket #185 asks whether one SudokuPad base image per puzzle, with the
guide's marks drawn over it as SVG, can match what a full SudokuPad PNG per
grid looks like today. If it can, `solve-guide` would draw its grids in one
pass, with no exit 6 for every grid and no multi-megabyte base64 PNGs in
`guide.html`. This note is the comparison for Chris to judge by eye. Nothing
is built into `src/`, and no test changed.

Images are in `2026-12-23-svg-overlay-prototype/`, beside this note.

## What was compared

**Board:** `tests/solve_guide/dutch-dots-000KVY.txt`, a 9x9 puzzle with no
givens, black dots and Dutch whisper lines, SudokuPad `cellSize` 50.

**State: made up, not from a solve.** I picked every digit, centre mark,
colour and mark by hand, and never ran a search or read a solution, so no cell
shows a real step. It is there to show each mark kind, and I did not check it against the
puzzle's rules.
It is `made-up-state.json`, in the shape `guide_grids.requests` gives, and
shows:

| Kind | In the state |
|---|---|
| Placed digits | `5`, `7`, `2`, `9`, `4` |
| Centre marks | `134`, `26`, `35679`, `48`, `28`, `19`, and all nine digits in one cell |
| Solver colours | `q` (blue), `8` (yellow), `7` (red), `2` (grey), and `5` (the highlight colour, purple) |
| Arrow | one, r7c2 to r4c5 |
| Circle | one, round r8c8 |
| Label | one, `2+7`, along the top of r5c5 |
| Supposition numbers | `1` and `2`, in the top-left corners of r3c4 and r3c5 |

**Left (today):** `left-sudokupad.png`. The state's actions and cosmetics go
through `render_grids.grid_puzzle` and sudokupad-render's `screenshot(grid=True)`,
the calls the skill's `render_grids.py` makes, so SudokuPad draws everything.
The marks use `guide_grids._cosmetics` and `_overlay_text`, so arrow, circle,
label and order-number shapes are the ones today's pipeline sends.

**Right:** `base-sudokupad-empty.png` is the same puzzle rendered once by
SudokuPad with no actions and no cosmetics. `right-base-plus-svg.png` is that
image with an inline SVG drawn over it from the metrics in
`2026-11-28-sudokupad-mark-styles.md`: 64 units per cell, the viewBox
`-16 -16 608 608` that `screenshot(viewbox=True)` reports, Roboto, centre marks
at 19.2 units, placed digits at 48. `overlay.svg` is the SVG alone.
`right-multiply-variant.png` is the same with the simplest shading.

Both are 1120 px square. The prototype code was throwaway and is not kept.

## Verdict inputs

At normal size the two are very hard to tell apart (compare
`left-sudokupad.png` and `right-base-plus-svg.png`). Every mark kind drew.
After tuning against the left image on this board, digits, centre marks,
circle, label, supposition numbers and colours land within a pixel or two of
SudokuPad's own. Differences that remain:

1. **Shading sits under SudokuPad's clue lines, but over them in an overlay.**
   `crop-shading-lines.png`, three-way. SudokuPad paints a cell colour under
   the whisper lines and dots, so the orange line stays orange. Drawn over the
   base, a colour covers the line. A plain `multiply` blend tints the line
   darker orange (right-multiply-variant.png), which is wrong. What matched
   best: use the base image as an alpha mask so the colour only lands on its
   near-white pixels. That keeps the line orange, but leaves a thin light seam
   along the line's edge and the cell borders inside a shaded cell come out a
   little softer. It also needs the base image inside the page (as a mask in a
   shared `<defs>`), so the overlay SVG cannot stand alone as a file.
2. **Grid lines are not pixel-identical between renders.** In an empty block
   with no marks (350 x 440 px, lower left), pixels differing by more than
   8/255: 12.3 percent between `left-sudokupad.png` and the base, 5.3 percent
   between the left and the right, and 8.4 percent between the right and the
   base it is drawn on (my page re-draws the base in Chromium, which softens
   the thin lines a little). SudokuPad draws them a hair sharper in the left
   render (`crop-grid-lines.png`, left, base and right of one empty stretch). The whole-image figure (6.8 percent of pixels differ, left against
   right) is mostly this, not the marks.

3. **The measured values needed tuning.** All found by comparing against the
   left image on this one board, so each wants a second board before a build:
   - Nine centre marks shrink to about 61 percent, not the 70 percent in the
     mark-styles note (`crop-nine-marks.png`). 1 to 5 marks matched at 100.
   - Centre marks sit about 2.8 units lower than a plain `central` baseline.
   - Overlay text and line sizes are in the puzzle's own pixel scale: this
     board has `cellSize` 50, so a label of `fontSize` 12 draws at 12 x 64/50
     units. An arrow of `thickness` 4 matched at about 3.5 units (empirical,
     unexplained). A circle's border is drawn inside its width. A build would
     have to read `cellSize` from the puzzle.
   - Digits carry a faint light halo in SudokuPad; I added a 55 percent white
     stroke to match.
4. **Roboto has to come with the page.** The overlay's text is real text, so it
   renders in whatever font the viewer has. Without Roboto the fallback is
   Arial, with different widths. The full `Roboto-Regular.ttf` is 305,608 bytes;
   a subset of the digits and the label letters would be far smaller (not
   measured). SudokuPad's own PNG has the font baked in.
5. **Not reproduced: the base image still has to come from SudokuPad.** One
   render per puzzle replaces 20 to 40, but it is still an external render, so
   the exit-6 round trip stays for that one image unless the skill renders it
   up front.

Crops, each SudokuPad PNG beside base-plus-SVG: `crop-centre-marks.png`,
`crop-nine-marks.png`, `crop-digits-order.png` (placed digits and order
numbers), `crop-arrowhead-label.png`, `crop-arrow-circle.png`,
`crop-shading-lines.png`.

## A4 print

Printed with the existing print path, `solve-guide/print_pdf.py` (`shot-scraper
pdf`, A4, `--print-background`), from a page with `@page { size: A4;
margin: 15mm }`, the left PNG on page 1 and the base plus SVG on page 2, each
the page's full content width: `a4-print.pdf`, previews
`a4-page-1-left.png` and `a4-page-2-right.png`. It is not a `guide.html`, which
needs a real solve record.

- Page 2 prints the overlay as vector: `pdftotext` returns the digits and
  marks as text (`5`, `134`, `26`, `123456789`...), and Roboto is embedded in
  the PDF. Page 1 is a raster. At print size the vector marks are crisp where
  the PNG is only as sharp as its 1120 px.
- Placement and colours hold at print size. The shading seam (item 1) is
  visible at A4 as a pale line beside the whisper line in the purple cell.
- The PDF is 248,375 bytes for both pages.

## Size per grid

Measured from the two files above, with base64 as `guide.html` embeds them:

| | Raw bytes | Base64 in `guide.html` |
|---|---|---|
| A SudokuPad PNG per grid (`left-sudokupad.png`) | 57,598 | 76,800 |
| The base PNG, once (`base-sudokupad-empty.png`) | 37,433 | 49,912 |
| One grid's SVG (`overlay.svg`) | 3,595 | 3,595 (inline text; gzip 647) |

| Guide of | PNG per grid | Base once plus SVG per grid | Ratio |
|---|---|---|---|
| 20 grids | 1.54 MB | 122 KB | 12.6x |
| 30 grids | 2.30 MB | 158 KB | 14.6x |
| 40 grids | 3.07 MB | 194 KB | 15.9x |

Not in the second column: the Roboto font (305,608 bytes whole, a subset
smaller). Caveats: the state is dense (every mark kind at once), so a real
grid's PNG could be smaller or larger; most of a PNG's size is the board
itself (the base is 65 percent of it), so a puzzle with more clues makes both
columns larger; and the PNG and the overlay were each measured on one board.

## What the overlay could not reproduce

- Shading under the clue lines (item 1), without the base image as a mask.
- SudokuPad's sub-pixel grid-line sharpness (item 2).
- The font, unless Roboto ships with the page (item 4).

Not tried: another theme or board, a board drawn inside a ring of outside
cells (`render_grids.corner`'s case), a cell with two colours, a PDF of a real
guide page, or any browser but Chromium.
