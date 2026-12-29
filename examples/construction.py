"""Construction: is there an order of work in which nothing hangs in the air and nobody stands under a load?

A plan is a set of tasks with what each one needs. Every order that the plan allows is visited.
"""

from x3dsure.states import Model, check, explore

NEEDS = {  # what the plan says must be done before
    "footings": set(),
    "columns": {"footings"},
    "beam": {"columns"},
    "slab": {"beam"},
    "props out": {"slab"},
    "roof": {"slab"},
}
REALLY = NEEDS | {"slab": {"beam", "props in"}, "props out": {"slab", "slab cured"}}


def site(needs, extra=()):
    tasks = {**needs, **{t: set() for t in extra}}

    def events(done):
        return [t for t, before in tasks.items() if t not in done and before <= done]

    return Model([frozenset()], events, lambda done, t: done | {t})


def falls(done):
    """What physics needs, whatever the plan says."""
    return ("slab" in done and "props in" not in done) or ("props out" in done and "slab cured" not in done)


def main():
    never, goal = {"something falls": falls}, {"the roof": lambda d: "roof" in d}
    plan = check(site(NEEDS, ["props in", "slab cured"]), never, goal)
    print(f"the plan as written: {plan.status.value}: {plan.findings[0]}")
    good = check(site(REALLY | {"props in": {"footings"}, "slab cured": {"slab"}}), never, goal)
    print(
        f"with two more arrows: {good.status.value} for every order, {good.facts['states']} situations, {good.facts['transitions']} steps"
    )
    assert not plan.ok and good.ok

    # A plan can also be impossible. That shows as a goal that is lost from the start.
    stuck = check(site(REALLY | {"props in": {"slab"}, "slab cured": {"slab"}}), can_always=goal)
    print(f"props wait for the slab and the slab for the props: {stuck.status.value}: {stuck.findings[0]}")
    assert not stuck.ok and len(explore(site(NEEDS)).parent) > 1


if __name__ == "__main__":
    main()
