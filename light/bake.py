"""Repair: keep the scan's shape, take the print from the photographs (the 300 that taught the splat, no others). Every texel asks the views that face it, lamps divided out.
python bake.py OBJ STEP W.npy OUT.jpg [GAIN]. White paint may return more than the lamps of the fit give it: a gain moves the brightness from the print to the lamps, so that nothing is cut off at 1."""
import sys,json; sys.path[:0]=[__import__('os').path.dirname(__import__('os').path.abspath(__file__))]; from ray import *; from splits import splits; from x3dsure import native
O,step,wf,out=sys.argv[1:5]; GAIN=float(sys.argv[5]) if len(sys.argv)>5 else 1.; D=np.load(f'out/{O}_{step}.npz'); W0=D['W']; W=np.load(wf); I=splits(D['ang'])['fit']; img,mask,Kk=D['img'],D['mask'],D['K']; cam,ang=D['cam'],D['ang']; at=lambda c,a:[i for i in range(len(ang)) if cam[i]==c and ang[i]==a][0]
S=Scan(f'ycb/x/{O}/google_16k/textured.obj',f'ycb/x/{O}/google_16k/texture_map.png',np.load(f'out/{O}_place.npy')); L=json.load(open(f'out/{O}_lights_display.json')); N=2048
# the texture as a flat picture: which triangle owns each texel
uv=np.c_[S.uv[:,0]*N-.5,(1-S.uv[:,1])*N-.5]; q=np.c_[uv,np.ones(len(uv))]; f,_,b=native.raster(q,S.F,np.eye(3),np.eye(4)[:3],N,N,False); own=f>=0; ff=f[own]; b=b[own]; b=np.c_[1-b.sum(1),b][...,None]; X=(S.W[S.F[ff]]*b).sum(1); Nn=(S.N[S.F[ff]]*b).sum(1); Nn/=np.linalg.norm(Nn,axis=1,keepdims=True)+1e-12
print('texels',own.sum()); num=np.zeros((len(X),3)); den=np.zeros(len(X)); wsum=np.zeros(len(X)); dirs,pw=np.array(L['dirs']),np.array(L['power']); passes=[]
def visit(i):
    w,h=640,640; W_=W[i]; Y=X@W_[:3,:3].T+W_[:3,3]; K=Kk[i]; u=Y[:,0]/Y[:,2]*K[0,0]+K[0,2]; v=Y[:,1]/Y[:,2]*K[1,1]+K[1,2]; _,dep,_=native.raster(S.W,S.F,K,W_,w,h); dep=np.where(dep>1e20,0,dep).astype(np.float32); e=np.linalg.inv(W_)[:3,3]; d=e-X; d/=np.linalg.norm(d,axis=1,keepdims=True); c=(d*Nn).sum(1)
    k=(c>.25)&(u>2)&(v>2)&(u<w-3)&(v<h-3); ui,vi=np.round(u[k]).astype(int),np.round(v[k]).astype(int); near=np.stack([dep[np.clip(vi+a,0,h-1),np.clip(ui+b_,0,w-1)] for a,b_ in ((0,0),(2,0),(-2,0),(0,2),(0,-2))]).min(0); m=cv2.erode(mask[i],np.ones((5,5),np.uint8)); ok=(np.abs(near-Y[k,2])<.003)&(m[vi,ui]>0); j=np.where(k)[0][ok]
    n=len(j); p=-n%1024; g=lambda a: np.pad(a.astype(np.float32),(0,p)).reshape(-1,1024); col=cv2.remap(img[i],g(u[j]),g(v[j]),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).reshape(-1,3)[:n]/255.
    room=W0[at('N5',ang[i])][:3,:3]; s=np.clip((Nn[j]@room.T)@dirs.T,0,None)@pw; return j,col.astype(np.float32),s.astype(np.float32),(c[j]**6).astype(np.float32)
for i in I[::3]:
    j,col,s,w=visit(i); num[j]+=(w*s)[:,None]*col; den[j]+=w*s*s; wsum[j]+=w
A=num/np.maximum(den,1e-9)[:,None]; num2=np.zeros_like(num); den2=np.zeros_like(den)                       # second pass: keep the views that agree
for i in I[1::3]:
    j,col,s,w=visit(i); r=np.abs(col-A[j]*s[:,None]).max(1); w=w*np.exp(-(r/.06)**2)*(den[j]>0); num2[j]+=(w*s)[:,None]*col; den2[j]+=w*s*s
g=den2>.02; A[g]=num2[g]/den2[g][:,None]; seen=(den>.02); print('texels seen',seen.mean().round(4)); M=np.array(L['matrix']); base=np.clip(S.tex[np.clip(((1-0)*np.where(own)[0]*S.tex.shape[0]//N),0,S.tex.shape[0]-1),np.where(own)[1]*S.tex.shape[1]//N]/255.@M[:,:3].T+M[:,3],0,1); A[~seen]=base[~seen]
T=np.zeros((N,N,3),np.float32); T[own]=np.clip(A/GAIN,0,1); fill=own.astype(np.uint8)
for _ in range(12):                                                                                          # let colours run a little over the seams
    k=np.ones((3,3),np.float32); a=cv2.filter2D(T*fill[...,None],-1,k); b=cv2.filter2D(fill.astype(np.float32),-1,k); new=(fill==0)&(b>0); T[new]=a[new]/b[new][:,None]; fill[new]=1
cv2.imwrite(out,(T*255+.5).astype(np.uint8)[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,93]); print('brightest',np.quantile(A,.999).round(3))
