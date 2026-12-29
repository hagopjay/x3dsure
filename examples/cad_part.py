"""CAD: a plate with a hole. Is it a solid, does it have the hole, and is the wall thick enough for every
part that the tolerances allow, not only for the one on the drawing?"""

import math

from x3dsure.exact import solid
from x3dsure.interval import prove_positive, sqrt


def plate(n=16, radius=0.3, size=1.0, thick=0.2):
    """A square plate with a round hole, as n-by-4 quads round the axis."""
    points, faces = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        out = size / 2 / max(abs(c), abs(s))
        for r in (radius, out):
            for y in (0.0, thick):
                points.append((r * c, y, r * s))
    for i in range(n):
        a, b = 4 * i, 4 * ((i + 1) % n)
        faces += [
            [a + 1, b + 1, b + 3, a + 3],
            [a, a + 2, b + 2, b],
            [a, b, b + 1, a + 1],
            [a + 2, a + 3, b + 3, b + 2],
        ]
    return points, faces


def main():
    points, faces = plate()
    whole = solid(points, faces, handles=1, crossings=True)
    print(
        f"plate: {whole.status.value}, {whole.strength.name.lower()}, V-E+F = {whole.facts['euler']}, handles {whole.facts['handles']}, volume {whole.facts['volume']:.4f}"
    )
    assert whole.ok

    faults = {
        "one face gone": (points, faces[1:]),
        "one face turned": (points, [faces[0][::-1], *faces[1:]]),
        "wrong number of holes": (points, faces),
        "hole larger than the plate": plate(radius=0.55),
    }
    for name, (p, f) in faults.items():
        verdict = solid(p, f, handles=2 if "number" in name else 1, crossings=True)
        print(f"  {name}: {verdict.findings[0]}")
        assert not verdict.ok

    # Wall between hole and edge, for a hole that may sit up to 5 mm off and be 2 mm too wide.
    def wall(dx, dz, extra, need=0.19):
        return 0.5 - sqrt(dx * dx + dz * dz) - (0.3 + extra) - need

    names = ("dx", "dz", "extra")
    fits = prove_positive(wall, [(-0.005, 0.005), (-0.005, 0.005), (0, 0.002)], names)
    print(
        f"wall of 190 mm: {fits.status.value} for every part in tolerance, {fits.facts['at_least'] * 1000:.2f} mm to spare, {fits.facts['cuts']} cuts"
    )
    loose = prove_positive(wall, [(-0.009, 0.009), (-0.009, 0.009), (0, 0.002)], names)
    print(f"with 9 mm of play: {loose.findings[0]}")
    assert fits.ok and not loose.ok


if __name__ == "__main__":
    main()
