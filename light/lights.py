"""What lamps stood in the booth? Non-negative least squares over directions fixed in the room, on texture * (ambient + sum of lamps), robust to places where the print differs.
python lights.py OBJ STEP W.npy|- """
import sys,json; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from ray import *; from scipy.optimize import nnls
O,step,wf=sys.argv[1:4]; D=np.load(f'out/{O}_{step}.npz'); W=D['W'] if wf=='-' else np.load(wf); T=np.load(f'out/{O}_place.npy'); S=Scan(f'ycb/x/{O}/google_16k/textured.obj',f'ycb/x/{O}/google_16k/texture_map.png',T); ang=D['ang']; I=np.where(ang%6==0)[0]; I=I[::max(1,len(I)//60)]
lin=lambda x: np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4); srgb=lambda x: np.where(x<=.0031308,x*12.92,1.055*np.clip(x,0,None)**(1/2.4)-.055)
q=8; tex,nor,pho,cam=[],[],[],[]
for i in I:
    K=D['K'][i].copy(); K[:2]/=q; K[0,2]-=.5-.5/q; K[1,2]-=.5-.5/q; H,c,n,f,z,uv=S.shoot(K,W[i],640//q,640//q); im=cv2.resize(D['img'][i],None,fx=1/q,fy=1/q,interpolation=cv2.INTER_AREA)/255.; m=cv2.erode((cv2.resize(D['mask'][i].astype(np.float32),None,fx=1/q,fy=1/q,interpolation=cv2.INTER_AREA)>.99).astype(np.uint8),np.ones((3,3)))>0; k=H&m
    # the turntable turns under fixed lamps: room frame = camera 5's frame, the same for every orientation
    room=D['W'][[j for j in range(len(ang)) if ang[j]==ang[i] and D['cam'][j]=='N5'][0]][:3,:3]; tex.append(c[k]); nor.append(n[k]@room.T); pho.append(im[k]); cam.append(np.full(k.sum(),i))
tex,nor,pho=map(np.concatenate,(tex,nor,pho)); print(O,'samples',len(tex)); r=np.random.default_rng(0).permutation(len(tex))[:20000]; tex,nor,pho=tex[r],nor[r],pho[r]
g=np.arange(162)+.5; ph=np.arccos(1-2*g/162); th=np.pi*(1+5**.5)*g; L=np.stack([np.cos(th)*np.sin(ph),np.sin(th)*np.sin(ph),np.cos(ph)],1); N=np.clip(nor@L.T,0,None)
def solve(dirs,space,rounds=10,mat=True,ridge=.02):
    """photo = M texture x (ambient + white lamps): one colour matrix between the two instruments, lamps that are white, both found together"""
    f=lin if space=='linear' else (lambda x:x); a,b=f(tex),f(pho); B=np.c_[np.zeros(len(a)),np.clip(nor@dirs.T,0,None)]; M=np.eye(3,4); a=np.c_[a,np.ones(len(a))]; x=np.zeros(B.shape[1]); x[1:]=1/6; w=np.ones(len(a))
    for _ in range(rounds):
        c=a@M.T; Z=np.concatenate([B*(c[:,k]*w)[:,None] for k in range(3)]); y=np.concatenate([b[:,k]*w for k in range(3)]); G=Z.T@Z+1e-6*np.eye(Z.shape[1])*len(Z); C_=np.linalg.cholesky(G); x,_=nnls(C_.T,np.linalg.solve(C_,Z.T@y))
        s=B@x; A=a*(s*w)[:,None]
        n=len(a); t=np.linalg.norm(b)/np.linalg.norm(a[:,:3]*s[:,None])
        if mat: M=np.linalg.solve(A.T@A+ridge*n*np.eye(4)*[1,1,1,0.01],A.T@(b*w[:,None])+ridge*n*np.eye(4,3)*t).T
        else:
            M=np.zeros((3,4))
            for k in range(3): z=np.linalg.lstsq(A[:,[k,3]],b[:,k]*w,rcond=None)[0]; M[k,k],M[k,3]=z
        g=np.trace(M[:,:3])/3; M/=g; x=x*g; p=(a@M.T)*(B@x)[:,None]; e=(srgb(p) if space=='linear' else p); e=np.abs(np.clip(e,0,1)-pho).max(1); w=1/np.sqrt(np.maximum(e,.01))
    return x,M,e
for sp in ('linear','display'):
    x,M,e=solve(L,sp); _,_,e1=solve(L,sp,mat=False); print(sp,'all lamps, colour matrix: median',np.median(e).round(4),'75%',np.quantile(e,.75).round(4),'| channel gain and offset only',np.median(e1).round(4),'ambient',x[0].round(3),'lamps used',(x[1:]>1e-3).sum()); print(M.round(3)); print('gain and offset only'); print(solve(L,sp,mat=False)[1].round(3))
    p=x[1:]; use=np.where(p>1e-3)[0]; C=L[use]; w=p[use]; c=C[np.argsort(-w)[:1]]
    while len(c)<8: c=np.r_[c,C[np.argmax(w*np.min(1-C@c.T,1))][None]]
    for _ in range(30): j=np.argmax(C@c.T,1); c=np.stack([ (C[j==k]*w[j==k,None]).sum(0) if (j==k).any() else c[k] for k in range(len(c))]); c/=np.linalg.norm(c,axis=1,keepdims=True)
    best=np.inf; rng=np.random.default_rng(0)                                     # then let the lamps walk to where they serve best
    x,M,e=solve(c,sp); best=np.minimum(e,.2).mean()
    for t in range(60 if sp=='display' else 0):
        d=c+rng.normal(0,.25*(1-t/70),c.shape)*(rng.random(len(c))<.4)[:,None]; d/=np.linalg.norm(d,axis=1,keepdims=True); y=solve(d,sp,rounds=5); v=np.minimum(y[2],.2).mean()
        if v<best: best,c=v,d
    x,M,e=solve(c,sp); print(sp,'few lamps: median',np.median(e).round(4),'75%',np.quantile(e,.75).round(4),'90%',np.quantile(e,.9).round(4)); print(np.c_[c,x[1:]].round(3),x[0].round(3)); json.dump(dict(space=sp,ambient=x[0],dirs=c.tolist(),power=x[1:].tolist(),matrix=M.tolist()),open(f'out/{O}_lights_{sp}.json','w'))
