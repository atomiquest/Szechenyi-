#!/bin/bash
# Builds everything: figures -> atlas + raw model -> meshopt compression -> JSON wrapper (same tool chain as build/pack.sh)
cd "$(dirname "$0")/../.." && python3 build/people/pack.py "$@" || exit 1
npx gltf-transform meshopt build/people/cache/people_raw.glb site/assets/people.glb --level high --quantize-position 14 --quantize-normal 10 --quantize-texcoord 15 --quantize-color 8 2>&1 | tail -2
python3 - <<'P'
import base64,json,os
R='site/assets/'; b=open(R+'people.glb','rb').read(); open(R+'people.glb.json','w').write(json.dumps({'format':'glb','encoding':'base64','data':base64.b64encode(b).decode()})); print('people.glb',len(b)//1000,'kB ->',os.path.getsize(R+'people.glb.json')//1000,'kB')
P
