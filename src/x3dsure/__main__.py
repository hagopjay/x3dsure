"""python -m x3dsure judge room.x3d --light light.npz | check room.x3d | score room.x3d | shrink room.x3d closed | stamp room.x3d out.x3d | table | selftest"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import assurance, x3d
from .core import Status
from .loop import shrink_scene
from .mutate import HARMLESS, edits
from .portfolio import KillMatrix
from .scene import Scene


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="x3dsure", description="Evidence for 3D worlds.")
    sub = parser.add_subparsers(dest="do", required=True)
    p = sub.add_parser("check", help="run the checks on files; exit 1 if any fails")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--house", action="store_true", help="also run the stricter habits")
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="a doubt is a failure too")
    p = sub.add_parser("score", help="break a good file on purpose and see what the checks catch")
    p.add_argument("file", type=Path)
    p.add_argument("--per-kind", type=int, default=5)
    p.add_argument("--seed", type=int, default=0)
    p = sub.add_parser("shrink", help="cut a file down to the smallest one that still fails a check")
    p.add_argument("file", type=Path)
    p.add_argument("check", choices=[c.name for c in x3d.ALL.checks])
    p = sub.add_parser("stamp", help="write the verdicts into the file")
    p.add_argument("file", type=Path)
    p.add_argument("out", type=Path)
    p = sub.add_parser("judge", help="hear words, numbers and light, and give one verdict; exit 1 on fail, 2 on unknown")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--light", type=Path, help="the photographs' truth, one .npz")
    p.add_argument("--pictures", action="append", default=[], metavar="NAME=FOLDER", help="pictures that an engine made of the scene at the truth's views")
    p.add_argument("--passport", type=Path, help="write JSON, RDF, HTML and the sealed scene into this folder")
    p.add_argument("--quick", action="store_true", help="do not play the scene")
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("label", help="write title, creator, licence and source into the head of files that lack them")
    p.add_argument("files", nargs="+", type=Path)
    for field in ("title", "creator", "license", "reference"):
        p.add_argument(f"--{field}")
    p.add_argument("--dry-run", action="store_true")
    sub.add_parser("table", help="what each check asks and cannot see")
    sub.add_parser("selftest", help="show that every check can pass and can fail")
    a = parser.parse_args(argv)

    if a.do == "check":
        suite = (x3d.ALL if a.house else x3d.FORMAT + x3d.SCENE + x3d.EFFECT + x3d.BEHAVE).checks
        worst = 0
        for file in a.files:
            report = type(x3d.ALL)([*suite, assurance.fresh]).run(Scene.load(file), file.name)
            print(report.to_json() if a.json else report)
            worst |= report.status is Status.FAIL or (a.strict and report.status is Status.UNKNOWN)
        return int(worst)
    if a.do == "judge":
        from . import court, passport
        from .light import Truth

        truth = Truth(a.light) if a.light else None
        shots = dict(p.split("=", 1) for p in a.pictures)
        worst = 0
        for file in a.files:
            j = court.judge(file, truth, shots, played=not a.quick)
            print(court.as_json(j) if a.json else j)
            if a.passport:
                passport.write(j, a.passport, Scene.load(file), truth)
            worst = max(worst, {Status.PASS: 0, Status.UNKNOWN: 1, Status.FAIL: 2}[j.status])
        return (0, 2, 1)[worst]
    if a.do == "label":
        from .words import label

        for file in a.files:
            new, added = label(Scene.load(file), {k: v for k in ("title", "creator", "license", "reference") if (v := getattr(a, k))}, file.stem)
            print(f"{file}: {'would add' if a.dry_run else 'added'} {', '.join(added)}" if added else f"{file}: nothing to add")
            if added and not a.dry_run:
                file.write_bytes(new)
        return 0
    if a.do == "score":
        base = Scene.load(a.file)
        text = base.text.decode()
        for title, kinds in (("faults caught", None), ("harmless edits stopped", HARMLESS)):
            made = list(edits(text, a.per_kind, a.seed, kinds) if kinds else edits(text, a.per_kind, a.seed))
            matrix = KillMatrix.run(x3d.ALL, {m.id: Scene(m.text) for m in made}, base)
            print(f"{title}: {len(made) - len(matrix.missed)} of {len(made)}")
            if not kinds:
                for check, total in matrix.greedy():
                    print(f"  {check:<12} {total}")
                for m in made:
                    if m.id in matrix.missed:
                        print(f"  missed  {m.what}")
        return 0
    if a.do == "shrink":
        print(
            shrink_scene(
                Scene.load(a.file), next(c for c in x3d.ALL.checks if c.name == a.check)
            ).text.decode()
        )
        return 0
    if a.do == "stamp":
        scene = Scene.load(a.file)
        a.out.write_bytes(assurance.stamp(scene, x3d.ALL.run(scene)).text)
        return 0
    if a.do == "table":
        print(x3d.ALL.table())
        return 0
    problems = [*x3d.ALL.selftest(), *assurance.fresh.selftest()]
    print("\n".join(problems) or "every check can pass and can fail")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
