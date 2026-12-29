"""Why should anybody believe it? Arguments built from verdicts, and evidence that travels with the file."""

from __future__ import annotations

import copy
import hashlib
from dataclasses import dataclass, field

from lxml import etree

from .core import Check, Finding, Kind, Report, Skip, Status, Strength, Verdict
from .scene import Scene


@dataclass
class Goal:
    """A claim, held up by smaller claims, verdicts or whole reports. The weakest support decides.

    ``assumes`` lists what nobody checked. Write it down: it is the first place to look when a
    proved system fails.
    """

    claim: str
    by: list[Goal | Verdict | Report] = field(default_factory=list)
    assumes: list[str] = field(default_factory=list)

    @property
    def status(self) -> Status:
        seen = [b.status for b in self.by if b.status is not Status.SKIP]
        if not seen:
            return Status.UNKNOWN  # a claim with nothing under it
        for status in (Status.FAIL, Status.UNKNOWN):
            if status in seen:
                return status
        return Status.PASS

    @property
    def strength(self) -> Strength:
        used = [b.strength for b in self.by if b.status is not Status.SKIP]
        return min(used, default=Strength.OPINION)

    def gaps(self, path: str = "") -> list[str]:
        """Every claim that has no evidence yet."""
        here = f"{path} > {self.claim}" if path else self.claim
        if not self.by:
            return [here]
        return [g for b in self.by if isinstance(b, Goal) for g in b.gaps(here)]

    def outline(self, depth: int = 0) -> str:
        pad = "  " * depth
        lines = [f"{pad}- **{self.claim}** [{self.status.value}, {self.strength.name.lower()}]"]
        lines += [f"{pad}  - assumes: {a}" for a in self.assumes]
        for b in self.by:
            lines.append(
                b.outline(depth + 1)
                if isinstance(b, Goal)
                else f"{pad}  - {b.subject or 'report' if isinstance(b, Report) else b.check or 'evidence'}: {b.status.value}, {b.strength.name.lower()}"
            )
        return "\n".join(lines)


SET = "evidence"


def digest(node) -> str:
    """A fingerprint of a node's content. Evidence sets, comments and spacing do not change it."""
    clean = copy.deepcopy(node)
    clean.tail = None
    for old in [e for e in clean.iter("MetadataSet") if e.get("name") == SET]:
        old.getparent().remove(old)
    for e in clean.iter():
        if isinstance(e.tag, str):
            for k, v in e.attrib.items():
                e.set(k, " ".join(v.split()))
        if e.text and not e.text.strip():
            e.text = None
        if e.tail and not e.tail.strip():
            e.tail = None
    data = etree.tostring(clean, method="c14n", with_comments=False)
    return hashlib.sha256(data).hexdigest()


def _put(parent, name, value):
    etree.SubElement(
        parent,
        "MetadataString",
        name=name,
        containerField="value",
        value='"' + str(value).replace("\\", "\\\\").replace('"', '\\"') + '"',
    )


def stamp(scene: Scene, report: Report, name: str | None = None) -> Scene:
    """Write a report into the file, beside the node it is about, with a fingerprint of that node.

    When the node changes, the fingerprint no longer fits and ``fresh`` says that the evidence is
    old. A converter that drops the evidence is visible too: the set is gone. The fingerprint shows
    accidents, not forgery: for that, sign the file.
    """
    root = etree.fromstring(scene.text)
    node = root.find("Scene")
    if name is not None:
        node = next((e for e in root.iter() if isinstance(e.tag, str) and e.get("DEF") == name), None)
        if node is None:
            raise KeyError(f"no node is called {name}")
    for old in [m for m in node if m.tag == "MetadataSet" and m.get("name") == SET]:
        node.remove(old)
    mark = digest(node)
    # A Scene holds metadata as a plain child; any other node holds it in its metadata field.
    evidence = etree.Element("MetadataSet", name=SET, reference="x3dsure")
    if name is not None:
        evidence.set("containerField", "metadata")
    _put(evidence, "digest", mark)
    _put(evidence, "status", report.status.value)
    for v in report.verdicts:
        _put(evidence, v.check, f"{v.status.value}, {v.strength.name.lower()}")
    node.insert(0, evidence)
    return Scene(etree.tostring(root, xml_declaration=True, encoding="UTF-8"), scene.folder)


def _fresh(scene: Scene):
    sets = [e for e in scene.of("MetadataSet") if e.get("name") == SET and e.get("reference") == "x3dsure"]
    if not sets:
        raise Skip("the file carries no evidence")
    out = []
    for s in sets:
        said = {m.get("name"): (m.get("value") or "").strip('"') for m in s}
        owner = s.getparent()
        if said.get("digest") != digest(owner):
            out.append(
                Finding(
                    "the evidence is about an older version",
                    scene.label(owner),
                    way_out="run the checks again and stamp the new report",
                )
            )
        elif said.get("status") == "fail":
            out.append(Finding("the evidence itself says fail", scene.label(owner)))
    return out


def _example(change: bool) -> Scene:
    from .samples import BOX, snippet

    done = stamp(
        snippet(f'<Transform DEF="Part">{BOX}</Transform>'),
        Report([Verdict(Status.PASS, Strength.PROVED, check="closed")]),
        "Part",
    )
    return Scene(done.text.replace(b"1 1 1", b"1 1 2")) if change else done


fresh = Check(
    "fresh",
    _fresh,
    "Is the evidence about this version of the thing?",
    "a fingerprint of the node, compared with the one that was stamped",
    "whether the evidence was honest",
    Kind.MEANING,
    Strength.PROVED,
    1,
    lambda: _example(False),
    lambda: _example(True),
)
