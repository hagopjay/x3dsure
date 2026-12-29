"""The state graph of the controller, laid out in space."""

import json, os, numpy as np


def graph(v):
    f = f"out/graph-{v}.json"
    if not os.path.exists(f):
        import witness as w, room, itertools, networkx as nx

        R = w.compile_rules(room.RULES[v])
        wire = {k: True for k in w.PHYS}
        par, e, bad, dep = w.check(R, wire)
        E = set()
        for s in par:
            for ev in w.moments(s[0], s[1]):
                for o in itertools.permutations(ev):
                    t = s[2:]
                    for x in o:
                        t = w.fire(R, t, x)
                    E.add(
                        (
                            s,
                            (
                                1 if "open" in ev else 0 if "close" in ev else s[0],
                                s[1] + ("enter" in ev) - ("leave" in ev),
                            )
                            + t,
                        )
                    )
        G = nx.Graph()
        G.add_nodes_from(par)
        G.add_edges_from(a for a in E if a[0] != a[1])
        p = nx.spring_layout(G, dim=3, seed=4, k=1.1, iterations=400)
        m = max(np.linalg.norm(x) for x in p.values())
        json.dump(
            dict(
                N=list(par),
                E=list(E),
                p=[(p[n] / m * 1.15).tolist() for n in par],
                d=[dep[n] for n in par],
                bad=bad,
                tr=[[list(o), n] for o, n in (w.trace(par, bad) if bad else [])],
            ),
            open(f, "w"),
        )
    J = json.load(open(f))
    N = [tuple(n) for n in J["N"]]
    return (
        N,
        [(tuple(a), tuple(b)) for a, b in J["E"]],
        dict(zip(N, J["p"])),
        dict(zip(N, J["d"])),
        tuple(J["bad"]) if J["bad"] else None,
        [(o, tuple(n)) for o, n in J["tr"]],
    )
