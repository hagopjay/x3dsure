import sys, json, math, re, os, subprocess
import numpy as np, cv2
from kit import *
import kit

J = lambda f: json.load(open(f))
PL = lambda n: J(f"out/pl/{n}.json")
SHOTS = []


def shot(d, ch="", lad=0):
    def w(f):
        SHOTS.append(dict(f=f, d=d, ch=ch, lad=lad, n=f.__name__))
        return f

    return w


RUNG = ["Reads", "Means", "Closes", "Every order", "Every instant", "Solved right", "True"]


def hud(c, ch, lad, a=1):
    if ch:
        T(c, 64, 40, ch, 20, DIM, "Medium", a)
    if lad is None:
        return
    x = W - 64 - 7 * 30
    for i in range(7):
        on = i < int(lad)
        cur = lad % 1 > 0 and i == int(lad)
        col = MINT if on else AMB if cur else (58, 66, 78)
        if on or cur:
            lamp(c, x + i * 30 + 15, 54, 6, col, a)
        else:
            disc(c, x + i * 30 + 15, 54, 5, col, a)


def cap(c, t, a, b, big, small="", y=890, sz=46):
    k = fd(t, a, b)
    T(c, 64, y + (1 - out3((t - a) / 0.6)) * 10, big, sz, TXT, "SemiBold", k)
    if small:
        for i, s in enumerate(small.split("\n")):
            T(c, 64, y + 66 + i * 36, s, 26, (196, 203, 212), "Medium", fd(t, a + 0.35, b))


def card(c, t, t0, num, name, asks, how, blind, x=1310, y=120, t1=1e9):
    a = fd(t, t0, t1)
    T(c, x, y, f"{{a|{num}}}  {name}", 46, TXT, "Bold", a)
    yy = y + 84
    for i, (h, s, col) in enumerate((("ASKS", asks, MINT), ("HOW", how, BLU), ("BLIND TO", blind, RED))):
        L = s.split("\n")
        hgt = 48 + 34 * len(L)
        k = fd(t, t0 + 0.5 + i * 1.1, t1)
        panel(c, x, yy, x + 546, yy + hgt, k)
        rect(c, x, yy + 10, x + 4, yy + hgt - 10, col, k)
        T(c, x + 24, yy + 10, h, 16, col, "Bold", k)
        for j, l in enumerate(L):
            T(c, x + 24, yy + 34 + j * 34, l, 24, TXT, "Medium", k)
        yy += hgt + 14
    return yy


def bar(c, x, y, w, h, v, col, a=1, back=(36, 42, 52)):
    rect(c, x, y, x + w, y + h, back, a)
    rect(c, x, y, x + w * max(0, min(1, v)), y + h, col, a)


def arm(c, t, scrim="bt", dim=1.0, good=False):
    paste(
        c,
        f"{'good' if good else 'arm'}-{int(t * 24) % 144:03d}",
        (560, 180) if good else (590, 325),
        scrim,
        dim,
    )


HP = PL("hero")["pts"]
FL = [
    ("casting", "3"),
    ("mast", "5"),
    ("bracket", "6"),
    ("ball", "7"),
    ("buttons", "4"),
    ("beacon", "2"),
    ("camera", "1"),
]
FP_ = {
    "casting": HP["casting"],
    "mast": HP["mast"],
    "bracket": HP["bracket"],
    "ball": HP["ball"],
    "buttons": HP["buttons"],
    "beacon": HP["beacon"],
    "camera": (1050, 96, 1),
}


# ------------------------------------------------------------------ 0 open
@shot(11, "", None)
def open_a(t, d):
    c = plate("hero", "bt").copy()
    arm(c, t)
    c, P = zoom(c, 1.0 + 0.045 * t / 20, 1000, 520)
    cap(c, t, 0.8, 4.6, "This room is one X3D file.")
    cap(
        c,
        t,
        5.0,
        10.7,
        "It opens. It plays. It looks right.",
        "X_ITE, a leading X3D browser, draws it and the robot goes to work.",
    )
    k = 1 - ease(t / 1.2)
    shade(c, 0, 0, W, H, k)
    return c


@shot(12, "", None)
def open_b(t, d):
    c = plate("hero", "bt").copy()
    arm(c, t + 11)
    c, P = zoom(c, 1.0 + 0.045 * (t + 11) / 20, 1000, 520)
    for i, (n, _) in enumerate(FL):
        a = fd(t, 1.6 + i * 0.75, f=0.25)
        if n == "camera":
            x, y = FP_[n][:2]
        else:
            x, y = P(FP_[n])
        r = 30 + 26 * (1 - out3((t - 1.6 - i * 0.75) / 0.5))
        disc(c, x, y, r, (14, 20, 26), a * 0.72)
        disc(c, x, y, r, RED, a, 3)
        glow(c, x, y, 70, RED, 0.25 * a)
        T(c, x, y - 19, "?", 28, TXT, "Bold", a, "c")
    T(c, 1050 + 44, 78, "the camera itself", 20, TXT, "Medium", fd(t, 1.6 + 6 * 0.75))
    cap(
        c,
        t,
        0.3,
        11.7,
        "{r|Seven things} are wrong with it.",
        "No picture shows you all of them, and no single check finds them all.",
    )
    return c


@shot(8, "", None)
def title(t, d):
    c = bg()
    a = fd(t, 0.3, d - 0.3)
    T(c, W / 2, 380, "Seven kinds of sure", 118, TXT, "Bold", a, "c")
    T(
        c,
        W / 2,
        550,
        "Validation, verification and proof for 3D worlds",
        38,
        DIM,
        "Medium",
        fd(t, 1, d - 0.3),
        "c",
    )
    for i in range(7):
        k = fd(t, 1.6 + i * 0.28, d - 0.3, 0.3)
        lamp(c, W / 2 - 180 + i * 60, 690, 9, MINT, k)
    return c


# ------------------------------------------------------------------ words
@shot(29, "First, the words", 0)
def words(t, d):
    c = bg()
    cap(
        c,
        t,
        0.2,
        12.6,
        "One word is used for two different jobs.",
        "That is why “it validates” starts so many arguments.",
        y=120,
    )
    X = [
        (
            64,
            "3D FORMATS SAY",
            "Validation",
            "Does the file follow\nthe rules of the format?",
            ["X3D Schema", "glTF-Validator", "usdchecker"],
            MINT,
        ),
        (
            1000,
            "ENGINEERS SAY",
            "Validation",
            "Does the model match\nthe real world?",
            ["ASME VVUQ 10", "ASME VVUQ 20"],
            AMB,
        ),
    ]
    for i, (x, h, b, s, pl, col) in enumerate(X):
        a = fd(t, 1.6 + i * 2.6, 12.6)
        panel(c, x, 320, x + 856, 760, a)
        rect(c, x, 340, x + 5, 740, col, a)
        T(c, x + 44, 352, h, 20, col, "Bold", a)
        T(c, x + 44, 392, b, 72, TXT, "Bold", a)
        for j, l in enumerate(s.split("\n")):
            T(c, x + 44, 510 + j * 46, l, 36, TXT, "Medium", a)
        xx = x + 44
        for p in pl:
            xx += pill(c, xx, 668, p, col, fd(t, 2.4 + i * 2.6, 12.6))
    R = [
        ("Valid", "It obeys the format.", "A schema says yes or no.", MINT),
        ("Verified", "The sums are right.", "The program solves the equations it claims to solve.", BLU),
        ("Validated", "The world agrees.", "Someone measured, and the model came close enough.", AMB),
        ("Proved", "It holds in every case.", "Not the cases we tried. All of them.", VIO),
    ]
    T(c, 64, 120, "Four words, four strengths.", 46, TXT, "SemiBold", fd(t, 13.1, d - 0.2))
    T(
        c,
        64,
        186,
        "None of them replaces the others. This film climbs from the first kind to the last.",
        26,
        (196, 203, 212),
        "Medium",
        fd(t, 13.5, d - 0.2),
    )
    for i, (w_, s, q, col) in enumerate(R):
        a = fd(t, 14 + i * 1.7, d - 0.2)
        y = 300 + i * 160
        rect(c, 64, y, 70, y + 118, col, a)
        T(c, 104, y - 6, w_, 66, col, "Bold", a)
        T(c, 560, y + 4, s, 36, TXT, "SemiBold", a)
        T(c, 560, y + 56, q, 27, DIM, "Medium", a)
    return c


# ------------------------------------------------------------------ 1 grammar
CODE = [
    "<Scene>",
    '  <Viewpoint DEF="Wide" description="the room"',
    '    position="6.4 3.1 6.2"',
    '    orientation="-0.42 0.89 0.15 0.79"',
    '    fieldOfVeiw="0.8"/>',
    '  <Viewpoint DEF="Cell" description="the cell"',
    '    position="3.4 2.3 3" fieldOfView="0.8"/>',
    '  <NavigationInfo headlight="false"/>',
    '  <Transform DEF="Floor" translation="0 -0.05 0">',
    "    <Shape>",
    '      <Box size="13 0.1 10"/>',
    "    </Shape>",
    "  </Transform>",
]


def code(c, x, y, L, t, a, cps=140, sz=24, lh=38, hl={}):
    n = int(t * cps)
    for i, l in enumerate(L):
        if n <= 0:
            break
        s = l[:n]
        n -= len(l)
        s2 = re.sub(r"(&lt;|</?)([A-Za-z]+)", lambda m: m.group(1) + "{b|" + m.group(2) + "}", s)
        s2 = re.sub(r'"([^"{}|]*)"', lambda m: '{m|"' + m.group(1) + '"}', s2)
        T(
            c,
            x,
            y + i * lh,
            hl.get(i, s2) if len(s) == len(l) else s2,
            sz,
            (208, 214, 222),
            "Medium",
            a,
            mono=True,
        )


@shot(38, "1 · Can it be read?", 0.5)
def grammar(t, d):
    c = plate("hero", "bl", 0.42).copy()
    c, P = zoom(c, 1.04 + 0.01 * t / d, 1000, 520)
    a = fd(t, 0.2, d - 0.2)
    panel(c, 64, 120, 1180, 690, a)
    T(c, 92, 136, "the-room.x3d", 18, DIM, "Medium", a)
    e = fd(t, 6.2, d - 0.2)
    code(c, 96, 170, CODE, t - 0.4, a)
    x0 = 96 + width("    ", 24, mono=True)
    x1 = x0 + width("fieldOfVeiw", 24, mono=True) - 8
    yy = 170 + 4 * 38
    if e > 0:
        P_ = [(x0 + i * 7, yy + 36 + (3 if i % 2 else 0)) for i in range(int((x1 - x0) / 7) + 1)]
        poly(c, P_, RED, 2, e)
        panel(c, 600, yy - 6, 1160, yy + 38, e, (48, 20, 20), (150, 60, 54))
        T(c, 622, yy + 1, "Attribute 'fieldOfVeiw' is not allowed.", 21, TXT, "SemiBold", e)
    card(
        c,
        t,
        1.4,
        1,
        "Grammar",
        "May this word stand here?",
        "X3D 4.0 schema, inside x3d_mcp.\nExact, free, a few milliseconds.",
        "Everything the words mean.",
        t1=d - 0.2,
    )
    cap(
        c,
        t,
        6.8,
        15.6,
        "Two letters changed places. The browser said {r|nothing}.",
        "X_ITE skipped the word it did not know and used its default lens, 45 degrees and not 46.",
    )
    cap(
        c,
        t,
        16.1,
        26.4,
        "It caught {a|me}, too.",
        "My first draft put the evidence tags after the shapes. X3D wants them before.\nThe schema named the line. I had not noticed, and neither had the browser.",
    )
    cap(
        c,
        t,
        26.9,
        d - 0.3,
        "This is the cheapest check there is. Run it first.",
        "A wrong file can still be read wrongly by every tool downstream, each in its own way.",
    )
    return c


def framed(n, s=0.63, x0=64, y0=104, dim=1.0):
    c = bg().copy()
    im = cv2.resize(plate(n, "", dim), (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA)
    c[y0 : y0 + im.shape[0], x0 : x0 + im.shape[1]] = im
    return c, lambda p: (x0 + p[0] * s, y0 + p[1] * s)


# ------------------------------------------------------------------ 2 meaning
TC = Cam((5.9, 5.2, 4.4), (0.45, 0.35, -0.1), 30)
SRC = {
    "Clock": (0.0, 3.0, 0),
    "YawPath": (-1.5, 2.35, 1.6),
    "ShoulderPath": (-0.6, 2.35, 0.5),
    "ElbowPath": (0.4, 2.35, -0.6),
    "WristPath": (1.3, 2.35, -1.6),
    "Yaw": (0, 0.75, 0),
    "Shoulder": (-0.15, 1.0, 0.25),
    "Elbow": (0.1, 1.45, 0.2),
    "Wrist": (0.3, 1.0, 0.75),
    "Beats": (1.9, 1.9, 3.2),
    "BallPath": (1.2, 1.6, 3.2),
    "Ball": (0.8, 1.08, 3.55),
    "BeaconPath": (1.7, 2.9, -1.9),
    "BeaconMat": (2.35, 2.0, -2.65),
    "DoorTouch": (2.35, 1.3, -0.3),
    "DoorToggle": (3.0, 1.7, -0.5),
    "BeamTouch": (2.35, 0.05, -1.05),
    "BeamToggle": (3.3, 1.0, -1.0),
    "ResetTouch": (2.6, 1.05, 1.0),
    "StartTouch": (2.6, 0.9, 1.1),
    "Safety": (3.7, 0.75, 0.2),
}


def getroutes():
    x = open("out/fault-meaning.x3d").read()
    return re.findall(r'<ROUTE fromNode="(\w+)" fromField="(\w+)" toNode="(\w+)" toField="(\w+)"', x)


RT = getroutes()
TYPE = dict(fraction_changed=("SFFloat", BLU), toggle_changed=("SFBool", MINT), isActive=("SFBool", MINT))


def rtype(r):
    if r[1] == "value_changed":
        return (
            ("SFRotation", AMB)
            if r[0] in ("YawPath", "ShoulderPath", "ElbowPath", "WristPath")
            else ("SFVec3f", VIO)
            if r[0] == "BallPath"
            else ("SFColor", RED)
        )
    return TYPE[r[1]]


@shot(36, "2 · Does it mean anything?", 1.5)
def meaning(t, d):
    c, P = framed("top", dim=0.6)
    pr = lambda p: P(TC(p)[:2])
    e = fd(t, 9.2)
    for i, r in enumerate(RT):
        a, b = pr(SRC[r[0]]), pr(SRC[r[2]])
        bad = r[0] == "BeaconPath"
        ty, col = rtype(r)
        k = ease((t - 1 - i * 0.22) / 0.7)
        if k <= 0:
            continue
        if bad and t < 9.2:
            col = (150, 160, 172)
        dimm = 1 if (t < 9.2 or bad) else 0.28
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 - 26)
        Q = [
            (
                (1 - u) ** 2 * a[0] + 2 * u * (1 - u) * m[0] + u * u * b[0],
                (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * m[1] + u * u * b[1],
            )
            for u in np.linspace(0, k, 24)
        ]
        poly(c, Q, col, 4 if bad and e > 0 else 2, dimm)
        if k >= 1 and not (bad and e > 0):
            u = (t * 0.45 + i * 0.17) % 1
            q = (
                (1 - u) ** 2 * a[0] + 2 * u * (1 - u) * m[0] + u * u * b[0],
                (1 - u) ** 2 * a[1] + 2 * u * (1 - u) * m[1] + u * u * b[1],
            )
            glow(c, *q, 16, col, 0.8 * dimm)
            disc(c, *q, 3.5, TXT, dimm)
    for n, p in SRC.items():
        k = fd(t, 0.8, f=0.8)
        x, y = pr(p)
        hot = n in ("BeaconPath", "BeaconMat")
        q = k * (1 if t < 9.2 or hot else 0.4)
        disc(c, x, y, 7, (24, 29, 37), q)
        disc(c, x, y, 7, TXT if not (hot and e > 0) else RED, q, 2)
        T(c, x + 13, y - 12, n, 17, TXT, "Medium", q * 0.95)
    if e > 0:
        x, y = pr(SRC["BeaconPath"])
        X, Y = pr(SRC["BeaconMat"])
        mx, my = (x + X) / 2, (y + Y) / 2 - 20
        mx, my = mx - 20, my + 90
        panel(c, mx - 440, my - 40, mx - 10, my + 66, e * fd(t, 9.6), (48, 20, 20), (150, 60, 54))
        T(c, mx - 418, my - 28, "SFColor  →  SFFloat", 26, TXT, "Bold", fd(t, 9.6), mono=True)
        T(
            c,
            mx - 418,
            my + 14,
            "three numbers into a socket for one",
            20,
            (232, 190, 185),
            "Medium",
            fd(t, 9.6),
        )
        line(c, (mx - 10, my - 20), (mx + 18, my - 76), RED, 2, fd(t, 9.6))
    card(
        c,
        t,
        1.4,
        2,
        "Meaning",
        "Do the names refer to things\nthat fit each other?",
        "x3d_mcp semantic checks: types,\nnames, counts, units, inertia.",
        "Whether you meant it.",
        t1=d - 0.2,
    )
    cap(
        c,
        t,
        0.6,
        8.8,
        "Behind the shapes, X3D is a circuit.",
        f"{len(RT)} wires carry time, turns, places and button presses between nodes.",
    )
    cap(
        c,
        t,
        9.5,
        21.6,
        "Both names are real. The {r|wire} is nonsense.",
        "The warning lamp sends a colour to a socket that takes one number. The schema passed it.\nThe lamp never flashes, and nothing else looks different.",
    )
    cap(
        c,
        t,
        22.1,
        d - 0.3,
        "Grammar checks each word. Meaning checks each {m|pair}.",
        "A mistake that needs two places to see will always pass a check that looks at one.",
    )
    return c


# ------------------------------------------------------------------ 3 solid
CASTJ = None


def counts():
    r = re.search(
        r'coordIndex="([^"]*)" *>?<?',
        open("out/room.x3d").read()[open("out/room.x3d").read().index("CastingShape") :],
    ).group(1)
    f = []
    q = []
    for i in r.split():
        if i == "-1":
            f.append(q)
            q = []
        else:
            q.append(int(i))
    return (
        len({i for q in f for i in q}),
        len({tuple(sorted(e)) for q in f for e in zip(q, q[1:] + q[:1])}),
        len(f),
    )


VEF = counts()


@shot(43, "3 · Does the shape hold together?", 2.5)
def solid(t, d):
    global CASTJ
    CASTJ = CASTJ or J("out/pl/cast.json")["hole"]
    i = int(min(120, max(0, (t - 0.3) * 17)))
    im = cv2.imread(f"out/pl/cast-{i:03d}.png")[:, :, ::-1]
    im = LUT[cv2.resize(im, (1440, 1080), interpolation=cv2.INTER_CUBIC)]
    c = bg()
    x0 = -70
    s = ease((t - 8) / 3) * 0.9  # push in on the hole
    hp = np.array(CASTJ[i])[:, :2] * 1.2
    hc = hp.mean(0)
    z = 1 + s * 1.5
    M = np.array(
        [[z, 0, (1 - z) * hc[0] + s * (640 - hc[0]) + x0], [0, z, (1 - z) * hc[1] + s * (430 - hc[1])]],
        np.float32,
    )
    w_ = cv2.warpAffine(im, M, (1310, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_CONSTANT)
    f = np.clip((1310 - np.arange(1310)) / 200, 0, 1)[None, :, None]
    g = np.clip((YY[:, :1310] - 650) / 330, 0, 1)[..., None] * 0.88
    g = np.maximum(g, np.clip((130 - YY[:, :1310]) / 110, 0, 1)[..., None] * 0.75)
    c[:, :1310] = np.clip(w_ * f * (1 - g) + c[:, :1310] * (1 - f), 0, 255).astype(np.uint8)
    if t > 8.4:
        q = [(M[0, 0] * p[0] + M[0, 2], M[1, 1] * p[1] + M[1, 2]) for p in hp]
        k = fd(t, 8.6)
        poly(c, q, RED, 4, k, True)
        glow(c, *np.mean(q, 0), 120, RED, 0.3 * k)
        [disc(c, *p, 5, RED, k) for p in q]
    V, E, F = VEF
    yy = card(
        c,
        t,
        1.2,
        3,
        "Exact geometry",
        "Is every edge shared by exactly\ntwo faces? Which side is inside?",
        "Whole-number arithmetic.\nNo rounding anywhere.",
        "What the part is for.",
        t1=d - 0.2,
    )
    k = fd(t, 11.5, d - 0.2)
    panel(c, 1310, yy + 4, 1856, yy + 190, k)
    T(c, 1334, yy + 16, "EULER, 1752", 16, AMB, "Bold", k)
    T(c, 1334, yy + 44, f"V {V} − E {E} + F {F}", 27, TXT, "SemiBold", k, mono=False)
    T(c, 1334, yy + 86, f"= {{m|{V - E + F}}}   so two handles", 27, TXT, "SemiBold", fd(t, 13, d - 0.2))
    T(
        c,
        1334,
        yy + 132,
        f"one face gone: {{r|{V - E + F - 1}}}   no closed solid is odd",
        23,
        TXT,
        "SemiBold",
        fd(t, 15, d - 0.2),
    )
    cap(
        c,
        t,
        0.6,
        8.2,
        "A pump housing, ready to print.",
        f"{F:,} triangles. From the front it is perfect.".replace(",", " "),
    )
    cap(
        c,
        t,
        8.8,
        19.8,
        "Underneath, one triangle is {r|missing}.",
        "Three open edges out of %s. It has no inside, so it has no volume, no mass and no print."
        % f"{E:,}".replace(",", " "),
    )
    cap(
        c,
        t,
        20.3,
        31,
        "Counting corners, edges and faces tells you how many holes it has.",
        "V − E + F = 2 − 2 × handles. The file claims two handles, and the count agrees.\nThat is a claim about the whole shape, checked without looking at it.",
    )
    cap(
        c,
        t,
        31.5,
        d - 0.3,
        "Physics, CAD, 3D printing and collision all assume a closed skin.",
        "It is the first question to ask of any generated mesh, and the quickest to answer.",
    )
    return c


OR = np.load("out/orient.npz")


@shot(33, "3 · Does the shape hold together?", 2.5)
def orient(t, d):
    c = bg()
    n = 256
    s = 720
    y0 = 128
    k1 = int(256 * ease((t - 1.5) / 4))
    pal = {1: (236, 150, 70), 0: (250, 240, 215), -1: (52, 104, 190)}

    def im(a, k):
        o = np.zeros((n, n, 3), np.uint8) + np.array((22, 27, 35), np.uint8)
        m = a[::-1]
        for v, col in pal.items():
            o[m == v] = col
        o[k:] = (22, 27, 35)
        return cv2.resize(o, (s, s), interpolation=cv2.INTER_NEAREST)

    a = fd(t, 0.4, d - 0.2)
    for x, arr, k, h, tt in (
        (64, OR["f"], k1, "Ordinary computer numbers", 0.4),
        (840, OR["ex"], int(256 * ease((t - 12.4) / 2)), "Exact numbers", 12),
    ):
        q = fd(t, tt, d - 0.2)
        panel(c, x, y0, x + s, y0 + s, fd(t, 0.4, d - 0.2))
        if q > 0:
            r = c[y0 : y0 + s, x : x + s]
            r[:] = cv2.addWeighted(im(arr, k), q, r, 1 - q, 0)
            T(c, x, y0 - 46, h, 25, TXT, "SemiBold", q)
    x = 1600
    k = fd(t, 2, d - 0.2)
    T(c, x, 132, "THE QUESTION", 16, AMB, "Bold", k)
    [
        T(c, x, 160 + i * 32, l, 23, TXT, "Medium", k)
        for i, l in enumerate(("Which side of the", "line is this point?"))
    ]
    for i, (col, l) in enumerate(
        (((236, 150, 70), "left"), ((250, 240, 215), "on the line"), ((52, 104, 190), "right"))
    ):
        rect(c, x, 250 + i * 38, x + 24, 274 + i * 38, col, k)
        T(c, x + 38, 246 + i * 38, l, 22, TXT, "Medium", k)
    k = fd(t, 7, d - 0.2)
    T(c, x, 400, "65 536", 44, TXT, "Bold", k)
    T(c, x, 452, "points asked, one", 21, DIM, "Medium", k)
    T(c, x, 480, "grid step apart", 21, DIM, "Medium", k)
    T(c, x, 540, "11 972", 44, RED, "Bold", fd(t, 8.5, d - 0.2))
    T(c, x, 592, "wrong: 18.3 %", 21, DIM, "Medium", fd(t, 8.5, d - 0.2))
    T(c, x, 650, "672", 44, RED, "Bold", fd(t, 10, d - 0.2))
    T(c, x, 702, "on the opposite side", 21, DIM, "Medium", fd(t, 10, d - 0.2))
    cap(
        c,
        t,
        0.8,
        11.6,
        "Even “which side?” can be answered wrong.",
        "Every mesh, cut and collision rests on the sign of this one small sum. Computers round it.",
        y=900,
        sz=42,
    )
    cap(
        c,
        t,
        12.1,
        22.6,
        "Same formula, exact numbers. The noise {m|disappears}.",
        "A pattern that looked like geometry was arithmetic.",
        y=900,
        sz=42,
    )
    cap(
        c,
        t,
        23.1,
        d - 0.3,
        "Spend exact arithmetic where a sign decides something.",
        "Lengths may be rounded. Decisions may not. Shewchuk showed in 1997 how to pay only when it is close.",
        y=900,
        sz=42,
    )
    return c


# ------------------------------------------------------------------ 4 order
RUL = [
    ("enter", "always", "count one in"),
    ("leave", "always", "count one out"),
    ("open", "always", "stop, forget the reset"),
    ("close", "always", "the door is shut"),
    ("reset", "nobody counted inside", "cleared"),
    ("start", "shut, cleared, nobody inside", "run"),
]


@shot(29, "4 · Is it safe in every order?", 3.5)
def order_a(t, d):
    c, P = framed("people-0")
    yy = card(
        c,
        t,
        1.0,
        4,
        "Every order",
        "Can any sequence of events\nreach a bad state?",
        "A model checker visits every state.\nThen Lean proves it for all time.",
        "Events nobody put in the model.",
        t1=d - 0.2,
    )
    k = fd(t, 3.4, d - 0.2)
    h = 52 + len(RUL) * 33
    panel(c, 1310, yy + 4, 1856, yy + h + 8, k)
    T(c, 1334, yy + 14, "THE CONTROLLER, AS WRITTEN IN THE FILE", 16, AMB, "Bold", k)
    for i, (e, g, f) in enumerate(RUL):
        q = fd(t, 3.8 + i * 0.35, d - 0.2)
        T(c, 1334, yy + 42 + i * 33, e, 20, MINT, "SemiBold", q)
        T(c, 1410, yy + 42 + i * 33, g if g != "always" else "", 20, DIM, "Medium", q)
        T(c, 1836, yy + 42 + i * 33, f, 20, TXT, "Medium", q, "r")
    cap(
        c,
        t,
        0.6,
        9.4,
        "One rule matters: never run with a person inside.",
        "Reset and start are pressed outside. A mat counts who steps in and out. The door has a switch.",
    )
    cap(
        c,
        t,
        9.9,
        18.8,
        "We clicked at random for {a|200 000} moments. No accident.",
        "Door, mat, reset, start, in any mixture, up to three at the same instant.",
    )
    cap(
        c,
        t,
        19.3,
        d - 0.3,
        "So it is safe?",
        "Every one of those moments handled its events in the order the file lists its wires.",
    )
    return c


@shot(16, "4 · Is it safe in every order?", 3.5)
def order_q(t, d):
    c = bg()
    T(
        c,
        W / 2,
        300,
        "“The order in which the events are applied",
        56,
        TXT,
        "SemiBold",
        fd(t, 0.4, d - 0.3),
        "c",
    )
    T(c, W / 2, 380, "is {a|not considered significant}.”", 56, TXT, "SemiBold", fd(t, 1.2, d - 0.3), "c")
    T(
        c,
        W / 2,
        486,
        "ISO/IEC 19775-1, X3D 4.0, clause 4.4.8.3, on events that share a timestamp",
        25,
        DIM,
        "Medium",
        fd(t, 2, d - 0.3),
        "c",
    )
    T(
        c,
        W / 2,
        660,
        "The standard leaves the order open. A browser may choose any.",
        34,
        TXT,
        "Medium",
        fd(t, 6, d - 0.3),
        "c",
    )
    T(
        c,
        W / 2,
        716,
        "So a scene is only safe if it is safe in {m|all} of them.",
        34,
        TXT,
        "Medium",
        fd(t, 8, d - 0.3),
        "c",
    )
    return c


import witness_lite as WL

GR = {v: WL.graph(v) for v in ("v2", "v3")}


def drawgraph(c, g, t, cx, cy, sc, grow, rot, a=1, focus=None, red=0.0):
    N, E, pos, dep, bad, tr = g
    cs, sn = math.cos(rot), math.sin(rot)
    q = {}
    for n in N:
        x, y, z = pos[n]
        X, Z = x * cs - z * sn, x * sn + z * cs
        k = 3.6 / (3.6 + Z)
        q[n] = (cx + X * k * sc, cy - y * k * sc, k)
    te = (
        [
            tuple(e)
            for e in zip([s for _, s in tr][:-1] if 0 else [N[0]] + [s for _, s in tr], [s for _, s in tr])
        ]
        if tr
        else []
    )
    for u, v in E:
        if u == v or dep[v] > grow or dep[u] > grow:
            continue
        hot = (u, v) in te and red > 0
        b = q[u][2] * q[v][2] * 0.5
        line(
            c,
            q[u][:2],
            q[v][:2],
            RED if hot else (118, 132, 150),
            4 if hot else 1,
            a * (1 if hot else 0.5 if red <= 0 else 0.22),
        )
    for n in sorted(N, key=lambda n: q[n][2]):
        if dep[n] > grow:
            continue
        x, y, k = q[n]
        run, ppl = n[3], n[1]
        col = RED if run and ppl else MINT if run else AMB if ppl else BLU
        r = 15 * k * (1.35 if n == bad and red > 0 else 1)
        kk = a * out3((grow - dep[n] + 0.0) * 2 + 0.2)
        glow(c, x, y, r * 3.2, col, 0.32 * kk)
        disc(c, x, y, r, tuple(int(v * 0.55) for v in col), kk)
        disc(c, x - r * 0.12, y - r * 0.14, r * 0.8, col, kk)
        disc(c, x - r * 0.35, y - r * 0.4, r * 0.24, (255, 255, 255), kk * 0.8)
    return q


STEP = [
    ("people-0", "The door is shut. Everybody is outside.", ""),
    (
        "people-1",
        "The door opens, and reset is pressed.",
        "Nobody is inside, so the controller is satisfied.",
    ),
    (
        "people-2",
        "Then three things in {a|one instant}: shut, start, step in.",
        "Start is handled before the mat. The controller still counts nobody.",
    ),
    (
        "people-4",
        "The robot is {r|running with a person inside}.",
        "Two moments. Two hundred thousand random ones never came here.",
    ),
]


@shot(46, "4 · Is it safe in every order?", 3.5)
def order_b(t, d):
    g = GR["v2"]
    tt = t - 15
    if tt < 0:
        c = bg()
        q = drawgraph(c, g, t, 760, 470, 330, out3(t / 6) * 4.2 - 0.2, t * 0.16, fd(t, 0.1))
        x = 1310
        yy = 150
        for i, (col, l) in enumerate(
            (
                (BLU, "nobody inside, robot still"),
                (AMB, "someone inside, robot still"),
                (MINT, "robot running, nobody inside"),
                (RED, "robot running, someone inside"),
            )
        ):
            k = fd(t, 1 + i * 0.5)
            lamp(c, x + 10, yy + i * 44 + 16, 8, col, k)
            T(c, x + 36, yy + i * 44, l, 24, TXT, "Medium", k)
        k = fd(t, 4)
        T(c, x, 380, "15", 84, TXT, "Bold", k)
        T(c, x + 130, 412, "states it can ever be in", 24, DIM, "Medium", k)
        T(c, x, 480, "425", 84, TXT, "Bold", fd(t, 5))
        T(c, x + 190, 512, "ways to move between them", 24, DIM, "Medium", fd(t, 5))
        T(c, x, 580, "1", 84, RED, "Bold", fd(t, 7))
        T(c, x + 70, 612, "that must never happen", 24, DIM, "Medium", fd(t, 7))
        cap(
            c,
            t,
            0.8,
            7.4,
            "Do not play it. {m|Visit} it.",
            "From the start, try every set of events, in every order, and see where each one leads.",
        )
        cap(
            c,
            t,
            7.9,
            14.6,
            "One of the fifteen is {r|red}.",
            "The checker also hands over the shortest way to get there.",
        )
        if t > 7:
            drawgraph(c, g, t, 760, 470, 330, 4, t * 0.16, fd(t, 7), red=1)
        return c
    seg = [0, 6, 13.5, 21.5, 31]
    i = max(j for j in range(4) if tt >= seg[j])
    u = tt - seg[i]
    c, P = framed(STEP[i][0])
    if i and u < 0.5:
        c = cv2.addWeighted(c, ease(u / 0.5), framed(STEP[i - 1][0])[0], 1 - ease(u / 0.5), 0)
    PP = PL("people")["pts"]
    if i == 3:
        x, y = P((1104, 284))
        k = 0.5 + 0.5 * math.sin(u * 7)
        disc(c, x, y, 46, RED, 0.6 + 0.4 * k, 4)
        glow(c, x, y, 110, RED, 0.25 + 0.15 * k)
    if i == 1:
        x, y = P(PP["reset"])
        disc(c, x, y, 28, AMB, fd(u, 0.8), 4)
    panel(c, 1310, 110, 1856, 600, 1)
    T(c, 1334, 126, "THE COUNTEREXAMPLE", 16, AMB, "Bold")
    drawgraph(c, g, t, 1583, 370, 150, 9, t * 0.16, 1, red=1)
    L = [("moment 1", "open, reset"), ("moment 2", "close, start, enter")]
    for j, (m, s) in enumerate(L):
        k = fd(tt, seg[j + 1] + 0.3)
        panel(c, 1310, 620 + j * 76, 1856, 684 + j * 76, k)
        T(c, 1334, 634 + j * 76, m, 22, DIM, "Medium", k)
        T(c, 1480, 634 + j * 76, s, 24, TXT if j == 0 else RED, "SemiBold", k, mono=True)
    cap(c, u, 0.1, seg[i + 1] - seg[i] - 0.15 if i < 3 else 9.4, STEP[i][1], STEP[i][2])
    return c


LEAN = [
    "def step (s : S) : Ev → S",
    "  | .enter => { s with occ := s.occ + 1,",
    "                run := false, cleared := false }",
    "  | …",
    "",
    "def Safe (s : S) := s.run = true → s.occ = 0",
    "",
    "theorem always_safe (es : List Ev) :",
    "    Safe (es.foldl step init)",
]


@shot(44, "4 · Is it safe in every order?", 3.5)
def order_c(t, d):
    c = bg()
    g = GR["v3"]
    a = fd(t, 0.1, d - 0.2)
    drawgraph(c, g, t, 1500, 360, 235, ease(t / 3) * 5, t * 0.16, a)
    T(c, 1500, 640, "10 states. None is red.", 26, TXT, "SemiBold", fd(t, 3, d - 0.2), "c")
    k = fd(t, 1.2, d - 0.2)
    panel(c, 64, 120, 1130, 640, k)
    T(c, 92, 134, "Interlock.lean", 18, DIM, "Medium", k)
    n = (t - 1.6) * 70
    for i, l in enumerate(LEAN):
        if n <= 0:
            break
        s = l[: int(n)]
        n -= len(l)
        s = re.sub(r"^(def|theorem|structure)", lambda m: "{v|" + m.group(1) + "}", s) if len(s) > 8 else s
        T(c, 96, 172 + i * 42, s, 26, (212, 218, 226), "Medium", k, mono=True)
    q = fd(t, 9.5, d - 0.2)
    T(
        c,
        96,
        574,
        "{m|✓}  accepted by Lean 4.33. No sorry. Z3 agrees.".replace("{m|✓}  ", ""),
        24,
        MINT,
        "SemiBold",
        q,
    )
    cap(
        c,
        t,
        0.6,
        9.0,
        "The mend is one line: stepping in always {m|stops} the robot.",
        "Not “that cannot happen now”. Always. The order no longer matters.",
    )
    cap(
        c,
        t,
        9.5,
        20.6,
        "“For {v|any list} of events” has no last page.",
        "Any number of people, any number of years. The checker counted states. The proof does not count.",
    )
    cap(
        c,
        t,
        21.1,
        32.6,
        "But a robot that never runs is {a|perfectly safe}.",
        "Safety says nothing bad happens. You must also ask that something good still can.\nOf 30 copies with broken logic, some passed as safe only because they had stopped working.",
    )
    cap(
        c,
        t,
        33.1,
        d - 0.3,
        "Ask for both: never harmful, and always able to {m|start again}.",
        "Level doors, lifts, quests, checkouts: a game that locks you out forever is this same fault.",
    )
    return c


# ------------------------------------------------------------------ 5 motion
MC = Cam((2.55, 1.62, 0.95), (1.36, 0.98, -0.3), 40)


@shot(37, "5 · Is it safe between the frames?", 4.5)
def motion_a(t, d):
    fr = [118, 119, 120, 121, 122, 123]
    J_ = PL("mast")["tip"]
    tip = {round(r[0], 4): r[1:] for r in J_}
    if t < 13:
        i = min(5, max(0, int((t - 1.2) / 1.5))) if t < 10.2 else 2 + (int((t - 10.2) / 0.7) % 2)
        c = plate(f"mast-{fr[i]}", "btr").copy()
        T(c, 64, 96, f"frame {fr[i]}", 30, TXT, "SemiBold", fd(t, 0.8))
        T(c, 232, 100, f"{fr[i] / 60:.4f} s", 24, DIM, "Medium", fd(t, 0.8), mono=True)
        gp = {120: 5.6, 121: 14.6}.get(fr[i])
        if gp:
            k = fd(t, 2)
            T(c, 64, 140, f"gap {gp} mm: {{m|clear}}", 30, TXT, "SemiBold", k)
    else:
        u = min(1, (t - 13.2) / 9)
        u = max(0, u)
        s = 1.990 + u * 0.036
        i = int(round(u * 47))
        c = plate("mast-120", "btr").copy()
        paste(c, f"slow-{i:02d}", (110, 10), "btr")
        panel(c, 44, 88, 330, 208, 1)
        T(c, 64, 96, f"{s:.4f} s", 44, TXT, "Bold", 1, mono=True)
        hit = 2.0011 <= s <= 2.0140
        T(c, 64, 160, "{r|touching}" if hit else "clear", 30, MINT, "SemiBold")
        x0, x1, y = 64, 1130, 820
        q = fd(t, 13.4)
        line(c, (x0, y), (x1, y), (120, 130, 144), 2, q)
        f = lambda z: x0 + (z - 1.990) / 0.036 * (x1 - x0)
        rect(c, f(2.0011), y - 9, f(2.0140), y + 9, RED, q * 0.9)
        for z, l in ((2.0, "frame 120"), (121 / 60, "frame 121")):
            line(c, (f(z), y - 22), (f(z), y + 22), TXT, 3, q)
            T(c, f(z), y - 58, l, 20, TXT, "SemiBold", q, "c")
        disc(c, f(s), y, 9, AMB, q)
        if hit:
            p = MC((1.416, 1.05, -0.326))
            P_ = tip.get(round(round((s - 1.9) / 0.0005) * 0.0005 + 1.9, 4))
            glow(c, p[0], p[1] if not P_ else (P_[0][1] + P_[1][1]) / 2, 120, RED, 0.45)
    card(
        c,
        t,
        1.0,
        5,
        "Every instant",
        "Is there any moment, not only\nany frame, when it touches?",
        "A speed limit on the arm turns\neach gap into a stretch of time.",
        "A mast nobody drew.",
        t1=d - 0.2,
    )
    cap(
        c,
        t,
        0.6,
        5.8,
        "The arm swings its tool past a thin sensor mast.",
        "Its tool moves at 5.7 metres a second.",
    )
    cap(
        c,
        t,
        6.2,
        12.8,
        "Checked 60 times a second, it is {m|always clear}.",
        "5.6 mm at frame 120. 14.6 mm at frame 121. Every frame of the loop passes.",
    )
    cap(
        c,
        t,
        13.2,
        23.6,
        "Between them it hits the mast for {r|13 milliseconds}.",
        "The tool goes straight through a steel mast, and is out again before anybody looks.",
    )
    cap(
        c,
        t,
        24.1,
        d - 0.3,
        "Checking more often only makes the gaps {a|smaller}.",
        "Bullets through walls, ghosts through floors: games call this tunnelling. A finer step moves the problem.\nWhat you want is a check with no gaps in it at all.",
    )
    return c


@shot(27, "5 · Is it safe between the frames?", 4.5)
def drums(t, d):
    c = plate("drum-old", "btr").copy()
    x, y = DR
    k = fd(t, 2.2, d - 0.2)
    disc(c, x, y, 92, RED, k, 4)
    glow(c, x, y, 150, RED, 0.22 * k)
    T(c, 64, 96, "frame 120 of our first version", 30, TXT, "SemiBold", fd(t, 0.6, d - 0.2))
    x = 1310
    T(c, x, 120, "What the check knew", 34, TXT, "SemiBold", fd(t, 3, d - 0.2))
    q = fd(t, 3.4, d - 0.2)
    panel(c, x, 180, 1856, 400, q)
    for i, (l, a_, b_, cb) in enumerate(
        (
            ("the bars and the tool", "modelled", "modelled", MINT),
            ("the joint drums", "{r|forgotten}", "modelled", MINT),
            ("gap at frame 120", "“clear”", "5.6 mm", TXT),
            ("the same, from the mesh", "{r|touching}", "5.6 mm", MINT),
        )
    ):
        yy = 194 + i * 50
        T(c, x + 20, yy, l, 21, DIM, "Medium", q)
        T(c, x + 400, yy, a_, 21, TXT, "SemiBold", q, "r")
        T(c, x + 526, yy, b_, 21, cb, "SemiBold", fd(t, 10, d - 0.2), "r")
    T(c, x + 400, 412, "before", 18, DIM, "Medium", q, "r")
    T(c, x + 526, 412, "now", 18, DIM, "Medium", fd(t, 10, d - 0.2), "r")
    cap(
        c,
        t,
        0.5,
        9.3,
        "While making this film, the picture caught the {r|check}.",
        "The check said clear. The render showed the wrist joint cutting into the mast.\nWe had modelled the bars of the arm and forgotten the drums at its joints.",
    )
    cap(
        c,
        t,
        9.8,
        18.4,
        "We added the joints, changed the path, and measured {m|twice}.",
        "Once with the simple shapes of the check, once with the triangles you see. They agree to 0.1 mm.",
    )
    cap(
        c,
        t,
        18.9,
        d - 0.3,
        "A proof is only true of what you {a|modelled}.",
        "So keep one witness that looks at the real thing. Two models of the arm, made apart, can check each other.",
    )
    return c


DR = (1010, 170)
CC, CL = np.load("out/cert-clash.npz"), np.load("out/cert-clear.npz")
CS = np.load("out/cspace.npz")


@functools.lru_cache(1)
def csmap():
    s = 600
    w_, h_ = int(3.0 * s * 0.61), int(1.6 * s * 0.61)
    k = w_ / 3.0
    im = np.zeros((h_ * 2, w_ * 2, 3), np.uint8)
    q = CS["q"]
    q = q[np.argsort(-q[:, 2])]
    for y, sg, h, v, g in q:
        x0, y0, x1, y1 = (
            (y + 1.4) * k * 2,
            (sg + 1.25) * k * 2,
            (y + h + 1.4) * k * 2,
            (sg + h + 1.25) * k * 2,
        )
        col = (36, 112, 92) if v > 0 else (196, 58, 50) if v < 0 else (247, 184, 78)
        u = min(1, max(0, g / 0.9))
        col = tuple(int(a * (0.55 + 0.75 * u)) for a in col) if v > 0 else col
        cv2.rectangle(im, (int(x0), int(y0)), (int(x1), int(y1)), col, -1)
        if h > 0.012:
            cv2.rectangle(im, (int(x0), int(y0)), (int(x1), int(y1)), (12, 30, 30), 1)
    return cv2.resize(im[::-1], (w_, h_), interpolation=cv2.INTER_AREA), k


@shot(41, "5 · Is it safe between the frames?", 4.5)
def motion_b(t, d):
    c = bg()
    a = fd(t, 0.2, 17.8)
    if a > 0:
        T(
            c,
            64,
            96,
            "If the gap is {m|g} and nothing on the arm can move faster than {b|V},",
            36,
            TXT,
            "SemiBold",
            a,
        )
        T(
            c,
            64,
            146,
            "then for {m|g} / {b|V} seconds either side it {m|cannot} touch.",
            36,
            TXT,
            "SemiBold",
            fd(t, 1.6, 17.8),
        )
        x0, x1, y0, y1 = 100, 1820, 300, 780
        S = CL["seg"]
        tm, g = CL["t"], CL["g"]
        X = lambda s: x0 + s / 6 * (x1 - x0)
        Y = lambda v: y1 - v / 1.7 * (y1 - y0)
        graph(c, x0, y0, x1, y1, a, "time around the 6 s loop", "gap between arm and mast, metres")
        n = int(len(S) * ease((t - 4) / 6))
        for i, (s0, s1, v) in enumerate(S[:n]):
            m = (s0 + s1) / 2
            fill(
                c,
                [(X(s0) + 1, y1), (X(s0) + 1, Y(v) - 0), (X(s1) - 1, Y(v)), (X(s1) - 1, y1)],
                (44, 130, 104) if i % 2 else (56, 154, 122),
                0.55 * a,
            )
            disc(c, X(m), Y(v), 5, MINT, a)
        k = int(6000 * ease((t - 2) / 2.5))
        poly(
            c, np.stack([x0 + tm[:k:12] / 6 * (x1 - x0), y1 - g[:k:12] / 1.7 * (y1 - y0)], 1), TXT, 3, a
        ) if k > 40 else None
        T(c, x1, y0 - 40, f"{n} stretches of time", 26, MINT, "SemiBold", fd(t, 4.2, 17.8), "r")
    cap(
        c,
        t,
        3.4,
        17.6,
        "{m|21 looks} cover all 6 seconds. There is no in-between left.",
        "Look once, step as far as the gap allows, look again. The new path is certified, not sampled.\nThe old path was refused after 9 looks.",
    )
    b = fd(t, 18.2, d - 0.2)
    if b > 0:
        im, k = csmap()
        x0, y0 = 64, 110
        h_, w_ = im.shape[:2]
        r = c[y0 : y0 + h_, x0 : x0 + w_]
        e = int(w_ * ease((t - 18.4) / 3))
        m = im.copy()
        m[:, e:] = (20, 25, 32)
        r[:] = cv2.addWeighted(m, b, r, 1 - b, 0)
        f = lambda q: (x0 + (q[0] + 1.4) * k, y0 + h_ - (q[1] + 1.25) * k)
        p = f((0.2266, -0.4923))
        q = fd(t, 23, d - 0.2)
        disc(c, *p, 16, TXT, q, 3)
        T(c, p[0] + 26, p[1] - 16, "the hit", 22, TXT, "SemiBold", q)
        T(c, x0, y0 + h_ + 10, "turn of the base  →", 20, DIM, "Medium", b)
        T(c, x0 + w_, y0 + h_ + 10, "10 959 squares", 20, DIM, "Medium", b, "r")
        x = 1240
        T(c, x, 110, "The same idea in the space of poses", 32, TXT, "SemiBold", b)
        T(c, x, 156, "left to right: the base turns", 22, DIM, "Medium", b)
        T(c, x, 186, "bottom to top: the shoulder tilts", 22, DIM, "Medium", b)
        T(c, x, 216, "elbow and wrist held as at the hit", 22, DIM, "Medium", b)
        for i, (col, v, l) in enumerate(
            (
                (MINT, "98.0 %", "proved clear"),
                (RED, "1.9 %", "proved touching"),
                (AMB, "0.2 %", "not decided yet"),
            )
        ):
            kk = fd(t, 20.5 + i * 0.8, d - 0.2)
            rect(c, x, 290 + i * 76, x + 8, 350 + i * 76, col, kk)
            T(c, x + 30, 286 + i * 76, v, 46, TXT, "Bold", kk)
            T(c, x + 210, 302 + i * 76, l, 26, DIM, "Medium", kk)
        kk = fd(t, 24.5, d - 0.2)
        panel(c, x, 540, 1856, 770, kk)
        T(c, x + 24, 554, "WHERE THE FIELD IS", 16, AMB, "Bold", kk)
        for i, l in enumerate(
            (
                "A two-armed robot library, 29 tasks.",
                "The usual planner returned {r|18 paths that hit}",
                "and called every one of them a success.",
                "Certified planner: 15 proved, 14 refused, {m|0 wrong}.",
            )
        ):
            T(c, x + 24, 582 + i * 36, l, 22, TXT, "Medium", kk)
        T(c, x + 24, 732, "Xie and Alanwar, TU Munich, 2026", 17, DIM, "Medium", kk)
        cap(
            c,
            t,
            18.6,
            29.6,
            "A square is green only if {m|every point in it} is clear.",
            "Big squares where there is room. Small ones only along the edge, where the question is hard.",
        )
        cap(
            c,
            t,
            30.1,
            d - 0.3,
            "“I don’t know” is an {a|honest} third answer.",
            "A check that can only say yes or no has to guess at the edge.",
        )
        return c
    return c


# ------------------------------------------------------------------ 6 solver
SV = J("out/solver.json")
import fem


@functools.lru_cache(8)
def bmesh(n, bug):
    P, Q, id_, u, w_ = fem.bracket(n, bug)
    return P, Q, fem.vm(P, Q, u) / 1e6, u, w_ * 1e3


CM = cv2.applyColorMap(np.arange(256, dtype=np.uint8)[:, None], cv2.COLORMAP_INFERNO)[:, 0, ::-1]


def bdraw(c, n, bug, x, y, s, amp, a, edges=True):
    P, Q, v, u, w_ = bmesh(n, bug)
    X = P + u * amp
    X = np.stack([x + X[:, 0] * s, y - X[:, 1] * s], 1)
    lo = c[max(0, int(y - 30)) : int(y + 0.24 * s + amp * 0.0006 * s), max(0, int(x - 8)) : int(x + 0.62 * s)]
    o = lo.copy()
    off = np.array([max(0, int(x - 8)), max(0, int(y - 30))])
    for q, k in zip(Q, v):
        cv2.fillConvexPoly(
            o,
            np.round((X[q] - off) * 16).astype(np.int32),
            CM[int(np.clip(k / 62 * 235 + 18, 0, 255))].tolist(),
            cv2.LINE_AA,
            4,
        )
    if edges:
        cv2.polylines(
            o, list(np.round((X[Q] - off) * 16).astype(np.int32)), True, (20, 16, 24), 1, cv2.LINE_AA, 4
        )
    cv2.addWeighted(o, a, lo, 1 - a, 0, lo)


@shot(31, "6 · Are the sums right?", 5.5)
def solver_a(t, d):
    if t < 7.5:
        c = plate("shelf", "br").copy()
        c, P = zoom(c, 1 + 0.03 * t / 7.5, 900, 500)
        p = P(PL("shelf")["pts"]["tip"])
        k = fd(t, 2.2)
        T(c, p[0] + 60, p[1] + 62, "0.503 mm, says the file", 26, TXT, "SemiBold", k)
        line(c, p, (p[0] + 54, p[1] + 70), AMB, 2, k)
        cap(
            c,
            t,
            0.5,
            7.3,
            "A steel bracket carries 20 kilonewtons. How far does its tip sink?",
            "Two tonnes on a shelf. Half a millimetre, more or less.",
        )
    else:
        c = bg()
        u = t - 7.5
        amp = ease(u / 2) * 220
        for i, (b, l, v, s) in enumerate(
            (
                (None, "Program A", "0.522 mm", "as it should be"),
                ("load", "Program B", "0.514 mm", "reads the load at the wrong point"),
                ("shear", "Program C", "0.521 mm", "shear stiffness 4 % too high"),
            )
        ):
            x = 64 + i * 410
            a = fd(t, 7.7 + i * 0.5, d - 0.2)
            bdraw(c, 16, b, x, 330, 640, amp, a, True)
            T(c, x, 226, l, 30, TXT, "SemiBold", a)
            T(c, x, 590, v, 44, TXT, "Bold", a)
            T(c, x, 650, s if t > 16.5 else "", 21, MINT if i == 0 else RED, "SemiBold", fd(t, 16.6, d - 0.2))
        cap(
            c,
            t,
            7.9,
            16.0,
            "Three programs, one bracket, the same picture.",
            "Colour is stress. Bending is drawn 220 times too large. The three differ by less than 2 %.",
        )
        cap(
            c,
            t,
            16.5,
            23.6,
            "Two of them have a {r|bug}. Would you have noticed?",
            "Nothing crashed. The answers are plausible. Nobody knows the true one, so nobody can object.",
        )
        cap(
            c,
            t,
            24.1,
            d - 0.3,
            "So first ask them a question whose answer you {m|wrote yourself}.",
            "Invent the answer. Work out which load would cause it. Feed that load in, and see what comes back.",
        )
    card(
        c,
        t,
        1.2,
        6,
        "The sums",
        "Does the program solve the\nequations it says it solves?",
        "A made-up answer, and the rate at\nwhich the error shrinks.",
        "Whether they are the right\nequations.",
        t1=d - 0.2,
    )
    return c


@shot(42, "6 · Are the sums right?", 5.5)
def solver_b(t, d):
    c = bg()
    x0, x1, y0, y1 = 130, 1150, 150, 770
    a = fd(t, 0.2, 28.6)
    N = [4, 8, 16, 32, 64, 128]
    X = lambda n: x0 + 60 + (math.log2(n) - 2) / 5 * (x1 - x0 - 110)
    Y = lambda e: y1 - 20 - (math.log10(e) + 4.8) / 3.8 * (y1 - y0 - 30)
    if a > 0:
        graph(c, x0, y0, x1, y1, a, "elements along one side", "error against the answer we wrote")
        [T(c, X(n), y1 + 8, str(n), 20, DIM, "Medium", a, "c") for n in N]
        for i, (k, col, l, s) in enumerate(
            (
                ("None", MINT, "A", "÷ 4 at every step"),
                ("sample", AMB, "B", "÷ 2 at every step"),
                ("shear", RED, "C", "then it stops"),
            )
        ):
            e = SV["mms"][k]
            m = ease((t - (1.5 if i < 3 else 0) - (0)) / 5) * 5
            pts = [(X(n), Y(v)) for n, v in zip(N, e)]
            j = int(m)
            Q = pts[: j + 1] + ([tuple(lerp(np.array(pts[j]), np.array(pts[j + 1]), m - j))] if j < 5 else [])
            poly(c, Q, col, 4, a)
            [disc(c, *p, 7, col, a) for p in pts[: j + 1]]
            q = fd(t, 6.8 + i * 0.4, 28.6)
            T(
                c,
                pts[-1][0] + 16,
                pts[-1][1] - 22 + (-14 if l == "C" else 14 if l == "B" else 0),
                l,
                30,
                col,
                "Bold",
                q,
            )
        x = 1240
        for i, (l, o, s, w_, col) in enumerate(
            (
                ("A", "2.00", "right: this method promises 2", "error 0.00002", MINT),
                ("B", "1.05", "one order lost: the load bug", "error 0.001", AMB),
                ("C", "0.06", "stuck: converging to a wrong answer", "error 0.0014", RED),
            )
        ):
            y = 150 + i * 150
            q = fd(t, 8 + i * 1.2, 28.6)
            panel(c, x, y, 1856, y + 132, q)
            rect(c, x, y + 10, x + 5, y + 122, col, q)
            T(c, x + 26, y + 14, l, 58, col, "Bold", q)
            T(c, x + 100, y + 18, f"order {o}", 36, TXT, "Bold", q)
            T(c, x + 100, y + 68, s, 22, (200, 206, 214), "Medium", q)
        q = fd(t, 19, 28.6)
        rect(c, X(4) - 26, y0 + 10, X(8) + 26, y1, (255, 255, 255), 0.07 * q)
        T(c, (X(4) + X(8)) / 2, y1 - 60, "here A and C agree", 22, TXT, "SemiBold", q, "c")
    cap(
        c,
        t,
        0.6,
        7.2,
        "Do not ask how small the error is. Ask how fast it {m|shrinks}.",
        "Halve the elements. A sound program of this kind must cut its error to a quarter.",
    )
    cap(
        c,
        t,
        7.7,
        18.2,
        "The bugs cannot hide from the {a|slope}.",
        "B still gets better, but too slowly. C gets better for a while, then settles on a wrong answer.",
    )
    cap(
        c,
        t,
        18.7,
        28.4,
        "On a coarse mesh, the worst bug is {r|invisible}.",
        "2.2 % against 2.3 % at four elements. A test on one small case would have passed them both.",
    )
    b = fd(t, 29, d - 0.2)
    if b > 0:
        B = SV["br"]["None"]
        g = SV["gci"]
        x0, x1, y0, y1 = 130, 1150, 150, 770
        graph(c, x0, y0, x1, y1, b, "elements through the depth", "tip deflection, mm")
        n = [8, 16, 32, 64]
        X = lambda i: x0 + 150 + i * 250
        Y = lambda v: y1 - (v - 0.502) / 0.030 * (y1 - y0)
        r = SV["ref"]
        line(c, (x0, Y(r)), (x1, Y(r)), MINT, 2, b * 0.8)
        T(c, x1 - 6, Y(r) - 36, f"{r:.4f}", 22, MINT, "SemiBold", b, "r")
        for i in range(4):
            v = B[i + 2]
            e = g[i][1]
            q = fd(t, 29.6 + i * 0.7, d - 0.2)
            xx = X(i)
            y_a, y_b = max(y0, Y(v + e)), min(y1, Y(v - e))
            line(c, (xx, y_a), (xx, y_b), BLU, 3, q)
            [line(c, (xx - 14, yy), (xx + 14, yy), BLU, 3, q) for yy in (y_a, y_b)]
            disc(c, xx, Y(v), 9, TXT, q)
            T(c, xx, y1 + 8, str(n[i]), 20, DIM, "Medium", b, "c")
        x = 1240
        T(c, x, 150, "A number with its own error bar", 34, TXT, "SemiBold", b)
        [
            T(c, x, 206 + i * 36, l, 24, (200, 206, 214), "Medium", b)
            for i, l in enumerate(
                (
                    "Nobody knows the exact answer for the real",
                    "bracket. Three meshes are enough to say how",
                    "far off the last one can be (Roache, 1994).",
                )
            )
        ]
        q = fd(t, 32.5, d - 0.2)
        T(c, x, 360, "0.5228 ± 0.0002 mm", 46, MINT, "Bold", q)
        q = fd(t, 34, d - 0.2)
        panel(c, x, 470, 1856, 640, q)
        T(c, x + 24, 484, "THE CLAIM IN THE FILE", 16, RED, "Bold", q)
        T(c, x + 24, 514, "0.503 mm, within 1 %", 30, TXT, "SemiBold", q)
        T(c, x + 24, 562, "It is {r|3.8 % low}. Fault six.", 30, TXT, "SemiBold", q)
    cap(
        c,
        t,
        29.2,
        d - 0.3,
        "Then the real bracket, with an {b|error bar} it earned.",
        "A result without one is a rumour with decimals.",
    )
    return c


# ------------------------------------------------------------------ 7 world
GAL = [32, 130, 298, 526, 824, 1192, 1620, 2104]


@shot(39, "7 · Does the world agree?", 6.5)
def world_a(t, d):
    I = PL("incline")
    c = plate("incline", "bt").copy()
    per = 106 / 24
    u = max(0, t - 3.2)
    n = int(u / (per + 1.4))
    v = u - n * (per + 1.4)
    i = int(min(106, max(0, v * 24))) if t > 3.2 else 0
    b = I["ball"][i]
    paste(c, f"ball-{i:03d}", (b[3], b[4]), "bt", 1.0, 10)
    c, P = zoom(c, 1.0 + 0.0 * t, 960, 500)
    for k in range(1, 9):
        p = P(I["pts"][f"f{k}"])
        a = fd(t, 10 + k * 0.35, d - 0.2)
        hit = v * 24 >= 106 * k / 8 and t > 3.2
        q = fd(t, 3.4, d - 0.2)
        disc(c, p[0], p[1] - 54, 6, MINT if hit else (90, 100, 112), q)
        if a > 0:
            line(c, (p[0], p[1] - 46), (p[0], p[1] - 14), (200, 206, 214), 2, a * 0.6)
            T(c, p[0], p[1] - 104, str(GAL[k - 1]), 30, TXT, "Bold", a, "c")
    T(
        c,
        64,
        96,
        "Folio 107v, Galileo’s working papers, about 1604",
        26,
        (214, 219, 226),
        "Medium",
        fd(t, 1, d - 0.2),
    )
    T(
        c,
        64,
        132,
        "Lengths in {a|punti}, a little under a millimetre each",
        22,
        DIM,
        "Medium",
        fd(t, 10, d - 0.2),
    )
    cap(
        c,
        t,
        0.6,
        9.2,
        "So far the file has only agreed with {a|itself}.",
        "To go further, you need somebody who measured. This is one of the first who did.",
    )
    cap(
        c,
        t,
        9.7,
        20.2,
        "A ball, a gentle slope, eight equal beats.",
        "Drake read this page as a record of where a rolling ball was at each beat. Others read it differently.",
    )
    cap(
        c,
        t,
        20.7,
        30.2,
        "32, 130, 298, 526, 824, 1192, 1620, 2104",
        "Divide by 1, 4, 9, 16, 25, 36, 49, 64 and you get nearly the same number each time: about 33.",
    )
    cap(
        c,
        t,
        30.7,
        d - 0.3,
        "Distance grows with the {m|square} of time.",
        "The wobble is why Drake took them for measurements. A formula would have given 2110, not 2104.",
    )
    return c


@shot(43, "7 · Does the world agree?", 6.5)
def world_b(t, d):
    c = bg()
    x0, x1, y0, y1 = 130, 1150, 150, 770
    a = fd(t, 0.2, d - 0.2)
    X = lambda n: x0 + (x1 - x0) * n / 8.4
    Y = lambda v: y1 - (v + 60) / 300 * (y1 - y0)
    g = np.array(GAL, float)
    graph(c, x0, y0, x1, y1, a, "beat", "miss, in punti: model minus Galileo")
    k = fd(t, 2.6, d - 0.2)
    rect(c, x0, Y(12), x1, Y(-12), MINT, 0.22 * k)
    T(c, x0 + 14, Y(12) - 34, "± 12: what an ear can time (1/64 s)", 21, MINT, "SemiBold", k)
    line(c, (x0, Y(0)), (x1, Y(0)), (120, 130, 144), 1, a)
    [T(c, X(n), y1 + 8, str(n), 20, DIM, "Medium", a, "c") for n in range(1, 9)]
    n = np.arange(1, 9)
    good = 2104 * (n / 8) ** 2 - g
    bad = 2104 * (n / 8) ** 1.5 - g
    for v, col, t0, l in ((good, MINT, 4, ""), (bad, RED, 8.5, "")):
        m = ease((t - t0) / 2.5) * 7
        j = int(m)
        q = [(X(i + 1), Y(v[i])) for i in range(8)]
        r = [p for p in q[: j + 1]]
        if t > t0:
            R = [(p[0], max(y0 - 3, p[1])) for p in r]
            poly(c, R, col, 4, a)
            [disc(c, *p, 8, col, a) for p, z in zip(r, q) if z[1] >= y0]
    x = 1240
    yy = card(
        c,
        t,
        0.8,
        7,
        "The world",
        "Does it match what somebody\nmeasured, within the error?",
        "Miss = model − measurement.\nCompare it with both error bars.",
        "Conditions nobody wrote down.",
        x=1310,
        t1=d - 0.2,
    )
    k = fd(t, 6.5, d - 0.2)
    panel(c, 1310, yy + 4, 1856, yy + 150, k)
    T(c, 1334, yy + 16, "ASME VVUQ 20", 16, AMB, "Bold", k)
    T(c, 1334, yy + 42, "|S − D|  ≤  U", 30, TXT, "SemiBold", k, mono=True)
    T(
        c,
        1334,
        yy + 88,
        "{m|−9 at worst: passes}   {r|+218: fails}",
        24,
        TXT,
        "SemiBold",
        fd(t, 10.5, d - 0.2),
    )
    cap(
        c,
        t,
        0.6,
        8.2,
        "The room’s ball should land within an ear’s error of his.",
        "With the law of squares, the worst miss is 9 punti. It is as close as he could hear.",
    )
    cap(
        c,
        t,
        8.7,
        17.2,
        "Fault seven: a ball that follows the {r|wrong law}.",
        "It rolls, it speeds up, it reaches the end on time. In the middle it is 20 cm out.",
    )
    cap(
        c,
        t,
        17.7,
        30.0,
        "What this data {a|cannot} tell you matters just as much.",
        "Rolling or sliding? Both obey the square law, and only the strength differs: 5/7 of the pull or all of it.\nGalileo did not note the slope or the beat. Drake’s 1.7° and 0.55 s are his reconstruction.",
    )
    cap(
        c,
        t,
        30.5,
        d - 0.3,
        "A measurement without its conditions checks the {m|shape} of a law, not its size.",
        "So when you measure, write down everything: angle, clock, surface, and how sure you were.",
    )
    return c


# ------------------------------------------------------------------ 8 matrix
MB = J("out/mutB-matrix.json")
LR = J("out/learn.json")
WN = ["grammar", "meaning", "solid", "order", "motion", "number", "world"]


@shot(20, "All seven together", 7)
def diagonal(t, d):
    c = bg()
    x0, y0, s = 560, 150, 84
    F = [
        "A letter out of place",
        "A wire to the wrong socket",
        "A missing triangle",
        "An unlucky order",
        "A hit between frames",
        "A bracket sum",
        "A ball with the wrong law",
    ]
    for j in range(7):
        T(c, x0 + j * s + s / 2, y0 - 44, str(j + 1), 26, AMB, "Bold", fd(t, 0.4 + j * 0.1, d - 0.2), "c")
    for i in range(7):
        T(c, x0 - 26, y0 + i * s + 22, F[i], 27, TXT, "Medium", fd(t, 0.6 + i * 0.2, d - 0.2), "r")
        for j in range(7):
            k = fd(t, 1.2 + (i * 7 + j) * 0.07, d - 0.2, 0.2)
            hit = i == j
            q = tuple(
                int(v) for v in (x0 + j * s + 5, y0 + i * s + 5, x0 + (j + 1) * s - 5, y0 + (i + 1) * s - 5)
            )
            rect(c, *q, RED if hit else (30, 58, 54), k * (1 if hit else 0.9))
            if hit:
                glow(c, x0 + j * s + s / 2, y0 + i * s + s / 2, 80, RED, 0.3 * k)
    T(c, 1210, 170, "Each fault is caught by {r|one} check", 34, TXT, "SemiBold", fd(t, 5.5, d - 0.2))
    T(c, 1210, 216, "and passed by the other {m|six}.", 34, TXT, "SemiBold", fd(t, 5.5, d - 0.2))
    [
        T(c, 1210, 300 + i * 38, l, 25, (200, 206, 214), "Medium", fd(t, 7.5, d - 0.2))
        for i, l in enumerate(
            (
                "These seven were chosen to show that.",
                "So the fair question comes next: what",
                "about faults that nobody chose?",
            )
        )
    ]
    cap(
        c,
        t,
        0.6,
        d - 0.3,
        "No check on this ladder is spare.",
        "Seven copies of the room, one fault in each, all seven checks on every copy.",
    )
    return c


def zones():
    z = {}
    seven = lambda r: not all(r["v"].values())
    for r in MB:
        z[r["id"]] = (
            "both" if seven(r) and r["eye"] else "seven" if seven(r) else "eye" if r["eye"] else "none"
        )
    return z


Z = zones()
ZN = {k: [r["id"] for r in MB if Z[r["id"]] == k] for k in ("eye", "both", "seven", "none")}
OPS = list(dict.fromkeys(r["op"] for r in MB))
POS = {}
for i, o in enumerate(OPS):
    for j, r in enumerate([r for r in MB if r["op"] == o]):
        POS[r["id"]] = [(150 + i * 92 + (j % 3) * 24, 260 + (j // 3) * 30)]
for k, (cx, cy, cols) in dict(
    eye=(190, 250, 7), both=(470, 250, 8), seven=(790, 250, 9), none=(1130, 250, 6)
).items():
    for j, i in enumerate(ZN[k]):
        POS[i].append((cx + (j % cols) * 30, cy + (j // cols) * 32))
ONAME = dict(
    misspelt="misspelt",
    attribute="left out",
    node="deleted",
    wire="cut wire",
    rewired="rewired",
    scaled="rescaled",
    sign="sign",
    swapped="swapped",
    number="lost no.",
    face="face",
    logic="logic",
    name="renamed",
)


@shot(47, "All seven together", 7)
def swarm(t, d):
    c = bg()
    m = ease((t - 9) / 2.2)
    cz = dict(eye=BLU, both=TXT, seven=MINT, none=RED)
    for n, r in enumerate(MB):
        p, q = POS[r["id"]]
        dl = (n % 37) / 37 * 0.8
        u = ease((t - 9 - dl) / 1.8)
        x, y = lerp(p[0], q[0], u), lerp(p[1], q[1], u) - math.sin(u * math.pi) * 40
        k = fd(t, 0.3 + n * 0.008, d - 0.2, 0.25)
        col = tuple(int(lerp(a, b, u)) for a, b in zip((150, 160, 172), cz[Z[r["id"]]]))
        disc(c, x, y, 9, col, k)
    for i, o in enumerate(OPS):
        T(c, 174 + i * 92, 206, ONAME[o], 16, DIM, "Medium", fd(t, 1 + i * 0.08, 9.2), "c")
    for k, l, s, x in (
        ("eye", "82", "only the picture", 190),
        ("both", "94", "both", 470),
        ("seven", "113", "only the seven", 790),
        ("none", "59", "nobody", 1130),
    ):
        q = fd(t, 11.2, d - 0.2)
        T(c, x - 10, 118, l, 54, cz[k], "Bold", q)
        T(c, x - 10, 186, s, 21, DIM, "Medium", q)
    x = 1400
    q = fd(t, 2.5, d - 0.2)
    T(c, x, 120, "348", 84, TXT, "Bold", q)
    [
        T(c, x, 222 + i * 32, l, 23, DIM, "Medium", q)
        for i, l in enumerate(
            (
                "single edits at random, of twelve kinds,",
                "made by a script that did not know",
                "what any check looks for",
            )
        )
    ]
    q = fd(t, 14, d - 0.2)
    T(c, x, 372, "The picture check", 24, BLU, "SemiBold", q)
    T(c, 1856, 372, "51 %", 24, TXT, "Bold", q, "r")
    bar(c, x, 408, 456, 14, 176 / 348, BLU, q)
    T(c, x, 446, "The seven", 24, MINT, "SemiBold", q)
    T(c, 1856, 446, "59 %", 24, TXT, "Bold", q, "r")
    bar(c, x, 482, 456, 14, 207 / 348, MINT, q)
    T(c, x, 520, "Together", 24, TXT, "SemiBold", fd(t, 20, d - 0.2))
    T(c, 1856, 520, "83 %", 24, TXT, "Bold", fd(t, 20, d - 0.2), "r")
    bar(c, x, 556, 456, 14, 289 / 348, TXT, fd(t, 20, d - 0.2))
    q = fd(t, 24.5, d - 0.2)
    [
        T(c, x, 600 + i * 31, l, 20, (200, 206, 214), "Medium", q)
        for i, l in enumerate(
            ("Logic faults the picture saw: {r|0 of 30}", "Swapped numbers the seven saw: {r|2 of 30}")
        )
    ]
    cap(
        c,
        t,
        0.6,
        8.6,
        "Then we broke the room {a|348} ways.",
        "Letters swapped, wires cut, numbers dropped, signs flipped, faces turned over.",
    )
    cap(
        c,
        t,
        9.2,
        19.4,
        "A picture test and the seven checks, on the same broken rooms.",
        "X_ITE drew eight stills of each copy, compared with stills of the good room, to within four pixels.",
    )
    cap(
        c,
        t,
        19.9,
        31.6,
        "Each alone finds about half. They are blind to {m|different} things.",
        "A second opinion is only worth having if it can disagree with the first.",
    )
    cap(
        c,
        t,
        32.1,
        d - 0.3,
        "And {r|59} got past everyone.",
        "A bench leg shifted. A door left unwired. A colour never stated.\nNothing in the file said how those should be, so no check could object.",
    )
    return c


@shot(29, "All seven together", 7)
def floaters(t, d):
    a = plate("hero", "bt")
    b = plate("floaters", "bt")
    u = ease((t - 7.4) / 1.2)
    c = cv2.addWeighted(b, u, a, 1 - u, 0) if u < 1 else b.copy()
    c, P = zoom(c, 1.0 + 0.03 * t / d, 950, 480)
    q = fd(t, 9, d - 0.2)
    T(c, 64, 96, "20 of 56", 64, RED, "Bold", q)
    T(c, 64, 170, "solids in our own “clean” room touched nothing", 25, TXT, "Medium", q)
    cap(
        c,
        t,
        0.6,
        6.9,
        "So we wrote a new rule: {m|nothing floats}.",
        "Every solid must reach the floor or a wall through things it touches.",
    )
    cap(
        c,
        t,
        7.4,
        17.6,
        "It rejected the {r|good} room.",
        "The fence hung 5 cm up. The crate hovered 2 cm over its bracket, the housing 5 cm over its plinth.\nSeven checks and a browser had all approved it.",
    )
    cap(
        c,
        t,
        18.1,
        d - 0.3,
        "We mended the room, and ran everything again.",
        "When a new check fails on work you trust, look at the work before you blame the check.",
    )
    return c


# ------------------------------------------------------------------ 9 crossing
@shot(42, "Across the border", 7)
def crossing(t, d):
    c = bg()
    N = [
        ("X3D", "the source", MINT),
        ("Blender 5.3", "x3d-blender-io", AMB),
        ("OpenUSD", "exported .usdc", BLU),
        ("NVIDIA", "Asset Validator 1.18", VIO),
    ]
    xs = [250, 720, 1190, 1660]
    for i, (n, s, col) in enumerate(N):
        a = fd(t, 0.6 + i * 0.7, d - 0.2)
        panel(c, xs[i] - 180, 130, xs[i] + 180, 250, a)
        rect(c, xs[i] - 180, 248, xs[i] + 180, 252, col, a)
        T(c, xs[i], 144, n, 36, TXT, "Bold", a, "c")
        T(c, xs[i], 198, s, 21, DIM, "Medium", a, "c")
        if i:
            line(c, (xs[i - 1] + 186, 190), (xs[i] - 186, 190), (140, 150, 164), 3, a)
            fill(c, [(xs[i] - 186, 190), (xs[i] - 202, 181), (xs[i] - 202, 199)], (140, 150, 164), a)
    F = ["letter", "wire", "triangle", "order", "hit", "sum", "law"]
    er = {1, 3, 5}
    for i, f in enumerate(F):
        y = 300 + i * 50
        a = fd(t, 4 + i * 0.25, d - 0.2)
        T(c, 64, y - 2, f"{i + 1}  {f}", 23, TXT, "Medium", a)
        u = ease((t - 6 - i * 0.3) / 4)
        X = lerp(250, 1660, u)
        stop = u > 0.62 and i in er
        line(c, (250, y + 14), (1660, y + 14), (38, 45, 56), 2, a)
        lamp(c, 250, y + 14, 8, RED, a)
        if i in er:
            k = 1 - ease((u - 0.45) / 0.17)
            line(c, (250, y + 14), (min(X, 1000), y + 14), RED, 2, a * 0.5)
            lamp(c, min(X, 1000), y + 14, 8, RED, a * k)
            rect(c, 1010, y + 8, 1370, y + 20, (17, 22, 30), a)
            T(
                c,
                1190,
                y,
                "gone from shape, motion and colour",
                19,
                DIM,
                "Medium",
                fd(t, 11 + i * 0.1, d - 0.2),
                "c",
            )
        else:
            line(c, (250, y + 14), (X, y + 14), RED, 2, a * 0.7)
            lamp(c, X, y + 14, 8, RED, a)
            T(c, 1700, y, "passed", 21, VIO, "SemiBold", fd(t, 11 + i * 0.1, d - 0.2))
    q = fd(t, 20, d - 0.2)
    if q > 0:
        for i, (v, l, col) in enumerate(
            (
                ("207", "of the 348 reported in X3D, by the seven", MINT),
                ("15", "reported by NVIDIA’s checker after the trip", VIO),
                ("94", "leave no trace in shape, motion or colour", RED),
            )
        ):
            x = 64 + i * 600
            panel(c, x, 672, x + 580, 784, q)
            T(c, x + 22, 684, v, 60, col, "Bold", q)
            T(c, x + 34 + width(v, 60, "Bold"), 710, l, 20, TXT, "Medium", q)
    cap(
        c,
        t,
        0.6,
        10.6,
        "Now carry the seven faults into {b|USD}.",
        "Import into Blender, export for Omniverse, and ask NVIDIA’s own checker what it thinks.",
    )
    cap(
        c,
        t,
        11.1,
        19.4,
        "It found {r|none} of the seven.",
        "That is no fault of the checker. Its 40 rules ask whether this is well-made USD, and it is.",
    )
    cap(
        c,
        t,
        19.9,
        30.6,
        "A converter can {r|launder} a mistake.",
        "What it has no words for, it drops. The file comes out clean because the evidence is gone.\nNVIDIA did find six turned faces on the bracket that our seven had missed.",
    )
    cap(
        c,
        t,
        31.1,
        d - 0.3,
        "Check at the {m|source}. Then carry the verdict with the file.",
        "What travels must be the question and its answer, not only the shape.",
    )
    return c


# ------------------------------------------------------------------ 10 flywheel
def wheel(c, ang, scrim="br", dim=1.0):
    q = ang * 36
    i = int(q) % 36
    return cv2.addWeighted(
        plate(f"wheel-{i:02d}", scrim, dim),
        1 - q % 1,
        plate(f"wheel-{(i + 1) % 36:02d}", scrim, dim),
        q % 1,
        0,
    )


@shot(33, "The flywheel", 7)
def fly_a(t, d):
    c = wheel(None, 0.12 * t + 0.018 * t * t, "btr")
    x = 1240
    S = [
        ("Something slips past", "a fault nobody’s check could see", RED),
        ("Write down why", "one general rule, not one patch", AMB),
        ("Try it on good work", "it must stay silent there", BLU),
        ("Keep it for ever", "every later scene meets it on day one", MINT),
    ]
    for i, (a_, b, col) in enumerate(S):
        k = fd(t, 2.5 + i * 1.6, d - 0.2)
        y = 130 + i * 132
        panel(c, x, y, 1856, y + 114, k)
        rect(c, x, y + 10, x + 5, y + 104, col, k)
        T(c, x + 30, y + 18, a_, 33, TXT, "SemiBold", k)
        T(c, x + 30, y + 66, b, 23, DIM, "Medium", k)
    cap(
        c,
        t,
        0.6,
        11.2,
        "This is what turns the flywheel.",
        "Checks are not the brakes on it. A check that remembers is the weight in the rim.",
    )
    cap(
        c,
        t,
        11.7,
        22.0,
        "Torque is every fault that becomes a {m|rule}.",
        "One bad afternoon, written down well, guards every scene that comes after it.",
    )
    cap(
        c,
        t,
        22.5,
        d - 0.3,
        "Friction is every {r|false alarm}.",
        "People switch off a check that cries wolf. Then the wheel stops, and nobody hears it stop.",
    )
    return c


RN = dict(
    said="nothing left to a default",
    standing="nothing floats",
    wires="every wire is fed and leads somewhere",
    closed="every solid is closed",
    alike="things in sets stay alike",
    alive="the robot can always start again",
    loops="loops end where they begin",
    upright="nothing leaves the room",
)


@shot(37, "The flywheel", 7)
def fly_b(t, d):
    c = bg()
    C = LR["curve"]
    x0, x1, y0, y1 = 130, 1150, 150, 770
    a = fd(t, 0.2, d - 0.2)
    graph(c, x0, y0, x1, y1, a, "rules added", "of 348 fresh faults, caught")
    X = lambda i: x0 + 50 + i * (x1 - x0 - 90) / 8
    Y = lambda v: y1 - (v - 200) / 100 * (y1 - y0)
    m = min(8, max(0, (t - 3) / 1.4))
    j = int(m)
    for v in (200, 225, 250, 275):
        T(c, x0 - 14, Y(v) - 14, str(v), 19, DIM, "Medium", a, "r")
    A = [(X(i), Y(q[1])) for i, q in enumerate(C)]
    B = [(X(i), Y(q[2])) for i, q in enumerate(C)]
    for Q, col, th in ((A, (110, 122, 138), 2), (B, MINT, 5)):
        q = Q[: j + 1] + ([tuple(lerp(np.array(Q[j]), np.array(Q[j + 1]), m - j))] if j < 8 else [])
        poly(c, q, col, th, a)
        [disc(c, *p, 8 if th > 2 else 5, col, a) for p in Q[: j + 1]]
    k = fd(t, 2, d - 0.2)
    T(c, B[0][0] + 10, B[0][1] + 16, "the seven alone: 207", 22, TXT, "SemiBold", k)
    k = fd(t, 14.6, d - 0.2)
    T(c, B[8][0] - 6, B[8][1] - 58, "274", 42, MINT, "Bold", k, "r")
    x = 1240
    T(c, x, 132, "EIGHT RULES, LEARNED FROM ANOTHER 348 FAULTS", 17, AMB, "Bold", fd(t, 2.4, d - 0.2))
    for i, q in enumerate(C[1:]):
        k = fd(t, 3 + 1.4 * (i + 0.7), d - 0.2)
        T(c, x, 168 + i * 42, RN[q[0]], 25, TXT, "Medium", k)
        T(c, 1856, 168 + i * 42, f"+{q[2] - C[i][2]}", 25, MINT, "Bold", k, "r")
    k = fd(t, 16.5, d - 0.2)
    panel(c, x, 530, 1856, 770, k)
    for i, (v, l, col) in enumerate(
        (
            ("0 of 27", "harmless edits wrongly stopped", MINT),
            ("274 and 274", "on the studied faults, and on the fresh", TXT),
            ("308", "with the picture test beside them: 89 %", BLU),
        )
    ):
        T(c, x + 24, 546 + i * 74, v, 34, col, "Bold", k)
        T(c, x + 24, 586 + i * 74, l, 20, DIM, "Medium", k)
    cap(
        c,
        t,
        0.6,
        11.8,
        "We read what escaped, and wrote eight {m|rules}.",
        "Then a new seed broke the room in 348 new ways that no rule-writer had seen.",
    )
    cap(
        c,
        t,
        12.3,
        24.4,
        "From 59 % to {m|79 %}, on faults it had never met.",
        "The rules did as well on fresh faults as on the ones they came from. They learned the kind, not the case.",
    )
    cap(
        c,
        t,
        24.9,
        d - 0.3,
        "A hash would have caught all 348. And every {a|improvement}, too.",
        "“It changed” is not “it is wrong”. A rule says what must stay true while everything else moves.",
    )
    return c


RP = J("out/repair.json")


@shot(45, "The flywheel", 7)
def verdict(t, d):
    c = bg()
    a = fd(t, 0.2, 22.6)
    x = 64
    r = [RP["light"], RP["where"], RP["counterexample"]]
    if a > 0:
        T(c, x, 130, "MENDING THE ROBOT’S PATH: TRIES UNTIL THE CHECK SAYS YES (MEDIAN)", 18, AMB, "Bold", a)
        for i, (h, s, v, col) in enumerate(
            (
                ("“Wrong.”", "a red light", 55, RED),
                ("“Wrong, at 2.014 s.”", "it says where", 12, AMB),
                ("“Wrong, there, and the way out is 14 cm inward.”", "a counterexample", 1, MINT),
            )
        ):
            y = 190 + i * 190
            k = fd(t, 1.4 + i * 2.2, 22.6)
            T(c, x, y, h, 40, TXT, "SemiBold", k)
            T(c, x, y + 54, s, 24, DIM, "Medium", k)
            u = ease((t - 1.8 - i * 2.2) / 1.5)
            n = int(round(v * u))
            for j in range(n):
                rect(c, x + j * 27, y + 96, x + j * 27 + 20, y + 130, col, k)
            T(c, x + n * 27 + 14, y + 86, str(n), 40, col, "Bold", k)
    cap(
        c,
        t,
        0.6,
        9.4,
        "What does a {a|good verdict} buy you?",
        "The same broken path and the same simple mender. Only the wording of the answer changes.",
    )
    cap(
        c,
        t,
        9.9,
        22.4,
        "55, then 12, then {m|1}.",
        "A counterexample is half of the repair, if its direction is right. Our first one pushed the arm\nalong its motion and not across it. That mender needed 1 360 tries.",
    )
    b = fd(t, 23, d - 0.2)
    if b > 0:
        T(c, x, 130, "AI AGENTS REPAIRING 3D PROGRAMS: SHARE MENDED", 18, AMB, "Bold", b)
        for i, (l, v, col) in enumerate(
            (
                ("No feedback at all", 37.1, (120, 132, 148)),
                ("A vision model’s opinion", 24.2, RED),
                ("The difference between two pictures", 47.7, AMB),
                ("An ideal verdict", 85.6, MINT),
            )
        ):
            y = 190 + i * 138
            k = fd(t, 23.6 + i * 1.1, d - 0.2)
            T(c, x, y, l, 32, TXT, "SemiBold", k)
            bar(c, x, y + 52, 1500, 34, v / 100 * ease((t - 23.8 - i * 1.1) / 1.2), col, k)
            T(c, x + 1520, y + 46, f"{v} %", 36, col, "Bold", k)
        T(c, 1856, 130, "SeeFixBench, December 2026, 900 pairs", 20, DIM, "Medium", b, "r")
    cap(
        c,
        t,
        23.2,
        33.6,
        "It is the same for {a|AI}. A bad verdict is worse than none.",
        "An unsure critic sent the agents the wrong way. A sound one more than doubled their success.",
    )
    cap(
        c,
        t,
        34.1,
        d - 0.3,
        "This is why x3d_mcp exists: X3D’s rules can be read by {m|machines}.",
        "The model proposes. Something that is not a model says yes, or no, or exactly where.",
    )
    return c


@shot(39, "The flywheel", 7)
def compound(t, d):
    c = bg()
    x0, x1, y0, y1 = 130, 1150, 150, 770
    a = fd(t, 0.2, d - 0.2)
    graph(c, x0, y0, x1, y1, a, "steps in a row", "chance that the whole chain is right")
    n = np.linspace(0, 60, 121)
    X = lambda v: x0 + v / 60 * (x1 - x0)
    Y = lambda p: y1 - p * (y1 - y0)
    S = [
        (0, "no check", RED, "36 %"),
        (207 / 348, "the seven", AMB, "66 %"),
        (274 / 348, "with learned rules", MINT, "80 %"),
        (308 / 348, "and the picture test", BLU, "89 %"),
    ]
    for i in range(0, 61, 20):
        T(c, X(i), y1 + 8, str(i), 20, DIM, "Medium", a, "c")
    for v in (0.25, 0.5, 0.75, 1):
        T(c, x0 - 12, Y(v) - 13, f"{int(v * 100)} %", 18, DIM, "Medium", a, "r")
    line(c, (X(20), y0), (X(20), y1), (90, 100, 114), 1, fd(t, 7, d - 0.2))
    for i, (q, l, col, s) in enumerate(S):
        p = 0.95 / (1 - 0.05 * q)
        u = ease((t - 2 - i * 2.2) / 2)
        k = max(2, int(121 * u))
        if u > 0:
            poly(c, np.stack([X(n[:k]), Y(p ** n[:k])], 1), col, 4, a)
        z = fd(t, 3.4 + i * 2.2, d - 0.2)
        disc(c, X(20), Y(p**20), 8, col, z)
        y = 150 + i * 112
        panel(c, 1240, y, 1856, y + 96, z)
        rect(c, 1240, y + 8, 1245, y + 88, col, z)
        T(c, 1266, y + 12, f"{100 * p**20:.0f} %", 46, col, "Bold", z)
        T(c, 1400, y + 14, l, 26, TXT, "SemiBold", z)
        T(c, 1400, y + 52, f"even odds for {math.log(0.5) / math.log(p):.0f} steps", 22, DIM, "Medium", z)
    k = fd(t, 13, d - 0.2)
    T(c, 1240, 620, "Each step is 95 % right. A caught error is done again.", 21, DIM, "Medium", k)
    T(c, 1240, 650, "Assumes errors are independent and like our 348.", 21, DIM, "Medium", k)
    T(c, 1240, 680, "Reach grows about as 1 / (1 − share caught).", 21, TXT, "SemiBold", k)
    cap(
        c,
        t,
        0.6,
        10.8,
        "Twenty steps, each {a|95 %} right, give you 36 %.",
        "A scene built by an agent takes hundreds. Without checks, long work is a coin toss.",
    )
    cap(
        c,
        t,
        11.3,
        24.0,
        "Checks do not add a little. They {m|multiply} how far you can go.",
        "From 14 steps to 115, with the worker exactly as good as before.",
    )
    cap(
        c,
        t,
        24.5,
        d - 0.3,
        "The last few per cent are worth the {m|most}.",
        "Going from half caught to nine tenths caught makes your reach five times longer.\nThat is why the flywheel feels slow, slow, and then sudden.",
    )
    return c


# ------------------------------------------------------------------ table, rules, end
@functools.lru_cache(32)
def still(n, u, w, h):
    q = next(q for q in SHOTS if q["n"] == n)
    return cv2.resize(q["f"](u, q["d"]), (w, h), interpolation=cv2.INTER_AREA)


def thumb(c, k, x, y, w, h, a):
    r = c[y : y + h, x : x + w]
    cv2.addWeighted(still(k[0], k[1], w, h), a, r, 1 - a, 0, r)


TH = [
    ("solver_b", 14.0),
    ("solid", 14.0),
    ("solver_a", 14.0),
    ("order_b", 13.0),
    ("motion_a", 22.0),
    ("floaters", 12.0),
    ("world_a", 16.0),
    ("crossing", 28.0),
    ("verdict", 18.0),
]
TH2 = [
    ("grammar", 10.0),
    ("swarm", 28.0),
    ("diagonal", 15.0),
    ("solver_b", 15.0),
    ("motion_b", 27.0),
    ("verdict", 20.0),
    ("order_c", 28.0),
    ("floaters", 14.0),
]
TAB = [
    ("Simulation", "Halve the step. Does the error fall as promised?", "6"),
    ("CAD, 3D printing", "Is it closed? Are the sides decided exactly?", "3"),
    ("CAE", "Can it find an answer I wrote myself?", "6"),
    ("Games, level design", "Can the player always go on, in every order?", "4"),
    ("Robotics", "Is the whole path clear, not only the frames?", "5"),
    ("Architecture, BIM", "Does everything stand on something?", "8"),
    ("Construction", "Who measured it, when, and how well?", "7"),
    ("Game engines, pipelines", "Is the fault still there after the export?", "9"),
    ("AI that builds worlds", "Does the verdict say where, and which way out?", "10"),
]


@shot(36, "Which question for which work", 7)
def table(t, d):
    c = bg()
    T(c, 64, 100, "The first question to ask", 46, TXT, "SemiBold", fd(t, 0.2, d - 0.2))
    for i, (w_, q, n) in enumerate(TAB):
        y = 190 + i * 84
        a = fd(t, 0.8 + i * 1.5, d - 0.2)
        line(c, (64, y + 72), (1856, y + 72), (36, 43, 53), 1, a)
        T(c, 64, y + 14, w_, 31, AMB, "SemiBold", a)
        T(c, 620, y + 14, q, 31, TXT, "Medium", a)
        a > 0 and thumb(c, TH[i], 1728, y - 4, 128, 72, a)
    return c


HEU = [
    ("Valid is where it starts.", "It says the file can be read, not that it is right."),
    ("Choose checks that can disagree.", "Two that see the same things are one check, run twice."),
    ("A check that never failed is untested.", "Break something on purpose and watch it turn red."),
    ("Ask how fast, not how small.", "The slope of an error tells you more than its size."),
    ("Let it say “I don’t know”.", "Proved, refused, undecided: three honest answers."),
    ("Give the verdict a place and a direction.", "55 tries became 1."),
    ("Safe is half. Ask if it still works.", "A dead robot passes every safety rule."),
    ("Say what you meant.", "No check can defend a wish that nobody wrote down."),
]


@shot(44, "Eight to keep", 7)
def heur(t, d):
    c = bg()
    for i in range(8):
        a = fd(t, 0.4 + i * 3.2, (0.4 + (i + 1) * 3.2) if i < 7 else d - 0.2, 0.35)
        if a > 0:
            thumb(c, TH2[i], 1010, 300, 848, 477, a)
    for i, (h, s) in enumerate(HEU):
        y = 104 + i * 116
        a = fd(t, 0.4 + i * 3.2, d - 0.2)
        T(c, 70, y, str(i + 1), 44, AMB, "Bold", a)
        T(c, 140, y, h, 44, TXT, "SemiBold", a)
        T(c, 140, y + 58, s, 25, DIM, "Medium", a)
    return c


@shot(21, "", 7)
def end_a(t, d):
    c = plate("hero", "bt").copy()
    arm(c, t, good=True)
    c, P = zoom(c, 1.05 - 0.045 * t / 20, 1000, 520)
    for i, (n, _) in enumerate(sorted(FL, key=lambda q: q[1])):
        a = fd(t, 1 + i * 0.45, f=0.3)
        x, y = FP_[n][:2] if n == "camera" else P(FP_[n])
        disc(c, x, y, 28, (14, 20, 26), a * 0.72)
        disc(c, x, y, 28, MINT, a, 3)
        glow(c, x, y, 70, MINT, 0.22 * a)
        T(c, x, y - 18, str(i + 1), 26, TXT, "Bold", a, "c")
    cap(
        c,
        t,
        0.6,
        9.4,
        "The same room, with its seven answers.",
        "Every claim it makes sits in the file, next to the thing it is about.",
    )
    cap(
        c,
        t,
        9.9,
        d - 0.4,
        "Now let it be wrong in a way we have {a|not} thought of.",
        "That is the next rule.",
    )
    shade(c, 0, 0, W, H, ease((t - d + 1) / 1))
    return c


SRCS = [
    (
        "Measured for this film",
        "The room, 696 broken copies, all checks and all figures not listed below. Code and results come with it.",
    ),
    ("Standards", "ISO/IEC 19775-1 (X3D 4.0), clause 4.4.8.3 · ASME VVUQ 10 and 20"),
    (
        "Checkers",
        "x3d_mcp (Web3D Consortium and hagopjay) · X_ITE 16.9 · omniverse-asset-validator 1.18 · usd-core 26.11 · Lean 4.33 · Z3",
    ),
    (
        "Robot paths",
        "Xie and Alanwar, Sampling-based Certified Planning with Graphs of Convex Sets, arXiv 2608.29770",
    ),
    (
        "Agents",
        "Jiang et al., Seeing Is Not Repairing: Benchmarking Feedback for 3D Programs, arXiv 2612.20801",
    ),
    ("Exact signs", "Shewchuk 1997 · picture after Kettner, Mehlhorn, Pion, Schirra and Yap 2008"),
    (
        "Galileo",
        "Ms. Gal. 72, folio 107v, as transcribed online by the Museo Galileo and the Max Planck Institute · Drake’s reading",
    ),
    (
        "Limits",
        "One room, faults of twelve simple kinds. A study model, not a certified safety system. Real robot cells follow ISO 10218.",
    ),
]


@shot(22, "", None)
def sources(t, d):
    c = bg()
    T(c, 64, 80, "Sources and limits", 46, TXT, "SemiBold", fd(t, 0.2, d - 0.6))
    for i, (h, s) in enumerate(SRCS):
        y = 180 + i * 98
        a = fd(t, 0.4 + i * 0.2, d - 0.6)
        T(c, 64, y, h, 24, AMB, "SemiBold", a)
        T(c, 400, y, s, 23, TXT, "Medium", a)
    T(
        c,
        64,
        985,
        "Captions carry the whole film. The music is only company.",
        21,
        DIM,
        "Medium",
        fd(t, 2.5, d - 0.6),
    )
    return c


T0 = []
_t = 0
for s in SHOTS:
    s["t0"] = _t
    _t += s["d"]
TOTAL = _t


def frame(k):
    t = k / FPS
    s = next(s for s in reversed(SHOTS) if t >= s["t0"] - 1e-9)
    u = t - s["t0"]
    c = s["f"](u, s["d"])
    if s["lad"] is not None:
        hud(c, s["ch"], s["lad"], 1)
    elif s["ch"]:
        hud(c, s["ch"], None, 1)
    # short dip between shots
    e = min(u, s["d"] - u)
    same = False
    if e < 0.22 and s["n"] not in ("open_b",) and not (s["n"] == "open_a" and u > 1):
        shade(c, 0, 0, W, H, (1 - e / 0.22) * 0.85)
    return c


if __name__ == "__main__":
    if sys.argv[1] == "list":
        [print(s["n"], s["t0"], s["d"]) for s in SHOTS]
        print(TOTAL, "%d:%02d" % divmod(TOTAL, 60))
    elif sys.argv[1] == "still":
        for a in sys.argv[2:]:
            n, u = a.split("@")
            s = next(s for s in SHOTS if s["n"] == n)
            c = frame(int((s["t0"] + float(u)) * FPS))
            os.makedirs("/tmp/st", exist_ok=True)
            cv2.imwrite(f"/tmp/st/{n}-{u}.jpg", c[:, :, ::-1], [1, 92])
    elif sys.argv[1] == "part":
        a, b, f = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
        p = subprocess.Popen(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                f"{W}x{H}",
                "-r",
                str(FPS),
                "-i",
                "-",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "17",
                "-pix_fmt",
                "yuv420p",
                "-threads",
                "1",
                "-g",
                "48",
                f,
            ],
            stdin=subprocess.PIPE,
        )
        for k in range(a, b):
            p.stdin.write(frame(k).tobytes())
        p.stdin.close()
        p.wait()
