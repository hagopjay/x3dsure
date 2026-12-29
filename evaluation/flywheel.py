"""One real turn of the flywheel, on faults planted by others.

The checks in effect.py were written after reading what earlier checks missed on six sets of the
Loom's Fault Court. They were frozen (see frozen.sha256), and then run on two sets nobody had read.
The checks in behave.py were written after those two sets were opened, so nothing fresh is left.

python flywheel.py path/to/x3d.loom/flywheel ledger.jsonl
"""

import json
import sys
from collections import Counter
from pathlib import Path

from x3dsure import Scene, behave, effect
from x3dsure.ledger import Ledger


def pairs(folder: Path) -> dict:
    manifest = json.loads((folder / "MANIFEST.json").read_text())
    manifest = manifest.get("items", manifest)
    return {
        f"{folder.parent.name}/{folder.name}/{n}": (Scene.load(folder / n), Scene.load(folder / m["twin"]))
        for n, m in manifest.items()
        if isinstance(m, dict) and m.get("twin")
    }


def healthy(folder: Path) -> dict:
    files = [*folder.glob("twin-*.x3d"), *folder.glob("decoy-*.x3d")]
    return {str(f): (Scene.load(f), None) for f in files}


def fires(rule, pair) -> bool:
    """More to say about the faulty file than about its twin, or anything at all about a healthy one."""
    bad, twin = (Counter(f.what for f in rule(s).findings) if s else Counter() for s in pair)
    return bool(bad - twin)


def join(root: Path, names, load) -> dict:
    return {k: v for n in names for k, v in load(root / n).items()}


def main() -> None:
    root, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.unlink(missing_ok=True)
    ledger = Ledger(out)
    first = [
        "court-3/set-a",
        "court-3/set-b",
        "court-4/set-a",
        "court-4/set-b",
        "court-5/set-b",
        "court-5/set-c",
    ]
    second = ["court-5/set-a", "court-5/set-s"]
    learned, fresh = join(root, first, pairs), join(root, second, pairs)
    good = join(root, first + second, healthy)
    for rule in effect.EFFECT.checks:
        ledger.trial(
            rule, learned, fresh, good, "courts 3 and 4, sets b and c of court 5", fires, max_alarm=0.02
        )
    for rule in behave.BEHAVE.checks:
        ledger.trial(rule, fresh, {}, good, "sets a and s of court 5", fires, max_alarm=0.02)
    print(ledger.table())


if __name__ == "__main__":
    main()
