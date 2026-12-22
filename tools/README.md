# Tools

| Script | Use |
| --- | --- |
| `serve.py [port]` | web server for `site/`, <http://127.0.0.1:8000/> |
| `verify.py` | loads the page once in headless Chromium, below a sub-path as on GitHub Pages; lists missing files, errors, and files that were never asked for |
| `check.py` | looks through everything git would commit: private data, stray pictures, absolute paths, file sizes |
| `screenshots.sh [quality] [frames]` | new pictures for the README, see below |
| `shot.py` | pictures of any viewpoint |
| `live.py "?test=1&q=low" 960 540` | keeps a page open; every `/tmp/live/NAME.js` that appears is run in it, and `NAME.png` and `NAME.txt` hold the result |
| `flow.py`, `flow_fps.py` | click through the page like a visitor: title, keys, panel, phone; mouse look with and without pointer lock |
| `walkmap.py` | map of the ground a visitor can stand on, and the narrowest places |
| `sync.sh` | copies the page and the build scripts from the working tree into this repository |

They need Node 20 or newer and Python with Playwright:

```bash
npm ci
pip install playwright pillow numpy opencv-python-headless
playwright install chromium
```

`npm ci` also puts three.js into `node_modules/`; the test scripts use that copy instead of the network.

## Pictures for the README

```bash
tools/screenshots.sh           # quality high, 40 frames per picture
tools/screenshots.sh max 80
```

This renders four of the page's own viewpoints at 1280 x 720 and replaces the files in `docs/`. Without a graphics card it takes
some minutes. Any other view:

```bash
python3 tools/shot.py --query "?test=1&q=high" --w 1280 --h 720 --js "shot([10,1.68,13],[-2.5,5,-15],40)" --out a.png
```

`shot(eye, target, frames)` exists only with `?test=1`. Coordinates are metres, y is up.
