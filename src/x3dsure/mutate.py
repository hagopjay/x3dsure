"""Break good work on purpose, to find out what your checks can see. Also: harmless edits, to find out when they cry wolf."""

from __future__ import annotations

import random
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from lxml import etree

NUMBER = re.compile(r"-?\d+\.?\d*(?:[eE][-+]?\d+)?")
FIXED = {"X3D", "head", "Scene", "meta", "component", "unit"}
NOT_NUMERIC = {
    "DEF",
    "USE",
    "name",
    "type",
    "url",
    "content",
    "description",
    "containerField",
    "class",
    "style",
    "coordIndex",
    "version",
    "string",
    "rules",
    "value",
}


@dataclass(frozen=True)
class Mutant:
    id: str
    kind: str
    what: str
    text: str


def _tree(text: str):
    return etree.fromstring(
        text.encode(),
        etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True, strip_cdata=False),
    )


def _nodes(root):
    return [e for e in root.iter() if isinstance(e.tag, str) and e.tag not in FIXED]


def _label(e) -> str:
    up = e
    while up is not None and not up.get("DEF"):
        up = up.getparent()
    return f"{e.tag} in {up.get('DEF') if up is not None else 'Scene'}"


def _numeric(root) -> list:
    return [
        (e, k)
        for e in _nodes(root)
        for k, v in e.attrib.items()
        if k not in NOT_NUMERIC
        and not k.startswith("{")
        and NUMBER.fullmatch(v.replace(",", " ").split()[0] if v.split() else "")
    ]


def misspelt(root, rng):
    e, k = rng.choice(
        [(e, k) for e in _nodes(root) for k in e.attrib if len(k) > 2 and not k.startswith("{")]
    )
    i = rng.randrange(len(k) - 1)
    new = k[:i] + k[i + 1] + k[i] + k[i + 2 :]
    new = new if new != k else k + "s"
    e.set(new, e.attrib.pop(k))
    return f"{_label(e)}: {k} written as {new}"


def left_out(root, rng):
    e, k = rng.choice([(e, k) for e in _nodes(root) for k in e.attrib if not k.startswith("{")])
    e.attrib.pop(k)
    return f"{_label(e)}: {k} left out"


def deleted(root, rng):
    e = rng.choice([e for e in _nodes(root) if e.tag != "ROUTE"])
    what = _label(e)
    e.getparent().remove(e)
    return f"{what} deleted"


def cut_wire(root, rng):
    e = rng.choice([e for e in _nodes(root) if e.tag == "ROUTE"])
    e.getparent().remove(e)
    return f"wire {e.get('fromNode')} to {e.get('toNode')} cut"


def rewired(root, rng):
    wires = [e for e in _nodes(root) if e.tag == "ROUTE"]
    e, k = rng.choice(wires), rng.choice(["fromNode", "fromField", "toNode", "toField"])
    old = e.get(k)
    e.set(k, rng.choice([w.get(k) for w in wires if w.get(k) != old]))
    return f"wire {k} {old} became {e.get(k)}"


def _change_number(root, rng, change, words):
    e, k = rng.choice(_numeric(root))
    v = e.get(k)
    m = rng.choice([m for m in NUMBER.finditer(v) if float(m.group()) != 0])
    new = change(m.group())
    e.set(k, v[: m.start()] + new + v[m.end() :])
    return f"{_label(e)}: {k} {m.group()} {words} {new}"


def rescaled(root, rng):
    factor = rng.choice([0.5, 0.9, 0.96, 1.04, 1.1, 2])
    return _change_number(root, rng, lambda s: f"{float(s) * factor:.6g}", "rescaled to")


def sign(root, rng):
    return _change_number(root, rng, lambda s: s[1:] if s[0] == "-" else "-" + s, "turned to")


def swapped(root, rng):
    e, k = rng.choice([(e, k) for e, k in _numeric(root) if len(set(e.get(k).split())) > 1])
    v = e.get(k).split()
    i = rng.choice([i for i in range(len(v) - 1) if v[i] != v[i + 1]])
    v[i], v[i + 1] = v[i + 1], v[i]
    e.set(k, " ".join(v))
    return f"{_label(e)}: two numbers of {k} changed places"


def lost_number(root, rng):
    e, k = rng.choice([(e, k) for e, k in _numeric(root) if len(e.get(k).split()) > 1])
    v = e.get(k).split()
    v.pop(rng.randrange(len(v)))
    e.set(k, " ".join(v))
    return f"{_label(e)}: one number of {k} lost"


def bad_face(root, rng):
    e = rng.choice([e for e in _nodes(root) if e.tag == "IndexedFaceSet" and e.get("coordIndex")])
    faces = [
        f.split() for f in re.split(r"(?:^|\s)-1(?=\s|$)", e.get("coordIndex").replace(",", " ")) if f.split()
    ]
    i, how = rng.randrange(len(faces)), rng.choice(["missing", "turned over", "tied to the wrong point"])
    if how == "missing":
        faces.pop(i)
    elif how == "turned over":
        faces[i].reverse()
    else:
        j = rng.randrange(len(faces[i]))
        faces[i][j] = str(max(0, int(faces[i][j]) + rng.choice([-1, 1])))
    e.set("coordIndex", " ".join(" ".join(f) + " -1" for f in faces))
    return f"{_label(e)}: a face {how}"


def renamed(root, rng):
    named = [e for e in _nodes(root) if e.get("DEF")]
    e = rng.choice(named)
    old = e.get("DEF")
    e.set("DEF", rng.choice([o.get("DEF") for o in named if o is not e]))
    return f"{old} renamed to {e.get('DEF')}"


FAULTS: dict[str, Callable] = {
    f.__name__: f
    for f in (
        misspelt,
        left_out,
        deleted,
        cut_wire,
        rewired,
        rescaled,
        sign,
        swapped,
        lost_number,
        bad_face,
        renamed,
    )
}


# Harmless edits. A check that fires on one of these is wrong.
def _routes_shuffled(root, rng):
    wires = [e for e in _nodes(root) if e.tag == "ROUTE"]
    if len(wires) < 2:
        raise IndexError
    parent = wires[-1].getparent()
    rng.shuffle(wires)
    for e in wires:
        e.getparent().remove(e)
    parent.extend(wires)
    return "wires listed in another order"


def _recoloured(root, rng):
    done = [
        e.set(k, " ".join(f"{rng.uniform(0.1, 0.9):.2f}" for _ in range(3)))
        for e in _nodes(root)
        for k in ("baseColor", "diffuseColor")
        if e.get(k)
    ]
    if not done:
        raise IndexError
    return "new colours"


def _renamed_well(root, rng):
    old = rng.choice(
        [
            e.get("DEF")
            for e in _nodes(root)
            if e.get("DEF")
            and e.tag != "Script"
            and not e.get("DEF").lower().startswith(("floor", "ground", "terrain"))
        ]
    )
    if any(old in "".join(e.itertext()) for e in root.iter("Script")):
        raise IndexError
    for e in _nodes(root):
        for k in ("DEF", "USE", "fromNode", "toNode"):
            if e.get(k) == old:
                e.set(k, f"{old}Renamed")
    return f"{old} renamed everywhere"


def _comment(root, rng):
    scene = root.find("Scene")
    scene.insert(rng.randrange(len(scene) + 1), etree.Comment(" a note to the next person "))
    return "a comment added"


def _slower(root, rng):
    clocks = [e for e in _nodes(root) if e.tag == "TimeSensor" and e.get("cycleInterval")]
    e = rng.choice(clocks)
    e.set("cycleInterval", f"{float(e.get('cycleInterval')) * rng.uniform(1.1, 2):.3g}")
    return "a slower clock"


def _lens(root, rng):
    e = rng.choice([e for e in _nodes(root) if e.tag == "Viewpoint"])
    e.set("fieldOfView", f"{rng.uniform(0.6, 1.1):.2f}")
    return "another lens"


def _spaced(root, rng):
    e, k = rng.choice([(e, k) for e, k in _numeric(root) if len(e.get(k).split()) > 1])
    e.set(k, "  ".join(e.get(k).split()))
    return "other spacing between numbers"


HARMLESS: dict[str, Callable] = {
    f.__name__.strip("_"): f
    for f in (_routes_shuffled, _recoloured, _renamed_well, _comment, _slower, _lens, _spaced)
}


def edits(
    text: str, per_kind: int = 10, seed: int = 0, kinds: dict[str, Callable] = FAULTS
) -> Iterator[Mutant]:
    """Single random edits, each different from the original and from the others. Same seed, same edits."""
    rng, seen = random.Random(seed), {etree.tostring(_tree(text))}
    for kind, edit in kinds.items():
        made = 0
        for _ in range(per_kind * 10):
            if made == per_kind:
                break
            root = _tree(text)
            try:
                what = edit(root, rng)
            except (IndexError, ValueError):  # this kind of edit does not fit here
                continue
            new = etree.tostring(root)
            if new in seen:
                continue
            seen.add(new)
            yield Mutant(f"{kind}-{made:02d}", kind, what, new.decode())
            made += 1
