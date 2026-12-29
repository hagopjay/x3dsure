"""Give every pixel of the splat an error bar that has been checked on photographs it never saw.
python doubt.py DATA.npz OUT(prefix of train.py) -> OUT_light.npz
1. each splat learns how wrong it tends to be (100 'doubt' photographs); 2. one factor stretches the bars until they cover (100 'calibrate' photographs);
3. coverage is reported on 100 'test' photographs that nothing has touched."""
import sys,time; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *; from splits import splits; import cv2,json
CELL=4; FLOOR=.004; BETA=.05; ALPHA=.05
cells=lambda x: x[:x.shape[0]//CELL*CELL,:x.shape[1]//CELL*CELL].reshape(x.shape[0]//CELL,CELL,x.shape[1]//CELL,CELL,-1).mean((1,3))
def crop(m,pad=12):
    ys,xs=np.where(m>0); f=lambda a:(a//CELL)*CELL; return max(0,f(ys.min()-pad)),min(m.shape[0],f(ys.max()+pad)+CELL),max(0,f(xs.min()-pad)),min(m.shape[1],f(xs.max()+pad)+CELL)
def view(D,W,i):
    m=D['mask'][i]; y0,y1,x0,x1=crop(m); K=D['K'][i].copy(); K[0,2]-=x0; K[1,2]-=y0; return K,W[i],x1-x0,y1-y0,D['img'][i][y0:y1,x0:x1].astype(f4)/255*m[y0:y1,x0:x1,None],m[y0:y1,x0:x1].astype(f4)
def grey(S,t): h=np.zeros((S.n,27),f4); h[:,0]=(np.exp(t)-.5)/.28209479; return Splats(S.p,S.s,S.q,S.o,h)
def gather(S,D,W,I):
    out=[]; th=turns(D)
    for i in I:
        S.turn=th[i]; K,Wi,w,h,T,m=view(D,W,i); C,A,_,_=S.draw(K,Wi,w,h); r=np.abs(cells(C)-cells(T)).max(2); inside=cells(m[...,None])[...,0]>.99; out.append((K,Wi,w,h,r,inside))
    return out
def sigma(S,t,v): s=grey(S,t).draw(*v[:4])[0][...,0]; return cells(s[...,None])[...,0]+FLOOR
def fit(S,V,epochs=6,log=print):
    t=np.full(S.n,np.log(.03),f4); m=np.zeros_like(t); v=np.zeros_like(t); k=0; rng=np.random.default_rng(0)
    for e in range(epochs):
        tot=[]
        for j in rng.permutation(len(V)):
            x=V[j]; s=sigma(S,t,x); r,ins=x[4],x[5]; n=max(1,ins.sum()); tot.append((r/s+np.log(s))[ins].mean()); g=np.where(ins,(1/s-r/s**2)/n,0)
            G=np.repeat(np.repeat(g,CELL,0),CELL,1)/CELL**2; gr=np.zeros((x[3],x[2],3),f4); gr[:G.shape[0],:G.shape[1],0]=G; b,_,_=grey(S,t).back(x[0],x[1],gr,np.zeros((x[3],x[2]),f4)); gt=(b['h'][:,0]/.28209479*np.exp(t)).astype(f4); k+=1; adam(t,gt,m,v,.05*(.3**(e/epochs)),k); np.clip(t,np.log(.002),np.log(1.),out=t)
        log('epoch',e,'loss',np.mean(tot).round(4))
    return t
def conform(S,t,V):
    q=np.sort([np.quantile((x[4]/sigma(S,t,x))[x[5]],1-BETA) for x in V]); m=len(q); k=int(np.ceil((m+1)*(1-ALPHA))); return float(q[min(k,m)-1]),q
def cover(S,t,q,V):
    c=[];w=[]
    for x in V: s=sigma(S,t,x)[x[5]]; c.append((x[4][x[5]]<=q*s).mean()); w.append(q*s)
    return np.array(c),np.concatenate(w)
if __name__=='__main__':
    t0=time.time(); D=dict(np.load(sys.argv[1])); P_=sys.argv[2]; S=Splats.load(P_+'.npz'); W=np.load(P_+'_W.npy'); sp=splits(D['ang']); V={k:gather(S,D,W,sp[k]) for k in ('doubt','calibrate','test')}; print('gathered',round(time.time()-t0),'s; residual per cell, test views: median',np.median(np.concatenate([x[4][x[5]] for x in V['test']])).round(4))
    t=fit(S,V['doubt']); q,_=conform(S,t,V['calibrate']); c,w=cover(S,t,q,V['test'])
    flat=np.zeros(S.n,f4)+np.log(.03); q0,_=conform(S,flat,V['calibrate']); c0,w0=cover(S,flat,q0,V['test'])
    R=dict(cell_px=CELL,promise=f'in at least {1-ALPHA:.0%} of new photographs, at least {1-BETA:.0%} of the cells lie inside the bar',factor=q,views_kept=float((c>=1-BETA).mean()),cells_inside=float(c.mean()),worst_view=float(c.min()),bar_median=float(np.median(w)),bar_90=float(np.quantile(w,.9)),bar_median_one_size=float(np.median(w0)),views_kept_one_size=float((c0>=1-BETA).mean()),calibrate=len(V['calibrate']),test=len(V['test']),coverage=np.sort(c).round(4).tolist()); print(json.dumps(R,indent=1)); json.dump(R,open(P_+'_bars.json','w'),indent=1)
    np.savez(P_+'_light.npz',**{k:getattr(S,k) for k in S.names},t=t,factor=q,floor=FLOOR,cell=CELL,K=D['K'],W=W,cam=D['cam'],ang=D['ang']); print(round(time.time()-t0),'s')
