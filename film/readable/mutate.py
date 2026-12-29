"""Break the room at random: 12 kinds of single edit an author or an AI could make. Seeded."""

import random, re, json, os
from lxml import etree
import room

NUM = re.compile(r"-?\d+\.?\d*(?:[eE]-?\d+)?")


def fresh():
    return etree.fromstring(room.room().encode(), etree.XMLParser(huge_tree=True, strip_cdata=False))


def els(r):
    return [e for e in r.iter() if isinstance(e.tag, str)]


def numattrs(r, skip=("coordIndex", "version")):
    o = []
    for e in els(r):
        for k, v in e.attrib.items():
            if (
                k in skip
                or k
                in (
                    "DEF",
                    "USE",
                    "name",
                    "type",
                    "rules",
                    "content",
                    "description",
                    "containerField",
                    "level",
                )
                or "http" in v
            ):
                continue
            if NUM.search(v) and not re.search("[A-Za-df-z]", v):
                o.append((e, k))
    return o


def label(e):
    p = e
    while p is not None and not p.get("DEF"):
        p = p.getparent()
    return f"{e.tag} in {p.get('DEF') if p is not None else 'Scene'}"


def m_misspell(r, g):
    e, k = g.choice(
        [
            (e, k)
            for e in els(r)
            for k in e.attrib
            if e.tag not in ("meta", "X3D", "component") and ":" not in k and "}" not in k
        ]
    )
    i = g.randrange(len(k) - 1)
    v = e.attrib.pop(k)
    n = k[:i] + k[i + 1] + k[i] + k[i + 2 :]
    if n == k:
        n = k + "s"
    e.set(n, v)
    return f"{label(e)}: {k} written as {n}"


def m_dropattr(r, g):
    e, k = g.choice([(e, k) for e in els(r) for k in e.attrib if e.tag not in ("meta", "X3D", "component")])
    e.attrib.pop(k)
    return f"{label(e)}: {k} left out"


def m_dropnode(r, g):
    e = g.choice(
        [
            e
            for e in els(r)
            if e.tag not in ("X3D", "head", "Scene", "meta", "component", "ROUTE")
            and e.getparent() is not None
        ]
    )
    l = label(e)
    e.getparent().remove(e)
    return f"{l} deleted"


def m_droproute(r, g):
    e = g.choice(list(r.iter("ROUTE")))
    s = f"{e.get('fromNode')} to {e.get('toNode')}"
    e.getparent().remove(e)
    return f"wire {s} deleted"


def m_rewire(r, g):
    R = list(r.iter("ROUTE"))
    e = g.choice(R)
    k = g.choice(["toNode", "fromNode", "toField", "fromField"])
    o = g.choice([x.get(k) for x in R if x.get(k) != e.get(k)])
    s = e.get(k)
    e.set(k, o)
    return f"wire {k} {s} became {o}"


def m_scale(r, g):
    e, k = g.choice(numattrs(r))
    v = e.get(k)
    ms = [m for m in NUM.finditer(v) if float(m.group()) != 0]
    if not ms:
        return m_scale(r, g)
    m = g.choice(ms)
    f = g.choice([0.5, 0.9, 0.96, 1.04, 1.1, 2])
    n = "%.6g" % (float(m.group()) * f)
    e.set(k, v[: m.start()] + n + v[m.end() :])
    return f"{label(e)}: {k} {m.group()} became {n}"


def m_sign(r, g):
    e, k = g.choice(numattrs(r))
    v = e.get(k)
    ms = [m for m in NUM.finditer(v) if float(m.group()) != 0]
    if not ms:
        return m_sign(r, g)
    m = g.choice(ms)
    s = m.group()
    n = s[1:] if s[0] == "-" else "-" + s
    e.set(k, v[: m.start()] + n + v[m.end() :])
    return f"{label(e)}: {k} {s} became {n}"


def m_swap(r, g):
    c = [(e, k) for e, k in numattrs(r) if len(e.get(k).split()) >= 3]
    e, k = g.choice(c)
    v = e.get(k).split()
    i = g.randrange(len(v) - 1)
    if v[i] == v[i + 1]:
        return m_swap(r, g)
    v[i], v[i + 1] = v[i + 1], v[i]
    e.set(k, " ".join(v))
    return f"{label(e)}: two numbers of {k} changed places"


def m_dropnum(r, g):
    c = [(e, k) for e, k in numattrs(r) if len(e.get(k).split()) >= 2]
    e, k = g.choice(c)
    v = e.get(k).split()
    v.pop(g.randrange(len(v)))
    e.set(k, " ".join(v))
    return f"{label(e)}: one number of {k} missing"


def m_face(r, g):
    e = g.choice([e for e in r.iter("IndexedFaceSet")])
    v = e.get("coordIndex").split(" -1")
    v = [q for q in v if q.strip()]
    i = g.randrange(len(v))
    how = g.choice(["drop", "flip", "wrong"])
    if how == "drop":
        v.pop(i)
    else:
        q = v[i].split()
        if how == "flip":
            q = q[::-1]
        else:
            j = g.randrange(len(q))
            q[j] = str(max(0, int(q[j]) + g.choice([-1, 1])))
        v[i] = " " + " ".join(q)
    e.set("coordIndex", (" -1".join(v) + " -1").strip())
    return (
        f"{label(e)}: a face {dict(drop='missing', flip='turned over', wrong='tied to the wrong point')[how]}"
    )


def m_rule(r, g):
    e = next(f for f in r.iter("field") if f.get("name") == "rules")
    R = re.findall(r'"([^"]*)"', e.get("value"))
    i = g.randrange(len(R))
    how = g.choice(["drop", "guard", "effect", "flip"])
    p = [x.strip() for x in R[i].split("|")]
    if how == "drop":
        d = R.pop(i)
        s = f'rule for "{p[0]}" deleted'
    elif how == "guard":
        if p[1] == "true":
            return m_rule(r, g)
        c = p[1].split("&&")
        c.pop(g.randrange(len(c)))
        R[i] = f"{p[0]} | {' && '.join(x.strip() for x in c) or 'true'} | {p[2]}"
        s = f'"{p[0]}" no longer checks one condition'
    elif how == "effect":
        c = p[2].split(";")
        if len(c) < 2:
            return m_rule(r, g)
        c.pop(g.randrange(len(c)))
        R[i] = f"{p[0]} | {p[1]} | {'; '.join(x.strip() for x in c)}"
        s = f'"{p[0]}" forgets one effect'
    else:
        ms = list(re.finditer(r"(=)(\d)", R[i]))
        if not ms:
            return m_rule(r, g)
        m = g.choice(ms)
        R[i] = R[i][: m.start(2)] + str(1 - min(1, int(m.group(2)))) + R[i][m.end(2) :]
        s = f'"{p[0]}" has one bit the wrong way'
    e.set("value", " ".join(f'"{x}"' for x in R))
    return "logic: " + s


def m_def(r, g):
    D = [e for e in els(r) if e.get("DEF")]
    e = g.choice(D)
    s = e.get("DEF")
    o = g.choice([x.get("DEF") for x in D if x is not e])
    e.set("DEF", o)
    return f"{s} renamed to {o}"


OPS = dict(
    misspelt=m_misspell,
    attribute=m_dropattr,
    node=m_dropnode,
    wire=m_droproute,
    rewired=m_rewire,
    scaled=m_scale,
    sign=m_sign,
    swapped=m_swap,
    number=m_dropnum,
    face=m_face,
    logic=m_rule,
    name=m_def,
)


def make(per=30, seed=20261225, dst="out/mut"):
    os.makedirs(dst, exist_ok=True)
    base = etree.tostring(fresh())
    rows = []
    seen = set()
    g = random.Random(seed)
    for op, f in OPS.items():
        n = tries = 0
        while n < per and tries < per * 8:
            tries += 1
            r = fresh()
            try:
                s = f(r, g)
            except Exception as e:
                continue
            x = etree.tostring(r, encoding="UTF-8", xml_declaration=True)
            if etree.tostring(r) == base or x in seen:
                continue
            seen.add(x)
            i = f"{op}-{n:02d}"
            open(f"{dst}/{i}.x3d", "wb").write(x)
            rows.append(dict(id=i, op=op, what=s))
            n += 1
        print(op, n, tries)
    json.dump(rows, open(dst + ".json", "w"), indent=0)
    return rows


if __name__ == "__main__":
    print(len(make(30, 20261225, "out/mutA")), len(make(30, 31415926, "out/mutB")))
