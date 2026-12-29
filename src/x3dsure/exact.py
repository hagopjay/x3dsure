"""Geometry whose decisions are never rounded.

Lengths may be rounded, decisions may not. The predicates here first try ordinary floating point
with an error bound (Shewchuk's stage-A filter) and use rational arithmetic only when the sign is
too close to call.
"""

from __future__ import annotations

import itertools
from collections import Counter, defaultdict
from collections.abc import Sequence
from fractions import Fraction

from .core import Finding, Strength, Verdict

EPS = 2.0**-53
CCW_BOUND = (3.0 + 16.0 * EPS) * EPS
O3D_BOUND = (7.0 + 56.0 * EPS) * EPS


def _sign(x) -> int:
    return (x > 0) - (x < 0)


def orient2d(a, b, c) -> int:
    """+1 if c is left of the line a to b, -1 if right, 0 if exactly on it."""
    left = (a[0] - c[0]) * (b[1] - c[1])
    right = (a[1] - c[1]) * (b[0] - c[0])
    det = left - right
    if abs(det) > CCW_BOUND * (abs(left) + abs(right)):
        return _sign(det)
    ax, ay, bx, by, cx, cy = (Fraction(float(v)) for v in (*a, *b, *c))
    return _sign((ax - cx) * (by - cy) - (ay - cy) * (bx - cx))


def orient3d(a, b, c, d) -> int:
    """+1 if d lies below the plane a, b, c (seen counter-clockwise from above), -1 above, 0 on it."""
    adx, ady, adz = (a[i] - d[i] for i in range(3))
    bdx, bdy, bdz = (b[i] - d[i] for i in range(3))
    cdx, cdy, cdz = (c[i] - d[i] for i in range(3))
    m1, m2, m3 = bdx * cdy, cdx * bdy, cdx * ady
    m4, m5, m6 = adx * cdy, adx * bdy, bdx * ady
    det = adz * (m1 - m2) + bdz * (m3 - m4) + cdz * (m5 - m6)
    size = (abs(m1) + abs(m2)) * abs(adz) + (abs(m3) + abs(m4)) * abs(bdz) + (abs(m5) + abs(m6)) * abs(cdz)
    if abs(det) > O3D_BOUND * size:
        return _sign(det)
    p = [[Fraction(float(v)) for v in q] for q in (a, b, c, d)]
    u, v, w = ([p[i][k] - p[3][k] for k in range(3)] for i in range(3))
    exact = (
        u[2] * (v[0] * w[1] - w[0] * v[1])
        + v[2] * (w[0] * u[1] - u[0] * w[1])
        + w[2] * (u[0] * v[1] - v[0] * u[1])
    )
    return _sign(exact)


def _segment_meets_triangle(p, q, a, b, c) -> bool:
    """The segment meets the closed triangle, edges and corners included.

    False if the whole segment lies in the triangle's plane: then the triangle's own edges are
    tested against the other triangle, and that finds the contact.
    """
    sp, sq = orient3d(a, b, c, p), orient3d(a, b, c, q)
    if sp * sq > 0 or sp == sq == 0:
        return False
    s = [orient3d(p, q, a, b), orient3d(p, q, b, c), orient3d(p, q, c, a)]
    return all(x >= 0 for x in s) or all(x <= 0 for x in s)


def _overlap_in_plane(s, t) -> bool:
    """Two triangles in one plane share some area."""
    for drop in (2, 1, 0):
        keep = [k for k in range(3) if k != drop]
        flat = [[(p[keep[0]], p[keep[1]]) for p in tri] for tri in (s, t)]
        way = [orient2d(*tri) for tri in flat]
        if all(way):
            break
    else:
        return False  # one of them has no area
    a, b = (tri if w > 0 else tri[::-1] for tri, w in zip(flat, way, strict=True))
    return not any(
        all(orient2d(u[k], u[(k + 1) % 3], p) <= 0 for p in v) for u, v in ((a, b), (b, a)) for k in range(3)
    )


def _triangles_clash(m, n, points) -> bool:
    """They meet anywhere other than at the corners and edges that they share."""
    s, t = [points[i] for i in m], [points[i] for i in n]
    shared = set(m) & set(n)
    if all(orient3d(*s, p) == 0 for p in t):
        return _overlap_in_plane(s, t)
    if len(shared) >= 2:
        return False
    for u, v in ((m, n), (n, m)):
        other = [points[i] for i in v]
        for k in range(3):
            i, j = u[k], u[(k + 1) % 3]
            if not {i, j} & shared and _segment_meets_triangle(points[i], points[j], *other):
                return True
    return False


def triangulate(faces: Sequence[Sequence[int]]) -> list[tuple[int, int, int]]:
    """Fans. Right for convex faces, which is what X3D assumes when convex="true"."""
    return [(f[0], f[i], f[i + 1]) for f in faces for i in range(1, len(f) - 1)]


def self_crossings(points, faces, limit: int = 20) -> list[tuple[int, int]]:
    """Pairs of triangles that pass through, touch or lie on each other where they should not.

    Candidates come from a grid of boxes, decisions from exact signs. Corners and edges that two
    triangles share do not count.
    """
    points = [tuple(map(float, p)) for p in points]
    tris = triangulate(faces)
    if not tris:
        return []
    boxes = [
        ([min(points[i][k] for i in t) for k in range(3)], [max(points[i][k] for i in t) for k in range(3)])
        for t in tris
    ]
    cell = max(1e-12, sorted(max(hi[k] - lo[k] for k in range(3)) for lo, hi in boxes)[len(boxes) // 2] * 2)
    grid, large = defaultdict(list), []
    for n, (lo, hi) in enumerate(boxes):
        spans = [range(int(lo[k] // cell), int(hi[k] // cell) + 1) for k in range(3)]
        if len(spans[0]) * len(spans[1]) * len(spans[2]) > 100_000:
            large.append(n)  # it would fill the grid, so compare it with everything
            continue
        for place in itertools.product(*spans):
            grid[place].append(n)

    pairs = itertools.chain(
        (pair for members in grid.values() for pair in itertools.combinations(members, 2)),
        ((min(m, n), max(m, n)) for m in large for n in range(len(tris)) if m != n),
    )
    found, seen = [], set()
    for m, n in pairs:
        if (m, n) in seen:
            continue
        seen.add((m, n))
        (la, ha), (lb, hb) = boxes[m], boxes[n]
        if any(la[k] > hb[k] or lb[k] > ha[k] for k in range(3)):
            continue
        if _triangles_clash(tris[m], tris[n], points):
            found.append((m, n))
            if len(found) >= limit:
                break
    return found


def edge_faults(faces: Sequence[Sequence[int]]) -> tuple[list, list, list]:
    """(open, turned, crowded) edges.

    open: used by one face. turned: two neighbours disagree about which side is out.
    crowded: used by three faces or more.
    """
    directed = Counter((a, b) for f in faces for a, b in zip(f, [*f[1:], f[0]], strict=True))
    open_, turned, crowded = [], [], []
    for a, b in {tuple(sorted(e)) for e in directed}:
        ab, ba = directed[a, b], directed[b, a]
        if ab + ba == 1:
            open_.append((a, b))
        elif ab + ba > 2:
            crowded.append((a, b))
        elif ab != ba:
            turned.append((a, b))
    return open_, turned, crowded


def euler(faces: Sequence[Sequence[int]]) -> tuple[int, int, int, int]:
    """V, E, F and the number of connected pieces."""
    parent: dict[int, int] = {}

    def root(i: int) -> int:
        parent.setdefault(i, i)
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    edges = set()
    for f in faces:
        for a, b in zip(f, [*f[1:], f[0]], strict=True):
            edges.add((min(a, b), max(a, b)))
            parent[root(a)] = root(b)
    return len(parent), len(edges), len(faces), len({root(i) for i in list(parent)})


def volume6(points, faces) -> Fraction:
    """Six times the enclosed volume, exactly. Negative means inside out."""
    p = [[Fraction(str(v)) if isinstance(v, str) else Fraction(float(v)) for v in q] for q in points]
    total = Fraction(0)
    for a, b, c in triangulate(faces):
        u, v, w = p[a], p[b], p[c]
        total += (
            u[0] * (v[1] * w[2] - v[2] * w[1])
            + u[1] * (v[2] * w[0] - v[0] * w[2])
            + u[2] * (v[0] * w[1] - v[1] * w[0])
        )
    return total


def solid(points, faces, handles: int | None = None, crossings: bool = False) -> Verdict:
    """Is this mesh the skin of a solid? Proved, for the coordinates as they are written."""
    out: list[Finding] = []
    n = len(points)
    stray = [i for f in faces for i in f if not 0 <= i < n]
    if stray:
        return Verdict.of([Finding(f"{len(stray)} indices point outside the {n} points")], Strength.PROVED)
    open_, turned, crowded = edge_faults(faces)

    def place(edge):
        mid = [(float(points[edge[0]][k]) + float(points[edge[1]][k])) / 2 for k in range(3)]
        return "({:.4g}, {:.4g}, {:.4g})".format(*mid)

    if open_:
        out.append(
            Finding(
                f"{len(open_)} open edges", place(open_[0]), way_out="add the missing face", amount=len(open_)
            )
        )
    if turned:
        out.append(
            Finding(
                f"{len(turned)} edges where neighbours disagree about the outside",
                place(turned[0]),
                way_out="reverse one face",
                amount=len(turned),
            )
        )
    if crowded:
        out.append(
            Finding(
                f"{len(crowded)} edges shared by three faces or more", place(crowded[0]), amount=len(crowded)
            )
        )
    v, e, f, pieces = euler(faces)
    chi = v - e + f
    facts = {"V": v, "E": e, "F": f, "pieces": pieces, "euler": chi}
    if not out:
        volume = volume6(points, faces) / 6
        facts["volume"] = float(volume)
        facts["handles"] = pieces - chi // 2
        if volume <= 0:
            out.append(Finding("the skin is inside out, or encloses nothing", way_out="reverse every face"))
        if crossings and (hits := self_crossings(points, faces)):
            out.append(Finding(f"the skin passes through itself {len(hits)} times", f"triangles {hits[0]}"))
    if handles is not None and chi != 2 * pieces - 2 * handles:
        out.append(
            Finding(
                f"V-E+F is {chi}, but {handles} handles in {pieces} pieces need {2 * pieces - 2 * handles}"
            )
        )
    return Verdict.of(out, Strength.PROVED, **facts)
