"""Architecture and BIM: write your own checks. Three house rules for an X3D plan, each with an example it must reject.

The numbers here (door 0.80 m, step 0.15 to 0.18 m, two risers and a going of 0.60 to 0.66 m) are common
design values, not a building code. Put the numbers of your own code in, with the clause beside them.
"""

import re

import numpy as np

from x3dsure import Check, Finding, Kind, Scene, Strength, Suite
from x3dsure.scene import numbers
from x3dsure.x3d import standing


def plan(door=0.9, risers=(0.17, 0.17, 0.17), lamp=2.4) -> Scene:
    def block(name, at, size):
        return f'<Transform DEF="{name}" translation="{" ".join(f"{v:g}" for v in at)}"><Shape><Appearance><Material diffuseColor="0.8 0.8 0.8"/></Appearance><Box size="{" ".join(f"{v:g}" for v in size)}"/></Shape></Transform>'

    parts = [
        block("Floor", (0, -0.1, 0), (8, 0.2, 6)),
        block("WallLeft", (-2 - door / 2, 1.25, 0), (4, 2.5, 0.2)),
        block("WallRight", (2 + door / 2, 1.25, 0), (4, 2.5, 0.2)),
        block("Lintel", (0, 2.3, 0), (door, 0.4, 0.2)),
    ]
    top = 0.0
    for i, r in enumerate(risers):
        top += r
        parts.append(block(f"Step{i + 1}", (3, top / 2, 1 + 0.29 * i), (1, top, 0.29)))
    return Scene(f'<X3D profile="Immersive" version="4.0"><Scene>{"".join(parts)}</Scene></X3D>')


def named(scene, pattern):
    return sorted((s for s in scene.solids() if re.fullmatch(pattern, s.name)), key=lambda s: s.name)


def door_width(scene):
    left, right = named(scene, "WallLeft"), named(scene, "WallRight")
    width = float(right[0].low[0] - left[0].high[0])
    if width < 0.80 - 1e-9:
        yield Finding(
            f"the opening is {width * 1000:.0f} mm wide, and 800 is needed",
            "WallLeft",
            way_out=f"move a wall by {(0.80 - width) * 1000:.0f} mm",
            amount=width,
        )


def even_stairs(scene):
    tops = [0.0, *(float(s.high[1]) for s in named(scene, r"Step\d+"))]
    rise = np.diff(tops)
    if np.ptp(rise) > 0.005:
        yield Finding(
            f"risers differ by {np.ptp(rise) * 1000:.0f} mm: people trip on the odd one",
            f"Step{int(np.argmax(abs(rise - np.median(rise)))) + 1}",
            amount=float(np.ptp(rise)),
        )
    if len(rise) and not 0.15 <= np.median(rise) <= 0.18:
        yield Finding(f"a riser of {np.median(rise) * 1000:.0f} mm is outside 150 to 180", "stairs")


def comfortable(scene):
    steps = named(scene, r"Step\d+")
    going = float(numbers(steps[0].node.get("size"))[2])
    rise = float(steps[0].high[1])
    if not 0.60 <= 2 * rise + going <= 0.66:
        yield Finding(
            f"two risers and a going make {2 * rise + going:.2f} m, and 0.60 to 0.66 suits a stride",
            "stairs",
            doubt=True,
        )


RULES = Suite(
    [
        Check(
            "door",
            door_width,
            "Can a wheelchair pass?",
            "clear opening between placed walls",
            "the door leaf itself",
            Kind.VALIDATED,
            Strength.PROVED,
            1,
            plan,
            lambda: plan(door=0.7),
        ),
        Check(
            "risers",
            even_stairs,
            "Is every step alike?",
            "tops of placed steps",
            "railings, light",
            Kind.VALIDATED,
            Strength.PROVED,
            1,
            plan,
            lambda: plan(risers=(0.17, 0.19, 0.15)),
        ),
        Check(
            "stride",
            comfortable,
            "Does the stair suit a stride?",
            "two risers and a going",
            "who is walking",
            Kind.VALIDATED,
            Strength.PROVED,
            1,
            plan,
            lambda: plan(risers=(0.12, 0.12, 0.12)),
        ),
        standing(),
    ],
    "house rules",
)


def main():
    assert RULES.selftest() == []
    print(RULES.run(plan(), "as drawn"))
    report = RULES.run(plan(door=0.75, risers=(0.17, 0.17, 0.19)), "as changed")
    print(report)
    assert report.failed == ["door", "risers"]


if __name__ == "__main__":
    main()
