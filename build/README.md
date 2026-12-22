# How the courtyard is made

The scripts in this folder make every model, texture and lightmap of the page. The finished files are in `site/`, so none of
this is needed to run the page or to change its code.

## What you need

Linux or WSL, gcc and g++, Python 3.13, Node 20 or newer. No graphics card.

```bash
npm ci
pip install -r build/requirements.txt
build/fetch_sources.sh          # statue scans and MakeHuman data into ext/
```

Blender does not have to be installed: `bpy` is Blender as a Python module.

## Steps

Run them from the top of the repository, in this order. Each one can be repeated alone.

| | Command | Makes |
| --- | --- | --- |
| 1 | `python3 build/gen_layout.py` | the plan: `build/layout.json`, `site/js/layout.js` |
| 2 | `python3 build/arch/arch.py` | buildings and ground: `build/arch/arch.blend`, `build/bake/arch_raw.glb` |
| 3 | `python3 build/props/props.py --maps`<br>`cp build/props/cache/props_tmp.glb build/bake/props_new.glb` | statues, lamps, railings, furniture, plants; `site/assets/statues/` |
| 4 | `build/tex/build_all.sh windows` | textures, noise, rooms behind the windows: `site/tex/` |
| 5 | `build/pack.sh`<br>`python3 build/tojson.py` | compressed models: `site/assets/arch.glb.json`, `props.glb.json` |
| 6 | `build/people/pack.sh` | the guests: `site/assets/people.glb.json`, `site/tex/people_*` |
| 7 | `python3 build/bake/light.py cache`<br>`python3 build/bake/light.py map ground SIZE SAMPLES`<br>`python3 build/bake/light.py map walls SIZE SAMPLES`<br>`python3 build/bake/light.py volume`<br>`python3 build/bake/light.py mix` | lightmaps and the 3D grid of light |
| 8 | `build/rt/build.sh` | the scene for ray tracing: `site/assets/rt.json` |
| 9 | `python3 build/manifest.py` | file sizes for the loading bar: `site/js/manifest.js` |

Steps 6 to 8 belong to the next version of the page.

Every script finds the repository from its own place (`ROOT` in the first lines). Temporary files go to `/tmp`.
`arch/chk.py`, `arch/verify.py`, `props/check.py` and `tex/check.py` draw or test the results.

## Conventions

- **Axes.** Metres, y up, ground at y = 0, water at y = -0.15. The swimming pool lies along x, the old bath with the apse and
  the domes is at -z, the arcade with the loggia at +z. In Blender (z up) a point is `(x, -z, y)`.
- **Materials** in the models are only names (`plaster_yellow`, `stone_light`, `granite`, `iron_green`, `glass_window` ...).
  `site/js/world.js` gives each name its textures.
- **UV 0** is in metres, so one unit of texture is one metre. **UV 1** exists only in the architecture: the lightmap.
- **Vertex colours** of props hold ambient occlusion.
- **Pools** are not modelled. The ground has holes there; the water shader draws walls and floor.
- **Packing.** Models are compressed with meshopt and stored as base64 in JSON (`tojson.py`), so that any host serves them like
  an ordinary text file. `.glb` files next to them are intermediate and ignored by git.
- `colliders_final.json` (obstacles for walking) is derived from the output of `arch.py` and was finished by hand.
  `lanterns.json` comes from `raycast.py`.

## Photographs

A few textures take their finest grain from private photographs, which are not in this repository: `m_stone_light.py`,
`m_lime.py` and `m_pave.py` from two pictures of a bare stone wall (`stone_1`, `stone_2`), `m_sky.py` from three pictures of
evening clouds (`sky_1` to `sky_3`). The scripts cut small windows out of a flattened patch and blend them at random, so
nothing of the pictures can be recognised in the result. To run these scripts, put pictures of your own with these names into
`photos/` (or set `PHOTOS=/some/folder`) and adjust the rectangles in the scripts. All other scripts work without them, and the
finished textures are in `site/tex`.
