"""The X3D file, read back and dressed for Cycles. Geometry and places come from the file; light, finish and bevels are added here."""

import bpy, math, numpy as np, sys, re
from mathutils import Matrix, Vector, Quaternion
from lxml import etree

sys.path.insert(0, "/home/user/work")
F = lambda s: [float(x) for x in s.replace(",", " ").split()]


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    return s


def nodes(m):
    m.use_nodes = True
    return m.node_tree.nodes, m.node_tree.links


def material(name, base, metal=0, rough=0.5, emit=None, es=1, trans=0, kind=""):
    m = bpy.data.materials.new(name)
    n, l = nodes(m)
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = es
    if trans:
        # one thin sheet: tinted, with a faint edge-on reflection
        n.clear()
        o = n.new("ShaderNodeOutputMaterial")
        mx = n.new("ShaderNodeMixShader")
        t = n.new("ShaderNodeBsdfTransparent")
        g = n.new("ShaderNodeBsdfGlossy")
        f = n.new("ShaderNodeLayerWeight")
        mm = n.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        mm.inputs[1].default_value = 0.35
        t.inputs[0].default_value = (
            (*[0.62 + 0.36 * c for c in base], 1) if trans > 0.6 else (*[0.15 + 0.85 * c for c in base], 1)
        )
        g.inputs["Roughness"].default_value = 0.12
        f.inputs[0].default_value = 0.25
        l.new(f.outputs["Facing"], mm.inputs[0])
        l.new(mm.outputs[0], mx.inputs[0])
        l.new(t.outputs[0], mx.inputs[1])
        l.new(g.outputs[0], mx.inputs[2])
        l.new(mx.outputs[0], o.inputs[0])
        return m
    if kind in ("concrete", "plaster", "wood", "cast", "brushed"):
        c = n.new("ShaderNodeTexCoord")
        mp = n.new("ShaderNodeMapping")
        l.new(c.outputs["Object"], mp.inputs[0])
        t = n.new("ShaderNodeTexNoise")
        l.new(mp.outputs[0], t.inputs["Vector"])
        sc, de, s0, bump, var = dict(
            concrete=(1.6, 5, (1, 1, 1), 0.04, 0.10),
            plaster=(4, 3, (1, 1, 1), 0.0, 0.06),
            wood=(4, 5, (1, 16, 16), 0.03, 0.4),
            cast=(75, 4, (1, 1, 1), 0.10, 0.10),
            brushed=(9, 5, (1, 60, 1), 0.03, 0.1),
        )[kind]
        mp.inputs["Scale"].default_value = s0
        t.inputs["Scale"].default_value = sc
        t.inputs["Detail"].default_value = de
        r = n.new("ShaderNodeMapRange")
        r.inputs[1].default_value = 0.3
        r.inputs[2].default_value = 0.7
        r.inputs[3].default_value = 1 - var
        r.inputs[4].default_value = 1 + var
        l.new(t.outputs[0], r.inputs[0])
        h = n.new("ShaderNodeHueSaturation")
        h.inputs["Color"].default_value = (*base, 1)
        l.new(r.outputs[0], h.inputs["Value"])
        l.new(h.outputs[0], b.inputs["Base Color"])
        rr = n.new("ShaderNodeMapRange")
        rr.inputs[1].default_value = 0.3
        rr.inputs[2].default_value = 0.7
        rr.inputs[3].default_value = max(0.05, rough - 0.08)
        rr.inputs[4].default_value = min(1, rough + 0.08)
        l.new(t.outputs[0], rr.inputs[0])
        l.new(rr.outputs[0], b.inputs["Roughness"])
        bp = n.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.02
        l.new(t.outputs[0], bp.inputs["Height"])
        l.new(bp.outputs[0], b.inputs["Normal"])
    return m


def mesh(name, V, Fc, mat, parent, smooth=False, bevel=0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in Fc])
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    if mat:
        me.materials.append(mat)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if bevel:
        b = o.modifiers.new("b", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.limit_method = "ANGLE"
        b.harden_normals = False
    return o


def box(name, s, mat, parent, bevel=None):
    x, y, z = [a / 2 for a in s]
    V = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    Fc = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return mesh(name, V, Fc, mat, parent, bevel=min(0.008, min(s) * 0.18) if bevel is None else bevel)


def cyl(name, r, h, mat, parent, n=48, bevel=None):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    V = [(r * np.cos(t), -h / 2, r * np.sin(t)) for t in a] + [
        (r * np.cos(t), h / 2, r * np.sin(t)) for t in a
    ]
    Fc = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [
        (i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)
    ]
    o = mesh(name, V, Fc, mat, parent, bevel=min(0.006, r * 0.15, h * 0.15) if bevel is None else bevel)
    for p in o.data.polygons:
        p.use_smooth = len(p.vertices) == 4
    return o


def ball(name, r, mat, parent, loc=(0, 0, 0), seg=48):
    import bmesh

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat) if mat else None
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def empty(name, parent):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


sh_p = lambda e: e.find("Appearance/PhysicalMaterial")
KIND = dict(
    Floor="concrete",
    WallBack="plaster",
    WallLeft="plaster",
    BenchPick="wood",
    BenchPlace="wood",
    Incline="wood",
    Casting="cast",
    Crate="wood",
    Bracket="brushed",
)


def load(xml, dress=True):
    """returns {DEF: object}. Root is turned so that X3D's Y is up in Blender"""
    r = etree.fromstring(xml.encode(), etree.XMLParser(huge_tree=True))
    root = empty("X3D", None)
    root.rotation_euler = (math.pi / 2, 0, 0)
    O = {"X3D": root}
    cache = {}

    def mat(sh, owner):
        p = sh.find("Appearance/PhysicalMaterial")
        b = tuple(F(p.get("baseColor", "1 1 1")))
        me, ro, tr = (
            float(p.get("metallic", 1)),
            float(p.get("roughness", 1)),
            float(p.get("transparency", 0)),
        )
        em = p.get("emissiveColor")
        k = KIND.get(owner, "")
        if min(b) > 0.8 and owner == "Incline":
            k = ""
        if me > 0.8 and owner == "Incline":
            k = ""
        if max(b) < 0.13:
            k = ""
        key = (b, me, ro, tr, em, k)
        if key not in cache:
            cache[key] = material(
                owner or "m", b, me, ro, F(em) if em and dress else None, 6, tr, k if dress else ""
            )
        return cache[key]

    def go(e, par, owner):
        if e.tag == "Transform":
            owner = e.get("DEF") or owner
            o = empty(e.get("DEF") or "T", par)
            o.location = F(e.get("translation", "0 0 0"))
            q = F(e.get("rotation", "0 0 1 0"))
            o.rotation_mode = "QUATERNION"
            o.rotation_quaternion = Quaternion(q[:3], q[3])
            if e.get("DEF"):
                O[e.get("DEF")] = o
            par = o
        if e.tag == "Shape":
            m = mat(e, owner)
            g = [c for c in e if c.tag != "Appearance"][0]
            nm = e.get("DEF") or owner or "s"
            if g.tag == "Box" and float((sh_p(e).get("transparency") or 0)) > 0:
                x, y, z = F(g.get("size"))
                V = (
                    [(-x / 2, -y / 2, 0), (x / 2, -y / 2, 0), (x / 2, y / 2, 0), (-x / 2, y / 2, 0)]
                    if x > z
                    else [(0, -y / 2, -z / 2), (0, -y / 2, z / 2), (0, y / 2, z / 2), (0, y / 2, -z / 2)]
                )
                o = mesh(nm, V, [(0, 1, 2, 3)], m, par)
            elif g.tag == "Box":
                o = box(nm, F(g.get("size")), m, par)
            elif g.tag == "Cylinder":
                o = cyl(nm, float(g.get("radius")), float(g.get("height")), m, par)
            elif g.tag == "Sphere":
                o = ball(nm, float(g.get("radius")), m, par)
            else:
                P = np.array(F(g.find("Coordinate").get("point"))).reshape(-1, 3)
                I = []
                q = []
                for i in g.get("coordIndex").split():
                    if i == "-1":
                        I.append(q)
                        q = []
                    else:
                        q.append(int(i))
                o = mesh(
                    nm, P, I, m, par, smooth=nm == "CastingShape", bevel=0.003 if nm != "CastingShape" else 0
                )
            O.setdefault(nm, o)
            O.setdefault("all", []).append((owner, o))
        for c in e:
            if isinstance(c.tag, str):
                go(c, par, owner)

    for c in r.find("Scene"):
        if isinstance(c.tag, str):
            go(c, root, "")
    O["xml"] = r
    return O


class Moves:
    def __init__(s, O):
        r = O["xml"]
        s.O = O
        s.T = 6.0
        f = lambda n: next(e for e in r.iter() if e.get("DEF") == n)
        s.tr = {
            n: (F(f(n + "Path").get("key")), np.array(F(f(n + "Path").get("keyValue"))).reshape(-1, 4))
            for n in ("Yaw", "Shoulder", "Elbow", "Wrist")
        }
        b = f("BallPath")
        s.ball = (F(b.get("key")), np.array(F(b.get("keyValue"))).reshape(-1, 3))

    def arm(s, t):
        u = (t / s.T) % 1
        for n, (k, v) in s.tr.items():
            s.O[n].rotation_quaternion = Quaternion(v[0, :3], float(np.interp(u, k, v[:, 3])))

    def roll(s, u):
        p = [np.interp(u, s.ball[0], s.ball[1][:, i]) for i in range(3)]
        s.O["Ball"].location = p
        s.O["Ball"].rotation_quaternion = Quaternion((0, 0, 1), -(p[0] + 1.04) / 0.02)


def yup(p):
    return Vector((p[0], -p[2], p[1]))


def cam(p, t, lens=35, dof=None, f=4, roll=0):
    s = bpy.context.scene
    if not s.camera:
        c = bpy.data.cameras.new("cam")
        o = bpy.data.objects.new("cam", c)
        s.collection.objects.link(o)
        s.camera = o
    o = s.camera
    P, T = yup(p), yup(t)
    o.location = P
    q = (T - P).to_track_quat("-Z", "Y")
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = q
    o.data.lens = lens
    o.data.sensor_width = 36
    o.data.clip_start = 0.01
    if dof:
        o.data.dof.use_dof = True
        o.data.dof.focus_distance = (yup(dof) - P).length
        o.data.dof.aperture_fstop = f
    else:
        o.data.dof.use_dof = False
    return o


def area(p, t, size, power, col=(1, 1, 1), sy=None, vis=False):
    l = bpy.data.lights.new("a", "AREA")
    l.energy = power
    l.color = col
    l.size = size
    if sy:
        l.shape = "RECTANGLE"
        l.size_y = sy
    o = bpy.data.objects.new("a", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = yup(p)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = (yup(t) - yup(p)).to_track_quat("-Z", "Y")
    o.visible_camera = vis
    return o


def world(c=(0.02, 0.025, 0.035), s=1):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*c, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = s


def studio(k=1):
    world((0.04, 0.055, 0.085), 0.32 * k)
    area((2.6, 4.3, 2.6), (0.6, 0.5, 0.2), 1.5, 430 * k, (1, 0.88, 0.72), 1.5)
    area((-3.6, 3.9, -1.8), (-0.6, 0.6, -1), 1.8, 170 * k, (0.55, 0.72, 1), 1)
    area((5.6, 3.4, -3.2), (1, 0.9, -0.8), 1.6, 210 * k, (0.62, 0.78, 1), 1.0)
    area((3.8, 2.6, 6.6), (2.4, 0.9, 1.6), 1.8, 70 * k, (1, 0.82, 0.62), 1.2)


def quality(w=1600, h=900, spp=32, bounces=3):
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    c = s.cycles
    c.samples = spp
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.denoising_prefilter = "FAST"
    c.max_bounces = bounces
    c.diffuse_bounces = 2
    c.glossy_bounces = 2
    c.transparent_max_bounces = 12
    c.transmission_bounces = 3
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.sample_clamp_indirect = 4
    s.render.use_persistent_data = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 15
    c.seed = 1


def shot(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def project(p, w=1920, h=1080):
    """X3D point to pixels, with this camera"""
    from bpy_extras.object_utils import world_to_camera_view as f

    bpy.context.view_layer.update()
    q = f(bpy.context.scene, bpy.context.scene.camera, yup(p))
    return q.x * w, (1 - q.y) * h, q.z


def person(name, parent, col, h=1.72):
    o = empty(name, parent)
    m = material(name, col, 0, 0.45)
    prof = [
        (0, 0),
        (0.115, 0.0),
        (0.13, 0.03),
        (0.12, 0.3),
        (0.135, 0.62),
        (0.16, 0.86),
        (0.2, 1.18),
        (0.205, 1.32),
        (0.16, 1.42),
        (0.07, 1.47),
        (0.055, 1.5),
        (0, 1.5),
    ]
    n = 40
    V = []
    Fc = []
    # a turned peg figure
    k = [(r * h / 1.72, y * h / 1.72) for r, y in prof]
    for r, y in k[1:-1]:
        V += [(r * np.cos(a), y, r * np.sin(a) * 0.78) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    for j in range(len(k) - 3):
        Fc += [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for i in range(n)]
    b = mesh(name + "b", V, Fc, m, o, smooth=True)
    s = b.modifiers.new("s", "SUBSURF")
    s.levels = s.render_levels = 1
    ball(name + "h", 0.115, m, o, (0, 1.6 * h / 1.72, 0))
    return o
