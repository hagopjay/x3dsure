"""Robotics: the cell from the film. A safety controller in three versions, and an arm that passes a thin mast.

Frames at 60 a second say "clear". The certificate looks between them.
"""

import math

from x3dsure.motion import Arm, Capsule, bodies_gap, certify_clear, fps_to_trust, frames_see
from x3dsure.states import Model, check, random_walk

# State: door open?, people inside, running?, cleared?
VERSIONS = {
    "v1": {"start needs an empty cell": False, "a person stops it": False},
    "v2": {"start needs an empty cell": True, "a person stops it": False},
    "v3": {"start needs an empty cell": True, "a person stops it": True},
}


def cell(rules, together):
    """The controller counts people as its events arrive. A moment may hold several events, in any order."""

    def events(s):
        door, people, *_ = s
        out = ["close" if door else "open", "reset", "start"]
        return out + (["enter"] if door and people < 2 else []) + (["leave"] if door and people else [])

    def step(s, e):
        door, people, run, cleared = s
        if e == "open":
            return (True, people, False, False)
        if e == "close":
            return (False, people, run, cleared)
        if e == "enter":
            stop = rules["a person stops it"]
            return (door, people + 1, run and not stop, cleared and not stop)
        if e == "leave":
            return (door, max(0, people - 1), run, cleared)
        if e == "reset":
            return (door, people, run, cleared or people == 0)
        go = not door and cleared and (people == 0 or not rules["start needs an empty cell"])
        return (door, people, run or go, cleared and not go)

    return Model(
        [(False, 0, False, False)], events, step, together, lambda a, b: {a, b} == {"enter", "leave"}
    )


def logic():
    hurt, works = (
        {"the robot runs with somebody inside": lambda s: s[2] and s[1] > 0},
        {"running again": lambda s: s[2]},
    )
    for name, rules in VERSIONS.items():
        for together in (1, 3):
            verdict = check(cell(rules, together), hurt, works)
            print(
                f"{name}, up to {together} events at once: {verdict.status.value} over {verdict.facts['states']} states. {verdict.findings[0] if verdict.findings else ''}"
            )
    assert (
        check(cell(VERSIONS["v2"], 1), hurt).ok
        and not check(cell(VERSIONS["v2"], 3), hurt).ok
        and check(cell(VERSIONS["v3"], 3), hurt, works).ok
    )
    print(
        "clicking at random on v2, one event at a time:",
        random_walk(cell(VERSIONS["v2"], 1), hurt["the robot runs with somebody inside"], 50_000)
        or "nothing in 50,000 moments",
    )


KEYS = [0, 0.10, 0.20, 0.27, 0.34, 0.44, 0.54, 0.62, 0.74, 0.86, 1]
SHARED = {
    0: [-1.25, 0.55, 1.30, 1.2],
    1: [-1.25, 0.95, 1.35, 0.84],
    2: [-1.25, 0.95, 1.35, 0.84],
    6: [1.45, 0.98, 1.30, 0.86],
    7: [1.45, 0.98, 1.30, 0.86],
    8: [1.45, 0.02, 1.62, 1.5],
    9: [0.2, 0.02, 1.62, 1.45],
    10: [-1.25, 0.55, 1.30, 1.2],
}
PATHS = {
    "tool held outward": SHARED
    | {3: [-1.25, 0.40, 1.20, 0.6], 4: [0.35, 0.50, 1.20, 0.6], 5: [1.45, 0.50, 1.20, 0.6]},
    "tool tucked in": SHARED
    | {3: [-1.25, 0.05, 1.55, 1.5], 4: [0.35, 0.05, 1.62, 1.45], 5: [1.45, 0.40, 1.30, 1.4]},
}
ARM = Arm(
    offsets=[(0, 0, 0), (0, 0.55, 0), (0, 0.95, 0), (0, 0.85, 0), (0, 0.28, 0)],
    axes=[(0, 1, 0), (0, 0, -1), (0, 0, -1), (0, 0, -1)],
    radii=[0.0, 0.075 * 1.7 / math.sqrt(2), 0.055 * 1.7 / math.sqrt(2), 0.028],
    drums=[None, ((0, 0, 1), 0.14, 0.13), ((0, 0, 1), 0.1, 0.09), ((0, 0, 1), 0.1, 0.09)],
)
MAST = [Capsule((1.416, 0, -0.326), (1.416, 2.3, -0.326), 0.008, "mast")]
CYCLE = 6.0


def motion():
    print(f"to trust frames here you would need about {fps_to_trust(5.7, 0.016 + 0.056):.0f} a second")
    for name, poses in PATHS.items():
        rows = [poses[i] for i in range(len(KEYS))]

        def angles(t, rows=rows):
            u = min(max(t / CYCLE, 0), 1)
            i = max(k for k in range(len(KEYS) - 1) if KEYS[k] <= u)
            f = (u - KEYS[i]) / (KEYS[i + 1] - KEYS[i])
            return [a + f * (b - a) for a, b in zip(rows[i], rows[i + 1], strict=True)]

        def gap(t, angles=angles):
            # The first link is the pedestal's own axis: it does not move, so it is left out.
            return bodies_gap([c for c in ARM.capsules(angles(t)) if c.name != "link 0"], MAST)[0]

        clear, least, certificates = *frames_see(gap, 0, CYCLE, 60), []
        for i in range(len(KEYS) - 1):  # between two keys every joint turns at one speed
            a, b = KEYS[i] * CYCLE, KEYS[i + 1] * CYCLE
            rates = [(q - p) / (b - a) for p, q in zip(rows[i], rows[i + 1], strict=True)]
            certificates.append(certify_clear(gap, ARM.speed_bound(rates), a, b))
        bad = [f for c in certificates for f in c.findings]
        looks = sum(c.facts["looks"] for c in certificates)
        print(
            f"{name}: 360 frames say {'clear' if clear else 'hit'} (least gap {least * 1000:.1f} mm); the certificate says {bad[0] if bad else f'clear for every instant, {looks} looks'}"
        )
        assert clear and bool(bad) == (name == "tool held outward")


def main():
    logic()
    motion()


if __name__ == "__main__":
    main()
