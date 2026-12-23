"""Prove one solve step from the constraints it names, and nothing else.

A step says "from these candidates and these named constraints, this claim
follows". `prove` builds a model of exactly that -- one variable per cell,
domain the cell's candidates, only the named constraints posted -- and asks
CP-SAT for a grid that breaks the claim. None exists: proved. One exists: it is
the witness. The search ran out of time: no verdict. A step that passes follows
from what it names, not from the solution, and a step that quietly used an
unnamed constraint fails with a witness that obeys only the named ones.

It builds its own model rather than using `cpsat.sudoku_model`, which posts every
row, column and region and gives every cell the full domain.
"""

from collections.abc import Callable, Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from itertools import pairwise
from typing import Literal, NamedTuple, get_args

from ortools.sat.python import cp_model

from sudoku_kit.cpsat import SOLVED, UNKNOWN, check_valid, forbid, solver

Cell = tuple[int, int]
Status = Literal["proved", "refuted", "contradictory", "timeout"]


class ProofResult(NamedTuple):
    """`witness` is set only on "refuted": a {(row, column): digit} grid over
    the cells that appear in a named constraint, the claim or a given chain.
    Other cells carry no meaning and are left out."""

    status: Status
    witness: dict[Cell, int] | None = None


class IrreducibleResult(NamedTuple):
    """`status` as `prove` gives it. `irreducible_set` is the irreducible set, in
    the order given: on "proved", named constraints that still prove the claim
    with none of them removable; on "contradictory", named constraints that
    conflict with each other, the candidates and the given chains; None on
    "refuted" and "timeout". `witness` is set only on "refuted", as `prove`
    sets it. `irreducible_checked` is False when a deletion trial timed out
    and kept its constraint, so `irreducible_set` still holds but may not be
    irreducible; it is False too when there is no set."""

    status: Status
    irreducible_set: tuple[str, ...] | None = None
    witness: dict[Cell, int] | None = None
    irreducible_checked: bool = False


class Elimination(NamedTuple):
    """`by` removed `digits` from `cell`. `by` is a constraint's name,
    "given chain <k>" for the k-th given chain counting from 1, or "negated
    claim". The negated claim is the first unit of every run. For a `Place` it
    fixes the cell to the run's digit, so its entry's `digits` are the cell's
    other candidates, and a run whose digit is the only one has no such
    entry."""

    by: str
    cell: Cell
    digits: tuple[int, ...]


class PropagationResult(NamedTuple):
    """`proves` is whether propagation alone emptied a cell, in every run
    for a `Place`. `eliminations` is every elimination in the order made."""

    proves: bool
    eliminations: tuple[Elimination, ...]


class Settled(NamedTuple):
    """`candidates` after propagation. `clash` is the contradiction: the cells
    some constraint, taken alone, leaves with no candidate. Empty when
    propagation reached none."""

    candidates: dict[Cell, set[int]]
    clash: tuple[Cell, ...]


@dataclass(frozen=True)
class Poster:
    """A constraint: the `cells` it ranges over, each once, and
    `post(model, x)`, which adds it to `model`, `x` mapping those `cells` to
    their variables."""

    cells: tuple[Cell, ...]
    post: Callable[[cp_model.CpModel, Mapping[Cell, cp_model.IntVar]], None]

    def __post_init__(self):
        object.__setattr__(self, "cells", tuple(dict.fromkeys(self.cells)))


def house(cells: Iterable[Cell]) -> Poster:
    """All the cells take different digits."""
    cells = tuple(cells)
    return Poster(cells, lambda m, x: m.AddAllDifferent([x[c] for c in cells]))


def table(cells: Iterable[Cell], tuples: Iterable[Iterable[int]]) -> Poster:
    """The cells, in order, take one of the allowed digit `tuples`."""
    cells = tuple(cells)
    allowed = [tuple(t) for t in tuples]
    return Poster(
        cells, lambda m, x: m.AddAllowedAssignments([x[c] for c in cells], allowed)
    )


class Chain(NamedTuple):
    """A rising chain: cells[0] < cells[1] < ..."""

    cells: tuple[Cell, ...]

    def claim_cells(self):
        return list(self.cells)

    def negations(self, candidates):
        return [Poster(self.cells, self.post_negation)]

    def poster(self):
        """This chain as a constraint, for a given chain."""

        def post(m, x):
            for left, right in pairwise(self.cells):
                m.Add(x[left] < x[right])

        return Poster(self.cells, post)

    def post_negation(self, m, x):
        """Post "the chain does not rise" on `m`."""
        breaks = []
        for left, right in pairwise(self.cells):
            b = m.NewBoolVar(f"breaks_{left}_{right}")
            m.Add(x[left] >= x[right]).OnlyEnforceIf(b)
            m.Add(x[left] < x[right]).OnlyEnforceIf(b.Not())
            breaks.append(b)
        m.AddBoolOr(breaks)


class Place(NamedTuple):
    """`cell` keeps only `digits` of its candidates."""

    cell: Cell
    digits: Collection[int]

    def claim_cells(self):
        return [self.cell]

    def negations(self, candidates):
        removed = sorted(set(candidates[self.cell]) - set(self.digits))
        return [
            Poster([self.cell], lambda m, x, d=d: m.Add(x[self.cell] == d))
            for d in removed
        ]


class Either(NamedTuple):
    """At least one pattern holds. A pattern is a {cell: digit} dict whose
    equalities hold together."""

    patterns: tuple[Mapping[Cell, int], ...]

    def claim_cells(self):
        return [cell for pattern in self.patterns for cell in pattern]

    def negations(self, candidates):
        return [Poster(self.claim_cells(), self.post_negation)]

    def post_negation(self, m, x):
        """Post "every pattern fails" on `m`."""
        for pattern in self.patterns:
            forbid(m, x, pattern)


# A claim answers `claim_cells()`, the cells it names, and
# `negations(candidates)`, one `Poster` per solve it needs, each posting that
# solve's negation.
Claim = Chain | Place | Either

ANY_GRID = Poster((), lambda m, x: None)


def _check_cells(cells, candidates, what):
    for cell in cells:
        if cell not in candidates:
            raise ValueError(f"{what} names cell {cell}, which is not on the board")


def _step(candidates, registry, names, claim, given, time_limit, workers):
    named = []
    for name in names:
        if name not in registry:
            raise ValueError(f"constraint {name!r} is not in the registry")
        named.append((name, registry[name]))
    given_chains = tuple(
        (f"given chain {k}", chain.poster()) for k, chain in enumerate(given, 1)
    )
    return Step(candidates, tuple(named), given_chains, claim, time_limit, workers)


class _DeclaredCells(dict):
    """The variables of the cells a poster declares. Indexing another board
    cell is refused, naming the constraint; any other missing key is a plain
    `KeyError`, the poster's own bug. `get`, `in` and iteration see only the
    declared cells."""

    def __init__(self, name, declared, others):
        super().__init__(declared)
        self._name = name
        self._others = others

    def __missing__(self, cell):
        if cell in self._others:
            raise ValueError(
                f"constraint {self._name!r} uses cell {cell}, which it does not declare"
            )
        raise KeyError(cell)


def _post(m, x, name, poster, board):
    # A poster sees only the cells it declares, so one that reaches for
    # another fails at the lookup instead of leaving it out of the witness.
    # `board` is every cell of the board: `x` may hold only some of them.
    declared = {c: x[c] for c in poster.cells}
    poster.post(m, _DeclaredCells(name, declared, board - declared.keys()))


def _variables(m, candidates):
    return {
        cell: m.NewIntVarFromDomain(
            cp_model.Domain.FromValues(sorted(set(digits))), f"x{cell}"
        )
        for cell, digits in candidates.items()
    }


@dataclass(frozen=True)
class Step:
    """One prepared step: the `candidates`, the named constraints as
    (name, `Poster`) pairs, the `given_chains` as the same kind of pair, the
    `claim`, and the limits every solve of it runs under."""

    candidates: Mapping[Cell, Collection[int]]
    named: tuple[tuple[str, Poster], ...]
    given_chains: tuple[tuple[str, Poster], ...]
    claim: Claim
    time_limit: float
    workers: int

    def __post_init__(self):
        if not isinstance(self.claim, Claim):
            kinds = [kind.__name__ for kind in get_args(Claim)]
            raise ValueError(
                f"unknown claim {self.claim!r}: expected "
                f"{', '.join(kinds[:-1])} or {kinds[-1]}"
            )
        for cell, digits in self.candidates.items():
            if not digits:
                raise ValueError(f"cell {cell} has no candidates")
        for name, poster in self.named:
            _check_cells(poster.cells, self.candidates, f"constraint {name!r}")
        for _, poster in self.given_chains:
            _check_cells(poster.cells, self.candidates, "a given chain")
        _check_cells(self.claim.claim_cells(), self.candidates, "the claim")

    def shown(self):
        """The cells a witness carries: those of a named constraint, the claim
        or a given chain."""
        shown = {c for _, p in self.named for c in p.cells}
        shown.update(self.claim.claim_cells())
        shown.update(c for _, p in self.given_chains for c in p.cells)
        return shown

    def _run(self, m):
        s = solver(self.time_limit, workers=self.workers)
        status = s.Solve(m)
        check_valid(status, m)
        return status, s

    def _solve(self, negation):
        posters = (*self.named, *self.given_chains, ("negated claim", negation))
        # A cell no poster touches is free, so it gets no variable.
        touched = {c for _, p in posters for c in p.cells}
        m = cp_model.CpModel()
        x = _variables(m, {c: d for c, d in self.candidates.items() if c in touched})
        board = self.candidates.keys()
        for name, p in posters:
            _post(m, x, name, p, board)
        status, s = self._run(m)
        if status not in SOLVED:
            return status, None
        return status, {c: s.Value(v) for c, v in x.items()}

    def _first_grid(self, negations):
        timed_out = False
        for negation in negations:
            status, grid = self._solve(negation)
            if status in SOLVED:
                return status, grid
            timed_out = timed_out or status == UNKNOWN
        return (UNKNOWN if timed_out else cp_model.INFEASIBLE), None

    def refute(self):
        """ "refuted" with a witness when some negation of the claim has a grid,
        "timeout" when none does and one ran out of time, else None: every
        negation is infeasible, which proves the claim only if some grid is
        left (`admits_grid`)."""
        status, grid = self._first_grid(self.claim.negations(self.candidates))
        if status in SOLVED:
            return ProofResult("refuted", {c: grid[c] for c in sorted(self.shown())})
        if status == UNKNOWN:
            return ProofResult("timeout")
        return None

    def admits_grid(self):
        """Whether the named constraints, given chains and candidates admit
        any grid: True, False, or None on a spent time limit."""
        status, _ = self._solve(ANY_GRID)
        if status == UNKNOWN:
            return None
        return status != cp_model.INFEASIBLE

    def prove(self):
        result = self.refute()
        if result is not None:
            return result
        # That proves the claim only if some grid is left at all; none means
        # the named constraints contradict themselves or the candidates, and
        # would "prove" any claim.
        admits = self.admits_grid()
        if admits is None:
            return ProofResult("timeout")
        return ProofResult("proved" if admits else "contradictory")

    def _settled(self, poster):
        """Whether every cell of `poster` has one candidate. Only meant for a
        step with a grid left: the constraint then holds on every grid there is,
        since a violated one would have left none."""
        return bool(poster.cells) and all(
            len(self.candidates[c]) == 1 for c in poster.cells
        )

    def _trial_negations(self):
        """The negations a deletion trial must find infeasible. A `Place`
        takes one solve for all its removed digits, since a grid with the
        cell on any of them is a grid for some single negation."""
        if not isinstance(self.claim, Place):
            return self.claim.negations(self.candidates)
        removed = sorted(set(self.candidates[self.claim.cell]) - set(self.claim.digits))
        if not removed:
            return []
        domain = cp_model.Domain.FromValues(removed)
        cell = self.claim.cell
        return [
            Poster(
                [cell],
                lambda m, x: m.AddLinearExpressionInDomain(x[cell], domain),
            )
        ]

    def irreducible(self, proved=False):
        result = ProofResult("proved") if proved else self.prove()
        if result.status in ("refuted", "timeout"):
            return IrreducibleResult(result.status, None, result.witness)
        negations = self._trial_negations() if result.status == "proved" else [ANY_GRID]

        kept, checked = self, True
        for pair in self.named:
            trial = replace(kept, named=tuple(p for p in kept.named if p is not pair))
            if result.status == "proved" and self._settled(pair[1]):
                # Every grid obeys it, so removing it leaves a proof as it was.
                kept = trial
                continue
            status, _ = trial._first_grid(negations)
            if status == cp_model.INFEASIBLE:
                kept = trial
            checked = checked and status != UNKNOWN
        return IrreducibleResult(
            result.status, tuple(n for n, _ in kept.named), None, checked
        )

    def propagation(self):
        status, _ = self._solve(ANY_GRID)
        if status == UNKNOWN:
            raise TimeoutError(
                f"CP-SAT hit the {self.time_limit}s limit checking that the named "
                "constraints admit a grid; no verdict"
            )
        if status == cp_model.INFEASIBLE:
            raise ValueError(
                f"the named constraints {[name for name, _ in self.named]} admit "
                "no grid with these candidates and given chains: they are "
                "contradictory"
            )
        eliminations = []
        for negation in self.claim.negations(self.candidates):
            units = [("negated claim", negation), *self.named, *self.given_chains]
            candidates = {c: set(d) for c, d in self.candidates.items()}
            if not self._propagate(candidates, units, eliminations):
                return PropagationResult(False, tuple(eliminations))
        return PropagationResult(True, tuple(eliminations))

    def settle(self):
        """Propagation over the named constraints and given chains from the
        candidates as they stand, with no claim and no check that they admit a
        grid: a contradiction is an answer here, not an error. It runs to the
        end, setting aside a constraint that holds an emptied cell. The
        contradiction is every cell some constraint empties from the grid just
        before the first emptying, so it does not depend on which constraint
        comes first in the registry."""
        candidates = {c: set(d) for c, d in self.candidates.items()}
        units = [*self.named, *self.given_chains]
        before = None
        changed = True
        while changed:
            changed = False
            for by, poster in units:
                if any(not candidates[c] for c in poster.cells):
                    continue
                removed = self._unsupported(by, poster, candidates)
                if before is None and any(
                    candidates[c] == set(digits) for c, digits in removed.items()
                ):
                    before = {c: set(d) for c, d in candidates.items()}
                for cell, digits in removed.items():
                    candidates[cell] -= set(digits)
                    changed = True
        clash = {c for c, d in candidates.items() if not d}
        if before is not None:
            for by, poster in units:
                for cell, digits in self._unsupported(by, poster, before).items():
                    if before[cell] == set(digits):
                        clash.add(cell)
        return Settled(candidates, tuple(c for c in candidates if c in clash))

    def _unsupported(self, by, poster, candidates):
        cells = poster.cells
        supported = {c: set() for c in cells}
        for cell in cells:
            for digit in sorted(candidates[cell] - supported[cell]):
                m = cp_model.CpModel()
                x = _variables(m, {c: candidates[c] for c in cells})
                poster.post(m, x)
                m.Add(x[cell] == digit)
                status, s = self._run(m)
                if status in SOLVED:
                    for c in cells:
                        supported[c].add(s.Value(x[c]))
                elif status == UNKNOWN:
                    raise TimeoutError(
                        f"CP-SAT hit the {self.time_limit}s limit testing "
                        f"{digit} in {cell} against {by!r}; no verdict"
                    )
        return {
            c: tuple(sorted(candidates[c] - supported[c]))
            for c in cells
            if candidates[c] - supported[c]
        }

    def _propagate(self, candidates, units, eliminations):
        changed = True
        while changed:
            changed = False
            for by, poster in units:
                removed = self._unsupported(by, poster, candidates)
                for cell, digits in removed.items():
                    candidates[cell] -= set(digits)
                    eliminations.append(Elimination(by, cell, digits))
                    changed = True
                if any(not candidates[c] for c in poster.cells):
                    return True
        return False


def prove(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    claim: Claim,
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
) -> ProofResult:
    """Whether `claim` follows from `candidates` and the constraints in
    `registry` that `names` picks, with the `given` chains assumed.

    `candidates` maps every cell (0-based (row, column)) to the digits it may
    hold, and the board is whatever cells it holds. Returns "proved" only when
    every solve the claim needs is infeasible and the named constraints, given
    chains and candidates still admit some grid; "contradictory" when they
    admit none, since then every claim would pass; "refuted" with the first
    witness found; and "timeout" when no solve found a grid but one ran out of
    `time_limit` seconds -- a timeout is never a proof. Never changes
    `candidates`.

    Raises ValueError naming a cell with no candidates, a name missing from
    `registry`, or a cell of a constraint, claim or given chain that is not in
    `candidates`, a constraint that touches a cell it does not declare, a claim
    that is not a `Chain`, `Place` or `Either`, or a model CP-SAT rejects.
    """
    return _step(candidates, registry, names, claim, given, time_limit, workers).prove()


def irreducible(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    claim: Claim,
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
    proved: bool = False,
) -> IrreducibleResult:
    """An irreducible set of the named constraints behind `prove`'s verdict.
    Takes `prove`'s arguments and raises its ValueErrors.

    One greedy pass over `names` in the order given drops each constraint
    whose removal leaves every solve infeasible: each negation's solve on
    "proved", the solve that rules out no grid on "contradictory". One pass is
    enough, since removing a constraint never makes a feasible model
    infeasible. Earlier names are tried first, so a caller lists a constraint
    last to keep it when there is a choice. The given chains always stay. The
    set is irreducible, not the smallest: another set may be shorter. Never
    changes `candidates`.

    `proved=True` is a promise that the caller already got "proved" from
    `prove` on these same arguments, and the first proof is not run again; on
    any other step it gives a wrong set.
    """
    return _step(
        candidates, registry, names, claim, given, time_limit, workers
    ).irreducible(proved)


def refute(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    claim: Claim,
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
) -> ProofResult | None:
    """`prove` without its last solve: "refuted" with a witness, "timeout", or
    None when every negation of the claim is infeasible, which is not yet a
    proof: that needs some grid left (`admits_grid`).
    Takes `prove`'s arguments and raises its ValueErrors."""
    return _step(
        candidates, registry, names, claim, given, time_limit, workers
    ).refute()


def admits_grid(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
) -> bool | None:
    """Whether the constraints `names` picks, the `given` chains and the
    candidates admit any grid: None when the solve spent `time_limit`.
    Takes `prove`'s arguments and raises its ValueErrors."""
    return _step(
        candidates,
        registry,
        names,
        Either(()),
        given,
        time_limit,
        workers,
    ).admits_grid()


def propagation(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    claim: Claim,
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
) -> PropagationResult:
    """Whether one-constraint propagation alone proves the claim, by emptying a
    cell under its negation.
    Takes `prove`'s arguments and raises its ValueErrors.

    Each named constraint, given chain and the negated claim is taken alone:
    a digit leaves a cell when that one constraint has no completion using
    it, tested by a CP-SAT solve, and the loop repeats until nothing changes.
    The answer is yes when some cell runs out of candidates. A `Place` runs
    the loop once per digit it removes, with the cell fixed to that digit,
    and the answer is yes only when every run empties a cell; the first run
    that does not ends the search. Never changes `candidates`.

    Raises ValueError, too, when the named constraints, given chains and
    candidates admit no grid -- the input `prove` calls "contradictory", on
    which propagation would empty a cell for any claim -- and TimeoutError
    when one solve spends `time_limit` seconds: a timeout is never a verdict.
    """
    return _step(
        candidates, registry, names, claim, given, time_limit, workers
    ).propagation()


def settle(
    candidates: Mapping[Cell, Collection[int]],
    registry: Mapping[str, Poster],
    names: Iterable[str],
    *,
    given: Iterable[Chain] = (),
    time_limit: float = 10.0,
    workers: int = 1,
) -> Settled:
    """The candidates one-constraint propagation leaves, and the cells of its
    contradiction. Takes `prove`'s arguments, less the claim, and raises its
    ValueErrors; unlike `propagation` it does not refuse candidates that admit
    no grid. Raises TimeoutError when one solve spends `time_limit` seconds.
    Never changes `candidates`."""
    return _step(
        candidates, registry, names, Either(()), given, time_limit, workers
    ).settle()
