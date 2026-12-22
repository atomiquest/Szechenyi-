#!/bin/bash
# Rebuilds every texture in site/tex (about 2 minutes; add 'windows' to re-render the interiors with Cycles, about 10 more)
set -e; cd "$(dirname "$0")"; F="-O3 -march=native -ffast-math -fopenmp"
gcc $F -shared -fPIC texlib.c -o libtex.so -lm; gcc $F -shared -fPIC preview.c -o libprev.so -lm; gcc $F -shared -fPIC caustic.c -o libcaustic.so -lm
gcc $F vol.c -o vol -lm; gcc $F blue.c -o blue -lm
for m in cobble plaster stone_light granite tiles stone_grey marble metal water; do python3 m_$m.py; done
./vol ../../site/tex; ./blue bluenoise.raw; python3 m_vol.py
python3 m_window.py ${1:+render}; python3 check.py
