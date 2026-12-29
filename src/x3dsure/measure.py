"""Does the world agree? Comparison with measurements, and honest statistics for small samples."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .core import Finding, Kind, Strength, Verdict


@dataclass(frozen=True)
class Quantity:
    """A value with its standard uncertainty, and how anyone knows it."""

    value: float
    u: float = 0.0
    unit: str = ""
    source: str = ""


def agrees(
    model: Quantity, data: Quantity, required: float, u_numeric: float = 0.0, k: float = 2.0
) -> Verdict:
    """After ASME V&V 20: E = S - D, judged against the uncertainty of the comparison.

    ``required`` is how close the model must be to be useful. Say it before you look.
    PASS: even in the worst case the model is close enough. FAIL: even in the best case it is not.
    UNKNOWN: the measurement is too blunt to tell, so buy a better measurement and not a better model.
    """
    if model.unit != data.unit:
        return _validated([Finding(f"units differ: {model.unit or 'none'} and {data.unit or 'none'}")])
    miss = model.value - data.value
    u = math.sqrt(model.u**2 + data.u**2 + u_numeric**2)
    facts = {"E": miss, "u_val": u, "band": k * u, "required": required, "source": data.source}
    if abs(miss) + k * u <= required:
        return _validated([], **facts)
    doubt = abs(miss) - k * u <= required
    text = "the uncertainty is too wide to decide" if doubt else "the model misses the measurement"
    return _validated(
        [
            Finding(
                f"{text}: {miss:+.4g} +/- {k * u:.2g} {data.unit}, required {required:.4g}",
                way_out="measure more closely" if doubt else "",
                amount=miss,
                doubt=doubt,
            )
        ],
        **facts,
    )


def _validated(findings, **facts) -> Verdict:
    verdict = Verdict.of(findings, Strength.SAMPLED, **facts)
    verdict.kind = Kind.VALIDATED
    return verdict


def series_agrees(model: Sequence[float], data: Sequence[float], u: float, k: float = 2.0) -> Verdict:
    """Compare a whole curve. A run of misses on one side is reported even when each is small.

    Being inside the band is not enough: errors that all lean one way are a wrong law, not noise.
    """
    miss = [m - d for m, d in zip(model, data, strict=True)]
    worst = max(range(len(miss)), key=lambda i: abs(miss[i]))
    out = []
    if abs(miss[worst]) > k * u:
        out.append(
            Finding(
                f"worst miss {miss[worst]:+.4g}, allowed {k * u:.4g}",
                f"point {worst + 1}",
                amount=miss[worst],
            )
        )
    longest = run = 1
    for a, b in zip(miss, miss[1:], strict=False):
        run = run + 1 if a * b > 0 else 1
        longest = max(longest, run)
    if not out and len(miss) >= 6 and longest == len(miss) and max(map(abs, miss)) > 0.5 * u:
        out.append(
            Finding(
                f"all {len(miss)} misses lean the same way",
                way_out="suspect the law or an offset",
                doubt=True,
            )
        )
    return _validated(out, misses=miss, longest_run=longest)


def share(hits: int, tries: int, z: float = 1.96) -> tuple[float, float, float]:
    """A proportion with its Wilson interval. 9 of 10 is 90 %, and also "somewhere from 60 to 98 %"."""
    if tries == 0:
        return math.nan, 0.0, 1.0
    p = hits / tries
    centre = (p + z * z / (2 * tries)) / (1 + z * z / tries)
    half = z * math.sqrt(p * (1 - p) / tries + z * z / (4 * tries * tries)) / (1 + z * z / tries)
    return p, max(0.0, centre - half), min(1.0, centre + half)


def worst_rate_after_none(tries: int, confidence: float = 0.95) -> float:
    """No failure in n tries does not mean a failure rate of nought. For 95 % it is about 3 / n."""
    return 1 - (1 - confidence) ** (1 / tries)


def tries_needed(rate: float, confidence: float = 0.95) -> int:
    """Clean tries needed before you may say "fails less often than ``rate``"."""
    return math.ceil(math.log(1 - confidence) / math.log(1 - rate))


def better(a_hits: int, a_tries: int, b_hits: int, b_tries: int) -> float:
    """Chance of a gap this large if A and B were equally good (Fisher's exact test, two-sided)."""
    n, k = a_tries + b_tries, a_hits + b_hits
    total = math.comb(n, a_tries)
    p = [
        math.comb(k, i) * math.comb(n - k, a_tries - i) / total
        for i in range(max(0, a_tries - n + k), min(k, a_tries) + 1)
    ]
    seen = math.comb(k, a_hits) * math.comb(n - k, a_tries - a_hits) / total
    return min(1.0, sum(q for q in p if q <= seen * (1 + 1e-9)))


def power_law(x: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    """(coefficient, exponent) of y = c x^n, by least squares on logarithms."""
    lx, ly = [math.log(v) for v in x], [math.log(v) for v in y]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    n = sum((a - mx) * (b - my) for a, b in zip(lx, ly, strict=True)) / sum((a - mx) ** 2 for a in lx)
    return math.exp(my - n * mx), n
