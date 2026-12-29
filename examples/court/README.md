# The drill

From a clean Python 3 environment, with `g++` on the machine:

```bash
pip install ".[court]" "git+https://github.com/hagopjay/x3d_mcp"
```

```bash
x3dsure judge examples/court/drill/scanned/scene.x3d --light examples/court/drill/light.npz   # exit code 1
x3dsure judge examples/court/drill/mended/scene.x3d  --light examples/court/drill/light.npz   # exit code 2
```

The first is a fail (words and numbers pass, light fails), the second an unknown (both small labels). Without x3d_mcp the numbers come out unknown too.

`light.npz` is the splat of the photographs with its error bars and the 40 stands. `faults.json` is the run with 16 planted faults and 6 harmless edits.

Photographs and scan: [YCB Object and Model Set](https://registry.opendata.aws/ycb-benchmarks), CC BY 4.0. Changed: cropped, turned into a splat, cut into named parts, print of the mended one taken from the photographs.
