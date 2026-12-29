"""The judge's rules, in Python. The same rules are proved in Lean (lean/Court), and the tests hold the two together.

Everything here is whole numbers, so nothing rounds between the evidence and the verdict.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .core import Status

UNIT = 10_000  # one part in ten thousand of full brightness, for light
PASS, FAIL, UNKNOWN = Status.PASS, Status.FAIL, Status.UNKNOWN


def rule(r: int, s: int, e: int, d: int) -> Status:
    """We hold r, the witness read s and may be off by e, we tolerate d."""
    if e < 0:
        return UNKNOWN
    gap = abs(r - s)
    return PASS if gap <= d - e else FAIL if gap > d + e else UNKNOWN


def rules(r, s, e, d):
    """(how many fail, how many pass) for whole arrays."""
    gap = np.abs(np.asarray(r, np.int64) - np.asarray(s, np.int64))
    e = np.asarray(e, np.int64)
    good = e >= 0
    return int((good & (gap > d + e)).sum()), int((good & (gap <= d - e)).sum())


def region(failed: int, passed: int, total: int, k: int, share: int) -> Status:
    """share: millionths of the readings that may be off. k: how many error bars are expected to miss."""
    if total == 0:
        return UNKNOWN
    if share * total < max(0, failed - k) * 1_000_000:
        return FAIL
    return PASS if (total - passed + k) * 1_000_000 <= share * total else UNKNOWN


@dataclass
class Exhibit:
    """One piece of evidence, as the judge reads it."""

    name: str
    needed: bool
    source: str  # who says so. Two exhibits with one source count once.
    strength: int
    verdict: Status
    lines: list[str] = field(default_factory=list)  # for the Lean program: evidence, or a bare "given" answer

    def __post_init__(self):
        self.name = self.name.replace(" ", "_")


def bench(items: list[Exhibit]) -> Status:
    asked = [i.verdict for i in items if i.needed]
    if FAIL in asked:
        return FAIL
    return PASS if asked and all(v is PASS for v in asked) else UNKNOWN


def strength(items: list[Exhibit]) -> int:
    return min((i.strength for i in items if i.needed), default=4)


def independent(items: list[Exhibit]) -> int:
    return len({i.source for i in items if i.needed and i.verdict is PASS})


def court_program() -> str | None:
    """The compiled Lean judge, if this machine has it: X3D_COURT, or x3d-court on the PATH."""
    return os.environ.get("X3D_COURT") or shutil.which("x3d-court")


def docket(items: list[Exhibit]) -> str:
    """The evidence as text, in the form that the Lean program reads."""
    sources = {s: i for i, s in enumerate(dict.fromkeys(i.source for i in items))}
    out = []
    for i in items:
        head = f"{i.name} {int(i.needed)} {sources[i.source]}"
        if i.lines:
            kind, _, rest = i.lines[0].partition(" ")
            out += [f"{kind} {head}{' ' + rest if rest else ''}", *i.lines[1:]]
        else:
            out.append(f"given {head} {i.strength} {i.verdict.value}")
    return "\n".join(out) + "\n"


def ask_lean(items: list[Exhibit], program: str | None = None) -> dict | None:
    """What the proved judge says about the same evidence. None when the program is not here."""
    program = program or court_program()
    if not program or not Path(program).exists():
        return None
    done = subprocess.run([program], input=docket(items), capture_output=True, text=True, timeout=120)
    lines = done.stdout.strip().splitlines()
    if done.returncode or not lines or not lines[-1].startswith("= "):
        raise RuntimeError(f"the Lean judge did not finish: {done.stderr[-200:]}")
    last = lines[-1].split()
    return {"verdict": Status(last[1]), "strength": int(last[3]), "independent": int(last[5]), "each": {w[0]: Status(w[1]) for w in (l.split() for l in lines[:-1])}}
