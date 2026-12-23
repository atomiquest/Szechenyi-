#!/bin/bash
# New pictures for the README, 1180 x 885 (the first one 1180 x 800):   tools/screenshots.sh [quality=high] [frames=40]
# Three of the page's own viewpoints and one free view, drawn once everything has arrived (full textures, people, ornaments).
# The processor draws them, which takes some minutes and about 3 GB of memory.
set -euo pipefail
cd "$(dirname "$0")/.."
quality=${1:-high}; frames=${2:-40}; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT; args=()
while read -r view name; do                    # view: number in VIEWS of js/scene_data.js, or eye and target
  args+=(--js "$view" --out "$tmp/$name.png")
done < <(sed "s/FRAMES/$frames/" <<'LIST'
place(3,FRAMES) your-shadow-in-the-steam
place(0,FRAMES) leda-by-floodlight
place(2,FRAMES) shadow-of-the-railing
shot([4,0.25,-2.5],[0,3.2,-12],FRAMES) venus-on-the-wall
LIST
)
python3 tools/shot.py --query "?test=1&q=$quality" --w 1180 --h 885 --wait "$(cat <<'JS'
(() => {
  if (!window.READY) return false;
  while (APP.loader.sharpen(APP.renderer));                     // puts the full pictures in place: with ?test=1 no loop runs that does it
  if (!window.SHARP || APP.loader.sharp.length) return false;
  if (!window.place) import('./js/scene_data.js').then(m => { window.place = (i, n) => shot(m.VIEWS[i].pos, m.VIEWS[i].look, n); });
  return !!window.place;
})()
JS
)" --timeout 1800 "${args[@]}"
python3 - "$tmp" "${OUT:-docs}" <<'PY'
import glob, os, sys
from PIL import Image
for f in sorted(glob.glob(sys.argv[1] + '/*.png')):
    name = os.path.basename(f)[:-4]; im = Image.open(f).convert('RGB')
    if name.startswith('your-shadow'):
        im = im.crop((0, 60, im.width, 60 + 800))
    out = f'{sys.argv[2]}/{name}.jpg'
    im.save(out, quality=88, optimize=True, progressive=True, subsampling=0); print(out, im.size, os.path.getsize(out) // 1000, 'kB')
PY
