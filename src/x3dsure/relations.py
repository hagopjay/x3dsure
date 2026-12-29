"""Checking without knowing the answer: say how the answer must change when the question does.

Nobody knows the right drag of your aircraft. Everybody knows that it must not change when you turn
the whole wind tunnel round. These are metamorphic relations, and they need no reference result.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from .core import Finding, Strength, Verdict


@dataclass(frozen=True)
class Relation:
    """``change(question)`` makes a second question; ``expect(answer)`` says what its answer must be."""

    name: str
    change: Callable[[Any], Any]
    expect: Callable[[Any], Any] = lambda answer: answer


def _far(a, b, tolerance: float) -> float | None:
    """How far apart two answers are, relative to their size. None if they are close enough."""
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            return math.inf
        misses = [m for x, y in zip(a, b, strict=True) if (m := _far(x, y, tolerance)) is not None]
        return max(misses, default=None)
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        miss = abs(a - b) / max(abs(a), abs(b), 1e-300) if a != b else 0.0
        return miss if not miss <= tolerance else None
    return None if a == b else math.inf


def holds(
    solve: Callable[[Any], Any],
    questions: Sequence[Any],
    relations: Sequence[Relation],
    tolerance: float = 1e-6,
) -> Verdict:
    """Try each relation on each question."""
    out = []
    for r in relations:
        worst, at = 0.0, None
        for q in questions:
            miss = _far(solve(r.change(q)), r.expect(solve(q)), tolerance)
            if miss is not None and miss > worst:
                worst, at = miss, q
        if at is not None:
            out.append(Finding(f"breaks the relation: {r.name}", str(at)[:120], amount=worst))
    return Verdict.of(out, Strength.SAMPLED, relations=len(relations), questions=len(questions))


def agree(
    ways: dict[str, Callable[[Any], Any]], questions: Sequence[Any], tolerance: float = 1e-6
) -> Verdict:
    """Ask two or more independent programs the same question. Disagreement proves that one is wrong.

    Agreement proves less: programs written from one book share its mistakes.
    """
    names, out = list(ways), []
    for q in questions:
        answers = {n: ways[n](q) for n in names}
        for n in names[1:]:
            miss = _far(answers[n], answers[names[0]], tolerance)
            if miss is not None:
                out.append(
                    Finding(
                        f"{names[0]} says {answers[names[0]]}, {n} says {answers[n]}",
                        str(q)[:120],
                        amount=miss,
                    )
                )
    return Verdict.of(out, Strength.SAMPLED, questions=len(questions))


def survives(
    there: Callable[[Any], Any],
    back: Callable[[Any], Any],
    subjects: Sequence[Any],
    same: Callable[[Any, Any], bool] = lambda a, b: a == b,
) -> Verdict:
    """The round trip. What does not come home was lost on the way out or on the way back."""
    out = [
        Finding("does not survive the round trip", str(s)[:120])
        for s in subjects
        if not same(back(there(s)), s)
    ]
    return Verdict.of(out, Strength.SAMPLED, subjects=len(subjects))
