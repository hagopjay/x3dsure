# How a truth file is made

These are the scripts behind the two worked examples, kept as I ran them. They are research code: they expect one working folder, named in `COURT`, with the photographs under `ycb/`. The library itself needs none of them, only the `light.npz` they produce.

The data is the [YCB Object and Model Set](https://registry.opendata.aws/ycb-benchmarks) (CC BY 4.0): for each object 600 photographs by five calibrated cameras round a turntable, and a separate scan.

| Step | Script | What it does |
|---|---|---|
| 1 | `prep.py OBJ 3`, `remask.py OBJ 3` | undistort, crop, and make the 600 outlines agree |
| 2 | `train.py DATA OUT 3000 80000 [WARM]` | 300 photographs teach the cloud. The engine is `splat.cpp`, on the processor alone |
| 3 | `refine.py DATA IN OUT 1500`, `patch.py DATA IN OUT 1000`, `polish.py DATA IN OUT 2400` | where the cloud is still wrong on its own teaching photographs: finer Gaussians, then a new surface at the depth that the photographs agree on, then more teaching |
| 4 | `place.py`, `lights.py` | stand the scan in the photographs' frame, by outlines only, and find the lamps |
| 5 | `make.py`, `bake.py`, `remend.sh` | write the X3D twins: as scanned, and with the print of the photographs |
| 6 | `doubt.py`, `truth.py` | teach the error bars, set them, test them once, and pack `light.npz` |
| 7 | `stage.py`, `engines/shots.mjs`, `wgpu.sh` | let any engine photograph the scene from the 40 stands |
| 8 | `faults.py`, `sweep.py`, `portfolio.py` | plant faults, vary the tolerance, judge a whole folder |

`all.sh` runs steps 4 to 6. `g++ -O3 -march=native -ffast-math -fopenmp -shared -fPIC splat.cpp -o libsplat.so` builds the engine of step 2.

Which photograph does what is fixed in `splits.py` before anything is fitted: 300 teach, 100 teach the doubt, 100 set the factor, 100 test.
