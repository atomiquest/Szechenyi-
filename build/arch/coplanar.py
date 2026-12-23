"""Faces that lie in one plane and fight for the same pixels (the picture is shifted by a part of a pixel in every frame, so they flicker even when the visitor stands still).

  python3 build/arch/coplanar.py [--site DIR] [--phone] [--gap 3] [--top 60] [--out FILE] [--near X,Z,R] [--pools D] [--scene DIR] [--raw FILE.glb]

Looks at everything the page draws from its model files: arch_v4, arch_v4_fine, props_v4, props_v4_more (--phone: the ph_* packs), as packed (quantised) and with every copy of
a prop at its place. coplanar_scene.mjs runs the page's own buildWorld() in node for that. Lists every pair of faces of different parts, and doubled faces within one part,
that face the same way, overlap, and lie closer together than --gap millimetres; the area counts only where they are that close.

  seen     cm2 in which the two faces lie within the gap AND which a visitor can see: rays go from every such place to eyes on the deck (1.68 m), in the pools (0.25 m over
           the deck level) and on the terraces one can walk on, every 2 m; what no eye reaches is counted under "hidden" (inside walls, under floors, on roofs)
  eye      metres to the nearest eye that sees it; the list is sorted by seen / max(eye, 1)^2
  gap      millimetres from A to B along A's normal (0.0: one plane), smallest and largest of the group
  fights   from how many metres on the depth buffer cannot tell them apart (24 bits, near plane 0.08 m: step = distance^2 / 1.34e6): 0 = always, 37 m at 1 mm, 63 m at 3 mm
Parts: OBJECT|material for the building, PROP#copy|material for props. --near: only what lies within R metres of (X, Z). --pools: only what lies within D metres of the outline of a pool and below y 1.3 (rims, steps, walls). --out: the full list as JSON. --raw: only the building, straight from the modellers' file (exact: the packs round every corner to a grid of up to 2.2 mm).
Not looked at: leaves, bark, cloth, hair (loose sheets), clear glass (it writes no depth), the water and what js/water.js draws below it."""
import sys, os, json, math, subprocess, tempfile, time
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'; W = os.path.abspath(HERE + '../..') + '/'; sys.path.insert(0, HERE)
SKIP = ('foliage', 'bark', 'fairy', 'cloth', 'cloth_terry', 'hair', 'skin', 'glare', 'glass_clear')
NEAR, BITS = 0.08, 24

@njit(cache=True)
def bvh(cen, lo, hi):
    n = len(cen); idx = np.arange(n); nl = 2*n; L = np.zeros((nl, 3)); H = np.zeros((nl, 3)); A = np.zeros(nl, np.int64); B = np.zeros(nl, np.int64); leaf = np.zeros(nl, np.int64)
    st = np.zeros((256, 3), np.int64); sp = 1; st[0] = (0, 0, n); cnt = 1
    while sp > 0:
        sp -= 1; nd, s, e = st[sp]; l = np.full(3, 1e30); h = np.full(3, -1e30); cl = np.full(3, 1e30); ch = np.full(3, -1e30)
        for q in range(s, e):
            t = idx[q]
            for k in range(3): l[k] = min(l[k], lo[t, k]); h[k] = max(h[k], hi[t, k]); cl[k] = min(cl[k], cen[t, k]); ch[k] = max(ch[k], cen[t, k])
        L[nd] = l; H[nd] = h
        if e-s <= 6: A[nd] = s; B[nd] = e; leaf[nd] = 1; continue
        k = np.argmax(ch-cl); m = (s+e)//2; sub = idx[s:e]; o = np.argsort(cen[sub, k]); idx[s:e] = sub[o]
        A[nd] = cnt; B[nd] = cnt+1; st[sp] = (cnt, s, m); st[sp+1] = (cnt+1, m, e); sp += 2; cnt += 2
    return idx, L[:cnt], H[:cnt], A[:cnt], B[:cnt], leaf[:cnt]

@njit(cache=True)
def clip(p, n, a, b, c, o):
    """the part of the convex polygon p[:n] where a x + b y + c >= 0, written to o; returns its number of corners"""
    m = 0
    for k in range(n):
        x0 = p[k, 0]; y0 = p[k, 1]; q = (k+1) % n; x1 = p[q, 0]; y1 = p[q, 1]; d0 = a*x0+b*y0+c; d1 = a*x1+b*y1+c
        if d0 >= 0: o[m, 0] = x0; o[m, 1] = y0; m += 1
        if (d0 >= 0) != (d1 >= 0): t = d0/(d0-d1); o[m, 0] = x0+(x1-x0)*t; o[m, 1] = y0+(y1-y0)*t; m += 1
    return m

@njit(cache=True)
def search(T, N, idx, L, H, A, B, leaf, gap, cosmin, amin, cap):
    """pairs i < j: [i, j, area within the gap, gap at its middle (j above i along i's normal), x, y, z]"""
    out = np.zeros((cap, 7)); no = 0; st = np.empty(512, np.int64); pa = np.empty((24, 2)); pb = np.empty((24, 2)); full = False
    for i in range(len(T)):
        n = N[i]
        if n[0] == 0. and n[1] == 0. and n[2] == 0.: continue
        p0 = T[i, 0]; e1 = T[i, 1]-p0; l = math.sqrt(e1[0]*e1[0]+e1[1]*e1[1]+e1[2]*e1[2])
        if l < 1e-9: continue
        u = e1/l; v = np.array([n[1]*u[2]-n[2]*u[1], n[2]*u[0]-n[0]*u[2], n[0]*u[1]-n[1]*u[0]]); e2 = T[i, 2]-p0; x2 = e2[0]*u[0]+e2[1]*u[1]+e2[2]*u[2]; y2 = e2[0]*v[0]+e2[1]*v[1]+e2[2]*v[2]
        lo0 = min(T[i, 0, 0], T[i, 1, 0], T[i, 2, 0])-gap; hi0 = max(T[i, 0, 0], T[i, 1, 0], T[i, 2, 0])+gap; lo1 = min(T[i, 0, 1], T[i, 1, 1], T[i, 2, 1])-gap; hi1 = max(T[i, 0, 1], T[i, 1, 1], T[i, 2, 1])+gap
        lo2 = min(T[i, 0, 2], T[i, 1, 2], T[i, 2, 2])-gap; hi2 = max(T[i, 0, 2], T[i, 1, 2], T[i, 2, 2])+gap; sp = 1; st[0] = 0
        while sp > 0:
            sp -= 1; nd = st[sp]
            if L[nd, 0] > hi0 or H[nd, 0] < lo0 or L[nd, 1] > hi1 or H[nd, 1] < lo1 or L[nd, 2] > hi2 or H[nd, 2] < lo2: continue
            if leaf[nd] == 0: st[sp] = A[nd]; st[sp+1] = B[nd]; sp += 2; continue
            for w in range(A[nd], B[nd]):
                j = idx[w]
                if j <= i: continue
                m = N[j]; c = n[0]*m[0]+n[1]*m[1]+n[2]*m[2]
                if c < cosmin: continue
                hmin = 1e30; hmax = -1e30
                for k in range(3):
                    d = T[j, k]-p0; h = d[0]*n[0]+d[1]*n[1]+d[2]*n[2]; pa[k, 0] = d[0]*u[0]+d[1]*u[1]+d[2]*u[2]; pa[k, 1] = d[0]*v[0]+d[1]*v[1]+d[2]*v[2]; pb[k, 0] = h; hmin = min(hmin, h); hmax = max(hmax, h)
                if hmin > gap or hmax < -gap: continue
                h0 = pb[0, 0]; h1 = pb[1, 0]; h2 = pb[2, 0]; ax = pa[1, 0]-pa[0, 0]; ay = pa[1, 1]-pa[0, 1]; bx = pa[2, 0]-pa[0, 0]; by = pa[2, 1]-pa[0, 1]; det = ax*by-bx*ay
                if det < 1e-12: continue
                gx = ((h1-h0)*by-(h2-h0)*ay)/det; gy = (ax*(h2-h0)-bx*(h1-h0))/det; g0 = h0-gx*pa[0, 0]-gy*pa[0, 1]
                k = clip(pa, 3, 0., 1., 0., pb)
                if k < 3: continue
                k = clip(pb, k, -y2, x2-l, y2*l, pa)
                if k < 3: continue
                k = clip(pa, k, y2, -x2, 0., pb)
                if k < 3: continue
                k = clip(pb, k, gx, gy, g0+gap, pa)
                if k < 3: continue
                k = clip(pa, k, -gx, -gy, gap-g0, pb)
                if k < 3: continue
                ar = 0.; cx = 0.; cy = 0.
                for q in range(k): r = (q+1) % k; ar += pb[q, 0]*pb[r, 1]-pb[r, 0]*pb[q, 1]; cx += pb[q, 0]; cy += pb[q, 1]
                ar *= .5; cx /= k; cy /= k
                if ar < amin: continue
                if no == cap: full = True; break
                out[no, 0] = i; out[no, 1] = j; out[no, 2] = ar; out[no, 3] = g0+gx*cx+gy*cy; out[no, 4] = p0[0]+cx*u[0]+cy*v[0]; out[no, 5] = p0[1]+cx*u[1]+cy*v[1]; out[no, 6] = p0[2]+cx*u[2]+cy*v[2]; no += 1
            if full: break
        if full: break
    return out[:no], full

def load_raw(f, layout):
    """the building as the modellers wrote it (build/bake/arch_raw.glb): exact, not rounded by the pack"""
    import after as A
    T = []; lab = []; names = []
    for p in A.Glb(f).prims():
        if p.mat in SKIP: continue
        names.append('%s|%s' % (p.node, p.mat)); T.append(p.P[p.I].astype('f8')); lab.append(np.full(len(p.I), len(names)-1, np.int32))
    return np.concatenate(T), np.concatenate(lab), names, json.load(open(layout)), {}, [os.path.basename(f)]

def load(d):
    """-> triangles (n, 3, 3), label number of each, labels, layout"""
    S = json.load(open(d + 'scene.json')); b = open(d + 'scene.bin', 'rb').read(); F = np.frombuffer(b, '<f4'); U = np.frombuffer(b, '<u4'); T = []; lab = []; names = []; left = {}
    for p in S['parts']:
        if p['mat'] in SKIP or p['mat'].startswith(('cloth', 'person')) or p['clear'] or p['node'].startswith('leaves') or not p['mat']: left[p['mat'] or p['prop'] or p['node']] = left.get(p['mat'] or p['prop'] or p['node'], 0) + p['ni']//3*max(1, len(p['mats'])); continue
        P = F[p['pos']:p['pos']+3*p['n']].reshape(-1, 3).astype('f8'); I = U[p['ix']:p['ix']+p['ni']].reshape(-1, 3)
        if not p['mats']: names.append('%s|%s' % (p['node'].split('/')[0] or '(made by the page)', p['mat'])); T.append(P[I]); lab.append(np.full(len(I), len(names)-1, np.int32)); continue
        for k, m in enumerate(p['mats']): M = np.array(m).reshape(4, 4).T; names.append('%s#%d|%s' % (p['prop'], k, p['mat'])); T.append((P @ M[:3, :3].T + M[:3, 3])[I]); lab.append(np.full(len(I), len(names)-1, np.int32))
    return np.concatenate(T), np.concatenate(lab), names, S['layout'], left, S['files']

def eye_distance(L):
    """how near the eye of a visitor comes to a point: 0 inside the walkable outline or a pool (eyes between 0.2 and 1.9 m), else the distance to it"""
    P = [np.array(L['walk'], float)] + [np.array([q[:2] for q in p['pts']], float) for p in L['pools'].values()]
    def inside(Q, x, z):
        c = np.zeros(len(x), bool); j = len(Q)-1
        for i in range(len(Q)):
            a, b = Q[i], Q[j]
            with np.errstate(divide='ignore', invalid='ignore'): c ^= ((a[1] > z) != (b[1] > z)) & (x < (b[0]-a[0])*(z-a[1])/(b[1]-a[1])+a[0])
            j = i
        return c
    def edge(Q, x, z):
        d = np.full(len(x), 1e9)
        for a, b in zip(Q, np.roll(Q, 1, 0)): e = b-a; t = np.clip(((x-a[0])*e[0]+(z-a[1])*e[1])/max(e@e, 1e-12), 0, 1); d = np.minimum(d, np.hypot(x-a[0]-e[0]*t, z-a[1]-e[1]*t))
        return d
    def rim(x, z): return np.min([edge(Q, x, z) for Q in P[1:]], 0)
    f_inside = inside
    def f(x, y, z):
        x, y, z = (np.atleast_1d(np.asarray(v, float)) for v in (x, y, z)); d = np.full(len(x), 1e9)
        for Q in P: d = np.minimum(d, np.where(inside(Q, x, z), 0, edge(Q, x, z)))
        return np.hypot(d, np.maximum(0, np.abs(y-1.05)-.85))
    f.rim = rim; f.inside = f_inside; return f

def eyes(L, col):
    """where a visitor's eye can be: a grid over the deck and the pools, and over the other levels that the colliders name"""
    ED = eye_distance(L); W_ = np.array(L['walk'], float); x = np.arange(W_[:, 0].min(), W_[:, 0].max(), 2.); z = np.arange(W_[:, 1].min(), W_[:, 1].max(), 2.); X, Z = [v.ravel() for v in np.meshgrid(x, z)]
    k = ED(X, np.full(len(X), 1.05), Z) == 0; X, Z = X[k], Z[k]; wet = np.zeros(len(X), bool)
    for p in L['pools'].values(): Q = np.array([q[:2] for q in p['pts']], float); wet |= ED.inside(Q, X, Z)
    E = [np.stack([X, np.where(wet, .25, 1.68), Z], 1)]
    for y, out in (col or {}).get('floors', []):
        Q = np.array(out, float); x = np.arange(Q[:, 0].min(), Q[:, 0].max(), 1.5); z = np.arange(Q[:, 1].min(), Q[:, 1].max(), 1.5); X, Z = [v.ravel() for v in np.meshgrid(x, z)]; k = ED.inside(Q, X, Z); E.append(np.stack([X[k], np.full(int(k.sum()), y+1.68), Z[k]], 1))
    return np.concatenate(E)

def visible(T, P, N, E, reach=70.):
    """for every place P (with normal N): distance to the nearest eye that sees it, inf if none does"""
    from embreex import rtcore_scene as rtcs; from embreex.mesh_construction import TriangleMesh
    S = rtcs.EmbreeScene(); TriangleMesh(S, T.astype(np.float32)); out = np.full(len(P), np.inf); E = E.astype(np.float32)
    for a in range(0, len(P), 1500):
        p = (P[a:a+1500]+N[a:a+1500]*.005).astype(np.float32); d = E[None]-p[:, None]; l = np.linalg.norm(d, axis=2); ok = ((d*N[a:a+1500, None]).sum(2) > .03*l) & (l < reach); i, j = np.nonzero(ok)
        if not len(i): continue
        free = np.asarray(S.run(p[i], (d[i, j]/l[i, j][:, None]).astype(np.float32), dists=(l[i, j]-.05).astype(np.float32), query='OCCLUDED')) < 0; np.minimum.at(out, a+i[free], l[i, j][free])
    return out

def first_hits(T, o, d, far):
    """what every ray meets first in the faces T: distance (inf: nothing) and face (-1). Runs in a process of its own: a second embree scene in one process gives wrong
    answers (embreex), and this way any number of models can be compared"""
    import multiprocessing as mp
    with mp.get_context('spawn').Pool(1) as p: return p.apply(_first_hits, (np.asarray(T, np.float32), o, d, far))      # spawn, not fork: the child must not inherit a scene

def _first_hits(T, o, d, far):
    from embreex import rtcore_scene as rtcs; from embreex.mesh_construction import TriangleMesh
    S = rtcs.EmbreeScene(); mesh = TriangleMesh(S, np.ascontiguousarray(T, np.float32)); t = np.full(len(o), np.inf, np.float32); pid = np.full(len(o), -1, np.int32)
    for a in range(0, len(o), 400000):
        r = S.run(np.ascontiguousarray(o[a:a+400000], np.float32), np.ascontiguousarray(d[a:a+400000], np.float32), dists=np.ascontiguousarray(far[a:a+400000], np.float32), query='INTERSECT', output=1)
        p = np.asarray(r['primID']); pid[a:a+400000] = p; t[a:a+400000] = np.where(p >= 0, np.asarray(r['tfar']), np.inf)
    return t, pid

def rays_to(P, Nn, E, rng, near=4, more=8, reach=70.):
    """rays from eyes to places P (with normals Nn): for every place the nearest eyes in front of it and some more. -> origins, directions, lengths, number of the place"""
    O = []; D = []; L = []; K = []; ne = near+more; E = E.astype(np.float32)
    for a in range(0, len(P), 2000):
        p = P[a:a+2000]+Nn[a:a+2000]*.004; d = E[None]-p[:, None]; l = np.linalg.norm(d, axis=2); ok = ((d*Nn[a:a+2000, None]).sum(2) > .03*l) & (l < reach) & (l > .3)
        pick = np.concatenate([np.argsort(np.where(ok, l, 1e9), axis=1)[:, :near], np.argsort(np.where(ok, rng.random(l.shape), 9.), axis=1)[:, :more]], 1); i = np.repeat(np.arange(len(p)), ne); j = pick.ravel(); g = ok[i, j]; i, j = i[g], j[g]
        O.append(E[j]); D.append(-d[i, j]/l[i, j][:, None]); L.append(l[i, j]); K.append(a+i)
    return np.concatenate(O).astype(np.float32), np.concatenate(D).astype(np.float32), np.concatenate(L).astype(np.float32), np.concatenate(K)

if __name__ == '__main__':
    A_ = sys.argv[1:]; opt = lambda k, d=None: A_[A_.index(k)+1] if k in A_ else d
    site = os.path.abspath(opt('--site', W + 'site')); phone = '--phone' in A_; gap = float(opt('--gap', 3))/1000; top = int(opt('--top', 60)); near = opt('--near'); t0 = time.time()
    d = opt('--scene')
    if not d and not opt('--raw'):
        d = tempfile.mkdtemp(prefix='coplanar_'); r = subprocess.run(['node', HERE + 'coplanar_scene.mjs', site, d] + (['phone'] if phone else []), capture_output=True, text=True, env=dict(os.environ, NODE_NO_WARNINGS='1'))
        if r.returncode: sys.exit(r.stderr[-2000:])
    T, lab, names, L, left, files = load_raw(opt('--raw'), W + 'build/layout_v4.json') if opt('--raw') else load(d.rstrip('/') + '/'); n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); a = np.linalg.norm(n, axis=1); N = np.where(a[:, None] > 1e-14, n/np.maximum(a, 1e-30)[:, None], 0.); area = a/2
    print('%s: %d triangles of %d parts (%s). Not looked at: %s' % (site, len(T), len(names), ' '.join(f.split('/')[-1] for f in files), ', '.join('%s %d' % kv for kv in sorted(left.items(), key=lambda kv: -kv[1])[:12])), flush=True)
    b = bvh(T.mean(1), T.min(1), T.max(1)); cap = 3000000
    while True:
        R, full = search(T, N, *b, gap, math.cos(math.radians(3)), 2e-5, cap)
        if not full: break
        cap *= 3
    i, j = R[:, 0].astype(int), R[:, 1].astype(int); ar, g, X = R[:, 2], R[:, 3], R[:, 4:7]; ED = eye_distance(L); k = np.ones(len(ar), bool)
    if near: x0, z0, r0 = map(float, near.split(',')); k &= np.hypot(X[:, 0]-x0, X[:, 2]-z0) < r0
    if opt('--pools'): k &= (ED.rim(X[:, 0], X[:, 2]) < float(opt('--pools'))) & (X[:, 1] < 1.3)
    i, j, ar, g, X = i[k], j[k], ar[k], g[k], X[k]; site = site if os.path.isdir(site + '/assets') else W + 'site'; col = json.load(open(site + '/assets/' + L['files']['colliders'].split('/')[-1])) if os.path.exists(site + '/assets/' + L['files']['colliders'].split('/')[-1]) else {}
    E = eyes(L, col); eye = visible(T, X, N[i], E); see = np.isfinite(eye)
    print('%d pairs of faces within %.1f mm: %.2f m2, of which %.2f m2 can be seen from one of %d places of the eye (%.0f s)' % (len(ar), gap*1000, ar.sum(), ar[see].sum(), len(E), time.time()-t0), flush=True)
    # groups: the two kinds of part (copies of a prop taken together), and whether the faces look up, down or sideways
    base = [s.split('|')[0].split('#')[0] + '|' + s.split('|')[1] for s in names]; way = np.where(N[i, 1] > .7, 'up', np.where(N[i, 1] < -.7, 'down', 'side')); G = {}
    for q in range(len(ar)):
        A, B = sorted((base[lab[i[q]]], base[lab[j[q]]])); same = lab[i[q]] == lab[j[q]]; k = (A, B if not same else '(the same part)', way[q]); G.setdefault(k, []).append(q)
    rows = []
    for k, q in G.items():
        q = np.array(q); v = q[see[q]]; places = {}
        for o in v: p = places.setdefault(tuple(np.round(X[o]/2).astype(int)), [0., o, 0.]); p[0] += ar[o]; p[1], p[2] = (o, ar[o]) if ar[o] > p[2] else (p[1], p[2])
        pl = sorted(places.values(), key=lambda p: -p[0]/max(eye[p[1]], 1)**2); ga = np.abs(g[q]); fight = math.sqrt(np.average(ga, weights=ar[q])*NEAR*2**BITS)
        rows.append(dict(a=k[0], b=k[1], way=k[2], area=float(ar[q].sum()), seen=float(ar[v].sum()), score=float((ar[v]/np.maximum(eye[v], 1)**2).sum()), gap=[float(g[q].min()*1000), float(g[q].max()*1000)], fights=fight, eye=float(eye[v].min()) if len(v) else None, n=len(q),
                         places=[dict(at=[round(float(c), 2) for c in X[p[1]]], seen=float(p[0]), eye=float(eye[p[1]]), gap=float(g[p[1]]*1000)) for p in pl]))
    rows.sort(key=lambda r: -r['score']); vis = [r for r in rows if r['seen'] > 0]
    print('\n%9s %5s %12s %6s %5s  %-42s %-42s %s' % ('seen cm2', 'eye', 'gap mm', 'fights', 'faces', 'part A', 'part B', 'largest places (x, y, z: cm2)'))
    for r in vis[:top]: print('%9.0f %5.1f %5.1f..%5.1f %6.0f %5d  %-42s %-42s %s' % (r['seen']*1e4, r['eye'], *r['gap'], r['fights'], r['n'], r['a'][:42], (r['b']+' '+r['way'])[:42], '  '.join('(%.1f, %.2f, %.1f: %.0f)' % (*p['at'], p['seen']*1e4) for p in r['places'][:3])))
    hid = sorted([r for r in rows if r['area']-r['seen'] > .01], key=lambda r: r['seen']-r['area'])
    print('%d groups can be seen (the list shows the first %d). Hidden: %.1f m2, the largest: %s' % (len(vis), min(top, len(vis)), sum(r['area']-r['seen'] for r in rows), '; '.join('%s / %s %.1f m2' % (r['a'], r['b'], r['area']-r['seen']) for r in hid[:6])))
    if opt('--out'): json.dump(rows, open(opt('--out'), 'w'), indent=0); print('->', opt('--out'))
