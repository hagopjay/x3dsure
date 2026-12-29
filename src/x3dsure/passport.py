"""Evidence that travels: the judgement as JSON, as linked data (EARL and PROV), inside the X3D file, and as a page to read."""

from __future__ import annotations

import base64
import html
from pathlib import Path

import numpy as np

from .assurance import SET, _put, digest
from .core import Status
from .court import Judgement, as_json
from .scene import Scene

OUTCOME = {Status.PASS: "passed", Status.FAIL: "failed", Status.UNKNOWN: "cantTell", Status.SKIP: "inapplicable"}
SURE = ("opinion", "sampled", "bounded", "certified", "proved")


def as_rdf(j: Judgement):
    """W3C EARL says what was tested and how it went; PROV says from what, and when."""
    import rdflib
    from rdflib.namespace import DCTERMS, PROV, RDF, XSD

    EARL, C = rdflib.Namespace("http://www.w3.org/ns/earl#"), rdflib.Namespace("urn:x3dsure:court#")
    g = rdflib.Graph()
    for p, n in (("earl", EARL), ("prov", PROV), ("dcterms", DCTERMS), ("court", C)):
        g.bind(p, n)
    subject, run, tool = rdflib.URIRef(f"urn:sha256:{j.digest}"), rdflib.BNode(), rdflib.URIRef("urn:x3dsure:0.3")
    when = rdflib.Literal(j.when, datatype=XSD.dateTime)
    g.add((subject, RDF.type, EARL.TestSubject)), g.add((subject, RDF.type, PROV.Entity)), g.add((subject, DCTERMS.title, rdflib.Literal(j.subject)))
    g.add((tool, RDF.type, EARL.Software)), g.add((run, RDF.type, PROV.Activity)), g.add((run, PROV.used, subject)), g.add((run, PROV.endedAtTime, when)), g.add((run, PROV.wasAssociatedWith, tool))
    if j.truth:
        light = rdflib.URIRef(f"urn:sha256:{j.truth['digest']}")
        g.add((light, RDF.type, PROV.Entity)), g.add((light, DCTERMS.source, rdflib.Literal(j.truth["source"]))), g.add((run, PROV.used, light))
    g.add((subject, C.verdict, C[j.status.value])), g.add((subject, C.independentSources, rdflib.Literal(j.independent)))
    for e in j.exhibits:
        a, r = rdflib.BNode(), rdflib.BNode()
        g.add((a, RDF.type, EARL.Assertion)), g.add((a, EARL.subject, subject)), g.add((a, EARL.assertedBy, tool)), g.add((a, EARL.test, C[f"check/{e.name}"])), g.add((a, EARL.mode, EARL.automatic)), g.add((a, PROV.wasGeneratedBy, run))
        g.add((a, EARL.result, r)), g.add((r, RDF.type, EARL.TestResult)), g.add((r, EARL.outcome, EARL[OUTCOME[e.verdict]])), g.add((r, C.strength, rdflib.Literal(SURE[e.strength]))), g.add((r, C.source, rdflib.Literal(e.source))), g.add((r, C.needed, rdflib.Literal(e.needed)))
        for n, f in j.findings:
            if n == e.name or (n.startswith("light") and e.name == f"{n if n != 'light:yardstick' else 'light'}:{f.where}"):
                g.add((r, DCTERMS.description, rdflib.Literal(str(f))))
    return g


def seal(scene: Scene, j: Judgement) -> bytes:
    """The file with its verdict inside, and a fingerprint that stops fitting when the file changes. ``x3dsure check`` reads it."""
    from lxml import etree

    root = etree.fromstring(scene.text)
    node = root.find("Scene")
    for old in [m for m in node if m.tag == "MetadataSet" and m.get("name") == SET]:
        node.remove(old)
    mark = digest(node)
    evidence = etree.Element("MetadataSet", name=SET, reference="x3dsure")
    for k, v in {"digest": mark, "status": j.status.value, "weakest link": SURE[j.strength], "independent sources": j.independent, "judge": "Lean" if j.lean else "Python twin"}.items():
        _put(evidence, k, v)
    for w in ("words", "numbers", "light"):
        _put(evidence, w, v.value if (v := j.by(w)) else "not asked")
    for n in j.blamed():
        _put(evidence, "light speaks against", n)
    node.insert(0, evidence)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8")


def _png(a: np.ndarray) -> str:
    import cv2

    ok, b = cv2.imencode(".jpg", (np.clip(a, 0, 1) * 255).astype(np.uint8)[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 86])
    return "data:image/jpeg;base64," + base64.b64encode(b).decode()


def heat(gap: np.ndarray, tolerance: float) -> np.ndarray:
    """Quiet where the light agrees, amber near the tolerance, red beyond it."""
    t = np.nan_to_num(gap / tolerance / 2, nan=0.0).clip(0, 1)[..., None]
    a, b, c = np.array([0.05, 0.08, 0.13]), np.array([0.98, 0.70, 0.20]), np.array([1.0, 0.22, 0.20])
    return np.where(t < 0.5, a + (b - a) * t * 2, b + (c - b) * (t * 2 - 1)) * np.where(np.isnan(gap), 0.0, 1.0)[..., None]


def as_html(j: Judgement, truth=None, shots=None) -> str:
    q = html.escape
    tone = {Status.PASS: "pass", Status.FAIL: "fail", Status.UNKNOWN: "unknown", Status.SKIP: "skip", None: "skip"}
    word = lambda v: "not asked" if v is None else v.value  # noqa: E731
    rows = "".join(f'<tr class="{tone[e.verdict]}"><td>{q(e.name)}<td>{e.verdict.value}<td>{SURE[e.strength]}<td>{q(e.source)}<td>{"yes" if e.needed else "no"}' for e in j.exhibits)
    finds = "".join(f"<li><b>{q(n)}</b> {q(str(f))}" for n, f in j.findings) or "<li>nothing"
    pictures = ""
    if truth is not None and j.light:
        t = next(iter(j.light.values()))
        for v in sorted(t.maps, key=lambda n: -np.nanmean(np.nan_to_num(t.maps[n])))[:4]:
            view = next(x for x in truth.views if x.name == v)
            col = np.clip(truth.see(view)[0], 0, 1)
            up = lambda a: np.repeat(np.repeat(a, 3, 0), 3, 1)  # noqa: E731
            pictures += f'<figure><img alt="photographed light" src="{_png(up(col))}"><img alt="difference" src="{_png(up(heat(t.maps[v], t.tolerance.colour)))}"><figcaption>{q(v)}: the photographed object, and where the scene leaves it</figcaption></figure>'
    three = "".join(f'<div class="{tone[j.by(w)]}"><h2>{w}</h2><p>{word(j.by(w))}</p></div>' for w in ("words", "numbers", "light"))
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{q(j.subject)}: {j.status.value}</title>
<style>:root{{color-scheme:dark}}body{{font:15px/1.5 system-ui,sans-serif;background:#0b0f16;color:#dfe6f1;max-width:1000px;margin:0 auto;padding:24px}}h1{{font-size:28px}}.three{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}}.three div{{padding:12px 16px;border-radius:10px;background:#141b27;border-left:6px solid #56627a}}h2{{margin:0;font-size:16px}}.three p{{margin:0;font-size:22px}}div.pass{{border-color:#3fbf7f}}div.fail{{border-color:#ff5a4d}}div.unknown{{border-color:#f0b23c}}table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{text-align:left;padding:4px 8px;border-bottom:1px solid #222c3c}}tr.fail td:nth-child(2){{color:#ff7a6e}}tr.unknown td:nth-child(2){{color:#f0b23c}}tr.pass td:nth-child(2){{color:#5fd39a}}figure{{display:inline-block;margin:8px}}img{{max-width:45%;border-radius:6px}}code{{color:#9fb3d1;word-break:break-all}}</style>
<h1>{q(j.subject)}: {j.status.value}</h1><p>{j.independent} independent sources. The weakest needed link is <b>{SURE[j.strength]}</b>. Judged by {"a program proved in Lean, in agreement with its Python twin" if j.lean else "the Python twin of the Lean judge"}, {q(j.when)}.</p><div class="three">{three}</div>{pictures}<h2>Findings</h2><ul>{finds}</ul><h2>Every exhibit</h2><table><tr><th>Exhibit<th>Verdict<th>Strength<th>Source<th>Needed</tr>{rows}</table><p>File <code>sha256 {j.digest}</code></p></html>"""


def write(j: Judgement, folder, scene: Scene | None = None, truth=None) -> list[Path]:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    stem = Path(j.subject).stem
    out = {f"{stem}.judgement.json": as_json(j), f"{stem}.judgement.html": as_html(j, truth)}
    try:
        out[f"{stem}.judgement.ttl"] = as_rdf(j).serialize(format="turtle")
    except ImportError:
        pass
    if scene is not None:
        out[f"{stem}.sealed.x3d"] = seal(scene, j)
    done = []
    for name, data in out.items():
        path = folder / name
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        done.append(path)
    return done
