#!/bin/bash
# Rebuilds the traced scene from what the page shows right now (world.js, layout.js, scene_data.js and the models in site/assets).
# About 3 minutes. Run it after the layout, props or people have changed.
#   build/rt/build.sh 4      plan 4 -> site/assets/rt_v4.json (the name comes from layout.files.rt)
#   build/rt/build.sh 1      plan 1 -> site/assets/rt.json
# RT_OUT=name.json writes to another file. VERBOSE=1 lists every part.
set -e
cd "$(dirname "$0")"; export PLAN=${1:-${PLAN:-1}} NODE_NO_WARNINGS=1; C=${RT_CACHE:-/tmp/rtbuild$PLAN}/; mkdir -p "$C"
OUT=../../site/assets/${RT_OUT:-$(node -e "globalThis.BATH_PLAN = '$PLAN'; import('$PWD/../../site/js/layout.js').then(m => console.log((m.default.files?.rt || 'assets/rt.json').split('/').pop()))")}
gcc -O3 -march=native -fopenmp -w -o "$C/bvh" bvh.c -lm; gcc -O3 -march=native -w -o "$C/trace" trace.c -lm
node scene.mjs "$C"
"$C/bvh" "$C/soup.bin" "$C/tree.bin" 24 3 "$C/place.bin"; node pack.mjs "$C" "$C/rt.json"
mkdir -p "$C/all"; cp "$C"/soup.* "$C/all/"; "$C/bvh" "$C/soup.bin" "$C/all/tree.bin" 24 0 > /dev/null; node pack.mjs "$C/all/" "$C/all/rt.json" > /dev/null
"$C/trace" "$C/place.bin" "$C/tex.bin" 240 100 | sed -n '1p;/mean/,$p'; "$C/trace" "$C/place.bin" "$C/tex.bin" cmp "$C/all/tex.bin"              # stops here when culling has torn holes
mv "$C/rt.json" "$OUT"; ls -la "$OUT"
