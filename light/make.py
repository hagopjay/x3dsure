"""Build one object's twin folder. python make.py OBJ STEP W.npy|-  -> twin/<obj>/scanned"""
import sys,json; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from twin import *; from scipy.spatial.transform import Rotation as R
O,step,wf=sys.argv[1:4]; D=np.load(f'out/{O}_{step}.npz'); W0=D['W']; W=W0 if wf=='-' else np.load(wf); T=np.load(f'out/{O}_place.npy'); cam,ang=D['cam'],D['ang']; at=lambda c,a:[i for i in range(len(ang)) if cam[i]==c and ang[i]==a][0]
S=Scan(f'ycb/x/{O}/google_16k/textured.obj',f'ycb/x/{O}/google_16k/texture_map.png',T); L=json.load(open(f'out/{O}_lights_display.json')); room=W0[at('N5',0)][:3,:3]; L['dirs_up']=[[d[0],d[2],-d[1]] for d in np.array(L['dirs'])@room]
U=np.array([[1,0,0],[0,0,1],[0,-1,0.]]); mid=(S.W.max(0)+S.W.min(0))/2; rad=np.linalg.norm(S.W-[0,0,mid[2]],axis=1).max(); mid=np.array([0,0,mid[2]]); views=[]
for c in ('N1','N2','N3','N4','N5'):
    e=np.linalg.inv(W[at(c,0)])[:3,3]; up=(0,0,1) if c!='N5' else np.cross([1,0,0],mid-e) ; w=look_at(e,mid,up); r=(np.diag([1,-1,-1.])@w[:3,:3]@U.T).T; q=R.from_matrix(r).as_rotvec(); th=np.linalg.norm(q); views.append((c.replace('N','Photo'),U@e,np.r_[q/th,th],2*np.arcsin(min(.99,rad*1.04/np.linalg.norm(e-mid)))))
part,ext,vol=build(O,S,L,f'twin/{O}/scanned',None,views); print(O,{k:int((part==k).sum()) for k in sorted(set(part))},'size',ext.round(4),'volume',round(vol*1e6),'cm3'); json.dump([dict(name=n,pos=p.tolist(),ori=o.tolist(),fov=f) for n,p,o,f in views],open(f'twin/{O}/views.json','w'))
