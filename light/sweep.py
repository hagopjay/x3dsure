"""From which tolerance on does each part pass, and up to which does it fail? python sweep.py OBJ OUT.json"""
import sys,json,numpy as np; from x3dsure.scene import Scene; from x3dsure.look import Look; from x3dsure.light import *; from x3dsure.rule import *
O=sys.argv[1]; T=Truth(f'twin/{O}/light.npz'); D=[.05,.08,.1,.12,.15,.18,.2,.22,.25,.3,.35,.4,.5,.6]; out={}
for kind in ('scanned','mended'):
    L=Look(Scene.load(f'twin/{O}/{kind}/scene.x3d')); P={};M={}
    for v in T.views: P[v.name],M[v.name],names=L.draw(v)
    h=hear(T,P,M,names); out[kind]={}
    for n in h.nodes.values():
        R=np.array(n.readings); r=[]
        for d in D: f,p=rules(R[:,0],R[:,1],R[:,2],round(d*UNIT)); r.append(region(f,p,n.total,n.k,round(.2e6)).value[0])
        out[kind][n.name]=dict(cells=n.total,gap=round(n.gap,4),bar=round(float(np.median(R[:,2]))/UNIT,4),verdicts=''.join(r),ours=n.ours.round(3).tolist(),light=n.light.round(3).tolist()); print(kind,n.name,out[kind][n.name])
json.dump(dict(tolerances=D,parts=out),open(sys.argv[2],'w'))
