"""Break the film's room in ways that no check was tuned on, and see who notices.

python room.py path/to/room.x3d out.json [seed]
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor

from x3dsure import Scene, x3d
from x3dsure.measure import share
from x3dsure.mutate import HARMLESS, edits
from x3dsure.portfolio import KillMatrix, hidden


def said(text: str) -> dict:
    report = x3d.ALL.run(Scene(text))
    return {
        v.check: (sorted({f"{f.what} at {f.where.split(' (line')[0]}" for f in v.findings}), v.seconds)
        for v in report.verdicts
    }


def main() -> None:
    text = open(sys.argv[1], encoding="utf-8").read()
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20261227
    bad, good = list(edits(text, 12, seed)), list(edits(text, 6, seed, HARMLESS))
    with ProcessPoolExecutor() as pool:
        base, *rest = pool.map(said, [text, *(m.text for m in bad + good)], chunksize=2)

    def new(row):
        return {c for c, (found, _) in row.items() if set(found) - set(base[c][0])}

    caught = {m.id: new(r) for m, r in zip(bad, rest, strict=False)}
    alarms = {m.what: new(r) for m, r in zip(good, rest[len(bad) :], strict=True) if new(r)}
    checks = [c.name for c in x3d.ALL.checks]
    matrix = KillMatrix(caught, checks, {c: sum(r[c][1] for r in rest) / len(rest) for c in checks})
    p, low, high = share(len(bad) - len(matrix.missed), len(bad))
    print(f"faults caught: {len(bad) - len(matrix.missed)} of {len(bad)} = {p:.0%} ({low:.0%} to {high:.0%})")
    print(f"harmless edits stopped: {len(alarms)} of {len(good)} {alarms or ''}")
    print(
        "running total, best first:",
        [x for i, x in enumerate(matrix.greedy()) if i == 0 or x[1] > matrix.greedy()[i - 1][1]],
    )
    print("caught by nobody else:", {c: n for c, n in matrix.alone().items() if n})
    print("best order for stopping early:", matrix.order_by_value())
    print("smallest set with the same catches:", matrix.smallest_set())
    print("schema and semantic as two reviewers:", hidden(matrix.by(["schema"]), matrix.by(["semantic"])))
    for m in bad:
        if m.id in matrix.missed:
            print("missed:", m.what)
    json.dump(
        {
            "caught": {k: sorted(v) for k, v in caught.items()},
            "what": {m.id: m.what for m in bad},
            "costs": matrix.costs,
            "alarms": {k: sorted(v) for k, v in alarms.items()},
        },
        open(sys.argv[2], "w"),
        indent=1,
    )


if __name__ == "__main__":
    main()
