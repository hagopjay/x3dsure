"""Plant one fault at a time in a scene that passes, and see which witness speaks. python faults.py FOLDER LIGHT.npz OUT.json [part to paint]"""
import sys,re,json,shutil,tempfile,time; import cv2,numpy as np; from pathlib import Path; from concurrent.futures import ProcessPoolExecutor
src,light,out=Path(sys.argv[1]),sys.argv[2],sys.argv[3]; X=(src/'scene.x3d').read_text(); img=cv2.imread(str(src/'surface.jpg')); scan=Path(sys.argv[4]) if len(sys.argv)>4 else None
part=sorted(set(re.findall(r'<Transform DEF="(\w+)"><Shape',X))); small=min(part,key=lambda p:len(re.search(rf'<Transform DEF="{p}"><Shape>.*?</Transform>',X,re.S).group(0))); big=max(part,key=lambda p:len(re.search(rf'<Transform DEF="{p}"><Shape>.*?</Transform>',X,re.S).group(0))); top='Cap' if 'Cap' in part else 'Chuck'
def tri(s,p,f): m=re.search(rf'DEF="{p}Mesh"[^>]*? index="([^"]*)"',s); a=m.group(1).split(); a=f(a); return s[:m.start(1)]+' '.join(a)+s[m.end(1):]
G=lambda f:(lambda a: np.clip(f(a.astype(np.float32)/255),0,1)*255)
def rep(a,b,n=1):
    def g(s,i): assert a in s,a; return s.replace(a,b,n),i
    return g
B={ # name: (what somebody did, edit)
 'inches':('exported in the wrong unit: 4 % too large',rep('<Transform DEF="Turntable"','<Transform DEF="Turntable" scale="1.04 1.04 1.04"')),
 'grams':('the mass was typed in grams',lambda s,i:(re.sub(r'(name="mass"[^>]*value=")([\d.]+)',lambda m:m.group(1)+f'{float(m.group(2))*1000:g}',s),i)),
 'mirror':('the picture was mirrored',lambda s,i:(s,i[:,::-1])),
 'print':('the print of another edition: what the public set really holds',(lambda s,i:(s,cv2.imread(str(scan/'surface.jpg')))) if scan else None),
 'gamma':('the picture went through the display curve twice',lambda s,i:(s,G(lambda a:a**(1/2.2))(i))),
 'bgr':('red and blue were swapped',lambda s,i:(s,i[:,:,::-1])),
 'turned':('one triangle turned inside out',lambda s,i:(tri(s,big,lambda a:[a[1],a[0]]+a[2:]),i)),
 'hole':('one triangle lost',lambda s,i:(tri(s,big,lambda a:a[3:]),i)),
 'moved':(f'{top} moved up by 6 mm',rep(f'<Transform DEF="{top}">',f'<Transform DEF="{top}" translation="0 0.006 0">')),
 'lost':(f'{small} left out',lambda s,i:(re.sub(rf'<Transform DEF="{small}">.*?</Transform>','',s,flags=re.S),i)),
 'spelling':('a field misspelled',rep('intensity="','intensty="')),
 'nameless':('a USE that points nowhere',rep('<Appearance USE="Surface"/>','<Appearance USE="Surfaces"/>')),
 'licence':('the licence was dropped',lambda s,i:(re.sub(r'<meta name="license"[^>]*/>','',s),i)),
 'backwards':('the turntable turns the other way',lambda s,i:(s.replace('0 -1 0 ','0 1 0 '),i)),
 'still':('the wire to the turntable was cut',lambda s,i:(re.sub(r'<ROUTE fromNode="Clock"[^>]*/>','',s),i)),
 'lamps':('the lamps point the other way',lambda s,i:(re.sub(r'direction="([^"]*)"',lambda m:'direction="'+' '.join(f'{-float(v):g}' for v in m.group(1).split())+'"',s),i)),
}
H={ # harmless: must still pass
 'spaces':('comments and line breaks',lambda s,i:(s.replace('<Transform DEF="','<!-- part -->\n   <Transform DEF="'),i)),
 'names':('a part got another name',lambda s,i:(s.replace(f'DEF="{small}Points"','DEF="SomePoints"'),i)),
 'jpeg':('the picture was saved again at quality 80',lambda s,i:(s,cv2.imdecode(cv2.imencode('.jpg',i,[cv2.IMWRITE_JPEG_QUALITY,80])[1],1))),
 'half':('the picture at half the size',lambda s,i:(s,cv2.resize(i,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA))),
 'title':('another title',lambda s,i:(re.sub(r'(<meta name="title" content=")[^"]*',r'\1Another title',s),i)),
 'extra':('one more Viewpoint',rep('<Viewpoint DEF="Photo1"','<Viewpoint DEF="Mine" description="Mine" position="0 0.1 0.8"/><Viewpoint DEF="Photo1"')),
}
def run(a):
    n,kind=a; from x3dsure.court import judge
    if n=='untouched': what,(s,i)='nothing',(X,img)
    else: what,f=(B if kind=='fault' else H)[n]; s,i=f(X,img)
    d=Path(tempfile.mkdtemp()); (d/'scene.x3d').write_text(s); cv2.imwrite(str(d/'surface.jpg'),i,[cv2.IMWRITE_JPEG_QUALITY,95]); j=judge(d/'scene.x3d',light); shutil.rmtree(d)
    g=lambda q:[e.name for e in j.exhibits if e.needed and e.verdict.value==q]
    return dict(name=n,kind=kind,what=what,verdict=j.status.value,words=str((j.by('words') or 0).value),numbers=j.by('numbers').value,light=j.by('light').value,failed=g('fail'),unknown=g('unknown'),lean=bool(j.lean),seconds=round(j.seconds,1),findings=[f'{a}: {b}' for a,b in j.findings][:4])
if __name__=='__main__':
    J=[('untouched','control')]+[(n,'fault') for n in B if B[n][1]]+[(n,'harmless') for n in H]
    with ProcessPoolExecutor(3) as ex: R=list(ex.map(run,J))
    json.dump(R,open(out,'w'),indent=1)
    for r in R: print(f"{r['kind']:<9}{r['name']:<10}{r['verdict']:<8} words {r['words']:<8} numbers {r['numbers']:<8} light {r['light']:<8} {', '.join(x.replace('light:','').replace('numbers:','') for x in r['failed'])[:80]}")
