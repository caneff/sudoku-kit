# The SVG overlay build, checked against sudokupad-render

Why: #204 builds what `2026-12-23-svg-overlay-prototype.md` compared. The
prototype tuned its sizes on one board, so the build was checked against real
SudokuPad renders of three more states. Nothing here is a solve path: every
state is made up.

Method: each state went through `render_grids.py` (sudokupad-render's state
mode, the calls `rerender.sh` makes), and the same state was drawn by
`guide_overlay` over that run's `base.png`, both at 1120 px, then compared by
eye and by pixel difference. The boards were `dutch-dots-000KVY` (9x9,
`cellSize` 50), `central-heating-000NOD` (a 4x4 grid inside a ring of outside
cells, no `cellSize`, `board.json` top 1, left 1) and `cool-s-000K0Q` (9x9).

## What held

- Positions on both boards, the ring one included: digits, centre marks, an
  arrow, a circle, label text and outside cells land where SudokuPad draws
  them, once every cell is moved by `board.json`'s `top` and `left`.
- Shading through the base image as a mask. The prototype's plain luminance
  mask tinted a line orange where it crossed a shaded cell (the line's
  channels are masked one by one, so its red channel alone lets 21 percent of
  the colour show over it). Taking the luminance first and then stepping it
  (slope 4: below 0.75 shades nothing) keeps the line orange and cut the mean
  difference over the shaded cells from 6.9 to 4.0 (of 255) on the prototype
  state.
- A cell with two colours is split between them, and the match is exact for
  two and three colours: equal wedges, the first colour's wedge ending 22
  degrees clockwise of straight up, the wedges running anticlockwise. Four
  and five colours do not match (SudokuPad's wedges are not equal there); the
  guide never draws more than two.

## What the prototype had wrong

- Centre marks of 6 to 9 digits. Measured on a 9x9 board, one digit's cap
  height against a mark of 1 to 5 digits: 6 digits 0.84, 7 0.75, 8 0.67, 9
  0.585 (the mark-styles note's table has 0.97, 0.90, 0.80 and 0.70, and the
  prototype's 0.61 for nine fits only the one case). The 4x4 ring board
  agrees. Past nine the build keeps shrinking the row in proportion; that is
  not measured.

## Not settled

- `cellSize`. The brief for #204 has marks scale with the puzzle's stated
  `cellSize`, as `64 / cellSize` units a pixel, and the build does. The same
  state on `dutch-dots-000KVY` with `cellSize` set to 25, 50 and 75 comes out
  of sudokupad-render pixel for pixel the same, and a puzzle that states none
  (the ring board) draws as 50 does. So no render checks the scaling: it is
  right only if SudokuPad itself scales overlay pixels by the stated size, and
  the renderer's SudokuPad does not appear to. If it does not, the scale is a
  constant 64 / 50 and `Board.scale` is the one line to change.
- An arrow's line width is 0.68 of its thickness in units (4 draws at 3.5),
  measured at `cellSize` 50 only.
