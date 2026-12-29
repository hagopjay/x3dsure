import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *
L.limits(ctypes.c_float(60),ctypes.c_float(0),ctypes.c_float(0)); rng=np.random.default_rng(0); n=40; S=Splats(rng.normal(0,.15,(n,3)),np.log(rng.uniform(.04,.12,(n,3))),rng.normal(size=(n,4)),rng.normal(0,.7,n),rng.normal(0,.08,(n,27)))
K=np.array([[60,0,20.],[0,62,19],[0,0,1]]); W=np.eye(4); W[2,3]=1.5; w=h=40; gr=rng.normal(size=(h,w,3)).astype(f4); ga=rng.normal(size=(h,w)).astype(f4)
def f(W=W): c,a,_,_=S.draw(K,W,w,h); return float((c.astype(float)*gr).sum()+(a.astype(float)*ga).sum())
g,gp,_=S.back(K,W,gr,ga)
for k in S.names:
    x=getattr(S,k).reshape(-1); a=[];b=[]
    for i in rng.choice(x.size,min(x.size,60),replace=False): e=3e-3; o=x[i]; x[i]=o+e; u=f(); x[i]=o-e; v=f(); x[i]=o; a.append((u-v)/(2*e)); b.append(g[k].reshape(-1)[i])
    a,b=np.array(a),np.array(b); print(k,'corr',np.corrcoef(a,b)[0,1].round(5),'rel err',(np.linalg.norm(a-b)/np.linalg.norm(a)).round(4))

a=[]
for k in range(6):
    r=[]
    for e in (1e-3,-1e-3):
        d=np.zeros(6); d[k]=e; X=np.eye(4); w_=d[:3]; X[:3,:3]+=np.array([[0,-w_[2],w_[1]],[w_[2],0,-w_[0]],[-w_[1],w_[0],0]]); X[:3,3]=d[3:]; r.append(f(X@W))
    a.append((r[0]-r[1])/2e-3)
print('pose numeric',np.round(a,2),'analytic (covariance turn left out)',gp.round(2))
