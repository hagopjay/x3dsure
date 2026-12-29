import ctypes,numpy as np; from pathlib import Path
L=ctypes.CDLL(str(Path(__file__).with_name('libsplat.so'))); f4=np.float32
P=lambda a: None if a is None else a.ctypes.data_as(ctypes.c_void_p)
class Splats:
    def __init__(s,p,s_,q,o,h): s.p,s.s,s.q,s.o,s.h=[np.ascontiguousarray(x,f4) for x in (p,s_,q,o,h)]
    n=property(lambda s:len(s.p)); names=('p','s','q','o','h')
    def cam(s,K,W): return np.array([K[0,0],K[1,1],K[0,2],K[1,2]],float),np.r_[W[:3,:3].ravel(),W[:3,3]].astype(float)
    turn=0.
    def draw(s,K,W,w,h,extra=None,depth=False):
        L.turn(ctypes.c_double(s.turn)); rgb=np.zeros((h,w,3),f4); al=np.zeros((h,w),f4); nch=0 if extra is None else extra.shape[1]; e=np.zeros((h,w,max(nch,1)),f4); d=np.zeros((h,w),f4); k,m=s.cam(K,W); ex=None if extra is None else np.ascontiguousarray(extra,f4)
        L.splat(s.n,P(s.p),P(s.s),P(s.q),P(s.o),P(s.h),P(k),P(m),int(w),int(h),P(rgb),P(al),nch,P(ex),P(e),P(d) if depth else None,*[None]*9); return rgb,al,e,d
    def back(s,K,W,gr,ga):
        L.turn(ctypes.c_double(s.turn)); h,w=ga.shape; g={k:np.zeros_like(getattr(s,k)) for k in s.names}; gp=np.zeros(6); gs=np.zeros(s.n,f4); k,m=s.cam(K,W); gr=np.ascontiguousarray(gr,f4); ga=np.ascontiguousarray(ga,f4)
        L.splat(s.n,P(s.p),P(s.s),P(s.q),P(s.o),P(s.h),P(k),P(m),int(w),int(h),None,None,0,None,None,None,P(gr),P(ga),*[P(g[k]) for k in s.names],P(gp),P(gs)); return g,gp,gs
    def pick(s,i): return Splats(*[getattr(s,k)[i] for k in s.names])
    def save(s,f): np.savez(f,**{k:getattr(s,k) for k in s.names})
    @staticmethod
    def load(f): d=np.load(f); return Splats(*[d[k] for k in Splats.names])
def adam(x,g,m,v,lr,t): L.adam(ctypes.c_size_t(x.size),P(x),P(g),P(m),P(v),ctypes.c_float(lr),t)

def turns(D):
    """How far the table has turned at each photograph, from the rig's own calibration."""
    W,cam,ang=D['W'],D['cam'],D['ang']; at={a:W[i] for i,(c,a) in enumerate(zip(cam,ang)) if c=='N5'}; o=np.linalg.inv(at[0]); return np.array([np.arctan2((o@at[a])[1,0],(o@at[a])[0,0]) for a in ang])
