# The code behind "Seven kinds of sure"

Every Python script that made the film, and the Lean proof.

- `as-run/` holds the files exactly as they ran. They were written fast and are very dense.
- `readable/` holds the same programs, laid out by a formatter. I compared the syntax trees of all 33 files, and they are identical.
- For code to build on, use the library. The last column says where each idea went.

## The path from a room to a film

| Step | Script | What it does | In the library |
|---|---|---|---|
| 1 | `room.py` | writes the X3D room, good or with chosen faults, evidence included | `assurance` |
| 2 | `fem.py` | the bracket solver, its known-answer test and planted bugs | `solver` |
| 3 | `witness.py` | the seven checks | `x3d`, `exact`, `states`, `motion`, `measure` |
| 4 | `order.py`, `lean/Interlock.lean` | the door logic in every order, then for any number of people (Z3, Lean) | `states` |
| 5 | `data.py` | rounding map, map of arm poses, certificates, solver tables, Galileo fit | `exact`, `motion`, `solver` |
| 6 | `mutate.py`, `matrix.py` | break the room 696 times, run the seven checks on each | `mutate`, `portfolio` |
| 7 | `eye.py`, `eyecmp.py` | X_ITE pictures of each broken room, compared with the good one | `x3d.pictures` |
| 8 | `learn.py`, `float.py` | eight rules learned from the misses, scored on the other half | `ledger`, `x3d` |
| 9 | `repair.py` | mending with three kinds of answer | `loop` |
| 10 | `usdtrip.py`, `usdjudge.py`, `usdsame.py`, `usdcount.py` | X3D to Blender to USD, NVIDIA's validator, and what survived | `relations` |
| 11 | `scene.py`, `plates.py`, `incl_bg.py` | the room in Blender: materials, light, cameras, Cycles pictures | |
| 12 | `witness_lite.py`, `kit.py`, `film.py` | state graph layout, drawing tools, and the film shot by shot | |
| 13 | `score.py` | the music, made from numbers | |
| 14 | `encode.py`, `vtt.py` | one video file for each shot, and the captions | |

Helpers: `tune.py`, `tune2.py` and `tune3.py` searched for an arm path that every frame calls clear and that still hits. `check_mesh_gap.py` measured the hit again on the drawn triangles. `remotion.py` ran the motion check again after I had added the joint housings. `save_blend.py` wrote the .blend files. `test1.py` and `w12.py` were first trials.

## Run it

```bash
mkdir -p out/pl out/parts out/usd
python order.py; python data.py
python mutate.py; python matrix.py out/mutA; python matrix.py out/mutB
python learn.py; python repair.py
python plates.py <names>          # about 1.5 hours on 4 cores
python film.py part 0 240 clip.mp4   # frames 0 to 240
python score.py; python encode.py <shot names>; python vtt.py
```

**Change these paths first.** Some scripts hold paths from the machine they ran on: `/home/user/work` (these scripts), `/home/user/repos/x3d-blender-io/source`, `/home/user/xite` (X_ITE from npm), `/tmp/eye` and the Inter and JetBrains Mono fonts in `kit.py`. The room files `out/*.x3d` come from `room.room(flaws)`, and are also in the film's folder.

**Needs:** Python 3.13, numpy, numba, scipy, lxml, opencv, Pillow, z3-solver, x3d_mcp, Blender's `bpy` 5.3, Playwright with Chrome, omniverse-asset-validator in an environment of its own, ffmpeg, and Lean 4.

I ran the readable `witness.py` again on the good room and the faulty room: seven passes and seven failures, as in the film. I did not render the film again from this copy.
