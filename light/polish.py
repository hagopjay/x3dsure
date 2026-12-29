"""More teaching, nothing reset. python polish.py DATA PREFIX_IN PREFIX_OUT iters"""
import sys; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from gs import *; from splits import splits
D=dict(np.load(sys.argv[1])); A,B,it=sys.argv[2],sys.argv[3],int(sys.argv[4]); sp=splits(D['ang']); S=Splats.load(A+'.npz')
src=open(__import__('os').path.dirname(__import__('os').path.abspath(__file__))+'/train.py').read().replace('S=init; n=S.n; S.h[:,3:]=0','S=init; n=S.n').replace('dec=(.02**(it/iters))*(1 if init is None else .25)','dec=(.02**(it/iters))*.5'); ns={'__name__':'polish'}; exec(compile(src,'train','exec'),ns)
S,W,corr=ns['train'](D,sp['fit'],it,int(S.n*1.1),init=S,corr0=np.load(A+'_corr.npy'),seed=7); S.save(B+'.npz'); np.save(B+'_W.npy',W); np.save(B+'_corr.npy',corr); q=ns['score'](S,D,W,sp['doubt'][::4]); print('unseen views PSNR',q[:,0].mean().round(2),'min',q[:,0].min().round(2),'n',S.n)
