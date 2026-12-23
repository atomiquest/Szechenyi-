#!/bin/bash
# The guests of cast.py (cache/people_raw.glb, made by pack.py) and those of crowd_cast.py in one model. Textures are not touched.
# d2 and d5 were caught in mid-stride; people who really walk (walkers.js) have taken their places.   OUT=file.glb.json for a trial
set -e; cd "$(dirname "$0")/../.."; C=build/people/cache; OUT=${OUT:-site/assets/people.glb.json}
python3 build/people/crowd_build.py "$@"; node build/people/crowd_pack.mjs $C/people_raw.glb $C/crowd_raw.glb $C/people_all.glb d2,d5
npx gltf-transform meshopt $C/people_all.glb $C/people_all_m.glb --level high --quantize-position 12 --quantize-normal 8 --quantize-texcoord 13 --quantize-color 8 2>&1 | tail -1
python3 - "$C/people_all_m.glb" "$OUT" <<'P'
import base64,json,os,sys
b=open(sys.argv[1],'rb').read(); t=sys.argv[2]+'.tmp'; open(t,'w').write(json.dumps({'format':'glb','encoding':'base64','data':base64.b64encode(b).decode()})); os.replace(t,sys.argv[2]); print(sys.argv[2],len(b)//1000,'kB ->',os.path.getsize(sys.argv[2])//1000,'kB')
P
