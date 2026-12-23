"""Szechenyi courtyard: final assembly of the architecture.
usage:
  python3 arch.py                      all sections -> v3/arch.blend, v3/arch_raw.glb, v3/colliders.json, v3/arch_stats.json
  python3 arch.py sec_ends             only that section -> v3/sec_ends.blend, v3/sec_ends_stats.json
  python3 arch.py --final              everything, and also build/bake/arch_raw.glb, build/arch/colliders.json (--blend: arch.blend too, --budget N: vertices of the
                                       base objects, --all: keep unseen faces, --safe: old parts where a module fails)
  python3 view.py ...                  fast preview without Blender, see there

INTERFACE FOR THE SECTION MODULES (sec_cz.py, sec_ends.py, sec_fr.py)
- `from common import *` and `def build():`. common.py holds all paths (CZ, FR = straight walls, ER / EL = the half rings, s runs 0..LH; right ring
  starts at the Czigler corner, left ring at the Francsek corner; AP apse, DR drum) and every helper of the first version (pil, field, banded,
  corn_only, mutules, cz_run, attic, zinc_roof, fr_bay, fr_pier, fr_entab, loggia, column, capital, balustrade, vase, windows, reliefs, stones ...).
  geo.py is the kit, parts.py the parts. Do not edit these three: copy a helper into your module when you want it different.
- Write into O['facade_ends'] (sec_ends), O['facade_francsek'] and O['balustrade_terrace'] (sec_fr), O['facade_czigler'], O['cascade'], O['ground'] (sec_cz).
  All but ground share one lightmap atlas; every primitive makes its own UV1 chart, nothing to do by hand.
- Colliders: append [x0,z0,x1,z1] to COL['boxes'] and [x,z,r] to COL['circles'].
- Anything that replaces the paving (steps, terraces, stairs): append a shapely polygon in (x,z) to HOLES; the ground is built last and leaves it out.
- Seams: polar angle +-52 degrees around (+-30,0.5), counted from the +-x axis = 19.23 m of ring from the corners at x=+-30. |angle|<52 belongs to
  sec_ends, z<0 beyond it to sec_cz, z>0 beyond it to sec_fr. At the seam both sides end in a pilaster, 0.3 m each, wall face at ring radius 29.0,
  base coping y 2.15, cornice top 8.6 (Czigler side) or 8.2 (Francsek side).
- Materials: the old names; allowed new ones: plaster_cream, tile_cream, iron_green. Report any other new name.
- While a module does not exist the old part is used, so the assembly always runs."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, json, math, time, shutil, importlib, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common, slim
from common import *
W_ = ROOT+'/'; HERE = W_+'build/arch/'; V3 = HERE+'v3/'; os.makedirs(V3, exist_ok=True); T0 = time.time()
ONLY = [a for a in sys.argv[1:] if not a.startswith('-')]; FINAL = '--final' in sys.argv; SAFE = '--safe' in sys.argv
FLOORS, LIGHTS = [], []
def extra(name, m):
    """walkable levels [y, outline] and lamps/lit rooms a section hands over (both sides)"""
    FLOORS.extend([[y, [list(q) for q in (p.exterior.coords if hasattr(p, 'exterior') else p)]] for y, p in getattr(m, 'FLOORS', []) or []])
    if getattr(m, 'LIGHTS', None): LIGHTS.append(dict(section=name, lights=m.LIGHTS))

def split_fine(objs):
    """small ornament far above the visitor goes to objects *_fine, so that ray tracing can leave it out"""
    out = []
    for o in objs:
        if o.atlas == 'g': out.append(o); continue
        f = Obj(o.name+'_fine', o.atlas); keep = []
        for p in o.p:
            a = p['W'].min(0); b = p['W'].max(0); d = float(np.linalg.norm(b-a)); n = int((p['sz']-2).sum()); (f.p if p.get('fine') or (a[1] > 4.8 and (d < 1.3 or n > 150*d*d)) or (d < .35 and n > 24) else keep).append(p)
        o.p[:] = keep; out.append(o)
        if f.p: out.append(f)
    return out
SECTIONS = [('sec_ends', [common.ends]), ('sec_fr', [common.francsek, common.terrace]), ('sec_cz', [common.czigler, common.cascade, common.ground])]   # sec_cz last: it cuts the paving

def run_sections(names=None):
    for name, old in SECTIONS:
        if names and name not in names: continue
        t = time.time(); mod = name if os.path.exists(HERE+name+'.py') else name+'_dev'; n0 = {k: len(o.p) for k, o in O.items()}
        if os.path.exists(HERE+mod+'.py'):
            try:
                m = importlib.import_module(mod)
                if hasattr(m, 'BRK'): m.BRK = SL        # the bare bricks of the portal pedestal are pale buff, not yellow plaster
                m.build(); extra(name, m); print('%-9s %.1fs' % (name, time.time()-t), flush=True); continue
            except Exception:
                if not SAFE: raise
                traceback.print_exc()
                for k, o in O.items(): del o.p[n0[k]:]
        for f in old: f()
        print('%-9s OLD version %.1fs' % (name, time.time()-t), flush=True)

COLOR = dict(plaster_yellow=(.72, .42, .11), stone_light=(.66, .62, .54), stone_grey=(.36, .34, .31), granite=(.4, .36, .33), cobble=(.27, .25, .23), tile_blue=(.25, .55, .72),
             iron_black=(.02, .02, .022), iron_green=(.03, .1, .075), copper_dark=(.05, .055, .05), roof_zinc=(.22, .24, .26), glass_window=(.1, .13, .18), wood_door=(.16, .08, .035), flood_body=(.03, .03, .03),
             flood_lens=(1, .95, .85), brass=(.6, .42, .15), wood_white=(.85, .84, .8), tile_dark=(.03, .06, .055), tile_cream=(.72, .62, .36), glass_lamp=(1, .85, .6), plaster_cream=(.78, .7, .5))

def finish(tag, glb):
    """normals, pruning of unseen faces, base/fine split, lightmap atlases, GLB; a .blend only with --blend"""
    A = sys.argv; bud = int(A[A.index('--budget')+1]) if '--budget' in A else 450000; used = [o for o in O.values() if o.p]; atlas = {}; mt = {}; stat = {o.name: o.stat for o in used}
    for o in used:
        for p in o.p: p['N'] = slim.corner_normals(p)
    if '--all' not in A: slim.prune(used, LAY, FLOORS); used = slim.split([o for o in used if o.p], bud)
    else: used = split_fine(used)
    for o in used:
        for p in o.p: mt[p['mat']] = mt.get(p['mat'], 0)+int((p['sz']-2).sum())
    for nm, L in (('ground', [o for o in used if o.atlas == 'g']), ('building', [o for o in used if o.atlas == 'b'])):
        if L: k, fill, n = pack(L); atlas[nm] = dict(texel_per_m=round(k, 2), fill=round(fill, 3), charts=n); print('atlas', nm, atlas[nm])
    f = V3+('arch_raw.glb' if not ONLY else tag+'.glb'); rep = slim.write_glb(used, COLOR, f)
    for n, r in rep.items(): print('%-24s %7d triangles %7d vertices' % (n, r['tris'], r['verts'])); r['parts'] = stat.get(n, {})
    tot = sum(r['tris'] for r in rep.values()); print('TOTAL %d triangles, %d vertices, GLB %.2f MB' % (tot, sum(r['verts'] for r in rep.values()), os.path.getsize(f)/1e6))
    st = V3+tag+'_stats.json'; json.dump(dict(total=tot, by_material=mt, objects=rep, atlas=atlas), open(st, 'w'), indent=1)
    co = V3+'colliders.json' if not ONLY else V3+tag+'_colliders.json'; json.dump(colliders(), open(co, 'w')); json.dump(LIGHTS, open(V3+'lights.json', 'w'), default=float)
    if '--blend' in A:
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for o in used: build(o, bpy)
        for q in bpy.data.materials: q.diffuse_color = (*COLOR.get(q.name, (1, 0, 1)), 1); q.use_backface_culling = True
        bpy.ops.wm.save_as_mainfile(filepath=V3+tag+'.blend')
        if FINAL: shutil.copy(V3+tag+'.blend', HERE+'arch.blend')
    if FINAL and glb: shutil.copy(f, W_+'build/bake/arch_raw.glb'); shutil.copy(co, HERE+'colliders.json'); shutil.copy(st, HERE+'stats.json'); print('installed in build/bake and build/arch')

def colliders():
    return dict(walk=COL.get('walk'), floors=[[round(float(f[0]), 3), [[round(float(v), 3) for v in p] for p in f[1]]] for f in FLOORS], boxes=[[round(float(v), 2) for v in b] for b in COL['boxes']], circles=[[round(float(v), 2) for v in c] for c in COL['circles']],         note="boxes [x0,z0,x1,z1], circles [x,z,r] in three.js metres, add the walker radius yourself. walk: outline of the deck. floors: other walkable levels [y, outline].")

if __name__ == '__main__':
    run_sections(ONLY or None); finish('arch' if not ONLY else ONLY[0], not ONLY or '--glb' in sys.argv); print('done %.0fs' % (time.time()-T0))
