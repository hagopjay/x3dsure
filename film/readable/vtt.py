import film, re

rec = {}
cur = [0, 0]


def cap(c, t, a, b, big, small="", y=890, sz=46):
    if a <= t < b:
        k = (cur[0], big)
        s = re.sub(r"\{\w\|([^}]*)\}", r"\1", big + ("\n" + small if small else ""))
        q = rec.setdefault(k, [cur[1], cur[1], s])
        q[1] = cur[1]


film.cap = cap
for s in film.SHOTS:
    u = 0.25
    while u < s["d"]:
        cur[:] = [s["n"], s["t0"] + u]
        s["f"](u, s["d"])
        u += 0.5
f = lambda t: "%02d:%02d:%06.3f" % (t // 3600, t % 3600 // 60, t % 60)
X = sorted(rec.values())
X = [(a - 0.25, b + 0.25, s) for a, b, s in X]
T0 = {s["n"]: (s["t0"], s["d"]) for s in film.SHOTS}


def block(n, items, start=0.4, step=None):
    t, d = T0[n]
    step = step or (d - start) / len(items)
    [X.append((t + start + i * step, min(t + d, t + start + (i + 1) * step), s)) for i, s in enumerate(items)]


block("title", ["Seven kinds of sure\nValidation, verification and proof for 3D worlds"])
block(
    "order_q",
    [
        "“The order in which the events are applied is not considered significant.”\nISO/IEC 19775-1, X3D 4.0, clause 4.4.8.3",
        "The standard leaves the order open. A browser may choose any.\nSo a scene is only safe if it is safe in all of them.",
    ],
)
block("table", [f"{a}\n{b}" for a, b, _ in film.TAB], 0.8, 1.5)
block("heur", [f"{a}\n{b}" for a, b in film.HEU], 0.4, 3.2)
block("sources", [f"{a}: {b}" for a, b in film.SRCS])
X.sort()
open("out/captions.vtt", "w").write("WEBVTT\n\n" + "\n".join(f"{f(a)} --> {f(b)}\n{s}\n" for a, b, s in X))
print(len(X), "words", sum(len(s.split()) for *_, s in X))
