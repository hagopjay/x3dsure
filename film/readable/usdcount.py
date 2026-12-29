import json, glob, collections

J = {}
[J.update(json.load(open(f))) for f in glob.glob("out/usd/j*.json")]
L = {}
[L.update(json.load(open(f))) for f in glob.glob("out/usd/log-*.json")]
B = {r["id"]: r for r in json.load(open("out/mutB-matrix.json"))}
base = {tuple(x[:3]) for x in J["clean"]["nv"] + J["clean"]["px"]}
print("clean", J["clean"])
for f in J:
    if f.startswith("fault"):
        print(f, [x for x in J[f]["nv"] + J[f]["px"] if tuple(x[:3]) not in base], L[f])
new = {i: [x for x in J[i].get("nv", []) + J[i].get("px", []) if tuple(x[:3]) not in base] for i in B}
err = [i for i in B if "err" in J[i]]
imp = [i for i in B if L.get(i, ["ERR"])[0].startswith("ERR")]
print("judge err", len(err), "import refused", len(imp), imp[:5], [L.get(i) for i in imp[:2]])
hit = [i for i in B if new[i]]
print("flagged after trip", len(hit))
print(collections.Counter(x[1] for i in hit for x in new[i]))
for i in hit[:14]:
    print(i, B[i]["what"][:70], new[i][0])
seven = lambda r: not all(r["v"].values())
print(
    "seven at source",
    sum(map(seven, B.values())),
    "after, of those",
    sum(seven(B[i]) for i in hit),
    "only after",
    [i for i in hit if not seven(B[i])],
)
json.dump(dict(hit=hit, refused=imp), open("out/usd/count.json", "w"))
