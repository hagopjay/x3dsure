import numpy as np, room, witness as w

rb = list(w.robot(w.parse(room.room(["motion"]))))
rc = w.robot(w.parse(room.room([])))
ts = np.arange(1.9, 2.7, 0.0005)
P = [w.fk(rb, t / 6) for t in ts]
C = [w.fk(rc, t / 6) for t in np.arange(0, 6, 0.01)]
tip = np.array([p[4] for p in P])
best = []
for t0 in np.arange(2.0, 2.5, 0.002):
    i = int((t0 - 1.9) / 0.0005)
    q = tip[i]
    d = np.array([q[0], 0, q[2]]) / np.hypot(q[0], q[2])
    for e in np.arange(0.02, 0.05, 0.001):
        m = q + d * e
        m = np.round(m, 3)
        a = np.array([m[0], 0, m[2]])
        b = a + [0, 2.3, 0]
        g = np.array([w.gap(p, rb[2], a, b, 0.008) for p in P[max(0, i - 200) : i + 200]])
        c = ts[max(0, i - 200) : i + 200][g <= 0]
        if len(c) == 0 or len(c) * 0.5 > 15 or len(c) * 0.5 < 11:
            continue
        if any(
            np.any((np.arange(0, 400) / f >= c.min() - 0.0008) & (np.arange(0, 400) / f <= c.max() + 0.0008))
            for f in (24, 30, 60)
        ):
            continue
        cc = min(w.gap(p, rc[2], a, b, 0.008) for p in C)
        best.append((cc, m[0], m[2], c.min(), c.max(), g.min() * 1e3))
best.sort(reverse=True)
print(len(best), best[:6])
