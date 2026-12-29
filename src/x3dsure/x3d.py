"""Checks for X3D scenes. Each one works on any file and carries an example that it must reject.

``FORMAT`` needs x3d_mcp, the consortium's validator with hagopjay's extensions. ``SCENE`` holds what a schema cannot
say. ``EFFECT`` (in effect.py) asks whether a field does anything at all. ``HOUSE`` holds stricter habits: use it on work of your own, not to judge other people's.
"""

from __future__ import annotations

import collections
import math
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from . import exact
from .core import Check, Finding, Kind, Skip, Strength, Suite
from .behave import BEHAVE
from .effect import EFFECT
from .rehearse import REHEARSE
from .samples import BOX, snippet
from .scene import MATERIALS, SENSORS, Scene, numbers

CUBE_POINTS = "0 0 0 1 0 0 1 1 0 0 1 0 0 0 1 1 0 1 1 1 1 0 1 1"
CUBE_FACES = ["0 3 2 1", "4 5 6 7", "0 1 5 4", "1 2 6 5", "2 3 7 6", "3 0 4 7"]


def _cube(faces) -> Scene:
    index = " ".join(f"{f} -1" for f in faces)
    return snippet(
        f'<Shape><IndexedFaceSet coordIndex="{index}"><Coordinate point="{CUBE_POINTS}"/></IndexedFaceSet></Shape>'
    )


def _spinner(keys="0 0.5 1", values="0 1 0 0 0 1 0 3.14159 0 1 0 6.28319", loop="true", routes=2) -> Scene:
    wires = [
        '<ROUTE fromNode="T" fromField="fraction_changed" toNode="I" toField="set_fraction"/>',
        '<ROUTE fromNode="I" fromField="value_changed" toNode="X" toField="set_rotation"/>',
    ]
    return snippet(
        f'<Transform DEF="X">{BOX}</Transform><TimeSensor DEF="T" loop="{loop}" cycleInterval="4"/><OrientationInterpolator DEF="I" key="{keys}" keyValue="{values}"/>{"".join(wires[:routes])}'
    )


# --------------------------------------------------------------------------------------------------
def _schema(scene: Scene):
    try:
        from x3d_mcp.validation.validate import validate_xml
    except ImportError as why:
        raise Skip("x3d_mcp is not installed") from why
    result = validate_xml(scene.text.decode("utf-8"))
    return (
        []
        if result.get("valid")
        else [Finding(str(e)[:240]) for e in result.get("errors", [])]
        or [Finding("the schema rejects this file")]
    )


schema = Check(
    "schema",
    _schema,
    "May each word stand where it stands?",
    "X3D 4.0 schema, through x3d_mcp",
    "everything the words mean",
    Kind.FORMAT,
    Strength.PROVED,
    1,
    lambda: snippet(BOX),
    lambda: snippet(BOX.replace("size", "sise")),
)


def _semantic(scene: Scene):
    try:
        from x3d_mcp.validation.semantic import semantic_diagnostics
    except ImportError as why:
        raise Skip("x3d_mcp is not installed") from why
    return [
        Finding(f"{d.check}: {d.message}"[:300], doubt=d.level != "error")
        for d in semantic_diagnostics(scene.text.decode("utf-8"))
        if d.level != "info"
    ]


semantic = Check(
    "semantic",
    _semantic,
    "Do the names fit each other?",
    "x3d_mcp's cross-field and cross-node rules",
    "whether you meant it",
    Kind.MEANING,
    Strength.SAMPLED,
    2,
    lambda: snippet('<Viewpoint description="a"/>' + BOX),
    lambda: _spinner().__class__(_spinner().text.replace(b"set_rotation", b"set_translation")),
)


# --------------------------------------------------------------------------------------------------
def _spread(points, groups) -> float:
    """Diagonal of the box round every point that the groups use."""
    used = np.array([[float(v) for v in points[i]] for i in {i for g in groups for i in g}])
    return float(np.linalg.norm(np.ptp(used, axis=0)))


def _closed(scene: Scene):
    """Open meshes are normal (terrain, leaves). Nearly closed ones are not: that is a hole.

    A sheet has open edges too, but they run round its whole outline. A hole is small beside the
    part. Without that distinction this check cried wolf on every drum skin in a real collection.
    """
    meshes = [g for g in scene.of("IndexedFaceSet", "IndexedTriangleSet", "TriangleSet") if not g.get("USE")]
    if not meshes:
        raise Skip("no face sets")
    out = []
    for g in meshes:
        mesh = scene.mesh(g)
        if not mesh or len(mesh[1]) < 4:
            continue
        points, faces = mesh
        where = scene.label(g)
        if any(not 0 <= i < len(points) for f in faces for i in f):
            out.append(Finding("a face uses a point that does not exist", where))
            continue
        open_, turned, crowded = exact.edge_faults(faces)
        edges = exact.euler(faces)[1]
        few = len(open_) <= 8
        if (
            open_
            and len(faces) >= 5
            and (len(open_) <= 4 or len(open_) / edges <= 0.06)
            and (few or _spread(points, open_) < 0.5 * _spread(points, faces))
        ):
            out.append(
                Finding(
                    f"nearly closed: {len(open_)} open edges of {edges}",
                    where,
                    way_out='add the missing face, or say solid="false" if it is a sheet',
                    amount=len(open_),
                    doubt=not few or g.get("solid") == "false",
                )
            )
        if turned and g.get("solid") != "false":
            out.append(
                Finding(
                    f"{len(turned)} edges where neighbouring faces disagree about the outside",
                    where,
                    way_out="reverse the odd faces",
                    amount=len(turned),
                    doubt=bool(open_),
                )
            )  # two sheets that touch may both be right
        if (
            not open_
            and not turned
            and not crowded
            and g.get("solid") != "false"
            and exact.volume6(points, faces) < 0
        ):
            out.append(
                Finding(
                    "inside out: every face looks inward",
                    where,
                    way_out='reverse the faces, or set ccw="false"',
                )
            )
    return out


closed = Check(
    "closed",
    _closed,
    "Do the faces make a skin, all facing out?",
    "edge counting in whole numbers, volume in fractions",
    "what the part is for",
    Kind.MEANING,
    Strength.SAMPLED,
    3,
    lambda: _cube(CUBE_FACES),
    lambda: _cube(CUBE_FACES[:-1]),
)


# --------------------------------------------------------------------------------------------------
def _alive(scene: Scene):
    """Something that computes must be fed, and must feed something."""
    fed, feeds = Counter(r.target for r in scene.routes), Counter(r.source for r in scene.routes)
    named_in_scripts = " ".join("".join(s.itertext()) for s in scene.of("Script"))
    script_uses = {
        f.get("USE") for s in scene.of("Script") for f in s.iter() if isinstance(f.tag, str) and f.get("USE")
    }
    in_prototype = {id(e) for p in scene.of("ProtoBody") for e in p.iter()}
    out = []
    for e in scene.nodes:
        name = e.get("DEF")
        if (
            e.get("USE")
            or id(e) in in_prototype
            or name in script_uses
            or (name and name in named_in_scripts)
        ):
            continue
        if e.tag.endswith(("Interpolator", "Interpolator2D")) or e.tag in (
            "BooleanSequencer",
            "IntegerSequencer",
            "BooleanFilter",
            "BooleanToggle",
            "BooleanTrigger",
            "IntegerTrigger",
            "TimeTrigger",
        ):
            if not fed[name]:
                out.append(
                    Finding(
                        "nothing feeds it, so it never runs", scene.label(e), way_out="route a sensor to it"
                    )
                )
            elif not feeds[name]:
                out.append(Finding("its answer goes nowhere", scene.label(e), way_out="route it to a field"))
        elif (
            e.tag
            in (
                "TimeSensor",
                "TouchSensor",
                "ProximitySensor",
                "PlaneSensor",
                "SphereSensor",
                "CylinderSensor",
            )
            and not feeds[name]
        ):
            out.append(
                Finding(
                    "it senses, and nobody listens",
                    scene.label(e),
                    way_out="route it, or delete it if no program outside the file listens",
                    doubt=True,
                )
            )
    return out


alive = Check(
    "alive",
    _alive,
    "Is every moving part connected at both ends?",
    "reading the ROUTE graph",
    "whether the motion is the right one",
    Kind.MEANING,
    Strength.PROVED,
    1,
    _spinner,
    lambda: _spinner(routes=1),
)


# --------------------------------------------------------------------------------------------------
def _loops(scene: Scene):
    """A repeating animation that does not end where it began jumps once every turn."""
    looping = {e.get("DEF") for e in scene.of("TimeSensor") if e.get("loop") == "true"}
    driven = {
        r.target for r in scene.routes if r.source in looping and r.into in ("set_fraction", "fraction")
    }
    width = {
        "PositionInterpolator": 3,
        "OrientationInterpolator": 4,
        "ColorInterpolator": 3,
        "ScalarInterpolator": 1,
        "PositionInterpolator2D": 2,
    }
    out, asked = [], False
    for e in scene.of(*width):
        if e.get("DEF") not in driven:
            continue
        values = numbers(e.get("keyValue"))
        k = width[e.tag]
        if len(values) < 2 * k or len(values) % k:
            continue
        asked = True
        rows = values.reshape(-1, k)
        first, last = rows[0], rows[-1]
        if e.tag == "OrientationInterpolator":
            half = [
                np.append(r[:3] / (np.linalg.norm(r[:3]) or 1) * math.sin(r[3] / 2), math.cos(r[3] / 2))
                for r in (first, last)
            ]
            jump = 2 * math.acos(min(1.0, abs(float(half[0] @ half[1]))))
            size, unit = math.pi, "rad"
            for i, (a, b) in enumerate(zip(rows, rows[1:], strict=False)):
                qa, qb = (
                    np.append(r[:3] / (np.linalg.norm(r[:3]) or 1) * math.sin(r[3] / 2), math.cos(r[3] / 2))
                    for r in (a, b)
                )
                same_axis = (
                    abs(float(np.dot(a[:3], b[:3])))
                    > 0.999 * float(np.linalg.norm(a[:3]) * np.linalg.norm(b[:3]))
                    > 0
                )
                if same_axis and abs(b[3] - a[3]) > math.pi + 1e-3 and abs(float(qa @ qb)) > 1e-9:
                    out.append(
                        Finding(
                            "asks for more than half a turn between two keys, and will turn the short way instead",
                            scene.label(e),
                            f"key {i + 1} to {i + 2}",
                            "add a key in the middle",
                        )
                    )
                    break
        else:
            jump, size, unit = float(np.abs(last - first).max()), float(np.ptp(rows, axis=0).max()) or 1.0, ""
        if jump > 0.02 * size:
            out.append(
                Finding(
                    f"the loop ends {jump:.3g} {unit}".rstrip() + " from where it began",
                    scene.label(e),
                    "every cycle",
                    "make the last key equal the first, unless the jump is wanted",
                    jump,
                    doubt=True,
                )
            )
    if not asked:
        raise Skip("no looping animation")
    return out


loops = Check(
    "loops",
    _loops,
    "Does a repeating motion end where it began, and take the way you wrote?",
    "comparing keys as rotations, not as numbers",
    "a jump that is wanted, such as a conveyor starting over",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    _spinner,
    lambda: _spinner(values="0 1 0 0 0 1 0 1 0 1 0 2"),
)


# --------------------------------------------------------------------------------------------------
def _races(scene: Scene):
    """Two wires that reach one field from the same event: X3D does not say which arrives last."""
    parents = collections.defaultdict(set)
    kinds = {e.get("DEF"): e.tag for e in scene.nodes if e.get("DEF")}
    for r in scene.routes:
        parents[r.target].add((r.source, r.out))
    through = {
        "fraction_changed",
        "value_changed",
        "isActive",
        "touchTime",
        "cycleTime",
        "time",
        "enterTime",
        "exitTime",
        "toggle_changed",
        "triggerTrue",
        "triggerTime",
        "triggerValue",
        "inputTrue",
        "inputFalse",
        "inputNegate",
        "isOver",
        "startTime",
        "stopTime",
    }

    def origins(name, out, seen):
        if kinds.get(name) in SENSORS or not parents[name]:
            return {(name, "isActive" if out in ("isActive", "touchTime") else out)}
        if (name, out) in seen or out not in through:
            return set()
        return set().union(*(origins(s, o, seen | {(name, out)}) for s, o in parents[name]))

    into = collections.defaultdict(list)
    for r in dict.fromkeys(scene.routes):
        into[r.target, r.into.removeprefix("set_").removesuffix("_changed")].append(r)
    out = []
    for (target, field), wires in into.items():
        if len(wires) < 2 or kinds.get(target) == "Script":
            continue
        seen: dict = {}
        for r in wires:
            for o in origins(r.source, r.out, frozenset()):
                if o in seen and seen[o] != r:
                    exclusive = {seen[o].out, r.out} == {"inputTrue", "inputFalse"}
                    if not exclusive:
                        out.append(
                            Finding(
                                f"{seen[o]} and {r} can arrive in one instant, in either order",
                                f"{target}.{field}",
                                f"{o[0]}.{o[1]} fires",
                                "join them in one Script or sequencer",
                                doubt=True,
                            )
                        )
                        break
                seen[o] = r
            else:
                continue
            break
    return out


def _race_example() -> Scene:
    body = _spinner().text.decode().split("<Scene>")[1].split("</Scene>")[0]
    second = '<OrientationInterpolator DEF="J" key="0 1" keyValue="1 0 0 0 1 0 0 1"/><ROUTE fromNode="T" fromField="fraction_changed" toNode="J" toField="set_fraction"/><ROUTE fromNode="J" fromField="value_changed" toNode="X" toField="set_rotation"/>'
    return snippet(body + second)


races = Check(
    "races",
    _races,
    "Is any field written twice by one event?",
    "tracing each wire back to the sensor that starts it",
    "races inside a Script: use states.races for those",
    Kind.VERIFIED,
    Strength.BOUNDED,
    1,
    _spinner,
    _race_example,
)


# --------------------------------------------------------------------------------------------------
FLASH_LIMIT = 3.0  # WCAG 2.3.1: no more than three flashes in any one second


def _flashes(scene: Scene):
    """Light that swings between dark and bright more than three times a second can harm people."""
    speed = {}
    for e in scene.of("TimeSensor"):
        if e.get("DEF") and e.get("loop") == "true":
            speed[e.get("DEF")] = 1 / max(1e-6, float(e.get("cycleInterval") or 1))
    out, asked = [], False
    for r in scene.routes:
        e = scene.names.get(r.target)
        if e is None or r.source not in speed or e.tag not in ("ColorInterpolator", "ScalarInterpolator"):
            continue
        fields = {x.into.removeprefix("set_") for x in scene.routes if x.source == r.target}
        if not fields & {
            "diffuseColor",
            "emissiveColor",
            "baseColor",
            "color",
            "intensity",
            "skyColor",
            "ambientIntensity",
            "transparency",
        }:
            continue
        rows = numbers(e.get("keyValue"))
        if e.tag == "ColorInterpolator":
            if len(rows) % 3:
                continue
            rows = np.clip(rows.reshape(-1, 3), 0, 1) ** 2.2 @ [0.2126, 0.7152, 0.0722]
        asked = True
        swings = 0
        anchor, way = (rows[0], 0) if len(rows) else (0, 0)
        for value in rows:
            step = value - anchor
            if abs(step) >= 0.1 and np.sign(step) != way:
                swings, way, anchor = swings + 1, np.sign(step), value
            elif np.sign(step) == way:
                anchor = value
        rate = swings / 2 * speed[r.source]
        if rate > FLASH_LIMIT:
            out.append(
                Finding(
                    f"{rate:.1f} flashes a second, and more than {FLASH_LIMIT:g} can cause seizures",
                    scene.label(e),
                    way_out=f"slow the clock by {rate / FLASH_LIMIT:.1f} times or soften the change",
                    amount=rate,
                    doubt=True,
                )
            )
    if not asked:
        raise Skip("no light or colour on a loop")
    return out


def _lamp(seconds: float) -> Scene:
    return snippet(
        f'<Shape><Appearance><Material DEF="M"/></Appearance><Sphere/></Shape><TimeSensor DEF="T" loop="true" cycleInterval="{seconds}"/><ColorInterpolator DEF="C" key="0 0.5 1" keyValue="0 0 0 1 1 1 0 0 0"/><ROUTE fromNode="T" fromField="fraction_changed" toNode="C" toField="set_fraction"/><ROUTE fromNode="C" fromField="value_changed" toNode="M" toField="set_emissiveColor"/>'
    )


flashes = Check(
    "flashes",
    _flashes,
    "Could this light hurt somebody?",
    "counting swings in brightness for each second",
    "how much of the view the light fills",
    Kind.VALIDATED,
    Strength.BOUNDED,
    1,
    lambda: _lamp(2),
    lambda: _lamp(0.1),
)


# --------------------------------------------------------------------------------------------------
def _twice(scene: Scene):
    """The same shape at the same place twice: it flickers, doubles the mass and costs time."""
    seen: dict = {}
    out = []
    for s in scene.solids(static_only=True):
        key = (s.geometry, len(s.points), np.round(s.points, 6).tobytes())
        if key in seen:
            out.append(
                Finding(
                    f"the same {s.geometry} stands in the same place as in {seen[key]}",
                    s.name,
                    way_out="delete one",
                    doubt=True,
                )
            )
        seen.setdefault(key, s.name)
    return out


twice = Check(
    "twice",
    _twice,
    "Is anything in the same place twice?",
    "comparing placed corners",
    "near misses, and things that a wire moves",
    Kind.MEANING,
    Strength.SAMPLED,
    2,
    lambda: snippet(BOX),
    lambda: snippet(BOX + BOX),
)


# --------------------------------------------------------------------------------------------------
def _scale(scene: Scene):
    """X3D counts in metres. Files from CAD often count in millimetres."""
    S = list(scene.solids())
    if not S:
        raise Skip("no shapes with a size")
    out = []
    size = float((np.max([s.high for s in S], 0) - np.min([s.low for s in S], 0)).max())
    if not math.isfinite(size):
        return [Finding("a size or a place is not a finite number")]
    units = scene.of("unit")
    if not units and (size > 50_000 or 0 < size < 1e-3):
        out.append(
            Finding(
                f"the scene is {size:.3g} m across",
                way_out="check the units: X3D counts in metres",
                amount=size,
                doubt=True,
            )
        )
    S = [s for s in S if s.geometry not in ("PointSet", "LineSet", "IndexedLineSet")]
    spans = [float((s.high - s.low).max()) for s in S]
    if len(S) >= 6:
        middle = sorted(spans)[len(spans) // 2]
        for s, span in zip(S, spans, strict=True):
            if 0 < span < middle / 3000 or span == 0:
                out.append(
                    Finding(
                        f"{span:.3g} m across, among things of about {middle:.3g} m",
                        s.name,
                        way_out="look for a scale applied twice",
                        amount=span,
                        doubt=True,
                    )
                )
    return out


scale = Check(
    "scale",
    _scale,
    "Is it the size it should be?",
    "world-space sizes against each other",
    "a wrong size that is plausible",
    Kind.MEANING,
    Strength.SAMPLED,
    2,
    lambda: snippet(BOX),
    lambda: snippet(BOX.replace("1 1 1", "90000 1 1")),
)


# --------------------------------------------------------------------------------------------------
def standing(touch: float = 0.003, ground: tuple[str, ...] = ("Floor", "Ground", "Terrain")) -> Check:
    """A solid must reach the ground through things it touches. Boxes stand in for shapes, so this errs towards "touches"."""

    def run(scene: Scene):
        S = [s for s in scene.solids() if np.isfinite(s.points).all()]
        if len(S) < 2:
            raise Skip("fewer than two solids")
        low, high = np.array([s.low for s in S]), np.array([s.high for s in S])
        roots = [i for i, s in enumerate(S) if s.name.lower().startswith(tuple(g.lower() for g in ground))]
        if not roots:
            raise Skip("nothing is named as the ground")
        near = (
            np.all((low[:, None] <= high[None] + touch) & (high[:, None] >= low[None] - touch), 2)
            if len(S) <= 3000
            else None
        )
        if near is None:
            raise Skip("more than 3000 solids")
        seen, queue = set(roots), list(roots)
        while queue:
            for j in np.nonzero(near[queue.pop()])[0]:
                if int(j) not in seen:
                    seen.add(int(j))
                    queue.append(int(j))
        out = []
        for i in range(len(S)):
            if i not in seen:
                over = [
                    low[i][1] - high[j][1]
                    for j in seen
                    if np.all(low[i][[0, 2]] <= high[j][[0, 2]])
                    and np.all(high[i][[0, 2]] >= low[j][[0, 2]])
                    and high[j][1] <= low[i][1]
                ]
                drop = min(over, default=None)
                out.append(
                    Finding(
                        "touches nothing that stands",
                        S[i].name,
                        way_out=f"lower it by {drop:.4g} m" if drop is not None else "",
                        amount=drop,
                        doubt=True,
                    )
                )
        return out

    floor = '<Transform DEF="Floor" translation="0 -0.5 0"><Shape><Box size="9 1 9"/></Shape></Transform>'
    return Check(
        "standing",
        run,
        "Does everything stand on something?",
        "a graph of touching boxes, walked from the ground",
        "things meant to fly, and joints that boxes hide",
        Kind.MEANING,
        Strength.SAMPLED,
        2,
        lambda: snippet(f'{floor}<Transform translation="0 0.5 0">{BOX}</Transform>'),
        lambda: snippet(f'{floor}<Transform translation="0 0.9 0">{BOX}</Transform>'),
    )


# --------------------------------------------------------------------------------------------------
def _alike(scene: Scene):
    """Four table legs, three alike. One odd size among a set of siblings is worth a look."""
    out = []
    for parent in scene.of("Transform", "Group"):
        for tag, field in (
            ("Box", "size"),
            ("Cylinder", "height"),
            ("Cylinder", "radius"),
            ("Sphere", "radius"),
        ):
            sizes = [
                tuple(numbers(g.get(field)))
                for t in parent
                if t.tag == "Transform"
                for s in t
                if s.tag == "Shape"
                for g in s
                if g.tag == tag
            ]
            counts = Counter(sizes)
            if len(sizes) >= 4 and len(counts) == 2 and min(counts.values()) == 1:
                odd = min(counts, key=counts.get)
                out.append(
                    Finding(
                        f"one of {len(sizes)} {tag} shapes has {field} {' '.join(map('{:g}'.format, odd)) or 'left out'}",
                        scene.label(parent),
                        way_out=f"the others have {' '.join(map('{:g}'.format, max(counts, key=counts.get)))}",
                        doubt=True,
                    )
                )
    return out


def _legs(sizes) -> Scene:
    return snippet(
        '<Transform DEF="Table">'
        + "".join(
            f'<Transform translation="{i} 0 0"><Shape><Box size="{s}"/></Shape></Transform>'
            for i, s in enumerate(sizes)
        )
        + "</Transform>"
    )


alike = Check(
    "alike",
    _alike,
    "Do things that come in sets match?",
    "finding one odd sibling",
    "a set that is wrong all together",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: _legs(["1 4 1"] * 4),
    lambda: _legs(["1 4 1"] * 3 + ["1 4.2 1"]),
)


def _said(scene: Scene):
    """A value left to its default was perhaps never thought about."""
    need = {
        "PhysicalMaterial": ("baseColor", "metallic", "roughness"),
        "Material": ("diffuseColor",),
        "Box": ("size",),
        "Cylinder": ("radius", "height"),
        "Sphere": ("radius",),
        "Cone": ("bottomRadius", "height"),
        "Viewpoint": ("description",),
        "TimeSensor": ("cycleInterval",),
    }
    out = []
    routed = {(r.target, r.into.removeprefix("set_")) for r in scene.routes}
    for e in scene.nodes:
        if e.get("USE"):
            continue
        missing = [k for k in need.get(e.tag, ()) if e.get(k) is None and (e.get("DEF"), k) not in routed]
        if e.tag == "Material" and e.get("emissiveColor"):
            missing = []
        if missing:
            out.append(
                Finding(
                    f"{', '.join(missing)} not stated",
                    scene.label(e),
                    way_out="write the value, even if it is the default",
                    doubt=True,
                )
            )
        if e.tag == "Shape":
            kids = [scene.real(c).tag for c in e if isinstance(c.tag, str)]
            look = next((scene.real(c) for c in e if c.tag == "Appearance"), None)
            if look is None or not any(
                isinstance(c.tag, str) and scene.real(c).tag in MATERIALS for c in look
            ):
                out.append(
                    Finding("no material, so each browser chooses how it looks", scene.label(e), doubt=True)
                )
            if not [k for k in kids if k != "Appearance" and not k.startswith("Metadata")]:
                out.append(Finding("a Shape without geometry", scene.label(e)))
    return out


said = Check(
    "said",
    _said,
    "Is every important value written down?",
    "listing defaults that were left silent",
    "a value that is written and wrong",
    Kind.MEANING,
    Strength.PROVED,
    1,
    lambda: snippet(BOX),
    lambda: snippet("<Shape><Box/></Shape>"),
)


# --------------------------------------------------------------------------------------------------
def pictures(render, reference: str | Path, views: int = 1, threshold: int = 24, allowed: int = 4) -> Check:
    """Compare drawn pictures with approved ones. ``render(scene, folder)`` must write 0.png, 1.png ...

    The picture is a different kind of witness: it sees what no rule mentions, and it is blind to
    everything that does not show. That is why it is worth having beside the others.
    """

    def run(scene: Scene):
        import cv2

        out = []
        with tempfile.TemporaryDirectory() as folder:
            render(scene, Path(folder))
            for n in range(views):
                a, b = (cv2.imread(str(Path(d) / f"{n}.png")) for d in (reference, folder))
                if a is None or b is None or a.shape != b.shape:
                    out.append(Finding("no picture to compare", f"view {n}", doubt=True))
                    continue
                changed = int((np.abs(a.astype(int) - b).max(2) > threshold).sum())
                if changed >= allowed:
                    out.append(
                        Finding(
                            f"{changed} pixels differ from the approved picture",
                            f"view {n}",
                            amount=changed,
                            doubt=True,
                        )
                    )
        return out

    return Check(
        "pictures",
        run,
        "Does it look as it did when somebody approved it?",
        "pixel difference in a real browser",
        "logic, timing, and anything out of view",
        Kind.MEANING,
        Strength.SAMPLED,
        50,
    )


FORMAT = Suite([schema, semantic], "format")
SCENE = Suite([alive, loops, closed, flashes, races, twice, scale], "scene")
HOUSE = Suite([standing(), alike, said], "house")
ALL = FORMAT + SCENE + EFFECT + BEHAVE + REHEARSE + HOUSE


def inspect(path_or_text: str | Path, house: bool = False):
    """Run the suites on one file. The three-line way in."""
    is_text = isinstance(path_or_text, str) and path_or_text.lstrip().startswith("<")
    scene = Scene(path_or_text) if is_text else Scene.load(path_or_text)
    return (ALL if house else FORMAT + SCENE + EFFECT + BEHAVE + REHEARSE).run(
        scene, "scene" if is_text else Path(path_or_text).name
    )
