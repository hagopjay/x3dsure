"""Clearance for every instant, not only for every frame.

If the gap is g, and no point can close it faster than speed V, then nothing can touch for g / V
seconds either side. Enough such stretches cover the whole movement.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from .core import Finding, Strength, Verdict


def segment_gap(p, q, a, b) -> float:
    """Shortest distance between two segments, either of which may be a point."""
    p, q, a, b = (np.asarray(v, float) for v in (p, q, a, b))
    d1, d2, r = q - p, b - a, p - a
    aa, ee, f = d1 @ d1, d2 @ d2, d2 @ r
    if aa < 1e-18 and ee < 1e-18:
        return float(np.linalg.norm(r))
    if aa < 1e-18:
        s, t = 0.0, min(1.0, max(0.0, f / ee))
    else:
        c = d1 @ r
        if ee < 1e-18:
            s, t = min(1.0, max(0.0, -c / aa)), 0.0
        else:
            bb = d1 @ d2
            den = aa * ee - bb * bb
            s = min(1.0, max(0.0, (bb * f - c * ee) / den)) if den > 1e-14 * aa * ee else 0.0
            t = (bb * s + f) / ee
            if t < 0:
                t, s = 0.0, min(1.0, max(0.0, -c / aa))
            elif t > 1:
                t, s = 1.0, min(1.0, max(0.0, (bb - c) / aa))
    return float(np.linalg.norm(r + d1 * s - d2 * t))


@dataclass(frozen=True)
class Capsule:
    """A segment with a thickness: the simplest shape that can safely wrap a bar, a limb or a tool."""

    a: tuple[float, float, float]
    b: tuple[float, float, float]
    radius: float
    name: str = ""

    def gap(self, other: Capsule) -> float:
        return segment_gap(self.a, self.b, other.a, other.b) - self.radius - other.radius


def bodies_gap(moving: Sequence[Capsule], still: Sequence[Capsule]) -> tuple[float, str]:
    """The smallest gap between two sets, and which pair it is."""
    return min(
        ((m.gap(s), f"{m.name or 'moving'} and {s.name or 'still'}") for m in moving for s in still),
        key=lambda x: x[0],
    )


def certify_clear(
    gap: Callable[[float], float],
    speed: float | Callable[[float, float], float],
    start: float,
    end: float,
    margin: float = 0.0,
    finest: float = 1e-6,
    budget: int = 200_000,
) -> Verdict:
    """Show that gap(t) > margin for every t, or give the first time that it is not.

    ``speed`` must be an upper bound on how fast the gap can change: a number, or a function of a
    time span. The certificate is only as good as that bound, so derive it, do not measure it.
    Ordinary floating point is used throughout, so keep ``margin`` well above 1e-9.
    """
    limit = speed if callable(speed) else lambda a, b: speed
    stack, spans, low = [(start, end)], [], math.inf
    while stack:
        a, b = stack.pop()  # leftmost first, so the first hit is the earliest one seen
        mid = (a + b) / 2
        g = gap(mid) - margin
        low = min(low, g + margin)
        if g <= 0:
            return Verdict.of(
                [
                    Finding(
                        f"the gap is {g + margin:.4g}, and {margin:.4g} is needed",
                        when=f"t = {mid:.6g}",
                        amount=g,
                    )
                ],
                Strength.CERTIFIED,
                looks=len(spans) + 1,
                first=mid,
            )
        if g > limit(a, b) * (b - a) / 2:
            spans.append((a, b, g + margin))
        elif b - a < finest or len(spans) + len(stack) > budget:
            return Verdict.of(
                [Finding("too close to call", when=f"t = {mid:.6g}", amount=g, doubt=True)],
                Strength.CERTIFIED,
                looks=len(spans) + 1,
            )
        else:
            stack += [(mid, b), (a, mid)]
    return Verdict.of([], Strength.CERTIFIED, looks=len(spans), least_gap_seen=low, spans=spans)


def frames_see(gap: Callable[[float], float], start: float, end: float, fps: float) -> tuple[bool, float]:
    """What a frame-by-frame check reports: (all clear?, least gap in any frame)."""
    n = round((end - start) * fps)
    low = min(gap(start + k / fps) for k in range(n + 1))
    return low > 0, low


def fps_to_trust(speed: float, thinnest: float) -> float:
    """Frames a second at which something moving this fast cannot skip a body this thin.

    ``thinnest`` is the sum of both thicknesses along the motion. Useful as a budget: when the
    answer is 5,000, stop sampling and certify. It covers a full hit. A graze can be shorter than any frame.
    """
    return speed / thinnest


@dataclass
class Arm:
    """A chain of turning joints. Offsets and axes are written in the frame of the joint before.

    ``radii[i]`` wraps the bar from joint i to joint i+1. ``drums[i]`` is an optional
    (axis, half length, radius) for the housing at joint i. Leave a drum out and the certificate
    is about an arm without that drum: the film's first version made exactly that mistake.
    """

    offsets: Sequence[Sequence[float]]  # one before each joint, then one to the tip
    axes: Sequence[Sequence[float]]
    radii: Sequence[float]
    drums: Sequence[tuple[Sequence[float], float, float] | None] = ()

    def capsules(self, angles: Sequence[float]) -> list[Capsule]:
        frame, at, joints, out = np.eye(3), np.zeros(3), [], []
        drums = list(self.drums) + [None] * (len(self.axes) - len(self.drums))
        for i, (offset, axis, angle) in enumerate(zip(self.offsets, self.axes, angles, strict=False)):
            at = at + frame @ np.asarray(offset, float)
            frame = frame @ rotation(axis, angle)
            joints.append(at)
            if drums[i] is not None:
                direction, half, radius = drums[i]
                d = frame @ np.asarray(direction, float) * half
                out.append(Capsule(tuple(at - d), tuple(at + d), radius, f"drum {i}"))
        joints.append(at + frame @ np.asarray(self.offsets[-1], float))
        out += [
            Capsule(tuple(a), tuple(b), r, f"link {i}")
            for i, (a, b, r) in enumerate(zip(joints, joints[1:], self.radii, strict=False))
        ]
        return out

    def reach(self) -> list[float]:
        """For each joint, the farthest any core point beyond it can be."""
        lengths = [float(np.linalg.norm(o)) for o in self.offsets[1:]]
        extra = max((d[1] for d in self.drums if d is not None), default=0.0)
        return [sum(lengths[i:]) + extra for i in range(len(lengths))]

    def speed_bound(self, turn_rates: Sequence[float]) -> float:
        """No point moves faster than the sum of (turn rate x reach) over the joints."""
        return sum(abs(w) * r for w, r in zip(turn_rates, self.reach(), strict=False))


def rotation(axis, angle: float) -> np.ndarray:
    x, y, z = np.asarray(axis, float) / np.linalg.norm(axis)
    c, s, k = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    return np.array(
        [
            [c + x * x * k, x * y * k - z * s, x * z * k + y * s],
            [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
            [z * x * k - y * s, z * y * k + x * s, c + z * z * k],
        ]
    )
