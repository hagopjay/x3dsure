"""Will it behave? Wires, clocks and scripts that are all correct one by one and wrong together.

These checks were written after reading faults that every earlier check missed on two sets of the
Loom's fifth Fault Court. No unread set was left to judge them on, so the ledger lists them as
"on trial": quiet on healthy files, not yet shown to catch anything new.
"""

from __future__ import annotations

import re
from collections import defaultdict

import numpy as np

from .core import Check, Finding, Kind, Skip, Strength, Suite
from .samples import BOX, snippet
from .scene import Scene, numbers, vector

POINTING = ("TouchSensor", "PlaneSensor", "SphereSensor", "CylinderSensor")


def _bare(field: str) -> str:
    return field.removeprefix("set_").removesuffix("_changed")


def _wires(scene: Scene, kind: str):
    """(node, target node, field) for every route that leaves a node of this kind."""
    for r in scene.routes:
        a, b = scene.names.get(r.source), scene.names.get(r.target)
        if a is not None and b is not None and a.tag == kind:
            yield a, b, _bare(r.into), _bare(r.out)


# --------------------------------------------------------------------------------------------------
def _starts(scene: Scene):
    """An animation replaces a value; it does not add to it."""
    out, asked = [], False
    for motion, part, field, _ in _wires(scene, "PositionInterpolator"):
        rows = numbers(motion.get("keyValue"))
        if part.tag != "Transform" or field != "translation" or len(rows) < 6 or len(rows) % 3:
            continue
        asked = True
        rows, rest = rows.reshape(-1, 3), vector(part, "translation", "0 0 0")
        travel = float(np.ptp(rows, axis=0).max())
        low, high = rows.min(0) - 0.25 * travel, rows.max(0) + 0.25 * travel
        if (
            np.allclose(rows[0], 0)
            and np.linalg.norm(rest) > 0
            and not np.all((rest >= low) & (rest <= high))
        ):
            out.append(
                Finding(
                    f"it rests at {rest}, and the motion starts from 0 0 0, so it will jump there",
                    scene.label(part),
                    "the clock starts",
                    "add the resting place to every key, or animate a Transform inside",
                    doubt=True,
                )
            )
    for chaser in (
        "ScalarChaser",
        "ScalarDamper",
        "PositionChaser",
        "PositionDamper",
        "ColorChaser",
        "ColorDamper",
    ):
        for follower, part, field, _ in _wires(scene, chaser):
            asked = True
            now, first = numbers(part.get(field)), numbers(follower.get("initialValue"))
            if len(now) and not len(first) and np.any(now != 0):
                out.append(
                    Finding(
                        f"the follower starts from 0, and {field} stands at {part.get(field)}",
                        scene.label(follower),
                        "the scene loads",
                        "give it the same initialValue and initialDestination",
                        doubt=True,
                    )
                )
    if not asked:
        raise Skip("nothing is moved")
    return out


_LIFT = (
    '<Transform DEF="Lift" translation="5 1 0">'
    + BOX
    + '</Transform><TimeSensor DEF="T" cycleInterval="3"/><PositionInterpolator DEF="P" key="0 1" keyValue="{}"/><ROUTE fromNode="T" fromField="fraction_changed" toNode="P" toField="set_fraction"/><ROUTE fromNode="P" fromField="value_changed" toNode="Lift" toField="set_translation"/>'
)
starts = Check(
    "starts",
    _starts,
    "Does the motion begin where the thing stands?",
    "resting value against the first key",
    "motions that are meant to start with a jump",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_LIFT.format("5 1 0 5 3 0")),
    lambda: snippet(_LIFT.format("0 0 0 0 2 0")),
)


# --------------------------------------------------------------------------------------------------
def _hands(scene: Scene):
    """Things that a person touches or walks into."""
    out = []
    uses = defaultdict(set)
    for r in scene.routes:
        uses[r.source].add(_bare(r.out))
    placed = scene.placed()
    sensors = [p for p in placed if p.node.tag in POINTING]
    if not sensors and not scene.of("ProximitySensor"):
        raise Skip("nothing to touch")
    for outer in sensors:
        parent = outer.above[-1] if outer.above else None
        if parent is None or not uses[outer.node.get("DEF")]:
            continue
        for inner in sensors:
            if (
                inner is not outer
                and inner.above
                and parent in inner.above
                and inner.above[-1] is not parent
                and not uses[outer.node.get("DEF")] & uses[inner.node.get("DEF")]
            ):
                out.append(
                    Finding(
                        f"it takes the pointer away from {scene.label(outer.node)}, and nobody listens to its {', '.join(sorted(uses[outer.node.get('DEF')]))}",
                        scene.label(inner.node),
                        "that part is touched",
                        "delete it, or route it too",
                        doubt=True,
                    )
                )
    solids = [s for s in scene.solids() if np.isfinite(s.points).all()]
    for p in placed:
        if p.node.tag != "ProximitySensor" or not solids:
            continue
        half, middle = vector(p.node, "size", "0 0 0") / 2, vector(p.node, "center", "0 0 0")
        if half.min() <= 0:
            continue
        corners = p.to_world([middle - half, middle + half])
        low, high = corners.min(0), corners.max(0)
        if not any(np.all(s.low <= high + 1) and np.all(s.high >= low - 1) for s in solids):
            gap = min(
                float(np.linalg.norm(np.maximum(0, np.maximum(s.low - high, low - s.high)))) for s in solids
            )
            out.append(
                Finding(
                    f"its zone is {gap:.3g} m from the nearest thing",
                    scene.label(p.node),
                    way_out="move it inside the Transform of the thing it guards",
                    doubt=True,
                )
            )
    return out


_GATE = '<Transform translation="20 0 0">' + BOX + "{}</Transform>{}"
_ZONE = '<ProximitySensor DEF="Z" size="4 4 4"/>'
hands = Check(
    "hands",
    _hands,
    "Does the sensor sit where the hand or the foot will be?",
    "sensor scope and zones against the shapes",
    "things in the way",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_GATE.format(_ZONE, "")),
    lambda: snippet(_GATE.format("", _ZONE)),
)


# --------------------------------------------------------------------------------------------------
def _states(scene: Scene):
    """Switches that can be turned one way only, and states that get no time."""
    out = []
    into = defaultdict(list)
    for r in scene.routes:
        into[r.target, _bare(r.into)].append(r)
    for (target, field), wires in into.items():
        part = scene.names.get(target)
        sources = [scene.names.get(r.source) for r in wires]
        if (
            part is not None
            and part.tag
            not in (
                "Script",
                "BooleanFilter",
                "BooleanToggle",
                "BooleanTrigger",
                "TimeTrigger",
                "IntegerTrigger",
            )
            and len(wires) > 1
            and all(s is not None and s.tag == "BooleanTrigger" for s in sources)
        ):
            out.append(
                Finding(
                    f"{len(wires)} triggers feed it, and a BooleanTrigger can only say TRUE",
                    f"{target}.{field}",
                    way_out="for off, send FALSE through a BooleanFilter or a BooleanSequencer",
                    doubt=True,
                )
            )
        if (
            part is not None
            and part.tag == "TimeSensor"
            and field == "pauseTime"
            and (target, "resumeTime") not in into
        ):
            text = " ".join("".join(s.itertext()) for s in scene.of("Script"))
            if "resumeTime" not in text:
                out.append(
                    Finding(
                        "it can be paused, and nothing resumes it: startTime is ignored while a clock is paused",
                        scene.label(part),
                        way_out="route to resumeTime",
                        doubt=True,
                    )
                )
    for e in scene.of("IntegerSequencer", "BooleanSequencer"):
        key, value = numbers(e.get("key")), re.split(r"[\s,]+", (e.get("keyValue") or "").strip())
        if len(key) >= 3 and len(key) == len(value) and key[-1] == 1 and value[-1] not in value[:-1]:
            out.append(
                Finding(
                    f"state {value[-1]} starts at fraction 1, so it gets no time",
                    scene.label(e),
                    way_out=f"use keys that leave room, such as {' '.join(f'{i / len(key):.3g}' for i in range(len(key)))}",
                    doubt=True,
                )
            )
    return out


_LIGHTS = '<IntegerSequencer DEF="S" key="{}" keyValue="0 1 2"/>'
modes = Check(
    "modes",
    _states,
    "Can every state be reached, and left again?",
    "what each trigger is able to send",
    "logic inside Scripts: use states.check for that",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_LIGHTS.format("0 0.333 0.667")),
    lambda: snippet(_LIGHTS.format("0 0.5 1")),
)


# --------------------------------------------------------------------------------------------------
_COMMENT = re.compile(r"/\*.*?\*/|//[^\n]*", re.S)


def _written(scene: Scene):
    """Script text and prototype interfaces: the usual slips, by pattern."""
    out = []
    for s in scene.of("Script"):
        code = _COMMENT.sub("", "".join(s.itertext()))
        where = scene.label(s)
        fields = {f.get("name"): f for f in s if isinstance(f.tag, str) and f.tag == "field"}
        for name, f in fields.items():
            if f.get("type") in ("SFNode", "MFNode") and f.get("value"):
                out.append(
                    Finding(
                        f"field {name} holds the text {f.get('value')!r} where a node belongs, so it stays empty",
                        where,
                        way_out=f'put a node inside the field, with USE="{f.get("value")}"',
                    )
                )
            if (
                f.get("type") == "SFTime"
                and f.get("accessType") in ("outputOnly", "inputOutput")
                and re.search(
                    rf"\b{re.escape(name or '')}\s*=[^=;]*Date\s*\.\s*now\s*\(\s*\)(?!\s*/\s*1000|\s*\*\s*0?\.001)",
                    code,
                )
            ):
                out.append(
                    Finding(
                        f"{name} is sent milliseconds, and X3D counts in seconds",
                        where,
                        way_out="use the timestamp that comes with the event",
                    )
                )
        if m := re.search(r"new\s+MF\w+\s*\(\s*\[(?=[^\[\]]*\]\s*\))", code):
            out.append(
                Finding(
                    f"{m.group()} passes one array where the values themselves are wanted",
                    where,
                    way_out="drop the square brackets",
                    doubt=True,
                )
            )
        for body in re.split(r"\bfunction\b", code):
            sent = re.findall(r"^\s*(?:\w+\s*\.\s*)?(addChildren|removeChildren)\s*=(?!=)", body, re.M)
            if len(sent) != len(set(sent)):
                out.append(
                    Finding(
                        f"{sent[0]} is assigned twice in one function, and the first is lost",
                        where,
                        way_out="send all the nodes in one list",
                        doubt=True,
                    )
                )
    for proto in scene.of("ProtoDeclare"):
        face, body = proto.find("ProtoInterface"), proto.find("ProtoBody")
        if face is None or body is None:
            continue
        used = {c.get("protoField") for c in body.iter("connect")}
        for f in face.iter("field"):
            if f.get("name") not in used:
                out.append(
                    Finding(
                        f"field {f.get('name')} of prototype {proto.get('name')} leads nowhere",
                        scene.label(proto),
                        way_out="connect it inside the body with IS",
                        doubt=True,
                    )
                )
    return out


_SCRIPT = '<Script DEF="S"><field name="at" type="SFTime" accessType="outputOnly"/><![CDATA[ecmascript: function go() {{ at = {}; }}]]></Script>'
written = Check(
    "written",
    _written,
    "Does the script say what its author meant?",
    "patterns of known slips",
    "every slip that is not on the list",
    Kind.MEANING,
    Strength.SAMPLED,
    1,
    lambda: snippet(_SCRIPT.format("Date.now() / 1000")),
    lambda: snippet(_SCRIPT.format("Date.now()")),
)

BEHAVE = Suite([starts, hands, modes, written], "behave")
