import plates as P, scene as S

O, M = P.begin()
S.studio()
S.quality(1600, 900, 40)
S.cam((1.6, 1.75, 5.9), (1.32, 0.86, 3.5), 34)
M.arm(4.6)
M.roll(0)
b = O["Ball"]
b.hide_render = True
for o in b.children_recursive:
    o.hide_render = True
for n, o in O["all"]:
    if n == "Ball":
        o.hide_render = True
print("ALL", [n for n, _ in O["all"]][:60])
S.shot("out/pl/incline.png")
print("DONE")
