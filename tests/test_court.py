"""One court: the rule and its proved twin, certificates, words, and light on an object small enough to build here."""

import json
import random
import shutil

import numpy as np
import pytest

from x3dsure import Scene, Status, assurance, proof, rule, words
from x3dsure.court import as_json, judge
from x3dsure.light import Tolerance, Truth, hear
from x3dsure.rule import Exhibit

P, F, U = Status.PASS, Status.FAIL, Status.UNKNOWN
lean = pytest.mark.skipif(not rule.court_program(), reason="the Lean judge is not built (set X3D_COURT)")
compiler = pytest.mark.skipif(not any(shutil.which(c) for c in ("g++", "clang++", "c++")), reason="no C++ compiler")
META = '<meta name="title" content="t"/><meta name="creator" content="c"/><meta name="license" content="https://creativecommons.org/licenses/by/4.0/"/><meta name="reference" content="https://example.org/thing"/>'
CUBE = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float) * 0.05
SIDES = [[0, 1, 3, 0, 3, 2], [4, 6, 7, 4, 7, 5], [0, 4, 5, 0, 5, 1], [2, 3, 7, 2, 7, 6], [0, 2, 6, 0, 6, 4], [1, 5, 7, 1, 7, 3]]
RECORD = '<WorldInfo title="cube"><MetadataSet name="record" containerField="metadata"><MetadataString name="name" reference="https://schema.org/name" value=\'"cube"\' containerField="value"/><MetadataString name="identifier" reference="https://schema.org/identifier" value=\'"1"\' containerField="value"/><MetadataDouble name="mass" value="{mass}" containerField="value"/></MetadataSet></WorldInfo>'


def cube(colours=("0.8 0.2 0.1", "0.1 0.3 0.8"), mass=1.0, sides=SIDES, meta=META, extra=""):
    """A cube of 10 cm in two parts, on a turntable, in plain colours."""
    point = " ".join(f"{v:g}" for v in CUBE.ravel())
    part = lambda name, s, c: f'<Transform DEF="{name}"><Shape><Appearance><UnlitMaterial emissiveColor="{c}"/></Appearance><IndexedTriangleSet index="{" ".join(str(i) for q in s for i in q)}"><Coordinate point="{point}"/></IndexedTriangleSet></Shape></Transform>'  # noqa: E731
    return Scene(f'<X3D profile="Interchange" version="4.0"><head>{meta}</head><Scene>{RECORD.format(mass=mass)}<NavigationInfo headlight="false"/><Viewpoint position="0 0 0.6"/><Transform DEF="Turntable">{part("Left", sides[:3], colours[0])}{part("Right", sides[3:], colours[1])}</Transform>{extra}</Scene></X3D>')


# ---- the rule ------------------------------------------------------------------------------------
@pytest.mark.parametrize("r,s,e,d,want", [(10, 10, 0, 0, P), (10, 12, 1, 3, P), (10, 12, 2, 3, U), (10, 20, 2, 3, F), (10, 10, 4, 3, U), (0, 0, -1, 9, U)])
def test_the_rule(r, s, e, d, want):
    assert rule.rule(r, s, e, d) is want


def test_no_verdict_is_ever_overturned_by_the_truth():
    """What the theorems rule_pass and rule_fail say, tried on 20,000 random cases."""
    rnd = random.Random(1)
    for _ in range(20_000):
        r, s, e, d = rnd.randint(-50, 50), rnd.randint(-50, 50), rnd.randint(0, 20), rnd.randint(0, 20)
        t = s + rnd.randint(-e, e)
        v = rule.rule(r, s, e, d)
        assert not (v is P and abs(r - t) > d) and not (v is F and abs(r - t) <= d)


def test_an_empty_court_acquits_nobody_and_an_unknown_never_hides():
    e = lambda v, n=True, s="a": Exhibit("x", n, s, 1, v)  # noqa: E731
    assert rule.bench([]) is U
    assert rule.bench([e(P), e(U)]) is U
    assert rule.bench([e(P), e(U, False)]) is P
    assert rule.bench([e(U), e(F)]) is F
    assert rule.independent([e(P), e(P), e(P, s="b"), e(P, False, "c")]) == 2


@lean
def test_the_python_judge_and_the_proved_one_agree():
    rnd = random.Random(7)
    for _ in range(60):
        items = []
        for i in range(rnd.randint(0, 7)):
            kind, needed, source = rnd.choice(["given", "rule", "light", "names"]), rnd.random() < 0.8, rnd.choice("abc")
            if kind == "given":
                items.append(Exhibit(f"g{i}", needed, source, rnd.randint(0, 4), rnd.choice([P, F, U])))
            elif kind == "rule":
                a = [rnd.randint(-9, 9), rnd.randint(-9, 9), rnd.randint(-1, 5), rnd.randint(0, 9)]
                items.append(Exhibit(f"r{i}", needed, source, 4, rule.rule(*a), ["rule 4 " + " ".join(map(str, a))]))
            elif kind == "light":
                rows = [(rnd.randint(0, 30), rnd.randint(0, 30), rnd.randint(0, 4)) for _ in range(rnd.randint(1, 40))]
                f, p = rule.rules(*zip(*rows), 9)
                k, share = rnd.randint(0, 3), rnd.choice([100_000, 400_000, 700_000])
                items.append(Exhibit(f"l{i}", needed, source, 1, rule.region(f, p, len(rows), k, share), [f"light 1 9 {k} {share} {len(rows)}", *(" ".join(map(str, r)) for r in rows)]))
            else:
                defs, uses = [rnd.randint(0, 9) for _ in range(5)], [rnd.randint(0, 9) for _ in range(rnd.randint(0, 3))]
                items.append(Exhibit(f"n{i}", needed, source, 4, P if set(uses) <= set(defs) else F, ["names", " ".join(map(str, defs)), " ".join(map(str, uses))]))
        said = rule.ask_lean(items)
        assert (said["verdict"], said["strength"], said["independent"]) == (rule.bench(items), rule.strength(items), rule.independent(items))
        assert all(said["each"][i.name] is i.verdict for i in items)


# ---- certificates --------------------------------------------------------------------------------
def test_a_skin_closes_a_hole_opens_it_and_a_turned_face_breaks_it():
    tri = np.array([i for s in SIDES for i in s])
    assert proof.partners(tri)[0] is P
    assert proof.partners(tri[3:])[0] is F
    turned = tri.copy()
    turned[[0, 1]] = turned[[1, 0]]
    assert proof.partners(turned)[0] is F
    assert proof.partners(np.concatenate([tri, tri]))[0] in (P, U)  # the same skin twice still pairs up, or nobody can tell


@lean
def test_lean_checks_the_certificates():
    tri = np.array([i for s in SIDES for i in s])
    for t, want in ((tri, P), (tri[3:], F)):
        e, _ = proof.skin_exhibit(t, CUBE)
        assert e.verdict is want and rule.ask_lean([e])["verdict"] is want


def test_names_and_wires():
    s = cube(extra='<TimeSensor DEF="T"/><ROUTE fromNode="T" fromField="fraction_changed" toNode="Nobody" toField="set_fraction"/>')
    e, bad = proof.names_exhibit(s)
    assert e.verdict is F and "Nobody" in str(bad[0])
    assert proof.wires_exhibit(cube())[0].verdict is P
    a = '<BooleanFilter DEF="A"/><BooleanFilter DEF="B"/><ROUTE fromNode="A" fromField="inputTrue" toNode="B" toField="set_boolean"/>'
    assert proof.wires_exhibit(cube(extra=a))[0].verdict is P
    e, loop = proof.wires_exhibit(cube(extra=a + '<ROUTE fromNode="B" fromField="inputTrue" toNode="A" toField="set_boolean"/>'))
    assert e.verdict is U and set(loop) == {"A", "B"}


# ---- words ---------------------------------------------------------------------------------------
def test_volume_mass_and_record():
    tri, places = words.skin(cube(), "Turntable")
    assert words.volume(tri, places) == pytest.approx(0.001)
    says = lambda s: {e.name: e.verdict for e in words.exhibits(s, tri, places, True)[0]}  # noqa: E731
    pytest.importorskip("pyshacl")
    assert set(says(cube()).values()) == {P}
    assert says(cube(mass=1000.0))["words:mass"] is F  # grams
    assert says(cube(meta=META.replace("license", "lizenz")))["words:license"] is F
    assert says(cube(meta=META.replace("reference", "referenz")))["words:shapes"] is F


# ---- light ---------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def truth(tmp_path_factory):
    """Photographs of nothing: a cloud laid on the cube's own skin, with honest little bars, seen from six places."""
    rnd = np.random.default_rng(0)
    p, h = [], []
    for k, s in enumerate(SIDES):
        t = CUBE[np.array(s)].reshape(2, 3, 3)
        w = rnd.dirichlet([1, 1, 1], 1500)
        x = np.concatenate([(t[i][None] * w[750 * i : 750 * i + 750, :, None]).sum(1) for i in (0, 1)])
        p.append(x), h.append(np.tile([0.8, 0.2, 0.1] if k < 3 else [0.1, 0.3, 0.8], (1500, 1)))
    p, colour = np.concatenate(p), np.concatenate(h)
    sh = np.zeros((len(p), 27))
    sh[:, :3] = (colour - 0.5) / 0.28209479
    views = []
    for i, a in enumerate(np.linspace(0, 2 * np.pi, 6, endpoint=False)):
        e = np.array([np.cos(a), 0.6, np.sin(a)]) * 0.5
        z = -e / np.linalg.norm(e)
        x = np.cross(z, [0, 1, 0])
        x /= np.linalg.norm(x)
        W = np.eye(4)
        W[:3, :3] = [x, np.cross(z, x), z]
        W[:3, 3] = -W[:3, :3] @ e
        views.append({"name": f"v{i}-{0:03d}", "K": [[400, 0, 79.5], [0, 400, 79.5], [0, 0, 1]], "W": W.tolist(), "pose": W.tolist(), "turn": 0.0, "size": 160})
    about = {"object": "cube", "source": "made here", "licence": "none", "photographs": {}, "floor": 0.01, "cell": 4, "factor": 1.0, "miss": 0.0, "views": views}
    path = tmp_path_factory.mktemp("light") / "light.npz"
    np.savez(path, p=p, s=np.full((len(p), 3), np.log(0.0018)), q=np.tile([1.0, 0, 0, 0], (len(p), 1)), o=np.full(len(p), 3.0), h=sh, t=np.full(len(p), np.log(0.02)), about=json.dumps(about))
    return Truth(path)


@compiler
def test_light_agrees_with_the_right_cube_and_names_the_wrong_part(truth):
    pytest.importorskip("pyshacl")
    good = judge(cube(), truth, played=False)
    assert good.by("light") is P, str(good)
    bad = judge(cube(colours=("0.8 0.2 0.1", "0.2 0.7 0.2")), truth, played=False)
    assert bad.status is F and bad.by("words") is P and bad.by("light") is F
    assert bad.blamed() == ["Right"]
    big = judge(cube(extra="").__class__(cube().text.replace(b'DEF="Turntable"', b'DEF="Turntable" scale="1.25 1.25 1.25"')), truth, played=False)
    assert any("outline" in str(f) for _, f in big.findings)


@compiler
def test_a_wide_bar_makes_unknown_and_never_a_pass(truth):
    from x3dsure.look import Look

    look = Look(cube())
    shots, maps = {}, {}
    for v in truth.views:
        shots[v.name], maps[v.name], names = look.draw(v)
    keep, truth.factor = truth.factor, 50.0
    try:
        said = hear(truth, shots, maps, names, Tolerance())
    finally:
        truth.factor = keep
    assert {n.verdict for n in said.nodes.values()} == {U}


def test_a_real_thing_without_photographs_stays_unknown():
    j = judge(cube(), played=False)
    assert j.by("light") is U and j.status is not P
    assert "photographs" in str(j)


def test_the_judgement_travels_and_goes_stale(tmp_path):
    pytest.importorskip("rdflib")
    from x3dsure import passport

    s = cube()
    j = judge(s, played=False)
    data = json.loads(as_json(j))
    assert data["verdict"] == j.status.value and len(data["exhibits"]) == len(j.exhibits)
    sealed = Scene(passport.seal(s, j))
    assert assurance.fresh(sealed).status is Status.PASS or j.status is F
    changed = Scene(sealed.text.replace(b"0.8 0.2 0.1", b"0.8 0.2 0.2"))
    assert assurance.fresh(changed).status is F
    g = passport.as_rdf(j)
    assert len(list(g.query("SELECT ?a WHERE { ?a a <http://www.w3.org/ns/earl#Assertion> }"))) == len(j.exhibits)
    assert {p.suffix for p in passport.write(j, tmp_path, s)} == {".json", ".html", ".ttl", ".x3d"}


@pytest.mark.parametrize("head", ["<head><component name='Shape' level='1'/></head>", "<head/>", ""])
def test_a_label_adds_what_is_missing_and_touches_nothing_else(head):
    s = Scene(f'<X3D profile="Interchange" version="4.0">{head}<Scene><!-- keep --><Group  DEF="A"/></Scene></X3D>')
    new, added = words.label(s, {"creator": "A & B", "license": "https://creativecommons.org/publicdomain/zero/1.0/"}, "room")
    assert added == ["title", "creator", "license"] and words.head(Scene(new))["creator"] == "A & B"
    assert b'<Scene><!-- keep --><Group  DEF="A"/></Scene>' in new
    assert words.label(Scene(new), {"creator": "Somebody else"}, "other") == (new, [])


def test_an_engine_that_looks_from_elsewhere_is_not_blamed_for_colours():
    from x3dsure.court import framing

    node = np.full((64, 64), -1)
    node[20:40, 20:30] = 0
    good, rolled = np.zeros((64, 64, 3), np.float32), np.zeros((64, 64, 3), np.float32)
    good[20:40, 20:30] = 0.5
    rolled[20:30, 20:40] = 0.5
    stray = framing({"a": good, "b": rolled}, {"a": node, "b": node})
    assert stray["a"] == 0 and stray["b"] > 0.2
