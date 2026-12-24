# Széchenyi after sunset

A first-person walk through the outdoor pools of Budapest's Széchenyi Bath at blue hour, in the browser. Floodlights shine
through the steam over the hot water. The statue, a lamp post, the bars of a railing and you yourself throw shadows into the
air, and you can walk right through them.

**[Open the courtyard](https://atomiquest.github.io/Szechenyi/)**

![The view from the water at the start: a twin lamp stands before a floodlight, and its post and arms draw dark lines through the glowing steam](docs/a-lamp-in-the-steam.jpg)

You start in the warm water at 16:20, facing this lamp post.

| ![The statue of Leda on her fountain, a floodlight glows in the steam behind her](docs/leda-by-floodlight.jpg) | ![Dark stripes hang in the steam where the bars of the railing block the light](docs/shadow-of-the-railing.jpg) | ![Your own shadow stands in the steam above the pool, taller than the houses](docs/your-shadow-in-the-steam.jpg) |
| :---: | :---: | :---: |
| Leda by floodlight | The railing's shadow in the steam | Your own shadow |

| ![Leda stands on her fountain before a floodlight; her shadow hangs above her as a dark wedge in the glowing steam](docs/shadow-in-the-steam.jpg) | ![Venus and her companions on the cascade of the swimming pool, before the round yellow wall](docs/venus-on-the-wall.jpg) |
| :---: | :---: |
| Leda's shadow in the steam | Venus on the cascade |

All pictures were rendered by the page itself.

## Run it

The page is plain HTML and JavaScript, so there is nothing to build. It does need a web server, because browsers do not load
ES modules from `file://`. Any static server will do:

```bash
python3 -m http.server 8000 --directory site
```

Then open <http://localhost:8000>. If the page stays blank on Windows, the system sends scripts with the wrong type; use
`python tools/serve.py` instead.

The courtyard opens after about 13 MB (7 MB from a server that compresses). Statues, finer textures and small ornaments
follow in the background, about 38 MB; ray tracing needs 6 MB more, the light of other times of day 3 MB. three.js comes from jsDelivr and two typefaces come from
Google Fonts; everything else is in `site/`.

**Browser.** WebGL 2 is required. The page is developed and tested in Chromium (Chrome, Edge). Firefox 115 and Safari 16.4 or
newer have everything it uses, but nobody has tried them yet.

## Controls

| Key | What it does |
| --- | --- |
| <kbd>W</kbd> <kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd> | walk |
| Mouse | look around |
| Right mouse button | look closer |
| <kbd>Shift</kbd> | walk faster |
| <kbd>E</kbd> | get out of the water, where you start, and back in (near a pool) |
| <kbd>F</kbd> | raise your arms; your shadow in the steam does the same |
| <kbd>1</kbd> to <kbd>9</kbd> | places in the courtyard |
| <kbd>N</kbd> | night falls: 32 seconds from the last blue in the sky at 16:20 to the dark at 17:15; again to stop |
| <kbd>L</kbd> | panel: time of day, steam, wind, each floodlight, exposure, picture quality, ray tracing |
| <kbd>P</kbd> | ray-traced photo: time stands still while the picture becomes clean, then you can save it |
| <kbd>H</kbd> | show the controls |
| <kbd>M</kbd> | sound on or off |
| <kbd>Esc</kbd> | free the mouse; a click on the picture takes it back |

On a touch screen, drag on the left half to walk and on the right half to look around; two fingers look closer. Phones load
lighter models and pictures (about 6 MB before the start, 14 MB in all, compressed) and draw a simpler picture. No real phone has
been tried yet.

The address can choose the quality for a start: `?q=low`, `medium`, `high` or `max`, and `rt=off`, `reflections` or `full` for ray
tracing, for example `?q=high&rt=off`. The courtyard opens at dusk with every lamp lit; `?time=15:40` still opens it in daylight.

## Laptops with two graphics cards

Windows often gives a browser the weak graphics chip inside the processor. To use the real card, open Settings > System >
Display > Graphics, choose the browser, then Options > High performance, and restart the browser. The page tells you when it
runs on a built-in chip. Picture quality can be changed in the panel (<kbd>L</kbd>).

## How it works

**One light for everything.** Six floodlights have shadow maps. A 3D grid holds the light of lamps, windows and sky. Surfaces,
water and steam call the same GLSL functions (`js/lighting.js`), so the shadow of a statue on the ground and its shadow in the
air always agree.

**Steam.** The shape of the steam lives in a small 3D texture over the pools; a few of its layers are renewed for every picture.
One ray per pixel walks through it, and each step asks the shadow maps whether the floodlight gets there. Where a statue or a bar
is in the way, a dark shaft remains in the glowing steam (`js/fog.js`). A second pass takes the noise out and keeps the outlines
of everything that stands in the steam sharp (`js/fog_resolve.js`).

**Your shadow.** A body of 5200 triangles takes your pose. You never see it, but the floodlights do: its shadow walks with you
through the steam and raises its arms when you do (`js/visitor.js`).

**Water.** The surface mixes a mirror image of the courtyard with a view into the pool (`js/water.js`). The basins are not
models: the shader follows the refracted ray to the tiles and adds the caustics. Rings spread around whoever moves in the water.
The fountains are thin sheets of water that tear into nets, strings and drops as they fly (`js/fountains.js`).

**Ray tracing.** The whole courtyard, more than half a million triangles, is sorted into a tree of boxes (BVH) and stored in a
texture. A fragment shader walks through it, without any extension, for reflections, light that bounces off the walls, and soft
shadows of the floodlights (`js/rt/`). It starts by itself on strong graphics cards and can be switched in the panel. In a
ray-traced photo nothing is filtered: pictures are averaged until the result is clean, on any card.

**Sharpness.** The scene is drawn smaller than the screen and with a slightly different offset each time. Together with the
pictures before it, this makes a sharp picture at full size (`js/taa.js`).

**Nightfall.** The page opens at 16:19, the hour of the photographs, when every lamp is lit. From there the clock can run on to
17:15 by itself (<kbd>N</kbd>), or to 17:30 with the slider in the panel. The baked light is split into layers (sky, lamps,
windows, pools, the floodlights' bounce) that the graphics card mixes anew whenever the clock moves: the light of the sky fades,
the light of the lamps stays (`js/evening.js`, `js/light_layers.js`). At 16:19 the original maps are used unchanged.

**Nobody else.** The courtyard is empty: you are the only person there, and the only shadow that moves in the steam is your
own. Earlier versions had about 160 bathers and nine guests who walked and swam; the scripts that made them are still in
`build/people`, and their places are kept as `EVERYBODY` in `js/scene_data_v4.js` (`ALONE = false` would bring them back,
together with `people.js`, `walkers.js` and their files, which this version leaves out).

**Baked light.** Light that never changes is computed beforehand. It is stored in lightmaps for the ground and the walls, traced
on a graphics card with the page's own ray tracer, and in a 3D grid for everything that stands free or moves, made with a small
path tracer on top of Embree.

**Models and textures.** Nothing was modelled or painted by hand. Python scripts build the architecture and the objects, and
scripts in C and NumPy compute the textures. The statues are sculpted by scripts too: posed bodies and heads from free scans and
from MakeHuman, joined with cloth, rock, waves and dolphins that are pure mathematics. Leda was fitted to photographs from
fourteen sides until her outline agreed with them to half a percent of her height; the groups of the cascade follow photographs
as well, and what no photograph shows is invented. The statue of the leisure pool is an invented Hygieia: the real one there,
Ferenc Medgyessy's "Woman with a Jug" of 1927, is still protected and is not reproduced. See [build/README.md](build/README.md).

**The plan.** Buildings, pools, lamps and trees stand where they stand in the real courtyard, mostly to within half a metre.
The outline comes from OpenStreetMap; heights and positions were measured on a photogrammetry scan and in photographs.
A few positions, such as trees and the low piers at the pool stairs, were read off aerial imagery.
[build/plan/PLAN.md](build/plan/PLAN.md) lists the numbers and how sure each of them is.

## What is where

```
site/     the page itself; only this folder is published
  js/       main.js puts the parts together
            world.js, surfaces.js       models and materials
            lighting.js, visitor.js     light and shadows
            fog*.js                     steam
            water.js, fountains.js      water
            taa.js, post.js             sharpness, exposure, glow
            audio.js                    sound
            evening.js, light_layers.js time of day, nightfall
            phone.js                    what phones do differently
            controls.js, ui.js, text.js walking, title and panel, all words
            layout*.js, scene_data*.js  the plan; viewpoints, objects
            rt/                         ray tracing and photo mode
  tex/      textures, lightmaps, noise
  assets/   models, packed as JSON, and the maps of the statues
build/    the scripts that make every model, texture and lightmap
tools/    local server, screenshots, checks
docs/     pictures for this page
```

`.github/workflows/pages.yml` publishes `site/` with GitHub Pages whenever it changes on `main`. In a copy of this repository it
has to be switched on once: Settings > Pages > Source: GitHub Actions.

## Credits and licences

This work is based on "Széchenyi Gyógyfürdő" (https://sketchfab.com/3d-models/szechenyi-gyogyfurdo-f8d37d8b04ab47b49c9c52f71fff3d5b)
by szendefikft (https://sketchfab.com/szendefikft) licensed under CC-BY-4.0 (http://creativecommons.org/licenses/by/4.0/).
The scan was used to measure the building. None of its geometry and none of its pictures is part of the page.

The statues follow real ones: Leda and the Swan by Dezső Lányi (1879-1951) and Venus with the dolphin groups by János Horvay
(1874-1944), unveiled in 1927.

| What | From | Licence |
| --- | --- | --- |
| Outline of the buildings and pools | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) | ODbL |
| Statues: bodies and heads from scans of a nymph, Hermes, a marble player and a shepherd boy | [Three D Scans](https://threedscans.com/) by Oliver Laric, in the [reduced versions](https://github.com/keijiro/ThreeDScans) by Keijiro Takahashi | not copyrighted, free to use |
| The bodies of Venus and her companions, the visitor's own figure, and the bathers of earlier versions: body, shapes and skins they were made from ([details](build/people/CREDITS.txt)) | [MakeHuman](http://www.makehumancommunity.org/) | CC0 |
| [three.js](https://threejs.org/) r180, loaded from jsDelivr | three.js authors | MIT |
| [meshoptimizer](https://github.com/zeux/meshoptimizer), packs and thins out the models | Arseny Kapoulkine | MIT |
| Typefaces [Forum](https://fonts.google.com/specimen/Forum) and [Golos Text](https://fonts.google.com/specimen/Golos+Text); [Inter](https://rsms.me/inter/) on the painted signs | Google Fonts, Rasmus Andersson | SIL Open Font License 1.1 |

All other textures were computed for this project by the scripts in `build/tex` and `build/people`.

No figure shows a real person. The model follows the real bath (Győző Czigler, 1913; Imre Francsek,
1927) but simplifies it. This is a private project without any connection to the bath.

The project itself has no licence yet.
