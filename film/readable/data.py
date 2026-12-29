import numpy as np, json, witness as w, room, fem, math
from fractions import Fraction as Fr

# exact orientation map (after Kettner, Mehlhorn, Pion, Schirra, Yap 2008)
n = 256
u = 2.0**-53
q = (12.0, 12.0)
r = (24.0, 24.0)
x = 0.5 + np.arange(n) * u
X, Y = np.meshgrid(x, x)
f = np.sign((q[0] - X) * (r[1] - Y) - (q[1] - Y) * (r[0] - X)).astype(int)
i = np.arange(n)
I, J = np.meshgrid(i, i)
# exact: det = (12-x)(24-y)-(12-y)(24-x) = 12(y-x)... sign of (Y-X) scaled; check with fractions
k = [
    int(
        np.sign(
            float(
                (Fr(12) - Fr(X[a, b])) * (Fr(24) - Fr(Y[a, b]))
                - (Fr(12) - Fr(Y[a, b])) * (Fr(24) - Fr(X[a, b]))
            )
        )
    )
    for a in range(0, n, 1)
    for b in range(0, n, 1)
]
ex = np.array(k).reshape(n, n)
wrong = f != ex
print(
    "orientation wrong",
    wrong.sum(),
    wrong.mean(),
    "said zero",
    (f == 0).sum(),
    "opposite",
    (f * ex < 0).sum(),
)
np.savez("out/orient.npz", f=f, ex=ex)
# configuration space: yaw against shoulder at the moment of the carry, quadtree of certified squares
rb = list(w.robot(w.parse(room.room(["motion"]))))
L = np.linalg.norm(rb[1], axis=1)
k0 = 2.0076 / 6
q0 = [float(np.interp(k0, t[0], t[1][:, 3])) for t in rb[0]]
print("q at the clash", q0)
ax = [rb[0][j][1][0, :3] for j in range(4)]


def g(y, s):
    a = [y, s, q0[2], q0[3]]
    P = []
    M = np.eye(3)
    p = np.zeros(3)
    for j in range(4):
        p = p + M @ rb[1][j]
        P.append(p)
        M = M @ w.rot(ax[j], a[j])
    P.append(p + M @ rb[1][4])
    return w.gap(np.array(P), rb[2], rb[3], rb[4], rb[5])


reach = L[2] + L[3] + L[4]
Y0, Y1, S0, S1 = -1.4, 1.6, -1.25, 0.35
out = []
st = [(Y0 + i * 0.1, S0 + j * 0.1, 0.1) for i in range(30) for j in range(16)]
while st:
    y, s, h = st.pop()
    d = g(y + h / 2, s + h / 2)
    R = reach * (h / 2 + h / 2)
    if d > R:
        out.append((y, s, h, 1, d))
    elif d <= 0 and -d > R * 1.0:
        out.append((y, s, h, -1, d))
    elif h < 0.1 / 60:
        out.append((y, s, h, 0 if abs(d) < R else np.sign(d), d))
    else:
        st += [(y + a * h / 2, s + b * h / 2, h / 2) for a in (0, 1) for b in (0, 1)]
out = np.array(out)
print(
    "cspace", len(out), {k: round(float((out[out[:, 3] == k][:, 2] ** 2).sum() / 4.8), 4) for k in (-1, 0, 1)}
)


def path(fl):
    t = w.robot(w.parse(room.room(fl)))[0]
    ks = np.linspace(0, 1, 1201)
    return np.array([[np.interp(k, t[j][0], t[j][1][:, 3]) for j in range(4)] for k in ks])


np.savez("out/cspace.npz", q=out, clash=path(["motion"]), clear=path([]))
# certificates
for nm, fl in (("clash", ["motion"]), ("clear", [])):
    R = w.robot(w.parse(room.room(fl)))
    ks = np.arange(0, 6, 0.001)
    gg = [w.gap(w.fk(R, t / 6), R[2], R[3], R[4], R[5]) for t in ks]
    c = w.certify(R)
    np.savez(f"out/cert-{nm}.npz", t=ks, g=gg, seg=np.array(c[1]))
    print(nm, c[0], len(c[1]), min(gg))
R = w.robot(w.parse(room.room(["motion"])))
ts = np.arange(1.99, 2.03, 0.0001)
gg = np.array([w.gap(w.fk(R, t / 6), R[2], R[3], R[4], R[5]) for t in ts])
hit = ts[gg <= 0]
print(
    "contact",
    hit.min(),
    hit.max(),
    gg.min(),
    "gap at 2.0",
    gg[abs(ts - 2.0).argmin()],
    "gap at 2.01667",
    gg[abs(ts - 121 / 60).argmin()],
)
np.savez("out/contact.npz", t=ts, g=gg)
p = [w.fk(R, t / 6)[4] for t in (2.0, 2.0166)]
print("tip speed", np.linalg.norm(p[1] - p[0]) / 0.0166)
# solver
M = {
    str(b): [w_[0] for w_ in [fem.mms(n, b) for n in (4, 8, 16, 32, 64, 128)]]
    for b in (None, "sample", "shear")
}
B = {
    str(b): [float(fem.bracket(n, b)[4] * 1e3) for n in (2, 4, 8, 16, 32, 64)]
    for b in (None, "load", "shear")
}
a = B["None"]
gci = []
for i in range(2, 6):
    p = math.log2((a[i - 1] - a[i - 2]) / (a[i] - a[i - 1]))
    gci.append((p, 1.25 * abs(a[i] - a[i - 1]) / (2**p - 1)))
print("GCI", gci, "ref", fem.reference() * 1e3)
json.dump(
    dict(
        mms={k: [float(x) for x in v] for k, v in M.items()}, br=B, gci=gci, ref=float(fem.reference() * 1e3)
    ),
    open("out/solver.json", "w"),
)
G = w.GAL
n8 = np.arange(1, 9)
c = (G * n8**2).sum() / (n8**4).sum()
print("galileo fit", c, np.round(G - c * n8**2, 1), "exp", np.polyfit(np.log(n8), np.log(G), 1))
a57 = 5 / 7 * 9.80665 * math.sin(math.radians(1.7))
print(
    "Drake: first beat roll/slide punti",
    0.5 * a57 * 0.55**2 / 0.00095,
    0.5 * a57 * 1.4 * 0.55**2 / 0.00095,
    c,
)
