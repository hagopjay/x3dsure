"""All Cycles plates. python plates.py name... ; writes out/pl/<name>*.png and out/pl/<name>.json with projected points"""

import scene as S, sys, json, os, time, math, numpy as np, bpy
from mathutils import Quaternion

os.makedirs("out/pl", exist_ok=True)
HERO = ((5.4, 2.55, 5.6), (0.35, 0.85, -0.2), 28)


def crop(x0, y0, x1, y1, w=1600, h=900):
    r = bpy.context.scene.render
    r.use_border = True
    r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = x0 / w, x1 / w
    r.border_min_y, r.border_max_y = 1 - y1 / h, 1 - y0 / h


def full():
    r = bpy.context.scene.render
    r.use_border = False
    r.use_crop_to_border = False


def begin(f="out/room.x3d"):
    S.clear()
    O = S.load(open(f).read())
    return O, S.Moves(O)


def save(n, pts, **k):
    json.dump(dict(pts={a: S.project(p) for a, p in pts.items()}, **k), open(f"out/pl/{n}.json", "w"))


PTS = dict(
    casting=(3.3, 1.13, 0.4),
    mast=(1.416, 1.9, -0.326),
    bracket=(-6.2, 1.95, -1.2),
    ball=(1.3, 1.05, 3.55),
    door=(2.35, 1.0, -0.6),
    buttons=(2.6, 1.05, 1),
    beacon=(2.35, 2.0, -2.65),
    arm=(0, 1.4, 0),
    shoulder=(0, 0.55, 0),
    reset=(2.6, 1.03, 1.0),
    start=(2.6, 0.92, 1.08),
    mat=(2.35, 0.02, -1.05),
    pick=(0.55, 0.43, 1.75),
    place=(0.2, 0.43, -1.75),
    crate=(-6.05, 2.25, -1.2),
    fretlo=(2.3, 1.02, 3.55),
    frethi=(0.25, 1.08, 3.55),
    floor=(0, 0, 0),
    yaw=(0, 0.55, 0),
)


def hero():
    O, M = begin()
    S.studio()
    S.quality(1600, 900, 48)
    S.cam(*HERO)
    M.arm(0)
    M.roll(0.62)
    save("hero", PTS)
    S.shot("out/pl/hero.png")


def herofaults():
    O, M = begin("out/room-seven-faults.x3d")
    S.studio()
    S.quality(1600, 900, 20)
    S.cam(*HERO)
    M.roll(0.62)
    crop(590, 325, 1000, 665)
    seen = {}
    import shutil

    for i in range(144):
        M.arm(i / 24)
        bpy.context.view_layer.update()
        k = tuple(
            round(v, 4) for o in O.values() if hasattr(o, "matrix_world") for r in o.matrix_world for v in r
        )
        f = f"out/pl/arm-{i:03d}.png"
        if not os.path.exists(f):
            if k in seen:
                shutil.copy(seen[k], f)  # the arm rests: the same picture
            else:
                S.shot(f)
        seen.setdefault(k, f)


def heroclean():
    O, M = begin("out/room.x3d")
    S.studio()
    S.quality(1600, 900, 20)
    S.cam(*HERO)
    M.roll(0.62)
    crop(560, 180, 1060, 665)
    seen = {}
    import shutil

    for i in range(144):
        M.arm(i / 24)
        bpy.context.view_layer.update()
        k = tuple(
            round(v, 4) for o in O.values() if hasattr(o, "matrix_world") for r in o.matrix_world for v in r
        )
        f = f"out/pl/good-{i:03d}.png"
        if not os.path.exists(f):
            if k in seen:
                shutil.copy(seen[k], f)  # the arm rests: the same picture
            else:
                S.shot(f)
        seen.setdefault(k, f)


def floaters():
    O, M = begin("out/room-before.x3d")
    import learn as L, witness as w

    X = L.solids(w.parse(open("out/room-before.x3d").read()))
    lo = np.array([s[2] for s in X])
    hi = np.array([s[3] for s in X])
    T = np.all((lo[:, None] <= hi[None] + 0.003) & (hi[:, None] >= lo[None] - 0.003), 2)
    seen = {i for i, s in enumerate(X) if s[0] == "Floor"}
    q = list(seen)
    while q:
        for j in np.nonzero(T[q.pop()])[0]:
            if j not in seen:
                seen.add(int(j))
                q.append(int(j))
    red = S.material("red", (0.9, 0.05, 0.04), 0, 0.4, (1, 0.05, 0.03), 1.6)
    redt = S.material("redt", (1, 0.06, 0.05), 0, 0.4, (1, 0.05, 0.04), 0.5)
    print("floaters", len(X) - len(seen), len(O["all"]))
    for i, (nm, o) in enumerate(O["all"]):
        if i not in seen:
            o.data.materials.clear()
            o.data.materials.append(red)
    S.studio(0.75)
    S.quality(1600, 900, 40)
    S.cam(*HERO)
    M.arm(0)
    M.roll(0.62)
    save("floaters", PTS)
    S.shot("out/pl/floaters.png")


def top():
    O, M = begin()
    S.studio()
    S.quality(1600, 900, 36)
    S.cam((5.9, 5.2, 4.4), (0.45, 0.35, -0.1), 30)
    M.arm(0)
    M.roll(0.62)
    save("top", PTS)
    S.shot("out/pl/top.png")


def people():
    O, M = begin()
    S.studio()
    S.quality(1600, 900, 36)
    S.cam((5.6, 3.0, 2.6), (1.35, 0.75, -0.75), 36)
    M.arm(0.75)
    a = S.person("A", O["X3D"], (0.12, 0.45, 0.85))
    b = S.person("B", O["X3D"], (0.9, 0.62, 0.12))
    b.location = (3.15, 0, 1.05)
    d = O["Door"]
    full()
    save("people", dict(PTS, personA=(3.2, 1.9, -0.55), inA=(1.75, 1.9, -0.9), B=(3.15, 1.95, 1.05)))

    def go(n, door, ap, run, arm):
        d.rotation_quaternion = Quaternion((0, 1, 0), math.radians(78 if door else 0))
        a.location = ap
        M.arm(arm)
        S.shot(f"out/pl/people-{n}.png")

    d.location = (2.35, 0.95, -1.05)
    out_ = (3.25, 0, -0.75)
    in_ = (1.75, 0, -0.95)
    go(0, 0, out_, 0, 0.75)
    go(1, 1, out_, 0, 0.75)
    go(2, 0, in_, 1, 0.75)
    go(3, 0, in_, 1, 1.75)
    go(4, 0, in_, 1, 2.3)


def mast():
    O, M = begin("out/room-seven-faults.x3d")
    S.studio()
    S.quality(1600, 900, 40)
    S.cam((2.55, 1.62, 0.95), (1.36, 0.98, -0.3), 40)
    full()
    g = []
    for t in (120 / 60, 121 / 60, 118 / 60, 119 / 60, 122 / 60, 123 / 60):  # what a 60 frame check sees
        M.arm(t)
        S.shot(f"out/pl/mast-{round(t * 60)}.png")
    import witness as w

    rb = w.robot(w.parse(open("out/room-seven-faults.x3d").read()))
    save(
        "mast",
        dict(mast=(1.416, 1.2, -0.326), mlo=(1.416, 0, -0.326), mhi=(1.416, 2.3, -0.326)),
        tip=[[t] + [list(S.project(p)) for p in w.fk(rb, t / 6)[3:5]] for t in np.arange(1.9, 2.13, 0.0005)],
    )


def mastslow():
    O, M = begin("out/room-seven-faults.x3d")
    S.studio()
    S.quality(1600, 900, 18)
    S.cam((2.55, 1.62, 0.95), (1.36, 0.98, -0.3), 40)
    crop(110, 10, 1130, 560)
    for i in range(48):
        f = f"out/pl/slow-{i:02d}.png"
        if not os.path.exists(f):
            M.arm(1.990 + i * 0.036 / 47)
            S.shot(f)


def casting(red=True):
    O, M = begin("out/fault-solid.x3d")
    for nm, o in O["all"]:
        if nm != "Casting":
            o.hide_render = True
    S.world((0.03, 0.034, 0.042), 1)
    c = O["Casting"]
    import learn as L, witness as w

    r = w.parse(open("out/fault-solid.x3d").read())
    f = w.D(r, "CastingShape").find("IndexedFaceSet")
    P = np.array(S.F(f.find("Coordinate").get("point"))).reshape(-1, 3)
    I = []
    q = []
    for i in f.get("coordIndex").split():
        if i == "-1":
            I.append(q)
            q = []
        else:
            q.append(int(i))
    ed = {(a, b) for q in I for a, b in zip(q, q[1:] + q[:1])}
    op = [e for e in ed if (e[1], e[0]) not in ed]
    hole = np.mean([P[a] for a, b in op], 0)
    print("open", op, hole)
    S.area((3.3 + 0.6, 2.1, 1.2), (3.3, 1.07, 0.4), 0.8, 22, (1, 0.93, 0.85))
    S.area((3.3 - 1, 1.5, 0.9), (3.3, 1.07, 0.4), 0.7, 14, (0.6, 0.78, 1))
    S.area((3.3, 1.6, -0.9), (3.3, 1.07, 0.4), 0.7, 20, (0.8, 0.9, 1))
    S.area((3.3 + 0.2, 0.3, 0.8), (3.3, 1.07, 0.4), 0.6, 10, (1, 0.8, 0.6))
    S.quality(1200, 900, 20)
    from mathutils import Matrix, Vector

    S.cam((3.3, 1.22, 1.25), (3.3, 1.072, 0.4), 50)
    info = []
    m = c.matrix_world
    for i in range(121):
        u = i / 120
        e = u * u * (3 - 2 * u)
        c.rotation_quaternion = Quaternion((0, 1, 0), e * math.radians(200)) @ Quaternion(
            (1, 0, 0), math.radians(-95 * min(1, max(0, (u - 0.35) / 0.5)))
        )
        bpy.context.view_layer.update()
        R = c.rotation_quaternion.to_matrix()
        hp = [
            list(S.project(np.array(R @ Vector(P[k])) + [3.3, 1.072, 0.4], 1200, 900))
            for k in dict.fromkeys(x for e_ in op for x in e_)
        ]
        info.append(hp)
        f_ = f"out/pl/cast-{i:03d}.png"
        if not os.path.exists(f_):
            S.shot(f_)
    json.dump(dict(hole=info), open("out/pl/cast.json", "w"))


def shelf():
    O, M = begin()
    S.studio()
    S.area((-4.5, 3.6, 0.6), (-6, 2, -1.2), 1, 60, (1, 0.9, 0.8))
    S.quality(1600, 900, 40)
    S.cam((-3.9, 1.45, 0.75), (-5.72, 1.93, -1.2), 34)
    save(
        "shelf",
        dict(
            tip=(-5.84, 2.0, -1.19),
            root=(-6.44, 2.0, -1.19),
            crate=(-6.05, 2.5, -0.95),
            low=(-6.44, 1.8, -1.19),
        ),
    )
    S.shot("out/pl/shelf.png")


def incline():
    O, M = begin()
    S.studio()
    S.quality(1600, 900, 40)
    S.cam((1.6, 1.75, 5.9), (1.32, 0.86, 3.5), 34)
    M.arm(4.6)
    th = math.radians(1.7)
    L = 2.2
    pos = lambda d: (
        1.3 + (-L / 2 + 0.06 + d * 0.00095) * math.cos(th) + 0.03 * math.sin(th),
        1.0 - (-L / 2 + 0.06 + d * 0.00095) * math.sin(th) + 0.03,
        3.55,
    )
    tab = [0, 32, 130, 298, 526, 824, 1192, 1620, 2104]
    M.roll(0)
    O["Ball"].hide_render = True
    save(
        "incline",
        {f"f{i}": pos(d) for i, d in enumerate(tab)},
        ball=[list(S.project(np.array(pos(2104 * u * u)) + [0, 0.015, 0])) for u in np.linspace(0, 1, 107)],
    )
    S.shot("out/pl/incline.png")
    O["Ball"].hide_render = False
    S.quality(1600, 900, 28)
    J = json.load(open("out/pl/incline.json"))["ball"]
    for i in range(107):
        x, y = J[i][0] * 1600 / 1920, J[i][1] * 900 / 1080
        x0, y0 = int(x) - 70, int(y) - 60
        crop(x0, y0, x0 + 140, y0 + 110)
        M.roll(i / 106)
        S.shot(f"out/pl/ball-{i:03d}.png")
        J[i] += [x0, y0]
    d = json.load(open("out/pl/incline.json"))
    d["ball"] = J
    json.dump(d, open("out/pl/incline.json", "w"))


def wheel():
    S.clear()
    root = S.empty("X3D", None)
    root.rotation_euler = (math.pi / 2, 0, 0)
    S.world((0.03, 0.034, 0.042), 1)
    br = S.material("brass", (0.85, 0.58, 0.22), 1, 0.22)
    st = S.material("steel", (0.55, 0.57, 0.6), 1, 0.28)
    dk = S.material("dark", (0.05, 0.055, 0.065), 0.3, 0.45)
    W = S.empty("W", root)

    def ring(R, r, sq, m, n=192, k=20):
        V = []
        F = []
        for i in range(n):
            a = 2 * math.pi * i / n
            for j in range(k):
                b = 2 * math.pi * j / k
                c, s = math.cos(b), math.sin(b)
                p = 4
                q = (abs(c) ** p + abs(s) ** p) ** (-1 / p)
                V.append(((R + r * c * q) * math.cos(a), (R + r * c * q) * math.sin(a), sq * s * q))
        F = [
            (i * k + j, ((i + 1) % n) * k + j, ((i + 1) % n) * k + (j + 1) % k, i * k + (j + 1) % k)
            for i in range(n)
            for j in range(k)
        ]
        o = S.mesh("ring", V, F, m, W, smooth=True)
        return o

    ring(1.0, 0.11, 0.13, st)
    ring(1.0, 0.03, 0.15, br)
    ring(0.2, 0.07, 0.16, st)
    h = S.cyl("hub", 0.13, 0.5, br, W)
    h.rotation_euler = (math.pi / 2, 0, 0)
    for i in range(7):
        a = 2 * math.pi * i / 7 + math.pi / 2
        e = S.empty("e", W)
        e.rotation_euler = (0, 0, a - math.pi / 2)
        o = S.cyl("sp", 0.038, 0.72, br, e, n=32)
        o.location = (0, 0.56, 0)
        g = S.ball(
            "lamp",
            0.055,
            S.material("l%d" % i, (0.1, 0.9, 0.6), 0, 0.3, (0.12, 1, 0.62), 7),
            e,
            (0, 1.0, 0.15),
            32,
        )
    for x in (-0.32, 0.32):
        pass
    for z in (-0.3, 0.3):
        o = S.box("stand", (0.14, 1.5, 0.07), dk, root)
        o.location = (0, -0.72, z)
    fl = S.box("fl", (9, 0.1, 9), S.material("f", (0.1, 0.105, 0.115), 0, 0.35, kind="concrete"), root)
    fl.location = (0, -1.42, 0)
    S.area((2.2, 2.6, 2.4), (0, 0, 0), 1.6, 190, (1, 0.92, 0.82))
    S.area((-2.8, 1.6, 1.6), (0, 0, 0), 1.5, 110, (0.6, 0.78, 1))
    S.area((0, 2.2, -2.6), (0, 0, 0), 1.8, 140, (0.8, 0.9, 1))
    S.quality(1600, 900, 24)
    S.cam((1.15, 0.45, 3.5), (0.75, -0.06, 0), 36)
    save(
        "wheel",
        {f"c": (0, 0, 0)},
        rim=[
            [
                list(S.project((1.0 * math.cos(a), 1.0 * math.sin(a), 0.15)))
                for a in np.linspace(0, 2 * np.pi, 8)[:-1] + math.pi / 2
            ]
        ],
    )
    for i in range(36):
        W.rotation_euler = (0, 0, -2 * math.pi / 7 * i / 36)
        f = f"out/pl/wheel-{i:02d}.png"
        if not os.path.exists(f):
            S.shot(f)


if __name__ == "__main__":
    for n in sys.argv[1:]:
        t = time.time()
        globals()[n]()
        print("PLATE", n, "%.0f s" % (time.time() - t), flush=True)
