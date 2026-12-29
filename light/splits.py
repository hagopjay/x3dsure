"""Which photograph does what. Fixed before any fitting: even orientations teach the splat; the others are shuffled once into three equal groups."""
import numpy as np
def splits(ang,seed=20261229):
    I=np.arange(len(ang)); fit=I[ang%6==0]; r=np.random.default_rng(seed).permutation(I[ang%6!=0]); k=len(r)//3
    return dict(fit=fit,doubt=np.sort(r[:k]),calibrate=np.sort(r[k:2*k]),test=np.sort(r[2*k:]))
