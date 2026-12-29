"""The engines against independent answers: fractions, scipy, brute force and planted defects."""

import itertools
import math
import random
from fractions import Fraction

import numpy as np
import pytest
from scipy import stats
from scipy.optimize import minimize
from scipy.spatial.transform import Rotation

from x3dsure import Status, exact, gates, measure, motion, solver, states
from x3dsure.core import CannotJudge
from x3dsure.interval import Interval, cos, prove_positive, sin, sqrt
from x3dsure.samples import snippet
from x3dsure.scene import transform_matrix

CUBE = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]
FACES = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]


# ---- exact -------------------------------------------------------------------------------------
def test_orientation_agrees_with_fractions_where_floats_do_not():
    wrong = 0
    for i, j in itertools.product(range(0, 256, 7), repeat=2):
        p, q, r = (0.5 + i * 2**-53, 0.5 + j * 2**-53), (12.0, 12.0), (24.0, 24.0)
        f = [[Fraction(v) for v in t] for t in (p, q, r)]
        true = (f[1][0] - f[0][0]) * (f[2][1] - f[0][1]) - (f[1][1] - f[0][1]) * (f[2][0] - f[0][0])
        plain = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        sign = (true > 0) - (true < 0)
        wrong += ((plain > 0) - (plain < 0)) != sign
        assert exact.orient2d(p, q, r) == sign
    assert wrong > 100  # the test is only worth something if plain floats get it wrong


def test_orient3d_on_nearly_flat_tetrahedra():
    rng = random.Random(1)
    for _ in range(500):
        a, b, c = ([rng.uniform(-1, 1) for _ in range(3)] for _ in range(3))
        u, v = rng.random(), rng.random()
        d = [a[k] + u * (b[k] - a[k]) + v * (c[k] - a[k]) for k in range(3)]
        m = [[Fraction(p[k]) - Fraction(d[k]) for k in range(3)] for p in (a, b, c)]
        det = (
            m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
            - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
        )
        assert abs(exact.orient3d(a, b, c, d)) == (det != 0)
        assert exact.orient3d(a, b, c, d) == -exact.orient3d(b, a, c, d)


def test_cube_is_a_solid_and_every_single_fault_shows():
    good = exact.solid(CUBE, FACES, handles=0, crossings=True)
    assert good.ok and good.facts["volume"] == 1
    for i in range(6):
        assert not exact.solid(CUBE, FACES[:i] + FACES[i + 1 :]).ok
        assert not exact.solid(CUBE, FACES[:i] + [FACES[i][::-1]] + FACES[i + 1 :]).ok
    assert "inside out" in str(exact.solid(CUBE, [f[::-1] for f in FACES]).findings[0])
    pushed = [(*p[:2], -0.5) if p == (1, 1, 1) else p for p in CUBE]
    assert not exact.solid(pushed, FACES, crossings=True).ok


def test_triangles_that_touch_overlap_or_only_share():
    base = [(0, 0, 0), (2, 0, 0), (0, 2, 0)]
    clash = lambda *more, faces: bool(exact.self_crossings(base + list(more), faces))  # noqa: E731
    assert clash((0.5, 0.5, -1), (0.5, 0.5, 1), (3, 3, 0), faces=[[0, 1, 2], [3, 4, 5]])  # straight through
    assert clash(
        (0.5, 0.5, 0), (0.5, 0.5, 1), (1, 1, 1), faces=[[0, 1, 2], [3, 4, 5]]
    )  # a corner rests on it
    assert clash((1, 0, 0), (1, 1, 1), (1, -1, 1), faces=[[0, 1, 2], [3, 4, 5]])  # a corner on an edge
    assert clash(
        (0.2, 0.2, 0), (0.6, 0.2, 0), (0.2, 0.6, 0), faces=[[0, 1, 2], [3, 4, 5]]
    )  # one lies in the other
    assert clash(
        (1, 1, 0), (1, 1, 2), faces=[[0, 1, 2], [0, 3, 4]]
    )  # they share a corner and cross beyond it
    assert clash((1, 1, 0), faces=[[0, 1, 2], [0, 1, 3]])  # folded flat along a shared edge
    assert not clash((2, 2, 0), faces=[[0, 1, 2], [1, 3, 2]])  # neighbours in one plane
    assert not clash((0, 0, 1), (-1, 0, 1), faces=[[0, 1, 2], [0, 3, 4]])  # only a corner in common
    assert not clash((0, 0, 0.001), (2, 0, 0.001), (0, 2, 0.001), faces=[[0, 1, 2], [3, 4, 5]])


def test_torus_has_one_handle():
    n, m = 12, 8
    points = [
        (
            (2 + math.cos(2 * math.pi * j / m)) * math.cos(2 * math.pi * i / n),
            math.sin(2 * math.pi * j / m),
            (2 + math.cos(2 * math.pi * j / m)) * math.sin(2 * math.pi * i / n),
        )
        for i in range(n)
        for j in range(m)
    ]
    faces = [
        [i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j]
        for i in range(n)
        for j in range(m)
    ]
    if exact.volume6(points, faces) < 0:
        faces = [f[::-1] for f in faces]
    assert exact.solid(points, faces, handles=1).ok
    assert not exact.solid(points, faces, handles=0).ok


# ---- states ------------------------------------------------------------------------------------
def counter(top, limit):
    return states.Model(
        [0], lambda n: ["up", "down"], lambda n, e: min(top, n + 1) if e == "up" else max(0, n - 1)
    )


def test_shortest_path_and_proof():
    seen = states.check(counter(9, 9), never={"seven": lambda n: n == 7})
    assert seen.findings[0].amount == 7
    assert states.check(counter(5, 5), never={"seven": lambda n: n == 7}).ok


def test_a_limit_gives_doubt_and_never_a_pass():
    endless = states.Model([0], lambda n: ["up"], lambda n, e: n + 1)
    verdict = states.check(endless, never={"minus one": lambda n: n == -1}, limit=50)
    assert verdict.status is Status.UNKNOWN


def test_order_within_one_instant_matters():
    model = states.Model(
        [0], lambda n: ["double", "add"], lambda n, e: n * 2 % 7 if e == "double" else (n + 1) % 7, together=2
    )
    assert states.races(model).status is Status.UNKNOWN
    commuting = states.Model(
        [(0, 0)],
        lambda s: "ab",
        lambda s, e: ((s[0] + 1) % 3, s[1]) if e == "a" else (s[0], (s[1] + 1) % 3),
        together=2,
    )
    assert states.races(commuting).ok


def test_induction_with_z3():
    z3 = pytest.importorskip("z3")
    n, m = z3.Ints("n m")
    even = lambda x: x % 2 == 0  # noqa: E731
    assert states.inductive([n], lambda x: True, even, lambda x: (m == x + 2, [m])).ok
    assert not states.inductive([n], lambda x: True, even, lambda x: (m == x + 3, [m])).ok


# ---- interval ----------------------------------------------------------------------------------
def test_intervals_always_contain_the_answer():
    rng = random.Random(3)
    for _ in range(3000):
        a, b = sorted(rng.uniform(-9, 9) for _ in range(2))
        c, d = sorted(rng.uniform(-9, 9) for _ in range(2))
        x, y = rng.uniform(a, b), rng.uniform(c, d)
        X, Y = Interval(a, b), Interval(c, d)
        fx, fy = Fraction(x), Fraction(y)
        for wide, true in (
            (X + Y, fx + fy),
            (X - Y, fx - fy),
            (X * Y, fx * fy),
            (X**3, fx**3),
            (X * X, fx * fx),
        ):
            assert Fraction(wide.lo) <= true <= Fraction(wide.hi)
        assert sin(X).lo <= math.sin(x) <= sin(X).hi and cos(X).lo <= math.cos(x) <= cos(X).hi
        assert sqrt(X * X).lo <= abs(x) <= sqrt(X * X).hi


def test_proof_near_the_edge():
    f = lambda x, y: (x - 1) * (x - 1) + y * y + 1e-3  # noqa: E731
    assert prove_positive(f, [(-3, 3), (-3, 3)]).ok
    assert not prove_positive(lambda x, y: f(x, y) - 2e-3, [(-3, 3), (-3, 3)]).ok
    assert prove_positive(lambda x: x * x, [(-1, 1)], budget=200).status is not Status.PASS  # it touches zero


# ---- motion ------------------------------------------------------------------------------------
def test_segment_gap_against_an_optimiser():
    rng = np.random.default_rng(5)
    for _ in range(60):
        p, q, a, b = rng.uniform(-1, 1, (4, 3))
        far = lambda v: np.linalg.norm(p + v[0] * (q - p) - a - v[1] * (b - a))  # noqa: E731
        best = min(
            minimize(far, s, bounds=[(0, 1)] * 2).fun for s in itertools.product((0.05, 0.95), repeat=2)
        )
        assert motion.segment_gap(p, q, a, b) == pytest.approx(best, abs=1e-5)
    assert motion.segment_gap((0, 0, 0), (0, 0, 0), (1, 0, 0), (1, 0, 0)) == 1
    assert motion.segment_gap((0, 0, 0), (1, 0, 0), (0, 1, 0), (2, 1, 0)) == 1


def test_certificate_sees_what_sixty_frames_miss():
    gap = lambda t: abs(t - 0.508) * 5 - 0.01  # noqa: E731
    assert motion.frames_see(gap, 0, 1, 60)[0]
    assert not motion.certify_clear(gap, 5, 0, 1).ok
    assert motion.certify_clear(lambda t: gap(t) + 0.011, 5, 0, 1).ok


def test_certified_arms_never_touch_when_sampled_densely():
    rng = np.random.default_rng(11)
    verdicts = []
    for _ in range(40):
        arm = motion.Arm(
            [(0, 0, 0), (0, 1, 0), (0, 0.7, 0)],
            [(0, 0, 1), (0, 0, 1)],
            [0.05, 0.04],
            [((0, 0, 1), 0.1, 0.08), None],
        )
        a, b = rng.uniform(-1.5, 1.5, (2, 2))
        post = [motion.Capsule((x := rng.uniform(-1.5, 1.5), 0.2, 0.05), (x, 2, 0.05), 0.03)]
        gap = lambda t, a=a, b=b, arm=arm, post=post: motion.bodies_gap(arm.capsules(a + t * (b - a)), post)[
            0
        ]  # noqa: E731
        verdict = motion.certify_clear(gap, arm.speed_bound(b - a), 0, 1)
        low = min(gap(t) for t in np.linspace(0, 1, 400))
        assert not (verdict.ok and low <= 0) if verdict.status is not Status.UNKNOWN else True
        rate = max(abs(gap(t + 1e-4) - gap(t)) / 1e-4 for t in np.linspace(0, 0.99, 100))
        assert rate <= arm.speed_bound(b - a) * 1.001
        verdicts.append(verdict.status)
    assert {Status.PASS, Status.FAIL} <= set(verdicts)


# ---- solver and measure ------------------------------------------------------------------------
def test_order_and_error_bar():
    trap = lambda h: abs(
        sum((math.exp(i * h) + math.exp((i + 1) * h)) / 2 * h for i in range(round(1 / h))) - (math.e - 1)
    )  # noqa: E731
    sizes = [1 / 8, 1 / 16, 1 / 32]
    assert solver.converges(trap, sizes, 2).ok and not solver.converges(trap, sizes, 4).ok
    assert "wrong answer" in str(solver.converges(lambda h: 0.3 + h, [1e-3, 1e-4, 1e-5], 1).findings[0])
    est = solver.grid_estimate(1 + 0.16, 1 + 0.04, 1 + 0.01)
    assert est.order == pytest.approx(2) and est.extrapolated == pytest.approx(1)
    with pytest.raises(CannotJudge):
        solver.grid_estimate(1.0, 1.2, 1.1)


def test_statistics_against_scipy():
    for hits, tries in ((0, 5), (3, 10), (9, 10), (97, 100)):
        ci = stats.binomtest(hits, tries).proportion_ci(method="wilson")
        assert measure.share(hits, tries)[1:] == pytest.approx((ci.low, ci.high), abs=1e-3)
    assert measure.better(3, 20, 12, 20) == pytest.approx(stats.fisher_exact([[3, 17], [12, 8]])[1])
    assert (1 - measure.worst_rate_after_none(59)) ** 59 == pytest.approx(0.05)
    assert measure.tries_needed(0.05) == 59


def test_three_answers_from_one_comparison():
    model = measure.Quantity(10, 0.1, "mm")
    ask = lambda v, u: measure.agrees(model, measure.Quantity(v, u, "mm"), required=1).status  # noqa: E731
    assert (ask(10.2, 0.1), ask(10.2, 3), ask(14, 0.1)) == (Status.PASS, Status.UNKNOWN, Status.FAIL)
    assert measure.agrees(model, measure.Quantity(10, 0.1, "in"), 1).status is Status.FAIL


# ---- gates -------------------------------------------------------------------------------------
def test_gate_formulas_against_a_simulation():
    rng, gate = random.Random(2), gates.Gate(0.7, 0.1)

    def one(retries):
        for _ in range(retries + 1):
            right = rng.random() < 0.8
            if rng.random() >= (gate.false_alarm if right else gate.catch):
                return right
        return False

    n = 40_000
    assert gates.step_right(0.8, gate, 2) == pytest.approx(sum(one(2) for _ in range(n)) / n, abs=0.01)
    assert gates.step_right(0.8, gate) == pytest.approx(sum(one(99) for _ in range(n)) / n, abs=0.01)
    assert gates.chain(0.9, 7) == pytest.approx(0.9**7)
    assert gates.chain(0.95, round(gates.reach(0.95))) == pytest.approx(0.5, abs=0.03)


def test_sequential_test_keeps_its_promise():
    wrong = 0
    for seed in range(400):
        rng, test = random.Random(seed), gates.Sequential(0.05, 0.2)
        while test.answer is None:
            test.add(rng.random() < 0.05)
        wrong += test.answer != "good enough"
    assert wrong / 400 < 0.075


# ---- scene -------------------------------------------------------------------------------------
def test_transform_follows_the_standard():
    rng = np.random.default_rng(8)
    for _ in range(20):
        t, c, s = rng.uniform(-3, 3, (3, 3))
        axes, angles = rng.normal(size=(2, 3)), rng.uniform(-3, 3, 2)
        axes /= np.linalg.norm(axes, axis=1)[:, None]
        text = lambda *v: " ".join(
            f"{x!r}" for x in map(float, np.ravel(np.concatenate([np.atleast_1d(q) for q in v])))
        )  # noqa: E731
        node = snippet(
            f'<Transform translation="{text(t)}" center="{text(c)}" scale="{text(s)}" rotation="{text(axes[0], angles[0])}" scaleOrientation="{text(axes[1], angles[1])}"/>'
        ).root[0][0]
        r, o = (Rotation.from_rotvec(a * w).as_matrix() for a, w in zip(axes, angles, strict=True))
        p = rng.uniform(-2, 2, 3)
        want = r @ o @ np.diag(s) @ o.T @ (p - c) + c + t
        assert (transform_matrix(node) @ [*p, 1])[:3] == pytest.approx(want)
