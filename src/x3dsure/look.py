"""What a scene should look like, and which node every pixel belongs to.

The picture is plain on purpose: textured, matt shapes under directional lamps, in display values, exactly as the X3D
lighting equations read when no colour management is added. It is a yardstick for engines and a fast stand-in for them.
What it cannot draw it refuses, with ``CannotJudge``: it never draws an approximation in silence.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np

from . import native
from .core import CannotJudge
from .scene import Scene, numbers, rotation4, vector

FACES = {"IndexedTriangleSet", "TriangleSet", "IndexedFaceSet", "Box"}


def picture_file(scene: Scene, node) -> np.ndarray | None:
    try:
        import cv2
    except ImportError as why:
        raise CannotJudge("reading textures needs opencv (pip install x3dsure[pictures])") from why
    urls = [u.strip("'\", ") for u in (node.get("url") or "").replace('" "', '"\n"').splitlines()]
    for url in urls:
        if scene.folder is not None and "://" not in url and (path := (scene.folder / url).resolve()).is_file() and path.is_relative_to(scene.folder.resolve()):
            found = cv2.imread(str(path), cv2.IMREAD_COLOR)
            if found is not None:
                return found[:, :, ::-1].astype(np.float32) / 255
    raise CannotJudge(f"the texture {urls[0] if urls else ''} was not found beside the scene")


def sample(texture: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """Bilinear, repeating, with v running up as X3D has it."""
    h, w = texture.shape[:2]
    x, y = uv[:, 0] * w - 0.5, (1 - uv[:, 1]) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None].astype(np.float32), (y - y0)[:, None].astype(np.float32)
    a, b = texture[y0 % h, x0 % w], texture[y0 % h, (x0 + 1) % w]
    c, d = texture[(y0 + 1) % h, x0 % w], texture[(y0 + 1) % h, (x0 + 1) % w]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def flat(t: np.ndarray) -> np.ndarray:
    """Twice the area of plane triangles."""
    a, b = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]
    return np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])


def half(texture: np.ndarray) -> np.ndarray:
    h, w = texture.shape[0] // 2 * 2, texture.shape[1] // 2 * 2
    t = texture[:h, :w]
    return (t[::2, ::2] + t[1::2, ::2] + t[::2, 1::2] + t[1::2, 1::2]) / 4


@dataclass
class Part:
    name: str  # nearest DEF name
    points: np.ndarray  # world, corners of triangles
    normals: np.ndarray
    uv: np.ndarray | None
    colour: np.ndarray
    glow: np.ndarray
    texture: object
    turns: bool  # stands on the thing that turns
    solid: bool


class Look:
    def __init__(self, scene: Scene, turntable: str | None = "Turntable"):
        self.scene, self.turntable = scene, turntable if turntable in scene.names else None
        self.parts = list(self._parts())
        if not self.parts:
            raise CannotJudge("the scene draws nothing that this yardstick can draw")

    @cached_property
    def lamps(self) -> list[tuple[np.ndarray, np.ndarray]]:
        out = []
        for p in self.scene.placed():
            if p.node.tag in ("PointLight", "SpotLight", "EnvironmentLight") and p.node.get("on") != "false":
                raise CannotJudge(f"the yardstick knows directional lamps only, not {p.node.tag}")
            if p.node.tag == "DirectionalLight" and p.node.get("on") != "false":
                power = float(p.node.get("intensity") or 1) * vector(p.node, "color", "1 1 1")
                out.append((-p.turn(vector(p.node, "direction", "0 0 -1")), power))
        head = [n for n in self.scene.of("NavigationInfo")]
        if not head or head[0].get("headlight") != "false":
            out.append((None, np.ones(3)))
        return out

    def _parts(self):
        real = self.scene.real
        for p in self.scene.placed():
            if p.node.tag != "Shape":
                continue
            kids = [real(c) for c in p.node if isinstance(c.tag, str)]
            geometry = next((g for g in kids if g.tag in FACES), None)
            if geometry is None:
                if any(g.tag not in ("Appearance",) and not g.tag.startswith("Metadata") for g in kids):
                    raise CannotJudge(f"the yardstick cannot draw {[g.tag for g in kids if g.tag != 'Appearance']}")
                continue
            look = next((g for g in kids if g.tag == "Appearance"), None)
            inside = {real(c).tag: real(c) for c in look if isinstance(c.tag, str)} if look is not None else {}
            if odd := set(inside) - {"Material", "UnlitMaterial", "ImageTexture"} - {t for t in inside if t.startswith("Metadata")}:
                raise CannotJudge(f"the yardstick cannot draw {sorted(odd)}")
            matt, plain = inside.get("Material"), inside.get("UnlitMaterial")
            colour = vector(matt, "diffuseColor", "0.8 0.8 0.8") if matt is not None else np.zeros(3)
            glow = vector(plain, "emissiveColor", "1 1 1") if plain is not None else vector(matt, "emissiveColor", "0 0 0") if matt is not None else np.ones(3)
            points, normals, uv = self._corners(geometry)
            world = p.to_world(points)
            turn = np.linalg.inv(p.matrix[:3, :3]).T
            normals = normals @ turn.T
            normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
            if np.linalg.det(p.matrix[:3, :3]) < 0:  # a mirrored part shows its other side
                world, normals = world.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3), normals.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
                uv = None if uv is None else uv.reshape(-1, 3, 2)[:, ::-1].reshape(-1, 2)
            texture = inside.get("ImageTexture")
            yield Part(p.name or self.scene.label(p.node), world, normals, uv, colour, glow, texture,
                       any(a.get("DEF") == self.turntable for a in p.above) if self.turntable else False, (geometry.get("solid") or "true") != "false")

    def _corners(self, g):
        if g.tag == "Box":
            half_ = vector(g, "size", "2 2 2") / 2
            P, N, T = [], [], []
            for axis in range(3):
                for side in (1, -1):
                    n = np.eye(3)[axis] * side
                    u = np.eye(3)[(axis + 1) % 3]
                    v = np.cross(n, u)
                    q = [n - u - v, n + u - v, n + u + v, n - u + v]
                    t = [(0, 0), (1, 0), (1, 1), (0, 1)]
                    for i in (0, 1, 2, 0, 2, 3):
                        P.append(q[i] * half_), N.append(n), T.append(t[i])
            return np.array(P), np.array(N, float), np.array(T, float)
        kids = {self.scene.real(c).tag: self.scene.real(c) for c in g if isinstance(c.tag, str)}
        if "Coordinate" not in kids:
            raise CannotJudge(f"{self.scene.label(g)} has no Coordinate")
        xyz = numbers(kids["Coordinate"].get("point")).reshape(-1, 3)
        ti = ni = None
        if g.tag == "IndexedFaceSet":
            index = numbers(g.get("coordIndex")).astype(int)
            faces, at, own = [], 0, []
            for stop in [*np.where(index == -1)[0], len(index)]:
                f = list(range(at, stop))
                faces += [[f[0], f[i], f[i + 1]] for i in range(1, len(f) - 1)]
                at = stop + 1
            own = np.array(faces, int).reshape(-1)
            ix = index[own]
            other = lambda name: numbers(g.get(name)).astype(int)[own] if g.get(name) else ix  # noqa: E731
            ti, ni = other("texCoordIndex"), other("normalIndex")
        else:
            ix = numbers(g.get("index")).astype(int) if g.tag == "IndexedTriangleSet" else np.arange(len(xyz) // 3 * 3)
            ix = ix[: len(ix) // 3 * 3]
        if len(ix) == 0 or ix.max() >= len(xyz) or ix.min() < 0:
            raise CannotJudge(f"{self.scene.label(g)} points at corners that do not exist")
        ti, ni = ix if ti is None else ti, ix if ni is None else ni
        P = xyz[ix]
        if g.get("ccw") == "false":
            order = np.arange(len(ix)).reshape(-1, 3)[:, ::-1].reshape(-1)
            P, ix, ti, ni = P[order], ix[order], ti[order], ni[order]
        normal, texture = kids.get("Normal"), kids.get("TextureCoordinate")
        if normal is not None:
            N = numbers(normal.get("vector")).reshape(-1, 3)[ni]
        else:
            T = P.reshape(-1, 3, 3)
            N = np.repeat(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), 3, 0)
        return P, N, None if texture is None else numbers(texture.get("point")).reshape(-1, 2)[ti]

    def _posed(self, turn: float):
        R = rotation4([0, 1, 0, turn])[:3, :3]
        return [(p.points @ R.T, p.normals @ R.T) if p.turns else (p.points, p.normals) for p in self.parts]

    @cached_property
    def _textures(self):
        out = {}
        for p in self.parts:
            if p.texture is not None and id(p.texture) not in out:
                levels = [picture_file(self.scene, p.texture)]
                while min(levels[-1].shape[:2]) > 8:
                    levels.append(half(levels[-1]))
                out[id(p.texture)] = levels
        return out

    def draw(self, view, picture: bool = True):
        """(colour or None, node number per pixel or -1, names). ``view`` has K, pose, size and turn."""
        posed = self._posed(view.turn)
        P = np.concatenate([q for q, _ in posed])
        owner = np.concatenate([np.full(len(q) // 3, i) for i, (q, _) in enumerate(posed)])
        face, _, w = native.raster(P, np.arange(len(P)).reshape(-1, 3), view.K, view.pose, view.size, view.size, all(p.solid for p in self.parts))
        names = [p.name for p in self.parts]
        node = np.where(face >= 0, owner[np.maximum(face, 0)], -1)
        if not picture:
            return None, node, names
        out = np.zeros((view.size, view.size, 3), np.float32)
        b = np.stack([1 - w[..., 0] - w[..., 1], w[..., 0], w[..., 1]], -1)
        first = np.cumsum([0] + [len(q) // 3 for q, _ in posed])
        for i, (p, (_, N)) in enumerate(zip(self.parts, posed)):
            here = node == i
            if not here.any():
                continue
            f, c = face[here] - first[i], b[here][..., None]
            n = (N.reshape(-1, 3, 3)[f] * c).sum(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            light = np.zeros((len(f), 3))
            for direction, power in self.lamps:
                to = -view.pose[2, :3] if direction is None else direction
                light += np.clip(n @ to, 0, None)[:, None] * power
            tint = np.ones(3)
            if p.texture is not None:
                if p.uv is None:
                    raise CannotJudge(f"{p.name} has a texture but no texture coordinates")
                levels = self._textures[id(p.texture)]
                uv = p.uv.reshape(-1, 3, 2)[f]
                area = flat(uv) * levels[0].shape[0] * levels[0].shape[1]
                T = P.reshape(-1, 3, 3)[first[i] + f] @ view.pose[:3, :3].T + view.pose[:3, 3]
                xy = T[..., :2] / T[..., 2:] * [view.K[0, 0], view.K[1, 1]]
                size = flat(xy)
                lod = np.clip(0.5 * np.log2(np.maximum(area, 1e-9) / np.maximum(size, 1e-9)), 0, len(levels) - 1.001)
                low = np.floor(lod).astype(int)
                at = (uv * c).sum(1)
                tint = np.zeros((len(f), 3), np.float32)
                for level in np.unique(low):
                    k = low == level
                    t = (lod[k] - level)[:, None]
                    tint[k] = sample(levels[level], at[k]) * (1 - t) + sample(levels[level + 1], at[k]) * t
            out[here] = np.clip(tint * (p.colour * light + p.glow), 0, 1)
        return out, node, names
