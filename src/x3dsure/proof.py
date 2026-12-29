"""Certificates: found here, quickly and without trust, and checked by functions about which Lean has theorems."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from .core import Finding, Status
from .rule import Exhibit
from .scene import Scene


def partners(tri: np.ndarray) -> tuple[Status, np.ndarray, int]:
    """For each side of each triangle the side that answers it. (pass, partners, -1), (fail, _, a side with no answer), or unknown."""
    n = len(tri)
    if n == 0 or n % 3:
        return Status.UNKNOWN, np.zeros(0, int), -1
    nxt = np.arange(n) // 3 * 3 + (np.arange(n) + 1) % 3
    start, stop, m = tri, tri[nxt], int(tri.max()) + 1
    here, back = start.astype(np.int64) * m + stop, stop.astype(np.int64) * m + start
    order = np.argsort(here, kind="stable")
    ranked = here[order]
    at = np.searchsorted(ranked, back)
    lonely = (at >= n) | (ranked[np.minimum(at, n - 1)] != back)
    if lonely.any():
        return Status.FAIL, np.zeros(0, int), int(np.where(lonely)[0][0])
    # a side may occur more than once: pair the first with the first, the second with the second
    seat = np.empty(n, np.int64)
    seat[order] = np.arange(n) - np.searchsorted(ranked, ranked)
    twin = order[np.minimum(at + seat, n - 1)]
    ok = (here[twin] == back) & (twin[twin] == np.arange(n)) & (twin != np.arange(n))
    return (Status.PASS, twin, -1) if ok.all() else (Status.UNKNOWN, twin, -1)


def skin_exhibit(tri: np.ndarray, places: np.ndarray, needed: bool = True) -> tuple[Exhibit, Finding | None]:
    status, twin, lonely = partners(tri)
    line = " ".join(map(str, tri.tolist()))
    if status is Status.PASS:
        return Exhibit("numbers:skin", needed, "geometry", 4, status, ["skin", line, " ".join(map(str, twin.tolist()))]), None
    if status is Status.FAIL:
        p = places[tri[lonely]]
        return Exhibit("numbers:skin", needed, "geometry", 4, status, ["skin", line, str(lonely)]), Finding(
            "the skin has a side that nothing answers: a hole or a turned face", f"{p[0]:.4f} {p[1]:.4f} {p[2]:.4f}", way_out="close the hole, or turn the face")
    return Exhibit("numbers:skin", needed, "geometry", 4, status), Finding("the sides of the skin do not pair up", doubt=True)


def names_exhibit(scene: Scene) -> tuple[Exhibit, list[Finding]]:
    code: dict[str, int] = {}
    num = lambda s: code.setdefault(s, len(code))  # noqa: E731
    defs = [num(n) for n in scene.names]
    used = [(e.get("USE"), scene.label(e)) for e in scene.nodes if e.get("USE")]
    used += [(n, str(r)) for r in scene.routes for n in (r.source, r.target)]
    known = set(scene.names) | {e.get("name") for e in scene.of("IMPORT")} | {e.get("AS") for e in scene.of("IMPORT") if e.get("AS")}
    defs += [num(n) for n in known if n and n not in scene.names]
    bad = [Finding(f"it points to {n or 'nothing'}, and nothing has that name", w, way_out="name the node, or mend the reference") for n, w in used if n not in known]
    lines = ["names", " ".join(map(str, defs)) or "0", " ".join(str(num(n or "")) for n, _ in used)]
    return Exhibit("numbers:names", True, "structure", 4, Status.FAIL if bad else Status.PASS, lines), bad


def wires_exhibit(scene: Scene) -> tuple[Exhibit, list[str]]:
    """Rank the nodes so that every wire climbs. If there is a loop there is no such ranking: another check decides then."""
    index = {n: i for i, n in enumerate(scene.names)}
    edges = [(index[r.source], index[r.target]) for r in scene.routes if r.source in index and r.target in index]
    after, waits = defaultdict(list), dict.fromkeys(range(len(index)), 0)
    for a, b in edges:
        after[a].append(b)
        waits[b] += 1
    rank, ready, done = [0] * max(1, len(index)), [n for n, w in waits.items() if w == 0], 0
    while ready:
        a = ready.pop()
        done += 1
        for b in after[a]:
            rank[b] = max(rank[b], rank[a] + 1)
            waits[b] -= 1
            if waits[b] == 0:
                ready.append(b)
    loop = [n for n, i in index.items() if waits[i] > 0]
    if loop:
        return Exhibit("numbers:wires", False, "structure", 4, Status.UNKNOWN), loop
    return Exhibit("numbers:wires", True, "structure", 4, Status.PASS, ["wires", " ".join(f"{a} {b}" for a, b in edges), " ".join(map(str, rank))]), []
