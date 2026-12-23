"""One surface where two lay in one plane.

The page shifts the picture by a part of a pixel in every frame. Two faces that lie in one plane (or a millimetre apart) then take turns pixel by pixel: the visitor saw the base
of the deck terrace flicker between grey blocks and pale stone. Here the face that is hidden, or the one that is not needed, is cut away exactly where the other covers it.
Nothing is pushed back by a hair: the depth buffer has 24 bits (1.2 mm at 40 m), and the packs round every corner to a grid (building 2.2 mm, props 0.1 to 1.8 mm).

  building(prims)   the building, called by after.py as its last step        part(p)   one prop, called by build/props/v3/build.py for every prop
build/arch/coplanar.py lists what is left, build/arch/holes.py looks for holes from where the visitor's eye can be.

Who gives way, for two faces that look the same way, overlap, and lie closer than GAP:
  a real distance (above 0.3 mm)   the one behind: it is hidden anyway. In the building only where the pack's rounding could close the distance (below 0.75 steps of both
                                   grids + 0.5 mm): the cascade (grid 0.4 mm) keeps its 2 mm, and from far one could look under an open edge to where the face was cut
  one plane, the same part         the larger face (a doubled face: one of the two)
  one plane, the same material     the larger face
  one plane, two materials         the material further down in KEEP
  a fine ornament | the wall       the wall must stay whole (the fine parts come after the start, and phones leave them out from 24 m on). Of the same material, in one
                                   plane or up to 2.5 mm in front (the light map of the wall behind is right up to 3 mm: the bake starts its rays there): the ornament's face
                                   goes. Of another material, or further in front: if less than half of the face lies on the wall, that margin goes; else the face comes
                                   forward to LIFT, with every corner that shares its place, but only where no slit opens beside it (firm); else it stays as it is
What is left of a face reaches a little under the face that stays (half a step of the pack's grid, and 8 times the distance, so that one cannot look under the edge from
the side). A new corner on an old edge stays exactly on it when the edge runs along an axis (the pack then rounds it onto the same line as the neighbour's edge); on a slanted
edge it is moved out across the edge by more than the rounding can take back. New corners take normal and both texture coordinates from the face they lie in: the light map
stays valid. At the end every place that lost its face is tested: is there a face left, within 4.5 mm, that looks the same way? If not, the face comes back whole."""
import math, os, numpy as np
from numba import njit
import coplanar as C
GAP = .0035
SAME = os.environ.get('SAME', '1') == '1'       # the building: also two faces of ONE material (they differ in baked light and in the run of the texture). SAME=0 leaves those as they are
LEAVE = ('flood_lens', 'flood_body', 'glass_lamp')      # never cut: the page draws the glow of a lamp from the faces of its lens (cut lenses of the two floodlights of a wing glowed as one blob)
FORWARD = False      # ornaments on a wall of another material stay where they are for now: moved forward, the door sills of the Czigler wing (sheets 1 mm over the plinth) let
                     # an eye look under them into the house at their ends. They are listed by coplanar.py (0.5 m2 in all)
LIFT = .008          # 8 mm less 2.2 mm that the pack may take: 5.8 mm, four steps of the depth buffer at 44 m, one step at 88 m
KEEP = ['sign', 'flood_lens', 'iron_black', 'iron_green', 'brass', 'roof_zinc', 'roof_green', 'copper_dark', 'glass_window', 'wood_door', 'wood_white', 'stone_grey', 'stone_light', 'granite',
        'plaster_cream', 'plaster_yellow', 'tile_dark', 'tile_cream', 'tile_blue', 'cobble']      # who stays when two materials share a plane: the first of the two in this list

def pairs(T, gap=GAP):
    """-> i, j (i < j), common area, height of j over i along i's normal, normals, areas"""
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); a = np.linalg.norm(n, axis=1); N = np.where(a[:, None] > 1e-14, n/np.maximum(a, 1e-30)[:, None], 0.); b = C.bvh(T.mean(1), T.min(1), T.max(1)); cap = 2000000
    while True:
        R, full = C.search(T, N, *b, gap, math.cos(math.radians(3)), 2e-5, cap)
        if not full: break
        cap *= 3
    return R[:, 0].astype(int), R[:, 1].astype(int), R[:, 2], R[:, 3], N, a/2

def remove(A, I, plan, eps, probe=None, gap=GAP, band=None, taken=None, grow=0.):
    """A: {name: array per corner}, 'P' the places, 'N' the normals. I: faces (m, 3). plan: {face: ([faces that cover it, (3, 3) each], how far the rest reaches under them)},
    or {level face: the region in plan (x, z) that it may keep}. -> A, I with the rest gone; faces touched; faces added; area taken away.
    probe: a list that gets (face, places inside what was taken away, normal) for the test at the end. band: (lowest, highest) height of a covering face over the
    face it covers that counts, instead of the gap on both sides. taken: {name: []} gets the corners of what was taken away, face by face, with all their values.
    grow: what covers is widened by this much in its plane (a gap between two covering faces closes)"""
    import shapely, shapely.geometry as sg
    from shapely.ops import unary_union
    from shapely.affinity import affine_transform
    P = A['P'].astype('f8'); gone = []; new = {k: [] for k in A}; NI = []; base = len(P); area = 0.; pa = np.zeros((24, 2)); pb = np.zeros((24, 2))
    for t in plan:
        k = I[t]; p0 = P[k[0]]; e1 = P[k[1]]-p0; l = np.linalg.norm(e1); n = np.cross(e1, P[k[2]]-p0); a2 = np.linalg.norm(n)
        if l < 1e-9 or a2 < 1e-14: continue
        n /= a2; u = e1/l; v = np.cross(n, u); x2, y2 = (P[k[2]]-p0)@u, (P[k[2]]-p0)@v; tri = sg.Polygon([(0, 0), (l, 0), (x2, y2)])
        if isinstance(plan[t], (tuple, list)):
            cov, under = plan[t][:2]; wide = plan[t][2] if len(plan[t]) > 2 else [False]*len(cov); near = []; thin = .45*under
            for q, two in zip(cov, wide):                      # of a face that covers it: the part that lies within the gap (two planes may cross at up to 3 degrees)
                d = q-p0; x, y, hq = d@u, d@v, d@n; pa[:3, 0] = x; pa[:3, 1] = y; m = 3; lim = 3e-4 if np.ptp(hq) > 6e-4 and not two else gap     # two planes of one material that cross: only where they truly meet. Under
                lo, hi = band or (-lim, lim)                                                                                          # the open edge of the upper one an eye looks into the wedge
                if hq.max() > hi or hq.min() < lo:
                    try: ga, gb, gc = np.linalg.solve(np.stack([x, y, np.ones(3)], 1), hq)
                    except np.linalg.LinAlgError: continue
                    m = C.clip(pa, 3, -ga, -gb, hi-gc, pb); m = C.clip(pb, m, ga, gb, gc-lo, pa) if m >= 3 else 0
                if m >= 3 and sg.Polygon(pa[:m]).area > 1e-8: near.append(sg.Polygon(pa[:m]).buffer(1e-4))
            full = unary_union(near) if near else None; cover = full.buffer(-(1e-4+under)) if near else None
            if grow and cover is not None: cover = cover.buffer(grow, join_style=2); full = cover
            if cover is None or cover.is_empty: continue
            rest = tri.difference(cover)
        else: rest = tri.intersection(affine_transform(plan[t], [u[0], u[2], v[0], v[2], -(u[0]*p0[0]+u[2]*p0[2]), -(v[0]*p0[0]+v[2]*p0[2])])); thin = 4e-4; full = None
        a0 = tri.area-rest.area
        if a0 < 2e-5: continue
        area += a0; gone.append(t); push = []; out = np.zeros((3, 3))
        if taken is not None:
            for g in getattr(tri.difference(rest), 'geoms', [tri.difference(rest)]):
                if g.geom_type != 'Polygon' or g.area < 2e-6: continue
                for d in shapely.constrained_delaunay_triangles(g).geoms:
                    c = np.array(d.exterior.coords)[:3]
                    if (c[1, 0]-c[0, 0])*(c[2, 1]-c[0, 1])-(c[2, 0]-c[0, 0])*(c[1, 1]-c[0, 1]) < 0: c = c[::-1]
                    w2 = c[:, 1]/y2; w1 = (c[:, 0]-x2*w2)/l; w = np.stack([1-w1-w2, w1, w2], 1)
                    for name in A: taken[name] += [w[q]@A[name][k].astype('f8') for q in range(3)]
        for j in range(3):          # the edge opposite each corner: along an axis, a new corner stays on it; else it moves out, square to the edge, by eps for every axis that this way has a part in
            a, b = P[k[(j+1) % 3]], P[k[(j+2) % 3]]; e = b-a; d = a-P[k[j]]; d = d-(d@e)/max(e@e, 1e-30)*e; h = np.linalg.norm(d); out[j] = d/h; push.append(0. if (np.abs(e) > 1e-9).sum() <= 1 else eps*np.abs(d/h).sum())
        if probe is not None:
            pts = []
            for g in getattr(tri.difference(rest), 'geoms', [tri.difference(rest)]):
                if g.geom_type != 'Polygon' or g.area < 2e-5: continue
                D = [d for d in shapely.constrained_delaunay_triangles(g).geoms if d.area > 1e-6]; D.sort(key=lambda d: -d.area)
                for d in D[:24]: c = np.array(d.exterior.coords)[:3]; m = c.mean(0); pts += [m] + ([m+.6*(q-m) for q in c] if d.area > 4e-4 else [])
            if pts: pts = np.array(pts); probe.append((t, p0+pts[:, :1]*u+pts[:, 1:]*v, n))
        for g in (rest.geoms if hasattr(rest, 'geoms') else [rest]):
            if g.geom_type != 'Polygon' or g.area < 2e-6 or (g.buffer(-thin).is_empty and (full is None or g.difference(full).area < 1e-7)): continue       # dust, and strips that lie wholly under the faces that stay
            along = {}                # a new corner on a slanted old edge goes on ALONG the cut line, out across the edge: so the rest stays under the face in front (moved square
            if any(push):             # to the edge it left the cut line: a slit beside the face in front; a wider rest instead showed as a pale line on the grey base)
                for ring in [g.exterior]+list(g.interiors):
                    R = np.array(ring.coords)[:-1]; r2 = R[:, 1]/y2; r1 = (R[:, 0]-x2*r2)/l; rw = np.stack([1-r1-r2, r1, r2], 1); on = np.abs(rw) < 1e-6
                    for i in range(len(R)):
                        if on[i].sum() != 1 or not push[int(np.argmax(on[i]))]: continue
                        j = int(np.argmax(on[i])); o2 = np.array([out[j]@u, out[j]@v]); nb = [q for q in ((i-1) % len(R), (i+1) % len(R)) if not on[q, j]]
                        if len(nb) != 1: continue
                        b2 = R[i]-R[nb[0]]; b2 /= max(np.linalg.norm(b2), 1e-30); cs = b2@o2
                        if cs > .25: along[(round(R[i, 0], 8), round(R[i, 1], 8))] = (b2[0]*u+b2[1]*v)*min(push[j]/cs, 4*push[j])
            for d in shapely.constrained_delaunay_triangles(g).geoms:
                c = np.array(d.exterior.coords)[:3]
                if (c[1, 0]-c[0, 0])*(c[2, 1]-c[0, 1])-(c[2, 0]-c[0, 0])*(c[1, 1]-c[0, 1]) < 0: c = c[::-1]
                w2 = c[:, 1]/y2; w1 = (c[:, 0]-x2*w2)/l; w = np.stack([1-w1-w2, w1, w2], 1); move = np.zeros((3, 3))
                for q in range(3):
                    z = np.abs(w[q]) < 1e-6
                    if z.sum() == 2: w[q] = (w[q] > .5).astype(float)                                      # an old corner, exactly
                    elif z.sum() == 1: j = int(np.argmax(z)); w[q, j] = 0.; w[q] /= w[q].sum(); move[q] = along.get((round(c[q, 0], 8), round(c[q, 1], 8)), 0.)       # on an old edge, exactly
                NI.append([base+len(new['P'])+q for q in range(3)])
                for q in range(3):
                    for name in A: new[name].append(w[q]@A[name][k].astype('f8')+(move[q] if name == 'P' else 0.))      # normal and texture coordinates: those of the place on the edge
    if not gone: return A, I, 0, 0, 0.
    A = dict(A); I = np.delete(I, gone, 0)
    if NI:
        for name in A:
            x = np.array(new[name])
            if name == 'N': x = x/np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)
            A[name] = np.concatenate([A[name], x.astype(A[name].dtype)])
        I = np.concatenate([I, np.array(NI, I.dtype)])
    return A, I, len(gone), len(NI), area

def decide(T, own, fine, mat, grid, node, gap=GAP, rank=KEEP, same=True, safe=False, narrow=False):
    """-> who is cut: {part: {face of that part: [[covers], under]}}; ornaments on a wall of another material that should come forward, and those that only touch such a
    wall with a margin: {part: {face: {push, cov, under}}} each; what was found: {(rule, loser, keeper): area}"""
    i, j, ar, h, N, area = pairs(T, gap); first = np.searchsorted(own, np.arange(own.max()+2)); R = {m: k for k, m in enumerate(rank)}; plan = {}; lifts = {}; margins = {}; said = {}; pend = {}
    under = lambda kl, kk, x: 0. if mat[kl] != mat[kk] and node[kl] == node[kk] and abs(x) < 5e-5 else max(      # two materials in ONE plane of one object: the rest ends exactly at the edge of the face that stays (both corners round alike). A rest of 1 mm under it shows in the page as a thin pale line
        grid[kl]*.5 if node[kl] == node[kk] else grid[kl]*.75+grid[kk]*.75, (2 if narrow and mat[kl] != mat[kk] else 8)*abs(x), 2e-4)      # narrow (the building): under two materials a narrow rest (it would flicker); the test from the eye places watches the edges
    for q in range(len(i)):
        a, b = int(i[q]), int(j[q]); ka, kb = own[a], own[b]; larger = a if area[a] > area[b]*(1+1e-9) else b; lift = None
        if mat[ka] in LEAVE or mat[kb] in LEAVE: continue
        if not same and mat[ka] == mat[kb]: said[('same material, left', ka, kb)] = said.get(('same material, left', ka, kb), 0.)+ar[q]; continue
        if safe and abs(h[q]) > .75*(grid[ka]+grid[kb])+5e-4: said[('a real distance that the pack keeps, left', ka, kb)] = said.get(('a real distance that the pack keeps, left', ka, kb), 0.)+ar[q]; continue
        if abs(h[q]) > 3e-4:
            behind, front = (a, b) if h[q] > 0 else (b, a)
            if fine[own[front]] and not fine[own[behind]]:
                if mat[ka] == mat[kb] and abs(h[q]) < .0025: lose, rule = front, 'ornament'
                else: lift = front
            else: lose, rule = behind, 'behind'
        elif ka == kb: lose, rule = larger, 'double'
        elif fine[ka] != fine[kb]:
            if mat[ka] == mat[kb]: lose, rule = (a if fine[ka] else b), 'ornament'
            else: lift = a if fine[ka] else b
        elif mat[ka] == mat[kb]: lose, rule = larger, 'larger'
        else: lose, rule = (a if R.get(mat[ka], 99) > R.get(mat[kb], 99) else b), 'rank'
        if lift is not None: pend.setdefault(lift, []).append((q, b if lift == a else a)); continue
        keep = b if lose == a else a; kl, kk = own[lose], own[keep]
        e = plan.setdefault(kl, {}).setdefault(lose-first[kl], [[], 0., []]); e[0].append(T[keep]); e[1] = max(e[1], under(kl, kk, h[q])); e[2].append(mat[kl] != mat[kk]); said[(rule, kl, kk)] = said.get((rule, kl, kk), 0.)+ar[q]
    for f, P in pend.items():           # an ornament on a wall of another material: if less than half of it lies on the wall, and close, it is a margin (cut there); else the face comes forward
        kl = own[f]; hf = [h[q] if f == int(j[q]) else -h[q] for q, _ in P]; small = sum(ar[q] for q, _ in P) < .5*area[f] and max(abs(x) for x in hf) < .0025
        (margins if small else lifts).setdefault(kl, {})[f-first[kl]] = dict(push=max(LIFT-x for x in hf), cov=[T[k] for _, k in P], under=max(under(kl, own[k], x) for (_, k), x in zip(P, hf)))
        for q, k in P: key = ('margin' if small else 'forward', kl, own[k]); said[key] = said.get(key, 0.)+ar[q]
    return plan, lifts, margins, said

def firm(prims, lifts, margins, T, own, fine, gap=GAP):
    """A face may come forward only if no view into a hollow opens beside it: every edge of it is shared with another face of its object (that one stretches), or the
    wall lies under the face up to 12 mm from the edge, or goes on beyond the edge. Faces that share a corner go together or not at all (the margins among them too).
    -> {part: {face: push}} of those that go; how many stay"""
    first = np.searchsorted(own, np.arange(own.max()+2)); code = lambda k: (k[..., 0]*73856093) ^ (k[..., 1]*19349663) ^ (k[..., 2]*83492791); E = {}; F = []
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30); wall = np.nonzero(~np.array(fine)[own])[0]; Tw = T[wall]; b = C.bvh(Tw.mean(1), Tw.min(1), Tw.max(1))
    for node in {prims[k].node for k in list(lifts)+list(margins)}:
        c = np.concatenate([code(np.round(p.P[p.I].astype('f8')/2e-5).astype(np.int64)) for p in prims if p.node == node]); e = np.sort(np.stack([c, np.roll(c, -1, 1)], 2), axis=2); E[node] = dict(zip(*np.unique(e[..., 0]*1000003+e[..., 1], return_counts=True)))
    for kind, D in (('lift', lifts), ('margin', margins)):
        for k, d in D.items():
            p = prims[k]; cnt = E[p.node]
            for t, info in d.items():
                tri = T[first[k]+t]; c = code(np.round(tri/2e-5).astype(np.int64)); m = n[first[k]+t]; ok = True
                for i in range(3):
                    j = (i+1) % 3; lo, hi = sorted((int(c[i]), int(c[j])))
                    if cnt.get(np.int64(lo)*1000003+np.int64(hi), 0) >= 2 or np.linalg.norm(tri[j]-tri[i]) < .06: continue        # (an edge shorter than 6 cm: a slit of 8 mm by 6 cm at most, at the end of a sill)
                    mid = (tri[i]+tri[j])/2; o = np.cross(tri[j]-tri[i], m); o /= max(np.linalg.norm(o), 1e-30); o = o if o@(mid-tri[(i+2) % 3]) > 0 else -o
                    if not _covered(Tw, n[wall], *b, np.stack([mid+o*.002, mid-o*.012]), np.stack([m, m]), gap+.001).any(): ok = False; break      # the wall lies under the face right up to this edge, or goes on beyond it
                F.append((k, t, info['push'], kind, ok, [(p.node, int(x)) for x in c]))
    up = list(range(len(F))); at = {}
    def find(x):
        while up[x] != x: up[x] = up[up[x]]; x = up[x]
        return x
    for q, f in enumerate(F):
        for c in f[5]: up[find(q)] = find(at.setdefault(c, q))
    G = {}
    for q in range(len(F)): G.setdefault(find(q), []).append(q)
    out = {}; stay = 0
    for g in G.values():
        go = any(F[q][3] == 'lift' for q in g) and all(F[q][4] for q in g)
        for q in g:
            if go: out.setdefault(F[q][0], {})[F[q][1]] = F[q][2]
            elif F[q][3] == 'lift': stay += 1
    return out, stay

def forward(prims, lifts):
    """the faces named in lifts move forward along their normal, and with them every corner of the same object that shares a place with one of theirs. -> corners moved"""
    D = {}; moved = 0
    for k, d in lifts.items():
        p = prims[k]; T = p.P[p.I].astype('f8')
        for t, dist in d.items():
            n = np.cross(T[t, 1]-T[t, 0], T[t, 2]-T[t, 0]); n /= max(np.linalg.norm(n), 1e-30); nk = tuple(np.round(n, 2))
            for c in T[t]: e = D.setdefault(p.node, {}).setdefault(tuple(int(x) for x in np.round(c/2e-5)), {}); e[nk] = max(e.get(nk, (0., n)), (dist, n), key=lambda x: x[0])
    for p in prims:
        d = D.get(p.node)
        if not d: continue
        K = np.round(p.P.astype('f8')/2e-5).astype(np.int64); code = lambda k: (k[:, 0]*73856093) ^ (k[:, 1]*19349663) ^ (k[:, 2]*83492791); P = p.P.copy()
        for v in np.nonzero(np.isin(code(K), code(np.array(list(d), np.int64))))[0]:
            e = d.get(tuple(int(x) for x in K[v]))
            if e: P[v] += sum(dist*n for dist, n in e.values()).astype(P.dtype); moved += 1
        p.P = P
    return moved

@njit(cache=True)
def _covered(T, N, idx, L, H, A, B, leaf, P, M, tol):
    out = np.zeros(len(P), np.bool_); st = np.empty(512, np.int64)
    for i in range(len(P)):
        p = P[i]; m = M[i]; sp = 1; st[0] = 0; found = False
        while sp > 0 and not found:
            sp -= 1; nd = st[sp]
            if L[nd, 0] > p[0]+tol or H[nd, 0] < p[0]-tol or L[nd, 1] > p[1]+tol or H[nd, 1] < p[1]-tol or L[nd, 2] > p[2]+tol or H[nd, 2] < p[2]-tol: continue
            if leaf[nd] == 0: st[sp] = A[nd]; st[sp+1] = B[nd]; sp += 2; continue
            for w in range(A[nd], B[nd]):
                j = idx[w]; n = N[j]
                if n[0]*m[0]+n[1]*m[1]+n[2]*m[2] < .9: continue
                a = T[j, 0]; d = p-a; h = d[0]*n[0]+d[1]*n[1]+d[2]*n[2]
                if abs(h) > tol: continue
                v0 = T[j, 1]-a; v1 = T[j, 2]-a; v2 = d-h*n; d00 = v0[0]*v0[0]+v0[1]*v0[1]+v0[2]*v0[2]; d01 = v0[0]*v1[0]+v0[1]*v1[1]+v0[2]*v1[2]; d11 = v1[0]*v1[0]+v1[1]*v1[1]+v1[2]*v1[2]
                d20 = v2[0]*v0[0]+v2[1]*v0[1]+v2[2]*v0[2]; d21 = v2[0]*v1[0]+v2[1]*v1[1]+v2[2]*v1[2]; den = d00*d11-d01*d01
                if den <= 0.: continue
                bv = (d11*d20-d01*d21)/den; bw = (d00*d21-d01*d20)/den
                if bv >= -1e-6 and bw >= -1e-6 and bv+bw <= 1.000001: found = True; break
        out[i] = found
    return out

def proof(T, probes, gap=GAP):
    """T: the faces as they are now. probes: [(key, places, normal)]. -> the keys of faces that left a hole: at one of their places no face within gap + 1 mm looks the same way"""
    if not probes: return set(), 0
    n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-30); P = np.concatenate([p for _, p, _ in probes]); Nn = np.concatenate([np.repeat(m[None], len(p), 0) for _, p, m in probes])
    key = np.concatenate([np.full(len(p), q) for q, (_, p, _) in enumerate(probes)]); ok = _covered(T, n, *C.bvh(T.mean(1), T.min(1), T.max(1)), P, Nn, gap+.001); bad = np.zeros(len(probes), bool); np.logical_or.at(bad, key, ~ok)
    return {probes[q][0] for q in np.nonzero(bad)[0]}, int((~ok).sum())

def leaks(T0, T1, probes, E, cache):
    """Can an eye see past a face that stays, to where the hidden one was cut away (from the side, under an edge without a face of its own)? Rays go from the eyes E to
    the places that lost their face, before (T0) and after (T1). -> keys of the faces that an eye would miss: what is met now lies further away by more than 5 mm
    along the face's normal; how many rays"""
    if not probes: return set(), 0
    if 'rays' not in cache:
        P = np.concatenate([p for _, p, _ in probes]); Nn = np.concatenate([np.repeat(m[None], len(p), 0) for _, p, m in probes]); key = np.concatenate([np.full(len(p), q) for q, (_, p, _) in enumerate(probes)])
        o, d, l, k = C.rays_to(P, Nn, E, np.random.default_rng(7)); t0, _ = C.first_hits(T0, o, d, l+3.); cache.update(rays=(o, d, l), keys=[probes[q][0] for q in key[k]], t0=t0, tol=.005/np.maximum(np.abs((Nn[k]*d).sum(1)), .02)+.002)
    (o, d, l), keys, t0, tol = cache['rays'], cache['keys'], cache['t0'], cache['tol']; t1, _ = C.first_hits(T1, o, d, l+3.); cut = {k for k, _, _ in probes}
    bad = np.isfinite(t0) & (t0 > l-.006) & (t1 > t0+tol); return {keys[q] for q in np.nonzero(bad)[0] if keys[q] in cut}, int(bad.sum())

LAST = {}            # for a closer look after a run: what was planned, and which faces stayed whole
def building(prims, say=print, eyes=None):
    """prims: the primitives of after.Glb. Changes them in place; -> square metres taken away. eyes: where the visitor's eye can be (coplanar.eyes), for the test of leaks"""
    def faces(): return np.concatenate([p.P[p.I] for p in prims]).astype('f8')
    own = np.concatenate([np.full(len(p.I), k) for k, p in enumerate(prims)]); ext = {}; names = ['%s|%s' % (p.node, p.mat) for p in prims]
    for p in prims: e = ext.setdefault(p.node, [np.full(3, 1e9), np.full(3, -1e9)]); e[0] = np.minimum(e[0], p.P.min(0)); e[1] = np.maximum(e[1], p.P.max(0))
    grid = [float((ext[p.node][1]-ext[p.node][0]).max())/65535 for p in prims]            # the pack rounds every object to 16 bits of its own size
    about = ([p.node.endswith('_fine') for p in prims], [p.mat for p in prims], grid, [p.node for p in prims]); T = faces(); plan, lifts, margins, said = decide(T, own, *about, same=SAME, safe=True)
    if lifts and not FORWARD: say('  ornaments on a wall of another material, left as they are: ' + ', '.join('%s on %s %.2f m2' % (names[a], names[b], v) for (r, a, b), v in sorted(said.items(), key=lambda kv: -kv[1]) if r == 'forward')[:500])
    if lifts and FORWARD:
        with np.errstate(over='ignore'): go, stay = firm(prims, lifts, margins, T, own, about[0])
        m = forward(prims, go); say('  ornaments on a wall of another material: %d faces, %d corners moved out to %.0f mm; %d faces stay where they are, a slit would open beside them' % (sum(len(d) for d in go.values()), m, LIFT*1000, stay))
        if m: T = faces(); plan, lifts, margins, said = decide(T, own, *about, same=SAME, safe=True)
        if lifts: say('  still within the gap: ' + ', '.join('%s on %s %.2f m2' % (names[a], names[b], v) for (r, a, b), v in sorted(said.items(), key=lambda kv: -kv[1]) if r == 'forward')[:400])
    for k, d in margins.items():
        for t, m in d.items(): e = plan.setdefault(k, {}).setdefault(t, [[], 0., []]); e[0] += m['cov']; e[1] = max(e[1], m['under']); e[2] += [True]*len(m['cov'])
    old = {k: (prims[k].P, prims[k].N, prims[k].U, prims[k].L, prims[k].I) for k in plan}; back = set(); cache = {}
    for turn in range(6):
        probes = []; res = {}
        for k, d in plan.items():
            P, N, U, L, I = old[k]; pr = []; res[k] = remove(dict(P=P, N=N, U=U, L=L), I, {t: c for t, c in d.items() if (k, t) not in back}, 1.1*grid[k], pr); probes += [((k, t), pts, n) for t, pts, n in pr]
            A, I2 = res[k][:2]; p = prims[k]; p.P, p.N, p.U, p.L, p.I = A['P'], A['N'], A['U'], A['L'], I2
        bad, nb = proof(faces(), probes)
        if bad: back |= bad; say('  %d faces would have left a hole (%d places): they stay whole' % (len(bad), nb)); continue
        if eyes is not None:
            bad, nb = leaks(T, faces(), probes, eyes, cache)
            if bad: back |= bad; say('  %d faces: an eye could see past the face in front, to where they were cut (%d rays): they stay whole' % (len(bad), nb)); continue
        break
    else: say('  STILL HOLES: %d' % len(bad))
    LAST.update(back=back, plan=plan, old=old, T=T, own=own, names=names); total = 0.; out = {}
    for k, (A, I2, n, m, a) in res.items():
        p = prims[k]; p.cut = getattr(p, 'cut', 0)+n; total += a
        if a > .01: out[names[k]] = (n, m, a)
    for name, (n, m, a) in sorted(out.items(), key=lambda kv: -kv[1][2]): say('  %-40s %5d faces cut, %5d new ones, %7.2f m2 taken away' % (name, n, m, a))
    by = {}
    for (r, a, b), v in said.items(): by[r] = by.get(r, 0.)+v
    say('  by rule (m2 of pairs): ' + ', '.join('%s %.1f' % kv for kv in sorted(by.items(), key=lambda kv: -kv[1])) + '; tested at %d places' % sum(len(p) for _, p, _ in probes))
    return total

SKIP_PROPS = ('statue', 'venus', 'triton', 'oleander', 'conifer', 'xmas', 'tree_bare', 'pot_shrub', 'tub_shrub', 'towel', 'slippers', 'lounger_stack', 'robe')
SKIP_MATS = ('foliage', 'bark', 'fairy', 'cloth', 'hair', 'skin', 'glass_clear', 'marble', 'rope')
def part(p, say=None):
    """one prop (kit.Part): the hidden one of two faces within GAP goes; a sign stays, its board is cut under it. -> square metres taken away"""
    if p.name.startswith(SKIP_PROPS): return 0.
    ms = [m for m in p.prims if not m.startswith(SKIP_MATS) and len(p.prims[m]['I'])]
    if not ms: return 0.
    def faces(): return np.concatenate([p.prims[m]['P'][p.prims[m]['I'].reshape(-1, 3)] for m in ms]).astype('f8')
    T = faces(); own = np.concatenate([np.full(len(p.prims[m]['I'])//3, k) for k, m in enumerate(ms)]); q = max(float(np.ptp(T.reshape(-1, 3), axis=0).max())/16383, 1e-4)      # the pack: 14 bits of the prop's size
    plan, lifts, margins, said = decide(T, own, [False]*len(ms), ms, [q]*len(ms), [0]*len(ms), gap=.0032); total = 0.; old = {k: {x: p.prims[ms[k]][x] for x in ('P', 'N', 'U', 'C', 'I') if x in p.prims[ms[k]]} for k in plan}; back = set()
    for turn in range(3):
        probes = []; total = 0.; dn = 0
        for k, d in plan.items():
            g = p.prims[ms[k]]; o = old[k]; pr = []; A, I, n, m, a = remove({x: o[x] for x in o if x != 'I'}, o['I'].reshape(-1, 3), {t: c for t, c in d.items() if (k, t) not in back}, 1.1*q, pr, .0032); probes += [((k, t), pts, nn) for t, pts, nn in pr]
            g.update(A); g['I'] = I.reshape(-1).astype(o['I'].dtype); total += a; dn += m-n
        bad, nb = proof(faces(), probes, .0032)
        if not bad: break
        back |= bad
    if hasattr(p, 'tris'): p.tris += dn
    if say and total > 2e-4: say('  %-20s %s%s' % (p.name, ', '.join('%s under %s %.0f cm2' % (ms[a], ms[b], v*1e4) for (r, a, b), v in sorted(said.items(), key=lambda kv: -kv[1])[:4]), ' (%d faces stay whole: a hole otherwise)' % len(back) if back else ''))
    return total
