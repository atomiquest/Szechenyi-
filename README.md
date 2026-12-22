# Széchenyi after sunset

A first-person walk through the outdoor pools of Budapest's Széchenyi Bath at blue hour, in the browser. Floodlights shine
through the steam over the hot water. The statue, a lamp post, the bars of a railing and you yourself throw shadows into the
air, and you can walk right through them.

**[Open the courtyard](https://atomiquest.github.io/Szechenyi-/)**

![The statue's shadow hangs in the steam between the floodlight and the visitor](docs/shadow-in-the-steam.jpg)

| ![Leda by floodlight](docs/leda-by-floodlight.jpg) | ![Venus on the wall](docs/venus-on-the-wall.jpg) | ![In the water](docs/in-the-water.jpg) |
| :---: | :---: | :---: |
| Leda by floodlight | Venus on the wall | In the water |

## Run it

The page is plain HTML and JavaScript, so there is nothing to build. It does need a web server, because browsers do not load
ES modules from `file://`. Any static server will do:

```bash
python3 -m http.server 8000 --directory site
```

Then open <http://localhost:8000>. If the page stays blank on Windows, the system sends scripts with the wrong type; use
`python tools/serve.py` instead.

The first visit loads about 40 MB. three.js comes from jsDelivr and two typefaces come from Google Fonts; everything else is in
`site/`.

**Browser.** WebGL 2 is required. The page is developed and tested in Chromium (Chrome, Edge). Firefox 115 and Safari 16.4 or
newer have everything it uses, but nobody has tried them yet.

## Controls

| Key | What it does |
| --- | --- |
| <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | walk |
| Mouse | look around |
| Right mouse button | look closer |
| <kbd>Shift</kbd> | walk faster |
| <kbd>E</kbd> | get into the water and out again (near a pool) |
| <kbd>F</kbd> | raise your arms; your shadow in the steam does the same |
| <kbd>1</kbd> to <kbd>6</kbd> | places in the courtyard |
| <kbd>L</kbd> | panel: steam, wind, each floodlight, exposure, picture quality |
| <kbd>H</kbd> | show the controls |
| <kbd>M</kbd> | sound on or off |
| <kbd>Esc</kbd> | free the mouse; a click on the picture takes it back |

On a touch screen, drag on the left half to walk and on the right half to look around.

## Laptops with two graphics cards

Windows often gives a browser the weak graphics chip inside the processor. To use the real card, open Settings > System >
Display > Graphics, choose the browser, then Options > High performance, and restart the browser. The page tells you when it
runs on a built-in chip. Picture quality can be changed in the panel (<kbd>L</kbd>).

## How it works

**One light for everything.** Six floodlights have shadow maps. A 3D grid holds the light of lamps, windows and sky. Surfaces,
water and steam call the same GLSL functions (`js/lighting.js`), so the shadow of a statue on the ground and its shadow in the
air always agree.

**Steam.** For each pixel a ray marches through drifting 3D noise (`js/fog.js`). Every step asks the shadow maps whether the
floodlight gets there. Where a statue or a bar is in the way, a dark shaft remains in the glowing steam. The pass runs at a
lower resolution and is smoothed with the frames before it.

**Water.** The surface mixes a mirror image of the courtyard with a view into the pool (`js/water.js`). The basins are not
models: the shader follows the refracted ray to the tiles and adds the caustics. Rings spread around whoever moves in the water.

**Ray tracing.** The next version, in progress. The whole courtyard, about half a million triangles, is sorted into a tree of
boxes (BVH) and stored in a texture. A fragment shader walks through it, without any extension, for reflections, bounced light
and soft shadows of the near floodlights. Needs a strong graphics card and can be switched off.

**Baked light.** Light that never changes is computed beforehand and stored in lightmaps for the ground and the walls.

**Models and textures.** Apart from the scanned statues, nothing was modelled or painted by hand. Python scripts build the
architecture and the props in Blender, and scripts in C and NumPy compute the textures. See
[build/README.md](build/README.md).

## What is where

```
site/     the page itself; only this folder is published
  js/       main.js puts the parts together: world.js (models, materials), lighting.js, fog.js, water.js,
            post.js (exposure, bloom), controls.js, audio.js, ui.js, scene_data.js (places, people, objects)
  tex/      textures, lightmaps, noise
  assets/   models, packed as JSON, and the maps of the statues
build/    the scripts that make every model, texture and lightmap
tools/    local server, screenshots, checks
docs/     pictures for this page
```

`.github/workflows/pages.yml` publishes `site/` with GitHub Pages whenever it changes on `main`. It has to be switched on
once: Settings > Pages > Source: GitHub Actions.

## Credits and licences

| What | From | Licence |
| --- | --- | --- |
| Statues: scans of a nymph, Penelope and Hermes, also used for the figure of Leda | [Three D Scans](https://threedscans.com/) by Oliver Laric, in the [reduced versions](https://github.com/keijiro/ThreeDScans) by Keijiro Takahashi | not copyrighted, free to use |
| [three.js](https://threejs.org/) r180, loaded from jsDelivr | three.js authors | MIT |
| Typefaces [Forum](https://fonts.google.com/specimen/Forum) and [Golos Text](https://fonts.google.com/specimen/Golos+Text) | Google Fonts | SIL Open Font License 1.1 |

All other textures were computed for this project by the scripts in `build/tex`.

The model follows the real bath (Győző Czigler, 1913; Imre Francsek, 1927) but simplifies it. This is a private project without
any connection to the bath.

The project itself has no licence yet.
