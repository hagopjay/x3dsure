from pxr import Usd, UsdGeom, UsdShade
import json, collections, hashlib, numpy as np
from multiprocessing import Pool


def sig(i):
    s = Usd.Stage.Open(f"out/usd/{i}.usdc")
    out = []
    a, b = s.GetStartTimeCode(), s.GetEndTimeCode()
    ts = [a + (b - a) * k / 6 for k in range(7)]
    meta = []
    for p in s.Traverse():
        ud = sorted(
            (x.GetName(), str(x.Get()))
            for x in p.GetAttributes()
            if x.GetName().startswith("userProperties:x3d") and "path" not in x.GetName()
        )
        meta += ud
        if p.IsA(UsdGeom.Mesh):
            m = UsdGeom.Mesh(p)
            P = np.array(m.GetPointsAttr().Get())
            I = np.array(m.GetFaceVertexIndicesAttr().Get())
            q = []
            for t in ts:
                M = np.array(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(t))
                q.append(np.round(P @ M[:3, :3] + M[3, :3], 4) + 0.0)
            mt = UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial()[0]
            sh = (
                []
                if not mt
                else sorted(
                    (x.GetBaseName(), str(x.Get()))
                    for c in mt.GetPrim().GetChildren()
                    for x in UsdShade.Shader(c).GetInputs()
                    if x.Get() is not None
                )
            )
            out.append(hashlib.md5(np.array(q).tobytes() + I.tobytes() + str(sh).encode()).hexdigest())
        elif p.IsA(UsdGeom.Camera) or "Light" in p.GetTypeName():
            out.append(
                str(p.GetTypeName())
                + str(np.round(np.array(UsdGeom.Xformable(p).ComputeLocalToWorldTransform(a)), 4).tolist())
                + str(
                    sorted(
                        (x.GetName(), str(x.Get()))
                        for x in p.GetAttributes()
                        if x.GetName().startswith("inputs") or "focal" in x.GetName()
                    )
                )
            )
    return i, sorted(out)


if __name__ == "__main__":
    ids = [r["id"] for r in json.load(open("out/mutB.json"))]
    hero = ["fault-" + x for x in ("grammar", "meaning", "solid", "order", "motion", "number", "world")]
    with Pool(2) as p:
        S = dict(p.map(sig, ["clean"] + hero + ids, chunksize=8))
    same = [i for i in ids if S[i] == S["clean"]]
    print(
        "same shapes, motion, colours, cameras after the trip",
        len(same),
        collections.Counter(i.split("-")[0] for i in same),
    )
    print({h: S[h] == S["clean"] for h in hero})
    json.dump(same, open("out/usd/same.json", "w"))
