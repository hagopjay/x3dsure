"""The photographs' own geometry: five calibrated cameras, a turntable, 120 orientations. Everything in the table frame, metres."""
import h5py,numpy as np,cv2
from pathlib import Path
ROOT=Path(__import__('os').environ.get('COURT','.')+'/ycb'); CAMS=('N1','N2','N3','N4','N5'); ANGLES=tuple(range(0,360,3))
class Rig:
    def __init__(s,obj):
        s.obj=obj; f=h5py.File(ROOT/'hi'/obj/'calibration.h5')
        s.K={c:f[c+'_rgb_K'][:] for c in CAMS}; s.d={c:f[c+'_rgb_d'][:] for c in CAMS}; s.H={c:f[f'H_{c}_from_NP5'][:] for c in CAMS}
        s.T={a:h5py.File(ROOT/'x'/obj/'poses'/f'NP5_{a}_pose.h5')['H_table_from_reference_camera'][:] for a in ANGLES}
    def world2cam(s,c,a): return s.H[c]@np.linalg.inv(s.T[a])
    def image(s,c,a): return cv2.imread(str(ROOT/'hi'/s.obj/f'{c}_{a}.jpg'))[:,:,::-1]
    def mask(s,c,a):
        m=cv2.imread(str(ROOT/'hi'/s.obj/'masks'/f'{c}_{a}_mask.pbm'),0); return m<128
