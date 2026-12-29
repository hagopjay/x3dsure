import numpy as np, cv2, json, math, functools, re, os
from PIL import Image, ImageDraw, ImageFont

cv2.setNumThreads(1)
W, H, FPS = 1920, 1080, 24
INK = (10, 13, 18)
TXT = (244, 242, 236)
DIM = (150, 160, 172)
MINT = (92, 240, 184)
RED = (255, 92, 80)
AMB = (247, 184, 78)
BLU = (112, 172, 255)
VIO = (190, 150, 255)
COL = dict(t=TXT, d=DIM, m=MINT, r=RED, a=AMB, b=BLU, v=VIO, k=(70, 78, 90))
FP = "/usr/share/fonts/opentype/inter/"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-%s.ttf"


def font(sz, w="Medium", mono=False, disp=None):
    return _font(sz, w, mono, sz >= 40 if disp is None else disp)


@functools.lru_cache(400)
def _font(sz, w, mono, disp):
    if mono:
        return ImageFont.truetype(MONO % ("Regular" if w == "Medium" else w), sz)
    return ImageFont.truetype(FP + ("InterDisplay-" if disp else "Inter-") + w + ".otf", sz)


def parse(s, col):
    out = []
    i = 0
    for m in re.finditer(r"\{([a-z])\|([^}]*)\}", s):
        if m.start() > i:
            out.append((s[i : m.start()], col))
        out.append((m.group(2), COL[m.group(1)]))
        i = m.end()
    if i < len(s):
        out.append((s[i:], col))
    return out


@functools.lru_cache(4000)
def sprite(s, sz, col, w, mono):
    f = font(sz, w, mono)
    parts = parse(s, col)
    wd = sum(f.getlength(p) for p, _ in parts)
    im = Image.new("L", (int(wd) + 8, int(sz * 1.5)), 0)
    rgb = np.zeros((im.size[1], im.size[0], 3), np.uint8)
    x = 2.0
    d = ImageDraw.Draw(im)
    for p, c in parts:
        d.text((x, int(sz * 0.1)), p, 255, f)
        x1 = x + f.getlength(p)
        rgb[:, int(round(x)) :] = c
        x = x1
    return np.asarray(im), rgb, wd


def width(s, sz, w="Medium", mono=False):
    return sprite(s, sz, TXT, w, mono)[2]


def blit(c, m, rgb, x, y, a):
    x, y = int(round(x)), int(round(y))
    h, w = m.shape
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    k = (m[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.uint16) * int(a * 256) >> 8)[..., None]
    r = c[y0:y1, x0:x1]
    r[:] = (
        (r.astype(np.uint16) * (255 - k) + rgb[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.uint16) * k) // 255
    ).astype(np.uint8)


def T(c, x, y, s, sz=26, col=TXT, w="Medium", a=1.0, an="l", mono=False):
    "y is the top of the line box"
    if a <= 0.004 or not s:
        return 0
    m, rgb, wd = sprite(s, sz, col, w, mono)
    if an == "c":
        x -= wd / 2
    if an == "r":
        x -= wd
    blit(c, m, rgb, x, y, min(1, a))
    return wd


def ease(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def out3(x):
    x = min(1, max(0, x))
    return 1 - (1 - x) ** 3


def fd(t, a, b=1e9, f=0.45):
    return ease((t - a) / f) * ease((b - t) / f)


def lerp(a, b, u):
    return a + (b - a) * u


def shade(c, x0, y0, x1, y1, a=0.6, col=INK):
    x0, y0, x1, y1 = [int(v) for v in (max(0, x0), max(0, y0), min(W, x1), min(H, y1))]
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    r = c[y0:y1, x0:x1]
    r[:] = cv2.addWeighted(r, 1 - a, np.full_like(r, col), a, 0)


def panel(c, x0, y0, x1, y1, a=1, col=(17, 21, 28), edge=(46, 54, 66), op=0.86, r=12):
    if a <= 0.01:
        return
    x0, y0, x1, y1 = [int(v) for v in (x0, y0, x1, y1)]
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if X1 - X0 < 4 or Y1 - Y0 < 4:
        return
    m, e = _pan(x1 - x0, y1 - y0, r)
    m, e = m[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0], e[Y0 - y0 : Y1 - y0, X0 - x0 : X1 - x0]
    blit(c, m, _solid(m.shape, col), X0, Y0, a * op)
    blit(c, e, _solid(m.shape, edge), X0, Y0, a)


@functools.lru_cache(300)
def _solid(sh, col):
    return np.full((*sh, 3), col, np.uint8)


@functools.lru_cache(300)
def _pan(w, h, r):
    s = 2
    im = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), r * s, 255)
    e = Image.new("L", (w * s, h * s), 0)
    ImageDraw.Draw(e).rounded_rectangle((1, 1, w * s - 2, h * s - 2), r * s, outline=255, width=3)
    return np.asarray(im.resize((w, h), Image.LANCZOS)), np.asarray(e.resize((w, h), Image.LANCZOS))


def pill(c, x, y, s, col=MINT, a=1, sz=18):
    wd = width(s, sz, "SemiBold")
    panel(
        c,
        x,
        y,
        x + wd + 22,
        y + sz + 14,
        a,
        col=tuple(int(v * 0.16 + 8) for v in col),
        edge=tuple(int(v * 0.6) for v in col),
        op=0.95,
        r=(sz + 14) // 2,
    )
    T(c, x + 10, y + 4, s, sz, col, "SemiBold", a)
    return wd + 32


S4 = 4


def _p(p):
    return (int(round(p[0] * 16)), int(round(p[1] * 16)))


def line(c, p, q, col, th=2, a=1.0):
    if a >= 0.995:
        cv2.line(c, _p(p), _p(q), col, th, cv2.LINE_AA, 4)
        return
    if a <= 0.01:
        return
    pad = th + 3
    x0, y0 = int(max(0, min(p[0], q[0]) - pad)), int(max(0, min(p[1], q[1]) - pad))
    x1, y1 = int(min(W, max(p[0], q[0]) + pad)), int(min(H, max(p[1], q[1]) + pad))
    if x1 <= x0 or y1 <= y0:
        return
    r = c[y0:y1, x0:x1]
    o = r.copy()
    cv2.line(o, _p((p[0] - x0, p[1] - y0)), _p((q[0] - x0, q[1] - y0)), col, th, cv2.LINE_AA, 4)
    cv2.addWeighted(o, a, r, 1 - a, 0, r)


def poly(c, P, col, th=2, a=1.0, closed=False):
    if a <= 0.01 or len(P) < 2:
        return
    P = np.asarray(P, float)
    x0, y0 = np.maximum(0, np.floor(P.min(0) - th - 3)).astype(int)
    x1, y1 = np.minimum((W, H), np.ceil(P.max(0) + th + 3)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return
    r = c[y0:y1, x0:x1]
    o = r.copy() if a < 0.995 else r
    cv2.polylines(o, [np.round((P - [x0, y0]) * 16).astype(np.int32)], closed, col, th, cv2.LINE_AA, 4)
    if a < 0.995:
        cv2.addWeighted(o, a, r, 1 - a, 0, r)


def fill(c, P, col, a=1.0):
    if a <= 0.01:
        return
    P = np.asarray(P, float)
    x0, y0 = np.maximum(0, np.floor(P.min(0) - 2)).astype(int)
    x1, y1 = np.minimum((W, H), np.ceil(P.max(0) + 2)).astype(int)
    if x1 <= x0 or y1 <= y0:
        return
    r = c[y0:y1, x0:x1]
    o = r.copy()
    cv2.fillPoly(o, [np.round((P - [x0, y0]) * 16).astype(np.int32)], col, cv2.LINE_AA, 4)
    cv2.addWeighted(o, a, r, 1 - a, 0, r)


def disc(c, x, y, r, col, a=1.0, ring=0):
    if a <= 0.01 or r <= 0:
        return
    p = int(r + ring + 3)
    x0, y0, x1, y1 = max(0, int(x) - p), max(0, int(y) - p), min(W, int(x) + p + 1), min(H, int(y) + p + 1)
    if x1 <= x0 or y1 <= y0:
        return
    q = c[y0:y1, x0:x1]
    o = q.copy()
    cv2.circle(o, _p((x - x0, y - y0)), int(r * 16), col, ring if ring else -1, cv2.LINE_AA, 4)
    cv2.addWeighted(o, a, q, 1 - a, 0, q)


@functools.lru_cache(200)
def _glow(r):
    y, x = np.mgrid[-r : r + 1, -r : r + 1]
    return (np.clip(1 - np.hypot(x, y) / r, 0, 1) ** 2.2 * 255).astype(np.uint8)


def glow(c, x, y, r, col, a=1.0):
    r = int(r)
    g = _glow(r)
    x, y = int(x) - r, int(y) - r
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + 2 * r + 1), min(H, y + 2 * r + 1)
    if x1 <= x0 or y1 <= y0 or a <= 0:
        return
    k = g[y0 - y : y1 - y, x0 - x : x1 - x].astype(np.float32)[..., None] / 255 * a
    q = c[y0:y1, x0:x1]
    q[:] = np.clip(q + k * np.array(col, np.float32), 0, 255).astype(np.uint8)


def lamp(c, x, y, r, col, a=1):
    glow(c, x, y, r * 4, col, 0.35 * a)
    disc(c, x, y, r, col, a)


def rect(c, x0, y0, x1, y1, col, a=1.0):
    if a > 0:
        shade(c, x0, y0, x1, y1, a, col)


# plates ------------------------------------------------------------------
YY, XX = np.mgrid[0:H, 0:W].astype(np.float32)


@functools.lru_cache(4)
def _vig():
    return (1 - 0.42 * np.clip(np.hypot((XX - W / 2) / (W / 2), (YY - H / 2) / (H / 2)) - 0.45, 0, 1) ** 1.4)[
        ..., None
    ]


@functools.lru_cache(8)
def _scrim(kind):
    m = np.ones((H, W), np.float32)
    if "b" in kind:
        m *= 1 - 0.80 * np.clip((YY - 650) / 330, 0, 1) ** 1.1
    if "r" in kind:
        m *= 1 - 0.86 * np.clip((XX - 1080) / 330, 0, 1)
    if "l" in kind:
        m *= 1 - 0.86 * np.clip((900 - XX) / 340, 0, 1)
    if "t" in kind:
        m *= 1 - 0.55 * np.clip((190 - YY) / 190, 0, 1)
    return m[..., None]


LUT = np.array(
    [
        255 * np.clip((lambda x: x + 0.32 * (x - 0.42) * x * (1 - x) * 4 * 0.55 - 0.012)(i / 255), 0, 1)
        for i in range(256)
    ],
    np.uint8,
)


@functools.lru_cache(40)
def plate(f, scrim="bt", dim=1.0, k=1.0):
    im = cv2.imread(f"out/pl/{f}.png")[:, :, ::-1]
    if im.shape[:2] != (H, W):
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_CUBIC)
    im = LUT[im].astype(np.float32) * _vig() * _scrim(scrim) * dim
    im = im + (np.random.default_rng(1).random((H, W, 1), np.float32) - 0.5) * 1.6
    return np.clip(im, 0, 255).astype(np.uint8)


def tone(im, x0, y0, scrim, dim=1.0):
    "the same finish for a crop that starts at x0,y0 of the full picture"
    h, w = im.shape[:2]
    m = _vig()[y0 : y0 + h, x0 : x0 + w] * _scrim(scrim)[y0 : y0 + h, x0 : x0 + w] * dim
    return np.clip(LUT[im].astype(np.float32) * m, 0, 255).astype(np.uint8)


def paste(c, f, box, scrim, dim=1.0, feather=14):
    "box in 1600-wide picture pixels"
    im = cv2.imread(f"out/pl/{f}.png")[:, :, ::-1]
    k = 1.2
    x0, y0 = int(round(box[0] * k)), int(round(box[1] * k))
    im = cv2.resize(
        im, (int(round(im.shape[1] * k)), int(round(im.shape[0] * k))), interpolation=cv2.INTER_CUBIC
    )
    im = im[: H - y0, : W - x0]
    im = tone(im, x0, y0, scrim, dim)
    h, w = im.shape[:2]
    r = c[y0 : y0 + h, x0 : x0 + w]
    a = _feather(w, h, feather)
    r[:] = (r * (1 - a) + im * a).astype(np.uint8)


@functools.lru_cache(16)
def _feather(w, h, f):
    a = np.minimum(
        np.minimum(np.arange(w) + 1, w - np.arange(w))[None] / f,
        np.minimum(np.arange(h) + 1, h - np.arange(h))[:, None] / f,
    )
    return np.clip(a, 0, 1).astype(np.float32)[..., None]


def zoom(im, s, cx=W / 2, cy=H / 2):
    "returns the picture and the map for points on it"
    M = np.array([[s, 0, cx - s * cx], [0, s, cy - s * cy]], np.float32)
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), lambda p: (
        p[0] * s + cx - s * cx,
        p[1] * s + cy - s * cy,
    )


class Cam:
    def __init__(s, p, t, lens, w=W, h=H):
        p, t = np.array(p, float), np.array(t, float)
        z = p - t
        z /= np.linalg.norm(z)
        x = np.cross((0, 1, 0), z)
        x /= np.linalg.norm(x)
        s.R = np.stack([x, np.cross(z, x), z])
        s.p = p
        s.f = lens / 36 * w
        s.w, s.h = w, h

    def __call__(s, q):
        v = s.R @ (np.asarray(q, float) - s.p)
        return s.w / 2 + s.f * v[0] / -v[2], s.h / 2 - s.f * v[1] / -v[2], -v[2]


def bg(k=1.0):
    return _bg().copy()


@functools.lru_cache(1)
def _bg():
    g = np.clip(1 - np.hypot((XX - W * 0.5) / 1300, (YY - H * 0.42) / 760), 0, 1)[..., None]
    im = np.array(INK, np.float32) + g * np.array([14, 18, 25], np.float32)
    return np.clip(im + (np.random.default_rng(2).random((H, W, 1), np.float32) - 0.5) * 1.8, 0, 255).astype(
        np.uint8
    )


def graph(c, x0, y0, x1, y1, a, xl="", yl="", grid=4):
    line(c, (x0, y1), (x1, y1), (90, 100, 114), 2, a)
    line(c, (x0, y0), (x0, y1), (90, 100, 114), 2, a)
    for i in range(1, grid):
        y = y1 + (y0 - y1) * i / grid
        line(c, (x0, y), (x1, y), (42, 49, 60), 1, a)
    T(c, x1, y1 + 38, xl, 20, DIM, "Medium", a, "r")
    T(c, x0, y0 - 36, yl, 20, DIM, "Medium", a)
