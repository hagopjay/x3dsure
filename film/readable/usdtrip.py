"""X3D into Blender through x3d-blender-io, out as USD. python usdtrip.py ids..."""

import bpy, sys, os, json, importlib.util

S = "/home/user/repos/x3d-blender-io/source"
spec = importlib.util.spec_from_file_location("x3dio", S + "/__init__.py", submodule_search_locations=[S])
m = importlib.util.module_from_spec(spec)
sys.modules["x3dio"] = m
spec.loader.exec_module(m)
os.makedirs("out/usd", exist_ok=True)
log = {}
for i in sys.argv[1:]:
    f = (
        "out/room.x3d"
        if i == "clean"
        else f"out/{i}.x3d"
        if i.startswith(("fault-", "room-"))
        else f"out/mutB/{i}.x3d"
    )
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try:
        m.register() if not hasattr(bpy.types, "IMPORT_SCENE_OT_x3d") else None
        r = bpy.ops.import_scene.x3d(filepath=os.path.abspath(f))
        n = len(bpy.data.objects)
        bpy.ops.wm.usd_export(filepath=os.path.abspath(f"out/usd/{i}.usdc"), export_animation=True)
        log[i] = [str(r), n]
    except Exception as e:
        log[i] = ["ERR " + str(e)[:300], 0]
json.dump(log, open(f"out/usd/log-{os.getpid()}.json", "w"))
print(json.dumps(log)[:1500])
