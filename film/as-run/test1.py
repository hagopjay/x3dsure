import scene as S,time,sys
s=S.clear(); O=S.load(open('out/room-seven-faults.x3d').read()); M=S.Moves(O); M.arm(1.2); M.roll(.7); S.studio(); S.quality(1600,900,32)
S.cam((5.4,2.55,5.6),(.35,.85,-.2),28); t=time.time(); S.shot('/tmp/t1.png'); print('T',time.time()-t); M.arm(1.4); t=time.time(); S.shot('/tmp/t2.png'); print('T',time.time()-t)
