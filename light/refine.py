"""Where the splat is still wrong on its own teaching photographs, start again with finer splats. python refine.py DATA PREFIX_IN PREFIX_OUT iters [share]"""
import sys,time; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *; from splits import splits; import doubt,train as tr
D=dict(np.load(sys.argv[1])); A,B,it=sys.argv[2],sys.argv[3],int(sys.argv[4]); share=float(sys.argv[5]) if len(sys.argv)>5 else .08; sp=splits(D['ang']); S=Splats.load(A+'.npz'); W=np.load(A+'_W.npy'); rng=np.random.default_rng(3); t0=time.time()
V=doubt.gather(S,D,W,sp['fit'][::3]); t=doubt.fit(S,V,3); vis=1/(1+np.exp(-S.o))>.05; score=np.where(vis,t,-9); n=int(share*S.n); bad=np.argsort(-score)[:n]; print('worst splats expect an error of',np.exp(t[bad]).mean().round(3),'the rest',np.exp(t[vis]).mean().round(3),round(time.time()-t0),'s')
from scipy.spatial.transform import Rotation as R
keep=np.ones(S.n,bool); keep[bad]=False; kids=[]
for j in range(3):
    c=S.pick(bad); s=np.exp(c.s); q=R.from_quat(c.q[:,[1,2,3,0]]); c.p=(c.p+q.apply(rng.normal(size=c.p.shape)*s)).astype(f4); c.s=np.clip(c.s-np.log(1.7),None,np.log(.0016)).astype(f4); c.o=np.full_like(c.o,.0); c.h=c.h.copy(); c.h[:,3:]=0; kids.append(c)
P=S.pick(keep)
for k in S.names: setattr(P,k,np.ascontiguousarray(np.concatenate([getattr(P,k)]+[getattr(c,k) for c in kids])))
P=Splats(P.p,P.s,P.q,P.o,P.h); h0=P.h.copy(); 
# train() clears the turn terms of a warm start; hand them back
src=open(__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/train.py').read().replace('S=init; n=S.n; S.h[:,3:]=0','S=init; n=S.n'); ns={'__name__':'refine'}; exec(compile(src,'train','exec'),ns)
S,W,corr=ns['train'](D,sp['fit'],it,int(P.n*1.12),init=P,corr0=np.load(A+'_corr.npy')); S.save(B+'.npz') if hasattr(S,'save') else np.savez(B+'.npz',**{k:getattr(S,k) for k in S.names}); np.save(B+'_W.npy',W); np.save(B+'_corr.npy',corr)
q=ns['score'](S,D,W,sp['doubt'][::4]); print('unseen views PSNR',q[:,0].mean().round(2),'min',q[:,0].min().round(2),'n',S.n,round(time.time()-t0),'s')
