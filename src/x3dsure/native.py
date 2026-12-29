"""The two heavy loops, in C++: where a triangle lands, and how a cloud of soft points looks. Built once, on first use."""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np

from .core import CannotJudge

SOURCE = Path(__file__).with_name("engine") / "witness.cpp"
FLAGS = ["-O3", "-std=c++17", "-ffast-math", "-shared", "-fPIC"]


@lru_cache(maxsize=1)
def library() -> ctypes.CDLL:
    """Compile engine/witness.cpp into the user's cache, or reuse it. No compiler: CannotJudge, never a guess."""
    compiler = os.environ.get("CXX") or next((c for c in ("g++", "clang++", "c++") if shutil.which(c)), None)
    key = hashlib.sha256(SOURCE.read_bytes() + str((compiler, os.uname().machine if hasattr(os, "uname") else "")).encode()).hexdigest()[:16]
    home = Path(os.environ.get("X3DSURE_CACHE") or Path(tempfile.gettempdir()) / f"x3dsure-{os.getuid() if hasattr(os, 'getuid') else 'user'}")
    target = home / f"witness-{key}.so"
    if not target.exists():
        if compiler is None:
            raise CannotJudge("pictures need a C++ compiler (g++ or clang++), and none was found")
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        part = target.with_suffix(f".{os.getpid()}.part")
        for extra in (["-march=native", "-fopenmp"], ["-fopenmp"], []):
            done = subprocess.run([compiler, *FLAGS, *extra, str(SOURCE), "-o", str(part)], capture_output=True, text=True)
            if done.returncode == 0:
                break
        else:
            raise CannotJudge(f"the C++ part did not build: {done.stderr[-300:]}")
        part.replace(target)
    return ctypes.CDLL(str(target))


def _p(a):
    return None if a is None else a.ctypes.data_as(ctypes.c_void_p)


def _camera(K, W):
    return np.array([K[0][0], K[1][1], K[0][2], K[1][2]], float), np.r_[np.asarray(W)[:3, :3].ravel(), np.asarray(W)[:3, 3]].astype(float)


def raster(points, faces, K, W, width: int, height: int, solid: bool = True):
    """(triangle number or -1, depth, weights of corners 1 and 2) for every pixel. Camera looks along +z, y down."""
    points, faces = np.ascontiguousarray(points, float), np.ascontiguousarray(faces, np.int32)
    face, depth, weight = np.empty((height, width), np.int32), np.empty((height, width), np.float32), np.zeros((height, width, 2), np.float32)
    k, w = _camera(K, W)
    library().raster(len(points), _p(points), len(faces), _p(faces), _p(k), _p(w), int(width), int(height), int(solid), _p(face), _p(depth), _p(weight))
    return face, depth, weight


def splat(cloud: dict, K, W, width: int, height: int, colour=None, turn: float = 0.0):
    """(premultiplied colour, coverage) of a cloud of Gaussians. ``colour``: one grey value per point instead of its own colours.
    ``turn``: how far the turntable stands turned, because the lamps do not turn with it."""
    names = ("p", "s", "q", "o", "h")
    p, s, q, o, h = (np.ascontiguousarray(cloud[k], np.float32) for k in names)
    if colour is not None:
        h = np.zeros((len(p), 27), np.float32)
        h[:, 0] = (np.asarray(colour) - 0.5) / 0.28209479
    rgb, cover = np.zeros((height, width, 3), np.float32), np.zeros((height, width), np.float32)
    k, w = _camera(K, W)
    library().turn(ctypes.c_double(turn))
    library().splat(len(p), _p(p), _p(s), _p(q), _p(o), _p(h), _p(k), _p(w), int(width), int(height), _p(rgb), _p(cover), 0, None, None, None, *[None] * 9)
    return rgb, cover
