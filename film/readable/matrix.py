D = __import__("sys").argv[1]
import json, witness as w, multiprocessing as mp, sys


def f(r):
    o = w.run(
        open(f"{D}/{r['id']}.x3d", encoding="utf8")
        .read()
        .replace("<?xml version='1.0' encoding='UTF-8'?>", "")
    )
    return dict(
        r, **{"v": {k: v[0] for k, v in o.items()}, "why": {k: v[1][:2] for k, v in o.items() if not v[0]}}
    )


if __name__ == "__main__":
    R = json.load(open(D + ".json"))
    with mp.get_context("fork").Pool(4) as p:
        R = p.map(f, R, chunksize=4)
    json.dump(R, open(D + "-matrix.json", "w"), indent=0)
    import collections

    c = collections.Counter()
    for r in R:
        for k, v in r["v"].items():
            c[k] += not v
    print(c, "none", sum(all(r["v"].values()) for r in R))
