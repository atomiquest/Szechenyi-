#!/bin/bash
# Rebuilds site/assets/rt.json from what the page shows right now (world.js, layout.js, scene_data.js and the models in
# site/assets). About 15 s. Run it after the layout, props or people have changed.   build.sh [verbose]
set -e
cd "$(dirname "$0")"; C=${RT_CACHE:-/tmp/rtbuild}/; mkdir -p "$C"; export NODE_NO_WARNINGS=1; [ "$1" ] && export VERBOSE=1
gcc -O3 -march=native -fopenmp -w -o "$C/bvh" bvh.c -lm; gcc -O3 -march=native -w -o "$C/trace" trace.c -lm
node scene.mjs "$C"; "$C/bvh" "$C/soup.bin" "$C/tree.bin" 24 3 -65.536 -1.0 -56 -0.15 0.002; node pack.mjs "$C" "$C/rt.json"
"$C/trace" "$C/tex.bin" 240 100 | sed -n '1p;/mean/,$p'
mv "$C/rt.json" ../../site/assets/rt.json; ls -la ../../site/assets/rt.json
