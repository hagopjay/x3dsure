"""Scan + record -> an X3D twin made of named parts, standing on its turntable in the booth's own light.
python twin.py OBJ PLACE.npy LIGHTS.json OUTDIR [TEXTURE.jpg]  (texture given: the repaired twin)"""
import sys,json; sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__))); from ray import *; from pathlib import Path; from xml.sax.saxutils import escape
def drill_parts(C):
    u,c0=np.array([.8323,.554,.0207]),np.array([.0156,.0256,.1649]); u/=np.linalg.norm(u); side=np.cross([0,0,1],u); side/=np.linalg.norm(side); top=np.cross(u,side); s,w,h=(C-c0)@u,(C-c0)@side,(C-c0)@top; p=np.full(len(C),'Housing',dtype=object)
    p[h<-.034]='Handle'; p[(h<-.034)&(s>-.012)&(h>-.069)&(h<-.042)]='Trigger'; p[h<-.128]='Battery'; p[(h>-.036)&(s>.0140)]='Clutch'; p[(h>-.036)&(s>.034)]='Chuck'; p[(h>-.034)&(s>.0055)&(s<=.0140)]='Collar'
    b=(s>-.048)&(s<-.010)&(h>-.019)&(h<.006); p[b&(w>.018)]='BadgeLeft'; p[b&(w<-.018)]='BadgeRight'; l=(s>-.041)&(s<.004)&(h>-.159)&(h<-.142); p[l&(w>.02)]='LabelLeft'; p[l&(w<-.02)]='LabelRight'; return p
def bottle_parts(C):
    z=C[:,2]-C[:,2].min(); b=C[(z>.03)&(z<.12)]; c=(b.max(0)+b.min(0))/2; q=b-c; e=np.linalg.eigh(np.cov(q[:,:2].T))[1]; n=np.r_[e[:,0],0]; a=np.r_[e[:,1],0]; d,x=(C-c)@n,(C-c)@a; p=np.full(len(C),'Bottle',dtype=object); p[z>.148]='Cap'
    lab=(z>.012)&(z<.128)&(np.abs(x)<.041)&(np.abs(d)>.012); p[lab&(d>0)]='LabelA'; p[lab&(d<0)]='LabelB'; return p
SPEC={'035_power_drill':dict(parts=drill_parts,title='Cordless drill (YCB object 035)',mass=.895,name='power drill',tag='Drill',dens=(700,2800)),'006_mustard_bottle':dict(parts=bottle_parts,title='Mustard bottle (YCB object 006)',mass=.603,name='mustard bottle',tag='Mustard',dens=(850,1250))}
num=lambda a,d: ' '.join(map(str,np.ravel(a).tolist())) if d==0 else ' '.join(('%.*f'%(d,v)).rstrip('0').rstrip('.') if abs(v)>=.5*10**-d else '0' for v in np.ravel(a))
def ms(name,items,ref='',cf=''): return f'<MetadataSet name="{name}"'+(f' reference="{ref}"' if ref else '')+(f' containerField="{cf}"' if cf else '')+'>'+''.join(items)+'</MetadataSet>'
def m(name,v,ref=''):
    r=f' reference="{escape(ref)}"' if ref else ''
    if isinstance(v,str): return f'<MetadataString name="{name}"{r} containerField="value" value=\'"{escape(v)}"\'/>'
    return f'<MetadataDouble name="{name}"{r} containerField="value" value="{v:.6g}"/>'
def lights_xml(L):                                                    # booth frame is camera 5's frame; expressed later in the table's upright frame
    return ''.join(f'<DirectionalLight DEF="Lamp{i+1}" direction="{num(-np.array(d),4)}" intensity="{p:.4f}" color="1 1 1" ambientIntensity="0" global="true"/>' for i,(d,p) in enumerate(zip(L['dirs_up'],L['power'])) if p>1e-3)
def clean(V,F):
    """Drop triangles that enclose nothing: two corners in one place, or two triangles back to back. The skin stays closed."""
    _,w=np.unique(np.round(V*1e6).astype(np.int64),axis=0,return_inverse=True); t=w.ravel()[F]; keep=(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,2]!=t[:,0]); key=np.sort(t,1); _,g,n=np.unique(key,axis=0,return_inverse=True,return_counts=True); keep&=n[g.ravel()]==1; return keep
def build(O,S,L,out,tex=None,views=(),turn=True):
    out=Path(out); out.mkdir(parents=True,exist_ok=True); sp=SPEC[O]
    if tex is None: M=np.array(L['matrix']); t=np.clip(S.tex.astype(np.float32)/255@M[:,:3].T+M[:,3],0,1); cv2.imwrite(str(out/'surface.jpg'),(cv2.resize(t,(2048,2048),interpolation=cv2.INTER_AREA)*255+.5).astype(np.uint8)[:,:,::-1],[cv2.IMWRITE_JPEG_QUALITY,92])
    U=np.array([[1,0,0],[0,0,1],[0,-1,0.]]); V=S.W@U.T; N=S.N@U.T; z=np.linalg.norm(N,axis=1)<.5; N[z]=(V[z]-V.mean(0))/np.linalg.norm(V[z]-V.mean(0),axis=1,keepdims=True); keep=clean(V,S.F); part=sp['parts'](S.W[S.F].mean(1)); shapes=[]                           # X3D stands on y
    for k,n in enumerate(dict.fromkeys(sorted(part))):
        f=S.F[(part==n)&keep]; use,ix=np.unique(f,return_inverse=True); ix=ix.reshape(-1,3); ap='<Appearance DEF="Surface"><Material DEF="Paint" diffuseColor="1 1 1" specularColor="0 0 0" ambientIntensity="0"/><ImageTexture DEF="SurfaceImage" url=\'"surface.jpg"\'/></Appearance>' if k==0 else '<Appearance USE="Surface"/>'
        shapes.append(f'<Transform DEF="{n}"><Shape>{ap}<IndexedTriangleSet DEF="{n}Mesh" solid="true" index="{num(ix,0)}"><Coordinate DEF="{n}Points" point="{num(V[use],6)}"/><Normal vector="{num(N[use],3)}"/><TextureCoordinate point="{num(S.uv[use],5)}"/></IndexedTriangleSet></Shape></Transform>\n')
    vol=abs(S.m.volume); ext=V.max(0)-V.min(0); rec=ms('record',[m('name',sp['name'],'https://schema.org/name'),m('identifier','YCB '+O[:3],'https://schema.org/identifier'),m('mass',sp['mass'],'http://qudt.org/schema/qudt/Quantity kg; Calli et al. 2017'),m('volume',vol,'computed from the skin, m3'),m('densityLow',float(sp['dens'][0]),'kg/m3'),m('densityHigh',float(sp['dens'][1]),'kg/m3')],'https://www.ycbbenchmarks.com/','value')
    vp=''.join(f'<Viewpoint DEF="{n}" description="{n}" position="{num(p,5)}" orientation="{num(o,6)}" fieldOfView="{fov:.6f}" centerOfRotation="0 {ext[1]/2:.4f} 0"/>' for n,p,o,fov in views)
    move='<TimeSensor DEF="Clock" cycleInterval="24" loop="true"/><OrientationInterpolator DEF="Turner" key="0 0.25 0.5 0.75 1" keyValue="0 -1 0 0 0 -1 0 1.570796 0 -1 0 3.141593 0 -1 0 4.712389 0 -1 0 6.283185"/>' if turn else ''; route='<ROUTE fromNode="Clock" fromField="fraction_changed" toNode="Turner" toField="set_fraction"/><ROUTE fromNode="Turner" fromField="value_changed" toNode="Turntable" toField="set_rotation"/>' if turn else ''
    x=f'''<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE X3D PUBLIC "ISO//Web3D//DTD X3D 4.0//EN" "https://www.web3d.org/specifications/x3d-4.0.dtd">
<X3D profile="Interchange" version="4.0" xmlns:xsd="http://www.w3.org/2001/XMLSchema-instance" xsd:noNamespaceSchemaLocation="https://www.web3d.org/specifications/x3d-4.0.xsd">
<head><component name="Lighting" level="1"/><component name="Navigation" level="2"/>
<meta name="title" content="{sp['tag']}.x3d"/><meta name="description" content="{sp['title']}: surface scan with named parts, turning in the light of the photo booth"/><meta name="creator" content="YCB Object and Model Set (Calli, Singh, Walsman, Srinivasa, Abbeel, Dollar); X3D twin generated by x3dsure"/><meta name="license" content="https://creativecommons.org/licenses/by/4.0/"/><meta name="reference" content="https://registry.opendata.aws/ycb-benchmarks/"/><meta name="generator" content="x3dsure twin builder"/></head>
<Scene>
<WorldInfo title="{sp['title']}" info='"Geometry and print: Google scan in the YCB set, CC BY 4.0"'>{ms('object',[rec],'https://schema.org/Product','metadata')}</WorldInfo>
<NavigationInfo type='"EXAMINE" "ANY"' headlight="false"/><Background skyColor="0 0 0"/>{vp}
<Group DEF="Booth">{lights_xml(L)}</Group>
<Transform DEF="Turntable">
{''.join(shapes)}</Transform>
{move}{route}
</Scene></X3D>
'''
    (out/'scene.x3d').write_text(x); return part,ext,vol
