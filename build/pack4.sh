#!/bin/bash
# pack4.sh [arch|props|all]: models of the true plan -> site/assets/*_v4*.json
cd "$(dirname "$0")/.."; w=${1:-all}; T=/tmp/pack4; mkdir -p $T; G="npx gltf-transform meshopt"; export NODE_NO_WARNINGS=1
# repeated pieces of the arcade side (columns, balusters, windows): when the walls come without them they are added to the props, and then both files belong together
P=build/props/v3/props_v3.glb; if [ "$(python3 build/arch/v3_fr/wire.py)" = 1 ]; then w=all; python3 build/arch/v3_fr/fr_props.py join $P $T/props_in.glb || exit 1; P=$T/props_in.glb; fi
if [ $w != props ]; then
  node build/splitarch.mjs build/bake/arch_raw.glb $T/base.glb $T/fine.glb | grep -v prune || exit 1
  for f in base fine; do $G $T/$f.glb $T/$f.m.glb --level high --quantize-position 16 --quantize-normal 9 --quantize-texcoord 16 2>&1 | tail -1; done
  python3 build/tojson4.py $T/base.m.glb site/assets/arch_v4.glb.json $T/fine.m.glb site/assets/arch_v4_fine.glb.json; python3 -c "
import json; c=json.load(open('build/arch/colliders.json')); json.dump(c,open('site/assets/colliders_v4.json','w'),separators=(',',':')); print('colliders',{k:len(v) for k,v in c.items()})"
fi
if [ $w != arch ]; then
  for k in first more; do node build/weld.mjs $P $T/props_$k.glb build/props_first.json $k | grep -v prune; $G $T/props_$k.glb $T/props_$k.m.glb --level high --quantize-position 14 --quantize-normal 9 --quantize-texcoord 14 2>&1 | tail -1; done
  python3 build/tojson4.py $T/props_first.m.glb site/assets/props_v4.glb.json $T/props_more.m.glb site/assets/props_v4_more.glb.json; cp build/props/v3/signs.webp site/tex/signs.webp
fi
