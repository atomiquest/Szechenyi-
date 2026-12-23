"""World-space scene for the light bake, taken from the page itself: export.mjs runs buildWorld() in node, so models, lightmap UVs, props,
placements and lights are always those of the page in SITE. three.js coordinates throughout (metres, Y up)."""
import json, math, os, re, subprocess, numpy as np
B = os.path.dirname(os.path.abspath(__file__)) + '/'; W = os.path.abspath(B + '../..') + '/'; SITE = os.environ.get('SITE', W + 'site')      # folder with js/, assets/, tex/

# Diffuse reflectance (linear) comes from the material's texture and colour. This table is for materials without a texture, and overrides.
ALBEDO = {'marble': (.72, .62, .48), 'glass_window': (.03, .035, .04), 'foliage': (.045, .075, .025), 'cloth': (.55, .53, .48), 'skin': (.45, .28, .19), 'hair': (.05, .035, .025), 'water': (.08, .20, .24), 'brass': (.35, .24, .10)}
WET = {'cobble': .82, 'granite': .88}                                 # damp paving is darker than its texture
CLEAR = re.compile(r'^(glass_lamp|glass_clear|flood_lens|fairy|person_hair|.*_flame)')          # lets light through, or is the light
THIN = re.compile(r'^(foliage|bark|iron|cloth|brass|rope|canvas)')    # too fine for the light volume: these only cast shadows in the lightmaps
THIN_PROPS = re.compile(r'^(fence|railing|handrail|slippers|towel|robe_rack|tree|conifer|oleander)')
PEOPLE = re.compile(r'^(bather|person|people|guest|man|woman|child|walker|visitor)')
TWO = re.compile(r'^(foliage|cloth|bark|hair|canvas)')

def mean_albedo(p, cache={}):
    n = p['name'].split(':')[-1]; c = np.array(p['color'], 'f8')
    if n in ALBEDO: return ALBEDO[n]
    f = f"{SITE}/{p['albedo']}"
    if p['albedo'] and os.path.exists(f):
        if f not in cache:
            import cv2; a = cv2.imread(f)[..., ::-1] / 255.; cache[f] = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4).reshape(-1, 3).mean(0)
        c = c * cache[f]
    elif c.min() > .95: print('no albedo for', p['name'], '- grey used'); c = np.full(3, .35)
    return tuple(np.clip(c * WET.get(n, 1), .01, .85))

def middle(p):                                                        # of a pool
    return (np.mean([q[0] for q in p['pts']]), np.mean([q[1] for q in p['pts']])) if 'pts' in p else ((p['x0'] + p['x1']) / 2, (p['z0'] + p['z1']) / 2)

def window_light(c, n, L):
    """Mean radiance of each window triangle in the shader of surfaces.js: the hall of the apse and its drum shine, the rooms of the wings are dim. c: centroids."""
    x, z, r = L.get('court', {}).get('apse', [0, -30, 15.5]); hall = (np.hypot(c[:, 0] - x, c[:, 2] - z) <= r + 2) & (c[:, 1] >= 3.4) & (c[:, 2] > z - 9); e = np.tile(np.array([[.17, .125, .07]], 'f4'), (len(c), 1)); e[hall] = np.array([1.0, .90, .74]) * 1.0
    return e

def pools(L):
    """Water surfaces as small quads: (vertices, triangles, pool index per triangle). Parts of a pool covered by a platform do no harm: the platform hides them."""
    P = L['pools']; V = []; F = []; K = []; y = L['water_y']
    def quad(a, b, c, d, k):
        n = len(V); V.extend([(p[0], y, p[1]) for p in (a, b, c, d)]); F.extend([(n, n + 2, n + 1), (n, n + 3, n + 2)]); K.extend([k, k])   # facing up
    for k, nm in enumerate(('swim', 'thermal', 'leisure')):
        h = P[nm]
        if h['type'] == 'poly':                                      # outline [x, z, ...]: half-metre cells whose middle lies inside
            q = np.array([p[:2] for p in h['pts']], 'f8'); x, z = np.arange(math.floor(q[:, 0].min()), q[:, 0].max(), .5) + .25, np.arange(math.floor(q[:, 1].min()), q[:, 1].max(), .5) + .25; X, Z = np.meshgrid(x, z); ins = np.zeros(X.shape, bool); r = np.roll(q, -1, 0)
            for (ax, az), (bx, bz) in zip(q, r):
                if az != bz: ins ^= ((az > Z) != (bz > Z)) & (X < (bx - ax) * (Z - az) / (bz - az) + ax)
            for a, b in zip(X[ins], Z[ins]): quad((a - .25, b - .25), (a + .25, b - .25), (a + .25, b + .25), (a - .25, b + .25), k)
            continue
        if h['type'] == 'rect':
            nx, nz = round(h['x1'] - h['x0']), round(h['z1'] - h['z0'])
            for i in range(nx):
                for j in range(nz):
                    x, X = (h['x0'] + (h['x1'] - h['x0']) * q / nx for q in (i, i + 1)); z, Z = (h['z0'] + (h['z1'] - h['z0']) * q / nz for q in (j, j + 1)); quad((x, z), (X, z), (X, Z), (x, Z), k)
            continue
        nr = int(h['r']); p = lambda r, a: (h['cx'] + h['side'] * r * math.cos(a), h['cz'] + r * math.sin(a))
        for i in range(nr):
            r0, r1 = h['r'] * i / nr, h['r'] * (i + 1) / nr; na = max(6, int(math.pi * r1))
            for j in range(na): a0, a1 = -math.pi / 2 + math.pi * j / na, -math.pi / 2 + math.pi * (j + 1) / na; q = [p(r0, a0), p(r1, a0), p(r1, a1), p(r0, a1)]; quad(*(q if h['side'] > 0 else q[::-1]), k)
    return np.array(V, 'f4'), np.array(F, 'u4'), np.array(K)

def sky_map(h=48, w=96):
    """Mean radiance of skyLight() (surfaces.js) over direction, without the pattern of the clouds. Row 0 = horizon, last = zenith; column = atan2(z, x)."""
    ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    up, az = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w * 2 * np.pi - np.pi, indexing='ij'); U = up[..., None]; west = .5 + .5 * (np.cos(az) * .65 - np.sin(az) * .76)[..., None]
    t = ss(0, .9, U); c = np.array([.0139, .0582, .205]) * (1 - t) + np.array([.0058, .0301, .140]) * t; c = c * (.75 + .60 * west * (1 - U) ** 1.5 + .50 * np.exp(-U * 5))
    return (c * CLOUDS + np.array([.020, .0165, .009]) * np.exp(-U * 11)).astype('f4')
CLOUDS = np.array([1.073, 1.054, 1.040])            # mean of exp(f * ...) in skyLight() over clouds.jpg

def build(work='/tmp/light/cache/', people=False):
    r = subprocess.run(['node', B + 'export.mjs', SITE, work], capture_output=True, text=True); assert r.returncode == 0, r.stderr[-2000:]
    X = json.load(open(work + 'scene.json')); D = np.fromfile(work + 'scene.bin', 'f4'); L = X['layout']
    V, N, F, MT, UV, MP, GR, AL, TW = [], [], [], [], [], [], [], [], []; nv = 0; mats = []; fairy = []; shared = {}
    def tris(f, uv, p, n, grp, mp, al, two): F.append(f); UV.append(uv); k = len(f); MT.append(np.full(k, mats.index(n), 'u2')); MP.append(np.full(k, mp, 'u1')); GR.append(np.full(k, grp, 'u1')); AL.append(np.tile(np.array([al], 'f4'), (k, 1))); TW.append(np.full(k, two, 'u1'))
    # group: 0 architecture, 1 solid props, 2 fine props, 3 water, 4 people
    for p in X['parts']:
        n = p['name'].split(':')[-1]; v = D[p['pos']:p['pos'] + p['n'] * 3].reshape(-1, 3); q = D[p['nor']:p['nor'] + p['n'] * 3].reshape(-1, 3); f = D[p['ix']:p['ix'] + p['ni']].view('u4').reshape(-1, 3); man = bool(PEOPLE.match(p['prop']) or PEOPLE.match(n))
        if n == 'fairy': fairy += [(v, f, np.array(m).reshape(4, 4).T) for m in p['mats']]
        if CLEAR.match(n) or (man and not people) or (n == 'foliage' and not p['prop']): continue
        if n not in mats: mats.append(n)
        al = mean_albedo(p); two = bool(TWO.match(n)) or p['two']
        if p['world']:
            if p['pos'] not in shared: shared[p['pos']] = nv; V.append(v); N.append(q); nv += len(v)
            u = D[p['uv1']:p['uv1'] + p['n'] * 2].reshape(-1, 2); tris(f + np.uint32(shared[p['pos']]), u[f].reshape(-1, 6), p, n, 0, 1 if 'ground' in p['map'] else 2 if p['map'] else 0, al, two); continue
        g = 4 if man else 2 if THIN.match(n) or THIN_PROPS.match(p['prop']) else 1
        for m in p['mats']:
            M = np.array(m, 'f8').reshape(4, 4).T; R = M[:3, :3]; k = q @ np.linalg.inv(R); k /= np.maximum(np.linalg.norm(k, axis=1, keepdims=True), 1e-9)
            V.append((v @ R.T + M[:3, 3]).astype('f4')); N.append(k.astype('f4')); tris((f if np.linalg.det(R) > 0 else f[:, [0, 2, 1]]) + np.uint32(nv), np.zeros((len(f), 6), 'f4'), p, n, g, 0, al, two); nv += len(v)
    pv, pf, pk = pools(L); mats.append('water'); V.append(pv); N.append(np.tile(np.array([[0, 1, 0]], 'f4'), (len(pv), 1))); tris(pf + np.uint32(nv), np.zeros((len(pf), 6), 'f4'), None, 'water', 3, 0, ALBEDO['water'], 0)
    S = dict(V=np.concatenate(V).astype('f4'), N=np.concatenate(N).astype('f4'), F=np.concatenate(F).astype('u4'), mat=np.concatenate(MT), uv=np.concatenate(UV).astype('f4'), map=np.concatenate(MP), grp=np.concatenate(GR), alb=np.concatenate(AL), two=np.concatenate(TW))
    tri = S['V'][S['F']]; S['cen'] = tri.mean(1); g = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); a = np.linalg.norm(g, axis=1); S['area'] = (a / 2).astype('f4'); S['gn'] = (g / np.maximum(a, 1e-12)[:, None]).astype('f4')
    e = np.zeros((len(S['F']), 3), 'f4'); w = S['mat'] == mats.index('glass_window') if 'glass_window' in mats else np.zeros(len(e), bool); e[w] = window_light(S['cen'][w], S['gn'][w], L); S['emit'] = e; S['pool'] = np.concatenate([np.full(len(S['F']) - len(pk), -1), pk]).astype('i4')
    S.update(L=L, lights=X['lights'], fairy=fairy, sky=sky_map(), mats=mats); return S

if __name__ == '__main__':
    import time; t = time.time(); S = build(); print(round(time.time() - t, 1), 's', {k: v.shape for k, v in S.items() if hasattr(v, 'shape')}); print('groups', np.bincount(S['grp']), 'lights', len(S['lights']))
    s = S['sky']; h, w = s.shape[:2]; mu = (np.arange(h) + .5) / h; print('sky: horizontal irradiance', ((s * mu[:, None, None]).mean((0, 1)) * 2 * np.pi).round(3))
    print({m: S['alb'][S['mat'] == i][0].round(3).tolist() for i, m in enumerate(S['mats'])})
    print('winding: share of faces whose normal agrees with vertex normals, per group', [(int(k), float(((S['gn'][S['grp'] == k] * S['N'][S['F'][S['grp'] == k, 0]]).sum(1) > 0).mean().round(3))) for k in range(4)])
