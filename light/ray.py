"""An exact, unhurried picture of a textured mesh: one ray per sample, no light. Used as the reference for where things are."""
import numpy as np,trimesh,cv2
from trimesh.ray.ray_pyembree import RayMeshIntersector
def sample(tex,uv):
    n=len(uv); p=-n%1024; f=lambda a: np.pad(a.astype(np.float32),(0,p)).reshape(-1,1024); return cv2.remap(tex,f(uv[:,0]*tex.shape[1]-.5),f((1-uv[:,1])*tex.shape[0]-.5),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE).reshape(-1,tex.shape[2])[:n]
class Scan:
    def __init__(s,obj,tex,M=None):
        t=trimesh.load(obj,process=False); s.V=np.array(t.vertices); s.F=np.array(t.faces); s.uv=np.array(t.visual.uv); s.tex=cv2.imread(tex)[:,:,::-1] if isinstance(tex,str) else tex; s.set(M)
    def set(s,M=None):
        V=s.V if M is None else s.V@M[:3,:3].T+M[:3,3]; s.W=V; s.m=trimesh.Trimesh(V,s.F,process=False); s.r=RayMeshIntersector(s.m); n=np.cross(V[s.F[:,1]]-V[s.F[:,0]],V[s.F[:,2]]-V[s.F[:,0]]); vn=np.zeros_like(V)
        key=np.unique(np.round(s.V*1e6).astype(np.int64),axis=0,return_inverse=True)[1].ravel(); acc=np.zeros((key.max()+1,3)); np.add.at(acc,key[s.F].ravel(),np.repeat(n,3,0)); s.N=acc[key]; s.N/=np.linalg.norm(s.N,axis=1,keepdims=True)+1e-12
    def shoot(s,K,W,w,h):
        """per pixel: hit, colour texture sample (sRGB 0..1), normal, face, depth, uv"""
        u,v=np.meshgrid(np.arange(w),np.arange(h)); d=np.stack([(u-K[0,2])/K[0,0],(v-K[1,2])/K[1,1],np.ones_like(u,float)],-1).reshape(-1,3)@W[:3,:3]; o=np.linalg.inv(W)[:3,3]; f=s.r.intersects_first(np.broadcast_to(o,d.shape),d); hit=f>=0; T=s.W[s.F[f[hit]]]; D=d[hit]
        n=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); t=((T[:,0]-o)*n).sum(1)/((D*n).sum(1)+1e-30); X=o+t[:,None]*D; b=trimesh.triangles.points_to_barycentric(T,X); uv=(s.uv[s.F[f[hit]]]*b[...,None]).sum(1); N=(s.N[s.F[f[hit]]]*b[...,None]).sum(1); N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-12
        H=hit.reshape(h,w); g=lambda a,c: (lambda z:(z.__setitem__(H,a),z)[1])(np.zeros((h,w,c),np.float32)); c=sample(s.tex,uv)/255.
        return H,g(c,3),g(N,3),g(f[hit][:,None],1)[...,0].astype(int),g(t[:,None],1)[...,0],g(uv,2)
def look_at(eye,at,up=(0,0,1)):
    z=np.subtract(at,eye); z=z/np.linalg.norm(z); x=np.cross(z,up); x/=np.linalg.norm(x); y=np.cross(z,x); R=np.stack([x,y,z]); W=np.eye(4); W[:3,:3]=R; W[:3,3]=-R@np.asarray(eye,float); return W
