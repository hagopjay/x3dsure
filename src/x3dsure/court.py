"""One court for every scene. Three kinds of witness are heard: words, numbers and light. One rule decides.

    from x3dsure.court import judge
    print(judge("scene.x3d", light="light.npz", pictures={"X_ITE": "shots/"}))

A scene that claims to show a real thing (it carries a ``record``) must also bring light. A witness who does not come,
or who crashes, is an ``unknown``, and an unknown never hides inside a pass.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import time
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from . import proof, rule, words, x3d
from .core import CannotJudge, Finding, Status
from .light import Testimony, Tolerance, Truth, hear
from .rule import Exhibit
from .scene import Scene, numbers

WITNESS = {"schema": "standard", "semantic": "standard"}  # everything else in x3dsure speaks for the structure of the file


@dataclass
class Judgement:
    subject: str
    digest: str
    exhibits: list[Exhibit]
    findings: list[tuple[str, Finding]]
    light: dict[str, Testimony] = field(default_factory=dict)
    lean: dict | None = None
    seconds: float = 0.0
    truth: dict | None = None
    when: str = field(default_factory=lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))

    @property
    def status(self) -> Status:
        return rule.bench(self.exhibits)

    @property
    def strength(self) -> int:
        return rule.strength(self.exhibits)

    @property
    def independent(self) -> int:
        return rule.independent(self.exhibits)

    def by(self, witness: str) -> Status | None:
        """The verdict of one kind of witness: words, numbers or light."""
        mine = [e for e in self.exhibits if e.name.split(":")[0] == witness or (witness == "light" and e.source == "photographs")]
        return rule.bench(mine) if any(e.needed for e in mine) else None

    def engine(self, name: str) -> Status:
        """How one engine's pictures of this scene stand against the photographs."""
        return rule.bench([replace(e, needed=True) for e in self.exhibits if e.name.startswith(f"light:{name}:")])

    def blamed(self) -> list[str]:
        """The nodes that light speaks against, worst first."""
        return list(dict.fromkeys(f.where for t in self.light.values() for f in t.findings if f.where))

    def __str__(self) -> str:
        mark = {Status.PASS: "ok  ", Status.FAIL: "FAIL", Status.UNKNOWN: "?   "}
        sure = ("opinion", "sampled", "bounded", "certified", "proved")
        lines = [f"{self.subject}: {self.status.value.upper()}  ({self.independent} independent sources, weakest link: {sure[self.strength]})"]
        for w in ("words", "numbers", "light"):
            v = self.by(w)
            lines.append(f"  {w:<8} {'not asked' if v is None else v.value}")
        for e in self.exhibits:
            if e.verdict is not Status.PASS and e.needed:
                lines.append(f"  {mark[e.verdict]} {e.name}")
        for engine in self.light:
            if engine != "yardstick":
                off = [e.name.split(":")[2] for e in self.exhibits if e.name.startswith(f"light:{engine}:") and e.verdict is Status.FAIL]
                lines.append(f"  drawn by {engine}: {self.engine(engine).value}" + (f" at {', '.join(off)}" if off else ""))
        lines += [f"       {n}: {f}" for n, f in self.findings[:20]]
        if len(self.findings) > 20:
            lines.append(f"       and {len(self.findings) - 20} more")
        lines.append(f"  judged by {'the program proved in Lean, and by its Python twin' if self.lean else 'the Python twin of the Lean judge (the program itself is not on this machine)'} in {self.seconds:.1f} s")
        return "\n".join(lines)


def _turntable(scene: Scene, truth: Truth):
    """Does the scene turn as the real turntable did? Reads the interpolator that drives it."""
    drive = next((r for r in scene.routes if r.target == "Turntable" and r.into in ("set_rotation", "rotation")), None)
    if drive is None:
        return None
    node = scene.names.get(drive.source)
    if node is None or node.tag != "OrientationInterpolator":
        return None
    keys, values = numbers(node.get("key")), numbers(node.get("keyValue")).reshape(-1, 4)
    out = []
    for v in truth.views:
        nominal = int(v.name.split("-")[1]) / 360
        angles = np.unwrap(values[:, 3] * np.sign(values[:, 1]))
        got = float(np.interp(nominal, keys, angles))
        gap = (got - v.turn + np.pi) % (2 * np.pi) - np.pi
        out.append(abs(gap))
    return max(out)


def framing(shots: dict, maps: dict, near: int = 3) -> dict[str, float]:
    """How much an engine paints outside the outline that the Viewpoint calls for, as a share of the object, for each view.
    An engine that looks from elsewhere must not be read as a scene with wrong colours."""
    import cv2

    out = {}
    for name, a in shots.items():
        inside = (maps[name] >= 0).astype(np.uint8)
        rim = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
        painted = np.abs(a - np.median(rim, 0)).max(2) > 0.06
        out[name] = float((painted & (cv2.dilate(inside, np.ones((2 * near + 1,) * 2)) == 0)).sum() / max(1, inside.sum()))
    return out


def judge(source, light=None, pictures=None, tolerance: Tolerance = Tolerance(), program=None, played: bool = True, yardstick: bool = True) -> Judgement:
    start = time.perf_counter()
    scene = source if isinstance(source, Scene) else Scene.load(source)
    name = Path(source).name if not isinstance(source, Scene) else "scene"
    made, found = [], []

    # numbers: the standard, the structure, the behaviour
    suite = x3d.FORMAT + x3d.SCENE + x3d.EFFECT + x3d.BEHAVE
    for check in (suite + x3d.REHEARSE if played else suite).checks:
        v = check(scene)
        skipped = v.status is Status.SKIP
        absent = skipped and check.name in WITNESS  # x3d_mcp is not installed: a witness who did not come
        made.append(Exhibit(f"numbers:{check.name}", not skipped or absent, WITNESS.get(check.name, "structure"), int(v.strength), Status.UNKNOWN if skipped else v.status))
        found += [(f"numbers:{check.name}", f) for f in v.findings]
        if absent:
            found.append((f"numbers:{check.name}", Finding("x3d_mcp is not installed", doubt=True)))
    e, bad = proof.names_exhibit(scene)
    made.append(e)
    found += [(e.name, f) for f in bad]
    made.append(proof.wires_exhibit(scene)[0])

    # words, and the skin that they speak about
    claims = bool(words.record(scene))
    tri = places = None
    closed = False
    if claims:
        try:
            tri, places = words.skin(scene, "Turntable" if "Turntable" in scene.names else None)
            e, f = proof.skin_exhibit(tri, places)
            closed = e.verdict is Status.PASS
            made.append(e)
            if f:
                found.append((e.name, f))
        except CannotJudge as why:
            made.append(Exhibit("numbers:skin", True, "geometry", 4, Status.UNKNOWN))
            found.append(("numbers:skin", Finding(str(why), doubt=True)))
    more, spoken = words.exhibits(scene, tri, places, closed)
    made += more
    found += spoken

    # light
    seen: dict[str, Testimony] = {}
    truth = light if isinstance(light, Truth) or light is None else Truth(light)
    if truth is None and claims:
        made.append(Exhibit("light:photographs", True, "photographs", 1, Status.UNKNOWN))
        found.append(("light:photographs", Finding("the scene claims to show a real thing, but nobody brought photographs", doubt=True)))
    if truth is not None:
        try:
            from .look import Look

            look = Look(scene)
            maps, own = {}, {}
            for v in truth.views:
                own[v.name], maps[v.name], names = look.draw(v, yardstick)
            shown = {"yardstick": own} if yardstick else {}
            for engine, where in (pictures or {}).items():
                shown[engine] = where if isinstance(where, dict) else load_pictures(where, truth)
            for engine, shots in shown.items():
                if engine != "yardstick":
                    stray = framing(shots, maps)
                    worst = max(stray, key=stray.get)
                    a = round(stray[worst] * 1e6)
                    verdict = rule.rule(a, 0, 0, 20_000)
                    made.append(Exhibit(f"light:{engine}:frame", not yardstick, "photographs", 1, verdict, [f"rule 1 {a} 0 0 20000"]))
                    if verdict is Status.FAIL:
                        off = [n for n, share in stray.items() if share > 0.02]
                        found.append((f"light:{engine}:frame", Finding(f"{len(off)} of {len(stray)} pictures do not show the object where the Viewpoint puts it", off[0].split("-")[0], f"seen from {worst}", "the engine may drop the roll or the field of view of a Viewpoint, or the picture was taken before the jump ended")))
                        shots = {n: p for n, p in shots.items() if n not in off}  # what looks elsewhere says nothing about colours
                t = hear(truth, shots, maps, names, tolerance)
                seen[engine] = t
                mine = t.exhibits("photographs", f"light:{engine}" if engine != "yardstick" else "light")
                if yardstick and engine != "yardstick":  # the yardstick speaks for the scene, so an engine's pictures speak for the engine
                    mine = [replace(e, needed=False) for e in mine]
                made += mine
                found += [(f"light:{engine}", f) for f in t.findings]
            if (gap := _turntable(scene, truth)) is not None:
                a = round(gap * 1e6)
                verdict = rule.rule(a, 0, 0, 20_000)
                made.append(Exhibit("light:turn", True, "photographs", 1, verdict, [f"rule 1 {a} 0 0 20000"]))
                if verdict is Status.FAIL:
                    found.append(("light:turn", Finding(f"it turns up to {np.degrees(gap):.1f} degrees away from the real turntable", "Turntable", way_out="check the sign and the keys")))
        except (CannotJudge, KeyError) as why:
            made.append(Exhibit("light:photographs", True, "photographs", 1, Status.UNKNOWN))
            found.append(("light:photographs", Finding(str(why), doubt=True)))

    done = Judgement(name, hashlib.sha256(scene.text).hexdigest(), made, found, seen, truth=None if truth is None else {k: truth.about[k] for k in ("object", "source", "licence", "photographs", "factor", "miss") if k in truth.about} | {"digest": hashlib.sha256(truth.path.read_bytes()).hexdigest()})
    done.lean = rule.ask_lean(made, program)
    if done.lean and (done.lean["verdict"], done.lean["strength"], done.lean["independent"]) != (done.status, done.strength, done.independent):
        raise RuntimeError(f"the Lean judge and its Python twin disagree: {done.lean['verdict']} and {done.status}. Please report this.")
    done.seconds = time.perf_counter() - start
    return done


def load_pictures(folder, truth: Truth) -> dict[str, np.ndarray]:
    """One PNG or JPEG per view, named like the view."""
    import cv2

    out = {}
    for v in truth.views:
        path = next((p for ext in ("png", "jpg") if (p := Path(folder) / f"{v.name}.{ext}").exists()), None)
        if path is None:
            continue
        a = cv2.imread(str(path))
        if a.shape[:2] != (v.size, v.size):
            raise CannotJudge(f"{path.name} is {a.shape[1]} x {a.shape[0]}, but this view is {v.size} pixels square")
        out[v.name] = a[:, :, ::-1].astype(np.float32) / 255
    if not out:
        raise CannotJudge(f"no pictures named after the views in {folder}")
    return out


def as_json(j: Judgement) -> str:
    return json.dumps(
        {
            "subject": j.subject, "sha256": j.digest, "verdict": j.status.value, "when": j.when,
            "witnesses": {w: (v.value if (v := j.by(w)) else "not asked") for w in ("words", "numbers", "light")},
            "independent_sources": j.independent, "weakest_link": ("opinion", "sampled", "bounded", "certified", "proved")[j.strength],
            "judge": "Lean program, agreed with its Python twin" if j.lean else "Python twin only",
            "exhibits": [{"name": e.name, "needed": e.needed, "source": e.source, "strength": e.strength, "verdict": e.verdict.value} for e in j.exhibits],
            "findings": [{"by": n, **{k: v for k, v in f.__dict__.items() if v not in ("", None, False)}} for n, f in j.findings],
            "light": {e: {n.name: {"verdict": n.verdict.value, "cells": n.total, "failed": n.failed, "passed": n.passed, "mean_gap": round(n.gap, 4)} for n in [*t.nodes.values(), t.outline]} for e, t in j.light.items()},
            "engines": {e: j.engine(e).value for e in j.light if e != "yardstick"},
            "truth": j.truth,
        }, indent=1, default=str)
