"""What is a verdict worth? The same broken arm path, the same mender, three kinds of answer. Tries until certified."""

import numpy as np, room, witness as w, json, time

rb0 = list(w.robot(w.parse(room.room(["motion"]))))
T = rb0[6]
import numba


def cert(Q):
    rb = list(rb0)
    rb[0] = [(t[0], np.column_stack([t[1][:, :3], Q[:, j]])) for j, t in enumerate(rb0[0])]
    return w.certify(rb), rb


Q0 = np.column_stack([t[1][:, 3] for t in rb0[0]])
ks = rb0[0][0][0]
free = np.arange(3, 6)  # the three middle poses of the carry may move


def gapat(Q, t):
    rb = list(rb0)
    rb[0] = [(q[0], np.column_stack([q[1][:, :3], Q[:, j]])) for j, q in enumerate(rb0[0])]
    return w.gap(w.fk(rb, t / T), rb[2], rb[3], rb[4], rb[5])


def need(Q, m=0.05):  # the job: clear the mast by 50 mm, certified, checked by moving the wall out
    rb = list(rb0)
    rb[0] = [(t[0], np.column_stack([t[1][:, :3], Q[:, j]])) for j, t in enumerate(rb0[0])]
    rb[5] = rb0[5] + m
    return w.certify(rb, 1e-3)[0]


def posed(Q, t):
    rb = list(rb0)
    rb[0] = [(q[0], np.column_stack([q[1][:, :3], Q[:, j]])) for j, q in enumerate(rb0[0])]
    return w.fk(rb, t / T)


def tipat(Q, t):
    return posed(Q, t)[4]


def witness_of(Q, t, m=0.05):
    """what a full counterexample says: the point that meets the mast, the direction that leaves its sweep, and how far.
    The tool crosses the mast sideways, so pushing it back or on along its motion cannot help. The way out is square to the motion, past the tool's nearer end."""
    P = posed(Q, t)
    a, b = P[3], P[4]
    M = rb0[3]
    best = min(np.linspace(0, 1, 401), key=lambda s: np.hypot(*((a + (b - a) * s - M)[[0, 2]])))
    pt = a + (b - a) * best
    v = posed(Q, t + 1e-4) - posed(Q, t - 1e-4)
    v = (v[3] + (v[4] - v[3]) * best) * [1, 0, 1]
    v /= np.linalg.norm(v)
    out = np.cross([0, 1, 0], v)
    out *= -np.sign((b - pt) @ out) or 1
    return pt, out, (pt - b) @ out * 1.0 + rb0[2][2] + rb0[5] + m


def mend(kind, seed, cap=3000):
    g = np.random.default_rng(seed)
    Q = Q0.copy()
    for n in range(1, cap + 1):
        hit = need(Q)
        if hit is None:
            return n - 1
        if kind == "light":  # red or green: guess again from the start
            Q = Q0.copy()
            i = g.choice(np.arange(1, len(ks) - 1))
            j = g.integers(4)
            Q[i, j] += g.normal() * 0.35
        elif kind == "where":  # which moment: change a pose beside it
            i = np.searchsorted(ks, hit / T) - g.integers(2)
            i = np.clip(i, 1, len(ks) - 2)
            Q = Q0.copy()
            Q[i, g.integers(4)] += g.normal() * 0.35
        else:  # the counterexample: the moment, the point, and the way out of the sweep
            pt, out, deep = witness_of(Q, hit)
            i = np.searchsorted(ks, hit / T)
            idx = [max(1, i - 1), min(len(ks) - 2, i)]
            G = np.zeros(Q.shape)
            b = tipat(Q, hit) @ out
            for a in idx:
                for j in range(4):
                    q = Q.copy()
                    q[a, j] += 1e-4
                    G[a, j] = (tipat(q, hit) @ out - b) / 1e-4
            Q = Q + G * deep / max((G**2).sum(), 1e-9)
    return cap


out = {}
for k, N in (("light", 150), ("where", 150), ("counterexample", 1)):
    t = time.time()
    r = [mend(k, s) for s in range(N)]
    out[k] = r
    print(
        k, "median", np.median(r), "mean", np.mean(r), "90%", np.quantile(r, 0.9), "%.1fs" % (time.time() - t)
    )
json.dump(out, open("out/repair.json", "w"))
