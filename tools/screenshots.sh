#!/bin/bash
# New pictures for the README: four of the page's own viewpoints at 1280 x 720.   tools/screenshots.sh [quality=high] [frames=40]
set -euo pipefail
cd "$(dirname "$0")/.."
quality=${1:-high}; frames=${2:-40}; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; args=()
while read -r view name; do
  args+=(--js "import('./js/scene_data.js').then(m => { const v = m.VIEWS[$view]; shot(v.pos, v.look, $frames); })" --out "$tmp/$name.png")
done <<'LIST'
0 leda-by-floodlight
1 shadow-in-the-steam
4 venus-on-the-wall
5 in-the-water
LIST
python3 tools/shot.py --query "?test=1&q=$quality" --w "${WIDTH:-1280}" --h "${HEIGHT:-720}" --timeout 1800 "${args[@]}"
python3 - "$tmp" "${OUT:-docs}" <<'PY'
import glob, os, sys
from PIL import Image
for f in sorted(glob.glob(sys.argv[1] + '/*.png')):
    out = f'{sys.argv[2]}/{os.path.basename(f)[:-4]}.jpg'
    Image.open(f).convert('RGB').save(out, quality=90, optimize=True, progressive=True, subsampling=0); print(out, os.path.getsize(out) // 1000, 'kB')
PY
