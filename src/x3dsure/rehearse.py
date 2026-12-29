"""Rehearse the scene: open its prototypes and Inlines, read its Scripts, press every button, and do it again in another order.

A file can be perfect line by line and still behave wrongly. These checks run the behaviour in a small
event engine (engine/world.js), with real Scripts, in the V8 that comes with ``mini-racer``. Everything is
done with a stated budget, so a PASS means "nothing found in this many gestures", never "it cannot happen".

What the engine does not model (sound, physics, scenes that build themselves from text) is named in the
facts. Then the checks that argue from silence, such as "this button does nothing", do not speak.
"""

from __future__ import annotations

import atexit
import json
import os
import re
from pathlib import Path

from .core import CannotJudge, Check, Finding, Kind, Skip, Strength, Suite, Verdict
from .expand import Flat, expand
from .samples import BOX, snippet
from .scene import Scene

ENGINE = Path(__file__).parent / "engine"
LIMITS = {
    "seconds": 8,  # wall clock for one scene, all runs together
    "wait": 15,  # scene seconds that a motion may take to come to rest
    "random": 40,  # gestures drawn at random after each has been tried alone and twice
    "controls": 12,  # above this many controls, "does it do anything" is not asked one by one
    "paceSlack": 0.1,  # a tenth of difference between frame rates is let through
    "sameValue": 4,  # so many events with one and the same value make a one-way wire
}
SENDS = {
    "TouchSensor": {"isOver", "isActive", "touchTime", "hitPoint"},
    "KeySensor": {"isActive", "actionKeyPress", "actionKeyRelease", "keyPress", "keyRelease"},
    "StringSensor": {"isActive", "enteredText", "finalText"},
    "ProximitySensor": {"isActive", "enterTime", "exitTime", "position"},
    "TimeSensor": {"isActive", "cycleTime", "fraction", "time", "elapsedTime"},
    "PlaneSensor": {"isActive", "isOver", "translation"},
    "SphereSensor": {"isActive", "isOver", "rotation"},
    "CylinderSensor": {"isActive", "isOver", "rotation"},
}
MODELLED = re.compile(
    r"Interpolator|Sequencer$|Trigger$|^Boolean(Filter|Toggle)$|Chaser$|Damper$|^Script$|^LOD$"
)
_engines: dict[int, object] = {}


def _v8():
    """One JavaScript engine for each process."""
    if os.getpid() not in _engines:
        try:
            from py_mini_racer import MiniRacer
        except ImportError as why:
            raise Skip("mini-racer is not installed: pip install x3dsure[behaviour]") from why
        engine = MiniRacer()
        for name in ("acorn.js", "values.js", "world.js", "explore.js", "logic.js"):
            engine.eval((ENGINE / name).read_text())
        table = (ENGINE / "nodes.json").read_text()
        hidden = ["DEF", "USE", "IS", "class", "id", "style", "metadata"]
        engine.eval(f"const TABLE = {table}; for (const t of Object.values(TABLE)) for (const k of {hidden}) delete t.fields[k]; 0")
        _engines[os.getpid()] = engine
        atexit.register(engine.close)
    return _engines[os.getpid()]


def _forget() -> None:
    engine = _engines.pop(os.getpid(), None)
    if engine is not None:
        engine.close()


def _ask(call: str, seconds: float):
    from py_mini_racer import JSTimeoutException

    try:
        return json.loads(_v8().eval(f"JSON.stringify({call})", timeout_sec=seconds))
    except JSTimeoutException as why:
        _forget()  # a Script that never returns has to be stopped from outside
        raise CannotJudge(f"a script ran for more than {seconds:g} seconds without an end") from why


def flat(scene: Scene) -> Flat:
    found = expand(scene)
    if not found.routes and not any("script" in n for n in found.nodes):
        raise Skip("nothing behaves")
    return found


def rehearsal(scene: Scene) -> dict:
    """Play the scene. The result is kept, because eight checks read it."""
    if not hasattr(scene, "_rehearsal"):
        world = flat(scene)
        if len(world.nodes) > 20_000:
            raise CannotJudge("too large to rehearse")
        letters, texts = [], []
        for n in world.nodes:
            if "script" in n:
                letters += re.findall(r"""['"]([a-z0-9 ])['"]""", n["script"]["code"])
                texts += [f["value"] for f in n["script"]["fields"].values() if f["type"] == "SFString" and f["value"]]
                texts += re.findall(r"""===?\s*['"](\w{2,12})['"]""", n["script"]["code"])
        words = f"{{letters: new Set({json.dumps(letters)}), texts: new Set({json.dumps(texts)})}}"
        call = f"explore({json.dumps(world.for_engine())}, TABLE, {words}, {json.dumps(LIMITS)})"
        try:
            scene._rehearsal = _ask(call, LIMITS["seconds"] * 2)
        except CannotJudge as why:
            scene._rehearsal = why
    if isinstance(scene._rehearsal, CannotJudge):
        raise scene._rehearsal
    return scene._rehearsal


def _facts(report: dict, world: Flat) -> dict:
    facts = {k: report[k] for k in ("runs", "events", "notModelled", "cut") if report.get(k)}
    return facts | {"gestures": len(report["gestures"])} | ({"unopened": world.unopened[:5]} if world.unopened else {})


def _waiting(world: Flat) -> bool:
    """A clock that nobody starts, or a Script that nobody calls, waits for a program outside the file."""
    fed = {(w["to"], bare(w["into"])) for w in world.routes}
    called, used = {k for k, _ in fed}, {w["from"] for w in world.routes}
    for n in world.nodes:
        starts = {(n["id"], f) for f in ("startTime", "enabled", "loop")}
        if n["type"] == "TimeSensor" and n["id"] in used and not n["fields"].get("loop") and not starts & fed:
            return True
        if "script" in n and n["id"] not in called and any(f["access"] == "inputOnly" for f in n["script"]["fields"].values()):
            return True
    return False


def _whole(report: dict, world: Flat) -> bool:
    """May we argue from silence? Only if everything was opened, modelled and played
    to the end, and no other file can reach in through an EXPORT."""
    return not (report["notModelled"] or report["cut"] or world.unopened or world.exported or _waiting(world))


# --------------------------------------------------------------------------------------------------
def _borders(scene: Scene):
    return [Finding(t.what, t.where, way_out=t.way_out, doubt=t.doubt) for t in expand(scene).troubles]


_PROTO = '<ProtoDeclare name="Lamp"><ProtoInterface><field name="colour" type="SFColor" accessType="inputOutput" value="1 0 0"/></ProtoInterface><ProtoBody><Shape><Appearance><Material DEF="M"><IS><connect nodeField="{}" protoField="colour"/></IS></Material></Appearance><Box size="1 1 1"/></Shape></ProtoBody></ProtoDeclare><ProtoInstance name="Lamp" DEF="L"/>'
borders = Check(
    "borders",
    _borders,
    "Do events and values cross into prototypes and Inlines?",
    "opening every prototype and every local file, and following each wire to a real field",
    "files behind a web address",
    Kind.MEANING,
    Strength.PROVED,
    2,
    lambda: snippet(_PROTO.format("diffuseColor")),
    lambda: snippet(_PROTO.format("transparency")),
)


# --------------------------------------------------------------------------------------------------
def _logic(scene: Scene):
    world = flat(scene)
    if not any("script" in n for n in world.nodes):
        raise Skip("no Script")
    out = []
    for n in world.nodes:
        if "script" not in n or not n["script"]["code"].strip():
            continue
        fed: dict[str, list] = {}
        for w in world.routes:
            if w["to"] == n["id"]:
                fed.setdefault(w["into"], []).append({"source": world.nodes[w["from"]]["name"], "field": w["out"]})
        sent = [w["out"] for w in world.routes if w["from"] == n["id"]]
        script = n["script"] | {"directOutput": n["fields"].get("directOutput", False)}
        opaque = any(u.startswith("wire") for u in world.unopened)
        for f in _ask(f"logic({json.dumps(script)}, {json.dumps({'fed': fed, 'sent': sent})})", 5):
            offered = any(f"function {name} " in f["what"] for name in n.get("open", []))  # the prototype offers it, use is free
            if "no ROUTE" in f["what"] and (opaque or offered):
                continue
            where = f"Script {n['name']}" + (f", line {f['line']} of its code" if f["line"] else "")
            out.append(Finding(f["what"], where, way_out=f["wayOut"], doubt=not f["sure"]))
    return out


_COUNT = '<TouchSensor DEF="B"/>' + BOX + '<Script DEF="S"><field name="press" type="SFBool" accessType="inputOnly"/><field name="count" type="SFInt32" accessType="initializeOnly" value="0"/><![CDATA[ecmascript: function press(down) {{ {} count = count + 1; }}]]></Script><ROUTE fromNode="B" fromField="isActive" toNode="S" toField="press"/>'
logic = Check(
    "logic",
    _logic,
    "Can the program in the Script do what it says?",
    "a real parser: names, states, handlers, cases, guards",
    "a wrong number or a wrong formula",
    Kind.VERIFIED,
    Strength.SAMPLED,
    2,
    lambda: snippet(_COUNT.format("if (!down) return;")),
    lambda: snippet(_COUNT.format("")),
)


# --------------------------------------------------------------------------------------------------
def _crashes(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out = [Finding(f"it stops with {t['what']}", f"Script {t['script']}, in {t['where']}", way_out="mend that line; everything after it in the function is lost") for t in report["throws"] if _whole(report, world) or "ReferenceError" in t["what"]]
    for o in report["odd"]:
        out.append(Finding(f"{o['field']} receives {o['what']}: {o['value']}", o["node"], way_out=f"look at what {o['from'] or 'the sender'} computes", doubt=not re.search("no number|broken|undefined|does not exist", o["what"])))
    if report["tooMany"]:
        out.append(Finding("one instant never comes to an end: events keep starting new events", way_out="break the ring of ROUTEs"))
    return Verdict.of(out, Strength.BOUNDED, **_facts(report, world))


_PALETTE = '<TouchSensor DEF="B"/><Shape><Appearance><Material DEF="M" diffuseColor="1 0 0"/></Appearance><Box size="1 1 1"/></Shape><Script DEF="S"><field name="next" type="SFTime" accessType="inputOnly"/><field name="colour" type="SFColor" accessType="outputOnly"/><![CDATA[ecmascript: var i = 0; function next() {{ i = (i + 1) % {}; colour = [new SFColor(1, 0, 0), new SFColor(0, 1, 0)][i]; }}]]></Script><ROUTE fromNode="B" fromField="touchTime" toNode="S" toField="next"/><ROUTE fromNode="S" fromField="colour" toNode="M" toField="diffuseColor"/>'
crashes = Check(
    "crashes",
    _crashes,
    "Does any gesture stop a script, or send nonsense?",
    "running it: each gesture alone, twice, and in a random order",
    "gestures and inputs that were not tried",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_PALETTE.format(2)),
    lambda: snippet(_PALETTE.format(3)),
)


# --------------------------------------------------------------------------------------------------
def _conflicts(world: Flat):
    """Set-ups in which a sensor can never answer, whatever anybody does."""
    keyboards = [n for n in world.nodes if n["type"] in ("KeySensor", "StringSensor") and n["fields"].get("enabled", True)]
    if len(keyboards) > 1:
        yield Finding(f"{' and '.join(n['name'] for n in keyboards)} all want the keyboard, and only one sensor can have it", keyboards[-1]["name"], way_out="enable one at a time", doubt=True)
    for n in world.nodes:
        if n["type"] == "LayerSet":
            order, layers = n["fields"].get("order", []), n["kids"].get("layers", [])
            for i, layer in enumerate(layers, 1):
                if order and i not in order:
                    yield Finding(f"layer {i} is not in order, so it is never drawn", world.nodes[layer]["name"], way_out=f"add {i} to order", doubt=True)
        if n["type"].endswith("PickSensor"):
            wanted = set(n["fields"].get("objectType") or ["ALL"])
            offered, queue, seen = set(), list(n["kids"].get("pickTarget", [])), set()
            while queue:
                k = queue.pop()
                if k in seen:
                    continue
                seen.add(k)
                offered |= set(world.nodes[k]["fields"].get("objectType") or [])
                queue += [c for kids in world.nodes[k]["kids"].values() for c in kids]
            if offered and not wanted & (offered | {"ALL"}) and "ALL" not in offered:
                yield Finding(f"it looks for {', '.join(sorted(wanted))}, and its targets call themselves {', '.join(sorted(offered))}", n["name"], way_out="use one word for both")


def _answers(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out = list(_conflicts(world))
    for c in report["deafClocks"]:
        out.append(Finding(f"it is told to start at a moment {c['late']:.3g} seconds past, and it runs only {c['interval']:g}, so it never starts", f"TimeSensor {c['clock']}", way_out="send the timestamp that comes with the event", doubt=True))
    into = {(w["to"], w["into"]) for w in world.routes}
    for n in world.nodes:
        if n["type"] == "TimeSensor" and n["name"] in report["loadedClocks"] and (n["id"], "startTime") in into and not any((n["id"], f) in into for f in ("stopTime", "enabled", "loop")):
            out.append(Finding("a ROUTE is meant to start it, but with loop and startTime 0 it runs from the first moment, and nothing can stop it", f"TimeSensor {n['name']}", way_out="leave out loop, or route something to stopTime", doubt=True))
    running = {n["name"] for n in world.nodes if n["type"] == "TimeSensor" and {(n["id"], f) for f in ("startTime", "loop")} & into}
    for n in world.nodes:
        idle = n["type"] == "TimeSensor" and any(w["from"] == n["id"] for w in world.routes) and not n["fields"].get("loop")
        if idle and running and not world.exported and not n["fields"].get("startTime") and not {(n["id"], f) for f in ("startTime", "loop")} & into:
            out.append(Finding(f"nothing ever starts it, although {', '.join(sorted(running)[:2])} is started", f"TimeSensor {n['name']}", way_out="add a ROUTE to its startTime", doubt=True))
    if _whole(report, world):
        tries = lambda d: f"{d['tries']} tries"
        for d in report["dead"]:
            if not d["outside"]:
                out.append(Finding(f"{d['control']}: nothing in the scene changes, in {tries(d)}", d["node"], way_out="follow its ROUTE to the first node that stays silent", doubt=True))
        silent = {w["text"]: w for w in report["unusedWires"]}
        blocked = {world.nodes[w["to"]]["name"] for w in world.routes if w["text"] in silent}
        for text, w in silent.items():
            field_ = next(r["out"] for r in world.routes if r["text"] == text)
            known = SENDS.get(w["from"])
            modelled = bare(field_) in known if known is not None else MODELLED.search(w["from"])
            if modelled and (w["name"] not in blocked or w["from"] == "Script"):
                out.append(Finding(f"no event ever passes here, in {len(report['gestures'])} kinds of gesture", text, way_out=f"see why {w['name']} never sends it", doubt=True))
        for f in report["frozen"]:
            out.append(Finding(f"{f['field']} is driven, and always gets the value it already has, {f['value']}", f["node"], way_out="look at the sender", doubt=True))
        for name in report["neverBound"]:
            out.append(Finding("a ROUTE should bind it, and nobody ever sees it", name, way_out="send set_bind TRUE, and nothing else to the stack at that instant", doubt=True))
        for s in report["neverShown"]:
            out.append(Finding(f"child {', '.join(map(str, s['missing']))} of {s['of']} (counted from 0) is never chosen", s["node"], way_out="send that number, or remove the child", doubt=True))
    return Verdict.of(out, Strength.BOUNDED, **_facts(report, world))


def bare(name: str) -> str:
    return name.removeprefix("set_").removesuffix("_changed")


_BUTTON = '<Transform DEF="Box">' + BOX + '</Transform><Group><TouchSensor DEF="B"{}/>' + BOX + '</Group><TimeSensor DEF="T" cycleInterval="1"/><PositionInterpolator DEF="P" key="0 1" keyValue="0 0 0 0 2 0"/><ROUTE fromNode="B" fromField="touchTime" toNode="T" toField="startTime"/><ROUTE fromNode="T" fromField="fraction_changed" toNode="P" toField="set_fraction"/><ROUTE fromNode="P" fromField="value_changed" toNode="Box" toField="set_translation"/>'
answers = Check(
    "answers",
    _answers,
    "Does every control do something, and does every wire carry something?",
    "playing the scene with and without each gesture",
    "a control that does the wrong thing",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_BUTTON.format("")),
    lambda: snippet(_BUTTON.format(' enabled="false"')),
)


# --------------------------------------------------------------------------------------------------
def _again(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out = []
    for h in report["hover"]:
        out.append(Finding(f"{h['control']}, without a click, leaves {', '.join(h['fields'])} changed", way_out="use isActive or touchTime for a click, and undo on isOver FALSE", doubt=True))
    if _whole(report, world):
        for t in report["tired"]:
            out.append(Finding(f"{t['control']} worked, and then never again in {t['silent']} tries: the scene has come to a state with no way out", way_out="find the state that nothing leaves, or disable the control there", doubt=True))
        for o in report["oneValue"]:
            out.append(Finding(f"{o['field']} was told {o['value']} {o['times']} times and never anything else, so it cannot go back", o["node"], way_out=f"let {', '.join(o['sources']) or 'the sender'} send the other value too", doubt=True))
    return Verdict.of(out, Strength.BOUNDED, **_facts(report, world))


_TOGGLE = '<TouchSensor DEF="B"/>' + BOX + '<PointLight DEF="L" on="false"/><BooleanFilter DEF="F"/><BooleanToggle DEF="T"/><ROUTE fromNode="B" fromField="isActive" toNode="F" toField="set_boolean"/><ROUTE fromNode="F" fromField="inputTrue" toNode="T" toField="set_boolean"/><ROUTE fromNode="{}" fromField="{}" toNode="L" toField="set_on"/>'
again = Check(
    "again",
    _again,
    "Does it work a second time, and can it be undone?",
    "the same gestures many times over",
    "an ending that is meant to be one",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_TOGGLE.format("T", "toggle")),
    lambda: snippet(_TOGGLE.format("F", "inputTrue")),
)


# --------------------------------------------------------------------------------------------------
def _order(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out, named = [], set()
    for o in report["order"]:
        f = o["fields"][0]
        named |= {x["what"] for x in o["fields"]}
        out.append(Finding(f"{f['what']} ends as {f['one']} or as {f['other']}, when {o['by']}. The standard leaves that order open", when=o["after"], way_out="let one Script decide, and send one event", doubt=False))
    for c in report["contests"]:
        name = f"{c['node']}.{c['field']}"
        if c["times"] >= 3 and name not in named:
            out.append(Finding(f"{' and '.join(c['sources'])} send it different values at the same moment, {c['times']} times", name, way_out="stop one before the other starts", doubt=True))
    for c in report["comebacks"]:
        out.append(Finding(f"the event comes back to a wire that it has already used, {c['times']} times", c["wire"], way_out="break the ring of ROUTEs", doubt=True))
    return Verdict.of(out, Strength.BOUNDED, orders="4: as written, ROUTEs reversed, clocks reversed, one chain at a time", **_facts(report, world))


_TWO = '<Transform DEF="Box">' + BOX + '</Transform><TimeSensor DEF="A" cycleInterval="1" loop="true"/><TimeSensor DEF="B" cycleInterval="1" loop="{}"/><PositionInterpolator DEF="P" key="0 1" keyValue="0 0 0 0 2 0"/><PositionInterpolator DEF="Q" key="0 1" keyValue="0 0 0 3 0 0"/><ROUTE fromNode="A" fromField="fraction_changed" toNode="P" toField="set_fraction"/><ROUTE fromNode="B" fromField="fraction_changed" toNode="Q" toField="set_fraction"/><ROUTE fromNode="P" fromField="value_changed" toNode="Box" toField="set_translation"/><ROUTE fromNode="Q" fromField="value_changed" toNode="Box" toField="set_translation"/>'
order = Check(
    "order",
    _order,
    "Is the result the same in every browser?",
    "the same play with ROUTEs, clocks and chains taken in another order",
    "orders beyond the four that are tried",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_TWO.format("false")),
    lambda: snippet(_TWO.format("true")),
)


# --------------------------------------------------------------------------------------------------
def _pace(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out = []
    for o in report["pace"]:
        f = o["fields"][0]
        out.append(Finding(f"{f['what']} is {f['one']} at 10 frames a second and {f['other']} at 20", when=o["after"], way_out="multiply by the time since the last event, and do not count events", doubt=True))
    return Verdict.of(out, Strength.BOUNDED, **_facts(report, world))


_WALK = '<Transform DEF="Box">' + BOX + '</Transform><TimeSensor DEF="T" loop="true" cycleInterval="1"/><Script DEF="S"><field name="tick" type="SFTime" accessType="inputOnly"/><field name="place" type="SFVec3f" accessType="outputOnly"/><![CDATA[ecmascript: var x = 0, last = 0; function tick(now) {{ x += {}; last = now; place = new SFVec3f(x, 0, 0); }}]]></Script><ROUTE fromNode="T" fromField="time" toNode="S" toField="tick"/><ROUTE fromNode="S" fromField="place" toNode="Box" toField="set_translation"/>'
pace = Check(
    "pace",
    _pace,
    "Is it the same on a slow and on a fast machine?",
    "the same play with twice as many frames",
    "differences below a tenth",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_WALK.format("last ? now - last : 0")),
    lambda: snippet(_WALK.format("0.1")),
)


# --------------------------------------------------------------------------------------------------
def _smooth(scene: Scene):
    world, report = flat(scene), rehearsal(scene)
    out = [Finding(f"{j['field']} stands at {j['from']}, and {j['by']} begins at {j['to']}, so it jumps", j["node"], j["after"], "turn the keyValues round, or begin with the resting value", doubt=True) for j in report["jumps"]]
    return Verdict.of(out, Strength.BOUNDED, **_facts(report, world))


smooth = Check(
    "smooth",
    _smooth,
    "Does each motion begin where the last one ended?",
    "the value before and after each clock starts",
    "motions that a Script computes",
    Kind.VERIFIED,
    Strength.BOUNDED,
    5,
    lambda: snippet(_BUTTON.format("").replace("0 0 0 0 2 0", "0 0 0 0 2 0 0 0 0").replace('key="0 1"', 'key="0 0.5 1"')),
    lambda: snippet(_BUTTON.format("").replace("0 0 0 0 2 0", "0 2 0 0 0 0")),
)

REHEARSE = Suite([borders, logic, crashes, answers, again, order, pace, smooth], "rehearse")
