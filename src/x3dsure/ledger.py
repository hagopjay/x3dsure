"""The flywheel: every escape becomes a rule, and every rule has to earn its place.

A rule is written after reading faults that escaped. It is then judged on faults its author has
never seen, and on harmless work. Only those two numbers count.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from .core import Check, Status
from .measure import share, worst_rate_after_none


@dataclass
class Entry:
    rule: str
    asks: str
    state: str  # kept, on trial, refused, retired
    why: str
    learned_on: str
    caught_learned: float
    caught_fresh: float
    fresh_low: float
    fresh_tried: int
    false_alarms: int
    harmless_tried: int
    false_alarm_bound: float


class Ledger:
    """Append-only, one JSON object a line, so it lives well in git."""

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.entries: list[Entry] = []
        if self.path and self.path.exists():
            self.entries = [
                Entry(**json.loads(line)) for line in self.path.read_text().splitlines() if line.strip()
            ]

    def write(self, entry: Entry) -> Entry:
        self.entries.append(entry)
        if self.path:
            with self.path.open("a") as out:
                out.write(json.dumps(asdict(entry)) + "\n")
        return entry

    def kept(self) -> list[str]:
        state = {e.rule: e.state for e in self.entries}
        return [rule for rule, s in state.items() if s == "kept"]

    def trial(
        self,
        rule: Check,
        learned: Mapping[str, object],
        fresh: Mapping[str, object],
        harmless: Mapping[str, object],
        learned_on: str = "",
        fires: Callable | None = None,
        max_alarm: float = 0.0,
    ) -> Entry:
        """Judge one rule. ``learned`` are the escapes its author read; ``fresh`` are ones nobody read."""

        def fired(subject) -> bool:
            return fires(rule, subject) if fires else rule(subject).status in (Status.FAIL, Status.UNKNOWN)

        problems = rule.selftest()
        hits = [sum(fired(s) for s in group.values()) for group in (learned, fresh, harmless)]
        rate_l = hits[0] / max(1, len(learned))
        rate_f, low, _ = share(hits[1], len(fresh)) if fresh else (0.0, 0.0, 1.0)
        bound = (
            worst_rate_after_none(len(harmless))
            if harmless and not hits[2]
            else share(hits[2], len(harmless))[2]
        )
        if problems:
            state, why = "refused", "; ".join(problems)
        elif harmless and hits[2] / len(harmless) > max_alarm:
            state, why = "refused", f"it fired on {hits[2]} of {len(harmless)} harmless edits"
        elif not harmless:
            state, why = "refused", "it was never tried on harmless work"
        elif not hits[1]:
            state, why = (
                "on trial",
                f"{hits[2]} false alarms, and "
                + ("nothing new caught yet" if fresh else "no unread faults to judge it on"),
            )
        elif rate_f < rate_l / 3:
            state, why = "refused", "it learned the cases and not the kind"
        else:
            state, why = "kept", f"{hits[1]} fresh catches, {hits[2]} false alarms"
        return self.write(
            Entry(
                rule.name,
                rule.asks,
                state,
                why,
                learned_on,
                rate_l,
                rate_f,
                low,
                len(fresh),
                hits[2],
                len(harmless),
                bound,
            )
        )

    def table(self) -> str:
        rows = ["| Rule | State | Fresh faults caught | False alarms | Why |", "|---|---|---|---|---|"]
        rows += [
            f"| {e.rule} | {e.state} | {round(e.caught_fresh * e.fresh_tried)} of {e.fresh_tried} | {e.false_alarms} of {e.harmless_tried} (could be {e.false_alarm_bound:.0%}) | {e.why} |"
            for e in self.entries
        ]
        return "\n".join(rows)
