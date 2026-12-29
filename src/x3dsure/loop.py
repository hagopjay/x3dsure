"""Propose, check, mend. The proposer may be a person, a script or a language model. The check may not be the proposer."""

from __future__ import annotations

import random
import statistics
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .core import Finding, Report, Status, Suite


class Feedback(Enum):
    """How much of a verdict is passed on. The difference is worth measuring in your own work."""

    LIGHT = "light"  # right or wrong
    WHERE = "where"  # and where, and when
    FULL = "full"  # and what is wrong, by how much, and which way is out

    def cut(self, findings: Iterable[Finding]) -> list[Finding]:
        if self is Feedback.LIGHT:
            return [Finding("wrong")]
        if self is Feedback.WHERE:
            return [Finding("wrong", f.where, f.when) for f in findings]
        return list(findings)


@dataclass
class Attempt:
    subject: Any
    report: Report


@dataclass
class Outcome:
    accepted: bool
    attempts: list[Attempt] = field(default_factory=list)
    why: str = ""

    @property
    def result(self) -> Any:
        return self.attempts[-1].subject if self.accepted else None


def mend(
    first: Any,
    suite: Suite,
    propose: Callable[[Any, list[Finding]], Any],
    tries: int = 10,
    feedback: Feedback = Feedback.FULL,
    accept_doubt: bool = False,
    key: Callable[[Any], Any] | None = None,
) -> Outcome:
    """Ask, check, answer with the findings, ask again.

    Stops when the suite passes, when tries run out, or when the proposer repeats itself, because
    the same answer to the same finding will not become right.
    """
    subject, history, seen = first, [], set()
    for _ in range(tries):
        report = suite.run(subject)
        history.append(Attempt(subject, report))
        if report.status is Status.PASS or (accept_doubt and report.status is Status.UNKNOWN):
            return Outcome(True, history, "every check passed")
        if key is not None:
            mark = key(subject)
            if mark in seen:
                return Outcome(False, history, "the proposer came back to an answer that was already refused")
            seen.add(mark)
        subject = propose(subject, feedback.cut(f for _, f in report.findings))
    return Outcome(False, history, f"no pass in {tries} tries")


def worth_of_feedback(episode: Callable[[Feedback, int], int], runs: int = 50) -> dict[str, dict[str, float]]:
    """``episode(feedback, seed)`` returns tries used. Compares what each level of detail saves."""
    out = {}
    for level in Feedback:
        used = sorted(episode(level, seed) for seed in range(runs))
        out[level.value] = {
            "median": statistics.median(used),
            "mean": statistics.fmean(used),
            "p90": used[int(0.9 * (runs - 1))],
        }
    return out


def shrink(items: Sequence, still_fails: Callable[[Sequence], bool]) -> list:
    """Zeller's delta debugging: the smallest list that still shows the fault.

    Nobody can read a 4,000-line counterexample. Everybody can read four lines. Every item left at
    the end is needed: removing any one of them makes the fault go away.
    """
    items = list(items)
    if not still_fails(items):
        raise ValueError("the whole list does not show the fault")
    n = 2
    while len(items) >= 2:
        size = max(1, len(items) // n)
        chunks = [items[i : i + size] for i in range(0, len(items), size)]
        for i in range(len(chunks)):
            rest = [x for j, c in enumerate(chunks) if j != i for x in c]
            if still_fails(rest):
                items, n = rest, max(n - 1, 2)
                break
        else:
            if size == 1:
                break
            n = min(len(items), n * 2)
    return items


def shrink_scene(scene, check, wanted: str | None = None):
    """The smallest X3D file that still fails ``check``. ``wanted`` is a text its finding must contain."""
    from lxml import etree

    from .scene import Scene

    def fails(text: bytes) -> bool:
        try:
            v = check(Scene(text))
        except etree.XMLSyntaxError:
            return False
        return v.status in (Status.FAIL, Status.UNKNOWN) and any(
            (wanted or "") in str(f) and "the check itself failed" not in f.what for f in v.findings
        )

    text = scene.text
    if not fails(text):
        raise ValueError("this check does not fail on this scene")
    depth = 1
    while True:
        root = etree.fromstring(text)
        level = [e for e in root.iter() if sum(1 for _ in e.iterancestors()) == depth]
        if not level:
            return Scene(text)
        paths = [root.getroottree().getpath(e) for e in level]

        def keep(chosen, paths=paths, text=text) -> bytes:
            tree = etree.fromstring(text)
            for p in reversed([p for p in paths if p not in set(chosen)]):
                for e in tree.xpath(p):
                    e.getparent().remove(e)
            return etree.tostring(tree)

        if fails(keep([])):
            return Scene(keep([]))
        text = keep(shrink(paths, lambda chosen, keep=keep: fails(keep(chosen))))
        depth += 1


def find_failure(
    make: Callable[[random.Random], Any],
    holds: Callable[[Any], bool],
    tries: int = 1000,
    seed: int = 0,
    simpler: Callable[[Any], Iterable[Any]] | None = None,
) -> tuple[Any, int] | None:
    """Property testing in twenty lines: random subjects until one breaks the rule, then simpler ones."""
    for n in range(tries):
        subject = make(random.Random(seed * 1_000_003 + n))
        if not holds(subject):
            while simpler is not None:
                smaller = next((s for s in simpler(subject) if not holds(s)), None)
                if smaller is None:
                    break
                subject = smaller
            return subject, n + 1
    return None
