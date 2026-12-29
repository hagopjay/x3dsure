"""One file per shot, so a corrected shot is the only one encoded again. python encode.py name..."""

import sys, subprocess, film, os

for n in sys.argv[1:]:
    s = next(s for s in film.SHOTS if s["n"] == n)
    a, b = s["t0"] * 24, (s["t0"] + s["d"]) * 24
    f = f"out/parts/{n}.mp4"
    subprocess.run([sys.executable, "film.py", "part", str(a), str(b), f + ".tmp.mp4"], check=True)
    os.replace(f + ".tmp.mp4", f)
    print("SHOT", n, flush=True)
