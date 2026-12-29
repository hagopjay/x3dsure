"""Make the 600 outlines agree with each other. A white ring on a white background splits an outline in one view, but not in the others: carve the shape by vote, throw it back into every view, and cut again inside that band. Photographs only.
python remask.py OBJ STEP [dry]"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np,cv2; from concurrent.futures import ProcessPoolExecutor
O,S=sys.argv[1],sys.argv[2]; f=f'out/{O}_{S}.npz'; D=dict(np.load(f)); M,K,W=D['mask'],D['K'],D['W']; cv2.setNumThreads(1)
A=np.zeros((3,3));b=np.zeros(3); I=np.arange(0,len(M),max(1,len(M)//60))
for i in I: ys,xs=np.where(M[i]); d=np.linalg.inv(K[i])@[(xs.min()+xs.max())/2,(ys.min()+ys.max())/2,1]; d=W[i][:3,:3].T@d; d/=np.linalg.norm(d); Q=np.eye(3)-np.outer(d,d); A+=Q; b+=Q@np.linalg.inv(W[i])[:3,3]
c=np.linalg.solve(A,b); n=150; r=.135; g=np.linspace(-r,r,n); X=(np.stack(np.meshgrid(g,g,g,indexing='ij'),-1).reshape(-1,3)+c).astype(np.float32)
def uv(X,i): Y=X@W[i][:3,:3].T.astype(np.float32)+W[i][:3,3].astype(np.float32); return Y[:,0]/Y[:,2]*K[i][0,0]+K[i][0,2],Y[:,1]/Y[:,2]*K[i][1,1]+K[i][1,2],Y[:,2]
k=np.zeros(len(X),np.int32)
for i in I: u,v,_=uv(X,i); u=np.clip(np.round(u),0,M.shape[2]-1).astype(int); v=np.clip(np.round(v),0,M.shape[1]-1).astype(int); k+=M[i][v,u]
V=k>=.88*len(I); G=V.reshape(n,n,n); import scipy.ndimage as nd; E=X[(G&~nd.binary_erosion(G)).ravel()]; print(O,'carved points',V.sum(),'surface',len(E))
ell=lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(n,n))
def prior(i): p=np.zeros_like(M[i]); u,v,z=uv(E,i); u=np.round(u).astype(int); v=np.round(v).astype(int); ok=(u>=0)&(v>=0)&(u<p.shape[1])&(v<p.shape[0]); p[v[ok],u[ok]]=1; p=cv2.morphologyEx(p,cv2.MORPH_CLOSE,ell(9)); h,_=cv2.findContours(p,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); q=np.zeros_like(p); cv2.drawContours(q,h,-1,1,-1); return q
def one(i):
    P=prior(i); m0=M[i]; iou=(P&m0).sum()/(P|m0).sum(); im=D['img'][i]; big,small=cv2.dilate(P,ell(15)),cv2.erode(P,ell(15)); fi=im.astype(float); mx,mn=fi.max(2),fi.min(2); light=((mx-mn)/np.maximum(mx,1)<.13)&(mx>105)
    g=np.where(big==0,cv2.GC_BGD,np.where(light,cv2.GC_PR_BGD,cv2.GC_PR_FGD)).astype(np.uint8); g[(small>0)&~light]=cv2.GC_FGD
    cv2.grabCut(im[:,:,::-1].copy(),g,None,np.zeros((1,65)),np.zeros((1,65)),3,cv2.GC_INIT_WITH_MASK); m=((g==1)|(g==3)).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,ell(5))
    n,l,st,_=cv2.connectedComponentsWithStats(m); keep=[k for k in range(1,n) if st[k,4]>.01*st[1:,4].sum()]; m=np.isin(l,keep).astype(np.uint8)
    if len(keep)>1:                                              # a white ring on white splits the outline: fill only what joins two pieces
        add=cv2.morphologyEx(np.pad(m,40),cv2.MORPH_CLOSE,ell(45))[40:-40,40:-40]&(1-m)&P; add=cv2.morphologyEx(add,cv2.MORPH_OPEN,ell(5)); n2,l2,s2,_=cv2.connectedComponentsWithStats(add)
        for k in range(1,n2):
            t=cv2.dilate((l2==k).astype(np.uint8),ell(7)); t=set(np.unique(l[t>0]))&set(keep)
            if len(t)>1: m[l2==k]=1
        m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,ell(5)); n,l,st,_=cv2.connectedComponentsWithStats(m); m=(l==1+st[1:,4].argmax()).astype(np.uint8)
    h,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); q=np.zeros_like(m); cv2.drawContours(q,[max(h,key=cv2.contourArea)],-1,1,-1)
    return q,iou,(P&q).sum()/(P|q).sum()
if __name__=='__main__':
    J=range(len(M)) if len(sys.argv)<4 else I[::2]
    with ProcessPoolExecutor(2) as ex: R=list(ex.map(one,J,chunksize=8))
    a=np.array([r[1] for r in R]); q=np.array([r[2] for r in R]); print('agreement with the common shape before: min',a.min().round(3),'5%',np.quantile(a,.05).round(3),'median',np.median(a).round(3),'below .95:',(a<.95).sum(),'of',len(a),'| after: min',q.min().round(3),'5%',np.quantile(q,.05).round(3),'median',np.median(q).round(3))
    w=np.r_[np.argsort(a)[:3],np.argsort(q)[:5],np.arange(0,len(a),max(1,len(a)//4))[:4]]; J=list(J); cv2.imwrite(f'out/remask_{O}.png',np.vstack([np.hstack([np.where(m[...,None]>0,D['img'][J[j]],[255,0,255]).astype(np.uint8)[::2,::2] for j,m in [(j,(M[J[j]] if t else R[j][0])) for j in w]]) for t in (1,0)])[:,:,::-1])
    if len(sys.argv)<4: D['mask']=np.stack([r[0] for r in R]); np.savez(f,**D)
