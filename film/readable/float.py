import learn as L, witness as w, room, numpy as np

S = L.solids(w.parse(room.room()))
lo = np.array([s[2] for s in S])
hi = np.array([s[3] for s in S])
T = np.all((lo[:, None] <= hi[None] + 0.003) & (hi[:, None] >= lo[None] - 0.003), 2)
seen = {i for i, s in enumerate(S) if s[0] == "Floor"}
q = list(seen)
while q:
    for j in np.nonzero(T[q.pop()])[0]:
        if j not in seen:
            seen.add(int(j))
            q.append(int(j))
print(len(S), len(S) - len(seen))
for i, s in enumerate(S):
    if i not in seen:
        print(s[0] or "-", s[1], s[2].round(3), s[3].round(3))
