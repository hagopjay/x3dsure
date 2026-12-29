"""What checking is worth over a long chain of steps, and how to test a tester."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .measure import share


@dataclass(frozen=True)
class Gate:
    """A check seen from outside: how often it stops bad work, and how often it stops good work."""

    catch: float
    false_alarm: float = 0.0


NO_GATE = Gate(0.0)


def step_right(right: float, gate: Gate = NO_GATE, retries: int | None = None) -> float:
    """Chance that a step which passed the gate is right. Refused work is done again, afresh."""
    good, bad = right * (1 - gate.false_alarm), (1 - right) * (1 - gate.catch)
    refused = 1 - good - bad
    if retries is None:
        return good / (good + bad) if good + bad else 0.0
    out, reached = 0.0, 1.0
    for _ in range(retries + 1):
        out += reached * good
        reached *= refused
    return out  # giving up after the last retry counts as not right


def chain(right: float, steps: int, gate: Gate = NO_GATE, retries: int | None = None) -> float:
    """Chance that a whole chain is right, if steps fail independently. Real errors cluster, so test this."""
    return step_right(right, gate, retries) ** steps


def reach(right: float, gate: Gate = NO_GATE, target: float = 0.5) -> float:
    """How many steps until the chance of being right falls to ``target``."""
    p = step_right(right, gate)
    return math.inf if p >= 1 else math.log(target) / math.log(p)


def attempts_per_step(right: float, gate: Gate) -> float:
    """What the gate costs: average tries for each accepted step."""
    accepted = right * (1 - gate.false_alarm) + (1 - right) * (1 - gate.catch)
    return math.inf if accepted == 0 else 1 / accepted


def worth_running(
    right: float, gate: Gate, cost_of_check: float, cost_of_escape: float, cost_of_redo: float
) -> float:
    """Money saved for each step by having this check. Negative: the check costs more than it saves."""
    caught = (1 - right) * gate.catch
    return caught * (cost_of_escape - cost_of_redo) - right * gate.false_alarm * cost_of_redo - cost_of_check


def with_another(first: Gate, second: Gate) -> Gate:
    """Two gates in a row, if their blind spots are unrelated. Measure the overlap before you believe it."""
    return Gate(
        1 - (1 - first.catch) * (1 - second.catch), 1 - (1 - first.false_alarm) * (1 - second.false_alarm)
    )


def test_the_tester(says_bad: list[bool], is_bad: list[bool]) -> dict[str, object]:
    """Score a judge, a reviewer or a language model against planted answers, with intervals.

    ``trust_no`` and ``trust_yes`` tell you what its words mean. A judge that calls everything fine
    is right most of the time on good work, and worthless: look at ``catch`` and not at accuracy.
    """
    pairs = list(zip(says_bad, is_bad, strict=True))
    hit = sum(s and b for s, b in pairs)
    alarm = sum(s and not b for s, b in pairs)
    bad, good = sum(is_bad), len(pairs) - sum(is_bad)
    said_bad = hit + alarm
    return {
        "catch": share(hit, bad),
        "false_alarm": share(alarm, good),
        "trust_no": share(hit, said_bad),
        "trust_yes": share(good - alarm, len(pairs) - said_bad),
        "accuracy": (hit + good - alarm) / len(pairs),
        "better_than_chance": hit / bad - alarm / good if bad and good else math.nan,
    }


test_the_tester.__test__ = False  # its name starts with "test", and pytest should leave it alone


class Sequential:
    """Wald's sequential test: stop as soon as the evidence is enough, not after a fixed number of runs.

    ``bad`` is a failure rate you must reject, ``good`` one you are happy with. Feed results with
    ``add`` until ``answer`` is not None. Usually needs far fewer runs than a fixed-size test.
    """

    def __init__(self, good: float, bad: float, alpha: float = 0.05, beta: float = 0.05):
        if not 0 < good < bad < 1:
            raise ValueError("need 0 < good < bad < 1")
        self.good, self.bad = good, bad
        self.accept, self.reject = math.log(beta / (1 - alpha)), math.log((1 - beta) / alpha)
        self.score, self.runs = 0.0, 0

    def add(self, failed: bool) -> str | None:
        self.runs += 1
        self.score += math.log(self.bad / self.good) if failed else math.log((1 - self.bad) / (1 - self.good))
        return self.answer

    @property
    def answer(self) -> str | None:
        if self.score <= self.accept:
            return "good enough"
        if self.score >= self.reject:
            return "not good enough"
        return None
