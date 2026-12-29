"""Run every check on every X3D file under some folders. Nobody planted faults here, so read each kind of finding by hand.

python corpus.py out.jsonl folder [folder ...]
"""

import json
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from x3dsure import Scene, x3d


def one(path: str) -> dict:
    start = time.time()
    try:
        report = x3d.ALL.run(Scene.load(path), path)
    except Exception as e:
        return {"path": path, "broken": f"{type(e).__name__}: {e}"[:200]}
    return {
        "path": path,
        "seconds": time.time() - start,
        "verdicts": {v.check: v.status.value for v in report.verdicts},
        "findings": {v.check: [str(f)[:300] for f in v.findings[:5]] for v in report.verdicts if v.findings},
    }


def main() -> None:
    out, *folders = sys.argv[1:]
    files = sorted(
        str(p)
        for f in folders
        for p in Path(f).rglob("*.x3d")
        if "court-" not in str(p) and p.stat().st_size < 3_000_000
    )
    totals: Counter = Counter()
    with ProcessPoolExecutor() as pool, open(out, "w") as log:
        for row in pool.map(one, files, chunksize=8):
            log.write(json.dumps(row) + "\n")
            totals.update([("(could not be read)", "")] if "broken" in row else row["verdicts"].items())
    print(len(files), "files")
    for (check, status), n in sorted(totals.items()):
        print(f"{check:<12} {status:<8} {n}")


if __name__ == "__main__":
    main()
