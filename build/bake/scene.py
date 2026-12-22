"""World-space scene for the light bake: architecture + every prop that world.js places, materials, light sources, sky.
three.js coordinates throughout (metres, Y up)."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import json, struct, math, os, subprocess, numpy as np
W = ROOT+'/'; B = W + 'build/bake/'; JS = os.environ.get('SITE_JS', W + 'site/js')      # the page's js folder: layout, props and lights come from there
CT = {5120: ('i1', 1), 5121: ('u1', 1), 5122: ('i2', 2), 5123: ('u2', 2), 5125: ('u4', 4), 5126: ('f4', 4)}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}

def glb(path):
    """-> list of (node name, material name, positions, normals, uv1 or None, indices)"""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); D = b[20 + n + 8:]
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; dt, s = CT[a['componentType']]; c = NC[a['type']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0); st = v.get('byteStride', s * c)
        if st == s * c: return np.frombuffer(D, dt, a['count'] * c, o).reshape(-1, c)
        raw = np.frombuffer(D, 'u1', st * (a['count'] - 1) + s * c, o)
        return np.lib.stride_tricks.as_strided(raw, (a['count'], s * c), (st, 1)).copy().view(dt).reshape(-1, c)
    out = []; M = [m['name'] for m in j['materials']]
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        assert not any(k in nd for k in ('translation', 'rotation', 'scale', 'matrix')), nd
        for p in j['meshes'][nd['mesh']]['primitives']:
            A = p['attributes']
            out.append((nd['name'], M[p['material']], acc(A['POSITION']).astype('f4'), acc(A['NORMAL']).astype('f4'), acc(A['TEXCOORD_1']).astype('f4') if 'TEXCOORD_1' in A else None, acc(p['indices']).reshape(-1, 3).astype('u4')))
    return out

# diffuse reflectance (linear), measured from the textures in site/tex times the colour factors in surfaces.js; paving a little darker, because it is damp
ALBEDO = {'plaster_yellow': (.63, .42, .115), 'stone_light': (.54, .44, .33), 'stone_grey': (.29, .235, .165), 'granite': (.31, .285, .255), 'cobble': (.27, .245, .21), 'tile_blue': (.30, .50, .59), 'tile_dark': (.03, .06, .068),
          'copper_dark': (.05, .036, .03), 'roof_zinc': (.25, .25, .25), 'marble': (.72, .62, .48), 'iron_green': (.02, .045, .045), 'iron_black': (.02, .02, .02), 'wood_door': (.21, .105, .045), 'brass': (.35, .24, .10),
          'wood_white': (.75, .73, .68), 'glass_window': (.03, .035, .04), 'flood_body': (.02, .02, .02), 'bark': (.05, .04, .03), 'foliage': (.045, .075, .025), 'cloth': (.55, .53, .48), 'skin': (.45, .28, .19), 'hair': (.05, .035, .025), 'water': (.08, .20, .24)}
CLEAR = {'glass_lamp', 'glass_clear', 'flood_lens', 'fairy'}          # let light through / are the light
THIN = {'foliage', 'bark', 'iron_green', 'cloth', 'brass'}            # too fine for the light volume: they only cast lightmap shadows
MATS = list(ALBEDO)

def window_light(c, n):
    """Mean radiance of each window triangle in the shader of surfaces.js: the hall of the apse and its drum shine, the rooms of the wings are dim. c: centroids."""
    hall = (np.hypot(c[:, 0], c[:, 2] + 30) <= 17.5) & (c[:, 1] >= 3.4); e = np.tile(np.array([[.17, .125, .07]], 'f4'), (len(c), 1)); e[hall] = np.array([1.0, .90, .74]) * 1.0
    return e

def pools(L, step=1.0):
    """Water surfaces as small quads: (vertices, triangles, pool index per triangle)"""
    P = L['pools']; V = []; F = []; K = []; y = L['water_y']
    def inside(x, z):
        s = P['swim']
        if s['x0'] < x < s['x1'] and s['z0'] < z < s['z1']: return 0
        for i, k in ((1, 'thermal'), (2, 'leisure')):
            h = P[k]
            if (x - h['cx']) * h['side'] > 0 and math.hypot(x - h['cx'], z - h['cz']) < h['r']: return i
        return -1
    def quad(a, b, c, d, k):
        n = len(V); V.extend([(p[0], y, p[1]) for p in (a, b, c, d)]); F.extend([(n, n + 2, n + 1), (n, n + 3, n + 2)]); K.extend([k, k])   # up-facing
    s = P['swim']
    for i in range(50):
        for j in range(18): x, z = s['x0'] + i, s['z0'] + j; quad((x, z), (x + 1, z), (x + 1, z + 1), (x, z + 1), 0)
    for k, nm in ((1, 'thermal'), (2, 'leisure')):
        h = P[nm]; nr = int(h['r'])
        for i in range(nr):
            r0, r1 = h['r'] * i / nr, h['r'] * (i + 1) / nr; na = max(6, int(math.pi * r1))
            for j in range(na):
                a0, a1 = -math.pi / 2 + math.pi * j / na, -math.pi / 2 + math.pi * (j + 1) / na; p = lambda r, a: (h['cx'] + h['side'] * r * math.cos(a), h['cz'] + r * math.sin(a))
                q = [p(r0, a0), p(r1, a0), p(r1, a1), p(r0, a1)]; quad(*(q if h['side'] > 0 else q[::-1]), k)
    return np.array(V, 'f4'), np.array(F, 'u4'), np.array(K)

def sky_map(h=48, w=96):
    """Mean radiance of skyLight() (surfaces.js) over direction, without the pattern of the clouds. Row 0 = horizon, last = zenith; column = atan2(z, x)."""
    ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
    up, az = np.meshgrid((np.arange(h) + .5) / h, (np.arange(w) + .5) / w * 2 * np.pi - np.pi, indexing='ij'); U = up[..., None]; west = .5 + .5 * (np.cos(az) * .65 - np.sin(az) * .76)[..., None]
    t = ss(0, .9, U); c = np.array([.0240, .0600, .205]) * (1 - t) + np.array([.0100, .0310, .140]) * t; c = c * (.75 + .60 * west * (1 - U) ** 1.5 + .50 * np.exp(-U * 5))
    return (c * CLOUDS + np.array([.030, .018, .009]) * np.exp(-U * 11)).astype('f4')
CLOUDS = np.array([1.073, 1.054, 1.040])            # mean of exp(f * ...) in skyLight() over clouds.jpg

def build(people=False):
    X = json.loads(subprocess.run(['node', B + 'export.mjs', JS], check=True, capture_output=True, text=True).stdout); L, inst = X['layout'], X['items']
    V, N, F, MT, UV, MP, GR, IN = [], [], [], [], [], [], [], []; nv = 0
    def add(v, n, f, m, uv=None, mp=0, grp=0, ins=-1):
        nonlocal nv
        V.append(v); N.append(n); F.append(f + nv); nv += len(v); k = len(f); MT.append(np.full(k, MATS.index(m), 'u1')); MP.append(np.full(k, mp, 'u1')); GR.append(np.full(k, grp, 'u1')); IN.append(np.full(k, ins, 'i4'))
        UV.append(uv[f].reshape(-1, 6) if uv is not None else np.zeros((k, 6), 'f4'))
    # group: 0 architecture, 1 solid props, 2 fine props, 3 water, 4 people
    for name, m, v, n, uv, f in glb(B + 'arch_raw.glb'):
        if m in CLEAR: continue
        add(v, n, f, m, uv, 1 if name.startswith('ground') else 2, 0)
    proto = {}; globes = {}
    for name, m, v, n, uv, f in glb(B + 'props_new.glb'):
        if m in CLEAR:
            if m in ('glass_lamp', 'fairy'): globes.setdefault(name, []).append((m, v, f))
            continue
        proto.setdefault(name, []).append((('marble' if m.startswith('marble') else m), v, n, f))
    place = []
    for i, it in enumerate(inst):
        x, y, z, r, s, sx = it['m']; c, d = math.cos(r), math.sin(r); R = np.array([[c, 0, d], [0, 1, 0], [-d, 0, c]], 'f4'); S = np.array([s * sx, s, s], 'f4'); T = np.array([x, y, z], 'f4'); place.append((R, S, T))
        if it['kind'] == 'bather' and not people: continue
        for m, v, n, f in proto[it['name']]:
            nn = (n / S) @ R.T; nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
            add((v * S) @ R.T + T, nn.astype('f4'), f, m, None, 0, 4 if it['kind'] == 'bather' else 2 if (m in THIN or it['name'] in ('fence_bar_unit', 'fence_post', 'handrail', 'slippers', 'towel', 'robe_rack', 'tree_bare', 'conifer', 'oleander')) else 1, i)
    pv, pf, pk = pools(L); add(pv, np.tile(np.array([[0, 1, 0]], 'f4'), (len(pv), 1)), pf, 'water', None, 0, 3)
    S = dict(V=np.concatenate(V).astype('f4'), N=np.concatenate(N).astype('f4'), F=np.concatenate(F).astype('u4'), mat=np.concatenate(MT), uv=np.concatenate(UV).astype('f4'), map=np.concatenate(MP), grp=np.concatenate(GR), inst=np.concatenate(IN))
    tri = S['V'][S['F']]; S['cen'] = tri.mean(1); g = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); a = np.linalg.norm(g, axis=1); S['area'] = (a / 2).astype('f4'); S['gn'] = (g / np.maximum(a, 1e-12)[:, None]).astype('f4')
    S['alb'] = np.array([ALBEDO[m] for m in MATS], 'f4')[S['mat']]
    e = np.zeros((len(S['F']), 3), 'f4'); w = S['mat'] == MATS.index('glass_window'); e[w] = window_light(S['cen'][w], S['gn'][w]); S['emit'] = e; S['pool'] = np.concatenate([np.full(len(S['F']) - len(pk), -1), pk]).astype('i4')
    S['L'] = L; S['lights'] = X['lights']; S['items'] = inst; S['place'] = place; S['globes'] = globes; S['sky'] = sky_map()
    return S

if __name__ == '__main__':
    import time; t = time.time(); S = build(); print(round(time.time() - t, 1), 's', {k: v.shape for k, v in S.items() if hasattr(v, 'shape')}); print('groups', np.bincount(S['grp']))
    s = S['sky']; h, w = s.shape[:2]; mu = (np.arange(h) + .5) / h; print('sky mean radiance', s.mean((0, 1)).round(4), 'horizontal irradiance', (s * mu[:, None, None]).mean((0, 1)) * 2 * np.pi, 'low', s[2].mean(0).round(3), 'top', s[-3].mean(0).round(3))
    lit = S['emit'].max(1) > .05; print('lit window m2', S['area'][lit].sum().round(1), 'of', S['area'][S['mat'] == MATS.index('glass_window')].sum().round(1), S['emit'][lit].mean(0))
    g = S['globes']['lamp'][0]; v = g[1]; print('lamp glass', v.min(0), v.max(0)); g = S['globes']['wall_lantern'][0][1]; print('lantern glass', g.min(0), g.max(0)); g = S['globes']['conifer'][0][1]; print('fairy', g.min(0), g.max(0))
    print('winding: share of faces whose normal agrees with vertex normals, per group', [(int(k), float(((S['gn'][S['grp'] == k] * S['N'][S['F'][S['grp'] == k, 0]]).sum(1) > 0).mean().round(3))) for k in range(4)])
