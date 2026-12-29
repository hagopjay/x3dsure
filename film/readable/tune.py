import numpy as np, room, witness as w

w.BASE = set()
for nm in ("clash", "clear"):
    r = w.parse(room.room(["motion"] if nm == "clash" else []))
    rb = w.robot(r)
    ts = np.arange(0, 6, 0.0005)
    g = np.array([w.gap(w.fk(rb, t / 6), rb[2], rb[3], rb[4], rb[5]) for t in ts])
    c = ts[g <= 0]
    print(
        nm, "min gap mm", g.min() * 1e3, "contact", (c.min(), c.max(), len(c) * 0.5, "ms") if len(c) else None
    )
    for fps in (24, 30, 60, 120):
        f = np.arange(0, 6 * fps) / fps
        gg = [w.gap(w.fk(rb, t / 6), rb[2], rb[3], rb[4], rb[5]) for t in f]
        print("  ", fps, "fps hits", sum(x <= 0 for x in gg), "min", min(gg) * 1e3)
    p = np.array([w.fk(rb, t / 6) for t in (0, 0.9, 2.0, 2.2, 3.3, 4.4, 5.2)])
    print(p[:, 4].round(2).tolist())
    print(w.certify(rb)[0], len(w.certify(rb)[1]))
