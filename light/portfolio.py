"""Every scene of the project's public demos through the court (words and numbers; none of them claims to show one real thing). python portfolio.py ROOT OUT.json START STEP"""
import sys,json,time,signal; from pathlib import Path; from x3dsure.court import judge
root=Path(sys.argv[1]); F=sorted(root.rglob('*.x3d')); F=F[int(sys.argv[3])::int(sys.argv[4])]; R=[]
class Late(Exception): pass
def bell(*a): raise Late()
signal.signal(signal.SIGPROF,bell)
for f in F:
    r=dict(file=str(f.relative_to(root)),bytes=f.stat().st_size)
    try:
        signal.setitimer(signal.ITIMER_PROF,12); j=judge(f,played=False); signal.setitimer(signal.ITIMER_PROF,0); r.update(verdict=j.status.value,words=j.by('words').value,numbers=j.by('numbers').value,failed=[e.name for e in j.exhibits if e.needed and e.verdict.value=='fail'],unknown=[e.name for e in j.exhibits if e.needed and e.verdict.value=='unknown'],findings=[f'{a}: {str(b)[:200]}' for a,b in j.findings][:6],seconds=round(j.seconds,2))
    except Late: r.update(verdict='unknown',words='unknown',numbers='unknown',failed=[],unknown=['time'],findings=['ran out of 12 seconds of computing'])
    except Exception as e: signal.setitimer(signal.ITIMER_PROF,0); r.update(verdict='unknown',words='unknown',numbers='unknown',failed=[],unknown=['crash'],findings=[f'{type(e).__name__}: {str(e)[:200]}'])
    R.append(r); json.dump(R,open(sys.argv[2],'w'))
