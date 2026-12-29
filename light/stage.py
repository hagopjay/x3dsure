"""Freeze a scene at the eight turns of the check, with the five check cameras as Viewpoints, so that any engine can be photographed.
python stage.py SCENE.x3d LIGHT.npz -> stage-000.x3d ... beside the scene, and stage.json"""
import sys,re,json; import numpy as np; from pathlib import Path; from scipy.spatial.transform import Rotation as R
src=Path(sys.argv[1]); a=json.loads(str(np.load(sys.argv[2])['about'])); s=src.read_text(); s=re.sub(r'<Viewpoint DEF="Photo\d"[^>]*/>','',s); s=re.sub(r'<TimeSensor DEF="Clock"','<TimeSensor DEF="Clock" enabled="false"',s); s=re.sub(r'<ROUTE [^>]*/>','',s); s=s.replace('<NavigationInfo type=','<NavigationInfo transitionType=\'"TELEPORT"\' type='); num=lambda v: ' '.join(f'{x:.7g}' for x in v); vp={}; turns={}
for v in a['views']:
    c,t=v['name'].split('-'); P=np.array(v['pose']); W=np.linalg.inv(P); q=R.from_matrix(W[:3,:3]@np.diag([1,-1,-1.])).as_rotvec(); th=np.linalg.norm(q); vp[c]=f'<Viewpoint DEF="{c}" description="{c}" position="{num(W[:3,3])}" orientation="{num(np.r_[q/th,th])}" fieldOfView="{2*np.arctan(v["size"]/2/v["K"][0][0]):.8f}" nearDistance="0.05" farDistance="5"/>'; turns[t]=v['turn']
i=s.index('<Group DEF="Booth">'); s=s[:i]+''.join(vp.values())+'\n'+s[i:]
for t,w in turns.items(): (src.parent/f'stage-{t}.x3d').write_text(s.replace('<Transform DEF="Turntable"',f'<Transform DEF="Turntable" rotation="0 1 0 {w:.7f}"'))
(src.parent/'stage.json').write_text(json.dumps(dict(size=a['views'][0]['size'],turns=list(turns),cameras=list(vp))))
