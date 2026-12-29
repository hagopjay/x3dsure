"""Logic that must hold in every order: a small explicit-state model checker.

Use it for doors and interlocks, quests and levels, user interfaces, protocols, build pipelines.
It visits every state that can be reached, tries every order of events that share one instant, and
returns the shortest way to anything forbidden.
"""

from __future__ import annotations

import itertools
import random
from collections import deque
from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass

from .core import Finding, Strength, Verdict

State = Hashable
Event = Hashable


@dataclass
class Model:
    """``events(s)`` lists what the world may do in state s; ``step(s, e)`` is what the system does.

    ``together`` is how many events may share one timestamp. X3D leaves their order open
    (ISO/IEC 19775-1, 4.4.8.3), so 1 is a hope and 3 is a test.
    ``excludes(a, b)`` says that two events can never fall in the same instant.
    """

    start: Iterable[State]
    events: Callable[[State], Iterable[Event]]
    step: Callable[[State, Event], State]
    together: int = 1
    excludes: Callable[[Event, Event], bool] = lambda a, b: False

    def moments(self, s: State) -> Iterable[tuple[Event, ...]]:
        available = list(self.events(s))
        for n in range(1, self.together + 1):
            for group in itertools.combinations(available, n):
                if not any(self.excludes(a, b) for a, b in itertools.combinations(group, 2)):
                    yield group

    def after(self, s: State, order: Iterable[Event]) -> State:
        for e in order:
            s = self.step(s, e)
        return s


@dataclass
class Space:
    """What an exploration found."""

    parent: dict[State, tuple[State, tuple[Event, ...]] | None]
    moves: dict[State, set[State]]
    transitions: int
    complete: bool

    def path(self, s: State) -> list[tuple[tuple[Event, ...], State]]:
        out = []
        while (link := self.parent[s]) is not None:
            out.append((link[1], s))
            s = link[0]
        return out[::-1]


def explore(model: Model, limit: int = 200_000) -> Space:
    """Breadth first, so the first path to any state is a shortest one."""
    parent: dict = {s: None for s in model.start}
    moves: dict = {}
    queue, transitions = deque(parent), 0
    while queue:
        s = queue.popleft()
        moves[s] = set()
        for group in model.moments(s):
            for order in itertools.permutations(group):
                t = model.after(s, order)
                transitions += 1
                moves[s].add(t)
                if t not in parent:
                    if len(parent) >= limit:
                        return Space(parent, moves, transitions, False)
                    parent[t] = (s, order)
                    queue.append(t)
    return Space(parent, moves, transitions, True)


def _story(path) -> str:
    return " ; then ".join("+".join(map(str, order)) for order, _ in path) or "it starts"


def check(
    model: Model,
    never: dict[str, Callable[[State], bool]] | None = None,
    can_always: dict[str, Callable[[State], bool]] | None = None,
    limit: int = 200_000,
) -> Verdict:
    """``never``: states that must not be reachable. ``can_always``: goals that must stay reachable.

    Ask for both. A machine that is switched off passes every safety rule.
    """
    space = explore(model, limit)
    out: list[Finding] = []
    for name, bad in (never or {}).items():
        hit = next((s for s in space.parent if bad(s)), None)  # insertion order is depth order
        if hit is not None:
            path = space.path(hit)
            out.append(Finding(f"{name} can happen", str(hit), _story(path), amount=len(path)))
    backward: dict = {}
    for s, targets in space.moves.items():
        for t in targets:
            backward.setdefault(t, []).append(s)
    for name, goal in (can_always or {}).items():
        good = {s for s in space.parent if goal(s)}
        queue = list(good)
        while queue:
            for s in backward.get(queue.pop(), ()):
                if s not in good:
                    good.add(s)
                    queue.append(s)
        stuck = [s for s in space.parent if s not in good]
        if stuck and space.complete:
            path = space.path(stuck[0])
            out.append(
                Finding(
                    f"{name} can be lost for ever, in {len(stuck)} of {len(space.parent)} states",
                    str(stuck[0]),
                    _story(path),
                    amount=len(stuck),
                )
            )
        elif stuck:
            out.append(Finding(f"{name} was not settled before the limit", doubt=True))
    if not space.complete:
        out.append(Finding(f"stopped at {limit} states, so nothing beyond them was seen", doubt=True))
    strength = Strength.PROVED if space.complete else Strength.BOUNDED
    return Verdict.of(
        out, strength, states=len(space.parent), transitions=space.transitions, complete=space.complete
    )


def races(model: Model, limit: int = 50_000, show: Callable[[State], Hashable] = lambda s: s) -> Verdict:
    """Instants whose result depends on the order of events. ``show`` picks the part that matters.

    A race is not always a fault, so these are doubts. Each one is a place where two correct
    browsers may disagree.
    """
    space = explore(model, limit)
    out, seen = [], set()
    for s in space.moves:
        for group in model.moments(s):
            if len(group) < 2:
                continue
            ends: dict = {}
            for order in itertools.permutations(group):
                ends.setdefault(show(model.after(s, order)), order)
            key = tuple(sorted(map(str, group)))
            if len(ends) > 1 and key not in seen:
                seen.add(key)
                a, b = list(ends.items())[:2]
                out.append(
                    Finding(
                        f"{'+'.join(key)} in one instant ends as {a[0]} or as {b[0]}",
                        str(s),
                        _story(space.path(s)),
                        "make the result the same in both orders",
                        doubt=True,
                    )
                )
    return Verdict.of(out, Strength.PROVED if space.complete else Strength.BOUNDED, states=len(space.parent))


def random_walk(
    model: Model, bad: Callable[[State], bool], moments: int, seed: int = 0, shuffle: bool = True
) -> int | None:
    """What clicking about would find: the moment the bad state appears, or None.

    The baseline to beat. In the film 200,000 random moments found nothing where the checker
    needed two.
    """
    rng = random.Random(seed)
    start = list(model.start)
    s = rng.choice(start)
    for n in range(1, moments + 1):
        options = list(model.moments(s))
        if not options:
            s = rng.choice(start)
            continue
        order = list(rng.choice(options))
        if shuffle:
            rng.shuffle(order)
        s = model.after(s, order)
        if bad(s):
            return n
    return None


def inductive(variables, assume, invariant, step) -> Verdict:
    """Does ``invariant`` survive one step from any state, including unreachable and unbounded ones?

    ``variables`` are Z3 constants, ``step`` returns (constraints, next values). Needs z3-solver.
    One step is enough for all time: this is induction, so the count of people or parts may grow
    without limit.
    """
    import z3

    constraints, after = step(*variables)
    solver = z3.Solver()
    solver.add(assume(*variables), invariant(*variables), constraints, z3.Not(invariant(*after)))
    answer = solver.check()
    if answer == z3.unsat:
        return Verdict.of([], Strength.PROVED, solver="z3")
    if answer == z3.sat:
        return Verdict.of(
            [
                Finding(
                    "one step breaks the invariant",
                    str(solver.model()),
                    way_out="strengthen the invariant, or mend the step",
                )
            ],
            Strength.PROVED,
        )
    return Verdict.of([Finding("z3 could not decide", doubt=True)], Strength.PROVED)
