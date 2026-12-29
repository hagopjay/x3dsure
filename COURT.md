# One court for every scene

```bash
pip install -e .[court]                     # rdflib, pyshacl, opencv, mini-racer
x3dsure judge scene.x3d                     # words and numbers
x3dsure judge scene.x3d --light light.npz   # and light
x3dsure judge scene.x3d --light light.npz --pictures X_ITE=shots/xite --passport out/
```

Exit code 0 is a pass, 1 a fail, 2 an unknown. A witness who is not installed counts as *unknown*, so for a pass you also need [x3d_mcp](https://github.com/hagopjay/x3d_mcp) on the machine. A C++ compiler (`g++`) is needed for light. The Lean judge is optional: `cd lean && lake build`, then point `X3D_COURT` at `.lake/build/bin/x3d-court`. A worked example is in [`examples/court`](examples/court/README.md).

## Three kinds of witness

| Witness | Asks | From |
|---|---|---|
| **Words** | Does the scene say what it is, who made it and under which licence? Do its stated mass and volume fit its shape? | `MetadataSet` nodes and the head, turned into linked data, SHACL shapes in `engine/court.shacl.ttl` |
| **Numbers** | Is it legal X3D? Do names lead somewhere, do events come to rest, is the skin closed, does it behave when played? | x3d_mcp, the checks of this library, certificates that Lean checks |
| **Light** | Does it look like the thing it claims to be? | photographs, turned into a cloud of Gaussians with an error bar on every pixel |

A scene that carries a `record` claims to show a real thing, and then light is needed. Without photographs its verdict is *unknown*, however good the rest is.

## The rule

We hold a value `r`. A witness reads `s` and may be off by `e`. We tolerate `d`.

- pass when `|r - s| <= d - e`
- fail when `|r - s| > d + e`
- unknown in between

`lean/Court` proves what this buys, in 18 theorems without a gap:

- `rule_pass`, `rule_fail`: wherever the truth lies inside the bar, a pass is true and a fail is true.
- `rule_unknown`: an unknown is honest. The same evidence fits a truth that would pass and one that would fail.
- `rule_narrow`: a better witness never overturns a verdict.
- `region_pass`, `region_fail`: the same for a whole region, when at most `k` of its bars are wrong.
- `bench_pass`: a pass means that something was asked and that every needed answer passed. A crash cannot hide in it.
- `copy_counts_once`: a second copy of a witness is not a second witness.
- `closed_sound`, `hole_sound`, `no_loop`, `cascade_bound`, `bound_sound`: what the certificates for skins, wires and names mean.

`rule.py` is the Python twin. If the compiled judge is on the machine (`X3D_COURT` or `x3d-court` on the PATH) it hears the same evidence, and any disagreement stops the run. Build it with `cd lean && lake build`.

**What is not proved:** that the photographs were taken as described, that the error bars cover (that is measured, below), and the code that reads files, draws pictures and prints.

## Light, and how far to trust it

A truth file is made from photographs with known cameras (`light/` holds the scripts).

1. Half of the photographs teach a cloud of 60,000 Gaussians. Its colours follow the turn of the table, because the lamps stood still while the object turned.
2. A sixth teach each Gaussian how wrong it tends to be. This is its *doubt*.
3. A sixth set one factor for each part, by conformal prediction with whole photographs as the unit: in 95 % of new photographs, 95 % of the cells of a part should lie inside their bar.
4. The last sixth teaches and sets nothing. It only measures whether that promise is kept. I read it once for each trained version of a cloud, and changed no setting because of it.

Pictures are compared in cells of 4 x 4 pixels. The scene may slide by 2 pixels before anything counts as wrong. A part fails when, after allowing for the bars that are expected to miss, more than a fifth of its cells are provably off by more than a quarter of full brightness. These numbers are `Tolerance`, and they are choices. I set them on the drill, where the right print passes from 0.25 on and the wrong collar fails up to 0.35, and then used them unchanged on the bottle.

Error bars for Gaussian splats from conformal prediction are not new: see [View-Structured Conformal Prediction](https://arxiv.org/html/2609.10307), [QuantileGS](https://arxiv.org/abs/2611.21253) and [Conformal Uncertainty Calibration for 3DGS](https://arxiv.org/abs/2612.15426). Khronos compares engines side by side in its [glTF Render Fidelity](https://github.khronos.org/glTF-Render-Fidelity) report. New here, as far as I know, is the use: a verdict on an X3D scene, laid at the door of a named node, by a judge whose rule is proved.

## What it found

Two objects of the YCB set were taken through the whole court. The set files 600 photographs and a separate 3D scan under one name and number.

| Scene | Words | Numbers | Light | Why |
|---|---|---|---|---|
| Power drill, as scanned | pass | pass | **fail** | the torque collar and both labels are provably off. The scan is of another edition: orange collar, black labels. Both badges stay unknown |
| Power drill, print taken from the photographs | pass | pass | unknown | 9 of 11 parts pass, nothing fails. Of each small label only 59 % and 66 % is provably right, and 80 % is needed, plus an allowance for bars that miss |
| Mustard bottle, as scanned | pass | pass | unknown | the back label shows another recipe, which an eye sees and these bars cannot prove at this tolerance |
| Mustard bottle, print taken from the photographs | pass | pass | unknown | the cap passes, the rest cannot be settled |

By eye I compared 14 objects of the set. Three of them, the cracker box included, show different editions in photographs and scan.

**Error bars.** Median bar on the drill 0.045 of full brightness, 1.6 times narrower than with one size for all. 95 of 100 test photographs of the drill and 97 of the bottle keep 95 % of their cells inside, where 95 were promised. For single parts of the drill 89 % to 100 % of the test photographs keep it. Some parts are seen in only 32 of them, so take those numbers as rough.

**Five engines**, 40 stands each. Their verdict is their own and does not count against the scene.
- X_ITE 16.9.3 in EXAMINE mode and x3d.wgpu level the horizon. A camera that looks down past the vertical is turned round. X_ITE keeps it with NavigationInfo type NONE.
- X3DOM 1.8.3 adds up light in linear colour by default and is up to 1.7 times as bright.
- x3d.threejs and x3d.babylonjs stay within 0.01, on average, of the yardstick.

**Sixteen planted faults** in the mended drill: 15 caught, 5 of them by light alone. The one that was not proved is a picture put through the display curve twice. None of 6 harmless edits changed the verdict. I chose the faults myself after writing the checks, so this is a map of who sees what, not a catch rate.

**1,012 scenes** of the project's public demos, words and numbers only: the numbers pass 563, fail 143 and stay unknown on 306. 911 name no licence.

## What it took to get the photographs right

The white label of the drill stands before a white wall, so its outline had a gap, the carved shape had a hole, and two letters stayed smeared however long the cloud was taught. `light/patch.py` finds such spots from the teaching photographs, asks at which depth each patch looks the same to all of them, and plants new Gaussians there. The sharper cloud then showed a fault in the mended scene: white was cut off at the brightest value a texture can hold (`light/remend.sh`). I fixed both before the runs above. The tolerance stayed as it was.

## Limits

- Only turntable photographs with known cameras have been tried, and only two objects in full.
- The bars are checked at the heights where the cameras stood. Between them the cloud is a guess, and the page says so.
- The built-in yardstick draws matt, textured triangles under directional lamps. For anything else it answers *unknown* and asks for an engine's pictures.
- Shiny things change with every view. Their bars grow wide, and the answer becomes *unknown*, not wrong.
- Light says *what differs*, not *who is right*. When a scan and photographs disagree, one of them shows another object.
