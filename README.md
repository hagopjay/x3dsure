# x3dsure

Evidence for 3D worlds: validation, verification, proof, evaluation, and the flywheel that joins them.

This library grew out of the code behind the film *Seven kinds of sure*. The film's own scripts are all here too, in [`film/`](film/README.md). The ideas behind both are in [`HANDBOOK.md`](HANDBOOK.md).

## New in 0.3: one court for every scene

`x3dsure judge` brings validation, the ontology, the Lean proofs and real photographs into one verdict. [`COURT.md`](COURT.md) explains it, and shows a public 3D scan that passes every check on its words and numbers while photographs prove that it shows another edition of the product.

```bash
pip install -e .[court]                              # rdflib, pyshacl, opencv, mini-racer
x3dsure judge scene.x3d                              # words and numbers
x3dsure judge scene.x3d --light light.npz            # and light: photographs as a Gaussian splat with an error bar on every pixel
x3dsure judge scene.x3d --light light.npz --pictures X_ITE=shots/ --passport out/
```

## Start

```bash
pip install -e .            # needs lxml and numpy
pip install -e .[proofs]    # adds z3-solver, for proofs without a bound
pip install -e .[behaviour] # adds mini-racer (V8), so that the scene can be played
python -m x3dsure check room.x3d
```

The checks `schema` and `semantic` call [x3d_mcp](https://github.com/hagopjay/x3d_mcp). Without it they are skipped, and the report says so. Everything else works alone.

```python
from x3dsure import inspect
report = inspect("room.x3d")
print(report)                      # every check, how strong it is, and each finding with a way out
```

| Command | What it does |
|---|---|
| `x3dsure check a.x3d b.x3d` | runs the checks. Exit code 1 if any fails. `--strict` counts a doubt as a failure, `--json` is for machines, `--house` adds stricter habits |
| `x3dsure score room.x3d` | breaks your file on purpose and shows which faults your checks miss |
| `x3dsure shrink bad.x3d closed` | cuts a file down to the smallest one that still fails that check |
| `x3dsure stamp in.x3d out.x3d` | writes the verdicts into the file, with a fingerprint that goes stale when the file changes |
| `x3dsure judge a.x3d` | the court: words, numbers and light, judged by a program proved in Lean. Exit code 0 pass, 1 fail, 2 unknown |
| `x3dsure label a.x3d --creator NAME --license URL` | writes author, licence and title into the head. `--dry-run` shows what would change |
| `x3dsure table` | what each check asks, and what it cannot see |
| `x3dsure selftest` | shows that every check can pass and can fail |

## What is inside

| Module | Question | Use it for |
|---|---|---|
| `core` | What may a verdict say? | pass, fail or **unknown**, and how far a pass reaches: opinion, sampled, bounded, certified, proved |
| `x3d` | Is this X3D file sound? | 12 checks on format, wires, loops, skins, flashes, races, scale and habits |
| `effect` | Does it do anything? | 7 checks for lights, sounds, fields and levels that nobody will ever see or hear |
| `behave` | Will it behave? | 4 checks on the file alone for motions, sensors, states and scripts |
| `rehearse` | What happens when somebody plays with it? | 8 checks that open prototypes and Inlines, read the Scripts and play every control in a small event engine |
| `exact` | Is it a solid? | predicates that never round, holes, turned faces, handles, a skin through itself |
| `states` | Can any order of events do harm? | doors, quests, protocols, build plans. Shortest path to trouble, and goals that can be lost |
| `motion` | Is there any instant when it touches? | certificates between the frames, for arms and moving parts |
| `interval` | Does it hold for every value in a range? | tolerances, clearances, control laws |
| `solver` | Does the program solve its equations? | observed order, error bars from three meshes, conserved quantities |
| `measure` | Does the world agree? | comparison with data, and honest statistics for small samples |
| `relations` | What if nobody knows the answer? | how the answer must change when the question does, second programs, round trips |
| `mutate` | What can my checks see? | 11 kinds of planted fault and 7 kinds of harmless edit |
| `portfolio` | Which checks earn their place? | overlap, order by value, smallest set, faults that nobody found |
| `ledger` | Has this rule learned the case or the kind? | trials on unread faults and harmless work, kept in a file |
| `loop` | How do we mend it? | propose and check, minimal counterexamples, property tests |
| `gates` | What is a check worth? | long chains of steps, testing a judge, stopping early |
| `assurance` | Why should anybody believe it? | claim trees with their gaps, evidence inside X3D files |

## Write a check of your own

A check needs a question, a method, a blind spot, and two examples: one it must pass and one it must reject.

```python
from x3dsure import Check, Finding, Suite

def low_beams(scene):
    for s in scene.solids():
        if s.name.startswith("Beam") and s.low[1] < 2.0:
            yield Finding(f"{s.low[1]:.2f} m of headroom", s.name, way_out="raise it to 2.00", amount=float(s.low[1]))

headroom = Check("headroom", low_beams, "Can a tall person walk here?", "lowest corner of each beam",
                 "people with hats", good=lambda: hall(beam=2.4), bad=lambda: hall(beam=1.8))
Suite([headroom]).selftest()    # an empty list means that it can pass and can fail
```

[`examples/architecture.py`](examples/architecture.py) is a full version of this.

## Examples

Each runs alone in a few seconds, and is part of the test suite.

| File | Field | What it shows |
|---|---|---|
| `simulation.py` | simulation, physics | one wrong word costs an integrator a whole order. Galileo's data tells two laws apart |
| `cad_part.py` | CAD | a plate proved solid, and a wall that holds for every part in tolerance |
| `cae_beam.py` | CAE | verification, error bar and validation as three separate answers |
| `game_level.py` | games | two ways to lose a level for ever, and the mend |
| `robot_cell.py` | robotics | the film's door logic and robot arm, checked again by this library |
| `architecture.py` | architecture, BIM | your own house rules for doors and stairs |
| `construction.py` | construction | every order of work that a plan allows |
| `pipeline.py` | USD, Blender, converters | relations, round trips, and evidence that travels |
| `ai_agents.py` | AI agents | what a gate is worth, how to test a judge, how much to say when refusing |
| `new_rule.py` | the flywheel | one rule that learned the case and one that learned the kind |

## How good is it?

Measured on 26 December 2026. The scripts and raw results are in [`evaluation/`](evaluation/README.md).

| Test | Result |
|---|---|
| The film's room, broken in 132 fresh ways | 107 caught (81 %). 1 of 42 harmless edits stopped |
| The Loom's Fault Court, six sets I read while writing checks | 109 of 120 pairs, where x3d_mcp's rules alone catch 86 |
| **The Loom's Fault Court, two sets held back** | **18 of 36, where x3d_mcp's rules alone catch 13** |
| All eight sets, after learning from those two as well | 139 of 156, where x3d_mcp's rules alone catch 99 |
| 168 planted behaviour faults: the half used while writing the played checks | 51 of 81, where the version before them catches 11 |
| **The other half, held back and run once** | **46 of 87, where the version before them catches 7** |
| 1,335 X3D files from the repositories | the 13 checks that `effect` and `behave` had in version 0.1 speak about 18 files, and always as a doubt |

Believe the bold lines. The others are higher because I had seen the faults. The same author wrote the behaviour faults and then the checks for them, so that half was kept out of the tuning but was not unknown. On 14 clean scenes of that half the played checks spoke up about 3.

## Limits

- `x3d` reads the XML encoding. It does not expand prototypes, inlines and scripts, but `rehearse` does. Of a Switch it sees only the chosen child.
- Many checks use the box round a shape, so they lean towards silence.
- The new checks have caught almost nothing they were not written for: 2 of the 9 `effect` checks each made one catch on held-out faults, and `written` and `modes` in `behave` earned their place on the behaviour faults. `hinge` and `grid` caught nothing in any set and are gone. The rest are still "on trial".
- `rehearse` tries every control, then random sequences, for at most 8 seconds of computing. It does not see wrong constants, wrong signs or plausible but wrong logic, and it does not simulate physics, picking geometry or audio.
- `motion` uses ordinary floating point, so keep its margin well above a nanometre. `interval` trusts the C library's `sin`, `cos` and `sqrt` to four units in the last place.
- The numbers in `examples/architecture.py` are common design values, not a building code. `examples/robot_cell.py` is a study model, not a safety case.
- A fingerprint shows accidents, not forgery. Sign the file if you need that.
