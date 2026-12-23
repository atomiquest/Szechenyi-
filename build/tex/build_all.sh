#!/bin/bash
# Rebuilds the textures in site/tex. Everything is computed: no photograph goes in.
# Add 'windows' to render the rooms behind the windows again with Cycles (about 10 minutes more).
set -e; cd "$(dirname "$0")"; mkdir -p prev win; F="-O3 -march=native -ffast-math -fopenmp"
gcc $F -shared -fPIC texlib.c -o libtex.so -lm; gcc $F -shared -fPIC preview.c -o libprev.so -lm; gcc $F -shared -fPIC caustic.c -o libcaustic.so -lm; gcc $F -shared -fPIC wx.c -o libwx.so -lm
gcc $F vol.c -o vol -lm; gcc $F blue.c -o blue -lm
for m in pave granite2 plas lime layers tiles marble metal water sky; do python3 m_$m.py; done
./vol ../../site/tex; ./blue bluenoise.raw; python3 m_vol.py
if [ "$1" = windows ]; then python3 m_window2.py render 0,1,2,3,4,5,6,7,8 16; fi; python3 m_window2.py
python3 m_wx.py cast                 # weathering masks: needs the finished model (build/bake/arch_raw.glb)
