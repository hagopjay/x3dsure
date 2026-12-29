"""Does it do anything? A file can be valid, and every value in it can be thrown away unread.

A light too short to reach the wall, a sound out of earshot, a fog with no range, a colour on a
line that is not lit. Nothing is wrong with the text, so a schema passes it. The question to ask of
every field is: who sees, hears or feels this, from where?

Most answers here are doubts, because an author may have wanted silence. Each check was written
after reading faults that others had planted and that earlier checks missed.
"""

from __future__ import annotations

import math

import numpy as np

from .core import Check, Finding, Kind, Skip, Strength, Suite
from .samples import BOX, snippet
from .scene import Placed, Scene, Solid, numbers, vector

VIEWS = ("Viewpoint", "OrthoViewpoint")
LIGHTS = ("DirectionalLight", "PointLight", "SpotLight")
LINES = ("IndexedLineSet", "LineSet", "PointSet", "Arc2D", "Circle2D", "Polyline2D", "Polypoint2D")


def _views(scene: Scene) -> list[Placed]:
    return [p for p in scene.placed() if p.node.tag in VIEWS]


def _eye(view: Placed) -> np.ndarray:
    return view.to_world(vector(view.node, "position", "0 0 10"))[0]


def _box_gap(point, s: Solid) -> float:
    """Distance from a point to the box round a shape: never more than the true distance."""
    return float(np.linalg.norm(np.maximum(0, np.maximum(s.low - point, point - s.high))))


def _finite(scene: Scene) -> list[Solid]:
    solids = [s for s in scene.solids() if np.isfinite(s.points).all()]
    if not solids:
        raise Skip("no shapes with a size")
    return solids


def _on(node, field: str, default: bool = False) -> bool:
    return (node.get(field) or str(default)).lower() == "true"


# --------------------------------------------------------------------------------------------------
def _seen(scene: Scene):
    solids, views, out = _finite(scene), _views(scene), []
    moving = {r.target for r in scene.routes}
    if not views:
        raise Skip("no viewpoint")
    for v in views:
        if v.node.get("DEF") in moving or any(a.get("DEF") in moving for a in v.above):
            continue
        where, eye = scene.label(v.node), _eye(v)
        gaps = [_box_gap(eye, s) for s in solids]
        if v.node.tag == "Viewpoint":
            nav = next((e for e in scene.of("NavigationInfo") if e.get("visibilityLimit")), None)
            limit = float(nav.get("visibilityLimit")) if nav is not None else 0.0
            if limit > 0:
                hidden = [s.name for s, g in zip(solids, gaps, strict=True) if g > limit]
                if hidden:
                    out.append(
                        Finding(
                            f"{len(hidden)} of {len(solids)} shapes lie beyond the visibility limit of {limit:g} m",
                            where,
                            way_out=f"raise it above {max(gaps):.3g}",
                            doubt=True,
                        )
                    )
            pivot = v.to_world(vector(v.node, "centerOfRotation", "0 0 0"))[0]
            off, look = min(_box_gap(pivot, s) for s in solids), min(gaps)
            if v.node.get("centerOfRotation") is None and off > 3 * max(look, 1.0):
                out.append(
                    Finding(
                        f"turning goes round a point {off:.3g} m from the nearest shape",
                        where,
                        way_out="set centerOfRotation to the thing that is looked at",
                        amount=off,
                        doubt=True,
                    )
                )
        for s in solids:
            if (
                s.geometry in ("Box", "Sphere", "Cylinder")
                and np.all(s.low < eye - 1e-6)
                and np.all(s.high > eye + 1e-6)
                and float((s.high - s.low).min()) > 1
            ):
                inside = (
                    s.geometry != "Sphere"
                    or np.linalg.norm(eye - (s.low + s.high) / 2) < (s.high - s.low).min() / 2
                )
                if inside and s.node.get("solid") != "false":
                    out.append(
                        Finding(
                            f"the camera starts inside {s.name}, which is {float((s.high - s.low).max()):.3g} m long",
                            where,
                            way_out="check the units, or move the camera",
                            doubt=True,
                        )
                    )
                    break
    return out


seen = Check(
    "seen",
    _seen,
    "Can anybody see it from where they start?",
    "distances from each viewpoint to each shape",
    "things that hide behind other things",
    Kind.VALIDATED,
    Strength.SAMPLED,
    2,
    lambda: snippet('<Viewpoint description="a" position="0 0 5"/>' + BOX),
    lambda: snippet(
        '<Viewpoint description="a" position="30 1 5"/><Transform translation="30 0 0">'
        + BOX
        + "</Transform>"
    ),
)


# --------------------------------------------------------------------------------------------------
def _lit(scene: Scene):
    solids, out = _finite(scene), []
    lights = [p for p in scene.placed() if p.node.tag in LIGHTS]
    if not lights:
        raise Skip("no lights")
    moving = {r.target for r in scene.routes}
    middle = np.mean([(s.low + s.high) / 2 for s in solids], 0)
    for p in lights:
        e, where = p.node, scene.label(p.node)
        if e.get("DEF") in moving or any(a.get("DEF") in moving for a in p.above):
            continue
        parent = p.above[-1] if p.above else None
        in_scope = [
            s
            for s in solids
            if _on(e, "global", e.tag != "DirectionalLight") or parent is None or parent in s.above
        ]
        if parent is not None and len(in_scope) < len(solids) and e.get("global") is None:
            out.append(
                Finding(
                    f"it lights only its own group: {len(in_scope)} of {len(solids)} shapes",
                    where,
                    way_out='set global="true", or move the light to the top',
                    doubt=True,
                )
            )
        if e.tag == "DirectionalLight":
            if len(lights) == 1 and p.turn(vector(e, "direction", "0 0 -1"))[1] > 0.7:
                out.append(
                    Finding(
                        "the only light shines upward, from below the floor",
                        where,
                        way_out="direction is the way the light travels, not where it comes from",
                        doubt=True,
                    )
                )
            continue
        at = p.to_world(vector(e, "location", "0 0 0"))[0]
        stretch = float(np.linalg.norm(p.matrix[:3, :3], 2))
        reach = float(e.get("radius") or 100) * stretch
        near = [s for s in in_scope if _box_gap(at, s) <= reach]
        if not near:
            out.append(
                Finding(
                    f"it reaches {reach:.3g} m, and the nearest shape is {min(_box_gap(at, s) for s in in_scope or solids):.3g} m away",
                    where,
                    way_out="raise radius",
                    doubt=True,
                )
            )
        elif len(near) < len(in_scope) and all(_box_gap(at, s) < 0.05 for s in near):
            out.append(
                Finding(
                    f"it reaches {reach:.3g} m, which is only its own lamp",
                    where,
                    way_out="raise radius",
                    doubt=True,
                )
            )
        if e.tag == "SpotLight" and near:
            aim = p.turn(vector(e, "direction", "0 0 -1"))
            if all(
                float(
                    (s.points - at).max(0) @ np.maximum(aim, 0) + (s.points - at).min(0) @ np.minimum(aim, 0)
                )
                < 0
                for s in near
            ):
                out.append(
                    Finding(
                        "it points away from everything",
                        where,
                        way_out=f"the shapes are towards {np.round(middle - at, 1)}",
                        doubt=True,
                    )
                )
    return out


_FAR = '<Transform translation="9 0 0">' + BOX + "</Transform>"
lit = Check(
    "lit",
    _lit,
    "Does each light fall on something?",
    "distance, scope and direction of each light",
    "brightness, and shadows",
    Kind.VALIDATED,
    Strength.SAMPLED,
    2,
    lambda: snippet('<PointLight radius="20"/>' + _FAR),
    lambda: snippet('<PointLight radius="3"/>' + _FAR),
)


# --------------------------------------------------------------------------------------------------
def _heard(scene: Scene):
    out, sounds = [], [p for p in scene.placed() if p.node.tag in ("Sound", "SpatialSound")]
    views = _views(scene)
    if not sounds or not views:
        raise Skip("no sound, or nobody to hear it")
    moving = {r.target for r in scene.routes}
    solids = _finite(scene)
    for p in sounds:
        if any(a.get("DEF") in moving for a in p.above) or p.node.tag != "Sound":
            continue
        at = p.to_world(vector(p.node, "location", "0 0 0"))[0]
        reach = max(float(p.node.get(k) or 10) for k in ("maxFront", "maxBack")) * float(
            np.linalg.norm(p.matrix[:3, :3], 2)
        )
        ears = min(float(np.linalg.norm(_eye(v) - at)) for v in views)
        source = min(_box_gap(at, s) for s in solids)
        if ears > reach and source > reach:
            out.append(
                Finding(
                    f"it carries {reach:.3g} m, but the nearest listener is {ears:.3g} m away and the nearest shape {source:.3g} m",
                    scene.label(p.node),
                    way_out="move it beside the thing that makes it",
                    doubt=True,
                )
            )
    return out


_SOUND = (
    '<Viewpoint description="a" position="40 0 5"/><Transform translation="40 0 0">'
    + BOX
    + '</Transform><Sound {}><AudioClip url=\'"a.wav"\' description="a"/></Sound>'
)
heard = Check(
    "heard",
    _heard,
    "Can anybody hear it?",
    "distance from each sound to each listener",
    "loudness, and walls",
    Kind.VALIDATED,
    Strength.SAMPLED,
    1,
    lambda: snippet(_SOUND.format('location="40 0 0"')),
    lambda: snippet(_SOUND.format("")),
)


# --------------------------------------------------------------------------------------------------
def _weight(node, scene: Scene) -> int:
    """A rough count of what a branch costs to draw."""
    total = 0
    for e in node.iter():
        if not isinstance(e.tag, str):
            continue
        e = scene.real(e)
        if e.tag in ("Coordinate", "CoordinateDouble"):
            total += len((e.get("point") or "").split()) // 3
        else:
            total += {"Sphere": 500, "Cylinder": 100, "Cone": 60, "Box": 8, "Text": 300}.get(e.tag, 0)
    return total


def _levels(scene: Scene):
    lods, out = [p for p in scene.placed() if p.node.tag == "LOD"], []
    if not lods:
        raise Skip("no LOD")
    for p in lods:
        e, where = p.node, scene.label(p.node)
        kids = [c for c in e if isinstance(c.tag, str) and not c.tag.startswith("Metadata")]
        ranges = numbers(e.get("range"))
        cost = [_weight(c, scene) for c in kids]
        if len(kids) > 1 and cost[0] < cost[-1]:
            out.append(
                Finding(
                    f"the first child is the plain one ({cost[0]} points, the last has {cost[-1]}), and it is shown when you are near",
                    where,
                    way_out="list the finest first",
                    doubt=True,
                )
            )
        body = [s for s in scene.solids() if e in s.above]
        if body and len(ranges):
            middle = np.mean([(s.low + s.high) / 2 for s in body], 0)
            at = p.to_world(vector(e, "center", "0 0 0"))[0]
            off = float(np.linalg.norm(middle - at))
            if off > float(ranges[0]) * float(np.linalg.norm(p.matrix[:3, :3], 2)):
                out.append(
                    Finding(
                        f"distance is measured from a point {off:.3g} m away from the thing itself, so its first level is never shown beside it",
                        where,
                        way_out="set center",
                        amount=off,
                        doubt=True,
                    )
                )
    return out


_LOD = '<LOD range="10">{}{}</LOD>'
_BALL = '<Shape><Appearance><Material diffuseColor="1 0 0"/></Appearance><Sphere radius="1"/></Shape>'
levels = Check(
    "levels",
    _levels,
    "Is the fine version shown when you are near?",
    "comparing the levels with each other and with where they stand",
    "whether the levels look alike",
    Kind.MEANING,
    Strength.SAMPLED,
    2,
    lambda: snippet(_LOD.format(_BALL, BOX)),
    lambda: snippet(_LOD.format(BOX, _BALL)),
)


# --------------------------------------------------------------------------------------------------
def _wasted(scene: Scene):
    """Fields that another field switches off."""
    out = []
    routed = {(r.target, r.into.removeprefix("set_")) for r in scene.routes}

    def waste(e, what, way_out):
        out.append(Finding(what, scene.label(e), way_out=way_out, doubt=True))

    for e in scene.nodes:
        if e.get("USE"):
            continue
        name = e.get("DEF")
        if (
            e.tag in LIGHTS
            and e.get("shadowIntensity")
            and not _on(e, "shadows")
            and (name, "shadows") not in routed
        ):
            waste(e, "shadowIntensity is set, but shadows are off", 'set shadows="true"')
        if (
            e.tag == "Fog"
            and float(e.get("visibilityRange") or 0) == 0
            and (name, "visibilityRange") not in routed
        ):
            waste(e, "a visibilityRange of 0 means no fog at all", "say how far one can see")
        if e.tag == "Shape":
            parts = [scene.real(c) for c in e if isinstance(c.tag, str)]
            look = next((c for c in parts if c.tag == "Appearance"), None)
            shape = next(
                (c for c in parts if c.tag != "Appearance" and not c.tag.startswith("Metadata")), None
            )
            if look is None or shape is None:
                continue
            inside = [scene.real(c) for c in look if isinstance(c.tag, str)]
            material = next(
                (c for c in inside if c.tag in ("Material", "PhysicalMaterial", "UnlitMaterial")), None
            )
            if (
                shape.tag in LINES
                and material is not None
                and material.tag == "Material"
                and material.get("diffuseColor")
                and not material.get("emissiveColor")
                and not any(scene.real(c).tag.startswith("Color") for c in shape if isinstance(c.tag, str))
                and (material.get("DEF"), "emissiveColor") not in routed
            ):
                waste(
                    e,
                    "lines are not lit, so diffuseColor does nothing and they are black",
                    "use emissiveColor",
                )
            clear = float(material.get("transparency") or 0) if material is not None else 0
            if (
                look.get("alphaMode") == "MASK"
                and not any("Texture" in c.tag for c in inside)
                and 1 - clear < float(look.get("alphaCutoff") or 0.5)
            ):
                waste(
                    e,
                    f"everything here has opacity {1 - clear:.2g}, below the cut-off, so nothing is drawn",
                    'use alphaMode="BLEND"',
                )
            texture = next(
                (c for c in inside if c.tag in ("ImageTexture", "PixelTexture", "MovieTexture")), None
            )
            where = next(
                (
                    scene.real(c)
                    for c in shape
                    if isinstance(c.tag, str) and scene.real(c).tag == "TextureCoordinate"
                ),
                None,
            )
            if texture is not None and where is not None:
                uv = numbers(where.get("point"))
                for axis, field in enumerate(("repeatS", "repeatT")):
                    if (
                        texture.get(field) == "false"
                        and len(uv) > 1
                        and (uv[axis::2].max() > 1.01 or uv[axis::2].min() < -0.01)
                    ):
                        waste(
                            e,
                            f"the picture is meant to repeat (coordinates reach {uv[axis::2].max():g}), but {field} is off",
                            f'set {field}="true"',
                        )
            stretch = next((c for c in inside if c.tag == "TextureTransform"), None)
            whole = where is None or (
                len(numbers(where.get("point")))
                and numbers(where.get("point")).min() == 0
                and numbers(where.get("point")).max() == 1
            )
            if texture is not None and stretch is not None and whole and stretch.get("scale"):
                k = numbers(stretch.get("scale"))
                if (
                    len(k) == 2
                    and k.max() > 1
                    and texture.get("repeatS") == texture.get("repeatT") == "false"
                ):
                    waste(
                        e,
                        f"the picture is scaled to repeat {k.max():g} times, but repeating is off",
                        'set repeatS and repeatT to "true"',
                    )
                if len(k) == 2 and k.max() < 1 and all(abs(1 / v - round(1 / v)) < 1e-6 for v in k if v > 0):
                    waste(
                        e,
                        f"scale {k[0]:g} shows a part of the picture enlarged; it does not repeat it",
                        f"to repeat it {1 / k[0]:g} times, write {1 / k[0]:g}",
                    )
            if (
                shape.tag in ("IndexedFaceSet", "ElevationGrid")
                and _on(shape, "colorPerVertex", True)
                and not shape.get("colorIndex")
            ):
                colour = next(
                    (
                        scene.real(c)
                        for c in shape
                        if isinstance(c.tag, str) and scene.real(c).tag in ("Color", "ColorRGBA")
                    ),
                    None,
                )
                mesh = scene.mesh(shape) if shape.tag == "IndexedFaceSet" else None
                if colour is not None and mesh:
                    n = len(numbers(colour.get("color"))) // (4 if colour.tag == "ColorRGBA" else 3)
                    if (
                        n == len(mesh[1])
                        and shape.get("colorPerVertex") is None
                        and (n <= 12 or n != len(mesh[0]))
                    ):
                        waste(
                            e,
                            f"{n} colours for {n} faces, but they are given to points",
                            'set colorPerVertex="false"',
                        )
    return out


_LINE = '<Shape><Appearance><Material {}="1 0 0"/></Appearance><IndexedLineSet coordIndex="0 1"><Coordinate point="0 0 0 1 1 1"/></IndexedLineSet></Shape>'
wasted = Check(
    "wasted",
    _wasted,
    "Does another field switch this one off?",
    "known pairs of fields where one silences the other",
    "pairs that nobody has listed yet",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_LINE.format("emissiveColor")),
    lambda: snippet(_LINE.format("diffuseColor")),
)


# --------------------------------------------------------------------------------------------------
def _drawn(scene: Scene):
    """Shapes that stand in the file and never on the screen."""
    out = []
    for body in scene.of("ProtoBody"):
        kids = [c for c in body if isinstance(c.tag, str) and c.tag != "ROUTE"]
        lost = [c for c in kids[1:] if any(isinstance(e.tag, str) and e.tag == "Shape" for e in c.iter())]
        if lost:
            out.append(
                Finding(
                    "only the first node of a prototype is drawn, and shapes stand in a later one",
                    scene.label(lost[0]),
                    way_out="put them under one Group",
                )
            )
        inside = {e.get("DEF") for e in body.iter() if isinstance(e.tag, str)}
        for e in body.iter():
            if isinstance(e.tag, str) and e.get("USE") and e.get("USE") not in inside:
                out.append(
                    Finding(
                        f"USE of {e.get('USE')}, which lives outside this prototype",
                        scene.label(e),
                        way_out="define it inside, or pass it in through a field",
                    )
                )
    for e in scene.of("Collision"):
        kids = [c for c in e if isinstance(c.tag, str) and not c.tag.startswith("Metadata")]
        if kids and all(c.get("containerField") == "proxy" for c in kids):
            out.append(
                Finding(
                    "there is only a proxy here, and a proxy is felt but never drawn",
                    scene.label(e),
                    way_out="add the visible shape as a child",
                    doubt=True,
                )
            )
    for e in scene.of("Extrusion"):
        points = numbers(e.get("crossSection"))
        if (
            len(points) >= 8
            and len(points) % 2 == 0
            and not np.allclose(points[:2], points[-2:])
            and _on(e, "solid", True)
        ):
            sides = np.linalg.norm(np.diff(points.reshape(-1, 2), axis=0), axis=1)
            gap = float(np.linalg.norm(points[:2] - points[-2:]))
            if gap <= 1.5 * sides.max():
                out.append(
                    Finding(
                        "the outline does not come back to its start, so one wall is missing",
                        scene.label(e),
                        way_out="repeat the first point at the end",
                        doubt=True,
                    )
                )
    return out


_PROTO = '<ProtoDeclare name="P"><ProtoBody>{}</ProtoBody></ProtoDeclare><ProtoInstance name="P"/>'
drawn = Check(
    "drawn",
    _drawn,
    "Is every shape in the file on the screen?",
    "the rules for what a parent draws",
    "shapes behind other shapes",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_PROTO.format(f"<Group>{BOX}{BOX}</Group>")),
    lambda: snippet(_PROTO.format(f"<Group>{BOX}</Group><Group>{BOX}</Group>")),
)


# --------------------------------------------------------------------------------------------------
def _units(scene: Scene):
    """The usual slips: milliseconds for seconds, degrees for radians, millimetres for metres."""
    out = []
    for e in scene.of("TimeSensor"):
        t = float(e.get("cycleInterval") or 1)
        if t > 100 and t % 50 == 0 and scene.routes and any(r.source == e.get("DEF") for r in scene.routes):
            out.append(
                Finding(
                    f"one turn of this clock takes {t:g} seconds",
                    scene.label(e),
                    way_out=f"for milliseconds, write {t / 1000:g}",
                    amount=t,
                    doubt=True,
                )
            )
    solids = [s for s in scene.solids() if np.isfinite(s.points).all()]
    spans = sorted(float((s.high - s.low).max()) for s in solids)
    eyes = [_eye(v) for v in _views(scene)]
    for s in solids:
        size = s.high - s.low
        if s.geometry != "Box" or size.min() < 10 or size.max() < 200:
            continue
        rest = spans[-2] if len(spans) > 1 and spans[-1] == size.max() else spans[-1]
        ratio = float(size.max()) / (rest or 1.0)
        views = [float(np.linalg.norm(eye - (s.low + s.high) / 2)) for eye in eyes]
        if ratio > 100 or (views and size.max() > 50 * max(views)):
            out.append(
                Finding(
                    f"{size.max():.4g} m long, far more than anything round it",
                    s.name,
                    way_out=f"for millimetres, divide by 1000: {size.max() / 1000:g} m",
                    amount=float(size.max()),
                    doubt=True,
                )
            )
    for e in scene.of("Viewpoint", "SpotLight", "Transform", "OrientationInterpolator"):
        for field in ("fieldOfView", "beamWidth", "cutOffAngle", "rotation", "orientation"):
            row = numbers(e.get(field))
            angle = abs(row[-1]) if len(row) in (1, 4) else 0
            if angle > 6.3 and angle % 5 == 0:
                out.append(
                    Finding(
                        f"{field} is {angle:g} radians, more than a full turn",
                        scene.label(e),
                        way_out=f"for degrees, write {math.radians(angle):.4g}",
                        amount=float(angle),
                        doubt=True,
                    )
                )
    return out


units = Check(
    "units",
    _units,
    "Did somebody count in other units?",
    "values that are round in the wrong unit and absurd in the right one",
    "a slip that stays plausible",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(BOX),
    lambda: snippet('<Transform rotation="0 1 0 90">' + BOX + "</Transform>"),
)


EFFECT = Suite([seen, lit, heard, levels, wasted, drawn, units], "effect")
