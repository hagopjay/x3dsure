"""Pipelines: X3D out, X3D back, through a converter you do not trust. Relations, round trips, and evidence that travels."""

import math

from lxml import etree

from x3dsure import Scene, x3d
from x3dsure.assurance import Goal, fresh, stamp
from x3dsure.relations import Relation, agree, holds, survives

PART = '<X3D profile="Immersive" version="4.0"><Scene><Viewpoint description="front" position="0 1 6"/><Transform DEF="Part" translation="0 0.5 0" rotation="0 1 0 0.5"><Shape><Appearance><Material diffuseColor="0.7 0.2 0.1"/></Appearance><Box size="1 2 3"/></Shape></Transform></Scene></X3D>'


def careless(text: str) -> str:
    """A converter with two common faults: it rounds, and it drops metadata."""
    root = etree.fromstring(text.encode())
    for e in list(root.iter("MetadataSet")):
        e.getparent().remove(e)
    for e in root.iter("Transform"):
        if e.get("rotation"):
            e.set("rotation", " ".join(f"{float(v):.0f}" for v in e.get("rotation").split()))
    return etree.tostring(root).decode()


def volume(size):
    """The program on trial: area by a formula that forgets one face."""
    a, b, c = size
    return 2 * (a * b + b * c) + a * c


def main():
    part = Scene(PART)
    report = x3d.ALL.run(part, "part")
    stamped = stamp(part, report, "Part")
    print("evidence on the stamped file: ", fresh(stamped).status.value)
    edited = Scene(stamped.text.replace(b"1 2 3", b"1 2 4"))
    print("evidence after somebody edits:", fresh(edited).status.value, "-", fresh(edited).findings[0])
    lost = Scene(careless(stamped.text.decode()))
    print(
        "evidence after the converter: ", fresh(lost).status.value, "-", fresh(lost).facts or "none is left"
    )
    assert fresh(stamped).ok and not fresh(edited).ok

    trip = survives(
        careless,
        lambda t: t,
        [PART],
        same=lambda a, b: (
            [e.get("rotation") for e in etree.fromstring(a.encode()).iter("Transform")]
            == [e.get("rotation") for e in etree.fromstring(b.encode()).iter("Transform")]
        ),
    )
    print("round trip:", trip.status.value)
    assert not trip.ok

    # Nobody told this check the right area. It knows only how the answer must behave.
    questions = [(1.0, 2.0, 3.0), (0.5, 0.5, 4.0), (2.0, 2.0, 2.0)]
    relations = [
        Relation("turning the box changes nothing", lambda s: (s[1], s[2], s[0])),
        Relation("twice the size is four times the area", lambda s: tuple(2 * v for v in s), lambda a: 4 * a),
    ]
    for f in holds(volume, questions, relations).findings:
        print("area program:", f)
    second = agree(
        {"formula": lambda s: 2 * (s[0] * s[1] + s[1] * s[2] + s[2] * s[0]), "on trial": volume}, questions
    )
    print("against a second program:", second.findings[0])
    assert not holds(volume, questions, relations).ok and not second.ok and math.isclose(volume((1, 1, 1)), 5)

    argument = Goal(
        "This part may be used in the assembly",
        [
            Goal(
                "The file is well formed and does what it says",
                [report],
                assumes=["the X3D schema itself is right"],
            ),
            Goal("The evidence is about this version", [fresh(stamped)]),
            Goal("It holds the load"),
        ],
    )
    print(argument.outline())
    print("still to do:", argument.gaps())


if __name__ == "__main__":
    main()
