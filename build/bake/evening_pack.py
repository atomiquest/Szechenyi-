"""Files for site/js/light_layers.js out of the baked groups (light.py) and the sky bake (evening.py):
  tex/ev_ground.webp, ev_walls.webp                 2048 px: fine structure of the day sky's light, as the ratio to the coarse map
  tex/ev_ground_low.webp, ev_walls_low.webp         two tiles of 512 px: coarse map of the day sky | blue-hour sky as the ratio to it
  tex/ev_ground_shares.webp, ev_walls_shares.webp   six grey tiles of 1024 px: shares of lamps, windows, pools | apse, attic, floods in the electric light (the rest is `ring`)
  tex/ev_light.json                                 numbers: the coarsest step of the maps, colours of the groups, and the light volume (planes side by side in one grey WebP picture)
Grey tiles, because the colours of a WebP picture have half the resolution: three shares in one colour picture would run into each other.
Light spans many powers of two and is multiplied by up to 150, so nothing is stored as plain brightness. A map is a small stack: 64 px in steps of
1/20 octave, on top of it 512 px and 2048 px as logarithmic differences. Differences close to zero have by far the finest steps (code()), so even
walls and level ground come out without any visible step although every file has 8 bits only."""
import base64, io, json, os, subprocess, numpy as np, cv2
import light as B
from light import log, W, NC
OUT = os.environ.get('LIGHT_OUT', B.SC.SITE + '/tex/'); LUM = np.array([.2126, .7152, .0722], 'f4'); EL = ['lamps', 'windows', 'pools', 'apse', 'attic', 'floods', 'ring']; GI = [B.GROUPS.index(g) for g in EL]
SPAN, BEND = 4., .75                  # largest difference in octaves; 1 = even steps
LOW = (-9., 2.)                       # octaves of the 64 px map
DAY_CONTACT = .6                      # by day the emphasis of contact shadows is weaker: the bright sky draws them well enough itself

def code(x, span=SPAN): x = np.clip(x / span, -1, 1); return 128 + 127 * np.sign(x) * np.abs(x) ** BEND
def decode(c, span=SPAN): x = (c.astype('f4') - 128) / 127; return np.sign(x) * np.abs(x) ** (1 / BEND) * span
def u1(c): return np.clip(np.round(c), 0, 255).astype('u1')
def up(a, n): return cv2.resize(a, (n, n), interpolation=cv2.INTER_LINEAR)                      # just what the graphics card does
def b64(b): return base64.b64encode(b).decode()
def down(x, v, f):
    """Mean of the valid texels in every f x f block, holes filled from their neighbours."""
    n = x.shape[0] // f; a = (x * v[..., None]).reshape(n, f, n, f, -1).sum((1, 3)); w = v.astype('f4').reshape(n, f, n, f).sum((1, 3)); return B.fill((a / np.maximum(w, 1e-6)[..., None]).astype('f4'), w > 0)
def webp(img, path, quality):
    B.encode(img, path, quality); return cv2.imread(path)[..., ::-1]                              # what the browser will see
def grey(img, quality):
    from PIL import Image
    b = io.BytesIO(); Image.fromarray(img).save(b, 'WEBP', quality=quality, method=6); b = b.getvalue(); return b, np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))[..., 1]

LATE = os.environ.get('LATE', '/tmp/light/late/')      # light of lamps that came after the traced lightmaps (evening.py late): counts as `lamps`
MINUS = os.environ.get('MINUS', '')                    # light of bulbs that burn in the traced lightmaps and are dead in the model: taken away from `lamps`
def groups_map(at, name, R):
    """Everything a run of light.py knows about one map, at R texels: gathered light (R, R, 8, 3) with emphasised contacts, lamps' direct light in group 0, valid"""
    g = np.load(f'{at}{name}_gather.npz'); d = np.load(f'{at}{name}_direct.npz'); Rg, Rd = int(g['R']), int(d['R']); dim = 1 - B.CONTACT[name] * np.clip(g['near'].astype('f4'), 0, 1); w = B.weights().reshape(8, 3)
    def size(x, v):
        k = x.shape[0] // R; return (x, v) if k == 1 else (down(x, v, k), v.reshape(R, k, R, k).any((1, 3))) if k > 1 else (up(B.fill(x, v), R), cv2.resize(v.astype('u1'), (R, R), interpolation=cv2.INTER_NEAREST) > 0)
    v = np.zeros(Rg * Rg, bool); v[g['idx']] = g['ok'] > .35; v = v.reshape(Rg, Rg); E = np.zeros((R, R, 8, 3), 'f4'); ok = None
    for k in range(8): x = np.zeros((Rg * Rg, 3), 'f4'); x[g['idx']] = g['E'][:, k * 3:k * 3 + 3].astype('f4') * (w[k] * dim[:, None]); E[:, :, k], ok = size(x.reshape(Rg, Rg, 3), v)
    c = np.zeros(Rd * Rd, bool); c[d['idx']] = True; D = np.zeros((Rd * Rd, 3), 'f4'); D[d['idx']] = d['E'].astype('f4') * w[0]; D, c = size(D.reshape(Rd, Rd, 3), c.reshape(Rd, Rd)); E[:, :, 0] += D; return E, ok & c
def electric(at, name, R):
    """The electric groups at R texels, in the order of EL: (R, R, 7, 3), valid"""
    E, v = groups_map(at, name, R)
    if os.path.exists(f'{LATE}{name}_gather.npz'): e, u = groups_map(LATE, name, R); E[:, :, 0] += np.where(u[..., None], e[:, :, 0], 0)
    if MINUS and os.path.exists(f'{MINUS}{name}_gather.npz'): e, u = groups_map(MINUS, name, R); E[:, :, 0] = np.maximum(E[:, :, 0] - np.where(u[..., None], e[:, :, 0], 0), 0)
    return E[:, :, GI], v

def visible(at, name, R):
    f = f'{at}seen_{name}.npy'
    if not os.path.exists(f): return np.ones((R, R), bool)
    a = cv2.dilate(np.load(f).astype('u1'), np.ones((5, 5), 'u1')); return cv2.resize(a, (R, R), interpolation=cv2.INTER_NEAREST) > 0

def maps(groups_at, sky_at, name, head, low=512, mid=1024, report=True):
    z = np.load(f'{sky_at}{name}_sky.npz'); R = int(z['R']); i = z['idx']; E = z['E'].astype('f4'); near = np.clip(z['near'].astype('f4'), 0, 1); c = B.CONTACT[name]; v = np.zeros(R * R, bool); v[i] = z['ok'] > .35; v = v.reshape(R, R) & visible(sky_at, name, R)
    def layer(k, dim): a = np.zeros((R * R, 3), 'f4'); a[i] = np.log2(np.maximum(E[:, k * 3:k * 3 + 3] * dim[:, None], 2 ** -8.5)); return a.reshape(R, R, 3)
    day, dusk = layer(1, 1 - DAY_CONTACT * c * near), layer(0, 1 - c * near); n = {k: f'{OUT}ev_{name}{k}.webp' for k in ('', '_low', '_shares')}
    a64 = u1((down(day, v, R // 64) - LOW[0]) / (LOW[1] - LOW[0]) * 255); A = a64.astype('f4') / 255 * (LOW[1] - LOW[0]) + LOW[0]
    r = webp(np.hstack([u1(code(down(day, v, R // low) - up(A, low))), u1(code(down(dusk - day, v, R // low)))]), n['_low'], 92); r1, r2 = r[:, :low], r[:, low:]; coarse = 2 ** (up(A, low) + decode(r1))
    rf = webp(u1(code(B.fill(day.copy(), v) - np.log2(up(coarse, R)))), n[''], 86); got = np.log2(up(coarse, R)) + decode(rf); err = np.abs(2 ** got - 2 ** day)[v] / np.maximum(2 ** day[v], .05); head[name] = b64(a64.tobytes())
    e, ve = electric(groups_at, name, mid); ve &= visible(sky_at, name, mid); l = e @ LUM; s = B.fill((l / np.maximum(l.sum(-1, keepdims=True), 1e-9)).astype('f4'), ve); T = [u1(255 * np.sqrt(np.clip(s[..., k], 0, 1))) for k in range(6)]; b, g = grey(np.vstack([np.hstack(T[:3]), np.hstack(T[3:])]), 45); open(n['_shares'], 'wb').write(b)
    log(name, [os.path.getsize(p) // 1024 for p in n.values()], 'kB; day sky, error % mean / 95 % / 99 %', (err.mean() * 100).round(2), (np.percentile(err, [95, 99]) * 100).round(1))
    if report:
        g2 = np.log2(up(coarse * 2 ** decode(r2), R)) + decode(rf); er = np.abs(2 ** g2 - 2 ** dusk)[v] / np.maximum(2 ** dusk[v], .05); log('   blue-hour sky, error % r g b', (er.mean(0) * 100).round(2), '95 %', (np.percentile(er, 95, axis=0) * 100).round(1))
        S = np.stack([g[k // 3 * mid:(k // 3 + 1) * mid, k % 3 * mid:(k % 3 + 1) * mid] for k in range(6)], -1).astype('f4') / 255; S = S * S; S = np.concatenate([S, np.maximum(1 - S.sum(-1, keepdims=True), 0) + 1e-4], -1); a = S[..., None] * np.array(head['tint'], 'f4'); a /= a.sum(2, keepdims=True); tot = e.sum(2); err = np.abs(a * tot[:, :, None] - e)[ve]
        for k, m in enumerate(EL): log('   ', m.ljust(8), 'error by all electric light, %, r g b', (err[:, k].mean(0) / tot[ve].mean(0) * 100).round(2), 'by itself', (err[:, k].mean(0) / e[ve][:, k].mean(0) * 100).round(1))

def tints(groups_at):
    T = np.zeros((7, 3))
    for n in ('ground', 'walls'): e, v = electric(groups_at, n, 512); T += e[v].sum(0)
    return (T / (T @ LUM)[:, None]).round(4)

# ---- the light volume. Two grids: 1 m cells (f = 2 cells of the page's volume) and 2 m (f = 4); all 18 levels.
TONE, DUSK = 1.5, 3.                  # largest difference in octaves: colours of the skies (red and blue against green), blue-hour against day sky
def coarse(a, v, f):
    """a: levels, z, x, channels. Means of f x f valid cells, holes filled from their neighbours."""
    ny, nz, nx, c = a.shape; pz, px = -nz % f, -nx % f; q = np.pad(a * v[..., None], ((0, 0), (0, pz), (0, px), (0, 0))); w = np.pad(v.astype('f4'), ((0, 0), (0, pz), (0, px))); mz, mx = (nz + pz) // f, (nx + px) // f; q = q.reshape(ny, mz, f, mx, f, c).sum((2, 4)); w = w.reshape(ny, mz, f, mx, f).sum((2, 4)); return holes(q / np.maximum(w, 1e-6)[..., None], w > 0)
def holes(A, v):
    A = A.copy(); v = v.copy(); A[~v] = 0
    for _ in range(300):
        if v.all(): break
        s = np.zeros_like(A); n = np.zeros(v.shape, 'f4')
        for ax in range(3):
            for d in (-1, 1): sl = [slice(None)] * 3; tl = [slice(None)] * 3; sl[ax] = slice(None, -1) if d > 0 else slice(1, None); tl[ax] = slice(1, None) if d > 0 else slice(None, -1); m = v[tuple(sl)]; s[tuple(tl)] += A[tuple(sl)] * m[..., None]; n[tuple(tl)] += m
        new = ~v & (n > 0); A[new] = s[new] / n[new][:, None]; v |= new
    return A
def finer(a, f, nz, nx):
    """What the graphics card reads at the middles of the page's cells."""
    ny, mz, mx, c = a.shape; Z = np.clip((np.arange(nz) + .5) / f - .5, 0, mz - 1.0001); X = np.clip((np.arange(nx) + .5) / f - .5, 0, mx - 1.0001); i, j = Z.astype(int), X.astype(int); s, t = (Z - i)[None, :, None, None], (X - j)[None, None, :, None]; i1, j1 = np.minimum(i + 1, mz - 1), np.minimum(j + 1, mx - 1); g = lambda u, w: a[:, u][:, :, w]; return (g(i, j) * (1 - t) + g(i, j1) * t) * (1 - s) + (g(i1, j) * (1 - t) + g(i1, j1) * t) * s

def volume(groups_at, sky_at, head, quality=80):
    merged = os.environ.get('MERGED', LATE + 'merged/') + 'volume.npz'; z = np.load(merged if os.path.exists(merged) else f'{groups_at}volume.npz'); y = np.load(f'{sky_at}volume.npz'); assert z['O'].shape == y['O'].shape and np.allclose(z['min'], y['min']); w = B.weights().reshape(8, 3); v = (z['ok'] > .2) & (y['ok'] > .2); ny, nz, nx = v.shape; up4 = 4 * np.pi
    O = z['O'].reshape(ny, nz, nx, 4, 8, 3)[..., GI, :].astype('f4') * (w[GI] * up4); lum = O @ LUM                                         # electric groups: fluence and first moments, by brightness
    K = y['O'].reshape(ny, nz, nx, 4, 8, 3)[..., :2, :].astype('f4') * up4; T = {}; lk = K @ LUM                                             # dusk, day, for a light of 1 on open level ground
    for f in (2, 4): T[f] = (coarse(lum[..., 0, :], v, f), coarse(lum[..., 1:, :].reshape(ny, nz, nx, 21), v, f).reshape(ny, *[-(-n // f) for n in (nz, nx)], 3, 7), coarse(K[..., 0, :, :].reshape(ny, nz, nx, 6), v, f), coarse(lk[..., 1:, :].reshape(ny, nz, nx, 6), v, f), coarse(lk[..., 0, :], v, f))
    P = {}; d8 = lambda x: u1(128 + 127 * np.clip(x, -1, 1)); lo2 = lambda x: np.log2(np.maximum(x, 1e-5)); g = lo2(T[2][2][..., 4]); day = [float(np.floor(np.percentile(g, .05) * 10) / 10), float(np.ceil(g.max() * 10) / 10)]
    P['day'] = (2, u1((g - day[0]) / (day[1] - day[0]) * 255)); m = T[2][3] / np.maximum(T[2][4][..., [0, 1, 0, 1, 0, 1]], 1e-9)
    for i, c in enumerate('XYZ'): P['day' + c] = (2, d8(m[..., i * 2 + 1])); 
    s = T[2][0] / np.maximum(T[2][0].sum(-1, keepdims=True), 1e-9)
    for i, n in enumerate(EL[:6]): P['s:' + n] = (2, u1(255 * np.sqrt(np.clip(s[..., i], 0, 1))))
    k = T[4][2]; tone = lambda a, b: d8(lo2(a / np.maximum(b, 1e-9)) / TONE); P['dayRed'], P['dayBlue'], P['duskRed'], P['duskBlue'] = (4, tone(k[..., 3], k[..., 4])), (4, tone(k[..., 5], k[..., 4])), (4, tone(k[..., 0], k[..., 1])), (4, tone(k[..., 2], k[..., 1])); P['dusk'] = (4, d8(lo2(k[..., 1] / np.maximum(k[..., 4], 1e-9)) / DUSK))
    m = T[4][3] / np.maximum(T[4][4][..., [0, 1, 0, 1, 0, 1]], 1e-9)
    for i, c in enumerate('XYZ'): P['dusk' + c] = (4, d8(m[..., i * 2]))
    m = T[4][1] / np.maximum(T[4][0][..., None, :], 1e-9)
    for j, n in enumerate(EL):
        for i, c in enumerate('xyz'): P[f'{c}:{n}'] = (4, d8(m[..., i, j]))
    # one grey picture: levels six in a row, planes of 1 m two in a row, then planes of 2 m three in a row
    pad = lambda n: -(-n // 16) * 16; G = {f: (-(-nx // f), -(-nz // f)) for f in (2, 4)}; G = {f: (a, b, pad(a), pad(b)) for f, (a, b) in G.items()}; rows = -(-ny // 6); W_ = max(2 * 6 * G[2][2], 3 * 6 * G[4][2]); at = []; y0 = 0
    for f, per in ((2, 2), (4, 3)):
        names = [n for n in P if P[n][0] == f]
        for i, n in enumerate(names): at.append([n, f, (i % per) * 6 * G[f][2], y0 + (i // per) * rows * G[f][3]])
        y0 += -(-len(names) // per) * rows * G[f][3]
    im = np.full((y0, W_), 128, 'u1')
    for n, f, X, Y in at:
        w_, d_, pw, pd = G[f]
        for q in range(ny): x, yy = X + q % 6 * pw, Y + q // 6 * pd; im[yy:yy + pd, x:x + pw] = np.pad(P[n][1][q], ((0, pd - d_), (0, pw - w_)), mode='edge')
    b, got = grey(im, quality); R = {}
    for n, f, X, Y in at: w_, d_, pw, pd = G[f]; R[n] = np.stack([got[Y + q // 6 * pd:Y + q // 6 * pd + d_, X + q % 6 * pw:X + q % 6 * pw + w_] for q in range(ny)]).astype('f4')
    # the place where the environment map is taken (lighting.js, setVolume)
    lo, size = z['min'], z['size']; wa = B.VOL['warp']; i, k_ = int((8 - lo[0]) / size[0] * nx), int((13 - lo[2]) / size[2] * nz); j = int(np.log2(1 + (2.2 - lo[1]) / wa) / np.log2(1 + size[1] / wa) * ny); r3 = lambda a: [round(float(x), 5) for x in a]
    head['volume'] = dict(dim=[nx, ny, nz], grid={str(f): list(G[f]) for f in G}, planes=at, day=day, tone=TONE, dusk=DUSK, env=dict(groups=[r3(O[j, k_, i, 0, q]) for q in range(7)], dusk=r3(K[j, k_, i, 0, 0]), day=r3(K[j, k_, i, 0, 1])))
    head['format'] += '; volume: planes as brightness of a WebP picture'; head['picture'] = [im.shape[1], im.shape[0]]; head['encoding'] = 'base64'; head['data'] = b64(b); log('volume picture', im.shape, len(b) // 1024, 'kB; place of the environment map', head['volume']['env'])
    # how well does it come back?
    one = lambda n: finer(R[n][..., None], dict((a[0], a[1]) for a in at)[n], nz, nx)[..., 0]; e8 = lambda n: (one(n) - 128) / 127; gd = 2 ** (one('day') / 255 * (day[1] - day[0]) + day[0]); Dn = gd[..., None] * 2 ** np.stack([e8('dayRed') * TONE, 0 * gd, e8('dayBlue') * TONE], -1); gk = gd * 2 ** (e8('dusk') * DUSK); Dk = gk[..., None] * 2 ** np.stack([e8('duskRed') * TONE, 0 * gd, e8('duskBlue') * TONE], -1)
    for n, a, t in (('day sky', Dn, K[..., 0, 1, :]), ('blue-hour sky', Dk, K[..., 0, 0, :])): e = np.abs(a - t)[v] / t[v].mean(0); log(n.ljust(14), 'error % r g b', (e.mean(0) * 100).round(1), '99 %', (np.percentile(e, 99, axis=0) * 100).round(1))
    for n, q in (('day', 1), ('dusk', 0)): d = np.stack([e8(n + c) for c in 'XYZ'], -1); t = lk[..., 1:, q] / np.maximum(lk[..., 0:1, q], 1e-9); log('   direction of', n, 'mean error', np.linalg.norm(d - t, axis=-1)[v].mean().round(3), 'of length', np.linalg.norm(t, axis=-1)[v].mean().round(3))
    S = np.stack([(one('s:' + n) / 255) ** 2 for n in EL[:6]], -1); S = np.concatenate([S, np.maximum(1 - S.sum(-1, keepdims=True), 0)], -1); tot = lum[..., 0, :].sum(-1)
    for q, n in enumerate(EL): t = lum[..., 0, q]; dd = np.stack([e8(f'{c}:{n}') for c in 'xyz'], -1) - lum[..., 1:, q] / np.maximum(t, 1e-9)[..., None]; log('  ', n.ljust(8), 'error by itself, %', (np.abs(S[..., q] * tot - t)[v].mean() / t[v].mean() * 100).round(1), 'by all', (np.abs(S[..., q] * tot - t)[v].mean() / tot[v].mean() * 100).round(2), 'direction', ((np.linalg.norm(dd, axis=-1) * t)[v].sum() / t[v].sum()).round(3))

def main(groups_at, sky_at, what):
    head = json.load(open(OUT + 'ev_light.json')) if what and os.path.exists(OUT + 'ev_light.json') else {}
    head.update(format='shares and shapes of the light for other times of day, see js/light_layers.js', groups=EL, tint=tints(groups_at).tolist(), low=LOW, span=SPAN, bend=BEND)
    head['sky'] = np.load(f'{sky_at}ground_sky.npz')['level'].round(5).tolist(); log('colours', dict(zip(EL, head['tint'])))
    if not what or 'maps' in what:
        for n in ('ground', 'walls'): maps(groups_at, sky_at, n, head)
    if not what or 'volume' in what: volume(groups_at, sky_at, head)
    json.dump(head, open(OUT + 'ev_light.json', 'w'), separators=(',', ':')); log('ev_light.json', os.path.getsize(OUT + 'ev_light.json') // 1024, 'kB')
