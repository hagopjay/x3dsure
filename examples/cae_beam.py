"""CAE: a cantilever solved with finite elements, and the three separate questions about its number.

Does the program solve the equations (verification)? How far is this mesh from the limit (error bar)?
Is the number close enough to a measurement to be used (validation)? Three answers, not one.
"""

import numpy as np

from x3dsure.measure import Quantity, agrees
from x3dsure.solver import claim_holds, converges, grid_estimate

E, I0, LENGTH, LOAD = 70e9, 2.0e-9, 0.5, 60.0


def tip(n, taper=0.5):
    """Tip deflection (m) of a cantilever whose stiffness falls towards the tip, with n beam elements."""
    k, h = np.zeros((2 * n + 2, 2 * n + 2)), LENGTH / n
    for i in range(n):
        ei = E * I0 * (1 - taper * (i + 0.5) / n)  # one stiffness for each element, taken at its middle
        block = (
            ei
            / h**3
            * np.array(
                [
                    [12, 6 * h, -12, 6 * h],
                    [6 * h, 4 * h * h, -6 * h, 2 * h * h],
                    [-12, -6 * h, 12, -6 * h],
                    [6 * h, 2 * h * h, -6 * h, 4 * h * h],
                ]
            )
        )
        k[2 * i : 2 * i + 4, 2 * i : 2 * i + 4] += block
    f = np.zeros(2 * n + 2)
    f[-2] = LOAD
    return float(np.linalg.solve(k[2:, 2:], f[2:])[-2])


def exact(taper=0.5):
    """The integral of load x arm^2 / stiffness, done by hand."""
    # w = P/(E I) * integral of (L-x)^2 / (1 - t x/L) dx, with s = x/L
    t = taper
    c = 1 / t
    integral = (c - 1) ** 2 * (1 / t) * -np.log(1 - t) + (1 / t) * (-(c - 1) * 2 + (c * c - (c - 1) ** 2) / 2)
    return LOAD * LENGTH**3 / (E * I0) * integral


def main():
    order = converges(
        lambda h: abs(tip(round(LENGTH / h)) - exact()), [LENGTH / n for n in (4, 8, 16, 32)], promised=2
    )
    print(f"verification: order {order.facts['orders'][-1]:.2f}, {order.status.value}")
    solved = grid_estimate(tip(4), tip(8), tip(16))
    print(
        f"error bar:    {solved.value * 1000:.4f} mm, plus or minus {solved.band * 1000:.4f}; the exact value is {exact() * 1000:.4f}"
    )
    assert order.ok and abs(solved.value - exact()) <= solved.band

    honest, wrong = claim_holds(exact(), solved, 5e-5), claim_holds(exact() * 1.03, solved, 5e-5)
    print(f"claims:       honest {honest.status.value}, 3 % too high {wrong.status.value}")
    assert honest.ok and not wrong.ok

    # Invented measurements, to show the three possible answers. ``required`` is said before looking.
    model = Quantity(solved.value * 1000, 0.05, "mm", "this file")
    for name, data in {
        "a good gauge": Quantity(model.value - 0.2, 0.05, "mm", "invented"),
        "a blunt gauge": Quantity(model.value - 0.2, 1.0, "mm", "invented"),
        "a softer beam": Quantity(model.value + 3.0, 0.05, "mm", "invented"),
    }.items():
        verdict = agrees(model, data, required=0.8, u_numeric=solved.band * 1000)
        print(f"validation, {name}: {verdict.status.value} {verdict.findings[0] if verdict.findings else ''}")


if __name__ == "__main__":
    main()
