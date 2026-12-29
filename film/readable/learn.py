"""The flywheel, measured. Rules are written after reading misses in the LEARN half only, then scored on the held-out half and on harmless edits."""

import json, random, re, numpy as np, itertools, collections, sys
from lxml import etree
import witness as w, room, mutate

load = lambda r, d: (
    open(f"{d}/{r['id']}.x3d", encoding="utf8").read().replace("<?xml version='1.0' encoding='UTF-8'?>", "")
)
E = lambda r: [e for e in r.iter() if isinstance(e.tag, str)]


def wires(r):
    "everything that computes must be fed, and must feed something"
    R_ = w.routes(r)
    out = []
    for e in E(r):
        d = e.get("DEF")
        if e.tag.endswith("Interpolator") or e.tag == "BooleanToggle":
            if not any(c == d for a, b, c, f in R_) or not any(a == d for a, b, c, f in R_):
                out.append(f"{d} is not wired through")
        if e.tag in ("TimeSensor", "TouchSensor") and not any(a == d for a, b, c, f in R_):
            out.append(f"{d} drives nothing")
        if e.tag == "Script" and any(
            not any(c == d and f in (q.get("name"),) for a, b, c, f in R_)
            for q in e.iter("field")
            if q.get("accessType") == "inputOnly"
        ):
            out.append(f"{d} has an input nobody feeds")
    return out


def alive(r):
    "safe is not enough: from every reachable state the job can start again"
    ru = w.compile_rules(w.getrules(r))
    wi = w.wired(r)
    par, e, bad, dep = w.check(ru, wi)
    back = collections.defaultdict(set)
    for s in par:
        for ev in w.moments(s[0], s[1], 1):
            t = s[2:]
            if wi[ev[0]]:
                t = w.fire(ru, t, ev[0])
            n = (
                1 if ev[0] == "open" else 0 if ev[0] == "close" else s[0],
                s[1] + (ev[0] == "enter") - (ev[0] == "leave"),
            ) + t
            back[n].add(s)
    good = {s for s in par if s[3] == 1}
    q = list(good)
    while q:
        for p in back[q.pop()]:
            if p not in good and p in par:
                good.add(p)
                q.append(p)
    return (
        [f"{len(par) - len(good)} of {len(par)} states can never run again"] if len(good) < len(par) else []
    )


def said(r):
    "say it: colour, metal, roughness, size and place are written down, never left to a default"
    need = dict(
        PhysicalMaterial=["baseColor"],
        Box=["size"],
        Transform=["translation"],
        Cylinder=["radius", "height"],
        Sphere=["radius"],
    )
    o = []
    for e in E(r):
        for k in need.get(e.tag, []):
            if e.get(k) is None:
                o.append(f"{mutate.label(e)}: {k} not stated")
        if e.tag == "Shape" and (
            len([c for c in e if c.tag != "Appearance" and not c.tag.startswith("Metadata")]) != 1
            or e.find("Appearance") is None
            or e.find("Appearance").find("PhysicalMaterial") is None
        ):
            o.append(f"{mutate.label(e)}: no geometry or no material")
    return o


def closed(r):
    "every solid is closed, not only the one we thought of"
    o = []
    for f in r.iter("IndexedFaceSet"):
        c = collections.Counter()
        q = []
        for i in f.get("coordIndex", "").split():
            if i == "-1":
                for a in zip(q, q[1:] + q[:1]):
                    c[a] += 1
                q = []
            else:
                q.append(i)
        n = sum(1 for (a, b), k in c.items() if k != 1 or c.get((b, a), 0) != 1)
        if n or not c:
            o.append(f"{mutate.label(f)}: {n} open edges")
    return o


def solids(r):
    """axis boxes of every solid in the room frame, at the pose the file states"""
    out = []

    def go(e, M, nm):
        if e.tag == "Transform":
            nm = e.get("DEF") or nm
            t = w.F(e.get("translation", "0 0 0"))
            q = w.F(e.get("rotation", "0 0 1 0"))
            A = np.eye(4)
            A[:3, :3] = w.rv(q)
            A[:3, 3] = t
            M = M @ A
        if e.tag == "Shape":
            g = [c for c in e if c.tag != "Appearance"]
            if g:
                g = g[0]
                if g.tag == "Box":
                    s = w.F(g.get("size", "2 2 2")) / 2
                    P = np.array(list(itertools.product(*[(-a, a) for a in s])))
                elif g.tag == "Cylinder":
                    a, h = float(g.get("radius", 1)), float(g.get("height", 2)) / 2
                    P = np.array(
                        [
                            [a * np.cos(t), y, a * np.sin(t)]
                            for t in np.linspace(0, 2 * np.pi, 17)[:-1]
                            for y in (-h, h)
                        ]
                    )
                elif g.tag == "Sphere":
                    a = float(g.get("radius", 1))
                    P = np.array(list(itertools.product(*[(-a, a)] * 3)))
                else:
                    P = w.F(g.find("Coordinate").get("point")).reshape(-1, 3)
                P = P @ M[:3, :3].T + M[:3, 3]
                out.append((nm, g.tag, P.min(0), P.max(0), P))
        for c in e:
            if isinstance(c.tag, str):
                go(c, M, nm)

    for c in r.find("Scene"):
        if isinstance(c.tag, str):
            go(c, np.eye(4), "")
    return out


def standing(r):
    "nothing floats: every solid reaches the floor or a wall through things it touches (3 mm)"
    S = solids(r)
    n = len(S)
    lo = np.array([s[2] for s in S])
    hi = np.array([s[3] for s in S])
    T = np.all((lo[:, None] <= hi[None] + 0.003) & (hi[:, None] >= lo[None] - 0.003), 2)
    root = [i for i, s in enumerate(S) if s[0] == "Floor"]
    seen = set(root)
    q = root[:]
    while q:
        for j in np.nonzero(T[q.pop()])[0]:
            if j not in seen:
                seen.add(int(j))
                q.append(int(j))
    return [f"{n - len(seen)} solids touch nothing that stands"] if len(seen) < n or not root else []


def alike(r):
    "things that come in sets stay a set: one odd size among siblings of the same kind is reported"
    o = []
    for e in E(r):
        for tag, k in (("Box", "size"), ("Cylinder", "height")):
            c = [
                g.get(k)
                for t in e
                if t.tag == "Transform"
                for s in t
                if s.tag == "Shape"
                for g in s
                if g.tag == tag
            ]
            n = collections.Counter(c)
            if len(c) >= 4 and len(n) == 2 and min(n.values()) == 1:
                o.append(f"{mutate.label(e)}: one of {len(c)} {tag}s differs")
        if e.tag == "Transform":
            ps = [
                tuple(w.F(t.get("translation", "0 0 0")))
                for t in e
                if t.tag == "Transform" and t.find("Shape") is not None
            ]
            if len(ps) == 4 and len(ps[0]) == 3:
                m = np.mean(ps, 0)
                a = np.array(ps) - m
                if any(min(np.linalg.norm(-x - y) for y in a) > 1e-6 for x in a):
                    o.append(f"{mutate.label(e)}: four of a kind no longer in balance")
    return o


def upright(r):
    "a building's planes are square and its solids do not share space"
    o = []
    for e in r.iter("Transform"):
        if e.get("DEF", "").startswith(("Wall", "Floor")):
            b = next(e.iter("Box"), None)
            if (
                b is None
                or min(w.F(b.get("size", "2 2 2"))) > 0.2
                or min(w.F(b.get("size", "2 2 2"))) not in w.F(b.get("size", "2 2 2"))
            ):
                o.append("shell")
    S = [s for s in solids(r) if s[1] == "Box"]
    roomlo, roomhi = np.array([-6.6, -0.2, -5.1]), np.array([6.6, 4.6, 5.1])
    for s in S:
        if np.any(s[2] < roomlo) or np.any(s[3] > roomhi):
            o.append(f"{s[0]} leaves the room")
    return o


def loops(r):
    "a loop ends where it began, and every pose is written about one steady axis"
    o = []
    for e in r.iter("OrientationInterpolator"):
        v = w.F(e.get("keyValue", ""))
        if len(v) % 4:
            o.append("broken")
            continue
        v = v.reshape(-1, 4)
        if len(v) and (np.abs(v[0] - v[-1]).max() > 1e-6 or np.abs(v[:, :3] - v[0, :3]).max() > 1e-6):
            o.append(f"{e.get('DEF')} jumps at the end of its loop")
    return o


RULES = [wires, alive, said, closed, standing, alike, upright, loops]


def fires(rule, x):
    try:
        return bool(rule(w.parse(x)))
    except Exception:
        return True


# harmless edits: things a person might really do that are not wrong
def decoys():
    X = room.room()
    out = [("clean", X)]
    g = random.Random(3)

    def ed(n, f):
        r = w.parse(X)
        f(r)
        out.append((n, etree.tostring(r, encoding="unicode")))

    def recol(r):
        [
            e.set("baseColor", "%.2f %.2f %.2f" % (g.random(), g.random(), g.random()))
            for e in r.iter("PhysicalMaterial")
        ]

    for i in range(4):
        ed(f"new colours {i}", recol)

    def slide(n, d):
        def f(r):
            e = w.D(r, n)
            t = w.F(e.get("translation")) + d
            e.set("translation", " ".join("%g" % v for v in t))

        return f

    for n, d in (("BenchPick", (0.1, 0, 0.1)), ("BenchPlace", (0, 0, -0.1)), ("FloorMat", (0.05, 0, 0))):
        ed(f"{n} moved", slide(n, np.array(d)))
    for c in (5, 7, 8, 12):
        ed(f"clock {c} s", lambda r: w.D(r, "Clock").set("cycleInterval", str(c)))

    def light(r):
        [
            e.set("intensity", "%.2f" % (1 + g.random()))
            for e in list(r.iter("PointLight")) + list(r.iter("DirectionalLight"))
        ]

    for i in range(3):
        ed(f"light {i}", light)

    def stool(r):
        s = etree.SubElement(r.find("Scene"), "Transform", DEF="Stool", translation="-4 0.25 2")
        q = etree.fromstring(
            '<Shape><Appearance><PhysicalMaterial baseColor="0.4 0.2 0.1"/></Appearance><Box size="0.4 0.5 0.4"/></Shape>'
        )
        s.append(q)
        sc = r.find("Scene")
        sc.remove(s)
        sc.insert(8, s)

    ed("a stool", stool)

    def view(r):
        [e.set("fieldOfView", "%.2f" % g.uniform(0.6, 1.1)) for e in r.iter("Viewpoint")]

    for i in range(3):
        ed(f"lens {i}", view)

    def ren(a, b):
        return lambda r: [e.set(k, b) for e in E(r) for k in ("DEF", "fromNode", "toNode") if e.get(k) == a]

    for a, b in (
        ("BeaconPath", "LampPath"),
        ("Crate", "Load"),
        ("Plinth", "Stand"),
        ("DoorToggle", "DoorMemory"),
    ):
        ed(f"{a} renamed", ren(a, b))

    def tall(n):
        return lambda r: [
            c.set("height", "%g" % (float(c.get("height")) * 1.0)) for c in w.D(r, n).iter("Cylinder")
        ]

    ed("same again", tall("Mast"))

    def rough(r):
        [e.set("roughness", "%.2f" % g.uniform(0.2, 0.8)) for e in r.iter("PhysicalMaterial")]

    for i in range(3):
        ed(f"finish {i}", rough)
    return out


if __name__ == "__main__":
    import multiprocessing as mp

    A, B = [json.load(open(f"out/mut{q}-matrix.json")) for q in "AB"]
    base = lambda r: not all(r["v"].values())

    def one(t):
        return [fires(f, load(t[0], t[1])) for f in RULES]

    with mp.get_context("fork").Pool(4) as p:
        fa, fb = p.map(one, [(r, "out/mutA") for r in A]), p.map(one, [(r, "out/mutB") for r in B])
    dec = decoys()
    dfl = [[fires(f, x) for f in RULES] for _, x in dec]
    dbase = [[k for k, v in w.run(x).items() if not v[0]] for _, x in dec]
    print(
        "decoys",
        len(dec),
        "seven raise",
        [(n, b) for (n, _), b in zip(dec, dbase) if b],
        "rules raise",
        [
            (dec[i][0], [RULES[j].__name__ for j in range(len(RULES)) if q[j]])
            for i, q in enumerate(dfl)
            if any(q)
        ],
    )
    cov = lambda S, f, on: sum(base(r) or any(q[j] for j in on) for r, q in zip(S, f))
    on = []
    curve = [("the seven", cov(A, fa, on), cov(B, fb, on))]
    while len(on) < len(RULES):
        j = max((j for j in range(len(RULES)) if j not in on), key=lambda j: cov(A, fa, on + [j]))
        on.append(j)
        curve.append((RULES[j].__name__, cov(A, fa, on), cov(B, fb, on)))
    print(curve)
    left = [(r["id"], r["what"][:90], r.get("eye")) for r, q in zip(B, fb) if not base(r) and not any(q)]
    print(len(left))
    [print(l) for l in left]
    ey = (
        None
        if "eye" not in B[0]
        else [sum(base(r) or r["eye"] for r in B), sum(base(r) or r["eye"] or any(q) for r, q in zip(B, fb))]
    )
    print("eye", ey)
    json.dump(
        dict(
            curve=curve,
            n=[len(A), len(B)],
            rules={f.__name__: f.__doc__.strip() for f in RULES},
            eye=ey,
            left=left,
            decoys=len(dec),
            fires={r["id"]: q for r, q in zip(B, fb)},
        ),
        open("out/learn.json", "w"),
    )
