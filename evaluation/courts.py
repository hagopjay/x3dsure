"""Score the checks on pairs that somebody else planted: a faulty file and its healthy twin.

A pair counts as caught when a check says more about the faulty file than about its twin. A check that
says something about a healthy file is counted as well, on twins and on decoys. Each file is judged alone.

python courts.py folder-with-MANIFEST.json [more folders]
"""

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from x3dsure import Scene, x3d
from x3dsure.measure import share

THEIRS = {"schema", "semantic"}  # x3d_mcp's own rules, tuned on earlier courts


def said(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    return [(v.check, f.what) for v in x3d.ALL.run(Scene(text)).verdicts for f in v.findings]


def main() -> None:
    rows, healthy = [], []
    for folder in map(Path, sys.argv[1:]):
        manifest = json.loads((folder / "MANIFEST.json").read_text())
        manifest = manifest.get("items", manifest)
        rows += [
            (folder, folder / name, folder / m["twin"], m)
            for name, m in manifest.items()
            if isinstance(m, dict) and "fault" in m and m.get("twin")
        ]
        healthy += sorted(folder.glob("twin-*.x3d")) + sorted(folder.glob("decoy-*.x3d"))
    files = sorted({p for _, a, b, _ in rows for p in (a, b)} | set(healthy))
    with ProcessPoolExecutor() as pool:
        report = dict(zip(files, pool.map(said, files, chunksize=4), strict=True))

    by_check, ours_only, none, theirs = Counter(), [], [], 0
    for folder, bad, good, m in rows:
        new = Counter(report[bad]) - Counter(report[good])
        checks = {c for c, _ in new}
        by_check.update(checks)
        theirs += bool(checks & THEIRS)
        if checks and not checks & THEIRS:
            ours_only.append((folder, bad.name, sorted(checks), m["fault"]))
        if not checks:
            none.append((folder, bad.name, m["fault"]))
    caught = theirs + len(ours_only)
    low, high = share(caught, len(rows))[1:]
    print(
        f"{len(rows)} pairs: x3d_mcp's rules {theirs}, with the checks of this library {caught} ({low:.0%} to {high:.0%})"
    )
    for c, n in by_check.most_common():
        print(f"  {c:<10} {n}")
    quiet = Counter(c for p in set(healthy) for c in {c for c, _ in report[p]})
    print(f"said something about one of {len(set(healthy))} healthy files:")
    for c, n in quiet.most_common():
        print(f"  {c:<10} {n}")
    for folder, name, checks, fault in ours_only:
        print(f"ADDED  {folder.parent.name}/{folder.name} {name} {checks}: {str(fault)[:160]}")
    for folder, name, fault in none:
        print(f"MISSED {folder.parent.name}/{folder.name} {name}: {str(fault)[:200]}")


if __name__ == "__main__":
    main()
