# remend.sh OBJ PREFIX GAIN : print from the photographs, with room for white, and the lamps raised by the same gain
cd ${COURT:-.}; O=$1; python ${LIGHT:-light}/bake.py $O 3 ${2}_W.npy twin/$O/mended/surface.jpg $3
sed -e 's/surface scan with named parts/surface scan with named parts and the print of the photographed object/' -e 's/Geometry and print: Google scan in the YCB set, CC BY 4.0/Geometry: Google scan. Print: 300 photographs of the turntable rig. Both from the YCB set, CC BY 4.0/' twin/$O/scanned/scene.x3d > twin/$O/mended/scene.x3d
python3 - "$O" "$3" <<'P'
import re,sys; p=f'twin/{sys.argv[1]}/mended/scene.x3d'; s=open(p).read(); g=float(sys.argv[2]); s=re.sub(r'(<DirectionalLight DEF="Lamp\d"[^>]*? intensity=")([\d.]+)',lambda m:m.group(1)+f'{min(1,float(m.group(2))*g):.4f}',s); open(p,'w').write(s); print(re.findall(r'intensity="([\d.]+)"',s))
P
