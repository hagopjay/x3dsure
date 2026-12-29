"""Checks that play a scene: each fault must be found, and the healthy twin must stay silent."""

import pytest

pytest.importorskip("py_mini_racer")

from x3dsure.rehearse import REHEARSE
from x3dsure.samples import BOX, snippet

CLOCK = '<TimeSensor DEF="Clock" cycleInterval="2"/>'
SLIDE = '<PositionInterpolator DEF="Slide" key="0 1" keyValue="0 0 0 0 2 0"/>'
PLAY = (
    '<ROUTE fromNode="Clock" fromField="fraction_changed" toNode="Slide" toField="set_fraction"/>'
    '<ROUTE fromNode="Slide" fromField="value_changed" toNode="Lift" toField="set_translation"/>'
)
LIFT = f'<Transform DEF="Lift">{BOX}</Transform><Group><TouchSensor DEF="Button"/>{BOX}</Group>'


def script(code, field="press", kind="SFTime"):
    return (
        f'<Script DEF="Logic"><field name="{field}" type="{kind}" accessType="inputOnly"/>'
        f'<field name="start" type="SFTime" accessType="outputOnly"/><![CDATA[ecmascript:{code}]]></Script>'
    )


def wired(code, source="touchTime", kind="SFTime"):
    return snippet(
        LIFT + CLOCK + SLIDE + script(code, kind=kind) + PLAY
        + f'<ROUTE fromNode="Button" fromField="{source}" toNode="Logic" toField="press"/>'
        '<ROUTE fromNode="Logic" fromField="start" toNode="Clock" toField="startTime"/>'
    )


def spoken(scene):
    return {v.check for v in REHEARSE.run(scene).verdicts for f in v.findings}


def test_a_healthy_button_is_left_alone():
    assert spoken(wired("function press(value, time) { start = time; }")) == set()


@pytest.mark.parametrize(
    "code, check",
    [
        ("function pressed(value, time) { start = time; }", "logic"),
        ("function press(value, time) { start = tiem; }", "logic"),
        ("function press(value, time) { start = nothing.time; } var nothing;", "crashes"),
        ("function press(value, time) { }", "answers"),
    ],
)
def test_a_fault_in_a_script_is_found(code, check):
    assert check in spoken(wired(code))


def test_the_same_result_twice():
    scene = wired("function press(value, time) { start = time; }")
    assert [v.status for v in REHEARSE.run(scene).verdicts] == [v.status for v in REHEARSE.run(scene).verdicts]


def test_a_prototype_gives_its_values_to_the_script_inside():
    code = "function press(value, time) { if (limit > 5) start = time; }"
    body = (
        '<Script DEF="Logic"><field name="press" type="SFTime" accessType="inputOnly"/>'
        '<field name="limit" type="SFFloat" accessType="initializeOnly"/><field name="start" type="SFTime" accessType="outputOnly"/>'
        '<IS><connect nodeField="press" protoField="press"/><connect nodeField="limit" protoField="limit"/>'
        f'<connect nodeField="start" protoField="start"/></IS><![CDATA[ecmascript:{code}]]></Script>'
    )
    declared = (
        '<ProtoDeclare name="Gate"><ProtoInterface><field name="press" type="SFTime" accessType="inputOnly"/>'
        '<field name="limit" type="SFFloat" accessType="initializeOnly" value="0"/>'
        f'<field name="start" type="SFTime" accessType="outputOnly"/></ProtoInterface><ProtoBody>{body}</ProtoBody></ProtoDeclare>'
    )
    used = '<ProtoInstance name="Gate" DEF="Gate"><fieldValue name="limit" value="{}"/></ProtoInstance>'
    wires = (
        '<ROUTE fromNode="Button" fromField="touchTime" toNode="Gate" toField="press"/>'
        '<ROUTE fromNode="Gate" fromField="start" toNode="Clock" toField="startTime"/>'
    )
    scene = lambda limit: snippet(declared + LIFT + CLOCK + SLIDE + used.format(limit) + PLAY + wires)
    assert "answers" not in spoken(scene(9))
    assert "answers" in spoken(scene(1))
