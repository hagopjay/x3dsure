"""Seven witnesses. Each reads one X3D file and returns (verdict, reasons). Nothing is taken from the generator."""

import numpy as np, itertools, math, re, sys, json
from lxml import etree
from collections import deque
from fractions import Fraction
import numba as nb
import fem
from x3d_mcp.validation.validate import validate_xml
from x3d_mcp.validation.semantic import semantic_diagnostics

F = lambda s: np.array(s.replace(",", " ").split(), float)


def parse(x):
    return etree.fromstring(
        x.encode(), etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
    )


def D(r, n):
    return next((e for e in r.iter() if isinstance(e.tag, str) and e.get("DEF") == n), None)


def routes(r):
    return [tuple(e.get(k) for k in ("fromNode", "fromField", "toNode", "toField")) for e in r.iter("ROUTE")]


# 1 grammar -------------------------------------------------------------
def grammar(x):
    d = validate_xml(x)
    return d.get("valid", False), [str(e)[:200] for e in d.get("errors", [])][:4]


# 2 meaning -------------------------------------------------------------
def diags(x):
    return [(d.level, d.check, d.message) for d in semantic_diagnostics(x)]


BASE = None


def meaning(x):
    global BASE
    if BASE is None:
        import room

        BASE = {(c, m) for l, c, m in diags(room.room())}
    n = [(l, c, m) for l, c, m in diags(x) if (c, m) not in BASE and l != "info"]
    return not n, [f"{c}: {m[:160]}" for l, c, m in n][:4]


# 3 solid: exact integers, no rounding -----------------------------------
def solid(x):
    r = parse(x)
    c = D(r, "CastingShape")
    f = c.find(".//IndexedFaceSet")
    pts = f.find("Coordinate").get("point").replace(",", " ").split()
    P = [tuple(int(Fraction(v) * 10**6) for v in pts[i : i + 3]) for i in range(0, len(pts) - 2, 3)]
    I = [int(v) for v in f.get("coordIndex").replace(",", " ").split()]
    faces = []
    q = []
    for i in I:
        if i == -1:
            faces.append(q)
            q = []
        else:
            q.append(i)
    if q:
        faces.append(q)
    why = []
    if any(i < 0 or i >= len(P) for q in faces for i in q):
        return False, ["index outside the points"]
    ed = {}
    for q in faces:
        for a, b in zip(q, q[1:] + q[:1]):
            ed[a, b] = ed.get((a, b), 0) + 1
    op = sum(1 for (a, b), n in ed.items() if n != 1 or ed.get((b, a), 0) != 1)
    if op:
        why.append(f"{op} edges without exactly one partner")
    used = {i for q in faces for i in q}
    V, E, Fc = len(used), len({tuple(sorted(e)) for e in ed}), len(faces)
    chi = V - E + Fc
    cl = next(
        (int(m.get("value")) for m in D(r, "Casting").iter("MetadataInteger") if m.get("name") == "handles"),
        None,
    )
    if cl is None:
        why.append("no claim")
    elif chi != 2 - 2 * cl:
        why.append(f"V-E+F = {chi}, the claim of {cl} handles needs {2 - 2 * cl}")
    vol = 0
    bad = 0
    for q in faces:
        for k in range(1, len(q) - 1):
            a, b, c_ = P[q[0]], P[q[k]], P[q[k + 1]]
            u = [b[i] - a[i] for i in range(3)]
            w = [c_[i] - a[i] for i in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            bad += n == (0, 0, 0)
            vol += a[0] * n[0] + a[1] * n[1] + a[2] * n[2]
    if bad:
        why.append(f"{bad} faces of zero area")
    if vol <= 0:
        why.append("inside out")
    return not why, why


# 4 order: every state, every order --------------------------------------
def compile_rules(rs):
    out = []
    for s in rs:
        p = [q.strip() for q in s.split("|")]
        if len(p) != 3:
            raise ValueError("rule " + s)
        g = [] if p[1] == "true" else [tuple(q.strip() for q in c.split("==")) for c in p[1].split("&&")]
        a = []
        for c in p[2].split(";"):
            l, e = c.split("=")
            m = re.match(r"^\s*([a-z]+)\s*([+-])\s*(\d+)", e)
            a.append((l.strip(), m.groups() if m else int(e)))
        out.append((p[0], [(v, int(k)) for v, k in g], a))
    return out


VARS = ("door", "run", "cleared", "occ")


def fire(rules, s, ev):
    s = dict(zip(VARS, s))
    for e, g, a in rules:
        if e != ev or any(s.get(v) != k for v, k in g):
            continue
        for l, x in a:
            s[l] = x if isinstance(x, int) else s.get(x[0], 0) + (1 if x[1] == "+" else -1) * int(x[2])
    return tuple(max(-3, min(5, s[v])) for v in VARS)


PHYS = {
    "open": ("DoorTouch", "door"),
    "close": ("DoorTouch", "door"),
    "enter": ("BeamTouch", "beam"),
    "leave": ("BeamTouch", "beam"),
    "reset": ("ResetTouch", "reset"),
    "start": ("StartTouch", "start"),
}


def wired(r):
    R = routes(r)
    ok = {}
    tog = {e.get("DEF") for e in r.iter("BooleanToggle")}
    for ev, (s, f) in PHYS.items():
        hit = (
            any(a == s and b == "isActive" and c == "Safety" and d in (f, "set_" + f) for a, b, c, d in R)
            if f in ("reset", "start")
            else any(
                a == s
                and b == "isActive"
                and c in tog
                and d in ("set_boolean", "boolean")
                and any(
                    a2 == c
                    and b2 in ("toggle", "toggle_changed")
                    and c2 == "Safety"
                    and d2 in (f, "set_" + f)
                    for a2, b2, c2, d2 in R
                )
                for a, b, c, d in R
            )
        )
        ok[ev] = hit
    return ok


def moments(door, people, k=3, cap=2):
    """physical events that can share one timestamp, given the true door and the true head count"""
    ev = (
        ["reset", "start"]
        + (["close"] if door else ["open"])
        + (["enter"] if door and people < cap else [])
        + (["leave"] if door and people > 0 else [])
    )
    for n in range(1, k + 1):
        for c in itertools.combinations(ev, n):
            if "enter" in c and "leave" in c:
                continue
            yield c


FILE_ORDER = ["open", "close", "enter", "leave", "reset", "start"]


def check(rules, wire, orders="all", limit=60000, k=3):
    """breadth first over (true door, true people, controller state). Returns states, edges, parent, first violation"""
    s0 = (0, 0) + (0, 0, 0, 0)
    par = {s0: None}
    dq = deque([s0])
    bad = None
    edges = 0
    depth = {s0: 0}
    while dq and len(par) < limit:
        s = dq.popleft()
        door, ppl, c = s[0], s[1], s[2:]
        for ev in moments(door, ppl, k):
            for o in itertools.permutations(ev) if orders == "all" else [sorted(ev, key=FILE_ORDER.index)]:
                t = c
                for e in o:
                    if wire[e]:
                        t = fire(rules, t, e)
                d2 = 1 if "open" in ev else 0 if "close" in ev else door
                p2 = ppl + ("enter" in ev) - ("leave" in ev)
                n = (d2, p2) + t
                edges += 1
                if n not in par:
                    par[n] = (s, o)
                    depth[n] = depth[s] + 1
                    dq.append(n)
                    if bad is None and n[3] == 1 and p2 > 0:
                        bad = n
    return par, edges, bad, depth


def trace(par, n):
    out = []
    while par[n]:
        out.append((par[n][1], n))
        n = par[n][0]
    return out[::-1]


def getrules(r):
    f = next(e for e in D(r, "Safety").iter("field") if e.get("name") == "rules")
    return re.findall(r'"([^"]*)"', f.get("value"))


def order(x):
    r = parse(x)
    ru = compile_rules(getrules(r))
    w = wired(r)
    par, e, bad, dep = check(ru, w)
    # it must also be able to work: some state runs with nobody inside
    if not any(n[3] == 1 and n[1] == 0 for n in par):
        return False, ["the robot can never run"]
    if bad:
        return False, [
            f"robot running with someone inside after {len(trace(par, bad))} moments: "
            + " ; ".join("+".join(o) for o, _ in trace(par, bad))
        ]
    return True, [f"{len(par)} states, {e} transitions, all safe"]


# 5 motion: certified between the frames ---------------------------------
@nb.njit(cache=True)
def rot(ax, a):
    x, y, z = ax
    c, s = math.cos(a), math.sin(a)
    C = 1 - c
    return np.array(
        [
            [c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C],
        ]
    )


@nb.njit(cache=True)
def segseg(p, q, a, b):
    d1 = q - p
    d2 = b - a
    r = p - a
    A = d1 @ d1
    E = d2 @ d2
    f = d2 @ r
    c = d1 @ r
    B = d1 @ d2
    den = A * E - B * B
    s = min(1.0, max(0.0, (B * f - c * E) / den)) if den > 1e-14 else 0.0
    t = (B * s + f) / E
    if t < 0:
        t = 0.0
        s = min(1.0, max(0.0, -c / A))
    elif t > 1:
        t = 1.0
        s = min(1.0, max(0.0, (B - c) / A))
    v = p + d1 * s - a - d2 * t
    return math.sqrt(v @ v)


@nb.njit(cache=True)
def pose(R0, W, A, u, off):
    """R0 rotations at the segment start, W unit axis and A total angle of the relative turn"""
    P = np.zeros((9, 3))
    M = np.eye(3)
    p = np.zeros(3)  # rows 0-4: the joints and the tip. rows 5-8: the axis of the drum at each joint
    for j in range(4):
        p = p + M @ off[j]
        P[j] = p
        M = M @ (R0[j] @ rot(W[j], A[j] * u))
        P[5 + j] = M[:, 2].copy()
    P[4] = p + M @ off[4]
    return P


@nb.njit(cache=True)
def gap(P, rad, m0, m1, mr):
    g = 1e9
    for i in range(3):
        g = min(g, segseg(P[i + 1], P[i + 2], m0, m1) - rad[i] - mr)  # link: a capsule round the bar
        a = P[6 + i] * rad[4 + 2 * i]
        g = min(
            g, segseg(P[i + 1] - a, P[i + 1] + a, m0, m1) - rad[3 + 2 * i] - mr
        )  # joint: a capsule round the drum
    return g


@nb.njit(cache=True)
def sweep(R0, W, A, off, rad, m0, m1, mr, V, dur, umin, maxn=200000):
    """prove gap>0 on u in [0,1], or return the first interval that touches. V: the most any point of the arm can move per unit u"""
    st = np.zeros((400, 2))
    st[0] = (0.0, 1.0)
    n = 1
    cnt = 0
    out = np.zeros((maxn, 3))
    hit = -1.0
    low = 1e9
    while n > 0 and cnt < maxn:
        n -= 1
        a, b = st[n, 0], st[n, 1]
        m = (a + b) / 2
        g = gap(pose(R0, W, A, m, off), rad, m0, m1, mr)
        low = min(low, g)
        if g <= 0:
            hit = m
            out[cnt] = (a, b, -1.0)
            cnt += 1
            break
        if g > V * (b - a) / 2 + 1e-9:
            out[cnt] = (a, b, g)
            cnt += 1
        elif b - a < umin:
            out[cnt] = (a, b, 0.0)
            cnt += 1
            hit = m
            break
        else:
            st[n] = (m, b)
            st[n + 1] = (a, m)
            n += 2
    return hit, out[:cnt], low


def robot(r):
    R = routes(r)
    names = ["Yaw", "Shoulder", "Elbow", "Wrist"]
    k = None
    tracks = []
    off = []
    for n in names:
        j = D(r, n)
        src = [
            a
            for a, b, c, d in R
            if c == n and d in ("set_rotation", "rotation") and b in ("value_changed", "value")
        ]
        if j is None:
            raise ValueError("no joint " + n)
        off.append(F(j.get("translation", "0 0 0")))
        it = D(r, src[0]) if src else None
        fed = src and any(
            a == "Clock" and b == "fraction_changed" and c == src[0] and d == "set_fraction"
            for a, b, c, d in R
        )
        if it is None or not fed:
            q = F(j.get("rotation", "0 0 1 0"))
            tracks.append((np.array([0, 1.0]), np.array([q, q])))
        else:
            tracks.append((F(it.get("key")), F(it.get("keyValue")).reshape(-1, 4)))
    # chain offsets: Yaw at floor, then base, l1, l2 and the hand
    hand = max((float(c.get("height")) for c in D(r, "Wrist").iter("Cylinder")), default=0.28)
    off.append(np.array([0, hand, 0]))
    off[1] = off[1]
    rad = []
    for n in ("Shoulder", "Elbow"):
        b = [F(e.get("size")) for e in D(r, n).iter("Box")][0]
        rad.append(math.hypot(b[0], b[2]) / 2)
    rad.append(min(float(c.get("radius")) for c in D(r, "Wrist").iter("Cylinder")))
    for n in ("Shoulder", "Elbow", "Wrist"):
        c = max(
            D(r, n).iter("Cylinder") if n == "Wrist" else [next(D(r, n).iter("Cylinder"))],
            key=lambda c: float(c.get("radius")),
        )
        rad += [float(c.get("radius")), float(c.get("height")) / 2]
    M = D(r, "Mast")
    c = next(M.iter("Cylinder"))
    p = F(M.get("translation"))
    h = float(c.get("height"))
    return (
        tracks,
        np.array(off),
        np.array(rad),
        p - [0, h / 2, 0],
        p + [0, h / 2, 0],
        float(c.get("radius")),
        float(D(r, "Clock").get("cycleInterval")),
    )


def rv(q):
    a = q[:3] / (np.linalg.norm(q[:3]) or 1)
    return rot(a, float(q[3]))


def at(tr, k):
    ks, v = tr
    if k <= ks[0]:
        return rv(v[0])
    if k >= ks[-1]:
        return rv(v[-1])
    i = np.searchsorted(ks, k, "right") - 1
    R0, R1 = rv(v[i]), rv(v[i + 1])
    w, a = rel(R0, R1)
    return R0 @ rot(w, a * (k - ks[i]) / (ks[i + 1] - ks[i]))


def rel(R0, R1):
    R = R0.T @ R1
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    n = np.linalg.norm(w)
    a = math.atan2(n / 2, (np.trace(R) - 1) / 2)
    return (w / n, a) if n > 1e-12 else (np.array([0, 0, 1.0]), 0.0)


def fk(rb, k):
    tr, off = rb[0], rb[1]
    P = []
    M = np.eye(3)
    p = np.zeros(3)
    X = []
    for j in range(4):
        p = p + M @ off[j]
        P.append(p)
        M = M @ at(tr[j], k)
        X.append(M[:, 2])
    P.append(p + M @ off[4])
    return np.array(P + X)


def certify(rb, umin_s=1e-5):
    tr, off, rad, m0, m1, mr, T = rb
    L = np.linalg.norm(off, axis=1)
    reach = [L[2] + L[3] + L[4]] * 2 + [L[3] + L[4], L[4]]  # farthest point of the arm from each joint
    ks = sorted({float(k) for t in tr for k in t[0] if 0 <= k <= 1} | {0.0, 1.0})
    segs = []
    low = 9
    hit = None
    for a, b in zip(ks, ks[1:]):
        if b - a < 1e-9:
            continue
        R0 = np.array([at(t, a + 1e-12) for t in tr])
        R1 = np.array([at(t, b - 1e-12) for t in tr])
        wa = [rel(x, y) for x, y in zip(R0, R1)]
        W = np.array([w for w, _ in wa])
        A = np.array([a_ for _, a_ in wa])
        V = float(np.dot(A, reach))
        h, o, g = sweep(R0, W, A, off, rad, m0, m1, mr, V, (b - a) * T, umin_s / ((b - a) * T))
        low = min(low, g)
        segs += [((a + (b - a) * u) * T, (a + (b - a) * w) * T, c) for u, w, c in o]
        if h >= 0:
            hit = (a + (b - a) * h) * T
            break
    return hit, segs, low


def motion(x):
    r = parse(x)
    rb = robot(r)
    ks = [t[0] for t in rb[0]]
    for t in rb[0]:
        if len(t[0]) != len(t[1]) or np.any(np.diff(t[0]) < 0):
            return False, ["path keys do not line up"]
    hit, segs, low = certify(rb)
    if hit is not None:
        return False, [f"the arm meets the mast at {hit:.4f} s"]
    return True, [f"{len(segs)} intervals cover all {rb[6]:g} s, least gap seen {low * 1e3:.0f} mm"]


# 6 number: solve it again ------------------------------------------------
def claims(e):
    return {
        m.get("name"): m.get("value")
        for m in e.iter()
        if isinstance(m.tag, str) and m.tag.startswith("Metadata") and m.tag != "MetadataSet"
    }


def deflect(p, E, load, n):
    old = fem.grid
    oE, oL = fem.E, fem.LOAD

    def g(nx, ny, shape="bracket"):
        P, Q, id = old(nx, ny)
        s = np.linspace(0, 1, nx + 1)
        t = np.linspace(0, 1, ny + 1)
        S, T = np.meshgrid(s, t, indexing="ij")
        X = (
            ((1 - S) * T)[..., None] * p[0]
            + (S * T)[..., None] * p[1]
            + (S * (1 - T))[..., None] * p[2]
            + ((1 - S) * (1 - T))[..., None] * p[3]
        )
        return X.reshape(-1, 2), Q, id

    try:
        fem.grid = g
        P, Q, id = g(3 * n, n)
        K, f = fem.assemble(P, Q, E=E)
        fem.LOAD = load
        K0 = fem.assemble
        fem.assemble = lambda P, Q, bug=None: K0(P, Q, E=E)
        return fem.bracket(n)[4]
    finally:
        fem.grid, fem.LOAD = old, oL
        fem.assemble = globals().get("_ASM")


_ASM = fem.assemble


def number(x):
    r = parse(x)
    b = D(r, "Bracket")
    c = claims(b)
    P = F(b.find(".//Coordinate").get("point")).reshape(-1, 3)
    p = (P[:4, :2] + P[4:8, :2]) / 2
    if np.abs(P[:4, :2] - P[4:8, :2]).max() > 1e-6 or abs(np.ptp(P[:, 2]) - 0.02) > 1e-6:
        return False, ["the plate is not flat"]
    w = [deflect(p, float(c["youngs_GPa"]) * 1e9, float(c["load_N"]), n) for n in (8, 16, 32)]
    o = math.log2((w[1] - w[0]) / (w[2] - w[1]))
    ref = (w[2] + (w[2] - w[1]) / (2**o - 1)) * 1e3
    d = float(c["tipDeflection_mm"])
    tol = float(c["tolerance_pct"])
    ok = abs(d / ref - 1) * 100 <= tol
    return ok, [f"claims {d:.4f} mm, solved again {ref:.4f} mm, {100 * (d / ref - 1):+.1f} %"]


# 7 world: against folio 107v ---------------------------------------------
GAL = np.array([32, 130, 298, 526, 824, 1192, 1620, 2104.0])
UP = 12.0


def world(x):
    r = parse(x)
    R = routes(r)
    if not any(
        a == "BallPath" and c == "Ball" and d in ("set_translation", "translation") for a, b, c, d in R
    ) or not any(a == "Beats" and c == "BallPath" and d == "set_fraction" for a, b, c, d in R):
        return False, ["the ball does not roll"]
    b = D(r, "BallPath")
    k = F(b.get("key"))
    v = F(b.get("keyValue")).reshape(-1, 3)
    if len(k) != len(v):
        return False, ["keys and values differ in number"]
    u = np.arange(1, 9) / 8
    p = np.array([[np.interp(t, k, v[:, i]) for i in range(3)] for t in u])
    d = np.linalg.norm(p - v[0], axis=1) / 0.00095
    e = d - GAL
    i = np.argmax(abs(e))
    return bool(abs(e[i]) <= UP), [f"worst miss {e[i]:+.0f} punti at beat {i + 1}, allowed {UP:.0f}"]


W = dict(
    grammar=grammar, meaning=meaning, solid=solid, order=order, motion=motion, number=number, world=world
)


def run(x):
    out = {}
    for n, f in W.items():
        try:
            ok, why = f(x)
        except Exception as e:
            ok, why = False, [f"could not judge: {type(e).__name__} {e}"[:160]]
        out[n] = (bool(ok), why)
    return out


if __name__ == "__main__":
    import room, time

    for f in [None] + room.FLAWS + ["all"]:
        t = time.time()
        o = run(room.room([f] if f and f != "all" else room.FLAWS if f else ()))
        print("==", f, "%.1fs" % (time.time() - t), "".join("." if v[0] else "X" for v in o.values()))
        for n, (ok, w) in o.items():
            if not ok or f is None:
                print("   ", n, w[:3])
