"""Words as a witness: what the scene says about itself, turned into linked data that other tools can question.

``MetadataSet`` nodes are X3D's own place for such statements. ``record`` reads them; ``graph`` turns them into RDF, with
the ``reference`` of each value as its property. ``exhibits`` asks whether the statements are there, whether the shapes in
``engine/court.shacl.ttl`` accept them, and whether they agree with the geometry they stand beside.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .core import Finding, Status
from .rule import Exhibit, rule
from .scene import Scene

SHAPES = Path(__file__).with_name("engine") / "court.shacl.ttl"
NEEDED = {"title": "a title", "creator": "who made it", "license": "a licence"}


def text(value: str | None) -> str:
    return (value or "").strip().strip("'\"").strip()


@dataclass
class Record:
    """What a scene states about the real thing it shows."""

    says: dict[str, object] = field(default_factory=dict)
    about: dict[str, str] = field(default_factory=dict)  # name -> reference (an IRI, or a note on the unit)

    def __bool__(self) -> bool:
        return bool(self.says)

    def number(self, name: str) -> float | None:
        v = self.says.get(name)
        return v if isinstance(v, float) else None


def record(scene: Scene, name: str = "record") -> Record:
    out = Record()
    for s in scene.of("MetadataSet"):
        if s.get("name") != name:
            continue
        for m in s:
            if not isinstance(m.tag, str) or not m.get("name"):
                continue
            if m.tag in ("MetadataDouble", "MetadataFloat", "MetadataInteger"):
                try:
                    out.says[m.get("name")] = float(text(m.get("value")).split()[0])
                except (ValueError, IndexError):
                    out.says[m.get("name")] = text(m.get("value"))
            elif m.tag == "MetadataString":
                out.says[m.get("name")] = text(m.get("value"))
            out.about[m.get("name")] = m.get("reference") or ""
    return out


def head(scene: Scene) -> dict[str, str]:
    return {(m.get("name") or "").lower(): m.get("content") or "" for m in scene.of("meta") if m.get("content")}


def skin(scene: Scene, under: str | None = None):
    """(corner numbers of all triangles, corner places) of the drawn faces, with equal places joined."""
    from .look import FACES, Look

    look = Look.__new__(Look)
    look.scene, look.turntable = scene, under
    points = [p.points for p in Look._parts(look) if under is None or p.turns]
    if not points:
        return np.zeros(0, int), np.zeros((0, 3))
    P = np.concatenate(points)
    place, index = np.unique(np.round(P * 1e6).astype(np.int64), axis=0, return_inverse=True)
    index = index.ravel().reshape(-1, 3)
    index = index[(index[:, 0] != index[:, 1]) & (index[:, 1] != index[:, 2]) & (index[:, 2] != index[:, 0])]
    assert FACES
    return index.ravel(), place / 1e6


def volume(tri: np.ndarray, places: np.ndarray) -> float:
    t = places[tri].reshape(-1, 3, 3)
    t = t - places.mean(0)
    return float(np.einsum("ij,ij->i", t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


def graph(scene: Scene, base: str = "urn:x3d:scene#"):
    """The scene's statements as RDF: its head, its record, and the names of its parts."""
    import rdflib
    from rdflib.namespace import DCTERMS, PROV, RDF, SDO, XSD

    g = rdflib.Graph()
    ns, x3d = rdflib.Namespace(base), rdflib.Namespace("https://www.web3d.org/specifications/X3dOntology4.0#")
    c = rdflib.Namespace("urn:x3dsure:court#")
    for p, n in (("dcterms", DCTERMS), ("prov", PROV), ("schema", SDO), ("x3d", x3d), ("court", c), ("scene", ns)):
        g.bind(p, n)
    me, said = ns[""], head(scene)
    g.add((me, RDF.type, x3d.Scene))
    g.add((me, RDF.type, c.Scene))
    for key, prop in (("title", DCTERMS.title), ("creator", DCTERMS.creator), ("description", DCTERMS.description)):
        if said.get(key):
            g.add((me, prop, rdflib.Literal(said[key])))
    if lic := said.get("license"):
        g.add((me, DCTERMS.license, rdflib.URIRef(lic) if lic.startswith("http") else rdflib.Literal(lic)))
    if ref := said.get("reference"):
        g.add((me, PROV.wasDerivedFrom, rdflib.URIRef(ref) if ref.startswith("http") else rdflib.Literal(ref)))
    for name, node in scene.names.items():
        if node.tag == "Transform":
            g.add((ns[name], RDF.type, x3d.Transform))
            g.add((me, DCTERMS.hasPart, ns[name]))
    if r := record(scene):
        thing = ns["thing"]
        g.add((thing, RDF.type, SDO.Product))
        g.add((me, SDO.about, thing))
        for key, value in r.says.items():
            iri = r.about.get(key, "").split(" ")[0]
            prop = rdflib.URIRef(iri) if iri.startswith("http") and "Quantity" not in iri else c[key]
            g.add((thing, prop, rdflib.Literal(value, datatype=XSD.double) if isinstance(value, float) else rdflib.Literal(value)))
    return g


def shacl(scene: Scene) -> tuple[Status, list[Finding]]:
    try:
        import pyshacl
        import rdflib
    except ImportError:
        return Status.UNKNOWN, [Finding("rdflib and pyshacl are not installed", way_out="pip install x3dsure[court]", doubt=True)]
    ok, result, _ = pyshacl.validate(graph(scene), shacl_graph=rdflib.Graph().parse(SHAPES), advanced=True)
    sh = rdflib.Namespace("http://www.w3.org/ns/shacl#")
    found = [Finding(str(result.value(r, sh.resultMessage)), str(result.value(r, sh.focusNode)).split("#")[-1] or "scene") for r in result.subjects(rdflib.RDF.type, sh.ValidationResult)]
    return (Status.PASS if ok else Status.FAIL), found


def exhibits(scene: Scene, tri=None, places=None, closed: bool = False) -> tuple[list[Exhibit], list[tuple[str, Finding]]]:
    out, found = [], []
    said, r = head(scene), record(scene)
    for key, what in NEEDED.items():
        ok = bool(said.get(key))
        out.append(Exhibit(f"words:{key}", True, "record", 4, Status.PASS if ok else Status.FAIL))
        if not ok:
            found.append((f"words:{key}", Finding(f"the file does not say {what}", "head", way_out=f'add <meta name="{key}" content="..."/>')))
    status, more = shacl(scene)
    out.append(Exhibit("words:shapes", True, "record", 4, status))
    found += [("words:shapes", f) for f in more]
    if not r:
        return out, found
    if tri is None or not len(tri) or not closed:
        out.append(Exhibit("words:mass", True, "record", 1, Status.UNKNOWN))
        found.append(("words:mass", Finding("the stated mass cannot be weighed, because the skin is not closed", doubt=True)))
        return out, found
    real = volume(tri, places)
    if (v := r.number("volume")) is not None:  # millionths of a litre
        a, b, d = round(v * 1e9), round(real * 1e9), round(real * 1e9 * 0.02)
        verdict = rule(a, b, 0, d)
        out.append(Exhibit("words:volume", True, "geometry", 4, verdict, [f"rule 4 {a} {b} 0 {d}"]))
        if verdict is not Status.PASS:
            found.append(("words:volume", Finding(f"it states {v * 1e6:.0f} cm3, but the skin encloses {real * 1e6:.0f} cm3", "record", way_out="check the scale", amount=round(v / real, 4))))
    if (m := r.number("mass")) is not None:
        low, high = r.number("densityLow") or 20.0, r.number("densityHigh") or 22600.0  # polystyrene foam, osmium
        a, s, d = round(m / real * 10), round((low + high) * 5), round((high - low) * 5)
        verdict = rule(a, s, 0, d)
        out.append(Exhibit("words:mass", True, "geometry", 4, verdict, [f"rule 4 {a} {s} 0 {d}"]))
        if verdict is not Status.PASS:
            found.append(("words:mass", Finding(f"{m:g} kg in {real * 1e6:.0f} cm3 is {m / real:.0f} kg/m3, outside {low:.0f} to {high:.0f}", "record", way_out="check the unit of the mass and the scale", amount=round(m / real, 1))))
    return out, found


def label(scene: Scene, says: dict[str, str], name: str = "") -> tuple[bytes, list[str]]:
    """The same file with the missing statements added to its head. What is there already is never changed.

    The text is edited, not rebuilt, so every other byte stays as it was.
    """
    from html import escape

    have = head(scene)
    says = {"title": name, **says} if name else says
    new = {k: v for k, v in says.items() if v and not have.get(k)}
    if not new:
        return scene.text, []
    lines = "".join(f'\n    <meta name="{k}" content="{escape(v)}"/>' for k, v in new.items()).encode()
    text = scene.text
    if (at := text.find(b"</head>")) >= 0:
        done = text[:at].rstrip() + lines + b"\n  " + text[at:]
    elif (at := text.find(b"<head/>")) >= 0:
        done = text[:at] + b"<head>" + lines + b"\n  </head>" + text[at + 7 :]
    else:
        at = text.index(b"<Scene")
        done = text[:at] + b"<head>" + lines + b"\n  </head>\n  " + text[at:]
    if {**have, **{k.lower(): v for k, v in new.items()}} != head(Scene(done)):
        raise ValueError("the head could not be edited safely")
    return done, list(new)
