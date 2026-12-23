"""Common last step of the sculpted statues venus and bather2: fine field -> light mesh (more triangles where they are seen, none where nobody can look),
few large texture charts (charts.py), normal and soft AO map, occlusion in the vertex colours, kit.Part. Rock parts get plain `marble` with box UVs in metres and no map."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import os, sys, time, pickle, shutil, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); OUT = ROOT+'/site/assets/statues/'; TMP = '/tmp/venus/'; os.makedirs(TMP, exist_ok=True)
from vol import *
def sst(x, a, b): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
class Lens:
    """smooth magnification around some centres: (centre, inner radius, outer radius, factor-1). Used before the decimation and undone afterwards: more triangles there"""
    def __init__(s, C):
        out = []
        for c, a, b, k in C:                                   # later centres are moved along with the earlier lenses
            p = np.asarray(c, float)[None]
            for q in out: p = s.one(p, *q)
            out.append((p[0], a, b, k))
        s.C = out
    def tab(s, a, b, k): r = np.linspace(0, 8, 4000); return r, np.cumsum(np.concatenate([[0], (1+k*(1-sst(r[1:], a, b)))*np.diff(r)]))
    def one(s, V, c, a, b, k, inv=False): r, g = s.tab(a, b, k); d = V-c; q = np.linalg.norm(d, axis=1); return c+d*((np.interp(q, g, r) if inv else np.interp(q, r, g))/np.maximum(q, 1e-9))[:, None]
    def fwd(s, V):
        for q in s.C: V = s.one(V, *q)
        return V
    def inv(s, V):
        for q in s.C[::-1]: V = s.one(V, *q, inv=True)
        return V
    def factor(s, P):
        f = np.ones(len(P))
        for c, a, b, k in s.C: f = f*(1+k*(1-sst(np.linalg.norm(P-c, axis=1), a, b)))
        return f
def faces_open(V, F, thr=.012, nr=48, occ=None):
    """True where a face can be seen; judged with its neighbours so that the borders are calm"""
    import charts; from scipy.sparse import coo_matrix
    o = charts.openness(V, F, nr, occ); P, _ = charts.adjacency(F); n = len(F); A = coo_matrix((np.ones(2*len(P)), (np.r_[P[:, 0], P[:, 1]], np.r_[P[:, 1], P[:, 0]])), (n, n)).tocsr(); k = np.asarray(A.sum(1)).ravel()
    for _ in range(3): o = .5*o+.5*(A@o)/np.maximum(k, 1)
    return o >= thr
def pieces(V, F, area=.0025, nmin=14):
    """drops small loose pieces"""
    import charts; from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    P, _ = charts.adjacency(F); _, c = connected_components(coo_matrix((np.ones(len(P)), (P[:, 0], P[:, 1])), (len(F),)*2), directed=False); T = V[F]; a = np.linalg.norm(np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]), axis=1)/2; k = (np.bincount(c, a) > area) & (np.bincount(c) >= nmin); return charts.compact(V, F[k[c]])
def light(V, F, tris, lens, occ, mid, log=print, t0=0):
    """hidden faces out, then decimation under the lens. occ: everything that hides, mid: middle-fine version of V,F"""
    import props, charts; from scipy.spatial import cKDTree
    MV, MF = mid; ok = faces_open(MV, MF, occ=occ); d, i = cKDTree(MV[MF].mean(1)).query(V[F].mean(1), k=4, workers=2); see = ok[i].any(1); y0 = occ[0][:, 1].min(); see &= ~(V[F][:, :, 1] < y0+.004).all(1); log('unseen: %.0f %% of the fine faces, %.0f s' % (100*(1-see.mean()), time.time()-t0), flush=True)
    V2, F2 = pieces(*charts.compact(V, F[see])); L = Lens(lens); LV, LF, _ = props.decimate(L.fwd(V2), F2, tris); LV = L.inv(LV); LV, LF = charts.compact(LV, LF); return pieces(LV, LF)
def finish(name, mat, f, lo, hi, h, tris, lens, texlens=(), maps=None, rock=None, hard=None, rockmat='marble', px=2048, kmax=230, limit=78., log=print, high=None, size=(1.15e6, .34e6), clouds=()):
    """-> kit.Part; writes site/assets/statues/<maps>_normal.jpg, _ao.jpg and v3/parts/<name>.pkl. rock: (field, lo, hi, h, triangles) of the parts without own map"""
    import view, bake, props, charts; from PIL import Image; from scipy.ndimage import distance_transform_edt, gaussian_filter; t0 = time.time()
    from venus import soft
    if high is None: V, F, g = soft(polygonise(f, lo, hi, h, chunk=400_000)); V, F = biggest(V, F, minfrac=.004); log('fine mesh %d, %.0f s' % (len(F), time.time()-t0), flush=True)
    else: V, F, g = high
    view.scene(); mid = props.decimate(V, F, 90000)[:2]; occ = mid
    if rock: RV, RF, rg = soft(polygonise(rock[0], rock[1], rock[2], rock[3], chunk=400_000), .6); RV, RF = biggest(RV, RF, minfrac=.004); rmid = props.decimate(RV, RF, 45000)[:2]; occ = (np.concatenate([mid[0], rmid[0]]), np.concatenate([mid[1], rmid[1]+len(mid[0])])); log('rock %d, %.0f s' % (len(RF), time.time()-t0), flush=True)
    if hard: occ = (np.concatenate([occ[0], hard[0]]), np.concatenate([occ[1], hard[1]+len(occ[0])]))
    AV, AF = occ; LV, LF = light(V, F, tris, lens, occ, mid, log, t0); log('light mesh %d, %.0f s' % (len(LF), time.time()-t0), flush=True)
    sys.path.insert(0, HERE+'/v3'); import kit; part = kit.Part(name)
    def prim(V_, N_, C_, F_, U_, mat_):
        q = np.concatenate([F_.reshape(-1, 1), np.round(U_.reshape(-1, 2)*2e4)], 1).astype(np.int64); _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); v = F_.reshape(-1)[first]
        part.prims[mat_] = dict(P=V_[v].astype('f4'), N=N_[v].astype('f4'), U=U_.reshape(-1, 2)[first].astype('f4'), C=C_[v].astype('f4'), I=inv.ravel().astype('u4'))
    def shade(V_, N_): return np.clip(ao(V_+N_*.004, N_, AV, AF, 96, .60, True)*1.08, .05, 1)[:, None]*np.ones(3)                    # occlusion at full strength in the vertex colours
    if rock:
        QV, QF = light(RV, RF, rock[4], (), occ, rmid, log, t0); QN = vnormals(QV, QF); QC = shade(QV, QN)
        if hard:                                             # hard-edged block: own normals per corner
            HV, HF = hard; hn = kit.corner_normals(HV, HF, 32).reshape(-1, 3); hv = HV[HF].reshape(-1, 3); q = np.round(np.concatenate([hv*1e4, hn*50], 1)).astype(np.int64); _, fi, iv = np.unique(q, axis=0, return_index=True, return_inverse=True); hv, hn, hf = hv[fi], hn[fi], iv.ravel().reshape(-1, 3); QF = np.concatenate([QF, hf+len(QV)]); QV = np.concatenate([QV, hv]); QN = np.concatenate([QN, hn]); QC = np.concatenate([QC, shade(hv, hn)])
        prim(QV, QN, QC, QF, kit.boxuv(QV, QF), rockmat); log('rock light %d, %.0f s' % (len(QF), time.time()-t0), flush=True)
    N = vnormals(LV, LF); C = shade(LV, N); BV, BF = LV, LF
    lab, P, E = charts.segment(BV, BF, limit, kmax); F2, U = charts.unwrap(BV, BF, lab, P, E, area=Lens(texlens).factor(BV[BF].mean(1)) if len(texlens) else None); charts.report(BV, F2, U, lab, log); log('charts %.0f s' % (time.time()-t0), flush=True)
    im, A = bake.bake(BV, F2, U, g, list(clouds), px, 1., (AV, AF), nr=40, maxd=.14)                                         # short range: only the valleys of the folds, the rest is in the vertex colours
    bad = A < .07
    if bad.any(): _, (iy, jx) = distance_transform_edt(bad, return_indices=True); A = A[iy, jx]
    A = .36+.64*np.clip(gaussian_filter(A, 1.1)*1.05, 0, 1); log('baked %.0f s' % (time.time()-t0), flush=True)
    for q in range(90, 62, -3):
        Image.fromarray(np.clip((im[::-1]+1)*127.5+.5, 0, 255).astype(np.uint8)).save(TMP+maps+'_normal.jpg', quality=q, subsampling=0, optimize=True)
        if os.path.getsize(TMP+maps+'_normal.jpg') < size[0]: break
    for q in range(90, 60, -4):
        Image.fromarray(np.clip(A[::-1]*255, 0, 255).astype(np.uint8)).save(TMP+maps+'_ao.jpg', quality=q, optimize=True)
        if os.path.getsize(TMP+maps+'_ao.jpg') < size[1]: break
    for s in ('normal', 'ao'): shutil.copy(TMP+'%s_%s.jpg' % (maps, s), OUT+'.%s_%s.jpg.tmp' % (maps, s)); os.replace(OUT+'.%s_%s.jpg.tmp' % (maps, s), OUT+'%s_%s.jpg' % (maps, s))
    prim(BV, N, C, F2, U, mat); part.tris = sum(len(d['I'])//3 for d in part.prims.values()); part.lo = np.min([d['P'].min(0) for d in part.prims.values()], 0); part.hi = np.max([d['P'].max(0) for d in part.prims.values()], 0); p = HERE+'/v3/parts/%s.pkl' % name; pickle.dump(part, open(p+'.tmp', 'wb')); os.replace(p+'.tmp', p)
    log('%s: %d triangles %s, %s %s, maps %d + %d kB, %.0f s' % (name, part.tris, {m: (len(d['I'])//3, len(d['P'])) for m, d in part.prims.items()}, part.lo.round(3), part.hi.round(3), os.path.getsize(OUT+maps+'_normal.jpg')//1000, os.path.getsize(OUT+maps+'_ao.jpg')//1000, time.time()-t0), flush=True); return part
