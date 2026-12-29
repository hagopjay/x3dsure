"""Verdicts, checks and suites: the small vocabulary that everything else in the library speaks.

Three ideas carry the design.

1. A verdict has three values. PASS and FAIL are claims. UNKNOWN is an honest answer, and a check
   that crashes, runs out of budget or lacks a tool gives UNKNOWN, never PASS.
2. A verdict has a strength. "We tried some cases" and "it holds in every case" are different
   statements, so the report must never print them the same way.
3. A finding says where, when and which way out. A bare "wrong" costs the next worker many tries.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any


class Status(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"
    SKIP = "skip"  # the question does not apply to this subject


class Strength(IntEnum):
    """How far a PASS reaches. Ordered, so the weakest link of an argument is min()."""

    OPINION = 0  # somebody, or some model, thinks so
    SAMPLED = 1  # nothing found in the cases, or by the patterns, that were tried
    BOUNDED = 2  # true in every case inside a stated bound
    CERTIFIED = 3  # true everywhere, by numerics that carry their own error bound
    PROVED = 4  # true in every case, by exact or symbolic reasoning


class Kind(str, Enum):
    """Which of the four words this check has earned."""

    FORMAT = "valid"  # it obeys the format
    MEANING = "meaningful"  # its parts refer to things that fit
    VERIFIED = "verified"  # the sums or the logic are right
    VALIDATED = "validated"  # the measured world agrees


@dataclass(frozen=True)
class Finding:
    """One thing that is wrong, told so that somebody can mend it."""

    what: str
    where: str = ""
    when: str = ""
    way_out: str = ""
    amount: float | None = None
    doubt: bool = False  # True: worth a look, but it may be intended

    def __str__(self) -> str:
        parts = [self.what]
        if self.where:
            parts.append(f"at {self.where}")
        if self.when:
            parts.append(f"when {self.when}")
        text = " ".join(parts)
        return f"{text}. Way out: {self.way_out}" if self.way_out else text


class Skip(Exception):
    """Raise inside a check when the question does not apply."""


class CannotJudge(Exception):
    """Raise inside a check when the question applies but no honest answer was reached."""


@dataclass
class Verdict:
    status: Status
    strength: Strength
    findings: list[Finding] = field(default_factory=list)
    facts: dict[str, Any] = field(default_factory=dict)
    check: str = ""
    kind: Kind = Kind.VERIFIED
    seconds: float = 0.0

    @property
    def ok(self) -> bool:
        return self.status is Status.PASS

    def __bool__(self) -> bool:
        raise TypeError(
            "a verdict has three values: test .status, or .ok if UNKNOWN should count as not passed"
        )

    @classmethod
    def of(cls, findings: Iterable[Finding], strength: Strength, **facts: Any) -> Verdict:
        """FAIL if anything is wrong, UNKNOWN if there are only doubts, otherwise PASS."""
        found = list(findings)
        if any(not f.doubt for f in found):
            status = Status.FAIL
        elif found:
            status = Status.UNKNOWN
        else:
            status = Status.PASS
        return cls(status, strength, found, facts)

    def as_dict(self) -> dict[str, Any]:
        return {
            "check": self.check,
            "status": self.status.value,
            "strength": self.strength.name.lower(),
            "kind": self.kind.value,
            "findings": [
                {k: v for k, v in f.__dict__.items() if v not in ("", None, False)} for f in self.findings
            ],
            "facts": self.facts,
            "seconds": round(self.seconds, 4),
        }


@dataclass(frozen=True)
class Check:
    """A question with its method and its blind spot written down.

    ``good`` and ``bad`` build a subject the check must pass and one it must fail. ``selftest``
    runs both, because a check that has never failed is itself untested.
    """

    name: str
    run: Callable[[Any], Verdict | Iterable[Finding]]
    asks: str
    how: str
    blind_to: str
    kind: Kind = Kind.VERIFIED
    strength: Strength = Strength.SAMPLED
    cost: float = 1.0
    good: Callable[[], Any] | None = None
    bad: Callable[[], Any] | None = None

    def __call__(self, subject: Any) -> Verdict:
        start = time.perf_counter()
        try:
            out = self.run(subject)
            verdict = out if isinstance(out, Verdict) else Verdict.of(out, self.strength)
        except Skip as why:
            verdict = Verdict(Status.SKIP, self.strength, facts={"why": str(why)})
        except CannotJudge as why:
            verdict = Verdict(Status.UNKNOWN, self.strength, [Finding(str(why), doubt=True)])
        except Exception as error:  # a broken checker is not evidence that the subject is sound
            message = f"the check itself failed: {type(error).__name__}: {error}"
            verdict = Verdict(Status.UNKNOWN, self.strength, [Finding(message[:300], doubt=True)])
        verdict.check, verdict.kind = self.name, self.kind
        verdict.seconds = time.perf_counter() - start
        return verdict

    def selftest(self) -> list[str]:
        """Problems with the check itself. Empty means it can pass and it can fail."""
        if self.good is not None and (first := self(self.good())).status is Status.SKIP:
            return [
                f"{self.name}: could not be tried here, because {first.facts.get('why', 'it does not apply')}"
            ]
        problems = []
        if self.bad is None:
            problems.append(f"{self.name}: no example that it must reject")
        elif self(self.bad()).status not in (Status.FAIL, Status.UNKNOWN):
            problems.append(f"{self.name}: accepted its bad example")
        if self.good is None:
            problems.append(f"{self.name}: no example that it must accept")
        elif not self(self.good()).ok:
            problems.append(f"{self.name}: did not accept its good example")
        return problems


@dataclass
class Report:
    verdicts: list[Verdict]
    subject: str = ""

    @property
    def status(self) -> Status:
        seen = {v.status for v in self.verdicts}
        for status in (Status.FAIL, Status.UNKNOWN, Status.PASS):
            if status in seen:
                return status
        return Status.SKIP

    @property
    def strength(self) -> Strength:
        """The weakest link among the checks that applied."""
        used = [v.strength for v in self.verdicts if v.status is not Status.SKIP]
        return min(used, default=Strength.OPINION)

    @property
    def failed(self) -> list[str]:
        return [v.check for v in self.verdicts if v.status is Status.FAIL]

    @property
    def findings(self) -> list[tuple[str, Finding]]:
        return [(v.check, f) for v in self.verdicts for f in v.findings]

    def to_json(self) -> str:
        return json.dumps(
            {
                "subject": self.subject,
                "status": self.status.value,
                "verdicts": [v.as_dict() for v in self.verdicts],
            },
            indent=2,
            default=str,
        )

    def __str__(self) -> str:
        mark = {Status.PASS: "ok  ", Status.FAIL: "FAIL", Status.UNKNOWN: "?   ", Status.SKIP: "-   "}
        lines = [f"{self.subject or 'subject'}: {self.status.value.upper()}"]
        for v in self.verdicts:
            lines.append(
                f"  {mark[v.status]} {v.check:<14} {v.strength.name.lower():<10} {v.seconds * 1000:7.1f} ms"
            )
            lines += [f"         {finding}" for finding in v.findings[:5]]
            if len(v.findings) > 5:
                lines.append(f"         and {len(v.findings) - 5} more")
        return "\n".join(lines)


@dataclass
class Suite:
    """Checks in the order they should run. With ``stop_early`` the first FAIL ends the run."""

    checks: Sequence[Check]
    name: str = "suite"

    def run(self, subject: Any, label: str = "", stop_early: bool = False) -> Report:
        verdicts = []
        for check in self.checks:
            verdict = check(subject)
            verdicts.append(verdict)
            if stop_early and verdict.status is Status.FAIL:
                break
        return Report(verdicts, label)

    def selftest(self) -> list[str]:
        return [problem for check in self.checks for problem in check.selftest()]

    def __add__(self, other: Suite) -> Suite:
        return Suite([*self.checks, *other.checks], f"{self.name}+{other.name}")

    def table(self) -> str:
        """The suite as a Markdown table: what each check asks and what it cannot see."""
        rows = ["| Check | Asks | How | Blind to | Reaches |", "|---|---|---|---|---|"]
        rows += [
            f"| {c.name} | {c.asks} | {c.how} | {c.blind_to} | {c.strength.name.lower()} |"
            for c in self.checks
        ]
        return "\n".join(rows)
