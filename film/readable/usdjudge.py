import sys, json, collections, logging

logging.disable(50)
from omni.asset_validator import ValidationEngine
from pxr import Usd, UsdValidation, Plug


def judge(f):
    e = ValidationEngine(init_rules=True)
    r = e.validate(f)
    c = collections.Counter()
    for i in r.issues():
        c[(str(i.severity).split(".")[-1], i.rule.__name__ if i.rule else "?", str(i.message)[:110])] += 1
    st = Usd.Stage.Open(f)
    v = UsdValidation.ValidationContext(UsdValidation.ValidationRegistry().GetOrLoadAllValidators())
    u = collections.Counter()
    for q in v.Validate(st):
        u[(str(q.GetType()).split(".")[-1], q.GetName(), q.GetMessage()[:110])] += 1
    return c, u


out = {}
for i in sys.argv[2:]:
    try:
        c, u = judge(f"out/usd/{i}.usdc")
        out[i] = dict(nv=[[*k, n] for k, n in c.items()], px=[[*k, n] for k, n in u.items()])
    except Exception as e:
        out[i] = dict(err=str(e)[:200])
json.dump(out, open(sys.argv[1], "w"))
if len(out) < 4:
    print(json.dumps(out, indent=0)[:3500])
