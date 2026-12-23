#!/bin/bash
# Builds everything: figures -> atlas + raw model -> meshopt compression -> JSON wrapper (same tool chain as build/pack.sh)
cd "$(dirname "$0")/../.." && python3 build/people/pack.py "$@" || exit 1
[ "${SLIM:-0}" = 1 ] && Q="12 8 13 8" || Q="14 10 15 8"; set -- $Q
IN=build/people/cache/people_raw.glb; if [ "${SLIM:-0}" = 1 ]; then node build/people/drop.mjs $IN build/people/cache/people_slim.glb m6 && IN=build/people/cache/people_slim.glb; fi      # SLIM=1: small first release, without m6
npx gltf-transform meshopt $IN site/assets/people.glb --level high --quantize-position $1 --quantize-normal $2 --quantize-texcoord $3 --quantize-color $4 2>&1 | tail -2
python3 - <<'P'
import base64,json,os
R='site/assets/'; b=open(R+'people.glb','rb').read(); open(R+'people.glb.json','w').write(json.dumps({'format':'glb','encoding':'base64','data':base64.b64encode(b).decode()})); print('people.glb',len(b)//1000,'kB ->',os.path.getsize(R+'people.glb.json')//1000,'kB')
P
