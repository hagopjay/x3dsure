"""Reading X3D: a thin, safe layer over lxml that knows DEF, USE, ROUTE and where things stand."""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterator
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
from lxml import etree

SENSORS = {
    "TimeSensor",
    "TouchSensor",
    "PlaneSensor",
    "CylinderSensor",
    "SphereSensor",
    "ProximitySensor",
    "VisibilitySensor",
    "KeySensor",
    "StringSensor",
    "LoadSensor",
    "Collision",
    "GeoTouchSensor",
    "GeoProximitySensor",
    "TransformSensor",
    "PointSensor",
    "LineSensor",
}
MATERIALS = {"Material", "PhysicalMaterial", "UnlitMaterial", "TwoSidedMaterial"}
# Nodes that hold shapes without drawing them.
NOT_DRAWN = {
    "ProtoDeclare",
    "ExternProtoDeclare",
    "RigidBodyCollection",
    "RigidBody",
    "CollisionCollection",
    "CollisionSensor",
    "CollisionSpace",
    "CollidableShape",
    "CollidableOffset",
}
PLACING = {"Transform", "HAnimHumanoid", "HAnimJoint", "HAnimSite"}


def numbers(text: str | None) -> np.ndarray:
    return np.array((text or "").replace(",", " ").split(), float)


def vector(node, field: str, default: str) -> np.ndarray:
    return numbers(node.get(field) or default)


def rotation4(axis_angle) -> np.ndarray:
    x, y, z, angle = axis_angle
    n = math.sqrt(x * x + y * y + z * z)
    out = np.eye(4)
    if n == 0 or angle == 0:
        return out
    x, y, z = x / n, y / n, z / n
    c, s, k = math.cos(angle), math.sin(angle), 1 - math.cos(angle)
    out[:3, :3] = [
        [c + x * x * k, x * y * k - z * s, x * z * k + y * s],
        [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
        [z * x * k - y * s, z * y * k + x * s, c + z * z * k],
    ]
    return out


def shift(v) -> np.ndarray:
    out = np.eye(4)
    out[:3, 3] = v
    return out


def transform_matrix(node) -> np.ndarray:
    """T x C x R x SR x S x -SR x -C, as clause 10.4.4 defines it."""
    centre = vector(node, "center", "0 0 0")
    turn = rotation4(vector(node, "rotation", "0 0 1 0"))
    lean = rotation4(vector(node, "scaleOrientation", "0 0 1 0"))
    size = np.diag([*vector(node, "scale", "1 1 1"), 1.0])
    return (
        shift(vector(node, "translation", "0 0 0"))
        @ shift(centre)
        @ turn
        @ lean
        @ size
        @ lean.T
        @ shift(-centre)
    )


@dataclass(frozen=True)
class Route:
    source: str
    out: str
    target: str
    into: str

    def __str__(self) -> str:
        return f"{self.source}.{self.out} -> {self.target}.{self.into}"


@dataclass(frozen=True)
class Placed:
    """A node, the matrix that takes its parent's numbers to the world, and the nodes above it."""

    node: object
    matrix: np.ndarray
    name: str
    above: tuple

    def to_world(self, points) -> np.ndarray:
        return np.atleast_2d(points) @ self.matrix[:3, :3].T + self.matrix[:3, 3]

    def turn(self, direction) -> np.ndarray:
        d = self.matrix[:3, :3] @ np.asarray(direction, float)
        return d / (np.linalg.norm(d) or 1.0)


@dataclass
class Solid:
    """One placed shape: its corners in world space, and its faces when it is a mesh."""

    name: str
    geometry: str
    points: np.ndarray
    node: object
    above: tuple = ()

    @cached_property
    def low(self):
        return self.points.min(0)

    @cached_property
    def high(self):
        return self.points.max(0)


class Scene:
    """An X3D document. Accepts the XML encoding."""

    def __init__(self, text: str | bytes, folder: Path | None = None):
        self.text = text.encode() if isinstance(text, str) else text
        self.folder = folder
        self._placed: dict[bool, list[Placed]] = {}
        self._solids: dict[bool, list[Solid]] = {}
        parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True, load_dtd=False)
        self.root = etree.fromstring(self.text, parser)

    @classmethod
    def load(cls, path: str | Path) -> Scene:
        path = Path(path)
        return cls(path.read_bytes(), path.parent)

    @cached_property
    def nodes(self) -> list:
        return [e for e in self.root.iter() if isinstance(e.tag, str)]

    @cached_property
    def names(self) -> dict[str, object]:
        out: dict = {}
        for e in self.nodes:
            if e.get("DEF"):
                out.setdefault(e.get("DEF"), e)
        return out

    @cached_property
    def routes(self) -> list[Route]:
        return [
            Route(*(e.get(k) or "" for k in ("fromNode", "fromField", "toNode", "toField")))
            for e in self.nodes
            if e.tag == "ROUTE"
        ]

    def real(self, node):
        """The node itself, or the one its USE points to."""
        name = node.get("USE")
        return self.names.get(name, node) if name else node

    def of(self, *tags: str) -> list:
        return [e for e in self.nodes if e.tag in tags]

    @staticmethod
    def label(node) -> str:
        """The node, by its nearest name: "Box in Table"."""
        if node.get("DEF"):
            return f"{node.tag} {node.get('DEF')}"
        up = node.getparent()
        while up is not None and not up.get("DEF"):
            up = up.getparent()
        place = f" in {up.get('DEF')}" if up is not None else ""
        return f"{node.tag}{place} (line {node.sourceline})"

    def placed(self, static_only: bool = False) -> list[Placed]:
        """Every drawn or acting node with its world matrix, at the pose the file states.

        Of a Switch only the chosen child is visited, and of an LOD only the first. Prototypes,
        inlines and scripts are not expanded.
        """
        if static_only not in self._placed:
            self._placed[static_only] = list(self._walk(static_only))
        return self._placed[static_only]

    def _walk(self, static_only: bool) -> Iterator[Placed]:
        moving = {r.target for r in self.routes}

        def walk(node, matrix, name, above):
            if len(above) > 60 or not isinstance(node.tag, str) or node.tag in NOT_DRAWN:
                return
            node = self.real(node)
            name = node.get("DEF") or name
            if static_only and node.get("DEF") in moving:
                return
            yield Placed(node, matrix, name, above)
            if node.tag == "Shape":
                return
            if node.tag in PLACING:
                matrix = matrix @ transform_matrix(node)
            children = [c for c in node if isinstance(c.tag, str) and not c.tag.startswith("Metadata")]
            if node.tag == "Switch":
                which = int(node.get("whichChoice") or -1)
                children = [children[which]] if 0 <= which < len(children) else []
            elif node.tag == "LOD":
                children = children[:1]
            elif node.tag == "Collision":
                children = [c for c in children if c.get("containerField") != "proxy"]
            for child in children:
                yield from walk(child, matrix, name, (*above, node))

        for scene in self.root.findall("Scene"):
            for top in scene:
                yield from walk(top, np.eye(4), "", ())

    def solids(self, static_only: bool = False) -> list[Solid]:
        """Shapes at the pose the file states."""
        if static_only not in self._solids:
            self._solids[static_only] = list(self._build(static_only))
        return self._solids[static_only]

    def _build(self, static_only: bool) -> Iterator[Solid]:
        for p in self.placed(static_only):
            if p.node.tag != "Shape":
                continue
            for g in map(self.real, (c for c in p.node if isinstance(c.tag, str))):
                points = self.corners(g)
                if points is not None and len(points):
                    yield Solid(p.name or self.label(p.node), g.tag, p.to_world(points), g, p.above)

    def corners(self, g) -> np.ndarray | None:
        if g.tag == "Box":
            half = vector(g, "size", "2 2 2") / 2
            return np.array(list(itertools.product(*[(-h, h) for h in half])))
        if g.tag == "Sphere":
            r = float(g.get("radius") or 1)
            return np.array(list(itertools.product((-r, r), repeat=3)))
        if g.tag in ("Cylinder", "Cone"):
            r = float(g.get("radius") or g.get("bottomRadius") or 1)
            h = float(g.get("height") or 2) / 2
            ring = [(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 17)[:-1]]
            return np.array([(x, y, z) for x, z in ring for y in (-h, h)])
        mesh = self.mesh(g)
        return np.array([[float(v) for v in p] for p in mesh[0]]) if mesh and mesh[0] else None

    def mesh(self, g) -> tuple[list[tuple[str, str, str]], list[list[int]]] | None:
        """(points as written, faces) of a face set, with equal points joined. None if it is not one."""
        coordinate = next(
            (
                self.real(c)
                for c in g
                if isinstance(c.tag, str) and self.real(c).tag in ("Coordinate", "CoordinateDouble")
            ),
            None,
        )
        if coordinate is None:
            return None
        flat = (coordinate.get("point") or "").replace(",", " ").split()
        points = [tuple(flat[i : i + 3]) for i in range(0, len(flat) - 2, 3)]
        faces: list[list[int]] = []
        if g.tag == "IndexedFaceSet":
            face: list[int] = []
            for i in map(int, (g.get("coordIndex") or "").replace(",", " ").split()):
                if i == -1:
                    faces.append(face)
                    face = []
                else:
                    face.append(i)
            if face:
                faces.append(face)
        elif g.tag == "IndexedTriangleSet":
            index = [int(v) for v in (g.get("index") or "").replace(",", " ").split()]
            faces = [index[i : i + 3] for i in range(0, len(index) - 2, 3)]
        elif g.tag == "TriangleSet":
            faces = [[i, i + 1, i + 2] for i in range(0, len(points) - 2, 3)]
        else:
            return points, []
        if (g.get("ccw") or "true") == "false":
            faces = [f[::-1] for f in faces]
        first: dict = {}
        joined = [first.setdefault(tuple(map(float, p)), i) for i, p in enumerate(points)]
        faces = [[joined[i] if 0 <= i < len(joined) else i for i in f] for f in faces if f]
        return points, faces
