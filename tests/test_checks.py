"""Every check must be able to fail, harmless edits must pass, and mistakes once made stay mended."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from x3dsure import CannotJudge, Check, Finding, Scene, Status, Suite, assurance, effect, inspect, x3d
from x3dsure.core import Verdict
from x3dsure.ledger import Ledger
from x3dsure.loop import find_failure, mend, shrink, shrink_scene
from x3dsure.mutate import FAULTS, HARMLESS, edits
from x3dsure.portfolio import KillMatrix, hidden
from x3dsure.samples import BOX, snippet

HERE = Path(__file__).parent
EVERY = [*x3d.ALL.checks, assurance.fresh]
ROOM = (HERE / "room.x3d").read_text()


@pytest.mark.parametrize("check", EVERY, ids=lambda c: c.name)
def test_it_can_pass_and_it_can_fail(check):
    assert check.good and check.bad, "a check without examples has never been tested"
    assert check.selftest() == []
    assert check.asks and check.how and check.blind_to


@pytest.mark.parametrize("example", sorted((HERE.parent / "examples").glob("*.py")), ids=lambda p: p.stem)
def test_examples_run(example, capsys):
    runpy.run_path(str(example), run_name="__main__")
    assert capsys.readouterr().out


# ---- the core ----------------------------------------------------------------------------------
def test_unknown_can_never_pass_for_yes():
    doubt = Verdict.of([Finding("maybe", doubt=True)], x3d.schema.strength)
    assert doubt.status is Status.UNKNOWN and not doubt.ok
    with pytest.raises(TypeError):
        bool(doubt)


def test_a_check_that_crashes_does_not_pass():
    broken = Check("broken", lambda s: 1 / 0, "?", "?", "?")
    assert broken(None).status is Status.UNKNOWN

    def shy(s):
        raise CannotJudge("no idea")

    assert Check("shy", shy, "?", "?", "?")(None).status is Status.UNKNOWN


def test_a_check_that_cannot_fail_is_reported():
    lazy = Check("lazy", lambda s: [], "?", "?", "?", good=lambda: 1, bad=lambda: 2)
    assert lazy.selftest()


# ---- false alarms that real files taught us -----------------------------------------------------
def test_a_drum_skin_is_not_a_hole():
    n = 16
    points = " ".join(f"{x} 0 {z}" for x in range(n) for z in range(n))
    faces = " ".join(
        f"{x * n + z} {x * n + z + 1} {(x + 1) * n + z + 1} {(x + 1) * n + z} -1"
        for x in range(n - 1)
        for z in range(n - 1)
    )
    sheet = snippet(
        f'<Shape><IndexedFaceSet coordIndex="{faces}"><Coordinate point="{points}"/></IndexedFaceSet></Shape>'
    )
    assert x3d.closed(sheet).ok


def test_two_sheets_that_touch_are_a_doubt_at_most():
    points = "0 0 0 1 0 0 1 1 0 0 1 0 1 2 0 0 2 0"
    faces = "0 1 2 -1 0 2 3 -1 0 1 4 -1 0 4 5 -1"
    scene = snippet(
        f'<Shape><IndexedFaceSet coordIndex="{faces}"><Coordinate point="{points}"/></IndexedFaceSet></Shape>'
    )
    assert x3d.closed(scene).status is not Status.FAIL


def test_collision_shapes_are_not_drawn_twice():
    scene = snippet(
        f'<Transform DEF="A">{BOX}</Transform><RigidBodyCollection><RigidBody><CollidableShape>{BOX}</CollidableShape></RigidBody></RigidBodyCollection>'
    )
    assert x3d.twice(scene).ok


def test_light_ideas():
    lamp = '<Transform>{}<DirectionalLight direction="0 -1 0"{}/></Transform><Transform translation="3 0 0">{}</Transform>'
    assert effect.lit(snippet(lamp.format(BOX, "", BOX))).status is Status.UNKNOWN
    assert effect.lit(snippet(lamp.format(BOX, ' global="true"', BOX))).ok


# ---- flywheel tools ----------------------------------------------------------------------------
def test_edits_repeat_and_differ():
    first, again = list(edits(ROOM, 3, 7)), list(edits(ROOM, 3, 7))
    assert [m.text for m in first] == [m.text for m in again]
    assert len({m.text for m in first}) == len(first) and {m.kind for m in first} == set(FAULTS)
    assert [m.text for m in edits(ROOM, 3, 8)] != [m.text for m in first]


def test_harmless_edits_do_not_stop_the_line():
    base = {(v.check, f.what) for v in x3d.ALL.run(Scene(ROOM)).verdicts for f in v.findings}
    for m in edits(ROOM, 2, 3, HARMLESS):
        now = {(v.check, f.what) for v in x3d.ALL.run(Scene(m.text)).verdicts for f in v.findings}
        assert now <= base, m.what


def test_kill_matrix():
    matrix = KillMatrix(
        {"f1": {"a"}, "f2": {"a", "b"}, "f3": {"b"}, "f4": set(), "f5": {"c", "a"}},
        ["a", "b", "c"],
        {"a": 10, "b": 1, "c": 1},
    )
    assert matrix.missed == ["f4"] and matrix.rate() == 0.8
    assert matrix.greedy() == [("a", 3), ("b", 4), ("c", 4)]
    assert matrix.alone() == {"a": 1, "b": 1, "c": 0}
    assert matrix.smallest_set() == ["a", "b"] and matrix.order_by_value()[0] == "b"
    assert matrix.overlap()["a", "b"] == 0.25
    assert hidden(set(range(30)), set(range(15, 45)))["total"] == pytest.approx(59, abs=1)


def test_ledger_survives_a_restart_and_refuses_noise(tmp_path):
    book = Ledger(tmp_path / "ledger.jsonl")
    keen = Check("keen", lambda s: [Finding("!")], "?", "?", "?", good=lambda: 0, bad=lambda: 1)
    even = Check(
        "odd", lambda s: [Finding("odd")] if s % 2 else [], "?", "?", "?", good=lambda: 0, bad=lambda: 1
    )
    subjects = ({"l": 1}, {"f": 3, "g": 5}, {"h": 2, "i": 4})
    assert book.trial(keen, *subjects).state == "refused"
    assert book.trial(even, *subjects).state == "kept"
    assert book.trial(even, subjects[0], subjects[1], {}).state == "refused"
    assert [e.rule for e in Ledger(tmp_path / "ledger.jsonl").entries] == ["keen", "odd", "odd"]
    assert Ledger(tmp_path / "ledger.jsonl").kept() == []  # the last word counts


def test_mend_uses_the_finding_and_stops_when_it_goes_in_circles():
    near = Suite(
        [Check("five", lambda x: [] if x == 5 else [Finding("not five", amount=5 - x)], "?", "?", "?")]
    )
    done = mend(1, near, lambda x, found: x + found[0].amount)
    assert done.accepted and done.result == 5 and len(done.attempts) == 2
    stuck = mend(1, near, lambda x, found: 3 - x, tries=50, key=lambda x: x)
    assert not stuck.accepted and len(stuck.attempts) == 3


def test_shrinking_leaves_only_what_is_needed():
    wanted = {3, 47, 71}
    assert set(shrink(range(100), lambda s: wanted <= set(s))) == wanted
    small = shrink_scene(
        Scene(ROOM.replace('toField="set_fraction"', 'toField="set_nothing"', 1)), x3d.semantic, "set_nothing"
    )
    assert len(small.text) < 0.05 * len(ROOM)
    subject, tries = find_failure(
        lambda r: r.randrange(1000), lambda n: n < 700, simpler=lambda n: [n // 2, n - 1]
    )
    assert subject == 700 and tries < 50


def test_evidence_goes_stale(tmp_path):
    scene = snippet(f'<Transform DEF="Part">{BOX}</Transform>')
    done = assurance.stamp(scene, x3d.ALL.run(scene), "Part")
    assert assurance.fresh(done).ok
    assert assurance.fresh(Scene(done.text.replace(b"1 1 1", b"1  1 1"))).ok  # spacing is not a change
    assert assurance.fresh(Scene(done.text.replace(b"1 1 1", b"1 1 1.1"))).status is Status.FAIL
    assert x3d.schema(done).ok, x3d.schema(done).findings
    assert assurance.stamp(done, x3d.ALL.run(done), "Part").text.count(b'name="evidence"') == 1


def test_a_goal_without_evidence_is_not_met():
    leaf = Verdict.of([], x3d.schema.strength)
    top = assurance.Goal("top", [assurance.Goal("a", [leaf]), assurance.Goal("b")])
    assert top.status is Status.UNKNOWN and top.gaps() == ["top > b"]


# ---- the command line --------------------------------------------------------------------------
def test_command_line(tmp_path):
    good, bad = tmp_path / "good.x3d", tmp_path / "bad.x3d"
    good.write_bytes(snippet('<Viewpoint description="a" position="0 0 5"/>' + BOX).text)
    bad.write_bytes(x3d.closed.bad().text)

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "x3dsure", *map(str, args)], capture_output=True, text=True
        )

    assert run("check", good).returncode == 0
    assert run("check", good, bad).returncode == 1
    assert json.loads(run("check", "--json", bad).stdout)["status"] == "fail"
    assert "<IndexedFaceSet" in run("shrink", bad, "closed").stdout
    assert run("stamp", good, tmp_path / "out.x3d").returncode == 0
    assert run("check", tmp_path / "out.x3d").returncode == 0
    assert "blind" in run("table").stdout.lower()


def test_three_line_way_in():
    assert inspect(x3d.closed.good().text.decode()).status is not Status.FAIL
