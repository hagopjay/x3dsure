"""Light as a witness: photographs, turned into a cloud of soft points whose every pixel carries an error bar.

A *truth* is one file. It holds the cloud, how wrong each point tends to be, the factor that made the bars cover on
photographs the cloud never saw, and the views at which a scene is asked to stand. ``hear`` holds a picture of the
scene against it, cell by cell, and says which node is wrong, by how much, and in which views.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import native
from .core import Finding, Status
from .rule import UNIT, Exhibit, region, rules


@dataclass(frozen=True)
class View:
    name: str
    K: np.ndarray
    W: np.ndarray  # truth's own frame -> camera
    pose: np.ndarray  # X3D world -> camera
    turn: float  # radians that the turntable has turned, about y
    size: int


@dataclass(frozen=True)
class Tolerance:
    colour: float = 0.25  # of full brightness, in the worst channel, after ...
    shift: int = 2  # ... the picture may slide by this many pixels each way
    share: float = 0.20  # of a node's cells may still be off
    edge: float = 0.3  # of a cell on the outline may be filled on one side only
    edge_share: float = 0.25  # of the outline's cells may still be off
    least: int = 40  # cells that a node must show before anything is said about it


class Truth:
    def __init__(self, path: str | Path):
        d = np.load(path, allow_pickle=False)
        self.path = Path(path)
        self.cloud = {k: d[k].astype(np.float32) for k in "psqoh"}
        self.about = json.loads(str(d["about"]))
        self.doubt = np.exp(d["t"].astype(np.float32))
        self.floor, self.cell, self.factor = float(self.about["floor"]), int(self.about["cell"]), float(self.about["factor"])
        self.miss = float(self.about["miss"])
        self.edge = float(self.about.get("edge", 0.1))  # how far the cloud's own outline may lie from the photographed one, in cells
        self.factors = self.about.get("factors", {})
        self.views = [View(v["name"], np.array(v["K"]), np.array(v["W"]), np.array(v["pose"]), v["turn"], v["size"]) for v in self.about["views"]]
        self._seen: dict[str, tuple] = {}

    def see(self, view: View):
        """(colour, bar without factor, coverage) per cell."""
        if view.name not in self._seen:
            rgb, cover = native.splat(self.cloud, view.K, view.W, view.size, view.size, turn=view.turn)
            bar = native.splat(self.cloud, view.K, view.W, view.size, view.size, self.doubt)[0][..., :1]
            self._seen[view.name] = self.cells(rgb), self.cells(bar)[..., 0] + self.floor, self.cells(cover[..., None])[..., 0]
        return self._seen[view.name]

    def cells(self, a):
        c = self.cell
        h, w = a.shape[0] // c, a.shape[1] // c
        return a[: h * c, : w * c].reshape(h, c, w, c, -1).mean((1, 3))


def slide(a: np.ndarray, dx: int, dy: int) -> np.ndarray:
    return np.roll(np.roll(a, dy, 0), dx, 1)


@dataclass
class NodeSeen:
    name: str
    total: int = 0
    failed: int = 0
    passed: int = 0
    gap: float = 0.0  # mean distance from the photographs, over its cells
    verdict: Status = Status.UNKNOWN
    readings: list = field(default_factory=list)
    worst: tuple = ("", 0.0)
    k: int = 0
    share: float = 0.2
    ours: np.ndarray = field(default_factory=lambda: np.zeros(3))
    light: np.ndarray = field(default_factory=lambda: np.zeros(3))


@dataclass
class Testimony:
    nodes: dict[str, NodeSeen]
    outline: NodeSeen
    maps: dict[str, np.ndarray]
    tolerance: Tolerance

    @property
    def findings(self) -> list[Finding]:
        say = lambda c: "rgb " + " ".join(f"{v:.2f}" for v in c)  # noqa: E731
        out = [
            Finding(f"looks {say(n.ours)} but was photographed as {say(n.light)}: {n.failed} of {n.total} cells are provably off", n.name, f"seen from {n.worst[0]}", "compare its picture with the object, or give this node another identity", round(n.failed / n.total, 4))
            for n in sorted(self.nodes.values(), key=lambda n: -n.failed / max(1, n.total))
            if n.verdict is Status.FAIL
        ]
        if self.outline.verdict is Status.FAIL:
            out.append(Finding(f"its outline leaves the photographed one in {self.outline.failed} of {self.outline.total} border cells", "", f"seen from {self.outline.worst[0]}", "check scale, place and missing parts", round(self.outline.failed / self.outline.total, 4)))
        return out

    def exhibits(self, source: str, prefix: str = "light") -> list[Exhibit]:
        out = []
        d = round(self.tolerance.colour * UNIT)
        for n in [*self.nodes.values(), self.outline]:
            tolerated = d if n is not self.outline else round(self.tolerance.edge * UNIT)
            lines = [f"light 1 {tolerated} {n.k} {round(n.share * 1e6)} {n.total}", *(f"{r} {s} {e}" for r, s, e in n.readings)] if n.total else []
            out.append(Exhibit(f"{prefix}:{n.name}", True, source, 1, n.verdict, lines))
        return out


def hear(truth: Truth, pictures, maps, names, tolerance: Tolerance = Tolerance(), views=None) -> Testimony:
    """``pictures`` and ``maps``: view name -> picture (0 to 1) and node number per pixel. ``names``: node number -> name."""
    c, unique = truth.cell, list(dict.fromkeys(names))
    group = np.array([unique.index(n) for n in names] + [-1])
    seen = {n: NodeSeen(n) for n in unique}
    outline, heat = NodeSeen("outline"), {}
    steps = [(x, y) for x in (-tolerance.shift, 0, tolerance.shift) for y in (-tolerance.shift, 0, tolerance.shift)] if tolerance.shift else [(0, 0)]
    for v in views or truth.views:
        if v.name not in pictures:
            continue
        colour, bar, cover = truth.see(v)
        shifted = np.stack([truth.cells(slide(pictures[v.name], *s)) for s in steps])
        low, high = shifted.min(0), shifted.max(0)
        near = np.clip(colour, low, high)  # the kindest reading that a small slide allows
        gaps = np.abs(near - colour)
        worst = gaps.argmax(2)[..., None]
        r, s = (np.take_along_axis(a, worst, 2)[..., 0] for a in (near, colour))
        node = group[maps[v.name]]
        first = node[c // 2 :: c, c // 2 :: c][: colour.shape[0], : colour.shape[1]]
        whole = truth.cells((node == np.repeat(np.repeat(first, c, 0), c, 1)[: node.shape[0], : node.shape[1]])[..., None].astype(np.float32))[..., 0] == 1
        solid = cover > 0.98
        heat[v.name] = np.where(whole & solid & (first >= 0), gaps.max(2), np.nan)
        for i, name in enumerate(unique):
            k = whole & solid & (first == i)
            if not (m := int(k.sum())):
                continue
            n = seen[name]
            e = bar[k] * truth.factors.get(name, truth.factor)
            R, S, E = (np.rint(a * UNIT).astype(np.int64) for a in (r[k], s[k], e))
            f, p = rules(R, S, E, round(tolerance.colour * UNIT))
            if f / m > n.worst[1] and m >= 10:
                n.worst = (v.name, f / m)
            n.ours, n.light = n.ours + shifted[len(steps) // 2][k].sum(0), n.light + colour[k].sum(0)
            n.gap += float(gaps.max(2)[k].sum())
            n.total, n.failed, n.passed = n.total + m, n.failed + f, n.passed + p
            n.readings += zip(R.tolist(), S.tolist(), E.tolist())
        # the outline: cells that one side fills and the other leaves empty
        ours = truth.cells((maps[v.name] >= 0)[..., None].astype(np.float32))[..., 0]
        some = ((ours > 0) & (ours < 1)) | ((cover > 0.02) & (cover < 0.98)) | ((ours == 1) != (cover >= 0.98))
        R = np.rint(np.clip(cover, *(lambda q: (q.min(0), q.max(0)))(np.stack([truth.cells(slide((maps[v.name] >= 0)[..., None].astype(np.float32), *s))[..., 0] for s in steps])))[some] * UNIT).astype(np.int64)
        S = np.rint(cover[some] * UNIT).astype(np.int64)
        E = np.full(len(S), round(truth.edge * UNIT))
        f, p = rules(R, S, E, round(tolerance.edge * UNIT))
        if f / max(1, len(S)) > outline.worst[1]:
            outline.worst = (v.name, f / len(S))
        outline.total, outline.failed, outline.passed = outline.total + len(S), outline.failed + f, outline.passed + p
        outline.readings += zip(R.tolist(), S.tolist(), E.tolist())
    for n in [*seen.values(), outline]:
        n.k = math.ceil(truth.miss * n.total)
        if n.total:
            n.gap, n.ours, n.light = n.gap / n.total, n.ours / n.total, n.light / n.total
        share = tolerance.share if n is not outline else tolerance.edge_share
        n.share = share
        n.verdict = region(n.failed, n.passed, n.total, n.k, round(share * 1e6)) if n.total >= tolerance.least else Status.UNKNOWN
    outline.k = math.ceil(0.1 * outline.total)
    outline.verdict = region(outline.failed, outline.passed, outline.total, outline.k, round(outline.share * 1e6))
    return Testimony({k: n for k, n in seen.items() if n.total}, outline, heat, tolerance)
