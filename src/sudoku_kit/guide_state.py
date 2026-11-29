"""The guide's candidate bookkeeping, shared by its grid requests
(`guide_grids`), its page (`guide_html`) and its checks (`guide_file`): what a
step's claim touches, what a run of steps eliminates, a set of candidates less
some digits, and the stuck point's candidates."""

import itertools


def claim_marks(claim):
    """(changed cells, marks: arrows along a chain, circles round an `either`)
    the claim gives."""
    if "cell" in claim:
        return {tuple(claim["cell"])}, []
    if "chain" in claim:
        cells = [tuple(c) for c in claim["chain"]]
        arrows = [
            {"type": "arrow", "from": a, "to": b} for a, b in itertools.pairwise(cells)
        ]
        return set(cells), arrows
    cells = {tuple(c) for pattern in claim["either"] for c, _ in pattern}
    return cells, [{"type": "circle", "cell": c} for c in sorted(cells)]


def eliminations(record, before, numbers):
    """{cell: digits} the steps `numbers` remove. `State.apply` narrows only a
    cell claim's own cell, and a chain or `either` removes no candidate."""
    out = {}
    for i in numbers:
        claim = record["steps"][i - 1]["claim"]
        if "cell" in claim:
            cell = tuple(claim["cell"])
            out[cell] = out.get(cell, set()) | (before[i][cell] - before[i + 1][cell])
    return out


def less(candidates, gone):
    """`candidates` without the digits of `gone`, both {cell: digits}."""
    return {cell: digits - gone.get(cell, set()) for cell, digits in candidates.items()}


def stuck_candidates(stuck):
    """{cell: digits} the record's `stuck` point ended with, outside cells
    included."""
    held = {
        (r, c): set(digits)
        for r, row in enumerate(stuck["candidates"])
        for c, digits in enumerate(row)
    }
    return held | {tuple(o["cell"]): set(o["candidates"]) for o in stuck["outside"]}
