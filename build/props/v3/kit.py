"""Mesh kit of the third prop set: hard edges by angle, vertex occlusion, GLB writer. No Blender needed.
Axes as in three.js: metres, Y up, a prop faces +z, base at y=0. COLOR_0 = tint * occlusion (linear)."""
import sys, os, math, json, struct
import numpy as np
from numba import njit, prange
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(H))
from vol import rot, align, noise, fbm, worley, signed_volume, _bvh, _ao, smooth as laplace, vnormals
from hard import Mesh, lathe, square, sweep, tube, circ, xf, arc, spiral, strip, weld, _clean
from hard import box as _box

def box(c, hs, R=None, ch=.004): return _box(c, hs, R, ch)
def cube(c, hs, R=None):
    """plain box, 12 triangles, metric UVs"""
    hs = np.asarray(hs, float); V = []; F = []; T = []
    for ax in range(3):
        for s in (-1, 1):
            u, v = [(1, 2), (2, 0), (0, 1)][ax]; q = np.zeros((4, 3)); q[:, ax] = s; q[:, u] = [-1, 1, 1, -1]; q[:, v] = [-1, -1, 1, 1]; q = q * hs
            uv = np.stack([q[:, u], q[:, v]], 1); k = len(V) * 4; f = np.array([[0, 1, 2], [0, 2, 3]]) if s > 0 else np.array([[0, 2, 1], [0, 3, 2]]); V.append(q); F.append(f + k); T.append(uv[f])
    V = np.concatenate(V); V = V if R is None else V @ np.asarray(R).T
    return V + np.asarray(c, float), np.concatenate(F), np.concatenate(T)
def boxuv(V, F):
    T = V[F]; n = np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])); k = n.argmax(1); ax = np.array([[2, 1], [0, 2], [0, 1]])[k]
    return np.stack([np.take_along_axis(T[:, i], ax, 1) for i in range(3)], 1)
def poly(outline, z0, z1, ch=0.0):
    """prism: outline (n,2) counter-clockwise in x,y; from z0 to z1; ear-clipped caps"""
    P = np.asarray(outline, float); n = len(P); area = (P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]).sum()
    if area < 0: P = P[::-1]
    cap = earclip(P); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([P, P[:1]]), axis=0), axis=1))])
    V = []; F = []; T = []; k = 0
    def ring(q, z): return np.column_stack([q, np.full(len(q), z)])
    # sides, one quad per edge with its own vertices is not needed: normals are split later by angle
    a, b = ring(P, z0), ring(P, z1); V = np.concatenate([a, b]); i = np.arange(n); j = (i + 1) % n
    F = np.concatenate([np.stack([i, j, j + n], 1), np.stack([i, j + n, i + n], 1)]); U = np.stack([L[i], np.full(n, z0)], 1); U2 = np.stack([L[i + 1], np.full(n, z0)], 1); W2 = np.stack([L[i + 1], np.full(n, z1)], 1); W = np.stack([L[i], np.full(n, z1)], 1)
    T = np.concatenate([np.stack([U, U2, W2], 1), np.stack([U, W2, W], 1)]); f1 = cap + n; f0 = cap[:, ::-1]
    F = np.concatenate([F, f0, f1]); T = np.concatenate([T, P[f0], P[f1 - n]]); return V, F, T
def earclip(P):
    P = np.asarray(P, float); ix = list(range(len(P))); out = []
    cr = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); guard = 0
    while len(ix) > 3 and guard < 20000:
        n = len(ix); best = None
        for q in range(n):
            guard += 1; i, j, k = ix[q - 1], ix[q], ix[(q + 1) % n]; a, b, c = P[i], P[j], P[k]
            if cr(a, b, c) <= 1e-14: continue
            if any(cr(a, b, P[m]) >= -1e-14 and cr(b, c, P[m]) >= -1e-14 and cr(c, a, P[m]) >= -1e-14 for m in ix if m not in (i, j, k)): continue
            s = np.linalg.norm(c - a)
            if best is None or s < best[0]: best = (s, q, (i, j, k))
        if best is None: best = (0, 0, (ix[-1], ix[0], ix[1]))
        out.append(best[2]); ix.pop(best[1])
    out.append(tuple(ix)); return np.array(out)
def smoothpath(P, n, closed=False):
    from scipy.interpolate import CubicSpline
    P = np.asarray(P, float); d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1) ** .7)]); return CubicSpline(d, P)(np.linspace(0, d[-1], n))
def flat(w, t): return [(-w, -t), (w, -t), (w, t), (-w, t)]
def oval(w, t, n=8): a = np.arange(n) * 2 * math.pi / n; return np.stack([w * np.cos(a), t * np.sin(a)], 1)

# ---------------------------------------------------------------- normals
@njit(cache=True)
def _corner_normals(F, FN, W, start, faces, cosang, soft):
    out = np.zeros((len(F), 3, 3))
    for t in range(len(F)):
        for c in range(3):
            v = F[t, c]; nx = ny = nz = 0.0
            for q in range(start[v], start[v + 1]):
                g = faces[q] // 3; k = faces[q] % 3
                if FN[t, 0] * FN[g, 0] + FN[t, 1] * FN[g, 1] + FN[t, 2] * FN[g, 2] >= cosang or g == t:
                    w = W[g, k]; nx += FN[g, 0] * w; ny += FN[g, 1] * w; nz += FN[g, 2] * w
            l = math.sqrt(nx * nx + ny * ny + nz * nz)
            if l < 1e-20: nx, ny, nz, l = FN[t, 0], FN[t, 1], FN[t, 2], 1.0
            out[t, c, 0] = nx / l; out[t, c, 1] = ny / l; out[t, c, 2] = nz / l
    return out
def corner_normals(V, F, angle):
    """smooth where neighbouring faces differ by less than `angle` degrees; faces that share a position count as neighbours"""
    key = np.round(V * 2e5).astype(np.int64); _, inv = np.unique(key, axis=0, return_inverse=True); G = inv.ravel()[F]
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; n = np.cross(b - a, c - a); ar = np.linalg.norm(n, axis=1); N = n / np.maximum(ar, 1e-20)[:, None]
    def ang(p, q, r): u = q - p; v = r - p; return np.arccos(np.clip(np.einsum('ij,ij->i', u, v) / np.maximum(np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1), 1e-20), -1, 1))
    W = np.stack([ang(a, b, c), ang(b, c, a), ang(c, a, b)], 1) * np.sqrt(ar)[:, None]
    o = np.argsort(G.ravel(), kind='stable'); st = np.searchsorted(G.ravel()[o], np.arange(G.max() + 2)); return _corner_normals(G.astype(np.int64), N, W, st.astype(np.int64), o.astype(np.int64), math.cos(math.radians(angle)), 0)

class Part:
    """finished prop: per material arrays"""
    def __init__(s, name): s.name = name; s.prims = {}; s.tris = 0; s.lo = s.hi = None
def finish(name, mesh, angle=38, ao=(48, .4, True), normals=None, amin=.10, ao_mats=None, gain=1.06, extra=None):
    """Mesh -> Part. angle: number or {material: degrees}. ao: (rays, range in m, ground plane)"""
    V, F, U, M, C = mesh.get(); F = F.astype(np.int64); a = V[F]; ok = np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1) > 1e-11
    F, U, M = F[ok], U[ok], M[ok]
    if isinstance(angle, dict):
        N = np.zeros((len(F), 3, 3))
        for m in set(M): k = M == m; N[k] = corner_normals(V, F[k], angle.get(m, angle.get('*', 38)))
    else: N = corner_normals(V, F, angle)
    if normals is not None:
        for m, fn in normals.items(): k = M == m; N[k] = fn(V, F[k], N[k])
    pos = V[F].reshape(-1, 3); nrm = N.reshape(-1, 3); uv = U.reshape(-1, 2); col = C[F].reshape(-1, 3); mat = np.repeat(M, 3)
    part = Part(name); part.tris = len(F); part.lo = V[np.unique(F)].min(0); part.hi = V[np.unique(F)].max(0)
    if ao:
        q = np.concatenate([np.round(pos * 2e4), np.round(nrm * 60)], 1).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
        two = np.array([m.startswith(('foliage', 'cloth_', 'bark')) for m in M]); shade, ins = occlusion(pos[first], nrm[first], V, F, *ao, two=two); A = np.clip(fill(shade[inv], ins[inv], pos, np.arange(len(pos)).reshape(-1, 3)) * gain, amin, 1.)
        soft = np.array([m.startswith('cloth_') for m in mat])                       # single sheets seen from both sides: the open side counts
        if soft.any(): k = np.unique(inv[soft]); o, _ = occlusion(pos[first][k], -nrm[first][k], V, F, *ao, two=two); b = shade.copy(); b[k] = np.maximum(shade[k], o) * .8 + .2 * np.minimum(shade[k], o); A = np.where(soft, np.clip(.25 + .85 * b[inv], .3, 1.), A)
        if ao_mats is not None: A = np.where(np.isin(mat, ao_mats), A, 1.)
        col = col * A[:, None]
    for m in sorted(set(M)):
        k = mat == m; q = np.concatenate([np.round(pos[k] * 1e5), np.round(nrm[k] * 500), np.round(uv[k] * 1e4), np.round(col[k] * 400)], 1).astype(np.int64)
        _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
        part.prims[str(m)] = dict(P=pos[k][first].astype('f4'), N=nrm[k][first].astype('f4'), U=uv[k][first].astype('f4'), C=col[k][first].astype('f4'), I=inv.ravel().astype('u4'))
    return part
@njit(cache=True, fastmath=True, parallel=True)
def _ao2(P, N, V, F, two, idx, L, H, A, B, leaf, nr, maxd):
    """occlusion and share of rays that first meet the inside of a solid"""
    out = np.empty(len(P)); ins = np.empty(len(P))
    for q in prange(len(P)):
        n = N[q]; t0 = 1. if abs(n[0]) < .8 else 0.; t1 = 1. - t0; k = t0 * n[0] + t1 * n[1]; tx = t0 - n[0] * k; ty = t1 - n[1] * k; tz = -n[2] * k; l = math.sqrt(tx * tx + ty * ty + tz * tz); tx /= l; ty /= l; tz /= l
        bx = n[1] * tz - n[2] * ty; by = n[2] * tx - n[0] * tz; bz = n[0] * ty - n[1] * tx; ox = P[q, 0] + n[0] * 1.2e-3; oy = P[q, 1] + n[1] * 1.2e-3; oz = P[q, 2] + n[2] * 1.2e-3
        occ = 0.; back = 0.; st = np.empty(96, np.int64); r0 = (math.sin(q * 12.9898 + 1.) * 43758.5453) % 1.0
        for r in range(nr):
            u = (r + .5) / nr; ph = 2 * math.pi * ((r * 0.61803398875 + r0) % 1.0); s = math.sqrt(u); z = math.sqrt(1 - u); c1 = s * math.cos(ph); c2 = s * math.sin(ph); dx = tx * c1 + bx * c2 + n[0] * z; dy = ty * c1 + by * c2 + n[1] * z; dz = tz * c1 + bz * c2 + n[2] * z
            ix = 1 / dx if abs(dx) > 1e-12 else 1e12; iy = 1 / dy if abs(dy) > 1e-12 else 1e12; iz = 1 / dz if abs(dz) > 1e-12 else 1e12; best = maxd; side = 0; sp = 1; st[0] = 0
            while sp > 0:
                sp -= 1; nd = st[sp]; x = (L[nd, 0] - ox) * ix; y = (H[nd, 0] - ox) * ix
                if x > y: x, y = y, x
                a0 = max(0., x); a1 = min(best, y); x = (L[nd, 1] - oy) * iy; y = (H[nd, 1] - oy) * iy
                if x > y: x, y = y, x
                a0 = max(a0, x); a1 = min(a1, y); x = (L[nd, 2] - oz) * iz; y = (H[nd, 2] - oz) * iz
                if x > y: x, y = y, x
                a0 = max(a0, x); a1 = min(a1, y)
                if a0 > a1: continue
                if leaf[nd]:
                    for w in range(A[nd], B[nd]):
                        t = idx[w]; f0 = F[t, 0]; f1 = F[t, 1]; f2 = F[t, 2]; px = V[f0, 0]; py = V[f0, 1]; pz = V[f0, 2]
                        e1x = V[f1, 0] - px; e1y = V[f1, 1] - py; e1z = V[f1, 2] - pz; e2x = V[f2, 0] - px; e2y = V[f2, 1] - py; e2z = V[f2, 2] - pz
                        hx = dy * e2z - dz * e2y; hy = dz * e2x - dx * e2z; hz = dx * e2y - dy * e2x; det = e1x * hx + e1y * hy + e1z * hz
                        if abs(det) < 1e-16: continue
                        iv = 1 / det; sx = ox - px; sy = oy - py; sz = oz - pz; uu = (sx * hx + sy * hy + sz * hz) * iv
                        if uu < 0 or uu > 1: continue
                        qx = sy * e1z - sz * e1y; qy = sz * e1x - sx * e1z; qz = sx * e1y - sy * e1x; vv = (dx * qx + dy * qy + dz * qz) * iv
                        if vv < 0 or uu + vv > 1: continue
                        tt = (e2x * qx + e2y * qy + e2z * qz) * iv
                        if tt > 1e-6 and tt < best: best = tt; side = 1 if two[t] else (1 if det > 0 else -1)
                else: st[sp] = A[nd]; st[sp + 1] = B[nd]; sp += 2
            if side != 0: occ += 1 - (best / maxd) ** .7
            if side < 0: back += 1
        out[q] = 1 - occ / nr; ins[q] = back / nr
    return out, ins
def occlusion(P, N, V, F, nr=48, maxd=.4, ground=True, two=None):
    """-> (light 0..1, inside flag)"""
    V = np.asarray(V, float); F = np.asarray(F, np.int64); two = np.zeros(len(F), bool) if two is None else np.asarray(two, bool)
    if ground:
        lo, hi = V.min(0), V.max(0); n = len(V); g = 2.0; y = -1e-3 if ground is True else float(ground)
        V = np.concatenate([V, [[lo[0] - g, y, lo[2] - g], [hi[0] + g, y, lo[2] - g], [hi[0] + g, y, hi[2] + g], [lo[0] - g, y, hi[2] + g]]]); F = np.concatenate([F, [[n, n + 2, n + 1], [n, n + 3, n + 2]]]); two = np.append(two, [True, True])
    T = V[F]; b = _bvh(T.mean(1), T.min(1), T.max(1)); N = N / np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    a, i = _ao2(np.ascontiguousarray(P, float), np.ascontiguousarray(N, float), V, F, two, *b, nr, maxd); return a, i > .42
def fill(values, bad, pos, tri):
    """buried corners take the value of their visible neighbours along the edges. pos: (n,3) corner positions, tri: (m,3) corner indices"""
    if not bad.any(): return values
    from scipy.sparse import coo_matrix
    _, g = np.unique(np.round(pos * 2e5).astype(np.int64), axis=0, return_inverse=True); g = g.ravel(); n = g.max() + 1; T = g[tri]; e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]); e = np.concatenate([e, e[:, ::-1]]); A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr()
    w = np.bincount(g, ~bad, n); v = np.bincount(g, values * ~bad, n); have = w > 0; v = np.where(have, v / np.maximum(w, 1), 0)
    for _ in range(12):
        if have.all(): break
        k = A @ have.astype(float); s = A @ (v * have); new = ~have & (k > 0)
        if not new.any(): break
        v[new] = s[new] / k[new]; have |= new
    v[~have] = 1.; return np.where(bad, v[g], values)

# ---------------------------------------------------------------- GLB
MATS = {   # plain materials: base colour, roughness, metalness, two-sided. Textures are assigned by name in the page.
 'cloth_terry': ((1, 1, 1), .92, 0, True), 'iron_white': ((.72, .72, .70), .38, 0, False), 'glass_off': ((.70, .68, .62), .22, 0, False), 'paint': ((1, 1, 1), .42, 0, False), 'sign': ((1, 1, 1), .5, 0, False), 'rubber': ((1, 1, 1), .75, 0, False), 'steel': ((.62, .63, .64), .32, .9, False)}
def write_glb(path, parts):
    bin_ = bytearray(); views = []; acc = []; meshes = []; nodes = []; names = []
    def put(a, target):
        while len(bin_) % 4: bin_.append(0)
        views.append(dict(buffer=0, byteOffset=len(bin_), byteLength=a.nbytes, target=target)); bin_.extend(a.tobytes()); return len(views) - 1
    def accessor(a, ct, ty, target, norm=False, mm=False):
        d = dict(bufferView=put(a, target), componentType=ct, count=len(a), type=ty)
        if norm: d['normalized'] = True
        if mm: d['min'] = [float(x) for x in a.min(0)]; d['max'] = [float(x) for x in a.max(0)]
        acc.append(d); return len(acc) - 1
    for p in parts:
        pr = []
        for m, d in p.prims.items():
            if m not in names: names.append(m)
            C = np.ones((len(d['C']), 4)); C[:, :3] = np.clip(d['C'], 0, 1); C = np.round(C * 65535).astype('<u2'); I = d['I'] if len(d['P']) > 65535 else d['I'].astype('<u2')
            pr.append(dict(attributes=dict(POSITION=accessor(d['P'], 5126, 'VEC3', 34962, mm=True), NORMAL=accessor(d['N'], 5126, 'VEC3', 34962), TEXCOORD_0=accessor(d['U'], 5126, 'VEC2', 34962), COLOR_0=accessor(C, 5123, 'VEC4', 34962, True)), indices=accessor(I.reshape(-1), 5125 if I.dtype == np.uint32 else 5123, 'SCALAR', 34963), material=names.index(m)))
        meshes.append(dict(name=p.name, primitives=pr)); nodes.append(dict(mesh=len(meshes) - 1, name=p.name))
    while len(bin_) % 4: bin_.append(0)
    def mat(n):
        c, r, me, two = MATS.get(n, ((.8, .8, .8), .5, 0, n in ('foliage',))); d = dict(name=n, pbrMetallicRoughness=dict(baseColorFactor=[*c, 1], roughnessFactor=r, metallicFactor=me)); 
        if two: d['doubleSided'] = True
        return d
    j = dict(asset=dict(version='2.0', generator='props v3'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, materials=[mat(n) for n in names], accessors=acc, bufferViews=views, buffers=[dict(byteLength=len(bin_))])
    s = json.dumps(j, separators=(',', ':')).encode(); s += b' ' * (-len(s) % 4)
    tmp = path + '.tmp'; open(tmp, 'wb').write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(s) + 8 + len(bin_)) + struct.pack('<II', len(s), 0x4E4F534A) + s + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)); os.replace(tmp, path); return os.path.getsize(path)
def read_glb(path):
    """-> {node: {material: dict(P,N,U,C,I)}} (raw or plain accessors only)"""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]; T = {5126: 'f4', 5123: 'u2', 5125: 'u4', 5121: 'u1'}; K = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4); out = {}
    def get(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; k = K[a['type']]; r = np.frombuffer(B, T[a['componentType']], a['count'] * k, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, k)
        return r / 65535. if a.get('normalized') and a['componentType'] == 5123 else r
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        d = out.setdefault(nd['name'], {})
        for p in j['meshes'][nd['mesh']]['primitives']:
            A = p['attributes']; d[j['materials'][p['material']]['name']] = dict(P=get(A['POSITION']), N=get(A['NORMAL']), U=get(A['TEXCOORD_0']), C=get(A['COLOR_0'])[:, :3] if 'COLOR_0' in A else np.ones((j['accessors'][A['POSITION']]['count'], 3)), I=get(p['indices']).ravel())
    return out
