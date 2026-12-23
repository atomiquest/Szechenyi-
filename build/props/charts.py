"""Few large texture charts for sculpted meshes: region growing on smoothed normals, seams preferably in creases, conformal unwrap (Blender), wide gutters.
Also: visibility of faces (what nobody can see is cut away before)."""
import math, heapq, numpy as np, bpy, view
from numba import njit, prange
from vol import _bvh, vnormals, smooth as laplace
@njit(cache=True, fastmath=True, parallel=True)
def _open(P, N, V, F, idx, L, H, A, B, leaf, nr):
    out = np.zeros(len(P))
    for q in prange(len(P)):
        n = N[q]; t0 = 1. if abs(n[0]) < .8 else 0.; t1 = 1.-t0; k = t0*n[0]+t1*n[1]; tx = t0-n[0]*k; ty = t1-n[1]*k; tz = -n[2]*k; l = math.sqrt(tx*tx+ty*ty+tz*tz); tx /= l; ty /= l; tz /= l; bx = n[1]*tz-n[2]*ty; by = n[2]*tx-n[0]*tz; bz = n[0]*ty-n[1]*tx
        ox = P[q, 0]+n[0]*2e-3; oy = P[q, 1]+n[1]*2e-3; oz = P[q, 2]+n[2]*2e-3; st = np.empty(128, np.int64); r0 = (math.sin(q*12.9898+1.)*43758.5453) % 1.; free = 0
        for r in range(nr):
            u = (r+.5)/nr; ph = 2*math.pi*((r*0.61803398875+r0) % 1.); s = math.sqrt(u); z = math.sqrt(1-u); c1 = s*math.cos(ph); c2 = s*math.sin(ph); dx = tx*c1+bx*c2+n[0]*z; dy = ty*c1+by*c2+n[1]*z; dz = tz*c1+bz*c2+n[2]*z
            if dy < -.25: continue                                      # nobody stands below the pedestal
            ix = 1/dx if abs(dx) > 1e-12 else 1e12; iy = 1/dy if abs(dy) > 1e-12 else 1e12; iz = 1/dz if abs(dz) > 1e-12 else 1e12; hit = False; sp = 1; st[0] = 0
            while sp > 0:
                sp -= 1; nd = st[sp]; x = (L[nd, 0]-ox)*ix; y = (H[nd, 0]-ox)*ix
                if x > y: x, y = y, x
                a0 = max(0., x); a1 = y; x = (L[nd, 1]-oy)*iy; y = (H[nd, 1]-oy)*iy
                if x > y: x, y = y, x
                a0 = max(a0, x); a1 = min(a1, y); x = (L[nd, 2]-oz)*iz; y = (H[nd, 2]-oz)*iz
                if x > y: x, y = y, x
                a0 = max(a0, x); a1 = min(a1, y)
                if a0 > a1: continue
                if leaf[nd]:
                    for w in range(A[nd], B[nd]):
                        t = idx[w]; f0 = F[t, 0]; f1 = F[t, 1]; f2 = F[t, 2]; px = V[f0, 0]; py = V[f0, 1]; pz = V[f0, 2]; e1x = V[f1, 0]-px; e1y = V[f1, 1]-py; e1z = V[f1, 2]-pz; e2x = V[f2, 0]-px; e2y = V[f2, 1]-py; e2z = V[f2, 2]-pz
                        hx = dy*e2z-dz*e2y; hy = dz*e2x-dx*e2z; hz = dx*e2y-dy*e2x; det = e1x*hx+e1y*hy+e1z*hz
                        if abs(det) < 1e-16: continue
                        iv = 1/det; sx = ox-px; sy = oy-py; sz = oz-pz; uu = (sx*hx+sy*hy+sz*hz)*iv
                        if uu < 0 or uu > 1: continue
                        qx = sy*e1z-sz*e1y; qy = sz*e1x-sx*e1z; qz = sx*e1y-sy*e1x; vv = (dx*qx+dy*qy+dz*qz)*iv
                        if vv < 0 or uu+vv > 1: continue
                        if (e2x*qx+e2y*qy+e2z*qz)*iv > 1e-6: hit = True; break
                    if hit: break
                else: st[sp] = A[nd]; st[sp+1] = B[nd]; sp += 2
            if not hit: free += 1
        out[q] = free/nr
    return out
def openness(V, F, nr=48, occ=None):
    """share of the hemisphere above every face from which somebody (or some light) could reach it"""
    V = np.asarray(V, float); F = np.asarray(F, np.int64); T = V[F]; n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-15)[:, None]; OV, OF = (V, F) if occ is None else (np.asarray(occ[0], float), np.asarray(occ[1], np.int64)); O = OV[OF]; return _open(np.ascontiguousarray(T.mean(1)), np.ascontiguousarray(n), OV, OF, *_bvh(O.mean(1), O.min(1), O.max(1)), nr)
def compact(V, F):
    """drops degenerate faces and unused vertices"""
    a = V[F]; F = F[np.linalg.norm(np.cross(a[:, 1]-a[:, 0], a[:, 2]-a[:, 0]), axis=1) > 1e-10]; ix, inv = np.unique(F, return_inverse=True); return V[ix], inv.reshape(-1, 3)
def adjacency(F):
    """edges between faces: (m,2) face pairs, (m,2) their common vertices"""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); f = np.tile(np.arange(len(F)), 3); s = np.sort(e, 1); o = np.lexsort((s[:, 1], s[:, 0])); s, f = s[o], f[o]; k = (s[1:] == s[:-1]).all(1); return np.stack([f[:-1][k], f[1:][k]], 1), s[:-1][k]
@njit(cache=True)
def _grow(st, nb, el, cc, N, A, seeds, SN, wn, wd):
    """multi-source Dijkstra over faces; crossing a face costs its deviation from the direction of the chart"""

    n = len(st)-1; lab = np.full(n, -1, np.int64); D = np.full(n, 1e30); h = [(0., np.int64(-1), np.int64(-1))]; h.pop()
    for s in range(len(seeds)): D[seeds[s]] = 0.; heapq.heappush(h, (0., np.int64(seeds[s]), np.int64(s)))
    while len(h):
        d, f, s = heapq.heappop(h)
        if lab[f] >= 0: continue
        lab[f] = s; D[f] = d
        for k in range(st[f], st[f+1]):
            g = nb[k]
            if lab[g] >= 0: continue
            c = 1-(N[g, 0]*SN[s, 0]+N[g, 1]*SN[s, 1]+N[g, 2]*SN[s, 2]); e = d+el[k]*(wd+wn*c*c)*cc[k]
            if e < D[g]: D[g] = e; heapq.heappush(h, (e, g, s))
    return lab, D
def segment(V, F, limit=78., kmax=260, it=5, soft=40, log=print):
    """labels of the faces. limit: largest angle (on the smoothed surface) between a face and the direction of its chart"""
    S = laplace(V, F, soft, .6, -.61); T = S[F]; N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-15)[:, None]; T0 = V[F]; n0 = np.cross(T0[:, 1]-T0[:, 0], T0[:, 2]-T0[:, 0]); ar = np.linalg.norm(n0, axis=1)/2; n0 /= np.maximum(2*ar, 1e-15)[:, None]; C = T0.mean(1)
    P, E = adjacency(F); mid = V[E].mean(1); el = np.linalg.norm(C[P[:, 0]]-mid, axis=1)+np.linalg.norm(C[P[:, 1]]-mid, axis=1); conv = np.einsum('ij,ij->i', C[P[:, 1]]-C[P[:, 0]], n0[P[:, 0]])/np.maximum(el, 1e-9); cc = 1+6*np.clip(conv, 0, .6)       # creases (concave edges) are dear: borders settle there
    a = np.concatenate([P[:, 0], P[:, 1]]); b = np.concatenate([P[:, 1], P[:, 0]]); L = np.tile(el, 2); K = np.tile(cc, 2); o = np.argsort(a, kind='stable'); a, b, L, K = a[o], b[o], L[o], K[o]; st = np.searchsorted(a, np.arange(len(F)+1))
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    _, comp = connected_components(coo_matrix((np.ones(len(a)), (a, b)), (len(F),)*2), directed=False); seeds = [int(np.nonzero(comp == c)[0][0]) for c in range(comp.max()+1)]; SN = N[seeds]; cl = math.cos(math.radians(limit)); scale = math.sqrt(ar.sum())
    def grow(): return _grow(st.astype(np.int64), b.astype(np.int64), L, K, N, ar, np.array(seeds, np.int64), np.ascontiguousarray(SN), 6., .12)
    def refit(lab):
        u, lab = np.unique(lab, return_inverse=True); lab = lab.ravel(); m = len(u); W = np.zeros((m, 3)); M = np.zeros((m, 3)); w = np.zeros(m); np.add.at(W, lab, N*ar[:, None]); np.add.at(M, lab, C*ar[:, None]); np.add.at(w, lab, ar); W /= np.maximum(np.linalg.norm(W, axis=1), 1e-12)[:, None]; M /= np.maximum(w, 1e-12)[:, None]
        e = np.linalg.norm(C-M[lab], axis=1)*(1+3*(1-np.einsum('ij,ij->i', N, W[lab]))); o = np.lexsort((e, lab)); f = o[np.searchsorted(lab[o], np.arange(m))]; return f, W
    while True:
        lab, D = grow()
        for _ in range(it): f, W = refit(lab); seeds = [int(x) for x in f]; SN = W; lab, D = grow()
        u, lab = np.unique(lab, return_inverse=True); lab = lab.ravel(); seeds = [seeds[x] for x in u]; SN = SN[u]
        dev = np.einsum('ij,ij->i', N, SN[lab]); bad = (dev < cl); sc = np.where(bad, ar*(1-dev), 0); tot = np.bincount(lab, sc, len(seeds)); big = np.bincount(lab, ar*bad, len(seeds)) > 2.5e-5*scale**2
        cand = np.nonzero(big)[0]
        if len(cand) == 0 or len(seeds) >= kmax: break
        cand = cand[np.argsort(-tot[cand])][:max(1, min(len(cand), kmax-len(seeds), 10+len(seeds)//5))]
        for c in cand: k = np.nonzero((lab == c) & bad)[0]; seeds.append(int(k[np.argmin(dev[k])]))
        SN = np.concatenate([SN, N[seeds[len(SN):]]])
    # smooth the borders: a face goes to the chart of the majority of its neighbours
    for _ in range(6):
        x = lab[b]; pair = np.stack([a, x], 1); same = np.bincount(a, x == lab[a], len(F)); change = 0; cnt = np.bincount(a, minlength=len(F)); odd = np.nonzero((same == 0) | ((same == 1) & (cnt == 3)))[0]
        for q in odd:
            z = x[st[q]:st[q+1]]
            if len(z) == 3 and z[0] != lab[q] and (z == z[0]).sum() >= 2: lab[q] = z[0]; change += 1
            elif len(z) == 3 and z[1] != lab[q] and z[1] == z[2]: lab[q] = z[1]; change += 1
        if not change: break
    # connected pieces only; tiny ones join their longest neighbour
    for _ in range(4):
        k = lab[a] == lab[b]; _, cp = connected_components(coo_matrix((np.ones(k.sum()), (a[k], b[k])), (len(F),)*2), directed=False); area = np.bincount(cp, ar); small = np.nonzero(area < 6e-5*scale**2)[0]
        if len(small) == 0: lab = cp; break
        sm = np.isin(cp, small); bd = (cp[a] != cp[b]) & sm[a]
        if not bd.any(): lab = cp; break
        key = np.stack([cp[a[bd]], cp[b[bd]]], 1); u, inv = np.unique(key, axis=0, return_inverse=True); w = np.bincount(inv.ravel(), L[bd]); tgt = {}
        for (p, q), z in zip(u, w):
            if p not in tgt or z > tgt[p][1]: tgt[p] = (q, z)
        m = np.arange(cp.max()+1)
        for p, (q, _) in tgt.items():
            if area[q] >= area[p]: m[p] = q
        lab = m[cp]
    u, lab = np.unique(lab, return_inverse=True); return lab.ravel(), P, E
def unwrap(V, F, lab, P, E, margin=.0045, area=None):
    """conformal map of every chart, all in one square with wide gutters. area: per face factor on the size of its chart (more texels for heads)"""
    me = view.np2me('uw', V, F); o = bpy.data.objects.new('uw', me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active = o; o.select_set(True)
    ev = np.empty(len(me.edges)*2, np.int32); me.edges.foreach_get('vertices', ev); ev = np.sort(ev.reshape(-1, 2), 1).astype(np.int64); n = len(V); key = ev[:, 0]*n+ev[:, 1]; k = lab[P[:, 0]] != lab[P[:, 1]]; cut = E[k][:, 0]*n+E[k][:, 1]; me.edges.foreach_set('use_seam', np.isin(key, cut)); me.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.unwrap(method='ANGLE_BASED', fill_holes=True, correct_aspect=False, margin=.001); bpy.ops.object.mode_set(mode='OBJECT')
    def get():
        u = np.empty(len(me.loops)*2, np.float32); me.uv_layers.active.data.foreach_get('uv', u); return u.reshape(-1, 2)
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi); F2 = vi.reshape(-1, 3).astype(np.int64)
    u = get().astype(float).reshape(-1, 3, 2); T = V[F2]; a3 = np.linalg.norm(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]), axis=1)/2; e1 = u[:, 1]-u[:, 0]; e2 = u[:, 2]-u[:, 0]; a2 = np.abs(e1[:, 0]*e2[:, 1]-e1[:, 1]*e2[:, 0])/2; fac = np.ones(len(F2)) if area is None else area      # same scale for all charts (median over the chart), times the wish of the caller
    m = lab.max()+1; s3 = np.bincount(lab, a3*fac**2, m); s2 = np.bincount(lab, a2, m); k = np.sqrt(s3/np.maximum(s2, 1e-20)); c = np.stack([np.bincount(lab, u[:, :, i].mean(1), m)/np.bincount(lab, minlength=m) for i in (0, 1)], 1); u = (u-c[lab][:, None])*k[lab][:, None, None]
    u /= np.abs(u).max()*2; me.uv_layers.active.data.foreach_set('uv', (u+.5).reshape(-1).astype(np.float32)); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=margin, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT'); U = get().reshape(-1, 3, 2).astype(np.float64); bpy.data.objects.remove(o, do_unlink=True); return F2, U
@njit(cache=True)
def _count(U, n, C):
    for t in range(len(U)):
        a = U[t, 0]*n-.5; b = U[t, 1]*n-.5; c = U[t, 2]*n-.5; den = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(den) < 1e-12: continue
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(n-1, int(max(a[1], b[1], c[1]))+1)+1):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(n-1, int(max(a[0], b[0], c[0]))+1)+1):
                v = ((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/den; w = ((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/den
                if v > 1e-4 and w > 1e-4 and v+w < 1-1e-4: C[y, x] += 1
def report(V, F, U, lab, log=print):
    C = np.zeros((1024, 1024), np.int32); _count(U, 1024, C); T = V[F]; a3 = np.linalg.norm(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]), axis=1)/2; e1 = U[:, 1]-U[:, 0]; e2 = U[:, 2]-U[:, 0]; a2 = np.abs(e1[:, 0]*e2[:, 1]-e1[:, 1]*e2[:, 0])/2; r = np.sqrt(a3/np.maximum(a2, 1e-14))/2048*1000; q = np.array([.05, .5, .95]); o = np.argsort(r); c = np.cumsum(a3[o]); c /= c[-1]
    log('charts %d, filled %.0f %%, double texels %.2f %%, texel size 5/50/95 %% of the area: %s mm' % (lab.max()+1, 100*(C > 0).mean(), 100*(C > 1).sum()/max((C > 0).sum(), 1), r[o][np.searchsorted(c, q)].round(1))); return C
