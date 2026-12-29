"""Simulation: is the solver solving, and does the answer match the world?

1. A pendulum integrator with one word wrong. It looks right in every picture and loses a whole order.
2. Energy over ten thousand steps: a steady drift against a bounded wobble.
3. Galileo's inclined plane (folio 107v of his working papers): a fall law judged against measurements.
"""

import math

from x3dsure.measure import power_law, series_agrees
from x3dsure.solver import conserved, converges

G, LENGTH = 9.80665, 1.0
GALILEO = [32, 130, 298, 526, 824, 1192, 1620, 2104]  # distance in punti after 1, 2, ... 8 equal beats


def slope(angle, rate):
    return rate, -G / LENGTH * math.sin(angle)


def rk4(angle, rate, h, slip=False):
    k1 = slope(angle, rate)
    k2 = slope(angle + h / 2 * k1[0], rate + h / 2 * k1[1])
    k3 = slope(angle + h / 2 * k2[0], rate + h / 2 * k2[1])
    last = k2 if slip else k3  # the slip: the last look starts from the wrong slope
    k4 = slope(angle + h * last[0], rate + h * last[1])
    return tuple(
        y + h / 6 * (a + 2 * b + 2 * c + d)
        for y, a, b, c, d in zip((angle, rate), k1, k2, k3, k4, strict=True)
    )


def swing(h, slip=False, until=1.0):
    y = (1.0, 0.0)
    for _ in range(round(until / h)):
        y = rk4(*y, h, slip)
    return y[0]


def energies(step, h, n):
    angle, rate, out = 1.0, 0.0, []
    for _ in range(n):
        out.append(0.5 * (LENGTH * rate) ** 2 + G * LENGTH * (1 - math.cos(angle)))
        angle, rate = step(angle, rate, h)
    return out


def euler(angle, rate, h):
    return angle + h * rate, rate + h * slope(angle, rate)[1]


def symplectic(angle, rate, h):
    rate += h * slope(angle, rate)[1]
    return angle + h * rate, rate


def main():
    truth, sizes = swing(1 / 4096), [1 / 16, 1 / 32, 1 / 64, 1 / 128]
    good = converges(lambda h: abs(swing(h) - truth), sizes, promised=4)
    bad = converges(lambda h: abs(swing(h, slip=True) - truth), sizes, promised=4)
    print(f"right integrator: order {good.facts['orders'][-1]:.2f}, {good.status.value}")
    print(f"one word wrong:   {bad.findings[0]}")
    print(
        f"    and yet its error at h = 1/128 is only {bad.facts['errors'][-1]:.1e} rad: nobody would see it"
    )
    assert good.ok and not bad.ok

    drift, wobble = (
        conserved(energies(euler, 0.001, 10_000), 0.02),
        conserved(energies(symplectic, 0.001, 10_000), 0.02),
    )
    print(f"plain Euler:      {drift.findings[0]}")
    print(f"symplectic Euler: {wobble.status.value}, worst {wobble.facts['worst']:+.1e}")
    assert not drift.ok and wobble.ok

    beats = range(1, 9)
    scale, power = power_law(beats, GALILEO)
    square = sum(d * n**2 for n, d in zip(beats, GALILEO, strict=True)) / sum(n**4 for n in beats)
    linear = sum(d * n for n, d in zip(beats, GALILEO, strict=True)) / sum(n * n for n in beats)
    law = series_agrees([square * n**2 for n in beats], GALILEO, u=6)
    rival = series_agrees([linear * n for n in beats], GALILEO, u=6)
    print(
        f"Galileo: distance grows as time to the power {power:.3f}; square law {law.status.value}, straight line {rival.status.value}"
    )
    assert law.ok and not rival.ok


if __name__ == "__main__":
    main()
