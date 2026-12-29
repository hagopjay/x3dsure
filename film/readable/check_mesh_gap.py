import sys

sys.path.insert(0, "/home/user/work")
import plates as P, scene as S, numpy as np, bpy

O, M = P.begin("out/room-seven-faults.x3d")


def tris(o):
    m = o.data
    m.calc_loop_triangles()
    V = np.array([o.matrix_world @ v.co for v in m.vertices])
    return V, np.array([t.vertices for t in m.loop_triangles])


names = [(n, o) for n, o in O["all"]]
bpy.context.view_layer.update()
import collections


def under(o, a):
    while o:
        if o == a:
            return True
        o = o.parent


arm = [(n, o) for n, o in names if o.type == "MESH" and under(o, O["Yaw"])]
print([n for n, _ in arm])


# distance from tri mesh to vertical axis x=1.416, z=-.326 (x3d) -> blender (1.416,.326)
def d(V, T):
    A = V[T][:, :, :2] - np.array([1.416, 0.326])
    h = V[T][:, :, 2]
    ok = (h.max(1) > 0) & (h.min(1) < 2.4)
    A = A[ok]
    if not len(A):
        return 9
    # inside 2d triangle?
    c = lambda a, b: a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    s = np.stack([c(A[:, i], A[:, (i + 1) % 3]) for i in range(3)], 1)
    ins = (s > 0).all(1) | (s < 0).all(1)
    if ins.any():
        return 0
    m = 9
    for i in range(3):
        a, b = A[:, i], A[:, (i + 1) % 3]
        e = b - a
        t = np.clip(-(a * e).sum(1) / np.maximum((e * e).sum(1), 1e-12), 0, 1)[:, None]
        m = min(m, np.linalg.norm(a + t * e, axis=1).min())
    return m


for t in [
    116 / 60,
    118 / 60,
    1.99,
    1.9972,
    2.0,
    2.0011,
    2.0059,
    2.008,
    2.0153,
    121 / 60,
    2.02,
    2.026,
    123 / 60,
]:
    M.arm(t)
    bpy.context.view_layer.update()
    print(
        "%.4f" % t,
        {
            n + str(i): round((d(*tris(o)) - 0.008) * 1000, 1)
            for i, (n, o) in enumerate(arm)
            if (d(*tris(o))) < 0.3
        },
    )
