"""Is the program solving its equations? Ask how fast the error shrinks, not how small it is."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from .core import CannotJudge, Finding, Strength, Verdict


def orders(sizes: Sequence[float], errors: Sequence[float]) -> list[float]:
    """Observed order between neighbours. ``sizes`` are step sizes, any refinement ratio."""
    return [
        math.log(e0 / e1) / math.log(h0 / h1) if e0 > 0 and e1 > 0 else math.nan
        for h0, h1, e0, e1 in zip(sizes, sizes[1:], errors, errors[1:], strict=False)
    ]


def converges(
    error_at: Callable[[float], float],
    sizes: Sequence[float],
    promised: float,
    slack: float = 0.15,
    floor: float = 1e-13,
) -> Verdict:
    """Compare the observed order with the promised one, on a problem whose answer is known.

    The answer may be invented: choose a solution, derive the load that would cause it, solve, and
    compare (the method of manufactured solutions). ``error_at(h)`` returns that error.
    """
    errors = [float(error_at(h)) for h in sizes]
    if min(errors) < floor:
        raise CannotJudge(
            "the error reached rounding level, so its slope means nothing: use coarser steps or a harder solution"
        )
    seen = orders(sizes, errors)
    out = []
    if seen[-1] < promised - slack:
        story = (
            "it has stopped shrinking, so the program is converging to a wrong answer"
            if seen[-1] < 0.25
            else "a whole order or more is lost"
            if seen[-1] < promised - 0.75
            else "it is slower than promised"
        )
        out.append(
            Finding(
                f"order {seen[-1]:.2f} where {promised:g} is promised: {story}",
                when=f"h = {sizes[-1]:.4g}",
                amount=seen[-1],
            )
        )
    elif seen[-1] > promised + 0.5:
        out.append(
            Finding(
                f"order {seen[-1]:.2f} is better than promised, so the test problem may be too easy",
                amount=seen[-1],
                doubt=True,
            )
        )
    return Verdict.of(out, Strength.SAMPLED, sizes=list(sizes), errors=errors, orders=seen)


@dataclass(frozen=True)
class Estimate:
    """A number with the error bar it earned."""

    value: float
    band: float
    order: float
    extrapolated: float

    def __str__(self) -> str:
        return f"{self.value:.6g} +/- {self.band:.2g} (order {self.order:.2f}, limit {self.extrapolated:.6g})"


def grid_estimate(
    coarse: float, medium: float, fine: float, ratio: float = 2.0, safety: float = 1.25
) -> Estimate:
    """Roache's grid convergence index from three meshes, for a problem with no known answer."""
    d1, d2 = medium - coarse, fine - medium
    if d2 == 0:
        raise CannotJudge("the two finest meshes agree exactly, so no order can be read")
    if d1 * d2 < 0:
        raise CannotJudge("the answers swing from side to side: these meshes are too coarse to read an order")
    p = math.log(abs(d1 / d2)) / math.log(ratio)
    if p <= 0.1:
        raise CannotJudge("the steps between meshes are not shrinking")
    gain = ratio**p - 1
    return Estimate(fine, safety * abs(d2) / gain, p, fine + d2 / gain)


def claim_holds(claimed: float, estimate: Estimate, tolerance: float) -> Verdict:
    """Is a stated number within ``tolerance`` (absolute) of the re-solved one, error bar included?"""
    miss = abs(claimed - estimate.value)
    facts = {"claimed": claimed, "solved": estimate.value, "band": estimate.band}
    if miss + estimate.band <= tolerance:
        return Verdict.of([], Strength.SAMPLED, **facts)
    doubt = miss - estimate.band <= tolerance
    text = "the error bar is too wide to decide" if doubt else "the claim is out of tolerance"
    return Verdict.of(
        [
            Finding(
                f"{text}: claimed {claimed:.6g}, solved {estimate}",
                amount=claimed - estimate.value,
                doubt=doubt,
            )
        ],
        Strength.SAMPLED,
        **facts,
    )


def conserved(values: Sequence[float], tolerance: float, name: str = "energy") -> Verdict:
    """Does a quantity that must not change stay put? Tells a steady drift from a bounded wobble."""
    start = values[0]
    scale = abs(start) or 1.0
    miss = [(v - start) / scale for v in values]
    worst = max(miss, key=abs)
    out = []
    if abs(worst) > tolerance:
        third = max(1, len(miss) // 3)
        early, late = max(map(abs, miss[:third])), max(map(abs, miss[-third:]))
        way = "drifts, so longer runs will be worse" if late > 2 * early else "wobbles inside a band"
        out.append(
            Finding(
                f"{name} {way}: {worst:+.3g} of its start value", f"step {miss.index(worst)}", amount=worst
            )
        )
    return Verdict.of(out, Strength.SAMPLED, worst=worst)
