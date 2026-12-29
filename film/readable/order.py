import witness as w, room, random, json, numpy as np, time
from z3 import *

allw = {k: True for k in w.PHYS}
out = {}
for v in ("v1", "v2", "v3"):
    R = w.compile_rules(room.RULES[v])
    for od, k in (("file", 1), ("file", 3), ("all", 3)):
        par, e, bad, dep = w.check(R, allw, od, k=k)
        t = w.trace(par, bad) if bad else None
        out[f"{v}-{od}-{k}"] = dict(
            states=len(par), edges=e, trace=[["+".join(o), n] for o, n in t] if t else None
        )
        print(v, od, k, len(par), e, t)


# monkeys: how long does random clicking take?
def monkey(R, od, n, seed, k=3):
    rg = random.Random(seed)
    door = ppl = 0
    c = (0, 0, 0, 0)
    mv = {}
    for i in range(n):
        key = (door, ppl)
        mv.setdefault(key, list(w.moments(door, ppl, k)))
        ev = list(rg.choice(mv[key]))
        if od == "all":
            rg.shuffle(ev)
        else:
            ev.sort(key=w.FILE_ORDER.index)
        for e in ev:
            c = w.fire(R, c, e)
        door = 1 if "open" in ev else 0 if "close" in ev else door
        ppl += ("enter" in ev) - ("leave" in ev)
        if c[1] == 1 and ppl > 0:
            return i + 1
    return None


t = time.time()
R1, R2 = w.compile_rules(room.RULES["v1"]), w.compile_rules(room.RULES["v2"])
out["monkey_v2_file"] = [200000, monkey(R2, "file", 200000, 1)]
out["monkey_v1_single"] = int(np.median([monkey(R1, "file", 10**6, s, 1) for s in range(300)]))
out["monkey_v2_any"] = int(np.median([monkey(R2, "all", 10**6, s) for s in range(300)]))
print({k: v for k, v in out.items() if "monkey" in k}, time.time() - t)
# z3: is the invariant inductive, for any count of people and any controller state?
door, run, cl = Bools("door run cl")
occ = Int("occ")
ev = Int("ev")
inv = lambda r, o: And(Implies(r, o == 0), o >= 0)


def nxt(v3):
    r = If(
        ev == 0,
        False,
        If(ev == 2, BoolVal(False) if v3 else run, If(ev == 5, Or(run, And(Not(door), cl, occ == 0)), run)),
    )
    o = If(ev == 2, occ + 1, If(And(ev == 3, occ > 0), occ - 1, occ))
    return r, o


for v3 in (True, False):
    s = Solver()
    r, o = nxt(v3)
    s.add(inv(run, occ), ev >= 0, ev <= 5, Not(inv(r, o)))
    t = time.time()
    q = s.check()
    print("z3", "v3" if v3 else "v2", q, s.model() if q == sat else "", "%.1f ms" % ((time.time() - t) * 1e3))
    out["z3_" + ("v3" if v3 else "v2")] = str(q)
json.dump(out, open("out/order.json", "w"), default=str, indent=1)
