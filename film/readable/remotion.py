import sys

sys.path.insert(0, "/home/user/work")
import json, witness as w, multiprocessing as mp


def f(a):
    d, i = a
    x = (
        open(f"out/mut{d}/{i}.x3d", encoding="utf8")
        .read()
        .replace("<?xml version='1.0' encoding='UTF-8'?>", "")
    )
    try:
        return w.motion(x)
    except Exception as e:
        return False, [str(e)[:200]]


if __name__ == "__main__":
    print(w.run.__doc__)
    for d in "AB":
        R = json.load(open(f"out/mut{d}-matrix.json"))
        with mp.get_context("fork").Pool(3) as p:
            N = p.map(f, [(d, r["id"]) for r in R], chunksize=4)
        ch = [(r["id"], r["what"], r["v"]["motion"], n) for r, n in zip(R, N) if r["v"]["motion"] != n[0]]
        print(d, "changed", ch)
        for r, n in zip(R, N):
            r["v"]["motion"] = n[0]
            r["why"].pop("motion", None)
            if not n[0]:
                r["why"]["motion"] = n[1][:2]
        json.dump(R, open(f"out/mut{d}-matrix.json", "w"), indent=0)
        print(d, "caught by the seven", sum(not all(r["v"].values()) for r in R))
    for h in ("grammar", "meaning", "solid", "order", "motion", "number", "world"):
        o = w.run(open(f"out/fault-{h}.x3d").read())
        print(h, [k for k, v in o.items() if not v[0]])
    o = w.run(open("out/room-seven-faults.x3d").read())
    print("all", [k for k, v in o.items() if not v[0]])
    print("clean", [k for k, v in w.run(open("out/room.x3d").read()).items() if not v[0]])
