"""The baked light of the courtyard, taken apart for other times of day: site/tex/ev_*, read by site/js/light_layers.js.
  evening.py sky [draft|final]     the sky alone, traced in several shapes at once with many rays: radiosity, both lightmaps, light volume
  evening.py sky radiosity|volume|seen|ground|walls [final]      single steps of that; each is a process of its own in evening.sh, because memory is short
  evening.py seen                  which texels anybody can see
  evening.py pack [maps] [volume]  writes the files for the page (evening_pack.py)
  evening.py late [cache|volume|ground|walls] [draft|final]    only the light of lamps that are newer than the traced lightmaps (LATE), with SKY=/tmp/light/late/
  evening.py merge TEX/ VOLUME.npz OUT/      adds it to the lightmaps in TEX and to the groups of the volume
  GLOBES='[[x, y, z], ...]' evening.py late ...   the light of single globes instead (with LATE=SKY=another folder), for bulbs that are dead in the model but burn
                                             in the traced lightmaps. MINUS=that folder: merge and pack take this light away again.
By day the sky is nearly all the light there is, and its share in the finished lightmaps would have to be multiplied by 10 to 150. So it gets
a bake of its own. The electric light needs none: the page has it in the live maps, and the group caches of light.py tell the shares.
SKY = where this keeps its results, LIGHT_CACHE = the groups of the last `light.py all` run. Start it with PLAN=4 like light.py."""
import math, os, sys, time, numpy as np
os.environ.setdefault('PLAN', '4'); GROUPS_AT = os.environ.get('LIGHT_CACHE', '/tmp/light/cache7/'); AT = os.environ.get('SKY', '/tmp/light/cache8/'); os.environ['LIGHT_CACHE'] = AT
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import light as B, scene as SC
from light import log, ptr, C, NC
QUALITY = {'tiny': dict(R=128, bounces=(4, 4), map=(256, 4), volume=(2, 8)), 'draft': dict(R=512, bounces=(16, 16, 24), map=(1024, 24), volume=(8, 32)), 'final': dict(R=1024, bounces=(12, 16, 24, 32), map=(2048, 96), volume=(20, 48))}

LATE_QUALITY = {'tiny': dict(cache=(128, (4,), 1), volume=(1, 4), map=(1024, 4, 256), samples=1), 'quick': dict(cache=(512, (16, 24), 4), volume=(12, 24), map=(4096, 32, 1024), samples=12), 'draft': dict(cache=(512, (16, 24), 4), volume=(8, 24), map=(2048, 24, 1024), samples=8), 'final': dict(cache=(1024, (32, 48, 48), 8), volume=(24, 40), map=(4096, 64, 2048), samples=16)}

# ---- the skies. Rows: sine of the elevation 0..1, columns: atan2(z, x) from -pi to pi. Every one brings an irradiance of 1 to open level ground, in
# each channel, so that light = factor of the sky x SKY_LEVEL x layer.
SUN = (math.cos(math.radians(2)) * math.cos(math.radians(5)), math.sin(math.radians(5)), math.sin(math.radians(2)) * math.cos(math.radians(5)))      # 15:09 on 22 December: 5 degrees up, azimuth 227
SHAPES = ['dusk', 'day', 'daySide', 'even', 'dayWater', 'low']; CH = 3 * len(SHAPES)
WATER = {'dusk': None, 'dayWater': (.22, .48, .42)}; MIRROR = (.05, .05, .05)      # what the pools send back of the sky's light: dusk as in the live maps; by day only the mirror image, because the glow of the water belongs to the group `pools`
def directions(h, w):
    y, a = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w * 2 * np.pi - np.pi, indexing='ij'); r = np.sqrt(1 - y * y); return np.stack([r * np.cos(a), y, r * np.sin(a)], -1)
def level(s): return (s * directions(*s.shape[:2])[..., 1:2]).mean((0, 1)) * 2 * np.pi         # irradiance on level ground
def day_sky(h, w):
    """The clouds of reference pictures: nearly even, half as bright again at the horizon, a broad brightening around the hidden sun, bluish overhead. -> without and with that brightening"""
    d = directions(h, w); y = d[..., 1:2]; low = (1 - y) ** 2; base = (1 + .5 * low) * (np.array([.94, 1, 1.10]) * (1 - low) + low); c = np.clip((d * np.array(SUN)).sum(-1, keepdims=True), -1, 1); side = 1.0 * np.exp(-(np.degrees(np.arccos(c)) / 42) ** 2) * np.array([1.06, 1, .92]); return base, side
def skies(h=96, w=192):
    ref = SC.sky_map(h, w); base, side = day_sky(h, w); n = level(base + side); d = directions(h, w); y = d[..., 1:2]; glow = np.exp(-(np.degrees(np.arcsin(y)) / 11) ** 2) * np.clip(.35 + .65 * d[..., :1], 0, 1) ** 2 * np.ones(3)
    S = np.zeros((h, w, NC // 3, 3), 'f4'); U = np.zeros((NC // 3, 3), 'f4'); out = .2 / math.pi                      # out: ground beyond the buildings
    for k, (s, u) in enumerate([(ref / level(ref), np.array([.004, .005, .008]) / level(ref)), ((base + side) / n, out), (side / n, 0), (np.full((h, w, 3), 1 / math.pi), out), ((base + side) / n, out), (glow / level(glow), out)]): S[:, :, k] = s; U[k] = u
    return S.reshape(h, w, NC), U.reshape(NC)
SKY_LEVEL = level(SC.sky_map(96, 192)) * np.array(B.MIX['sky'])      # irradiance of the reference sky on open level ground, as it is in the live maps

def lean(s, *keep):
    """The kernel has its own copy of the scene: forget ours."""
    for k in ('uv', 'emit', 'map', 'pool', 'mat', 'area', 'two', 'V', 'N', 'F', 'cen', 'gn', 'alb', 'grp'):
        if k not in keep: s.S.pop(k, None)
    import gc; gc.collect(); C.CDLL('libc.so.6').malloc_trim(0)

class Sky(B.Baker):
    def light_list(s): s.courtyard(); return np.zeros((0, 18), 'f4')
    def dress(s): t, u = skies(); t, u = (np.ascontiguousarray(v.astype('f4')) for v in (t, u)); s.lib.lb_skies(t.shape[0], t.shape[1], ptr(t), ptr(u)); log('level ground', level(t.reshape(96, 192, -1)).round(3), 'reference', SKY_LEVEL.round(4))
    def tint(s, tri):
        a = np.tile(s.S['alb'][tri], (1, NC // 3)); w = s.S['grp'][tri] == 3
        for k, n in enumerate(SHAPES): v = WATER.get(n, MIRROR); a[w, k * 3:k * 3 + 3] = a[w, k * 3:k * 3 + 3] if v is None else v
        return a / math.pi
    def radiosity(s, R, bounces, K=1 << 19):
        S = s.S; b = int(s.base[1]); t0 = time.time(); el = [('map', m, s.raster(m, R)) for m in (1, 2)]; s.alone and s.lib.lb_no_normals(); i = np.arange(b, len(S['F'])); el.append(('tri', b, dict(P=S['cen'][b:] + S['gn'][b:] * .002, Ng=S['gn'][b:], Ns=S['gn'][b:], tri=i)))
        P = B.Parts('radiosity', R, bounces, [len(e[2]['P']) for e in el]); at = [-1] * len(el)       # at: last bounce that is on disk for every element
        for j, (k, a, T) in enumerate(el):
            z = P.get(j)
            if z is not None: at[j] = int(z['q']); s.set_map(a, R, T['idx'], z['r']) if k == 'map' else s.set_tri(a, z['r']); log('goes on after bounce', at[j] + 1, k)
        for q, spp in enumerate(bounces):
            for j, (k, a, T) in enumerate(el):
                if q < at[j] or (q == at[j] and q < len(bounces) - 1): continue
                if q == at[j]: np.savez(f'{AT}sky_B{j}.npz', r=P.get(j)['r'], idx=T.get('idx', i), R=R); continue
                n = len(T['P']); r = np.empty((n, NC), 'f2'); mean = 0
                for c in range(0, n, K):
                    e, _, _ = s.gather(*(np.ascontiguousarray(T[x][c:c + K]) for x in ('P', 'Ng', 'Ns')), *((T[x][c:c + K] for x in ('J', 'X')) if 'J' in T else (None, None)), spp=spp if k == 'map' else max(8, spp // 3), seed=1000 * q + 10 * j + c // K); mean = mean + e.sum(0); r[c:c + K] = e * s.tint(T['tri'][c:c + K])
                np.nan_to_num(r, copy=False, nan=0, posinf=0); log('bounce', q + 1, k, round(time.time() - t0, 1), 's', (mean / n)[:12].round(3))
                if k == 'map': s.set_map(a, R, T['idx'], r)
                else: s.set_tri(a, r)
                P.put(j, r=r, q=q)
                if q == len(bounces) - 1: np.savez(f'{AT}sky_B{j}.npz', r=r, idx=T.get('idx', i), R=R)
        P.clear()
    def load(s):
        for j in range(3): z = np.load(f'{AT}sky_B{j}.npz'); s.set_map(j + 1, int(z['R']), z['idx'], z['r']) if j < 2 else s.set_tri(int(s.base[1]), z['r'])
    def sheet(s, m, R, spp, smooth=.12, rmax=.35, K=1 << 17):
        name = {1: 'ground', 2: 'walls'}[m]; t0 = time.time(); G = s.raster(m, R, 1.25); s.alone and s.lib.lb_no_normals(); n = len(G['P']); E = np.empty((n, CH), 'f4'); H, ok, near = (np.empty(n, 'f4') for _ in range(3)); P = B.Parts(name, R, spp, n)
        for c in range(0, n, K):
            k = slice(c, c + K); z = P.get(c)
            if z is not None: E[k], H[k], ok[k], near[k] = (z[x] for x in ('E', 'H', 'ok', 'near')); continue
            e, H[k], ok[k] = s.gather(*(np.ascontiguousarray(G[x][k]) for x in ('P', 'Ng', 'Ns', 'J', 'X')), spp=spp, seed=57 + m + c, near=near[k]); E[k] = e[:, :CH]; P.put(c, E=E[k].astype('f2'), H=H[k], ok=ok[k], near=near[k]); log(name, 'gather', round(min(1, (c + K) / n), 2), round(time.time() - t0, 1), 's')
        step = np.maximum(np.linalg.norm(G['J'][:, :3], axis=1), np.linalg.norm(G['J'][:, 3:], axis=1)); rmin = np.ascontiguousarray(np.clip(step * 1.6, .01, rmax * .9).astype('f4')); w = np.ascontiguousarray(np.where(ok > .3, ok, 0).astype('f4'))
        def soft(v, k, r): v = np.ascontiguousarray(v.astype('f4')); o = np.empty_like(v); s.lib.lb_smooth(C.c_size_t(n), ptr(G['P']), ptr(G['Ns']), ptr(w), ptr(H), ptr(rmin), C.c_float(k), C.c_float(r), ptr(v), ptr(o), v.shape[1]); return o
        for a in range(0, CH, 6): E[:, a:a + 6] = soft(E[:, a:a + 6], smooth, rmax)
        near = soft(near[:, None], smooth * .6, rmax * .5)[:, 0]; log(name, 'smooth', round(time.time() - t0, 1), 's')
        np.savez(f'{AT}{name}_sky.npz', idx=G['idx'], E=E.astype('f2'), ok=ok.astype('f2'), near=near.astype('f2'), y=G['P'][:, 1].astype('f2'), up=G['Ns'][:, 1].astype('f2'), R=R, level=SKY_LEVEL); P.clear()

    # Which texels can ever be seen? From anywhere in the courtyard, standing on the deck or a terrace or swimming, and in the mirror of the pools. The rest needs no detail in the files.
    def seen(s, R=1024, tries=120):
        c = s.court; rng = np.random.default_rng(5); zz, xx = np.nonzero(c['m']); n = 60000; i = rng.integers(len(zz), size=n); eye = np.stack([c['X'][xx[i]], np.zeros(n), c['Z'][zz[i]]], 1) + rng.uniform(-.25, .25, (n, 3)); eye[:, 1] = rng.choice([.2, 1.68, 1.68, 2.2, 3.8], n)
        P = s.S['L']['pools']; wet = np.zeros(n, bool)
        for p in P.values():
            q = np.array([v[:2] for v in p['pts']], 'f8'); r = np.roll(q, -1, 0)
            for (ax, az), (bx, bz) in zip(q, r):
                if az != bz: wet ^= ((az > eye[:, 2]) != (bz > eye[:, 2])) & (eye[:, 0] < (bx - ax) * (eye[:, 2] - az) / (bz - az) + ax)
        low = eye[wet].copy(); low[:, 1] = -.3 - low[:, 1]; eye = np.concatenate([eye, low[:len(low) // 2]]).astype('f4')          # mirrored eyes
        for m, name in ((1, 'ground'), (2, 'walls')):
            G = s.raster(m, R, 1.25); O = G['P'] + G['Ng'] * .012; ok = np.zeros(len(O), bool)
            for _ in range(tries):
                d = eye[rng.integers(len(eye), size=len(O))] - O; l = np.linalg.norm(d, axis=1); k = np.flatnonzero(~ok & ((d * G['Ng']).sum(1) > .01 * l))
                t, far = s.first(O[k], d[k] / l[k, None]); ok[k[(t < 0) | (far > l[k] - .02)]] = True
            a = np.zeros(R * R, bool); a[G['idx'][ok]] = True; np.save(f'{AT}seen_{name}.npy', a.reshape(R, R)); log(name, 'seen', ok.mean().round(3), 'of', len(O), 'texels')

# ---- lamps that came into the plan after the lightmaps had been traced on the visitor's card: only their light, direct and with all bounces
class Late(B.Baker):
    def light_list(s):
        s.courtyard(); lamps = [l for l in s.S['lights'] if 'dir' not in l]
        if GLOBES: L = [dict(min(lamps, key=lambda l: math.dist(l['pos'], g)), pos=g) for g in GLOBES]; log(len(L), 'single globes', GLOBES); assert all(max(l['color']) > 3 for l in L)      # as bright as the nearest lamp
        else: L = [l for l in lamps if any(math.hypot(l['pos'][0] - x, l['pos'][2] - z) < 1.2 for x, z in LATE)]; log(len(L), 'late lamps', [np.round(l['pos'], 2).tolist() for l in L]); assert len(L) == 2 * len(LATE), 'the model does not show them yet'
        return np.array([[0, *l['pos'], 0, 1, 0, 0, 0, *l['color'], l['r'], max(l['r'] * 1.15, .05), 0, 0, 0, 0] for l in L], 'f4')
LATE = [(x, z) for x in (-24.9, 24.9) for z in (-5.35, 5.35)]; LATE_AT = os.environ.get('LATE', '/tmp/light/late/'); MINUS_AT = os.environ.get('MINUS', ''); GLOBES = __import__('json').loads(os.environ.get('GLOBES', '[]'))
def late(what, q):
    b = Late(); z = np.zeros((1, 1, NC), 'f4'); b.lib.lb_skies(1, 1, ptr(z), ptr(z)); B.VOL['cell'] = .5; t = time.time(); what = what or ['cache', 'volume', 'ground', 'walls']
    if 'cache' in what: b.cache(*q['cache'])
    else: b.load_cache()
    lean(b)
    if 'volume' in what: b.volume(*q['volume'])
    for m, n in ((1, 'ground'), (2, 'walls')):
        if n in what: b.lightmap(m, *q['map'], samples=q['samples'], smooth=.12)
        elif n + '_gather' in what: b.lightmap(m, q['map'][0], q['map'][1] * 2, 1024, direct=False)      # only the bounces, at half size, if memory was too short for all at once
    log('done in', round((time.time() - t) / 60, 1), 'minutes', what)
def late_merge(maps_from, volume_from, out):
    """Adds that light to the live lightmaps (decoded, added, coded again) and to the light volume, and takes the light of MINUS away."""
    import cv2, json
    w = B.weights(); os.makedirs(out, exist_ok=True); lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); parts = [(LATE_AT, 1.)] + ([(MINUS_AT, -1.)] if MINUS_AT else [])
    for n in ('ground', 'walls'):
        E = 0
        for at, sign in parts: B.CACHE = at; E = E + sign * B.lightmap_image(n, w)
        a = lin(cv2.imread(f'{maps_from}lm4_{n}.webp')[..., ::-1].astype('f4') / 255) * B.SCALE; assert a.shape == E.shape; short = np.minimum(a + E, 0); y = B.srgb(np.maximum(a + E, 0) / B.SCALE) * 255; touched = np.abs(E).max(2) > .004
        log(n, 'texels changed by more than .004', touched.mean().round(3), 'most added', E.max((0, 1)).round(2), 'most taken', (-E.min((0, 1))).round(2), 'taken more than was there: mean', (-short.mean((0, 1))).round(6), 'most', (-short.min((0, 1))).round(3))
        y = np.clip(y + np.where(touched, np.random.default_rng(1).uniform(-.5, .5, y.shape[:2]), 0)[..., None], 0, 255).round().astype('u1'); B.encode(y, f'{out}lm4_{n}.webp', 94); g = lin(cv2.imread(f'{out}lm4_{n}.webp')[..., ::-1].astype('f4') / 255) * B.SCALE; e = g - np.maximum(a + E, 0); log(n, os.path.getsize(f'{out}lm4_{n}.webp') // 1024, 'kB, was', os.path.getsize(f'{maps_from}lm4_{n}.webp') // 1024, '; coding error, mean', np.abs(e).mean((0, 1)).round(5), 'of', a.mean((0, 1)).round(3))
    z = np.load(volume_from); O = z['O'].astype('f4')
    for at, sign in parts: y = np.load(at + 'volume.npz'); assert np.allclose(z['min'], y['min']) and z['O'].shape == y['O'].shape; O[..., :3] += sign * y['O'][..., :3].astype('f4') * (y['ok'] > .2)[..., None, None]
    O[..., 0, :3] = np.maximum(O[..., 0, :3], 0); np.savez(out + 'volume.npz', O=O.astype('f2'), ok=z['ok'], min=z['min'], size=z['size']); B.CACHE = out; B.write_volume(w, out + 'light_volume_v4.json')

def bake(what, q):
    b = Sky(int(os.environ.get('THREADS', 2 * (os.cpu_count() or 1)))); b.dress(); B.VOL['cell'] = .5; t = time.time(); what = what or ['radiosity', 'seen', 'volume', 'ground', 'walls']; b.alone = len(what) == 1
    lean(b, 'alb', 'grp', 'cen', 'gn', 'F') if 'radiosity' in what else lean(b)
    if 'radiosity' in what: b.radiosity(q['R'], q['bounces'])
    else: b.load()
    if 'seen' in what: b.seen()
    if 'volume' in what: b.volume(*q['volume'])
    for m, n in ((1, 'ground'), (2, 'walls')):
        if n in what: b.sheet(m, *q['map'])
    log('done in', round((time.time() - t) / 60, 1), 'minutes', what)

if __name__ == '__main__':
    A = sys.argv[1:]; q = next((a for a in A if a in QUALITY or a in LATE_QUALITY), 'draft')
    if A[0] == 'sky': bake([a for a in A[1:] if a not in QUALITY], QUALITY[q])
    if A[0] == 'seen': Sky().seen()
    if A[0] == 'late': late([a for a in A[1:] if a not in LATE_QUALITY], LATE_QUALITY[q])
    if A[0] == 'merge': late_merge(*A[1:4])
    if A[0] == 'pack': import evening_pack; evening_pack.main(GROUPS_AT, AT, A[1:])
