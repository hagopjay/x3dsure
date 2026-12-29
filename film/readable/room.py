"""One X3D room that carries its own evidence. room(flaws=...) returns the X3D text.
Everything the seven witnesses need is read back from the file, never from this script."""

import numpy as np, math, os

G = 9.80665


# ---------- the casting: genus 2, from an implicit surface
def casting():
    from skimage.measure import marching_cubes

    n = 34
    g = np.linspace(-1.15, 1.15, n)
    X, Y, Z = np.meshgrid(g * 1.25, g * 0.55, g * 0.8, indexing="ij")

    def tor(cx, R, r):
        return np.sqrt((np.sqrt((X - cx) ** 2 + Z**2) - R) ** 2 + Y**2) - r

    a = tor(-0.55, 0.46, 0.2)
    b = tor(0.55, 0.46, 0.2)
    k = 0.12
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    f = b * (1 - h) + a * h - k * h * (1 - h)
    for sx in (-1.02, 0, 1.02):
        c = np.maximum(np.sqrt((X - sx) ** 2 + Z**2) - 0.17, np.abs(Y) - 0.36)
        h = np.clip(0.5 + 0.5 * (c - f) / 0.09, 0, 1)
        f = c * (1 - h) + f * h - 0.09 * h * (1 - h)
    v, t, _, _ = marching_cubes(f, 0)
    s = np.array([2.3 * 1.25, 2.3 * 0.55, 2.3 * 0.8]) / (n - 1)
    v = v * s - np.array([1.15 * 1.25, 1.15 * 0.55, 1.15 * 0.8])
    # weld at stored precision, drop slivers that collapse
    v = np.round(v * 0.2, 4)
    u, inv = np.unique(v, axis=0, return_inverse=True)
    t = inv.reshape(-1)[t]
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
    vol = np.einsum("ij,ij->i", u[t[:, 0]], np.cross(u[t[:, 1]], u[t[:, 2]])).sum() / 6
    if vol < 0:
        t = t[:, ::-1]
    used = np.unique(t)
    m = -np.ones(len(u), int)
    m[used] = np.arange(len(used))
    return u[used], m[t]


# ---------- the arm: 4 joints, radians, keys on a 6 s loop
CYCLE = 6.0
KEYS = [0, 0.10, 0.20, 0.27, 0.34, 0.44, 0.54, 0.62, 0.74, 0.86, 1]
Q = {  # yaw, shoulder (from vertical), elbow, wrist
    "clash": [
        [-1.25, 0.55, 1.30, 1.2],
        [-1.25, 0.95, 1.35, 0.84],
        [-1.25, 0.95, 1.35, 0.84],
        [-1.25, 0.45, 1.20, 1.4],
        [0.35, 0.62, 1.02, 1.45],
        [1.45, 0.62, 1.02, 1.45],
        [1.45, 0.98, 1.30, 0.86],
        [1.45, 0.98, 1.30, 0.86],
        [1.45, 0.45, 1.30, 1.3],
        [0.2, 0.30, 1.55, 1.2],
        [-1.25, 0.55, 1.30, 1.2],
    ]
}
Q["clear"] = [list(r) for r in Q["clash"]]
Q["clash"][3] = [-1.25, 0.40, 1.20, 0.6]
Q["clash"][4] = [0.35, 0.50, 1.20, 0.6]
Q["clash"][5] = [1.45, 0.50, 1.20, 0.6]  # tool held outward: it sweeps past the mast
Q["clear"][3] = [-1.25, 0.05, 1.55, 1.5]
Q["clear"][4] = [0.35, 0.05, 1.62, 1.45]
Q["clear"][5] = [1.45, 0.40, 1.30, 1.4]
for _p in ("clash", "clear"):
    Q[_p][8] = [1.45, 0.02, 1.62, 1.5]
    Q[_p][9] = [0.2, 0.02, 1.62, 1.45]
ARM = dict(base=0.55, l1=0.95, l2=0.85, l3=0.28, r1=0.075, r2=0.055, r3=0.028)
MAST = dict(x=1.416, z=-0.326, r=0.008, h=2.3)
# ---------- the cell's logic. event | guard | effect. Read by the Script and by the model checker.
R_COMMON = [
    "open | true | door=1; run=0; cleared=0",
    "close | true | door=0",
    "leave | true | occ=occ-1",
    "halt | true | run=0",
]
RULES = {
    "v1": ["enter | true | occ=occ+1"]
    + R_COMMON
    + ["reset | occ==0 | cleared=1", "start | door==0 && cleared==1 | run=1; cleared=0"],
    "v2": ["enter | true | occ=occ+1"]
    + R_COMMON
    + ["reset | occ==0 | cleared=1", "start | door==0 && cleared==1 && occ==0 | run=1; cleared=0"],
    "v3": ["enter | true | occ=occ+1; run=0; cleared=0"]
    + R_COMMON
    + ["reset | occ==0 | cleared=1", "start | door==0 && cleared==1 && occ==0 | run=1; cleared=0"],
}
SCRIPT = """ecmascript:
var s={door:0,run:0,cleared:0,occ:0};
function ev(name){
  for (var i=0;i&lt;rules.length;i++){
    var p=rules[i].split('|'); if (p[0].trim()!==name) continue;
    var g=p[1].trim(), ok=true;
    if (g!=='true') g.split('&amp;&amp;').forEach(function(c){var q=c.split('==');if(s[q[0].trim()]!==Number(q[1]))ok=false;});
    if (!ok) continue;
    p[2].split(';').forEach(function(a){var q=a.split('=');var m=q[1].match(/^\\s*([a-z]+)\\s*([+-])\\s*(\\d+)/);
      s[q[0].trim()]= m ? s[m[1]]+(m[2]==='+'?1:-1)*Number(m[3]) : Number(q[1]);});
  }
  run_changed=(s.run===1); state_changed=new SFString(JSON.stringify(s));
}
function door(v){ev(v?'open':'close');}
function beam(v){ev(v?'enter':'leave');}
function reset(v){if(v)ev('reset');}
function start(v){if(v)ev('start');}
"""


def fmt(a, p=5):
    return " ".join(("%.*f" % (p, x)).rstrip("0").rstrip(".") if x else "0" for x in np.ravel(a))


def mat(rgb, metal=0, rough=0.5, em=None, tr=0, extra=""):
    return (
        f'<Appearance><PhysicalMaterial baseColor="{fmt(rgb, 3)}" metallic="{metal}" roughness="{rough}" transparency="{tr}"'
        + (f' emissiveColor="{fmt(em, 3)}"' if em else "")
        + f"{extra}/></Appearance>"
    )


def shape(geo, m, d=""):
    return f"<Shape{' DEF=%r' % d if d else ''}>{m}{geo}</Shape>".replace("'", '"')


def T(t, body, r=None, d="", extra=""):
    i = body.find("<MetadataSet")
    if i > 0:
        body = body[i:] + body[:i]  # the schema wants metadata before the children
    return (
        f'<Transform{" DEF=%s" % chr(34) + d + chr(34) if d else ""} translation="{fmt(t)}"'
        + (f' rotation="{fmt(r)}"' if r else "")
        + f"{extra}>{body}</Transform>"
    )


def box(s):
    return f'<Box size="{fmt(s)}"/>'


def cyl(r, h):
    return f'<Cylinder radius="{r}" height="{h}"/>'


def room(flaws=(), title="the-room"):
    F = set(flaws)
    v, t = casting()
    if "solid" in F:
        c = v[t].mean(1)
        k = np.argmin(c[:, 1] + 0.3 * abs(c[:, 0] - 0.1) + 0.3 * abs(c[:, 2]))
        t = np.delete(t, k, 0)
    steel = (0.55, 0.57, 0.6)
    org = (0.95, 0.38, 0.06)
    dark = (0.07, 0.075, 0.085)
    wood = (0.42, 0.26, 0.13)
    o = []
    # room shell
    o.append(T((0, -0.05, 0), shape(box((13, 0.1, 10)), mat((0.16, 0.17, 0.18), 0, 0.55)), d="Floor"))
    o.append(T((0, 2.2, -5), shape(box((13, 4.5, 0.12)), mat((0.2, 0.21, 0.23), 0, 0.8)), d="WallBack"))
    o.append(T((-6.5, 2.2, 0), shape(box((0.12, 4.5, 10)), mat((0.2, 0.21, 0.23), 0, 0.8)), d="WallLeft"))
    # arm
    A = ARM
    joint = lambda r, h: shape(cyl(r, h), mat(dark, 0.6, 0.35))
    link = lambda l, r: T((0, l / 2, 0), shape(box((r * 1.7, l, r * 1.7)), mat(org, 0.1, 0.35)))
    hand = T((0, A["l3"] / 2, 0), shape(cyl(A["r3"], A["l3"]), mat(steel, 1, 0.25)))
    ax = T((0, 0, 0), joint(0.09, 0.2), r=(1, 0, 0, math.pi / 2))
    wrist = T((0, A["l2"], 0), ax + hand, d="Wrist")
    elbow = T((0, A["l1"], 0), ax + link(A["l2"], A["r2"]) + wrist, d="Elbow")
    sh = T(
        (0, A["base"], 0),
        T((0, 0, 0), joint(0.13, 0.28), r=(1, 0, 0, math.pi / 2)) + link(A["l1"], A["r1"]) + elbow,
        d="Shoulder",
    )
    o.append(
        T((0, A["base"] / 2 - 0.05, 0), shape(cyl(0.2, A["base"] - 0.1), mat(dark, 0.5, 0.4)), d="Pedestal")
    )
    o.append(T((0, 0, 0), sh, d="Yaw"))
    M = MAST
    o.append(
        T((M["x"], M["h"] / 2, M["z"]), shape(cyl(M["r"], M["h"]), mat((0.85, 0.87, 0.9), 1, 0.2)), d="Mast")
    )
    # benches and casting
    for nm, x, z in (("BenchPick", 0.55, 1.75), ("BenchPlace", 0.2, -1.75)):
        o.append(
            T(
                (x, 0.4, z),
                shape(box((1.1, 0.06, 0.8)), mat(wood, 0, 0.5))
                + "".join(
                    T((a, -0.2, b), shape(box((0.05, 0.4, 0.05)), mat(dark, 0.5, 0.4)))
                    for a in (-0.5, 0.5)
                    for b in (-0.35, 0.35)
                ),
                d=nm,
            )
        )
    ci = " ".join("%d %d %d -1" % tuple(q) for q in t)
    o.append(
        T(
            (3.3, 1.072, 0.4),
            shape(
                f'<IndexedFaceSet solid="true" coordIndex="{ci}"><Coordinate point="{fmt(v, 4)}"/></IndexedFaceSet>',
                mat((0.62, 0.63, 0.66), 0.9, 0.38),
                "CastingShape",
            )
            + '<MetadataSet name="claim" containerField="metadata"><MetadataInteger name="handles" containerField="value" value="2"/><MetadataString name="solid" containerField="value" value=\'"closed"\'/></MetadataSet>',
            d="Casting",
        )
    )
    o.append(T((3.3, 0.5, 0.4), shape(cyl(0.32, 1.0), mat((0.12, 0.125, 0.14), 0, 0.4)), d="Plinth"))
    # bracket and crate. The claim is a number with units, load and method.
    defl = 0.4182 if "number" in F else None
    import fem

    w = fem.reference()
    dv = w * (1 / 1.04) if "number" in F else w
    prof = np.array([[0, 0, 0], [0.6, 0, 0], [0.6, -0.06, 0], [0, -0.2, 0]])
    th = 0.02
    pts = np.vstack([prof + [0, 0, th / 2], prof - [0, 0, th / 2]])
    idx = "0 3 2 1 -1 4 5 6 7 -1 0 1 5 4 -1 1 2 6 5 -1 2 3 7 6 -1 3 0 4 7 -1"
    o.append(
        T(
            (-6.44, 2.0, -1.2),
            shape(
                f'<IndexedFaceSet creaseAngle="0" coordIndex="{idx}"><Coordinate point="{fmt(pts)}"/></IndexedFaceSet>',
                mat((0.12, 0.36, 0.62), 0.5, 0.35),
                "BracketShape",
            )
            + f'<MetadataSet name="claim" containerField="metadata"><MetadataDouble name="tipDeflection_mm" containerField="value" value="{dv * 1e3:.4f}"/><MetadataDouble name="load_N" containerField="value" value="{fem.LOAD:g}"/><MetadataDouble name="youngs_GPa" containerField="value" value="{fem.E / 1e9:g}"/><MetadataDouble name="tolerance_pct" containerField="value" value="1"/></MetadataSet>',
            d="Bracket",
        )
    )
    o.append(T((-6.05, 2.25, -1.2), shape(box((0.5, 0.5, 0.5)), mat((0.5, 0.36, 0.2), 0, 0.7)), d="Crate"))

    # guard: fence, door, buttons, beacon
    def panel(x, z, w, ang, d=""):
        return T(
            (x, 0.95, z),
            shape(box((w, 1.9, 0.02)), mat((0.75, 0.85, 0.9), 0, 0.08, tr=0.82))
            + shape(box((w, 0.05, 0.05)), mat((0.95, 0.75, 0.1), 0.2, 0.4)),
            r=(0, 1, 0, ang),
            d=d,
        )

    for x in (-1.7, -0.1, 1.5):
        o.append(panel(x, -2.7, 1.55, 0))
    for z in (-1.9, -0.35, 1.2):
        o.append(panel(-2.55, z, 1.5, math.pi / 2))
    o.append(
        T(
            (2.35, 0.95, -1.9),
            panel(0, 0, 0, 0)
            if 0
            else shape(box((0.02, 1.9, 1.5)), mat((0.75, 0.85, 0.9), 0, 0.08, tr=0.82)),
        )
    )
    o.append(
        T(
            (2.35, 0.95, -1.05),
            T(
                (0, 0, 0.45),
                shape(box((0.03, 1.9, 0.9)), mat((0.95, 0.75, 0.1), 0.1, 0.3, tr=0.45))
                + '<TouchSensor DEF="DoorTouch" description="door"/>',
            ),
            d="Door",
            extra=' center="0 0 0"',
        )
    )
    o.append(
        T(
            (2.35, 0.012, -1.05),
            shape(box((0.7, 0.02, 0.9)), mat((0.12, 0.12, 0.13), 0, 0.6))
            + '<TouchSensor DEF="BeamTouch" description="step in or out"/>',
            d="FloorMat",
        )
    )
    o.append(
        T(
            (2.6, 0.5, 1.0),
            shape(box((0.12, 1.0, 0.12)), mat(dark, 0.4, 0.4))
            + T(
                (0, 0.52, 0.0),
                shape(cyl(0.05, 0.04), mat((0.1, 0.35, 0.9), 0, 0.3))
                + '<TouchSensor DEF="ResetTouch" description="reset"/>',
            )
            + T(
                (0, 0.42, 0.07),
                shape(cyl(0.05, 0.04), mat((0.1, 0.75, 0.25), 0, 0.3))
                + '<TouchSensor DEF="StartTouch" description="start"/>',
                r=(1, 0, 0, math.pi / 2),
            ),
            d="Buttons",
        )
    )
    o.append(
        T(
            (2.35, 1.98, -2.65),
            shape(
                cyl(0.06, 0.16),
                '<Appearance><PhysicalMaterial DEF="BeaconMat" baseColor="0.9 0.1 0.05" emissiveColor="0.4 0.03 0.02"/></Appearance>',
            ),
            d="Beacon",
        )
    )
    # the incline, after folio 107v
    th = math.radians(1.7)
    L = 2.2
    tab = [32, 130, 298, 526, 824, 1192, 1620, 2104]
    pun = 0.00095
    o.append(
        T(
            (1.3, 1.0, 3.55),
            shape(box((L, 0.06, 0.12)), mat(wood, 0, 0.45))
            + "".join(
                T(
                    (-L / 2 + 0.06 + d * pun, 0.034, 0),
                    shape(box((0.004, 0.008, 0.13)), mat((0.9, 0.88, 0.8), 0, 0.6)),
                )
                for d in tab
            )
            + T(
                (-L / 2 + 0.06, 0.05, 0),
                shape('<Sphere radius="0.02"/>', mat((0.95, 0.7, 0.25), 1, 0.15)),
                d="Ball",
            ),
            r=(0, 0, 1, -th),
            d="Incline",
        )
    )
    for x in (0.4, 2.2):
        o.append(T((x, 0.47, 3.55), shape(box((0.07, 0.96, 0.1)), mat(wood, 0, 0.5))))
    # motion
    q = Q["clash" if "motion" in F else "clear"]
    k = " ".join("%g" % x for x in KEYS)
    o.append(f'<TimeSensor DEF="Clock" cycleInterval="{CYCLE:g}" loop="true"/>')
    axes = [
        ("Yaw", (0, 1, 0), 1),
        ("Shoulder", (0, 0, 1), -1),
        ("Elbow", (0, 0, 1), -1),
        ("Wrist", (0, 0, 1), -1),
    ]
    for j, (n, a, sg) in enumerate(axes):
        o.append(
            f'<OrientationInterpolator DEF="{n}Path" key="{k}" keyValue="'
            + " ".join(fmt((*a, sg * r[j])) for r in q)
            + '"/>'
        )
    a = (1 if "world" in F else 5 / 7) * G * math.sin(th)
    bt = np.linspace(0, 1, 17)
    beat = 0.55
    T8 = 8 * beat
    law = (lambda u: u**1.5) if "world" in F else (lambda u: u**2)
    o.append(f'<TimeSensor DEF="Beats" cycleInterval="{T8:g}" loop="true"/>')
    o.append(
        '<PositionInterpolator DEF="BallPath" key="'
        + fmt(bt)
        + '" keyValue="'
        + " ".join(fmt((-L / 2 + 0.06 + 2104 * pun * law(u), 0.05, 0)) for u in bt)
        + '"/>'
    )
    o.append('<BooleanToggle DEF="DoorToggle"/><BooleanToggle DEF="BeamToggle"/>')
    ver = "v2" if "order" in F else "v3"
    rl = " ".join('"%s"' % r.replace("&", "&amp;") for r in RULES[ver])
    o.append(
        f'<Script DEF="Safety">'
        + "".join(
            f'<field name="{n}" accessType="{at}" type="{ty}"' + (f" value='{v}'" if v else "") + "/>"
            for n, at, ty, v in [
                ("rules", "initializeOnly", "MFString", rl),
                ("door", "inputOnly", "SFBool", ""),
                ("beam", "inputOnly", "SFBool", ""),
                ("reset", "inputOnly", "SFBool", ""),
                ("start", "inputOnly", "SFBool", ""),
                ("run_changed", "outputOnly", "SFBool", ""),
                ("state_changed", "outputOnly", "SFString", ""),
            ]
        )
        + "<![CDATA["
        + SCRIPT.replace("&lt;", "<").replace("&amp;", "&")
        + "]]></Script>"
    )
    o.append(
        '<ColorInterpolator DEF="BeaconPath" key="0 0.5 1" keyValue="0.4 0.03 0.02 1 0.25 0.1 0.4 0.03 0.02"/>'
    )
    R = [("Clock", "fraction_changed", n + "Path", "set_fraction") for n, _, _ in axes] + [
        (n + "Path", "value_changed", n, "set_rotation") for n, _, _ in axes
    ]
    R += [
        ("Beats", "fraction_changed", "BallPath", "set_fraction"),
        ("BallPath", "value_changed", "Ball", "set_translation"),
        ("Clock", "fraction_changed", "BeaconPath", "set_fraction"),
        ("BeaconPath", "value_changed", "BeaconMat", "set_emissiveColor"),
        ("DoorTouch", "isActive", "DoorToggle", "set_boolean"),
        ("DoorToggle", "toggle_changed", "Safety", "door"),
        ("BeamTouch", "isActive", "BeamToggle", "set_boolean"),
        ("BeamToggle", "toggle_changed", "Safety", "beam"),
        ("ResetTouch", "isActive", "Safety", "reset"),
        ("StartTouch", "isActive", "Safety", "start"),
    ]
    if "meaning" in F:
        R = [
            r if r[0] != "BeaconPath" else ("BeaconPath", "value_changed", "BeaconMat", "set_transparency")
            for r in R
        ]
    o += ['<ROUTE fromNode="%s" fromField="%s" toNode="%s" toField="%s"/>' % r for r in R]
    bad = ' fieldOfVeiw="0.8"' if "grammar" in F else ' fieldOfView="0.8"'
    vp = [
        f'<Viewpoint DEF="Wide" description="the room" position="6.4 3.1 6.2" orientation="{fmt(look((6.4, 3.1, 6.2), (-0.6, 0.8, -0.6)))}"{bad}/>',
        f'<Viewpoint DEF="Cell" description="the cell" position="3.4 2.3 3.0" orientation="{fmt(look((3.4, 2.3, 3.0), (0, 1, -0.3)))}" fieldOfView="0.8"/>',
    ]
    head = f'<head><component name="Scripting" level="1"/><component name="EventUtilities" level="1"/><component name="Shape" level="4"/><meta name="title" content="{title}.x3d"/><meta name="description" content="A robot cell that carries its own evidence"/></head>'
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE X3D PUBLIC "ISO//Web3D//DTD X3D 4.0//EN" "https://www.web3d.org/specifications/x3d-4.0.dtd">\n<X3D profile="Interchange" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="https://www.web3d.org/specifications/x3d-4.0.xsd">\n'.replace(
            "Interchange", "Immersive"
        )
        + head
        + "\n<Scene>\n"
        + "\n".join(
            vp
            + [
                '<NavigationInfo headlight="false" transitionType=\'"TELEPORT"\' type=\'"EXAMINE" "ANY"\'/>',
                '<Background skyColor="0.02 0.022 0.026"/>',
                '<DirectionalLight direction="-0.5 -0.8 -0.45" intensity="2.2" color="1 0.95 0.88"/>',
                '<PointLight location="2 3.4 2" intensity="1.2" radius="30" color="0.75 0.85 1"/>',
            ]
            + o
        )
        + "\n</Scene>\n</X3D>\n"
    )


def look(p, t):
    p, t = np.array(p, float), np.array(t, float)
    z = p - t
    z /= np.linalg.norm(z)
    x = np.cross((0, 1, 0), z)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    R = np.stack([x, y, z], 1)
    a = math.acos((np.trace(R) - 1) / 2)
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(a))
    return (*w, a)


FLAWS = ["grammar", "meaning", "solid", "order", "motion", "number", "world"]
if __name__ == "__main__":
    os.makedirs("out", exist_ok=True)
    open("out/room.x3d", "w").write(room())
    open("out/room-seven-faults.x3d", "w").write(room(FLAWS))
    for f in FLAWS:
        open(f"out/fault-{f}.x3d", "w").write(room([f]))
    print(len(room()))
