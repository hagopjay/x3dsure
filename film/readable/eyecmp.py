import json, cv2, numpy as np, os, collections

R = json.load(open("out/mutB-matrix.json"))
C = [cv2.imread(f"/tmp/eye/clean-{i}.png").astype(int) for i in range(8)]
C2 = [cv2.imread(f"/tmp/eye/clean2-{i}.png").astype(int) for i in range(8)]
print("control", [int((abs(a - b).max(2) > 8).sum()) for a, b in zip(C, C2)])
cv2.imwrite("/tmp/eye/two.png", np.hstack([C[1], C[5]]))
miss = 0
for r in R:
    n = []
    for i in range(8):
        p = f"/tmp/eye/{r['id']}-{i}.png"
        if not os.path.exists(p):
            n = None
            break
        n.append(int((abs(cv2.imread(p).astype(int) - C[i]).max(2) > 8).sum()))
    r["px"] = n
    miss += n is None
    r["eye"] = n is None or max(n) >= 4  # four pixels of 144,000 in any of eight pictures
json.dump(R, open("out/mutB-matrix.json", "w"), indent=0)
s = [not all(r["v"].values()) for r in R]
e = [r["eye"] for r in R]
print(
    "not drawn",
    miss,
    "eye",
    sum(e),
    "seven",
    sum(s),
    "both",
    sum(a and b for a, b in zip(s, e)),
    "only eye",
    sum(b and not a for a, b in zip(s, e)),
    "only seven",
    sum(a and not b for a, b in zip(s, e)),
    "neither",
    sum(not a and not b for a, b in zip(s, e)),
)
for op in dict.fromkeys(r["op"] for r in R):
    print(
        op,
        sum(r["eye"] for r in R if r["op"] == op),
        sum(not all(r["v"].values()) for r in R if r["op"] == op),
    )
print([(r["id"], r["what"][:70]) for r in R if not r["eye"] and all(r["v"].values())][:60])
only = collections.Counter(tuple(k for k, v in r["v"].items() if not v) for r in R)
print(only)
