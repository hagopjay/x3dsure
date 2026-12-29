"""Undistort, crop around the object and cut its outline. python prep.py OBJ [step]"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from rig import *; from concurrent.futures import ProcessPoolExecutor
cv2.setNumThreads(1)
O=sys.argv[1]; STEP=int(sys.argv[2]) if len(sys.argv)>2 else 3; D=2; S=640          # half size, crops of 640
def one(j):
    c,a=j; r=Rig(O); I=cv2.undistort(r.image(c,a),r.K[c],r.d[c]); M=cv2.undistort(r.mask(c,a).astype(np.uint8)*255,r.K[c],r.d[c])
    I=cv2.resize(I,None,fx=1/D,fy=1/D,interpolation=cv2.INTER_AREA); M=cv2.resize(M,(I.shape[1],I.shape[0]),interpolation=cv2.INTER_AREA)>127
    n,l,st,_=cv2.connectedComponentsWithStats(M.astype(np.uint8)); k=1+st[1:,4].argmax(); M=l==k
    ys,xs=np.where(M); cx=(xs.min()+xs.max())//2; cy=(ys.min()+ys.max())//2
    x0=int(np.clip(cx-S//2,0,I.shape[1]-S)); y0=int(np.clip(cy-S//2,0,I.shape[0]-S)); I=I[y0:y0+S,x0:x0+S]; M=M[y0:y0+S,x0:x0+S].astype(np.uint8)
    ell=lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(n,n))
    big,small=cv2.dilate(M,ell(41)),cv2.erode(M,ell(35))
    f=I.astype(float); mx,mn=f.max(2),f.min(2); sat=(mx-mn)/np.maximum(mx,1); light=(sat<.13)&(mx>120)                                     # the lit booth: bright and grey
    g=np.where(big==0,cv2.GC_BGD,np.where(light,cv2.GC_PR_BGD,cv2.GC_PR_FGD)).astype(np.uint8); g[(small>0)&~light]=cv2.GC_FGD
    cv2.grabCut(I[:,:,::-1].copy(),g,None,np.zeros((1,65)),np.zeros((1,65)),4,cv2.GC_INIT_WITH_MASK); m=((g==1)|(g==3)).astype(np.uint8)
    m=cv2.morphologyEx(m,cv2.MORPH_OPEN,ell(5)); n,l,st,_=cv2.connectedComponentsWithStats(m); m=(l==1+st[1:,4].argmax()).astype(np.uint8)
    h=cv2.findContours(m,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_NONE); 
    inv=1-m; n,l,st,_=cv2.connectedComponentsWithStats(inv)
    for i in range(1,n):
        if not ((l[0]==i).any() or (l[-1]==i).any() or (l[:,0]==i).any() or (l[:,-1]==i).any()): m[l==i]=1                                                              # white letters are part of the object
    K=r.K[c].copy(); K[:2]/=D; K[0,2]+=(.5/D-.5)-x0; K[1,2]+=(.5/D-.5)-y0
    return c,a,I,m,K,r.world2cam(c,a)
if __name__=='__main__':
    J=[(c,a) for a in ANGLES[::STEP//3] for c in CAMS]
    with ProcessPoolExecutor(4) as ex: R=list(ex.map(one,J,chunksize=4))
    np.savez(f'out/{O}_{STEP}.npz',cam=[r[0] for r in R],ang=[r[1] for r in R],img=np.stack([r[2] for r in R]),mask=np.stack([r[3] for r in R]),K=np.stack([r[4] for r in R]),W=np.stack([r[5] for r in R]))
    pick=[0,2,4,41,63,87]; cv2.imwrite(f'out/prep_{O}.png',np.hstack([cv2.resize(np.where(R[i][3][...,None]>0,R[i][2],[255,0,255]).astype(np.uint8),(320,320),interpolation=cv2.INTER_AREA) for i in pick if i<len(R)])[:,:,::-1])
