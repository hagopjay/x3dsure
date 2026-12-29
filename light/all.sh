# all.sh OBJ PREFIX : everything after training, for one object
cd ${COURT:-.}; export OMP_NUM_THREADS=2; O=$1; P=$2; set -e
[ -f $P.placed ] || { python ${LIGHT:-light}/place.py $O 3 ${P}_W.npy; touch $P.placed; }
python ${LIGHT:-light}/lights.py $O 3 ${P}_W.npy | tail -14
python ${LIGHT:-light}/make.py $O 3 ${P}_W.npy
python ${LIGHT:-light}/doubt.py out/${O}_3.npz $P
python ${LIGHT:-light}/truth.py $O 3 $P
mkdir -p twin/$O/mended; python ${LIGHT:-light}/bake.py $O 3 ${P}_W.npy twin/$O/mended/surface.jpg
sed -e 's/surface scan with named parts/surface scan with named parts and the print of the photographed object/' -e 's/Geometry and print: Google scan in the YCB set, CC BY 4.0/Geometry: Google scan. Print: 300 photographs of the turntable rig. Both from the YCB set, CC BY 4.0/' twin/$O/scanned/scene.x3d > twin/$O/mended/scene.x3d
echo done
