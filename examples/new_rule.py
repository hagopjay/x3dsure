"""The flywheel in one file: an escape becomes a rule, and the rule is judged on faults nobody read.

Two rules are proposed for the same escape, a light that was turned off. One learned the case, one the kind.
"""

from x3dsure import Check, Finding, Scene
from x3dsure.ledger import Ledger
from x3dsure.loop import shrink_scene


def room(lamps, extra="") -> Scene:
    shapes = "".join(f'<PointLight DEF="{n}" intensity="{i}" radius="9"/>' for n, i in lamps.items())
    return Scene(
        f'<X3D profile="Immersive" version="4.0"><Scene><Group DEF="Room">{shapes}<Transform DEF="Desk"><Shape><Box size="1 1 1"/></Shape></Transform>{extra}</Group></Scene></X3D>'
    )


def the_case(scene):
    if (e := scene.names.get("Hall")) is not None and e.get("intensity") == "0":
        yield Finding("the lamp in the hall is off", "Hall")


def the_kind(scene):
    for e in scene.of("PointLight", "SpotLight", "DirectionalLight"):
        routed = any(r.target == e.get("DEF") for r in scene.routes)
        if float(e.get("intensity") or 1) == 0 and not routed:
            yield Finding(
                "a light at 0 that nothing can turn up", scene.label(e), way_out="raise it, or delete it"
            )


def rule(name, run):
    return Check(
        name,
        run,
        "Does every lamp shine?",
        "reading intensity",
        "lamps behind walls",
        good=lambda: room({"Hall": 1}),
        bad=lambda: room({"Hall": 0}),
    )


def main():
    learned = {"escape 1": room({"Hall": 0, "Desk1": 1})}
    fresh = {f"fresh {i}": room({"Hall": 1, name: 0}) for i, name in enumerate(["Stair", "Porch", "Attic"])}
    dimmer = '<ScalarInterpolator DEF="Dim" key="0 1" keyValue="0 1"/><ROUTE fromNode="Dim" fromField="value_changed" toNode="Stage" toField="set_intensity"/>'
    harmless = {
        "all on": room({"Hall": 1, "Porch": 0.2}),
        "on a dimmer": room({"Stage": 0}, dimmer),
        "none": room({}),
    }
    ledger = Ledger()
    for name, run in (("hall lamp", the_case), ("dead light", the_kind)):
        entry = ledger.trial(rule(name, run), learned, fresh, harmless, "escape 1")
        print(f"{name}: {entry.state}, because {entry.why}")
    assert ledger.kept() == ["dead light"]
    print(ledger.table())
    small = shrink_scene(fresh["fresh 0"], rule("dead light", the_kind))
    print("the smallest file that shows it:", small.text.decode())


if __name__ == "__main__":
    main()
