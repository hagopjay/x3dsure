"""Stand the scan in the photographs' frame. One rigid motion and one scale, from outlines only; the cameras are never moved to please the scan.
python place.py OBJ STEP [W.npy]"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import numpy as np,cv2,trimesh,itertools; from scipy.optimize import least_squares; from scipy.spatial.transform import Rotation as R; from scipy.spatial import cKDTree
O,step=sys.argv[1],sys.argv[2]; D=np.load(f'out/{O}_{step}.npz'); m=trimesh.load(f'ycb/x/{O}/google_16k/nontextured.ply'); V,F=np.array(m.vertices),np.array(m.faces); C0=(V.max(0)+V.min(0))/2; X0=V-C0
M,K,W=D['mask'],D['K'],D['W']; W=np.load(sys.argv[3]) if len(sys.argv)>3 else W; ang=D['ang']; I=np.where(ang%6==0)[0]; I=I[::max(1,len(I)//50)]
A=np.zeros((3,3));b=np.zeros(3)
for i in I: ys,xs=np.where(M[i]); d=np.linalg.inv(K[i])@[(xs.min()+xs.max())/2,(ys.min()+ys.max())/2,1]; d=W[i][:3,:3].T@d; d/=np.linalg.norm(d); Q=np.eye(3)-np.outer(d,d); A+=Q; b+=Q@np.linalg.inv(W[i])[:3,3]
c=np.linalg.solve(A,b)
def proj(X,p,i): Y=X@R.from_rotvec(p[:3]).as_matrix().T*np.exp(p[6])+p[3:6]; Y=Y@W[i][:3,:3].T+W[i][:3,3]; return Y[:,:2]/Y[:,2:]*[K[i][0,0],K[i][1,1]]+[K[i][0,2],K[i][1,2]]
def sil(p,i,q=1,FF=F):
    im=np.zeros((M.shape[1]//q,M.shape[2]//q),np.uint8); T=np.round(proj(X0,p,i)[FF]/q*16).astype(np.int32)
    for t in T: cv2.fillConvexPoly(im,t,1,cv2.LINE_8,4)
    return im
small=[cv2.resize(M[i],None,fx=.125,fy=.125,interpolation=cv2.INTER_NEAREST) for i in I]; F8=F[::1]
s=m.simplify_quadric_decimation(face_count=400) if False else None
def iou(p,J=range(len(I)),q=8):
    r=[]
    for j in J: a=sil(p,I[j],q); g=small[j] if q==8 else M[I[j]]; r.append((a&g).sum()/(a|g).sum())
    return float(np.mean(r))
# every way to lie on a side, every heading
base=[]
for P in itertools.permutations(range(3)):
    for sg in itertools.product((1,-1),repeat=3):
        Q=np.zeros((3,3)); Q[range(3),P]=sg
        if np.linalg.det(Q)>0: base.append(Q)
# coarse search on hull points only: outline of the points' convex pieces is not enough for a drill, so use filled triangles at 1/8 size on 6 views
J=[0,9,17,26,34,43]; best=[]
hp=np.random.default_rng(0).permutation(len(F))[:2500]
def quick(p):
    r=[]
    for j in J:
        q=np.round(proj(X0,p,I[j])/8).astype(int); im=np.zeros_like(small[j]); ok=((q>=0)&(q<80)).all(1); im[q[ok,1],q[ok,0]]=1; im=cv2.morphologyEx(im,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); r.append((im&small[j]).sum()/(im|small[j]).sum())
    return np.mean(r)
for Q in base:
    for h in range(0,360,20): rv=(R.from_euler('z',h,degrees=True)*R.from_matrix(Q)).as_rotvec(); p=np.r_[rv,c,0]; best.append((quick(p),tuple(p)))
best.sort(reverse=True); uniq=[]
print('coarse',[round(b[0],3) for b in best[:8]])
sdf={i:cv2.distanceTransform(M[i],cv2.DIST_L2,5)-cv2.distanceTransform(1-M[i],cv2.DIST_L2,5) for i in I}
bil=lambda s,q: cv2.remap(s.astype(np.float32),q[:,0].astype(np.float32)[None],q[:,1].astype(np.float32)[None],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)[0]
def match(p,I):
    out=[]
    for i in I:
        im=sil(p,i); h,_=cv2.findContours(im,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); cc=max(h,key=len)[:,0]; d,j=cKDTree(proj(X0,p,i)).query(cc[::max(1,len(cc)//200)]); out.append(np.unique(j[d<1.5]))
    return out
def fit(p,I,n):
    for _ in range(n):
        J=match(p,I); f=lambda q: np.concatenate([bil(sdf[i],proj(X0[j],q,i))-.5 for i,j in zip(I,J)]); s=least_squares(f,p,loss='soft_l1',f_scale=1.5,x_scale=[.01,.01,.01,.001,.001,.001,.005],max_nfev=15); p=s.x
    return p,f(p)
top=[]
for v,p in best[:5]: q,e=fit(np.array(p),I[::6],4); top.append((iou(q,range(0,len(I),6)),tuple(q)))
top.sort(reverse=True); print('after a first fit',[round(t[0],4) for t in top]); p,e=fit(np.array(top[0][1]),I,5)
print(O,'outline error px: rms',np.sqrt((e**2).mean()).round(2),'median',np.median(abs(e)).round(2),'IoU',round(iou(p,range(0,len(I),3),1),4),'scale',np.exp(p[6]).round(4)); T=np.eye(4); T[:3,:3]=R.from_rotvec(p[:3]).as_matrix()*np.exp(p[6]); T[:3,3]=p[3:6]-T[:3,:3]@C0; np.save(f'out/{O}_place.npy',T)
cv2.imwrite(f'out/place_{O}.png',np.hstack([np.dstack([sil(p,i)*255,M[i]*255,M[i]*255]) for i in I[[1,14,27,41]]])[:,:,::-1])
