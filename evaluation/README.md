# Evaluation

| Script | Question | Result |
|---|---|---|
| `room.py` | What do the checks see in the film's room, broken with a new seed? | `room.txt`, `room.json` |
| `courts.py` | What do they see in pairs that others planted? | `court5-blind-first-run.txt`, `learning-sets.txt`, `held-out-sets.txt`, `after-second-turn.txt` |
| `flywheel.py` | Which of the new checks earned their place? | `ledger.jsonl`, `ledger.md` |
| `corpus.py` | What do they say about files where nobody planted anything? | `corpus-totals.txt` |

## The order of events, because it decides what the numbers mean

1. The first checks ran on all four sets of court 5: 35 of 76 pairs, 31 of them caught by x3d_mcp's own rules. That run printed no misses. It did print the four pairs that only this library caught, all four of them in the held-out sets below.
2. I read the misses of courts 3 and 4 and of sets b and c of court 5, and wrote `effect.py` from them.
3. The code was frozen (`frozen.sha256`), and then run on sets a and s of court 5. It caught 18 of 36, one more than before. The hash covers the code at that moment: `scene.py` and `effect.py` have since been laid out by a formatter, the strength labels became more modest, and `x3d.py` gained the `behave` checks.
4. I read those misses too, and wrote `behave.py`. No unread set was left to judge it on.

A pair counts as caught when a check says more about the faulty file than about its healthy twin. The x3d_mcp rules were run on the text alone, without the folder beside it, so checks that need other files could not speak. These figures are therefore not the ones in the court's own report.

## What the repositories' own files showed

The first run gave false alarms: drum skins called holes, collision shapes called doubles, loops called broken that were meant to restart. Those checks were mended, and `tests/test_checks.py` keeps the first two from coming back. The files include test cases that are wrong on purpose, so a finding is not always news. These looked real when I followed them up:

- Two test files in the Loom (`x3d.threejs/bridge/fixtures/IndexedFaceSet.x3d` and `CoordinateDouble.x3d`) hold a pyramid whose faces all look inward. I worked the first one out by hand.
- `gallery-01-pendulum-wave.x3d` in x3d-blender-io has colours that swing 3.2 times a second. The accessibility limit is 3, for large bright areas. I did not measure the area.
- `SpringBone.x3d` declares a prototype field `enabled` that is connected to nothing in the file. A program outside the file may read it.

## Version 0.2

The behaviour checks were judged on their own set of 168 faults. The faults, the frozen files and the raw results are in the behaviour court, delivered separately. The hashes in `frozen.sha256` belong to version 0.1.
