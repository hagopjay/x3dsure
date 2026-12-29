"""A white label on a white background bites a hole into the carved shape, and the cloud never finds its way out. Find the places that stay wrong on the teaching photographs, clear them, carve them again with a milder vote, and seed them anew.
python patch.py DATA PREFIX_IN PREFIX_OUT iters"""
import sys,time; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *; from splits import splits; import doubt,cv2; from scipy.spatial import cKDTree; import scipy.ndimage as nd
D=dict(np.load(sys.argv[1])); A,B,it=sys.argv[2],sys.argv[3],int(sys.argv[4]); sp=splits(D['ang']); S=Splats.load(A+'.npz'); W=np.load(A+'_W.npy'); K,M,img=D['K'],D['mask'],D['img']; t0=time.time(); I=sp['fit']; rng=np.random.default_rng(5)
V=doubt.gather(S,D,W,I[::4]); t=doubt.fit(S,V,2); see=1/(1+np.exp(-S.o))>.05; P=S.p; T=cKDTree(P[see]); bad=np.zeros(S.n,bool); lim=np.quantile(t[see],.90); hot=t>lim; near=T.query_ball_point(P[see],.003); share=np.array([hot[see][q].mean() for q in near]); idx=np.where(see)[0]; bad[idx[(share>.45)]]=True; print('hot region',bad.sum(),'of',see.sum(),'error there',np.exp(t[bad]).mean().round(3) if bad.any() else 0,round(time.time()-t0),'s')
g=.0005; q=np.unique(np.round(P[bad]/g).astype(int),axis=0); R=np.arange(-7,8); ball=np.stack(np.meshgrid(R,R,R,indexing='ij'),-1).reshape(-1,3); ball=ball[(ball**2).sum(1)<=49]; coarse=np.unique(np.round(P[bad]/(3*g)).astype(int),axis=0)*3; cells=np.unique((coarse[:,None]+ball[None]).reshape(-1,3),axis=0); lo=cells.min(0)-2; dim=cells.max(0)-lo+3; print('cells',len(cells),dim)
X=cells*g; votes=np.zeros(len(X),int); C=np.array([np.linalg.inv(w)[:3,3] for w in W])
def proj(i,X): Y=X@W[i][:3,:3].T+W[i][:3,3]; return np.clip(np.round(Y[:,0]/Y[:,2]*K[i][0,0]+K[i][0,2]).astype(int),0,M.shape[2]-1),np.clip(np.round(Y[:,1]/Y[:,2]*K[i][1,1]+K[i][1,2]).astype(int),0,M.shape[1]-1)
for i in I: u,v=proj(i,X); votes+=M[i][v,u]>0
f=votes/len(I); print('vote quantiles',np.quantile(f,[.05,.25,.5,.75,.95]).round(3)); G=np.zeros(dim,np.float32); G[tuple((cells-lo).T)]=f>=.90; known=np.zeros(dim,bool); known[tuple((cells-lo).T)]=True; E=(G>0)&~nd.binary_erosion(G>0); E&=nd.binary_dilation((G==0)&known); a=np.argwhere(E); sm=nd.gaussian_filter(G,2.5); N=-np.stack(np.gradient(sm),-1)[tuple(a.T)]; N/=np.linalg.norm(N,axis=1,keepdims=True)+1e-9; pts=(a+lo)*g
# only the outside of the object: some camera must face it with nothing of the region in between
k=((C[I][None]-pts[:,None])/np.linalg.norm(C[I][None]-pts[:,None],axis=2,keepdims=True)*N[:,None]).sum(2); face=k.max(1)>.45; pts,N,k=pts[face],N[face],k[face]; # where along its normal does each spot look the same to every photograph? (patches of 40 seeds, average correlation between views)
def grey(i,X):
    Y=X@W[i][:3,:3].T+W[i][:3,3]; u=(Y[...,0]/Y[...,2]*K[i][0,0]+K[i][0,2]).astype(np.float32); v=(Y[...,1]/Y[...,2]*K[i][1,1]+K[i][1,2]).astype(np.float32); sh=u.shape; return cv2.remap(GR[i],u.reshape(-1,sh[-1]),v.reshape(-1,sh[-1]),cv2.INTER_LINEAR).reshape(sh)
dd,_=cKDTree(P[bad]).query(pts); kk=dd<.004; pts,N,k=pts[kk],N[kk],k[kk]; TT=cKDTree(pts); mid=rng.permutation(len(pts))[:1500]; ring=TT.query(pts[mid],60)[1]; nn=N[ring].mean(1); nn/=np.linalg.norm(nn,axis=1,keepdims=True); off=np.arange(-.004,.0098,.0003); GR={i:cv2.GaussianBlur(img[i].astype(np.float32).mean(2),(0,0),.7) for i in I}
Xo=pts[ring][:,None]+(off[None,:,None,None]*nn[:,None,None,:]); tot=np.zeros((len(mid),len(off),60)); cnt=np.zeros((len(mid),1,1)); 
for j,i in enumerate(I):
    v=C[i]-pts[mid]; v/=np.linalg.norm(v,axis=1,keepdims=True); f=np.where((v*nn).sum(1)>.62)[0]
    if not len(f): continue
    z=grey(i,Xo[f].reshape(-1,60).reshape(len(f),len(off),60,3) if False else Xo[f]); z=z-z.mean(2,keepdims=True); sd=z.std(2,keepdims=True); tot[f]+=z/np.maximum(sd,6.); cnt[f]+=1
sc=((tot/np.maximum(cnt,1))**2).mean(2); best=sc.argmax(1); conf=sc.max(1)*(cnt[:,0,0]>=5); dep=off[best]; good=conf>.45; print('sure of the depth at',good.sum(),'of',len(mid),'offset mm',np.quantile(dep[good]*1e3,[.05,.25,.5,.75,.95]).round(2),'conf',np.quantile(conf,[.25,.5,.75]).round(2),round(time.time()-t0),'s')
Tg=cKDTree(pts[mid][good]); dq,iq=Tg.query(pts,16); wt=conf[good][iq]*np.exp(-(dq/.006)**2)+1e-12; move=(np.median(dep[good][iq],1)); move*=np.clip(1-(dq[:,0]-.006)/.006,0,1); pts=pts+N*move[:,None]*1.; print('moved mm',np.quantile(move*1e3,[.05,.5,.95]).round(2))
col=np.zeros((len(pts),3)); w=np.full(len(pts),1e-9)
for j,i in enumerate(I):
    s=np.clip(k[:,j],0,1)**8; u,v=proj(i,pts); s=s*(M[i][v,u]>0); col+=s[:,None]*img[i][v,u]/255; w+=s
col/=w[:,None]; d,_=cKDTree(P[bad]).query(pts); keepp=d<.008; pts,col=pts[keepp],col[keepp]; sel=rng.permutation(len(pts))[:22000]; pts,col=pts[sel],col[sel]; d2,_=cKDTree(P[bad]).query(P); d3,_=cKDTree(pts).query(P); gone=(d2<.0025)|(d3<.0035); print('seeds',len(pts),'cleared',gone.sum())
Q=S.pick(~gone); n=len(pts); z=dict(p=pts,s=np.full((n,3),np.log(.0006)),q=np.tile([1,0,0,0],(n,1)),o=np.full(n,1.5),h=np.concatenate([(col-.5)/.28209479,np.zeros((n,24))],1))
P2=Splats(*[np.ascontiguousarray(np.concatenate([getattr(Q,x),z[x].astype(f4)])) for x in ('p','s','q','o','h')])
src=open(__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/train.py').read().replace('S=init; n=S.n; S.h[:,3:]=0','S=init; n=S.n').replace('dec=(.02**(it/iters))*(1 if init is None else .25)','dec=(.02**(it/iters))*.5'); ns={'__name__':'patch'}; exec(compile(src,'train','exec'),ns)
S,W,corr=ns['train'](D,I,it,int(P2.n*1.05),init=P2,corr0=np.load(A+'_corr.npy')); S.save(B+'.npz'); np.save(B+'_W.npy',W); np.save(B+'_corr.npy',corr); q=ns['score'](S,D,W,sp['doubt'][::4]); print('unseen views PSNR',q[:,0].mean().round(2),'min',q[:,0].min().round(2),'n',S.n,round(time.time()-t0),'s')
