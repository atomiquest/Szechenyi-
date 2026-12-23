# How the courtyard is made

The scripts in this folder make every model, texture and lightmap of the page. The finished files are in `site/`, so none of
this is needed to run the page or to change its code.

## What you need

Linux or WSL on an x86 processor with AVX2, gcc and g++, Python 3.13, Node 20 or newer, and the typeface Inter for the painted
signs (`apt install fonts-inter`). A graphics card is not needed; with a strong one the light can be computed much faster.

```bash
npm ci
pip install -r build/requirements.txt
build/fetch_sources.sh          # statue scans and MakeHuman data into ext/
```

Blender does not have to be installed: `bpy` is Blender as a Python module.

## Steps

Run them from the top of the repository. The order matters for the first run; later each step can be repeated alone.

| | Command | Makes |
| --- | --- | --- |
| 1 | `python3 build/gen_layout_v4.py` | the plan for scripts and page, from `build/plan/plan.json`: `build/layout_v4.json`, `site/js/layout_v4.js` |
| 2 | `python3 build/arch/arch.py --final` | buildings and ground: `build/bake/arch_raw.glb`, `build/arch/colliders.json` |
| 3 | `python3 build/props/props.py --maps`<br>`cp build/props/cache/props_tmp.glb build/bake/props_new.glb` | statues, glass pavilions, railings: also `site/assets/statues/` |
| 4 | `python3 build/props/v3/build.py part all`<br>`python3 build/props/v3/build.py glb` | lamps, furniture, plants, signs and the sculpted groups (`leda2.py` with its fit to the photographs in `leda2_data.npz`, `venus.py`, `bather2.py`, `tritons.py`, 2 to 5 minutes each), joined with the models of step 3: `build/props/v3/props_v3.glb` |
| 5 | `python3 build/props/v3/place_v4.py js` | where these things stand: a block of `site/js/scene_data_v4.js` |
| 6 | `build/pack4.sh` | compressed models: `site/assets/arch_v4*.json`, `props_v4*.json`, `colliders_v4.json` |
| 7 | `build/tex/build_all.sh windows`<br>`python3 build/tojson.py` | textures, noise, rooms behind the windows: `site/tex/` |
| 8 | `WX_OUT=/tmp/wx python3 build/tex/m_wx.py cast` | weathering of the walls; copy the two pictures to `site/tex/wx_walls_v4.jpg` and `wx_ground_v4.jpg` |
| 9 | `build/people/pack.sh`<br>`python3 build/people/looks.py`<br>`python3 build/people/place.py 4 --write` | the guests: `site/assets/people.glb.json`, `site/tex/people_*`, their places in `scene_data_v4.js` |
| 10 | `python3 build/people/visitor.py`<br>`python3 build/people/drops.py` | the body behind your own shadow, water drops on skin |
| 11 | `PLAN=4 python3 build/bake/light.py all final` | light: `site/tex/lm4_ground.webp`, `lm4_walls.webp`, `light_volume_v4.json` |
| 12 | `build/rt/build.sh 4` | the scene for ray tracing: `site/assets/rt_v4.json` |
| 13 | `python3 build/freeze4.py /tmp/page page` | a finished page in `/tmp/page`, to replace `site/`: only the files it uses, small first pictures (`tex/small.json`), sizes for the loading bar (`js/manifest.js`) |

Added for the second version (run after the steps above, each can be repeated alone):

| Command | Makes |
| --- | --- |
| `python3 build/arch/after.py` (after step 2) | corrections on the finished model that keep the light map layout: statue pedestals, domes, ends of the cascade, balusters |
| `build/people/crowd_pack.sh` (after `pack.sh`), `python3 build/people/place.py 4 --write` | the larger crowd: more figures (`crowd_cast.py`, `crowd_build.py`) and their places (`crowd_place.py`) |
| `python3 build/people/motion_build.py`, `python3 build/people/motion_pack.py` | the guests that walk and swim: `site/assets/walkers.json`; their routes are in `site/js/routes.js` (`motion_routes.py` checks them) |
| `build/bake/evening.sh` | light of other times of day: the sky traced alone, packed with the lamp groups into `site/tex/ev_*` (`evening.py`, `evening_pack.py`) |
| `python3 build/phone/pack.py site` (also called by `freeze4.py`) | what phones load instead: `site/assets/ph_*`, `site/tex/ph_*` |

Every script finds the repository from its own place (`ROOT` in the first lines). Temporary files go to `/tmp` and to folders
that git ignores. The lettering of the signs is drawn by `props/v3/signs.py`: `atlas('signs.webp')`, called in its own folder.

Looking at results without the page:

- `arch/view.py` draws the building in seconds without Blender. `arch/verify.py`, `holes.py`, `backs.py` and `pano.py` search for
  lamps that shine into a wall, holes and reversed faces.
- `props/check.py` and `tex/preview.py` draw single statues and surfaces.

## Light on the graphics card

`rtlive/bake.js` computes the same two lightmaps as step 11 with the page's own ray tracer. Serve the repository itself, not
`site/`, open `http://localhost:8000/site/?q=max&rt=full` and run this in the console of the browser:

```js
const { bakeLightmaps } = await import('/build/rtlive/bake.js');
const maps = await bakeLightmaps(APP, { size: 4096, samples: 384, onProgress: (share, text) => console.log(text) });
for (const name of ['ground', 'walls']) {
  const bytes = Uint8Array.from(atob(maps[name].parts.join('')), c => c.charCodeAt(0));
  Object.assign(document.createElement('a'), {
    href: URL.createObjectURL(new Blob([bytes], { type: maps[name].type })), download: `lm4_${name}.webp` }).click();
}
```

After a change of the lamps in `bake/light.py`, `PLAN=4 python3 build/rtlive/lights.py` writes them again for this tool.
`rtlive/bakejoin.py` joins maps that were stored in pieces, one JSON line for each.

## Conventions

- **Axes.** Metres, y up, ground at y = 0, water at y = -0.15. The swimming pool lies along x, the thermal pool with Leda at +x.
  The old bath with the apse and the domes is at -z, the arcade with the loggia at +z. In Blender (z up) a point is `(x, -z, y)`.
- **Plan.** `plan/PLAN.md` holds the measured numbers and their accuracy, `plan/SURVEY.md` what the photographs show.
- **Materials** in the models are only names (`plaster_yellow`, `stone_light`, `granite`, `iron_green`, `glass_window` ...).
  `site/js/world.js` and `surfaces.js` give each name its look.
- **UV 0** is in metres, so one unit of texture is one metre. **UV 1** exists only in the architecture: the lightmap.
- **Vertex colours** of props hold ambient occlusion.
- **Fine parts.** Objects named `*_fine` and the props that are not listed in `props_first.json` go into files of their own, which
  the page loads after the start.
- **Pools** are not modelled. The ground has holes there; the water shader draws walls and floor.
- **Textures** are computed; no script reads a photograph. The broad skin colours of the guests come from MakeHuman pictures.
- **Packing.** Models are compressed with meshopt and stored as base64 in JSON, so that any host serves them like an ordinary text
  file. `.glb` files next to them are intermediate and ignored by git.
- `layout_v1.js` and `scene_data_v1.js` belong to a first plan drawn from photographs alone. Its models are gone; the scripts still
  accept `1` in some places.
