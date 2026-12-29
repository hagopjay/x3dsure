"""Which checks earn their place? Everything here works on a table: fault by check, caught or not."""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .core import Status, Suite


@dataclass
class KillMatrix:
    """``caught[fault]`` is the set of checks that reported it. ``costs`` are seconds for each check."""

    caught: dict[str, set[str]]
    checks: list[str]
    costs: dict[str, float] | None = None

    @classmethod
    def run(
        cls, suite: Suite, subjects: Mapping[str, object], baseline: object | None = None, doubts: bool = True
    ) -> KillMatrix:
        """Run the suite on every faulty subject. What it already says about ``baseline`` does not count."""

        def said(report):
            return {
                (v.check, f.what, f.where.split(" (line")[0])
                for v in report.verdicts
                for f in v.findings
                if (doubts or v.status is Status.FAIL)
            }

        known = said(suite.run(baseline)) if baseline is not None else set()
        caught, spent = {}, dict.fromkeys((c.name for c in suite.checks), 0.0)
        for name, subject in subjects.items():
            report = suite.run(subject)
            caught[name] = {check for check, *_ in said(report) - known}
            for v in report.verdicts:
                spent[v.check] += v.seconds / max(1, len(subjects))
        return cls(caught, [c.name for c in suite.checks], spent)

    def by(self, checks: Iterable[str]) -> set[str]:
        wanted = set(checks)
        return {f for f, who in self.caught.items() if who & wanted}

    @property
    def missed(self) -> list[str]:
        return [f for f, who in self.caught.items() if not who]

    def rate(self, checks: Iterable[str] | None = None) -> float:
        return len(self.by(checks if checks is not None else self.checks)) / max(1, len(self.caught))

    def alone(self) -> dict[str, int]:
        """Faults that only this check caught: what you would lose by deleting it."""
        return {c: sum(who == {c} for who in self.caught.values()) for c in self.checks}

    def greedy(self) -> list[tuple[str, int]]:
        """Checks in order of what each adds to those before it, with the running total."""
        left, have, out = list(self.checks), [], []
        while left:
            best = max(left, key=lambda c: len(self.by([*have, c])))
            left.remove(best)
            have.append(best)
            out.append((best, len(self.by(have))))
        return out

    def order_by_value(self) -> list[str]:
        """Which check to run first if you stop at the first failure: catches for each second spent."""
        costs = self.costs or dict.fromkeys(self.checks, 1.0)
        left, faults, out = list(self.checks), dict(self.caught), []
        while left:
            best = max(
                left,
                key=lambda c: (sum(c in who for who in faults.values()) / max(costs[c], 1e-6), -costs[c]),
            )
            left.remove(best)
            out.append(best)
            faults = {f: who for f, who in faults.items() if best not in who}
        return out

    def overlap(self) -> dict[tuple[str, str], float]:
        """1: two checks see the same faults, so they are one check run twice. 0: nothing in common."""
        out = {}
        for a, b in itertools.combinations(self.checks, 2):
            x, y = self.by([a]), self.by([b])
            if x | y:
                out[a, b] = len(x & y) / len(x | y)
        return out

    def smallest_set(self) -> list[str]:
        """A small set of checks that still catches everything this suite catches (greedy)."""
        total, out, have = len(self.by(self.checks)), [], 0
        for check, running in self.greedy():
            if running > have:
                out.append(check)
                have = running
            if have == total:
                break
        return out


def hidden(a: set, b: set) -> dict[str, float]:
    """How many faults did nobody find? Chapman's capture-recapture estimate from two reviewers.

    It assumes that finding a fault with one does not change the chance with the other, and that all
    faults are equally easy. Real checks share blind spots, so read ``hidden`` as a lower guess.
    """
    both = len(a & b)
    total = (len(a) + 1) * (len(b) + 1) / (both + 1) - 1
    var = (len(a) + 1) * (len(b) + 1) * (len(a) - both) * (len(b) - both) / ((both + 1) ** 2 * (both + 2))
    return {"found": len(a | b), "total": total, "hidden": max(0.0, total - len(a | b)), "sd": math.sqrt(var)}
