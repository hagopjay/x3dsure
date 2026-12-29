"""Photographs -> splat. python train.py DATA.npz OUT [iters] [maxn]. Fits on the views marked 'fit' only. Cameras get one small correction each, learned from the pictures."""
import sys,time; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *; import cv2
from scipy.spatial.transform import Rotation as R
def ssim_grad(a,b,C1=.01**2,C2=.03**2):
    g=lambda x: cv2.GaussianBlur(x,(11,11),1.5,borderType=cv2.BORDER_CONSTANT); ma,mb=g(a),g(b); va,vb,c=g(a*a)-ma*ma,g(b*b)-mb*mb,g(a*b)-ma*mb
    A1,A2,B1,B2=2*ma*mb+C1,2*c+C2,ma*ma+mb*mb+C1,va+vb+C2; S=A1*A2/(B1*B2)
    dva=-S/B2; dc=2*A1/(B1*B2); dma=2*mb*A2/(B1*B2)-2*ma*S/B1-2*ma*dva-mb*dc                        # total derivative through the local means
    return S,g(dma)+2*a*g(dva)+b*g(dc)
def hull(D,I,n=230,seed=0,thr=.97):
    """Space carving: the points that every outline agrees on."""
    W,K,M=D['W'],D['K'],D['mask']; C=np.array([np.linalg.inv(w)[:3,3] for w in W]); 
    A=np.zeros((3,3));b=np.zeros(3)
    for i in I:                                                                                 # where the crop centres' rays meet
        ys,xs=np.where(M[i]); d=np.linalg.inv(K[i])@[xs.mean(),ys.mean(),1]; d=W[i][:3,:3].T@d; d/=np.linalg.norm(d); Q=np.eye(3)-np.outer(d,d); A+=Q; b+=Q@C[i]
    c=np.linalg.solve(A,b); r=.16; g=np.linspace(-r,r,n); X=np.stack(np.meshgrid(g,g,g,indexing='ij'),-1).reshape(-1,3)+c; k=np.zeros(len(X),int)
    for i in I:
        Y=X@W[i][:3,:3].T+W[i][:3,3]; u=np.round(Y[:,0]/Y[:,2]*K[i][0,0]+K[i][0,2]).astype(int); v=np.round(Y[:,1]/Y[:,2]*K[i][1,1]+K[i][1,2]).astype(int); ok=(u>=0)&(v>=0)&(u<M.shape[2])&(v<M.shape[1]); t=np.zeros(len(X),bool); t[ok]=M[i][v[ok],u[ok]]>0; k+=t
    V=(k>=thr*len(I)).reshape(n,n,n); import scipy.ndimage as nd; E=(V&~nd.binary_erosion(V)).ravel(); f=nd.gaussian_filter(V.astype(np.float32),2.); N=-np.stack(np.gradient(f),-1).reshape(-1,3)[E]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-9
    X=X[E]; col=np.zeros((len(X),3)); ww=np.full(len(X),1e-9)                                     # first colours: the views that face each point
    for i in I:
        v=C[i]-X; v/=np.linalg.norm(v,axis=1,keepdims=True); a=np.clip((v*N).sum(1),0,1)**6; Y=X@W[i][:3,:3].T+W[i][:3,3]; u=np.clip(np.round(Y[:,0]/Y[:,2]*K[i][0,0]+K[i][0,2]).astype(int),0,M.shape[2]-1); z=np.clip(np.round(Y[:,1]/Y[:,2]*K[i][1,1]+K[i][1,2]).astype(int),0,M.shape[1]-1); a=a*(M[i][z,u]>0); col+=a[:,None]*D['img'][i][z,u]/255.; ww+=a
    return X,2*r/(n-1),c,col/ww[:,None]
def quat_id(n): q=np.zeros((n,4),f4); q[:,0]=1; return q
def train(D,fit,iters=4000,maxn=60000,pose=True,groups=None,log=print,seed=0,lam=.2,pts=None,init=None,corr0=None):
    rng=np.random.default_rng(seed); th=turns(D); img,mask,K,W0=D['img'],D['mask'],D['K'],D['W'].copy(); h,w=mask.shape[1:]; groups=groups if groups is not None else np.unique(D['cam'],return_inverse=True)[1]
    X,vox,c,col=hull(D,fit[::max(1,len(fit)//80)]) if pts is None else pts; print('hull',len(X)); sel=rng.permutation(len(X))[:int(maxn*.6)]; X,col=X[sel],col[sel]; X=X+rng.normal(0,vox*.3,X.shape); n=len(X); ext=float(np.linalg.norm(X.max(0)-X.min(0)))
    S=Splats(X,np.full((n,3),np.log(vox*.7)),quat_id(n),np.full(n,1.5),np.concatenate([(col-.5)/.28209479,np.zeros((n,24))],1)); log(f'start: {n} splats from the outlines, size {ext:.3f} m')
    if init is not None: S=init; n=S.n; S.h[:,3:]=0
    st={k:[np.zeros_like(getattr(S,k)),np.zeros_like(getattr(S,k))] for k in S.names}; corr=np.zeros((groups.max()+1,6)) if corr0 is None else corr0.copy(); cm=[np.zeros_like(corr),np.zeros_like(corr)]; acc=np.zeros(n); cnt=np.zeros(n)
    lrs=dict(s=.005,q=.001,o=.03); hl=np.repeat(np.array([.008]+[.0012]*8,f4),3); t0=time.time(); hist=[]; order=[]
    def world(i): Rr=np.eye(4); q=corr[groups[i]]; Rr[:3,:3]=R.from_rotvec(q[:3]).as_matrix(); Rr[:3,3]=q[3:]; return Rr@W0[i]
    for it in range(1,iters+1):
        if not order: order=list(rng.permutation(fit))
        i=order.pop(); T=img[i].astype(f4)/255; m=mask[i].astype(f4); T=T*m[...,None]; lod=2 if it<iters*.4 and init is None else 1; Ki=K[i]
        if lod==2: T=cv2.resize(T,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA); m=cv2.resize(m,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA); Ki=Ki.copy(); Ki[:2]*=.5; Ki[0,2]-=.25; Ki[1,2]-=.25
        H,Wd=m.shape; ys,xs=np.where(m>0); y0,y1,x0,x1=max(0,ys.min()-12),min(H,ys.max()+13),max(0,xs.min()-12),min(Wd,xs.max()+13); T,m=T[y0:y1,x0:x1],m[y0:y1,x0:x1]; Ki=Ki.copy(); Ki[0,2]-=x0; Ki[1,2]-=y0
        Wi=world(i); S.turn=th[i]; C,A,_,_=S.draw(Ki,Wi,x1-x0,y1-y0); N=m.sum(); d=C-T; ss,sg=ssim_grad(C,T); gr=(1-lam)*np.sign(d)*np.minimum(1,np.abs(d)/.004)/3/N-lam*sg/3/N; ga=.6*(A-m)/N
        g,gp,gs=S.back(Ki,Wi,gr.astype(f4),ga.astype(f4)); hist.append(np.abs(d)[m>0].mean())
        bad=~np.isfinite(np.concatenate([g[k].reshape(S.n,-1) for k in S.names],1)).all(1)
        if bad.any():
            j=np.where(bad)[0]; log('non-finite',it,len(j),{k:g[k][j[0]].ravel()[:4].tolist() for k in S.names},S.s[j[0]],S.q[j[0]],S.p[j[0]],S.o[j[0]]); [g[k].__setitem__(j,0) for k in S.names]; gs[j]=0
        dec=(.02**(it/iters))*(1 if init is None else .25); g['s'][:]+=0; big=S.s-S.s.max(1,keepdims=True); 
        g['o']+=(1e-5/N*0)
        L.adam(ctypes.c_size_t(S.p.size),P(S.p),P(g['p']),P(st['p'][0]),P(st['p'][1]),ctypes.c_float(.00012*ext*dec*8),it)
        for k in 'sqo': adam(getattr(S,k),g[k],*st[k],lrs[k]*(dec**.5 if k!='o' else 1),it)
        a,b=st['h']; a*=.9; a+=.1*g['h']; b*=.999; b+=.001*g['h']**2; S.h-=hl*((.02**(it/iters))**.3)*(a/(1-.9**it))/(np.sqrt(b/(1-.999**it))+1e-15)
        np.clip(S.s,np.log(ext*2e-4),np.log(ext*.05),out=S.s)
        if pose and it>iters*.1:
            k=groups[i]; q=cm[0][k]; q*=.9; q+=.1*gp; z=cm[1][k]; z*=.99; z+=.01*gp**2; corr[k]-=np.array([4e-5]*3+[3e-5]*3)*dec**.5*q/(np.sqrt(z)+1e-15)
        acc+=gs*np.sqrt(N); cnt+=gs>2e-15
        if it%200==0 and iters*.05<it<iters*(.6 if init is None else .45):                                                  # drop what is not seen, split where the picture is not yet right
            op=1/(1+np.exp(-S.o)); keep=op>.02; score=acc/np.maximum(cnt,1); room=max(0,min(maxn-keep.sum(),int(.1*keep.sum()))); cand=np.where(keep)[0]; pick=cand[np.argsort(-score[cand])[:room]]
            s2=np.exp(S.s[pick]); r=R.from_quat(S.q[pick][:,[1,2,3,0]]); off=r.apply(rng.normal(size=(len(pick),3))*s2); new=S.pick(pick); new.p=(new.p+off).astype(f4); new.s=(new.s-np.log(1.5)).astype(f4); S.s[pick]-=np.log(1.5).astype(f4) if hasattr(np.log(1.5),'astype') else f4(np.log(1.5)); S.p[pick]-=(off*.5).astype(f4)
            for k in S.names: setattr(S,k,np.ascontiguousarray(np.concatenate([getattr(S,k)[keep],getattr(new,k)]))); st[k]=[np.ascontiguousarray(np.concatenate([z[keep],np.zeros_like(getattr(new,k))])) for z in st[k]]
            acc=np.zeros(S.n); cnt=np.zeros(S.n)
        if it%500==0: log(f'{it} L1 {np.mean(hist[-200:]):.4f} n {S.n} {time.time()-t0:.0f}s corr mrad/mm {np.abs(corr[:,:3]).max()*1e3:.1f}/{np.abs(corr[:,3:]).max()*1e3:.1f}')
    keep=1/(1+np.exp(-S.o))>.01; S=S.pick(keep); return S,np.stack([world(i) for i in range(len(W0))]),corr
def score(S,D,W,I):
    out=[]; th=turns(D)
    for i in I:
        S.turn=th[i]; m=D['mask'][i]>0; C,A,_,_=S.draw(D['K'][i],W[i],m.shape[1],m.shape[0]); e=C-D['img'][i]/255.*m[...,None]; out.append((-10*np.log10((e[m]**2).mean()),np.abs(e[m]).mean(),((A>.5)&m).sum()/((A>.5)|m).sum()))
    return np.array(out)
if __name__=='__main__':
    from splits import splits
    D=dict(np.load(sys.argv[1])); it=int(sys.argv[3]); mx=int(sys.argv[4]); sp=splits(D['ang']); warm=len(sys.argv)>5; S,W,corr=train(D,sp['fit'],it,mx,init=Splats.load(sys.argv[5]+'.npz') if warm else None,corr0=np.load(sys.argv[5]+'_corr.npy') if warm else None,log=lambda *a:print(*a,flush=True)); S.save(sys.argv[2]+'.npz'); np.save(sys.argv[2]+'_W.npy',W); np.save(sys.argv[2]+'_corr.npy',corr)
    q=score(S,D,W,sp['doubt'][::4]); pc=[q[D['cam'][sp['doubt'][::4]]==c,0].mean().round(1) for c in ('N1','N2','N3','N4','N5')]; print('by camera',pc); print('unseen views PSNR',q[:,0].mean().round(2),'min',q[:,0].min().round(2),'mean abs',q[:,1].mean().round(4),'outline IoU',q[:,2].mean().round(4),'n',S.n)
    rows=[]
    for i in sp['doubt'][[3,40,77]]: S.turn=turns(D)[i]; m=D['mask'][i]>0; C,A,_,_=S.draw(D['K'][i],W[i],640,640); rows.append(np.hstack([D['img'][i]*m[...,None],np.clip(C*255,0,255).astype(np.uint8)]))
    cv2.imwrite(sys.argv[2]+'.png',np.vstack(rows)[:,:,::-1])
