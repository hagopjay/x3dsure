"""Plane-stress Q4 elasticity, vectorised. The bracket, its manufactured-solution test, and planted bugs."""

import numpy as np, functools
import scipy.sparse as sp, scipy.sparse.linalg as sla

E, NU, TH, LOAD = 200e9, 0.3, 0.02, 20000.0
G1 = 1 / np.sqrt(3)


def grid(nx, ny, shape="bracket"):
    s, t = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1), indexing="ij")
    if shape == "bracket":
        X = 0.6 * s
        h = 0.2 - 0.14 * s
        Y = -h * (1 - t)
    else:
        X = s + 0.08 * np.sin(np.pi * s) * np.sin(np.pi * t)
        Y = t + 0.06 * np.sin(np.pi * s) * np.sin(np.pi * t)
    P = np.stack([X, Y], -1).reshape(-1, 2)
    id = np.arange((nx + 1) * (ny + 1)).reshape(nx + 1, ny + 1)
    Q = np.stack([id[:-1, :-1], id[1:, :-1], id[1:, 1:], id[:-1, 1:]], -1).reshape(-1, 4)
    return P, Q, id


def shp(a, b):
    N = 0.25 * np.array([(1 - a) * (1 - b), (1 + a) * (1 - b), (1 + a) * (1 + b), (1 - a) * (1 + b)])
    d = 0.25 * np.array([[-(1 - b), (1 - b), (1 + b), -(1 + b)], [-(1 - a), -(1 + a), (1 + a), (1 - a)]])
    return N, d


def assemble(P, Q, E=E, nu=NU, th=TH, body=None, bug=None):
    D = (
        E
        / (1 - nu**2)
        * np.array([[1, nu, 0], [nu, 1, 0], [0, 0, (1 - nu) / 2 * (1.04 if bug == "shear" else 1)]])
    )
    ne = len(Q)
    K = np.zeros((ne, 8, 8))
    f = np.zeros(2 * len(P))
    xe = P[Q]
    for a in (-G1, G1):
        for b in (-G1, G1):
            N, d = shp(a, b)
            J = np.einsum("ik,ekj->eij", d, xe)
            det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
            inv = (
                np.stack(
                    [np.stack([J[:, 1, 1], -J[:, 0, 1]], -1), np.stack([-J[:, 1, 0], J[:, 0, 0]], -1)], 1
                )
                / det[:, None, None]
            )
            g = np.einsum("eij,jk->eik", inv, d)
            B = np.zeros((ne, 3, 8))
            B[:, 0, 0::2] = g[:, 0]
            B[:, 1, 1::2] = g[:, 1]
            B[:, 2, 0::2] = g[:, 1]
            B[:, 2, 1::2] = g[:, 0]
            K += np.einsum("eki,kl,elj,e->eij", B, D, B, det * th)
            if body is not None:
                x = np.einsum("k,ekj->ej", N if bug != "sample" else np.array([1.0, 0, 0, 0]), xe)
                fb = body(x)
                for c in range(2):
                    np.add.at(f, 2 * Q + c, (det * th * fb[:, c])[:, None] * N)
    dof = np.stack([2 * Q, 2 * Q + 1], -1).reshape(ne, 8)
    I = np.repeat(dof, 8, 1).ravel()
    Jx = np.tile(dof, (1, 8)).ravel()
    return sp.csr_matrix((K.ravel(), (I, Jx)), shape=(2 * len(P),) * 2), f


def solve(K, f, fix, val):
    n = len(f)
    free = np.setdiff1d(np.arange(n), fix)
    u = np.zeros(n)
    u[fix] = val
    u[free] = sla.spsolve(K[free][:, free].tocsc(), f[free] - K[free][:, fix] @ u[fix])
    return u


def bracket(n, bug=None):
    P, Q, id = grid(3 * n, n)
    K, f = assemble(P, Q, bug=bug)
    # load spread along the top edge from x=.14 to .6 (the crate's foot), as a line load
    top = id[:, -1]
    x = P[top, 0]
    w = LOAD / 0.46
    for i in range(len(top) - 1):
        a, b = max(x[i], 0.14), min(x[i + 1], 0.6)
        if b <= a:
            continue
        h = x[i + 1] - x[i]
        if bug == "load":
            f[2 * top[i] + 1] -= w * (b - a)
            continue
        for g in (-G1, G1):
            s = (a + b) / 2 + g * (b - a) / 2
            r = (s - x[i]) / h
            f[2 * top[i] + 1] -= w * (b - a) / 2 * (1 - r)
            f[2 * top[i + 1] + 1] -= w * (b - a) / 2 * r
    fix = np.concatenate([2 * id[0], 2 * id[0] + 1])
    u = solve(K, f, fix, 0.0).reshape(-1, 2)
    return P, Q, id, u, -u[id[-1, -1], 1]


def vm(P, Q, u):
    N, d = shp(0, 0)
    xe = P[Q]
    J = np.einsum("ik,ekj->eij", d, xe)
    inv = np.linalg.inv(J)
    g = np.einsum("eij,jk->eik", inv, d)
    ue = u[Q]
    H = np.einsum("eik,ekj->eij", g, ue)
    ex, ey, gx = H[:, 0, 0], H[:, 1, 1], H[:, 1, 0] + H[:, 0, 1]
    c = E / (1 - NU**2)
    sx, sy, s = c * (ex + NU * ey), c * (ey + NU * ex), c * (1 - NU) / 2 * gx
    return np.sqrt(sx**2 - sx * sy + sy**2 + 3 * s**2)


@functools.lru_cache
def reference():
    w = [bracket(n)[4] for n in (16, 32, 64)]
    p = np.log2((w[1] - w[0]) / (w[2] - w[1]))
    return w[2] + (w[2] - w[1]) / (2**p - 1)


# manufactured solution: u = sin(2x)cos(y), v = cos(x)sin(2y) scaled; body force derived with E=1
def mms(n, bug=None):
    nu = NU
    c = 1 / (1 - nu**2)
    G = c * (1 - nu) / 2
    U = lambda x: np.stack([np.sin(2 * x[:, 0]) * np.cos(x[:, 1]), np.cos(x[:, 0]) * np.sin(2 * x[:, 1])], -1)

    def body(x):
        X, Y = x[:, 0], x[:, 1]
        s, cc = np.sin, np.cos
        uxx = -4 * s(2 * X) * cc(Y)
        uyy = -s(2 * X) * cc(Y)
        uxy = -2 * cc(2 * X) * s(Y)
        vxx = -cc(X) * s(2 * Y)
        vyy = -4 * cc(X) * s(2 * Y)
        vxy = -2 * s(X) * cc(2 * Y)
        return -np.stack([c * (uxx + nu * vxy) + G * (uyy + vxy), c * (vyy + nu * uxy) + G * (vxx + uxy)], -1)

    P, Q, id = grid(n, n, "mms")
    K, f = assemble(P, Q, 1.0, nu, 1.0, body, bug)
    b = np.unique(np.concatenate([id[0], id[-1], id[:, 0], id[:, -1]]))
    fix = np.concatenate([2 * b, 2 * b + 1])
    ex = U(P)
    u = solve(K, f, fix, ex.T[:, b].ravel()).reshape(-1, 2)
    # L2 error by quadrature
    e = 0
    xe = P[Q]
    for a in (-G1, G1):
        for g in (-G1, G1):
            N, d = shp(a, g)
            J = np.einsum("ik,ekj->eij", d, xe)
            det = J[:, 0, 0] * J[:, 1, 1] - J[:, 0, 1] * J[:, 1, 0]
            e += (
                ((np.einsum("k,ekj->ej", N, u[Q]) - U(np.einsum("k,ekj->ej", N, xe))) ** 2).sum(1) * det
            ).sum()
    return np.sqrt(e), P, Q, u - ex, id, u


if __name__ == "__main__":
    for bug in (None, "sample", "shear"):
        e = [mms(n, bug)[0] for n in (4, 8, 16, 32, 64, 128)]
        print(bug, ["%.3e" % x for x in e], "order", np.round(np.log2(np.array(e[:-1]) / e[1:]), 2))
    for bug in (None, "load", "shear"):
        print(bug, [round(bracket(n, bug)[4] * 1e3, 4) for n in (2, 4, 8, 16, 32, 64)])
    print("ref", reference() * 1e3)
