"""Interval arithmetic with outward rounding, and proofs by cutting a box into smaller boxes.

``prove_positive(f, box)`` answers "is f above zero everywhere in this box?" for every point, not
for the points somebody sampled. Use it for clearances, stability margins, design envelopes and
"does this hold for every setting of the sliders".
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .core import Finding, Strength, Verdict

INF = math.inf


def _down(x: float, steps: int = 1) -> float:
    for _ in range(steps):
        x = math.nextafter(x, -INF)
    return x


def _up(x: float, steps: int = 1) -> float:
    for _ in range(steps):
        x = math.nextafter(x, INF)
    return x


@dataclass(frozen=True)
class Interval:
    """Every real number from lo to hi. Results always contain the true answer."""

    lo: float
    hi: float

    def __post_init__(self):
        if not self.lo <= self.hi:
            raise ValueError(f"empty interval [{self.lo}, {self.hi}]")

    @staticmethod
    def of(x) -> Interval:
        return x if isinstance(x, Interval) else Interval(float(x), float(x))

    @property
    def mid(self) -> float:
        return self.lo + (self.hi - self.lo) / 2

    @property
    def width(self) -> float:
        return self.hi - self.lo

    def __neg__(self):
        return Interval(-self.hi, -self.lo)

    def __add__(self, other):
        o = Interval.of(other)
        # Adding zero is exact, and staying at zero keeps square roots of sums of squares possible.
        lo = self.lo + o.lo if 0 in (self.lo, o.lo) else _down(self.lo + o.lo)
        hi = self.hi + o.hi if 0 in (self.hi, o.hi) else _up(self.hi + o.hi)
        return Interval(lo, hi)

    __radd__ = __add__

    def __sub__(self, other):
        return self + (-Interval.of(other))

    def __rsub__(self, other):
        return Interval.of(other) + (-self)

    def __mul__(self, other):
        if other is self:
            return self**2  # the same number twice, so the result cannot be negative
        o = Interval.of(other)
        p = [self.lo * o.lo, self.lo * o.hi, self.hi * o.lo, self.hi * o.hi]
        return Interval(_down(min(p)), _up(max(p)))

    __rmul__ = __mul__

    def __truediv__(self, other):
        o = Interval.of(other)
        if o.lo <= 0 <= o.hi:
            raise ZeroDivisionError("the divisor's interval contains zero")
        q = [self.lo / o.lo, self.lo / o.hi, self.hi / o.lo, self.hi / o.hi]
        return Interval(_down(min(q)), _up(max(q)))

    def __rtruediv__(self, other):
        return Interval.of(other) / self

    def __pow__(self, n: int):
        if n != int(n) or n < 0:
            raise ValueError("whole, non-negative powers only")
        if n == 0:
            return Interval(1.0, 1.0)
        a, b = self.lo**n, self.hi**n
        lo, hi = min(a, b), max(a, b)
        if n % 2 == 0 and self.lo <= 0 <= self.hi:
            return Interval(0.0, _up(hi, 2))
        return Interval(_down(lo, 2), _up(hi, 2))


# The C library's sin, cos and sqrt are accurate to about one unit in the last place, not proven to
# be. Four steps outward is a margin, and it is the one assumption this module makes.
_LIBM = 4


def sqrt(x):
    if not isinstance(x, Interval):
        return math.sqrt(x)
    if x.lo < 0:
        raise ValueError("square root of an interval that reaches below zero")
    return Interval(max(0.0, _down(math.sqrt(x.lo))), _up(math.sqrt(x.hi)))


def _contains_angle(lo: float, hi: float, angle: float) -> bool:
    turn = 2 * math.pi
    k = math.ceil((lo - angle) / turn - 1e-9)
    return angle + k * turn <= hi + 1e-9 * max(1.0, abs(hi))


def cos(x):
    if not isinstance(x, Interval):
        return math.cos(x)
    if x.width >= 2 * math.pi:
        return Interval(-1.0, 1.0)
    a, b = math.cos(x.lo), math.cos(x.hi)
    hi = 1.0 if _contains_angle(x.lo, x.hi, 0.0) else min(1.0, _up(max(a, b), _LIBM))
    lo = -1.0 if _contains_angle(x.lo, x.hi, math.pi) else max(-1.0, _down(min(a, b), _LIBM))
    return Interval(lo, hi)


def sin(x):
    if not isinstance(x, Interval):
        return math.sin(x)
    half = Interval(_down(math.pi / 2), _up(math.pi / 2))
    return cos(x - half)


def prove_positive(
    f: Callable,
    box: Sequence[tuple[float, float]],
    names: Sequence[str] = (),
    budget: int = 50_000,
    smallest: float = 1e-9,
) -> Verdict:
    """Prove f > 0 on the whole box, or return a point where it is not, or say how much is left.

    The box with the worst lower bound is always cut next, so the effort goes where the question
    is hard. A PASS gives ``at_least``: f never falls below it.
    """
    names = list(names) or [f"x{i}" for i in range(len(box))]
    start = tuple(Interval(*map(float, side)) for side in box)
    span = [max(s.width, 1e-300) for s in start]

    def bound(b):
        try:
            return Interval.of(f(*b)).lo
        except (ZeroDivisionError, ValueError):
            return -INF

    def tell(point):
        return ", ".join(f"{n}={v:.6g}" for n, v in zip(names, point, strict=True))

    heap, count, cuts = [(bound(start), 0, start)], 1, 0
    while heap and heap[0][0] <= 0:
        lo, _, b = heapq.heappop(heap)
        point = [s.mid for s in b]
        try:
            value = Interval.of(f(*[Interval.of(v) for v in point]))
            if value.hi <= 0:
                return Verdict.of(
                    [Finding("not positive", tell(point), amount=value.hi)], Strength.CERTIFIED, cuts=cuts
                )
        except (ZeroDivisionError, ValueError):
            pass
        widest = max(range(len(b)), key=lambda i: b[i].width / span[i])
        if cuts >= budget or b[widest].width / span[widest] < smallest:
            heapq.heappush(heap, (lo, -1, b))
            open_ = [h for h in heap if h[0] <= 0]
            share = sum(math.prod(s.width / w for s, w in zip(h[2], span, strict=True)) for h in open_)
            return Verdict.of(
                [Finding(f"{share:.2%} of the box is undecided", tell(point), doubt=True)],
                Strength.CERTIFIED,
                cuts=cuts,
                undecided=share,
            )
        side = b[widest]
        for part in (Interval(side.lo, side.mid), Interval(side.mid, side.hi)):
            child = (*b[:widest], part, *b[widest + 1 :])
            count += 1
            heapq.heappush(heap, (bound(child), count, child))
        cuts += 1
    return Verdict.of([], Strength.CERTIFIED, cuts=cuts, at_least=heap[0][0] if heap else None)
