"""AI agents that build worlds: what a gate is worth, how to test a judge, and how much to say when you refuse.

The numbers for the agent are invented. The arithmetic is not: put your own measured rates in.
"""

import random

from x3dsure import Check, Finding, Suite
from x3dsure.gates import Gate, Sequential, attempts_per_step, chain, reach, test_the_tester, worth_running
from x3dsure.loop import Feedback, mend, worth_of_feedback


def long_chains():
    print("chance that 100 steps are all right, at 95 % a step")
    for name, gate in {
        "no gate": Gate(0),
        "a judge that catches half": Gate(0.5, 0.05),
        "checks that catch 90 %": Gate(0.9, 0.0),
        "99 %": Gate(0.99, 0.0),
    }.items():
        print(
            f"  {name:<26} {chain(0.95, 100, gate):6.1%}, half are gone after {reach(0.95, gate):6.0f} steps, {attempts_per_step(0.95, gate):.2f} tries a step"
        )
    saved = worth_running(0.95, Gate(0.9, 0.01), cost_of_check=0.02, cost_of_escape=20, cost_of_redo=0.5)
    print(f"  a check that costs 0.02 saves {saved:.2f} a step if an escape costs 20")


def judges():
    rng = random.Random(4)
    is_bad = [i % 5 == 0 for i in range(100)]
    yes_man = test_the_tester([False] * 100, is_bad)
    careful = test_the_tester(
        [b and rng.random() < 0.8 or not b and rng.random() < 0.05 for b in is_bad], is_bad
    )
    print(
        f"a judge that likes everything: right {yes_man['accuracy']:.0%} of the time, catches {yes_man['catch'][0]:.0%}"
    )
    p, low, high = careful["catch"]
    print(
        f"a careful judge: right {careful['accuracy']:.0%} of the time, catches {p:.0%} (20 planted faults: somewhere from {low:.0%} to {high:.0%})"
    )

    test, rng = Sequential(good=0.02, bad=0.15), random.Random(1)
    while test.answer is None:
        test.add(rng.random() < 0.02)
    print(f"is the failure rate 2 % or 15 %? {test.answer} after {test.runs} runs")


WALL = 3.0


def fits(x):
    if x + 0.5 > WALL:
        yield Finding(
            "it is inside the wall",
            "shelf",
            way_out=f"move it by {WALL - 0.5 - x:.6g}",
            amount=WALL - 0.5 - x,
        )
    if x < 2.0:
        yield Finding("it is out of reach", "shelf", way_out=f"move it by {2.0 - x:.6g}", amount=2.0 - x)


SHELF = Suite(
    [
        Check(
            "fits",
            fits,
            "Is the shelf by the wall?",
            "arithmetic",
            "everything else",
            good=lambda: 2.2,
            bad=lambda: 5.0,
        )
    ]
)


def answers(feedback: Feedback, seed: int) -> int:
    """An agent that uses what it is told, and guesses when it is told little."""
    rng = random.Random(seed)

    def propose(x, findings):
        amount = findings[0].amount
        return (
            x + amount + rng.gauss(0, 0.05) * (amount > 0) - abs(rng.gauss(0, 0.05)) * (amount < 0)
            if amount is not None
            else rng.uniform(-10, 10)
        )

    return len(mend(rng.uniform(-10, 10), SHELF, propose, tries=500, feedback=feedback).attempts)


def main():
    long_chains()
    judges()
    print("tries until the shelf fits, by how much the refusal says:")
    for level, r in worth_of_feedback(answers, runs=200).items():
        print(f"  {level:<6} median {r['median']:.0f}, one in ten needs more than {r['p90']}")
    assert chain(0.95, 100, Gate(0.99)) > 0.9 > chain(0.95, 100)


if __name__ == "__main__":
    main()
