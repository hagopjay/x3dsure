"""A carry that looks clear in every frame: the tool sweeps past the mast sideways, between frame 120 and 121."""

import numpy as np, room, witness as w, copy

Q = room.Q["clash"]
base = copy.deepcopy(Q)
az = np.arctan2(0.326, 1.416)
best = []
ts = np.arange(1.95, 2.07, 0.0002)
for sh in (0.45, 0.5, 0.55, 0.6):
    for el in (1.0, 1.1, 1.2):
        for tot in (1.9, 2.1, 2.3):
            wr = tot - sh - el
            Q[3] = [-1.25, sh - 0.1, el, wr]
            Q[4] = [0.35, sh, el, wr]
            Q[5] = [1.45, sh, el, wr]
            rb = w.robot(w.parse(room.room(["motion"])))
            g = np.array([w.gap(w.fk(rb, t / 6), rb[2], rb[3], rb[4], rb[5]) for t in ts])
            hit = ts[g <= 0]
            if len(hit) and hit[-1] - hit[0] < 0.016:
                P = [w.fk(rb, t / 6)[4] for t in (2.0, 2.001)]
                best.append(
                    (
                        round((hit[-1] - hit[0]) * 1e3, 1),
                        round((hit[0] + hit[-1]) / 2, 4),
                        round(g.min() * 1e3, 1),
                        (sh, el, round(wr, 2)),
                        round(np.linalg.norm(P[1] - P[0]) / 0.001, 2),
                    )
                )
for b in best:
    print(b)
