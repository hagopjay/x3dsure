"""Open every prototype and every Inline, and lay the whole scene out as one flat list of nodes and wires.

A file that is read on its own hides what happens inside a prototype or behind an Inline. After this
step each copy of a prototype has its own nodes, IS connections have become plain wires, and names tell
where a node lives: ``LeftLamp/Beat`` is the clock Beat inside the prototype copy LeftLamp.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from urllib.parse import urlparse

from lxml import etree

from .scene import Scene

DEEPEST = 12  # prototypes in prototypes, files in files
MOST_NODES = 60_000
GRAPHICAL_CHILDREN = "children"


@cache
def node_table() -> dict:
    """Fields of every X3D 4.0 node: [type, access, default]. Made from the consortium's X3DUOM file."""
    return json.loads((Path(__file__).parent / "engine" / "nodes.json").read_text())


@dataclass
class Trouble:
    """Something at a border that cannot work, found while opening the scene."""

    what: str
    where: str
    way_out: str = ""
    doubt: bool = False


@dataclass
class Flat:
    nodes: list[dict] = field(default_factory=list)
    routes: list[dict] = field(default_factory=list)
    roots: list[int] = field(default_factory=list)
    troubles: list[Trouble] = field(default_factory=list)
    unopened: list[str] = field(default_factory=list)
    exported: list[str] = field(default_factory=list)  # another file may drive these

    def for_engine(self) -> dict:
        return {"nodes": self.nodes, "routes": self.routes, "roots": self.roots, "unopened": self.unopened}


@dataclass
class Prototype:
    name: str
    interface: dict[str, tuple[str, str, etree._Element]]
    body: etree._Element | None
    scope: Scope | None


@dataclass
class Copy:
    """One use of a prototype: each of its fields leads to these places inside."""

    label: str
    prototype: str
    doors: dict[str, list[tuple[int, str]]] = field(default_factory=dict)
    types: dict[str, str] = field(default_factory=dict)
    first: int | None = None
    unknown: bool = False


class Scope:
    def __init__(self, folder: Path | None, prefix: str, outer: Scope | None = None):
        self.folder, self.prefix, self.outer = folder, prefix, outer
        self.names: dict[str, int | Copy] = {}
        self.prototypes: dict[str, Prototype] = {}
        self.exports: dict[str, int | Copy] = {}
        self.inlines: dict[str, Scope | None] = {}

    def prototype(self, name: str) -> Prototype | None:
        found = self.prototypes.get(name)
        return found or (self.outer.prototype(name) if self.outer else None)


def bare(name: str) -> str:
    return name.removeprefix("set_").removesuffix("_changed")


def _strings(text: str | None) -> list[str]:
    text = text or ""
    quoted = re.findall(r'"((?:[^"\\]|\\.)*)"', text)
    return [q.replace('\\"', '"') for q in quoted] if quoted else ([text] if text.strip() else [])


def value_of(kind: str, text: str | None):
    """The value as JSON: numbers for numeric fields, true/false, text, or lists of these."""
    if kind in ("SFNode", "MFNode"):
        return None if kind == "SFNode" else []
    if kind == "SFString":
        return text or ""
    if kind == "MFString":
        return _strings(text)
    words = (text or "").replace(",", " ").split()
    if kind.endswith("Bool"):
        flags = [w.lower() == "true" for w in words]
        return flags if kind == "MFBool" else bool(flags and flags[0])
    numbers = []
    for w in words:
        try:
            numbers.append(float(int(w, 0)) if w.lower().startswith("0x") else float(w))
        except ValueError:
            return [] if kind.startswith("MF") else None
    if kind in ("SFFloat", "SFDouble", "SFTime", "SFInt32"):
        return numbers[0] if numbers else 0
    return numbers


class Expander:
    def __init__(self, scene: Scene):
        self.scene, self.flat, self.depth = scene, Flat(), 0
        self.files: dict[Path, etree._Element] = {}

    def run(self) -> Flat:
        for top in self.scene.root.findall("Scene"):
            scope = Scope(self.scene.folder, "")
            self.flat.roots += self.scope(top, scope)
        return self.flat

    # one name space ---------------------------------------------------------------------------------
    def scope(self, container, scope: Scope) -> list[int]:
        for e in container.iter("ProtoDeclare", "ExternProtoDeclare"):
            if not self._inside_other_declaration(e, container):
                self.declare(e, scope)
        roots = []
        for child in container:
            made = self.node(child, scope, None)
            if made is not None and child.get("containerField", GRAPHICAL_CHILDREN) == GRAPHICAL_CHILDREN:
                roots.append(made)
        for e in self._own(container, "IMPORT"):
            self.bring_in(e, scope)
        for e in self._own(container, "ROUTE"):
            self.route(e, scope)
        for e in self._own(container, "EXPORT"):
            local, name = e.get("localDEF") or "", e.get("AS") or e.get("localDEF") or ""
            if local in scope.names:
                scope.exports[name] = scope.names[local]
                if not scope.prefix:
                    self.flat.exported.append(name)
            else:
                self.trouble(f"it exports {local}, and no node has that name", f"EXPORT {name}", "export a DEF that exists")
        return roots

    @staticmethod
    def _inside_other_declaration(e, container) -> bool:
        up = e.getparent()
        while up is not None and up is not container:
            if up.tag == "ProtoDeclare":
                return True
            up = up.getparent()
        return False

    def _own(self, container, tag: str):
        return [e for e in container.iter(tag) if not self._inside_other_declaration(e, container)]

    # prototypes -------------------------------------------------------------------------------------
    def declare(self, e, scope: Scope) -> None:
        name = e.get("name") or ""
        fields = e.find("ProtoInterface") if e.tag == "ProtoDeclare" else e
        interface = {
            f.get("name"): (f.get("type") or "", f.get("accessType") or "", f)
            for f in (fields if fields is not None else [])
            if f.tag == "field"
        }
        if e.tag == "ProtoDeclare":
            scope.prototypes[name] = Prototype(name, interface, e.find("ProtoBody"), scope)
            return
        for url in _strings(e.get("url")):
            address, _, wanted = url.partition("#")
            root = self.file(address, scope)
            if root is None:
                continue
            for d in root.iter("ProtoDeclare"):
                if d.get("name") == (wanted or d.get("name")):
                    path = (scope.folder / address).parent if scope.folder else None
                    home = Scope(path, scope.prefix)
                    for other in root.iter("ProtoDeclare", "ExternProtoDeclare"):
                        if not self._inside_other_declaration(other, root) and other is not d:
                            self.declare(other, home)
                    self.declare(d, home)
                    found = home.prototypes[d.get("name")]
                    for f, (kind, *_rest) in interface.items():
                        if f not in found.interface or found.interface[f][0] != kind:
                            self.trouble(f"field {f} is not in the prototype that {address} declares", f"ExternProtoDeclare {name}", "make both interfaces say the same")
                    scope.prototypes[name] = found
                    return
            self.trouble(f"{address} holds no prototype called {wanted}", f"ExternProtoDeclare {name}", "correct the name after the #")
        scope.prototypes[name] = Prototype(name, interface, None, None)
        self.flat.unopened.append(f"prototype {name}")

    def instance(self, e, scope: Scope) -> Copy | None:
        name = e.get("name") or ""
        prototype = scope.prototype(name)
        label = scope.prefix + (e.get("DEF") or f"{name} (line {e.sourceline})")
        copy = Copy(label, name)
        if prototype is None or prototype.body is None:
            copy.unknown = True
            if prototype is None:
                self.flat.unopened.append(f"prototype {name}")
            return copy
        copy.types = {f: kind for f, (kind, *_rest) in prototype.interface.items()}
        given = {f.get("name"): f for f in e if f.tag == "fieldValue"}
        for wrong in given.keys() - prototype.interface.keys():
            self.trouble(f"it sets {wrong}, which prototype {name} does not have", label, "correct the field name")
        if self.depth >= DEEPEST:
            copy.unknown = True
            return copy
        outer = getattr(scope, "copy", None)
        passed = [(c.get("nodeField") or "", c.get("protoField") or "") for i in e.findall("IS") for c in i.iter("connect")]
        for inside, outside in passed:
            source = scope.given.get(outside) if outer is not None else None
            if source is None and outer is not None and outside in scope.shape.interface:
                source = scope.shape.interface[outside][2]
            if source is not None:
                given.setdefault(inside, source)
        inner = Scope(prototype.scope.folder, label + "/", prototype.scope)
        inner.copy, inner.given, inner.outside, inner.shape = copy, given, scope, prototype
        self.depth += 1
        body = self.scope(prototype.body, inner)
        self.depth -= 1
        copy.first = body[0] if body else None
        connected = set(copy.doors)
        for inside, outside in passed:
            if outer is not None:
                outer.doors.setdefault(outside, []).extend(copy.doors.get(inside, []))
        lent = e.getparent().tag in ("field", "fieldValue") or (
            e.get("DEF") and any(u.getparent().tag == "fieldValue" for u in e.getroottree().iterfind(f".//ProtoInstance[@USE='{e.get('DEF')}']"))
        )
        if lent and given.keys() - connected:
            self.flat.unopened.append(f"fields of prototype {name}, read by a Script")
        for f in given.keys() & prototype.interface.keys():
            if f not in connected and not lent:  # a Script may read the fields of a prototype lent to it
                self.trouble(f"it sets {f}, and nothing inside prototype {name} uses that field", label, "connect the field inside the body with IS", doubt=True)
        return copy

    def connect(self, e, node: int, known: dict, scope: Scope) -> None:
        """IS: the prototype's field and the node's field become one."""
        copy, record = getattr(scope, "copy", None), self.flat.nodes[node]
        if copy is None:
            return
        for c in e.iter("connect"):
            inside, outside = bare(c.get("nodeField") or ""), c.get("protoField") or ""
            if inside == "metadata":
                continue
            if outside not in scope.shape.interface:
                self.trouble(f"IS names {outside}, which is not in the interface", record["name"], "correct protoField")
                continue
            kind, access, declared = scope.shape.interface[outside]
            field_ = next((k for k in (c.get("nodeField"), inside, f"set_{inside}", f"{inside}_changed") if k in known), None)
            if field_ is None:
                self.trouble(f"IS names {c.get('nodeField')}, which {record['type']} does not have", record["name"], "correct nodeField")
                continue
            if known[field_][0] != kind:
                self.trouble(f"IS joins {outside} ({kind}) to {field_} ({known[field_][0]})", record["name"], "join fields of one type")
            copy.doors.setdefault(outside, []).append((node, field_))
            record.setdefault("open", []).append(field_)
            source = scope.given.get(outside)
            if source is None:
                source, home = declared, scope
            else:
                home = scope.outside
            if access in ("initializeOnly", "inputOutput"):
                if kind in ("SFNode", "MFNode"):
                    kids = [k for k in (self.node(x, home, None) for x in source) if k is not None]
                    if kids:
                        record["kids"].setdefault(field_, []).extend(kids)
                elif source.get("value") is not None:
                    value = value_of(kind, source.get("value"))
                    record["fields"][field_] = value
                    if field_ in record.get("script", {}).get("fields", {}):
                        record["script"]["fields"][field_]["value"] = value

    # nodes ------------------------------------------------------------------------------------------
    def node(self, e, scope: Scope, parent: int | None) -> int | None:
        if not isinstance(e.tag, str) or e.tag in ("ROUTE", "IMPORT", "EXPORT", "ProtoDeclare", "ExternProtoDeclare", "IS"):
            return None
        if e.tag.startswith("Metadata") or e.tag == "WorldInfo" or len(self.flat.nodes) > MOST_NODES:
            return None
        if e.get("USE"):
            known = scope.names.get(e.get("USE"))
            return known.first if isinstance(known, Copy) else known
        if e.tag == "ProtoInstance":
            copy = self.instance(e, scope)
            if e.get("DEF"):
                scope.names.setdefault(e.get("DEF"), copy)
            return copy.first
        table = node_table().get(e.tag)
        if table is None:
            return None
        number = len(self.flat.nodes)
        named = scope.prefix + e.get("DEF") if e.get("DEF") else self.place(e, scope)
        record = {"id": number, "type": e.tag, "name": named, "line": e.sourceline or 0, "fields": {}, "kids": {}, "prefix": scope.prefix}
        self.flat.nodes.append(record)
        if e.get("DEF"):
            scope.names.setdefault(e.get("DEF"), number)
        known = {k: v for k, v in table["fields"].items() if k not in ("DEF", "USE", "IS", "class", "id", "style", "metadata")}
        for k, v in e.attrib.items():
            if k in known and known[k][0] not in ("SFNode", "MFNode"):
                record["fields"][k] = value_of(known[k][0], v)
        if e.tag in ("ComposedShader", "PackagedShader", "ShaderProgram"):
            access = {"inputOnly": "in", "outputOnly": "out", "inputOutput": "inout", "initializeOnly": "init"}
            record["own"] = {f.get("name"): [f.get("type"), access.get(f.get("accessType"), ""), None] for f in e.findall("field")}
            known = known | record["own"]
        if e.tag == "Script":
            known = self.script(e, record, known, scope)
        for child in e:
            if not isinstance(child.tag, str):
                continue
            if child.tag == "IS":
                self.connect(child, number, known, scope)
            elif child.tag != "field":
                made = self.node(child, scope, number)
                if made is not None:
                    record["kids"].setdefault(self.slot(e.tag, child, known, made), []).append(made)
        if e.tag == "Inline":
            self.inline(e, record, scope)
        return number

    @staticmethod
    def place(e, scope: Scope) -> str:
        up = e.getparent()
        while up is not None and not up.get("DEF"):
            up = up.getparent()
        return f"{scope.prefix}{e.tag}{' in ' + up.get('DEF') if up is not None else ''} (line {e.sourceline})"

    def slot(self, parent: str, child, known: dict, made: int) -> str:
        stated = child.get("containerField")
        if stated and stated in known:
            return stated
        usual = node_table().get(self.flat.nodes[made]["type"], {}).get("at", GRAPHICAL_CHILDREN)
        return usual if usual in known else stated or usual

    def script(self, e, record: dict, known: dict, scope: Scope) -> dict:
        fields = {}
        for f in e.findall("field"):
            kind, name = f.get("type") or "", f.get("name") or ""
            fields[name] = {"type": kind, "access": f.get("accessType") or "", "value": value_of(kind, f.get("value"))}
            if kind in ("SFNode", "MFNode"):
                kids = [k for k in (self.node(x, scope, None) for x in f) if k is not None]
                if f.find("ProtoInstance") is not None:
                    self.flat.unopened.append(f"prototype fields read by {record['name']}")
                record["kids"][name] = kids
                fields[name]["given"] = bool(kids)
        code = "".join(t for t in [e.text, *(c.tail for c in e)] if t).strip()
        if not code:
            for url in _strings(e.get("url")):
                if url.lstrip().startswith(("ecmascript:", "javascript:")):
                    code = url
                    break
                path = self.path(url, scope)
                if path:
                    code = "ecmascript:" + path.read_text(errors="replace")
                    break
            else:
                self.flat.unopened.append(f"script {record['name']}")
        record["script"] = {"fields": fields, "code": re.sub(r"^\s*(ecmascript|javascript|vrmlscript):", "", code)}
        access = {"inputOnly": "in", "outputOnly": "out", "inputOutput": "inout", "initializeOnly": "init"}
        return known | {n: [f["type"], access.get(f["access"], ""), None] for n, f in fields.items()}

    # other files ------------------------------------------------------------------------------------
    def path(self, url: str, scope: Scope) -> Path | None:
        if scope.folder is None or urlparse(url).scheme or url.startswith("/"):
            return None
        path = (scope.folder / url).resolve()
        return path if path.is_file() and path.stat().st_size < 20_000_000 else None

    def file(self, url: str, scope: Scope):
        path = self.path(url, scope)
        if path is None or path.suffix not in (".x3d", ".xml"):
            return None
        if path not in self.files:
            try:
                self.files[path] = Scene.load(path).root
            except etree.XMLSyntaxError:
                return None
        return self.files[path]

    def inline(self, e, record: dict, scope: Scope) -> None:
        name, inner = e.get("DEF"), None
        if e.get("load") == "false":
            wired = name and any(r.get("toNode") == name and bare(r.get("toField") or "") == "load" for r in self._own(e.getroottree().getroot(), "ROUTE"))
            if not wired and not any("load" in (s.text or "") for s in e.getroottree().getroot().iter("Script")):
                self.trouble("load is false, and nothing ever sets it, so the file stays shut", record["name"], "write load='true', or route an event to load")
        for url in _strings(e.get("url")):
            address = url.partition("#")[0]
            root = self.file(address, scope)
            if root is not None and self.depth < DEEPEST:
                inner = Scope((scope.folder / address).parent, record["name"] + "/")
                self.depth += 1
                for top in root.findall("Scene"):
                    record["kids"].setdefault("children", []).extend(self.scope(top, inner))
                self.depth -= 1
                break
        if inner is None:
            self.flat.unopened.append(f"Inline {record['name']}")
        if name:
            scope.inlines[name] = inner

    def bring_in(self, e, scope: Scope) -> None:
        source, wanted = e.get("inlineDEF") or "", e.get("importedDEF") or ""
        name = e.get("AS") or wanted
        if source not in scope.inlines:
            self.trouble(f"no Inline is called {source}", f"IMPORT {name}", "correct inlineDEF")
            return
        inner = scope.inlines[source]
        if inner is None:
            scope.names[name] = Copy(scope.prefix + name, "unopened file", unknown=True)
        elif wanted in inner.exports:
            scope.names[name] = inner.exports[wanted]
        else:
            offered = ", ".join(sorted(inner.exports)) or "nothing"
            self.trouble(f"the file behind {source} does not export {wanted}; it exports {offered}", f"IMPORT {name}", "import a name that is exported")
            scope.names[name] = Copy(scope.prefix + name, "missing import", unknown=True)

    # wires ------------------------------------------------------------------------------------------
    def ends(self, name: str, field_: str, scope: Scope, sending: bool, text: str) -> list[tuple[int, str]] | None:
        """The real nodes behind one end of a ROUTE. None: it leads into a file that was not opened."""
        place = scope.names.get(name)
        if place is None:
            self.trouble(f"it names {name}, and no node here has that name", text, "correct the DEF name")
            return []
        if isinstance(place, Copy):
            if place.unknown:
                return None
            key = next((k for k in (field_, bare(field_), f"set_{bare(field_)}", f"{bare(field_)}_changed") if k in place.types), None)
            if key is None:
                self.trouble(f"prototype {place.prototype} has no field {field_}", text, "correct the field name")
                return []
            doors = place.doors.get(key, [])
            if not doors:
                self.trouble(f"field {key} of prototype {place.prototype} is joined to nothing inside", text, "connect it inside the body with IS")
            return doors
        record = self.flat.nodes[place]
        known = dict(node_table()[record["type"]]["fields"]) | record.get("own", {})
        if "script" in record:
            access = {"inputOnly": "in", "outputOnly": "out", "inputOutput": "inout", "initializeOnly": "init"}
            known |= {n: [f["type"], access.get(f["access"], ""), None] for n, f in record["script"]["fields"].items()}
        key = next((k for k in (field_, bare(field_), f"set_{bare(field_)}", f"{bare(field_)}_changed") if k in known), None)
        fits = ("out", "inout") if sending else ("in", "inout")
        if key is None or known[key][1] not in fits:
            problem = "has no field" if key is None else ("does not send" if sending else "does not take events on")
            self.trouble(f"{record['type']} {record['name']} {problem} {field_}", text, "correct the field, or the name of the node")
            return []
        return [(place, key)]

    def route(self, e, scope: Scope) -> None:
        a, b, c, d = (e.get(k) or "" for k in ("fromNode", "fromField", "toNode", "toField"))
        text = f"{scope.prefix}{a}.{b} -> {c}.{d}"
        sources, targets = self.ends(a, b, scope, True, text), self.ends(c, d, scope, False, text)
        if sources is None or targets is None:
            self.flat.unopened.append(f"wire {text}")
            return
        for s in sources:
            for t in targets:
                here, there = self.kind_at(*s), self.kind_at(*t)
                if here != there and any(isinstance(scope.names.get(n), Copy) or "/" in self.flat.nodes[k]["name"] for n, k in ((a, s[0]), (c, t[0]))):
                    self.trouble(f"it sends {here} into {there}", text, "join fields of one type")
                    continue
                self.flat.routes.append({"from": s[0], "out": s[1], "to": t[0], "into": t[1], "text": text, "line": e.sourceline or 0})

    def kind_at(self, node: int, field_: str) -> str:
        record = self.flat.nodes[node]
        own = record.get("script", {}).get("fields", {}) | {k: {"type": v[0]} for k, v in record.get("own", {}).items()}
        return own[field_]["type"] if field_ in own else node_table()[record["type"]]["fields"][field_][0]

    def trouble(self, what: str, where: str, way_out: str = "", doubt: bool = False) -> None:
        found = Trouble(what, where, way_out, doubt)
        if found not in self.flat.troubles:
            self.flat.troubles.append(found)


def expand(scene: Scene) -> Flat:
    if not hasattr(scene, "_flat"):
        scene._flat = Expander(scene).run()
    return scene._flat
