"""Precomputed light of the courtyard: site/tex/lm_ground.webp, lm_walls.webp, light_volume.json.
  SITE=folder light.py all draft|final     everything below in one go (SITE: a copy of the page, default site)
  light.py cache | volume | map ground|walls [draft|final]     single steps; each keeps its result in CACHE
  light.py mix [ground] [walls] [volume]   weighs the light groups (MIX) and writes the files; no tracing, takes 20 seconds
  True plan: PLAN=4 LIGHT_CACHE=/tmp/light/cache7/ in front. After a change of lamps, WALL, FLOOR or MIX also run build/rtlive/lights.py for the GPU bake.
Models, lightmap UVs, props, placements and lamps come from the page itself (scene.py, export.mjs). Light groups are baked side by side,
so their balance can be changed with `mix` alone; preview.py shows the result without a browser."""
import ctypes, importlib.util, json, math, os, subprocess, sys, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as SC
W, B = SC.W, SC.B; CACHE = os.environ.get('LIGHT_CACHE', '/tmp/light/cache/'); OUT = os.environ.get('LIGHT_OUT', SC.SITE + '/tex/'); os.makedirs(CACHE, exist_ok=True)      # SITE=folder: another copy of the page
QUALITY = {   # lightmaps: size, rays per texel, size of the part that is gathered (its detail comes from contacts only). volume: positions per cell, rays per position
    'draft': dict(cache=(512, (16, 24)), volume=(12, 24), cell=.5, ground=(2048, 24, 1024), walls=(2048, 24, 1024)),
    'final': dict(cache=(1024, (32, 48)), volume=(20, 32), cell=.4, ground=(4096, 48, 2048), walls=(4096, 48, 2048))}
GROUPS = ['lamps', 'sky', 'windows', 'pools', 'apse', 'ring', 'attic', 'floods']; NC = 24      # apse, ring: hidden washers there and on all other walls; attic: LED floods over the portals; floods: what the six floodlights of the page send back from walls and ground
ARCH, SOLID, FINE, WATER, PEOPLE = 1, 2, 4, 8, 16; ALL = ARCH | SOLID | FINE | WATER
# Irradiance (red) that the washers bring to the walls, and to the deck in front of them. They only stand for the glow between all those lamps.
# On the apse the floodlight on the opposite roof must win by far (it brings up to 2.7, computed live): the shadow of Venus on that wall is only as
# deep as this ratio allows. Measured in a reference picture: in the shadow .65 of the wall beside it, wings .50 to .60 of the lit apse.
WALL = dict(apse=.75, ring=1.9, arcade=1.9); FLOOR = .95
GOLD = (1, .66, .24); SPREAD = 2.9              # their colour. On the plaster it gives 1 : .47 : .043, and after the film curve 1 : .53 : .06 as in the photographs
NAMES = {'ground': 'lm4_ground.webp', 'walls': 'lm4_walls.webp', 'volume': 'light_volume_v4.json'} if os.environ.get('PLAN') == '4' else {'ground': 'lm_ground.webp', 'walls': 'lm_walls.webp', 'volume': 'light_volume.json'}
REACH = 1.2; CONTACT = {'ground': .75, 'walls': .45}     # emphasis of contact shadows: light is reduced by up to this share where something stands closer than REACH metres
POOL = np.array([(.45, .90, 1.35), (.60, .85, .80), (.55, .90, 1.0)], 'f4') * .40   # glow of the swim, thermal and leisure pool (radiance)

def compiled():
    """The kernel, compiled for this machine against the Embree library that comes with `pip install embreex`."""
    import importlib.util, glob
    lib = glob.glob(os.path.join(os.path.dirname(os.path.dirname(importlib.util.find_spec('embreex').origin)), 'embreex.libs', 'libembree4*'))[0]; so, src = B + 'lb.so', B + 'lb.cpp'
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.run(['g++', '-O3', '-march=native', '-ffast-math', '-fno-finite-math-only', '-std=c++17', '-shared', '-fPIC', '-o', so + '.new', src, lib, '-Wl,-rpath,' + os.path.dirname(lib), '-lpthread'], check=True); os.replace(so + '.new', so)      # a bake that is running keeps its own
    return ctypes.CDLL(so)

def ptr(a): return None if a is None else a.ctypes.data_as(ctypes.c_void_p)
def cut(q): a, b = (math.sin(math.radians(v)) for v in q.get('cut', [0, 0])); return (a, 1 / (b - a)) if 'cut' in q else (0, 0)
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
class Parts:
    """Finished pieces of a long loop on disk: a run that was killed for lack of memory goes on where it was. key: whatever must be the same"""
    def __init__(s, name, *key): s.at = f'{CACHE}part_{name}'; s.key = repr(key)
    def get(s, i):
        try: z = np.load(f'{s.at}_{i}.npz'); return z if str(z['key']) == s.key else None
        except Exception: return None
    def put(s, i, **a): np.savez(f'{s.at}_new.npz', key=s.key, **a); os.replace(f'{s.at}_new.npz', f'{s.at}_{i}.npz')
    def clear(s):
        import glob
        for f in glob.glob(f'{s.at}_*.npz'): os.remove(f)
C = ctypes

class Baker:
    def __init__(s, threads=os.cpu_count() or 2):
        t = time.time(); s.lib = compiled(); S = s.S = SC.build(CACHE); o = np.argsort(S['grp'], kind='stable')
        for k in ('F', 'mat', 'uv', 'map', 'grp', 'cen', 'area', 'gn', 'alb', 'emit', 'pool', 'two'): S[k] = np.ascontiguousarray(S[k][o])
        s.base = np.concatenate([[0], np.cumsum(np.bincount(S['grp'], minlength=5))]).astype(np.uintp)
        w = S['grp'] == 3; S['emit'][w] = POOL[S['pool'][w]]; eg = np.zeros(len(S['F']), 'u1'); eg[S['emit'].max(1) > 0] = 3; eg[w] = 4
        e = s.lib.lb_init(C.c_size_t(len(S['V'])), ptr(S['V']), ptr(S['N']), C.c_size_t(len(S['F'])), ptr(S['F']), ptr(S['uv']), ptr(S['map']), ptr(S['two']), ptr(S['emit']), ptr(eg), ptr(s.base), threads); assert e == 0, e
        sk = S['sky']; s.lib.lb_sky(sk.shape[0], sk.shape[1], ptr(np.ascontiguousarray(sk)), C.c_float(1), ptr(np.array([.004, .005, .008], 'f4')))
        s.lights = s.light_list(); log('scene', len(S['F']), 'triangles', len(s.lights), 'lights', round(time.time() - t, 1), 's')
    def light_list(s):
        """Rows of struct Light in lb.cpp. Groups: see GROUPS."""
        g = GROUPS.index; out = []                                   # lamps, floods and fairy lights: allLights() in site/js/local_lights.js
        for l in s.S['lights']: out.append([1, *l['pos'], *l['dir'], *l['cos'], *l['color'], l['r'], .4, 0, g('attic'), 0, 0] if 'dir' in l else [0, *l['pos'], 0, 1, 0, 0, 0, *l['color'], l['r'], max(l['r'] * 1.15, .05), 0, g('lamps'), 0, 0])
        for q in s.S['L']['spots']:                                  # the six floodlights, exactly as in lighting.js
            d = np.array(q['tgt']) - np.array(q['pos']); d = d / np.linalg.norm(d); h = math.radians(q['half']); out.append([2, *q['pos'], *d, math.cos(h), math.cos(h * .55), *(np.array(q['color']) * q['power'] / 10), .05, q['near'], q['far'], 7, *cut(q)])
        return np.concatenate([np.array(out, 'f4'), s.washers()])
    # ---- hidden wall washers. The photographs show facades that glow evenly from top to bottom, while the air over the pools stays dark.
    # A loose curtain of large soft lamps 2.5 to 8 m in front of whatever walls enclose the courtyard does that; everything that stands near
    # a wall is lit from the courtyard side as well. The courtyard is found from the geometry, so a new ground plan needs no numbers here.
    def first(s, O, D, mask=ARCH):
        O, D = (np.ascontiguousarray(np.asarray(v, 'f4')) for v in (O, D)); tri = np.empty(len(O), 'i4'); uvt = np.empty((len(O), 3), 'f4'); s.lib.lb_first(C.c_size_t(len(O)), ptr(O), ptr(D), C.c_uint(mask), ptr(tri), ptr(uvt)); return tri, uvt[:, 2]
    def courtyard(s, step=.5, y=3.8):
        """mask of the cells (z, x) at height y that lie under the open sky and are connected with the swimming pool; distance to the walls (m) and the nearest wall cell"""
        from scipy import ndimage as ND
        v = s.S['V'][np.unique(s.S['F'][:int(s.base[1])])]; lo = np.floor(v.min(0)[[0, 2]]) - 1; hi = np.ceil(v.max(0)[[0, 2]]) + 1; nx, nz = (int(round((hi[i] - lo[i]) / step)) for i in (0, 1)); X = lo[0] + (np.arange(nx) + .5) * step; Z = lo[1] + (np.arange(nz) + .5) * step
        zz, xx = np.meshgrid(Z, X, indexing='ij'); O = np.stack([xx, np.full_like(xx, y), zz], -1).reshape(-1, 3); free = (s.first(O, np.tile([[0, 1, 0]], (len(O), 1)))[0] < 0).reshape(nz, nx)
        for k in range(2, 9):                                        # gates and gaps narrower than 2 k cells do not belong to it; wider ones only if it is not closed otherwise
            lab, _ = ND.label(ND.binary_erosion(free, iterations=k, border_value=1)); x, z = SC.middle(s.S['L']['pools']['swim']); c = lab[int((z - lo[1]) / step), int((x - lo[0]) / step)]; m = ND.binary_dilation(lab == c, iterations=k, mask=free)
            if not (m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any()): break
        else: log('WARNING: the courtyard is not closed at height', y)
        d, i = ND.distance_transform_edt(np.pad(m, 1), return_indices=True); s.court = dict(m=m, X=X, Z=Z, step=step, d=d[1:-1, 1:-1] * step, w=np.stack([X[np.clip(i[1] - 1, 0, nx - 1)], Z[np.clip(i[0] - 1, 0, nz - 1)]], -1)[1:-1, 1:-1]); log('courtyard', int(m.sum() * step * step), 'm2, x', X[m.any(0)][[0, -1]], 'z', Z[m.any(1)][[0, -1]]); return s.court
    def in_court(s, P, grow=0.):
        c = s.court; ix = ((P[:, 0] - c['X'][0]) / c['step'] + .5).astype(int); iz = ((P[:, 2] - c['Z'][0]) / c['step'] + .5).astype(int); ok = (ix >= 0) & (iz >= 0) & (ix < len(c['X'])) & (iz < len(c['Z'])); m = c['m']
        if grow: from scipy import ndimage as ND; m = ND.binary_dilation(m, iterations=int(round(grow / c['step'])))
        ok[ok] = m[iz[ok], ix[ok]]; return ok
    def washers(s):
        c = s.courtyard(); g = GROUPS.index; rng = np.random.default_rng(3); L = s.S['L']; V = next((q for q in L['statues'] if q['node'].startswith('venus')), dict(x=0, z=-10)); zz, xx = np.nonzero(c['m'] & (c['d'] > 2.4) & (c['d'] < 8)); o = rng.permutation(len(zz)); P = []
        for a, b in zip(zz[o], xx[o]):                               # spread evenly: no two closer than SPREAD
            p = np.array([c['X'][b], c['Z'][a]]); w = c['w'][a, b]; near = abs(w[0] - V['x']) < 13 and w[1] < V['z']       # the hall behind the Venus: lamps close to the wall, behind the statues
            if near and c['d'][a, b] > 4.6: continue
            if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (2.2 if near else SPREAD) ** 2 for q in P): P.append((p[0], p[1], w[0], w[1], near))
        P = np.array(P); n = len(P); D = P[:, 2:4] - P[:, :2]; dist = np.linalg.norm(D, axis=1); D /= dist[:, None]
        H = np.arange(3., 14.01, .5); top = np.full(n, 3.); O = np.stack([np.repeat(P[:, 0], len(H)), np.tile(H, n), np.repeat(P[:, 1], len(H))], 1); t, far = s.first(O, np.stack([np.repeat(D[:, 0], len(H)), np.zeros(n * len(H)), np.repeat(D[:, 1], len(H))], 1)); wall = (far.reshape(n, -1) < dist[:, None] + 1.6) & (t.reshape(n, -1) >= 0)
        for i in range(n): k = np.flatnonzero(~wall[i]); top[i] = H[k[0] - 1] if len(k) and k[0] > 0 else H[-1] if not len(k) else 3.
        y = 4.2 + (np.maximum(top, 5.5) - 4.2) * ((np.arange(n) * .618 + .1) % 1); zone = np.where(P[:, 4] > 0, 0, np.where(P[:, 3] > 8, 2, 1)); grp = np.where(zone == 0, g('apse'), g('ring')); T = np.stack([P[:, 2], .7 * y + 1.5, P[:, 3]], 1); O = np.stack([P[:, 0], y, P[:, 1]], 1); dr = T - O; dr /= np.linalg.norm(dr, axis=1, keepdims=True)
        R = np.zeros((n, 18), 'f4'); R[:, 0] = 1; R[:, 1:4] = O; R[:, 4:7] = dr; R[:, 8] = 1; R[:, 9:12] = np.array(GOLD) * (np.maximum(top, 4.5) / 8.5)[:, None] * 40; R[:, 12] = np.where(P[:, 4] > 0, 1.2, 1.9); R[:, 13] = .5; R[:, 15] = grp
        # low lamps at the pool's edge for the front of the cascade; a few far ones for what rises above the cornices (domes, drum)
        more = [[1, x, 2.0, V['z'] + 5.6, 0, -.26, -.966, .75, .97, *(np.array(GOLD) * 15), .6, .3, 0, g('apse'), 0, 0] for x in np.arange(-13, 13.1, 2.6) + V['x']]; x0, x1 = c['X'][c['m'].any(0)][[0, -1]]
        up = [[1, x, 12.5, 4, 0, .242, -.970, .86, .97, *(np.array(GOLD) * 450), 1., .5, 0, g('ring'), 0, 0] for x in np.linspace(x0 + 12, x1 - 12, 6)]      # narrow and turned upwards: nothing of it reaches the courtyard itself
        # measure what arrives and set the powers so that the walls get the irradiance in WALL
        S = s.S; e = int(s.base[1]); up_ = np.abs(S['gn'][:e, 1]) < .3; cen, gn = S['cen'][:e], S['gn'][:e]; q = np.flatnonzero(up_ & (S['area'][:e] > .02) & (cen[:, 1] > 2.8) & (cen[:, 1] < 7.5)); q = q[s.in_court(cen[q] + gn[q] * 1.2)]; q = rng.choice(q, min(12000, len(q)), p=S['area'][q] / S['area'][q].sum()); A = np.ascontiguousarray(cen[q] + gn[q] * .01); N = np.ascontiguousarray(gn[q])
        for z, k in enumerate(('apse', 'ring', 'arcade')):
            if not (zone == z).any(): continue
            v = s.direct(A, N, N, samples=4, cut=1e-4, mask=ARCH, lights=np.ascontiguousarray(R[zone == z]))[:, g('apse' if z == 0 else 'ring') * 3]; own = v > .3 * np.percentile(v, 90) if v.max() > 0 else v > 0; f = WALL[k] / np.percentile(v[own], 70) if own.any() else 1; R[zone == z, 9:12] *= f
            log('washers', k, int((zone == z).sum()), 'factor', round(float(f), 2), 'wall irradiance 10/50/90 %:', (np.percentile(v[own], [10, 50, 90]) * f).round(2) if own.any() else None)
        # a looser set that looks down: the deck and the foot of the walls get light from all the roofs around
        k = []
        for i in range(n):
            if all((P[i, 0] - P[j, 0]) ** 2 + (P[i, 1] - P[j, 1]) ** 2 > 4.4 ** 2 for j in k): k.append(i)
        low = R[k].copy(); d = np.stack([(P[k, 2] - P[k, 0]) * .5, np.full(len(k), -4.8), (P[k, 3] - P[k, 1]) * .5], 1); low[:, 2] = 4.8; low[:, 4:7] = d / np.linalg.norm(d, axis=1, keepdims=True); low[:, 7:9] = .09, .9; low[:, 9:12] = GOLD; low[:, 12] = 2.
        zz, xx = np.nonzero(c['m'] & (c['d'] > 1) & (c['d'] < 8)); o = rng.permutation(len(zz))[:5000]; O = np.stack([c['X'][xx[o]], np.full(len(o), 3.5), c['Z'][zz[o]]], 1); t, far = s.first(O, np.tile([[0, -1, 0]], (len(o), 1))); O[:, 1] -= far - .01; O = np.ascontiguousarray(O[t >= 0].astype('f4')); N = np.ascontiguousarray(np.tile(np.array([[0, 1, 0]], 'f4'), (len(O), 1)))
        v = s.direct(O, N, N, samples=4, cut=1e-5, mask=ARCH, lights=np.ascontiguousarray(low)).reshape(-1, 8, 3)[..., 0].sum(1); f = FLOOR / np.median(v[v > 0]); low[:, 9:12] *= f; log('deck lamps', len(k), 'power', round(float(f), 1), 'deck irradiance 10/50/90 %:', (np.percentile(v, [10, 50, 90]) * f).round(2))
        s.wall_top = top; return np.concatenate([R, low, np.array(more + up, 'f4')])
    # ---- kernels
    def direct(s, P, Ng, Ns, J=None, X=None, samples=8, cut=.002, mask=ALL, seed=1, lights=None):
        L = s.lights if lights is None else lights; E = np.empty((len(P), NC), 'f4'); s.lib.lb_direct(C.c_size_t(len(P)), ptr(P), ptr(Ng), ptr(Ns), ptr(J), ptr(X), len(L), ptr(L), samples, C.c_float(cut), C.c_uint(mask), C.c_uint32(seed), ptr(E)); return E
    def gather(s, P, Ng, Ns, J=None, X=None, spp=64, mask=ALL, seed=1, near=None):
        E = np.empty((len(P), NC), 'f4'); H = np.empty(len(P), 'f4'); ok = np.empty(len(P), 'f4'); A = np.empty(len(P), 'f4') if near is None else near; s.lib.lb_gather(C.c_size_t(len(P)), ptr(P), ptr(Ng), ptr(Ns), ptr(J), ptr(X), spp, C.c_uint(mask), C.c_uint32(seed), C.c_float(REACH), ptr(E), ptr(H), ptr(ok), ptr(A)); return E, H, ok
    def raster(s, m, R, grow=1.5, r0=0, r1=None):
        if r1 is None and R > 512: T = [s.raster(m, R, grow, a, min(R, a + 512)) for a in range(r0, R, 512)]; return {k: R if k == 'R' else np.concatenate([t[k] for t in T]) for k in T[0]}      # band by band: less memory
        r1 = r1 or R; n = R * (r1 - r0); tri = np.empty(n, 'i4'); P, Ng, Ns = (np.empty((n, 3), 'f4') for _ in range(3)); J = np.empty((n, 6), 'f4')
        s.lib.lb_raster(m, R, r0, r1, C.c_float(grow), ptr(tri), ptr(P), ptr(Ng), ptr(Ns), ptr(J)); i = np.flatnonzero(tri >= 0); T = dict(idx=i + r0 * R, tri=tri[i], P=np.ascontiguousarray(P[i]), Ng=np.ascontiguousarray(Ng[i]), Ns=np.ascontiguousarray(Ns[i]), J=np.ascontiguousarray(J[i]), R=R)
        X = np.empty((len(i), 4), 'f4'); s.lib.lb_extent(C.c_size_t(len(i)), ptr(T['P']), ptr(T['Ng']), ptr(T['J']), C.c_uint(ALL), ptr(X)); T['X'] = X; return T
    def set_map(s, m, R, idx, rad):
        a = np.zeros((R * R, NC), 'f2'); a[idx] = rad; s.lib.lb_radiance_map(m, R, ptr(a))
    def set_tri(s, a, rad): r = np.ascontiguousarray(rad.astype('f2')); s.lib.lb_radiance_tri(C.c_size_t(a), C.c_size_t(len(r)), ptr(r))
    # ---- step 1: what every surface radiates
    def cache(s, R=1024, bounces=(32, 48), samples=4, save=True):
        S = s.S; t0 = time.time(); el = []; b = int(s.base[1])
        for m in (1, 2): T = s.raster(m, R); el.append(('map', m, T, np.repeat(S['alb'][T['tri']], 1, 0)))
        el.append(('tri', b, dict(P=S['cen'][b:] + S['gn'][b:] * .002, Ng=S['gn'][b:], Ns=S['gn'][b:], J=None, X=None), S['alb'][b:])); log('elements', [len(e[2]['P']) for e in el], round(time.time() - t0, 1), 's')
        D = []
        for i, (k, a, T, al) in enumerate(el): D.append(s.direct(T['P'], T['Ng'], T['Ns'], T['J'], T['X'], samples=samples, cut=.004, seed=11 + i).astype('f2')); log('direct', k, round(time.time() - t0, 1), 's', D[-1].mean(0).reshape(8, 3)[:, 0].round(3))
        def publish(E): 
            for (k, a, T, al), e in zip(el, E):
                r = (e.astype('f4') * np.tile(al, (1, 8)) / math.pi)
                if k == 'map': s.set_map(a, R, T['idx'], r); (save and np.save(f'{CACHE}B{a}.npy', r.astype('f2')), save and np.save(f'{CACHE}B{a}_idx.npy', T['idx']))
                else: s.set_tri(a, r); save and np.save(f'{CACHE}Bt.npy', r.astype('f2'))
        publish(D)
        for q, spp in enumerate(bounces):
            E = []
            for i, (k, a, T, al) in enumerate(el):                   # props send back little light: a few rays are enough
                e, H, ok = s.gather(T['P'], T['Ng'], T['Ns'], T['J'], T['X'], spp=spp if k == 'map' else max(6, spp // 4), seed=100 * q + i); E.append(e.astype('f2')); log('bounce', q + 1, k, round(time.time() - t0, 1), 's', e.mean(0).reshape(8, 3)[:, 0].round(3))
            publish([(d.astype('f4') + e.astype('f4')) for d, e in zip(D, E)])
        json.dump({'R': R}, open(CACHE + 'cache.json', 'w'))
    def load_cache(s):
        R = json.load(open(CACHE + 'cache.json'))['R']
        for m in (1, 2): s.set_map(m, R, np.load(f'{CACHE}B{m}_idx.npy'), np.load(f'{CACHE}B{m}.npy'))
        r = np.load(f'{CACHE}Bt.npy'); s.set_tri(int(s.base[1]), r)

    # ---- step 2: one lightmap. Direct light at full size R, everything else at size Rg (its detail comes from contacts only)
    def lightmap(s, m, R, spp, Rg=None, samples=12, smooth=.12, rmax=.35, direct=True):              # direct=False: keep the crisp shadows of the run before
        name = {1: 'ground', 2: 'walls'}[m]; Rg = Rg or R; t0 = time.time(); K = 1 << 20
        def run(f, T, out): 
            for a in range(0, len(T['P']), K):
                q = {k: (T[k][a:a + K]) for k in ('P', 'Ng', 'Ns', 'J', 'X')}; f(q, a, out)
        g = s.lights[:, 15]; L, soft = s.lights[g == 0], s.lights[(g > 0) & (g != 7)]                # small lamps: crisp shadows. The floodlights' own light is computed live
        I, D = [], []
        for r in range(0, R if direct else 0, 512):                                                  # band by band: a 4096 map does not fit in memory at once
            T = s.raster(m, R, 1.25, r, min(R, r + 512)); I.append(T['idx']); D.append(s.direct(T['P'], T['Ng'], T['Ns'], T['J'], T['X'], samples=samples, cut=.0015, seed=31 + m + r, lights=L)[:, :3].astype('f2') if len(T['idx']) else np.empty((0, 3), 'f2'))
        if direct: I = np.concatenate(I); log(name, R, len(I), 'texels, lamps', round(time.time() - t0, 1), 's'); np.savez(f'{CACHE}{name}_direct.npz', idx=I, E=np.concatenate(D), R=R); del D, I, T
        G = s.raster(m, Rg, 1.25); n = len(G['P']); direct or s.lib.lb_no_normals(); E = np.empty((n, NC), 'f2'); H = np.empty(n, 'f4'); ok = np.empty(n, 'f4'); near = np.empty(n, 'f4')
        def fg(q, a, out): e, h, o = s.gather(**q, spp=spp, seed=57 + m + a, near=near[a:a + len(q['P'])]); e += s.direct(**q, samples=8, cut=.004, seed=91 + m + a, lights=soft); k = slice(a, a + len(e)); out[k] = e; H[k] = h; ok[k] = o
        P = None if direct else Parts('late_' + name, R, Rg, spp, n)
        if P:
            for a in range(0, n, 1 << 16):
                b = min(n, a + (1 << 16)); z = P.get(a)
                if z is None: fg({k: G[k][a:b] for k in ('P', 'Ng', 'Ns', 'J', 'X')}, a, E); P.put(a, E=E[a:b], H=H[a:b], ok=ok[a:b], near=near[a:b]); log(name, 'gather', round(b / n, 2), round(time.time() - t0, 1), 's')
                else: E[a:b], H[a:b], ok[a:b], near[a:b] = (z[k] for k in ('E', 'H', 'ok', 'near'))
        else: run(fg, G, E)
        log('gather', round(time.time() - t0, 1), 's'); step = np.maximum(np.linalg.norm(G['J'][:, :3], axis=1), np.linalg.norm(G['J'][:, 3:], axis=1))
        rmin = np.ascontiguousarray(np.clip(step * 1.6, .01, rmax * .9).astype('f4')); w = np.ascontiguousarray(np.where(ok > .3, ok, 0).astype('f4')); O = np.empty((n, NC), 'f2')
        for a in range(0, NC, 6):                                                                    # six channels at a time keep the memory small
            e = np.ascontiguousarray(E[:, a:a + 6].astype('f4')); o = np.empty_like(e); s.lib.lb_smooth(C.c_size_t(n), ptr(G['P']), ptr(G['Ns']), ptr(w), ptr(H), ptr(rmin), C.c_float(smooth), C.c_float(rmax), ptr(e), ptr(o), 6); O[:, a:a + 6] = o
        def smoothed(v): e = np.ascontiguousarray(v[:, None].astype('f4')); o = np.empty_like(e); s.lib.lb_smooth(C.c_size_t(n), ptr(G['P']), ptr(G['Ns']), ptr(w), ptr(H), ptr(rmin), C.c_float(smooth * .6), C.c_float(rmax * .5), ptr(e), ptr(o), 1); return o[:, 0].astype('f2')
        log('smooth', round(time.time() - t0, 1), 's'); np.savez(f'{CACHE}{name}_gather.npz', idx=G['idx'], E=O, ok=ok, near=smoothed(near), R=Rg); P and P.clear()
    # ---- step 3: light volume
    def volume(s, groups=24, rays=32):
        t0 = time.time(); c = s.court; m = c['m']; cell = VOL['cell']; lo, hi = (np.array([c['X'][m.any(0)][i], c['Z'][m.any(1)][i]]) for i in (0, -1)); lo = np.floor((lo - 1) / 2 / cell) * 2 * cell; nx, nz = (int(math.ceil((hi[i] + 1 - lo[i]) / 2 / cell)) * 2 for i in (0, 1)); ny = VOL['ny']
        X = lo[0] + (np.arange(nx) + .5) * cell; Z = lo[1] + (np.arange(nz) + .5) * cell; Y, dY = levels(); log('grid', nx, ny, nz, 'from', lo)
        O = np.zeros((ny, nz, nx, 4, NC), 'f2'); ok = np.zeros((ny, nz, nx), 'f4')
        for k in range(ny):
            f = 1 if k < VOL['fine'] else 2; x = X.reshape(-1, f).mean(1); z = Z.reshape(-1, f).mean(1); zz, xx = np.meshgrid(z, x, indexing='ij'); P = np.stack([xx, np.full_like(xx, Y[k]), zz], -1).reshape(-1, 3).astype('f4')
            H = np.tile(np.array([[.56 * cell * f, dY[k] * .55, .56 * cell * f]], 'f4'), (len(P), 1)); o = np.empty((len(P), 4, NC), 'f4'); q = np.empty(len(P), 'f4'); L = s.lights[s.lights[:, 15] != 7]
            i = np.flatnonzero(s.in_court(P, 1.5) | (Y[k] > 8.5));                                    # below the cornices only the courtyard itself is ever seen
            pi, hi = np.ascontiguousarray(P[i]), np.ascontiguousarray(H[i]); oi = np.empty((len(i), 4, NC), 'f4'); qi = np.empty(len(i), 'f4')
            s.lib.lb_probes(C.c_size_t(len(i)), ptr(pi), ptr(hi), C.c_float(-.13), groups, rays, len(L), ptr(L), C.c_float(2e-5), C.c_uint(ARCH | SOLID | WATER), C.c_uint(ARCH | SOLID), C.c_uint32(77 + k), ptr(oi), ptr(qi))
            o[:] = 0; q[:] = 0; o[i] = oi; q[i] = qi; o = o.reshape(len(z), len(x), 4, NC); q = q.reshape(len(z), len(x)); O[k] = np.repeat(np.repeat(o, f, 0), f, 1); ok[k] = np.repeat(np.repeat(q, f, 0), f, 1); log('level', k, 'y', round(float(Y[k]), 2), round(time.time() - t0, 1), 's valid', round(float((q > .2).mean()), 3))
        np.savez(CACHE + 'volume.npz', O=O, ok=ok, min=[lo[0], VOL['y0'], lo[1]], size=[nx * cell, VOL['h'], nz * cell])

# The grid of the volume: x, z evenly spaced around the courtyard, y denser near the ground: v = log2(1 + (y - y0) / warp) / log2(1 + h / warp)
VOL = dict(cell=.5, y0=-.25, h=14.25, ny=18, warp=1.2, fine=10)                       # fine: levels kept at full resolution
def levels():
    n = VOL['ny']; s, h = VOL['warp'], VOL['h']; f = lambda v: VOL['y0'] + s * ((1 + h / s) ** v - 1); e = f(np.arange(n + 1) / n); return f((np.arange(n) + .5) / n), np.diff(e) / 2

# ---- step 4: weigh the groups and write the files for the page
# Weight of each light group (red, green, blue); the same for lightmaps and volume.
MIX = {g: (1, 1, 1) for g in GROUPS}; MIX['sky'] = (1.15, 1.1, 1.05); MIX['apse'] = (.5, .5, .5); MIX['ring'] = (.75, .75, .75)      # measured on the finished page: shadow of Venus .6 of the wall beside it, wings .6 of the lit apse
SCALE = 8.0                              # irradiance that a full white lightmap texel stands for (LIGHTMAPS.scale in scene_data.js)
def weights(mix=None): m = {**MIX, **(mix or {})}; return np.array([m[g] for g in GROUPS], 'f4').reshape(-1)
def mixed(E, w): return (E.astype('f4') * w).reshape(len(E), 8, 3).sum(1)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - .055)

def fill(img, ok, rounds=40):
    """Grows valid texels outwards (nearest neighbours first), then fills what is left from ever coarser copies."""
    import cv2
    img = img * ok[..., None]; w = ok.astype('f4')
    for _ in range(rounds):
        k = np.ones((3, 3), 'f4'); s = cv2.filter2D(img, -1, k, borderType=cv2.BORDER_CONSTANT); n = cv2.filter2D(w, -1, k, borderType=cv2.BORDER_CONSTANT); new = (w == 0) & (n > 0)
        if not new.any(): break
        img[new] = s[new] / n[new][:, None]; w[new] = 1
    if (w == 0).any():
        h = img.shape[0] // 2
        if h >= 4: a = cv2.resize(img * w[..., None], (h, h), interpolation=cv2.INTER_AREA); b = cv2.resize(w, (h, h), interpolation=cv2.INTER_AREA); c = fill(a / np.maximum(b, 1e-6)[..., None], b > 0, 2); u = cv2.resize(c, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR); img = np.where(w[..., None] > 0, img, u)
    return img

def lightmap_image(name, w):
    import cv2
    d = np.load(f'{CACHE}{name}_direct.npz'); g = np.load(f'{CACHE}{name}_gather.npz'); R, Rg = int(d['R']), int(g['R'])
    E = np.zeros((Rg * Rg, 3), 'f4'); v = np.zeros(Rg * Rg, bool); E[g['idx']] = mixed(g['E'], w) * (1 - CONTACT[name] * np.clip(g['near'].astype('f4') if 'near' in g else 0, 0, 1))[:, None] if 'near' in g else mixed(g['E'], w); v[g['idx']] = g['ok'] > .35; E = fill(E.reshape(Rg, Rg, 3), v.reshape(Rg, Rg))
    D = np.zeros((R * R, 3), 'f4'); D[d['idx']] = d['E'].astype('f4') * w[:3]; c = np.zeros(R * R, bool); c[d['idx']] = True; c = c.reshape(R, R)
    c &= cv2.resize(v.reshape(Rg, Rg).astype('u1'), (R, R), interpolation=cv2.INTER_NEAREST).astype(bool); D = fill(D.reshape(R, R, 3), c)
    return D + (cv2.resize(E, (R, R), interpolation=cv2.INTER_LINEAR) if R != Rg else E)

def encode(y, path, quality):
    """WebP through sharp: its conversion keeps the colours of small areas (cv2 leaves blotches in dim light)."""
    import cv2
    cv2.imwrite(path + '.png', y[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1]); js = f"require('{W}node_modules/sharp')('{path}.png',{{limitInputPixels:false}}).webp({{quality:{quality},smartSubsample:true,effort:4}}).toFile('{path}').catch(e=>{{console.error(e);process.exit(1)}})"
    subprocess.run(['node', '-e', js], check=True); os.remove(path + '.png')

def write_lightmap(name, w, quality=96, out=None):
    import cv2
    e = lightmap_image(name, w); log(name, 'irradiance percentiles 50 90 99 99.9:', np.percentile(e.max(2), [50, 90, 99, 99.9]).round(2)); y = srgb(e / SCALE)
    y = np.clip(y * 255 + np.random.default_rng(1).uniform(-.5, .5, y.shape[:2] + (1,)), 0, 255).round().astype('u1'); out = out or OUT + NAMES[name]; t = f'/tmp/light/lm_{name}.webp'
    encode(y, t, quality); log(out, os.path.getsize(t) // 1024, 'kB'); subprocess.run(['cp', t, out + '.tmp'], check=True); os.replace(out + '.tmp', out)

def write_volume(w, out=None):
    import gzip, base64
    z = np.load(CACHE + 'volume.npz'); ok = z['ok'] > .2; ny, nz, nx = ok.shape; O = z['O']; A = np.stack([mixed(O[..., q, :].reshape(-1, NC), w).reshape(ny, nz, nx, 3) for q in range(4)], -2)   # a0, a1x, a1y, a1z
    # fill the cells inside walls and ground from their nearest valid neighbours
    v = ok.copy(); A[~v] = 0
    for _ in range(300):
        if v.all(): break
        s = np.zeros_like(A); n = np.zeros(v.shape, 'f4')
        for ax, wt in ((0, 1.), (1, 1.), (2, 1.)):
            for d in (-1, 1):
                sl = [slice(None)] * 3; tl = [slice(None)] * 3; sl[ax] = slice(None, -1) if d > 0 else slice(1, None); tl[ax] = slice(1, None) if d > 0 else slice(None, -1); s[tuple(tl)] += A[tuple(sl)] * v[tuple(sl)][..., None, None]; n[tuple(tl)] += v[tuple(sl)]
        new = ~v & (n > 0); A[new] = s[new] / n[new][:, None, None]; v |= new
    phi = np.clip(A[..., 0, :] * 4 * np.pi, .015, 90); a1 = A[..., 1:, :]                                       # fluence; first moments [xyz][rgb]
    dA = (a1[..., 0] * .4 + a1[..., 1] * .6) / np.maximum(A[..., 0, 0] * .4 + A[..., 0, 1] * .6, 1e-9)[..., None]; dB = a1[..., 2] / np.maximum(A[..., 0, 2], 1e-9)[..., None]
    g = np.log2(phi[..., 1]); rg = np.log2(phi[..., 0] / phi[..., 1]); bg = np.log2(phi[..., 2] / phi[..., 1]); rng = [float(g.min()) - .01, float(g.max()) + .01, float(min(rg.min(), bg.min())) - .01, float(max(rg.max(), bg.max())) + .01]
    q = lambda x, a, b: np.clip((x - a) / (b - a) * 255, 0, 255).round().astype('u1'); dq = lambda x: np.clip(x * 127 + 128, 1, 255).round().astype('u1')
    P = [q(g, rng[0], rng[1]), q(rg, rng[2], rng[3]), q(bg, rng[2], rng[3])] + [dq(dA[..., i]) for i in range(3)] + [dq(dB[..., i]) for i in range(3)]; body = bytearray()
    for p in P:
        for k in range(ny):
            t = p[k] if k < VOL['fine'] else p[k][::2, ::2]; d = t.copy(); d[:, 1:] = t[:, 1:] - t[:, :-1]; d[1:, 0] = t[1:, 0] - t[:-1, 0]; body += d.tobytes()
    head = json.dumps(dict(dim=[nx, ny, nz], min=z['min'].tolist(), size=z['size'].tolist(), warp=VOL['warp'], fine=VOL['fine'], range=rng)).encode(); head += b' ' * (-len(head) % 4); raw = np.uint32(len(head)).tobytes() + head + bytes(body); gz = gzip.compress(raw, 9)
    t = json.dumps(dict(format='light volume, gzip, see lighting.js unpackVolume()', encoding='base64', data=base64.b64encode(gz).decode())); out = out or OUT + NAMES['volume']; open(out + '.tmp', 'w').write(t); os.replace(out + '.tmp', out)
    log(out, len(raw) // 1024, '->', len(gz) // 1024, '->', len(t) // 1024, 'kB; fluence green percentiles', np.percentile(phi[..., 1][ok], [1, 10, 50, 90, 99]).round(3), 'range', np.round(rng, 2)); return A, ok

def mix(names=(), w=None):
    w = weights() if w is None else w
    for n in names or ('ground', 'walls', 'volume'):
        if n == 'volume' and os.path.exists(CACHE + 'volume.npz'): write_volume(w)
        elif n != 'volume' and os.path.exists(f'{CACHE}{n}_gather.npz'): write_lightmap(n, w)

if __name__ == '__main__':
    cmd = sys.argv[1]; A = sys.argv[2:]; q = QUALITY[next((a for a in A if a in QUALITY), 'draft')]; A = [a for a in A if a not in QUALITY]
    if cmd == 'mix': mix(A); sys.exit()
    b = Baker(); VOL['cell'] = q['cell']; t = time.time()
    if cmd in ('all', 'cache'): b.cache(*q['cache'])
    else: b.load_cache()
    if cmd in ('all', 'volume'): b.volume(*q['volume']); mix(['volume'])                             # the page can already use that
    if cmd in ('all', 'map'):
        for i, n in ((1, 'ground'), (2, 'walls')):
            if cmd == 'all' or n in A: b.lightmap(i, *q[n]); mix([n])
    log('done in', round((time.time() - t) / 60, 1), 'minutes')
