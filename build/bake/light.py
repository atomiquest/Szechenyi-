"""Precomputed light of the courtyard. Order of work (each step keeps its result in CACHE):
  light.py cache              what every surface radiates, three bounces (needed by the two steps below)
  light.py map ground|walls SIZE SPP     one lightmap, all light groups separately
  light.py volume [QUALITY]   light field on a grid, all light groups separately
  light.py mix                weighs the groups (MIX) and writes site/tex/lm_*.webp and site/tex/light_volume.json
Light groups are baked side by side, so their balance can be changed with `mix` alone."""
import ctypes, importlib.util, json, math, os, subprocess, sys, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene as SC
W, B = SC.W, SC.B; CACHE = os.environ.get('LIGHT_CACHE', '/tmp/light/cache/'); OUT = os.environ.get('LIGHT_OUT', W + 'site/tex/'); os.makedirs(CACHE, exist_ok=True)
GROUPS = ['lamps', 'sky', 'windows', 'pools', 'apse', 'ring', 'arcade', 'floods']; NC = 24
ARCH, SOLID, FINE, WATER, PEOPLE = 1, 2, 4, 8, 16; ALL = ARCH | SOLID | FINE | WATER
POOL = np.array([(.45, .90, 1.35), (.60, .85, .80), (.55, .90, 1.0)], 'f4') * .40   # glow of the swim, thermal and leisure pool (radiance)
LIB = os.path.join(os.path.dirname(os.path.dirname(importlib.util.find_spec('embreex').origin)), 'embreex.libs')      # Embree comes with this wheel

def compiled():
    so, src = B + 'lb.so', B + 'lb.cpp'
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        emb = [f for f in os.listdir(LIB) if f.startswith('libembree4')][0]
        subprocess.run(['g++', '-O3', '-march=native', '-ffast-math', '-fno-finite-math-only', '-std=c++17', '-shared', '-fPIC', '-o', so, src, f'{LIB}/{emb}', f'-Wl,-rpath,{LIB}', '-lpthread'], check=True)
    return ctypes.CDLL(so)

def ptr(a): return None if a is None else a.ctypes.data_as(ctypes.c_void_p)
def cut(q): a, b = (math.sin(math.radians(v)) for v in q.get('cut', [0, 0])); return (b, 1 / (b - a)) if 'cut' in q else (9, 1)
def log(*a): print(time.strftime('%H:%M:%S'), *a, flush=True)
C = ctypes

class Baker:
    def __init__(s, threads=2):
        t = time.time(); s.lib = compiled(); S = s.S = SC.build(); o = np.argsort(S['grp'], kind='stable')
        for k in ('F', 'mat', 'uv', 'map', 'grp', 'inst', 'cen', 'area', 'gn', 'alb', 'emit', 'pool'): S[k] = np.ascontiguousarray(S[k][o])
        s.base = np.concatenate([[0], np.cumsum(np.bincount(S['grp'], minlength=5))]).astype(np.uintp)
        two = np.isin(S['mat'], [SC.MATS.index(m) for m in ('foliage', 'cloth', 'bark', 'hair')]).astype('u1')
        w = S['grp'] == 3; S['emit'][w] = POOL[S['pool'][w]]; eg = np.zeros(len(S['F']), 'u1'); eg[S['emit'].max(1) > 0] = 3; eg[w] = 4
        e = s.lib.lb_init(C.c_size_t(len(S['V'])), ptr(S['V']), ptr(S['N']), C.c_size_t(len(S['F'])), ptr(S['F']), ptr(S['uv']), ptr(S['map']), ptr(two), ptr(S['emit']), ptr(eg), ptr(s.base), threads); assert e == 0, e
        sk = S['sky']; s.lib.lb_sky(sk.shape[0], sk.shape[1], ptr(np.ascontiguousarray(sk)), C.c_float(1), ptr(np.array([.004, .005, .008], 'f4')))
        s.lights = s.light_list(); log('scene', len(S['F']), 'triangles', len(s.lights), 'lights', round(time.time() - t, 1), 's')
    def light_list(s):
        out = []; g = GROUPS.index
        for l in s.S['lights']:
            d = l.get('dir', [0, 1, 0]); c = l.get('cos', [0, 0]); out.append([1 if 'dir' in l else 0, *l['pos'], *d, *c, *l['color'], l['r'], .5 if 'dir' in l else l['r'] * 1.15, 0, g(l['group'])])
        S = s.S; rng = np.random.default_rng(5)
        for it, (R, sc, T) in zip(S['items'], S['place']):          # small lights in the firs: radiant intensity = radiance x surface / 4
            for m, v, f in S['globes'].get(it['name'], []):
                if m != 'fairy': continue
                w = (v * sc) @ R.T + T; t = w[f]; a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2; k = 10
                for p in t.mean(1)[rng.choice(len(t), k, replace=False)]: out.append([0, *p, 0, 1, 0, 0, 0, *(np.array([1.0, .56, .22]) * 5 * a / 4 / k), .03, .05, 0, 0])
        out = [l + [9, 1] for l in out]
        for q in S['L']['spots']:                                    # the six floodlights, exactly as in lighting.js
            d = np.array(q['tgt']) - np.array(q['pos']); d = d / np.linalg.norm(d); h = math.radians(q['half']); out.append([2, *q['pos'], *d, math.cos(h), math.cos(h * .55), *(np.array(q['color']) * q['power'] / 10), .05, q['near'], q['far'], 7, *cut(q)])
        return np.array(out, 'f4')
    # ---- kernels
    def direct(s, P, Ng, Ns, J=None, X=None, samples=8, cut=.002, mask=ALL, seed=1, lights=None):
        L = s.lights if lights is None else lights; E = np.empty((len(P), NC), 'f4'); s.lib.lb_direct(C.c_size_t(len(P)), ptr(P), ptr(Ng), ptr(Ns), ptr(J), ptr(X), len(L), ptr(L), samples, C.c_float(cut), C.c_uint(mask), C.c_uint32(seed), ptr(E)); return E
    def gather(s, P, Ng, Ns, J=None, X=None, spp=64, mask=ALL, seed=1):
        E = np.empty((len(P), NC), 'f4'); H = np.empty(len(P), 'f4'); ok = np.empty(len(P), 'f4'); s.lib.lb_gather(C.c_size_t(len(P)), ptr(P), ptr(Ng), ptr(Ns), ptr(J), ptr(X), spp, C.c_uint(mask), C.c_uint32(seed), ptr(E), ptr(H), ptr(ok)); return E, H, ok
    def raster(s, m, R, grow=1.5):
        n = R * R; tri = np.empty(n, 'i4'); P, Ng, Ns = (np.empty((n, 3), 'f4') for _ in range(3)); J = np.empty((n, 6), 'f4')
        s.lib.lb_raster(m, R, C.c_float(grow), ptr(tri), ptr(P), ptr(Ng), ptr(Ns), ptr(J)); i = np.flatnonzero(tri >= 0); T = dict(idx=i, tri=tri[i], P=np.ascontiguousarray(P[i]), Ng=np.ascontiguousarray(Ng[i]), Ns=np.ascontiguousarray(Ns[i]), J=np.ascontiguousarray(J[i]), R=R)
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
            for i, (k, a, T, al) in enumerate(el): e, H, ok = s.gather(T['P'], T['Ng'], T['Ns'], T['J'], T['X'], spp=spp, seed=100 * q + i); E.append(e.astype('f2')); log('bounce', q + 1, k, round(time.time() - t0, 1), 's', e.mean(0).reshape(8, 3)[:, 0].round(3))
            publish([(d.astype('f4') + e.astype('f4')) for d, e in zip(D, E)])
        json.dump({'R': R}, open(CACHE + 'cache.json', 'w'))
    def load_cache(s):
        R = json.load(open(CACHE + 'cache.json'))['R']
        for m in (1, 2): s.set_map(m, R, np.load(f'{CACHE}B{m}_idx.npy'), np.load(f'{CACHE}B{m}.npy'))
        r = np.load(f'{CACHE}Bt.npy'); s.set_tri(int(s.base[1]), r)

    # ---- step 2: one lightmap. Direct light at full size R, everything else at size Rg (its detail comes from contacts only)
    def lightmap(s, m, R, spp, Rg=None, samples=12, smooth=.12, rmax=.35):
        name = {1: 'ground', 2: 'walls'}[m]; Rg = Rg or R; t0 = time.time(); T = s.raster(m, R, 1.25); n = len(T['P']); log(name, R, n, 'texels'); K = 1 << 20
        def run(f, T, out): 
            for a in range(0, len(T['P']), K):
                q = {k: (T[k][a:a + K]) for k in ('P', 'Ng', 'Ns', 'J', 'X')}; f(q, a, out)
        D = np.empty((n, 3), 'f2'); g = s.lights[:, 15]; L, soft = s.lights[g == 0], s.lights[(g > 0) & (g != 7)]     # small lamps: crisp shadows. The floodlights' own light is computed live
        def fd(q, a, out): out[a:a + len(q['P'])] = s.direct(**q, samples=samples, cut=.0015, seed=31 + m + a, lights=L)[:, :3]
        run(fd, T, D); log('direct', round(time.time() - t0, 1), 's'); np.savez(f'{CACHE}{name}_direct.npz', idx=T['idx'], E=D, R=R); del D
        G = T if Rg == R else s.raster(m, Rg, 1.25); n = len(G['P']); E = np.empty((n, NC), 'f2'); H = np.empty(n, 'f4'); ok = np.empty(n, 'f4')
        def fg(q, a, out): e, h, o = s.gather(**q, spp=spp, seed=57 + m + a); e += s.direct(**q, samples=8, cut=.004, seed=91 + m + a, lights=soft); k = slice(a, a + len(e)); out[k] = e; H[k] = h; ok[k] = o
        run(fg, G, E); log('gather', round(time.time() - t0, 1), 's'); step = np.maximum(np.linalg.norm(G['J'][:, :3], axis=1), np.linalg.norm(G['J'][:, 3:], axis=1))
        rmin = np.ascontiguousarray(np.clip(step * 1.6, .01, rmax * .9).astype('f4')); w = np.ascontiguousarray(np.where(ok > .3, ok, 0).astype('f4')); O = np.empty((n, NC), 'f2')
        for a in range(0, NC, 6):                                                                    # six channels at a time keep the memory small
            e = np.ascontiguousarray(E[:, a:a + 6].astype('f4')); o = np.empty_like(e); s.lib.lb_smooth(C.c_size_t(n), ptr(G['P']), ptr(G['Ns']), ptr(w), ptr(H), ptr(rmin), C.c_float(smooth), C.c_float(rmax), ptr(e), ptr(o), 6); O[:, a:a + 6] = o
        log('smooth', round(time.time() - t0, 1), 's'); np.savez(f'{CACHE}{name}_gather.npz', idx=G['idx'], E=O, ok=ok, R=Rg)
    # ---- step 3: light volume
    def volume(s, groups=24, rays=32):
        t0 = time.time(); nx, nz, ny = VOL['dim']; X = VOL['min'][0] + (np.arange(nx) + .5) * VOL['size'][0] / nx; Z = VOL['min'][2] + (np.arange(nz) + .5) * VOL['size'][2] / nz; Y, dY = levels()
        O = np.zeros((ny, nz, nx, 4, NC), 'f2'); ok = np.zeros((ny, nz, nx), 'f4')
        for k in range(ny):
            f = 1 if k < VOL['fine'] else 2; x = X.reshape(-1, f).mean(1); z = Z.reshape(-1, f).mean(1); zz, xx = np.meshgrid(z, x, indexing='ij'); P = np.stack([xx, np.full_like(xx, Y[k]), zz], -1).reshape(-1, 3).astype('f4')
            H = np.tile(np.array([[.28 * f, dY[k] * .55, .28 * f]], 'f4'), (len(P), 1)); o = np.empty((len(P), 4, NC), 'f4'); q = np.empty(len(P), 'f4'); L = s.lights[s.lights[:, 15] != 7]
            # points far outside the courtyard ring are never seen
            ax = np.maximum(np.abs(P[:, 0]) - 30, 0); keep = np.where(ax > 0, np.hypot(ax, P[:, 2] - .5) < 31, True); i = np.flatnonzero(keep); pi, hi = np.ascontiguousarray(P[i]), np.ascontiguousarray(H[i]); oi = np.empty((len(i), 4, NC), 'f4'); qi = np.empty(len(i), 'f4')
            s.lib.lb_probes(C.c_size_t(len(i)), ptr(pi), ptr(hi), C.c_float(-.13), groups, rays, len(L), ptr(L), C.c_float(2e-5), C.c_uint(ARCH | SOLID | WATER), C.c_uint(ARCH | SOLID), C.c_uint32(77 + k), ptr(oi), ptr(qi))
            o[:] = 0; q[:] = 0; o[i] = oi; q[i] = qi; o = o.reshape(len(z), len(x), 4, NC); q = q.reshape(len(z), len(x)); O[k] = np.repeat(np.repeat(o, f, 0), f, 1); ok[k] = np.repeat(np.repeat(q, f, 0), f, 1); log('level', k, 'y', round(float(Y[k]), 2), round(time.time() - t0, 1), 's valid', round(float((q > .2).mean()), 3))
        np.savez(CACHE + 'volume.npz', O=O, ok=ok)

# The grid: x, z evenly spaced, y denser near the ground: v = log2(1 + (y - y0) / s) / log2(1 + H / s)
VOL = dict(min=(-60., -.25, -29.5), size=(120., 14.25, 60.), dim=(240, 120, 18), warp=1.2, fine=10)      # dim: x, z, y; fine: levels kept at full resolution
def levels():
    n = VOL['dim'][2]; s, h = VOL['warp'], VOL['size'][1]; f = lambda v: VOL['min'][1] + s * ((1 + h / s) ** v - 1); e = f(np.arange(n + 1) / n); return f((np.arange(n) + .5) / n), np.diff(e) / 2

# ---- step 4: weigh the groups and write the files for the page
# Weight of each light group (red, green, blue); the same for lightmaps and volume.
MIX = dict(lamps=(1, 1, 1), sky=(1, 1, 1), windows=(1, 1, 1), pools=(1, 1, 1), apse=(1, 1, 1), ring=(1, 1, 1), arcade=(1, 1, 1), floods=(1, 1, 1))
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
    E = np.zeros((Rg * Rg, 3), 'f4'); v = np.zeros(Rg * Rg, bool); E[g['idx']] = mixed(g['E'], w); v[g['idx']] = g['ok'] > .35; E = fill(E.reshape(Rg, Rg, 3), v.reshape(Rg, Rg))
    D = np.zeros((R * R, 3), 'f4'); D[d['idx']] = d['E'].astype('f4') * w[:3]; c = np.zeros(R * R, bool); c[d['idx']] = True; c = c.reshape(R, R)
    c &= cv2.resize(v.reshape(Rg, Rg).astype('u1'), (R, R), interpolation=cv2.INTER_NEAREST).astype(bool); D = fill(D.reshape(R, R, 3), c)
    return D + (cv2.resize(E, (R, R), interpolation=cv2.INTER_LINEAR) if R != Rg else E)

def write_lightmap(name, w, quality=92, out=None):
    import cv2
    e = lightmap_image(name, w); log(name, 'irradiance percentiles 50 90 99 99.9:', np.percentile(e.max(2), [50, 90, 99, 99.9]).round(2)); y = srgb(e / SCALE)
    y = np.clip(y * 255 + np.random.default_rng(1).uniform(-.5, .5, y.shape[:2] + (1,)), 0, 255).round().astype('u1'); out = out or f'{OUT}lm_{name}.webp'; t = f'/tmp/light/lm_{name}.webp'
    cv2.imwrite(t, y[..., ::-1], [cv2.IMWRITE_WEBP_QUALITY, quality]); log(out, os.path.getsize(t) // 1024, 'kB'); subprocess.run(['cp', t, out + '.tmp'], check=True); os.replace(out + '.tmp', out)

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
    phi = np.maximum(A[..., 0, :] * 4 * np.pi, 1e-5); a1 = A[..., 1:, :]                                       # fluence; first moments [xyz][rgb]
    dA = (a1[..., 0] * .4 + a1[..., 1] * .6) / np.maximum(A[..., 0, 0] * .4 + A[..., 0, 1] * .6, 1e-9)[..., None]; dB = a1[..., 2] / np.maximum(A[..., 0, 2], 1e-9)[..., None]
    g = np.log2(phi[..., 1]); rg = np.log2(phi[..., 0] / phi[..., 1]); bg = np.log2(phi[..., 2] / phi[..., 1]); rng = [float(g.min()) - .01, float(g.max()) + .01, float(min(rg.min(), bg.min())) - .01, float(max(rg.max(), bg.max())) + .01]
    q = lambda x, a, b: np.clip((x - a) / (b - a) * 255, 0, 255).round().astype('u1'); dq = lambda x: np.clip(x * 127 + 128, 1, 255).round().astype('u1')
    P = [q(g, rng[0], rng[1]), q(rg, rng[2], rng[3]), q(bg, rng[2], rng[3])] + [dq(dA[..., i]) for i in range(3)] + [dq(dB[..., i]) for i in range(3)]; body = bytearray()
    for p in P:
        for k in range(ny):
            t = p[k] if k < VOL['fine'] else p[k][::2, ::2]; d = t.copy(); d[:, 1:] = t[:, 1:] - t[:, :-1]; d[1:, 0] = t[1:, 0] - t[:-1, 0]; body += d.tobytes()
    head = json.dumps(dict(dim=[nx, ny, nz], fine=VOL['fine'], range=rng)).encode(); head += b' ' * (-len(head) % 4); raw = np.uint32(len(head)).tobytes() + head + bytes(body); z = gzip.compress(raw, 9)
    t = json.dumps(dict(format='light volume, gzip, see lighting.js unpackVolume()', encoding='base64', data=base64.b64encode(z).decode())); out = out or OUT + 'light_volume.json'; open(out + '.tmp', 'w').write(t); os.replace(out + '.tmp', out)
    log(out, len(raw) // 1024, '->', len(z) // 1024, '->', len(t) // 1024, 'kB; fluence green percentiles', np.percentile(phi[..., 1][ok], [1, 10, 50, 90, 99]).round(3), 'range', np.round(rng, 2)); return A, ok

if __name__ == '__main__':
    cmd = sys.argv[1]; A = sys.argv[2:]; b = Baker() if cmd != 'mix' else None
    if cmd == 'speed':
        T = b.raster(1, 1024); n = 60000; i = np.random.default_rng(1).choice(len(T['P']), n, replace=False); g = {k: np.ascontiguousarray(T[k][i]) for k in ('P', 'Ng', 'Ns', 'J', 'X')}
        t = time.time(); E = b.direct(**g, samples=4); log('direct', round(time.time() - t, 2), 's for', n, E.mean(0).reshape(8, 3)[:, 0].round(3))
        t = time.time(); E, H, ok = b.gather(**g, spp=64); d = time.time() - t; log('gather', round(n * 64 / d / 1e6, 2), 'M rays/s', E.mean(0).reshape(8, 3).round(3).tolist(), 'ok', ok.mean().round(3), 'H', np.percentile(H, [5, 50, 95]).round(2))
    if cmd == 'cache': b.cache()
    if cmd == 'map': b.load_cache(); b.lightmap({'ground': 1, 'walls': 2}[A[0]], int(A[1]), int(A[2]), int(A[3]) if len(A) > 3 else None)
    if cmd == 'volume': b.load_cache(); b.volume(*map(int, A))
    if cmd == 'mix':                                # light.py mix [ground] [walls] [volume]; default: whatever has been baked
        w = weights()
        for n in A or ['ground', 'walls', 'volume']:
            if n == 'volume' and os.path.exists(CACHE + 'volume.npz'): write_volume(w)
            elif n != 'volume' and os.path.exists(f'{CACHE}{n}_gather.npz'): write_lightmap(n, w)
