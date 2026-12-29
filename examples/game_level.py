"""Games: can this level always be finished? A key, two locked doors, a drop you cannot climb back, and a lift.

Testers find what they think of. This visits every situation the player can get into.
"""

from x3dsure.states import Model, check, explore, races, random_walk

# (room, keys, red open, blue open, key taken)
START = ("hall", 0, False, False, False)


def level(ladder: bool) -> Model:
    ways = {
        "hall": ["store", "pit"],
        "store": ["hall"],
        "pit": ["hall"] if ladder else [],
        "red": ["hall"],
        "blue": ["hall", "end"],
        "end": [],
    }

    def events(s):
        room, keys, red, blue, taken = s
        out = [f"go {r}" for r in ways[room]]
        if room == "store" and not taken:
            out.append("take key")
        if room == "hall":
            out += ["go red"] if red else ["unlock red"] if keys else []
            out += ["go blue"] if blue else ["unlock blue"] if keys else []
        return out

    def step(s, e):
        room, keys, red, blue, taken = s
        if e.startswith("go "):
            return (e[3:], keys, red, blue, taken)
        if e == "take key":
            return (room, keys + 1, red, blue, True)
        return (room, keys - 1, red or e == "unlock red", blue or e == "unlock blue", taken)

    return Model([START], events, step)


def main():
    goal = {"the end": lambda s: s[0] == "end"}
    verdict = check(level(ladder=False), can_always=goal)
    print(f"as built: {verdict.status.value}: {verdict.findings[0]}")
    assert not verdict.ok
    # The pit is one trap. Mend it, and the checker finds the second: spending the only key on red.
    verdict = check(level(ladder=True), can_always=goal)
    print(f"with a ladder: {verdict.status.value}: {verdict.findings[0]}")
    assert not verdict.ok

    # Mend: red gives the key back.
    fixed = level(ladder=True)
    old = fixed.step
    fixed.step = lambda s, e: (s[0], s[1], True, s[3], s[4]) if e == "unlock red" else old(s, e)
    verdict = check(fixed, never={"a negative number of keys": lambda s: s[1] < 0}, can_always=goal)
    print(
        f"red gives its key back: {verdict.status.value}, {verdict.strength.name.lower()} over {verdict.facts['states']} situations"
    )
    assert verdict.ok

    # A lift that takes two messages in one frame.
    lift = Model(
        ["still"], lambda s: ["call", "stop"], lambda s, e: "moving" if e == "call" else "still", together=2
    )
    print(f"lift: {races(lift).status.value}: {races(lift).findings[0]}")
    print(
        f"a random player falls in the pit after {random_walk(level(False), lambda s: s[0] == 'pit', 1000)} moves; the full search has {len(explore(level(False)).parent)} situations"
    )


if __name__ == "__main__":
    main()
