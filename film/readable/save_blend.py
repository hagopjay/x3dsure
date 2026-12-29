import sys

sys.path.insert(0, "/home/user/work")
import plates as P, scene as S, bpy

for f in ("room", "room-seven-faults"):
    O, M = P.begin(f"out/{f}.x3d")
    S.studio()
    S.quality(1600, 900, 48)
    S.cam(*P.HERO)
    sc = bpy.context.scene
    sc.render.fps = 24
    sc.frame_start, sc.frame_end = 0, 143
    n = [
        o
        for o in bpy.data.objects
        if o.name.split(".")[0] in ("Yaw", "Shoulder", "Elbow", "Wrist", "Ball") and o.type == "EMPTY"
    ] or [O[k] for k in ("Yaw", "Shoulder", "Elbow", "Wrist")]
    for i in range(0, 144, 1):
        M.arm(i / 24)
        [o.keyframe_insert("rotation_quaternion", frame=i) for o in n if o.rotation_mode == "QUATERNION"]
    sc.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=f"/home/user/work/deliver/{f}.blend", compress=True)
    print("BLEND", f, [o.name for o in n], {o.rotation_mode for o in n})
