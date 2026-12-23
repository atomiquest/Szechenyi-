"""Makes the assembled model small (used by arch.py): normals fixed first, faces that nobody in the court can ever see dropped, parts sorted into
what must be there at the start and *_fine, vertices welded, GLB written without Blender."""
import json, struct, math, time, numpy as np
from geo import loop_normals, tri, Obj
import shapely.geometry as sg
from shapely.ops import unary_union

def corner_normals(p):
    """world normals per corner, before anything is taken away"""
    sz = p['sz'].astype(np.int64); fs = np.concatenate([[0], np.cumsum(sz)[:-1]]).astype(np.int64); n = loop_normals(p['V'], p['L'].astype(np.int64), fs, sz, np.full(len(sz), math.cos(math.radians(p['ang'])))); f = p['F'][p['L']]
    return n[:, :1]*f[:, 0:3]+n[:, 1:2]*f[:, 3:6]+n[:, 2:]*f[:, 6:9]

def eyes(LAY, FLOORS):
    """where a visitor's eye can be: deck, terraces, pools; the spots too, so that whatever throws a shadow stays"""
    rg = np.random.default_rng(1); P = []
    def grid(poly, y, s):
        x0, z0, x1, z1 = poly.bounds; g = np.stack(np.meshgrid(np.arange(x0, x1, s), np.arange(z0, z1, s), indexing='ij'), -1).reshape(-1, 2)+s/2; g = g+rg.uniform(-.35, .35, g.shape)*s
        for q in g:
            if poly.contains(sg.Point(q)): P.append((q[0], y+rg.uniform(-.25, .05), q[1]))
        b = poly.buffer(-.25); r = [b.exterior] if b.geom_type == 'Polygon' and not b.is_empty else [k.exterior for k in getattr(b, 'geoms', [])]
        for e in r:
            for t in np.arange(0, e.length, s*.6): c = e.interpolate(t); P.append((c.x, y, c.y))
    deck = sg.Polygon(LAY['walk']).buffer(0); pools = LAY['pools'].values() if isinstance(LAY['pools'], dict) else LAY['pools']; po = [sg.Polygon([v[:2] for v in p['pts']]).buffer(0) for p in pools]
    grid(deck, 1.68, 1.7)
    for p in po: grid(p, .25, 2.4)
    for y, q in FLOORS:
        g = sg.Polygon([list(v) for v in (q.exterior.coords if hasattr(q, 'exterior') else q)]).buffer(0)
        if g.area > .5: [grid(k, y+1.68, 1.2) for k in (g.geoms if hasattr(g, 'geoms') else [g])]
    for s in LAY['spots']: P.append(tuple(s['pos']))
    return np.array(P, np.float32)

def prune(objs, LAY, FLOORS, log=print):
    from embreex import rtcore_scene as rtcs; from embreex.mesh_construction import TriangleMesh; from scipy.spatial import cKDTree
    t0 = time.time(); ps = [p for o in objs for p in o.p]; T, face, part = [], [], []; nf = 0
    for i, p in enumerate(ps):
        sz = p['sz'].astype(np.int64); fs = np.concatenate([[0], np.cumsum(sz)[:-1]]); k = sz-2; a = np.repeat(fs, k); j = np.concatenate([np.arange(1, q+1) for q in k]); T.append(p['W'][p['L'][np.stack([a, a+j, a+j+1], 1)]]); face.append(np.repeat(np.arange(len(sz)), k)+nf); part.append(np.full(len(a), i)); nf += len(sz)
    T = np.concatenate(T).astype(np.float32); face = np.concatenate(face); E = eyes(LAY, FLOORS); pools = LAY['pools'].values() if isinstance(LAY['pools'], dict) else LAY['pools']; w = []
    s = rtcs.EmbreeScene(); mesh = TriangleMesh(s, T); N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); A = np.linalg.norm(N, axis=1); N = N/np.maximum(A, 1e-12)[:, None]; A = A/2
    C = T.mean(1); tree = cKDTree(E); rg = np.random.default_rng(2); seen = np.zeros(nf, bool); rays = 0
    def shoot(t, bary, q):          # t: triangles, q: indices of eyes
        nonlocal rays
        P = (T[t]*bary[:, :, None]).sum(1)+N[t]*2e-3; D = E[q]-P; r = np.linalg.norm(D, axis=1); D /= r[:, None]; ok = (D*N[t]).sum(1) > .008; t, P, D, r = t[ok], P[ok], D[ok], r[ok]; rays += len(t)
        if len(t): h = s.run(P.astype(np.float32), D.astype(np.float32), dists=(r-.02).astype(np.float32), query='OCCLUDED'); seen[face[t[np.asarray(h) < 0]]] = True
    near = tree.query(C, k=48)[1]; bc = lambda n: rg.dirichlet((.75, .75, .75), n).astype(np.float32); mid = np.full((len(T), 3), 1/3, np.float32)
    for k in range(6): t = np.nonzero(~seen[face])[0]; shoot(t, mid[t], near[t, k*2]); t = np.nonzero(~seen[face])[0]; shoot(t, mid[t], rg.integers(0, len(E), len(t)))
    for k in range(60): t = np.nonzero(~seen[face])[0]; shoot(t, bc(len(t)), near[t, rg.integers(0, 48, len(t))]); t = np.nonzero(~seen[face])[0]; shoot(t, bc(len(t)), rg.integers(0, len(E), len(t)))
    big = np.nonzero(~seen[face] & (A > .15))[0]
    for k in range(int(600)):       # large faces may show only a corner
        big = big[~seen[face[big]]]
        if not len(big): break
        shoot(big, bc(len(big)), rg.integers(0, len(E), len(big)))
    # last word: what is really seen first from places drawn at random, in all directions. The same rays tell what each part is worth: the
    # part of the view it fills, much less where a front face lies close behind it (ornament on a wall), full where one would look through a hole
    a0 = int(seen.sum()); step = .33; az, el = np.meshgrid(np.radians(np.arange(0, 360, step)), np.radians(np.arange(-60, 62, step)), indexing='ij'); D0 = np.stack([np.cos(el)*np.sin(az), np.sin(el), -np.cos(el)*np.cos(az)], 2).reshape(-1, 3).astype(np.float32); ce = np.cos(el).ravel(); F_ = E[:len(E)-len(LAY['spots'])]; part = np.concatenate(part); cost = np.zeros(len(ps)); n_ = 72
    for i in rg.choice(len(F_), n_, replace=False):
        D = D0+rg.uniform(-.0029, .0029, D0.shape).astype(np.float32); D /= np.linalg.norm(D, axis=1, keepdims=True); O_ = np.repeat(F_[i][None], len(D), 0).astype(np.float32); r = s.run(O_, D, output=1); h = r['primID']; k = np.nonzero(h >= 0)[0]; h = h[k]; f = (N[h]*D[k]).sum(1) < -1e-4; k, h = k[f], h[f]; t = r['tfar'][k]; seen[face[h]] = True
        r2 = s.run(O_[k]+D[k]*(t+.004)[:, None], D[k], output=1); h2 = r2['primID']; ok = h2 >= 0; ok &= (N[h2]*D[k]).sum(1) < 0; ok &= r2['tfar'] < .75; cost += np.bincount(part[h], np.where(ok, .1, 1.)*ce[k], len(ps))
    for p, c in zip(ps, cost): p['worth'] = c/n_*step*step
    log('%d of %d faces were only found by looking from %d random places' % (int(seen.sum())-a0, int(seen.sum()), n_))
    drop = ~seen; tot = 0; i0 = 0
    for o in objs:
        keep_ = []
        for p in o.p:
            n = len(p['sz']); k = seen[i0:i0+n]; i0 += n
            if not k.any(): tot += int((p['sz']-2).sum()); continue
            if not k.all():
                c = np.repeat(k, p['sz']); tot += int((p['sz'][~k]-2).sum()); L_ = p['L'][c]; u, inv = np.unique(L_, return_inverse=True)
                p['V'] = p['V'][u]; p['W'] = p['W'][u]; p['F'] = p['F'][u]; p['L'] = inv.astype(np.int32).reshape(-1); p['sz'] = p['sz'][k]
                for a in ('uv0', 'uv1', 'N'): p[a] = p[a][c]
            keep_.append(p)
        o.p[:] = keep_
    log('pruned %d of %d triangles that nobody can see (%d eyes, %.0fM rays, %.0fs)' % (tot, len(T), len(E), rays/1e6, time.time()-t0)); return E

def nverts(p):
    q = np.concatenate([np.round(p['W'][p['L']]*2000), np.round(p['N']*100), np.round(p['uv0']*1000), np.round(p['uv1']*1000)], 1).astype(np.int64); return len(np.unique(q, axis=0))

def split(objs, budget, never=('ground', 'cascade'), log=print):
    """*_fine takes the parts whose absence is noticed least for their weight (see 'worth' in prune) until the rest fits the budget of vertices"""
    R = []
    for o in objs:
        for p in o.p: p['nv'] = nverts(p); R.append((p['worth']/p['nv'], p['nv'], o.name in never, p))
    base = sum(q[1] for q in R if q[2]); fine = set(); lost = 0.; lim = 0.
    for w, n, k, p in sorted([q for q in R if not q[2]], key=lambda q: -q[0]):
        if base+n <= budget and not fine: base += n
        else: fine.add(id(p)); lost += p['worth']; lim = lim or w
    out = []
    for o in objs:
        f = Obj(o.name+'_fine', o.atlas); f.p = [p for p in o.p if id(p) in fine]; o.p[:] = [p for p in o.p if id(p) not in fine]; out.append(o)
        if f.p: out.append(f)
    log('base %d vertices, fine %d; without the fine parts %.2f square degrees of the view would be missing or bare on average' % (base, sum(q[1] for q in R)-base, lost)); return out

def write_glb(objs, COLOR, fn):
    """one mesh per object, one primitive per material, vertices welded where position, normal and both UVs agree"""
    B = bytearray(); V = []; ACC = []; MAT = []; NODE = []; MESH = []; rep = {}
    def acc(a, typ, comp, tgt, mm=False):
        while len(B) % 4: B.append(0)
        V.append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes, target=tgt)); B.extend(a.tobytes()); q = dict(bufferView=len(V)-1, componentType=comp, count=len(a) if typ != 'SCALAR' else a.size, type=typ)
        if mm: q['min'] = [float(v) for v in a.min(0)]; q['max'] = [float(v) for v in a.max(0)]
        ACC.append(q); return len(ACC)-1
    for o in objs:
        prim = []; nt = nv = 0
        for m in dict.fromkeys(p['mat'] for p in o.p):
            Q = [p for p in o.p if p['mat'] == m]; P = np.concatenate([p['W'][p['L']] for p in Q]); N = np.concatenate([p['N'] for p in Q]); U = np.concatenate([p['uv0'] for p in Q]); L = np.concatenate([p['uvL'] for p in Q]); sz = np.concatenate([p['sz'] for p in Q]).astype(np.int64); fs = np.concatenate([[0], np.cumsum(sz)[:-1]])
            N = N/np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); key = np.concatenate([np.round(P*4000), np.round(N*250), np.round(U*2000), np.round(L*32768)], 1).astype(np.int64); _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(-1)
            k = sz-2; a = np.repeat(fs, k); j = np.arange(int(k.sum()))-np.repeat(np.concatenate([[0], np.cumsum(k)[:-1]]), k)+1; I = inv[np.stack([a, a+j, a+j+1], 1)]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
            order = np.full(len(ix), -1, np.int64); f = I.ravel(); u, first = np.unique(f, return_index=True); order[u[np.argsort(first)]] = np.arange(len(u)); src = np.empty(len(u), np.int64); src[order[u]] = ix[u]; I = order[I]
            if m not in MAT: MAT.append(m)
            uv = lambda q: np.stack([q[src, 0], 1-q[src, 1]], 1).astype(np.float32)
            prim.append(dict(attributes=dict(POSITION=acc(P[src].astype(np.float32), 'VEC3', 5126, 34962, True), NORMAL=acc(N[src].astype(np.float32), 'VEC3', 5126, 34962), TEXCOORD_0=acc(uv(U), 'VEC2', 5126, 34962), TEXCOORD_1=acc(uv(L), 'VEC2', 5126, 34962)), indices=acc(I.ravel().astype(np.uint32), 'SCALAR', 5125, 34963), material=MAT.index(m), mode=4)); nt += len(I); nv += len(src)
        MESH.append(dict(name=o.name, primitives=prim)); NODE.append(dict(name=o.name, mesh=len(MESH)-1)); rep[o.name] = dict(tris=nt, verts=nv)
    mats = [dict(name=m, doubleSided=False, pbrMetallicRoughness=dict(baseColorFactor=[*COLOR.get(m, (1, 0, 1)), 1], metallicFactor=0, roughnessFactor=.15 if m == 'glass_window' else .75)) for m in MAT]
    J = dict(asset=dict(version='2.0', generator='szechenyi arch.py'), scene=0, scenes=[dict(nodes=list(range(len(NODE))))], nodes=NODE, meshes=MESH, materials=mats, accessors=ACC, bufferViews=V, buffers=[dict(byteLength=len(B))]); q = json.dumps(J, separators=(',', ':')).encode(); q += b' '*(-len(q) % 4); B += b'\0'*(-len(B) % 4)
    open(fn, 'wb').write(b'glTF'+struct.pack('<II', 2, 28+len(q)+len(B))+struct.pack('<I', len(q))+b'JSON'+q+struct.pack('<I', len(B))+b'BIN\0'+bytes(B)); return rep
