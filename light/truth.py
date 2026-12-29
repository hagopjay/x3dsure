"""Pack a truth: cloud, doubt, factors for each part, and the 40 stands (5 cameras x 8 turns) where scenes are judged.
python truth.py OBJ STEP PREFIX"""
import sys,json; sys.path[:0]=[__import__('os').path.dirname(__import__('os').path.abspath(__file__))]; from doubt import *; from twin import *; from x3dsure import native
O,step,P_=sys.argv[1:4]; D=dict(np.load(f'out/{O}_{step}.npz')); Z=np.load(P_+'_light.npz'); S=Splats.load(P_+'.npz'); W=Z['W']; t=Z['t']; T=np.load(f'out/{O}_place.npy'); sp=splits(D['ang']); cam,ang=D['cam'],D['ang']; at=lambda c,a:[i for i in range(len(ang)) if cam[i]==c and ang[i]==a][0]
U=np.array([[1,0,0],[0,0,1],[0,-1,0.]]); scan=Scan(f'ycb/x/{O}/google_16k/textured.obj',f'ycb/x/{O}/google_16k/texture_map.png',T); part=SPEC[O]['parts'](scan.W[scan.F].mean(1)); names=sorted(set(part)); pid=np.array([names.index(p) for p in part])
V={k:gather(S,D,W,sp[k]) for k in ('calibrate','test')}
def split_nodes(x): f,_,_=native.raster(scan.W,scan.F,x[0],x[1],x[2],x[3]); n=np.where(f>=0,pid[np.maximum(f,0)],-1); g=n[CELL//2::CELL,CELL//2::CELL][:x[4].shape[0],:x[4].shape[1]]; w=cells((n==np.repeat(np.repeat(g,CELL,0),CELL,1)[:n.shape[0],:n.shape[1]])[...,None].astype(f4))[...,0]==1; return np.where(w&x[5],g,-1)
def per_part(V):
    out={n:[] for n in names}
    for x in V:
        r=x[4]/sigma(S,t,x); g=split_nodes(x)
        for i,n in enumerate(names):
            k=g==i
            if k.sum()>=10: out[n].append(r[k])
    return out
q,_=conform(S,t,V['calibrate']); A=per_part(V['calibrate']); B=per_part(V['test']); F_={}; print('one factor for all',round(q,3)); rep={}
for n in names:
    s=np.sort([np.quantile(r,1-BETA) for r in A[n]]); m=len(s); k=int(np.ceil((m+1)*(1-ALPHA))); f=float(s[k-1]) if k<=m else float('inf'); f=min(f,99.); F_[n]=round(f,4); c=np.array([(r<=f).mean() for r in B[n]]); rep[n]=dict(factor=F_[n],calibrated_on=m,tested_on=len(c),views_kept=round(float((c>=1-BETA).mean()),3),cells_inside=round(float(np.concatenate([r<=f for r in B[n]]).mean()),4)) if len(c) else dict(factor=F_[n]); print(n,rep[n])
mid=(scan.W.max(0)+scan.W.min(0))/2; rad=np.linalg.norm(scan.W-[0,0,mid[2]],axis=1).max(); mid=np.array([0,0,mid[2]]); views=[]
need=lambda c: 2*D['K'][at(c,0)][0,0]*np.tan(np.arcsin(rad*1.03/np.linalg.norm(np.linalg.inv(W[at(c,0)])[:3,3]-mid))); size=int(np.ceil(max(need(c) for c in ('N1','N2','N3','N4','N5'))/8)*8)
for c in ('N1','N2','N3','N4','N5'):
    e0=np.linalg.inv(W[at(c,0)])[:3,3]; f=D['K'][at(c,0)][0,0]; w0=look_at(e0,mid,(0,0,1) if c!='N5' else np.cross([1,0,0],mid-e0)); K=np.array([[f,0,(size-1)/2],[0,f,(size-1)/2],[0,0,1]])
    for a in range(0,360,45):
        a3=a if a%3==0 else a; X=np.linalg.inv(D['W'][at('N5',0)])@D['W'][at('N5',a3)]; th=np.arctan2(X[1,0],X[0,0]); wa=w0@np.block([[np.array([[np.cos(th),-np.sin(th),0],[np.sin(th),np.cos(th),0],[0,0,1]]),np.zeros((3,1))],[np.zeros((1,3)),np.ones((1,1))]]); pose=w0.copy(); pose[:3,:3]=w0[:3,:3]@U.T
        views.append(dict(name=f'Photo{c[1]}-{a:03d}',K=K.tolist(),W=wa.tolist(),pose=pose.tolist(),turn=float(th),size=size))
print('stands',len(views),'sizes',sorted({v['size'] for v in views}),'turn of 45 deg',round(np.degrees(views[1]['turn']),3))
def edge(I):
    r=[]; th=turns(D)
    for i in I:
        K,Wi,w,h,T_,m=view(D,W,i); S.turn=th[i]; _,A,_,_=S.draw(K,Wi,w,h); a,b=cells(A[...,None])[...,0],cells(m[...,None])[...,0]; k=((a>.02)&(a<.98))|((b>0)&(b<1)); lo=np.stack([cells(np.roll(np.roll(m,dy,0),dx,1)[...,None])[...,0] for dx in (-2,0,2) for dy in (-2,0,2)]); r.append(np.quantile(np.abs(np.clip(a,lo.min(0),lo.max(0))-a)[k],.9))
    return np.sort(r)
r=edge(sp['calibrate']); EDGE=float(r[min(len(r),int(np.ceil((len(r)+1)*.95)))-1]); rt=edge(sp['test']); print('edge bar, of a cell',round(EDGE,3),'kept on test views',(rt<=EDGE).mean())
bars=json.load(open(P_+'_bars.json')); about=dict(object=O,licence='CC BY 4.0',source='YCB Object and Model Set, photographs of the five-camera turntable rig',photographs=dict(taught=len(sp['fit']),doubt=len(sp['doubt']),calibrated=len(sp['calibrate']),tested=len(sp['test'])),floor=FLOOR,cell=CELL,factor=q,miss=BETA,edge=round(EDGE,4),factors=F_,parts=rep,bars=bars,views=views)
import os; os.makedirs(f'twin/{O}',exist_ok=True); z={k:getattr(S,k) for k in 'psqoh'}; keep=1/(1+np.exp(-z['o']))>.01
np.savez_compressed(f'twin/{O}/light.npz',p=z['p'],s=z['s'].astype(np.float16),q=(z['q']/np.linalg.norm(z['q'],axis=1,keepdims=True)).astype(np.float16),o=z['o'].astype(np.float16),h=z['h'].astype(np.float16),t=t.astype(np.float16),about=json.dumps(about)); print(os.path.getsize(f'twin/{O}/light.npz')/1e6,'MB')
