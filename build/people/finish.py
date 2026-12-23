"""Last steps for a figure: occlusion, translucency, normal and surface maps, decimation to two levels of detail."""
import numpy as np, cv2, view, meshio, hair, topo
from texel import *
from figure import EYE, HAIRTILE, MOUTH, TEETH
LOCKS = 10                                              # columns of the shared lock picture
CUT = -.45                                              # metres below the water line where bathers end


def occlusion(tr, P, N, k, rng, far=.45, off=.003):
    D = view.hemi(N, k, rng); O = np.repeat(P + N * off, k, 0); return 1 - tr.blocked(O, D.reshape(-1, 3), far).reshape(-1, k).mean(1)


def finish(g, tris=(8500, 1500), ribbons=True):
    """g: Figure after all building steps. Returns dict(img=(albedo+alpha, normal, orm), lod0=[parts], lod1=[parts])"""
    T, tm, cv, rng = g.T, g.cv.tm, g.cv, g.rng; Y, N = g.Y, g.N; low = CUT if g.kind == 'bath' else -9
    # --- occlusion on the fine mesh
    occ = [(Y, T.F)] + g.occl + [(p['P'], p['F']) for p in g.parts if p.get('eye')]; tr = view.Tracer([p for p, f in occ], [f for p, f in occ]); vis = np.zeros(len(Y), bool); vis[np.unique(T.F)] = True; vis &= Y[:, 1] > low - .05; i = np.nonzero(vis)[0]; ao = np.full(len(Y), .8); body = view.Tracer([Y], [T.F]); ao[i] = occlusion(tr, Y[i], N[i], 48, rng, off=.004)
    F = T.F; e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); from scipy.sparse import coo_matrix; A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(Y),) * 2).tocsr(); dg = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    for _ in range(2): ao = .5 * ao + .5 * (A @ ao) / dg
    # --- thickness: how far a ray gets inside before it leaves again
    th = np.full(len(Y), .1); K = 6; D = view.hemi(-N[i], K, rng); q = body.scene.run(np.repeat(Y[i] - N[i] * .0008, K, 0).astype(np.float32), D.reshape(-1, 3).astype(np.float32), query='DISTANCE'); q = np.where((q > 0) & (q < .2), q, .2).reshape(-1, K); th[i] = np.exp(-q / .0055).mean(1)
    for _ in range(2): th = .5 * th + .5 * (A @ th) / dg
    # --- maps (translucency 0.10 marks cloth)
    aoT = np.clip(tm.at(ao), 0, 1); thT = np.clip(tm.at(th) * 1.5, 0, 1); hairy = g.hairmask; ns = getattr(g, 'notskin', np.zeros(len(aoT))); aoT = aoT * (1 - ns) + ns; B = (.25 + .75 * thT) * (1 - np.clip(hairy * 1.15, 0, 1)) * (1 - ns) + .10 * ns; orm = tm.image(np.stack([aoT, g.sk['rough'], B], 1)); x, y, n = EYE; orm[y - 2:y + n + 2, x - 2:x + n + 2] = [1, .1, 0]; orm[y:y + n, x:x + n, 1] = g.eyer; x, y, w, h = HAIRTILE; orm[y - 2:y + h + 2, x - 2:x + w + 2] = [1, .34, 0]
    for x, y, w, h in (MOUTH, TEETH): orm[y - 3:y + h + 3, x - 3:x + w + 3] = [1, .22, 0]
    nrm = np.zeros((T.H, T.W, 3), np.float32); nrm[:] = (0, 0, 1); nrm[tm.ok] = tm.normal(g.himg, g.Y0); nrm = nrm[tm.near[0], tm.near[1]]
    if hasattr(g, 'hatbox'): x, y, w, h, r = g.hatbox; orm[y - 3:y + h + 3, x - 3:x + w + 3] = [1, r, .1]; nrm[y - 3:y + h + 3, x - 3:x + w + 3] = flat(g.himg, y - 3, y + h + 3, x - 3, x + w + 3, .57 / w); orm[y:y + 40, x + w + 12:x + w + 36] = [1, .9, .1]
    x, y, w, h = HAIRTILE; nrm[y - 2:y + h + 2, x - 2:x + w + 2] = flat(g.himg, y - 2, y + h + 2, x - 2, x + w + 2, .0009); 
    for x, y, w, h in ((EYE + (EYE[2],)), MOUTH, TEETH): nrm[y - 2:y + h + 2, x - 2:x + w + 2] = (0, 0, 1)
    for x, y, w, h, r, mpt in getattr(g, 'rects', ()): orm[y - 3:y + h + 3, x - 3:x + w + 3] = [1, r, .1]; nrm[y - 3:y + h + 3, x - 3:x + w + 3] = flat(g.himg, y - 3, y + h + 3, x - 3, x + w + 3, mpt)
    img = np.concatenate([g.img, np.ones(g.img.shape[:2] + (1,), np.float32)], 2)
    # --- turn weights for the slow head movement
    turn = ss(cv.Vt[:, 1] * 100, 141.5, 151.5) * g.isHead + ss(cv.Vt[:, 1] * 100, 141.5, 151.5) * ~g.isHead * (np.abs(cv.Vt[:, 0]) < .12); breathe = ss(cv.Vt[:, 1] * 100, 112, 124) * ss(cv.Vt[:, 1] * 100, 146, 134) * (np.abs(cv.Vt[:, 0]) < .2)
    uv2 = lambda P, w: np.stack([(P[:, 2] - g.neck[2]) * w, (P[:, 0] - g.neck[0]) * w], 1) * 2 + .5
    # --- skin: wedges, without what the swimwear covers
    Ys = Y - N * (.0024 * ss(g.sv, .0, .55))[:, None]; WF = T.WF[(Y[T.F][:, :, 1] > low).any(1) & ~(g.sv[T.F] > .5).all(1)]; WF, P, Nn, uv, tw, br = meshio.compact(WF, Ys[T.vi], N[T.vi], T.wuv, turn[T.vi], breathe[T.vi]); C = np.ones((len(P), 4)); C[:, 3] = br
    skin = dict(P=P, N=Nn, UV=uv, F=WF, C=C, tw=tw, mat='person_skin'); parts = [skin]
    if hasattr(g, 'suit_'):
        s = g.suit_; F = s['F'][(s['P'][s['F']][:, :, 1] > low).any(1)]
        if len(F): F, P, Nn, uv = meshio.compact(F, s['P'], s['N'], s['UV']); o = occlusion(tr, P, Nn, 40, rng, .35, .005); C = np.zeros((len(P), 4)); C[:, :3] = np.clip(.10 + .95 * o, 0, 1)[:, None]; parts.append(dict(P=P, N=Nn, UV=uv, F=F, C=C, tw=np.zeros(len(P)), mat='person_cloth', big=True))
    for p in g.parts:
        F = p['F'][(p['P'][p['F']][:, :, 1] > low).any(1)]
        if not len(F): continue
        F, P, Nn, uv, C = meshio.compact(F, p['P'], p['N'], p['UV'], p['C']); C = np.concatenate([C[:, :3], np.zeros((len(C), 1))], 1)
        if p.get('eye'): o = occlusion(tr, P, Nn, 40, rng, .06, .0012); C[:, :3] *= (np.clip(o * 1.12, .05, 1) ** 1.6)[:, None]
        elif p['mat'] != 'person_eye': o = occlusion(tr, P, Nn, 32, rng, .3, .004); C[:, :3] *= np.clip(.12 + .95 * o, 0, 1)[:, None]
        parts.append(dict(P=P, N=Nn, UV=uv, F=F, C=C, tw=np.full(len(P), p['hw']), mat=p['mat'], low=p.get('low', True), eye=p.get('eye'), cap=p.get('cap'), centre=p.get('centre')))
    # --- decimation with the face enlarged and everything under water shrunk
    fc = g.tohead_t(np.array([[0, 154.2, 11.]]), g.cv.Vt[T.F[T.fname == 'head']].mean(1) * 100, g.Y0[T.F[T.fname == 'head']].mean(1))[0]
    def warp(P):
        d = P - fc; r = np.linalg.norm(d, axis=1); a = np.linspace(0, 3, 3000); m = 1 + 2.4 * (1 - ss(a, .085, .20)); G = np.concatenate([[0], np.cumsum((m[1:] + m[:-1]) / 2 * np.diff(a))]); Q = fc + d * (np.interp(r, a, G) / np.maximum(r, 1e-9))[:, None]
        if g.kind == 'bath': w = 1 - .72 * ss(-P[:, 1], .02, .16); Q = Q * np.stack([w, np.ones_like(w), w], 1)
        return Q
    jobs, who = [], []
    for lod in (0, 1):
        for i, p in enumerate(parts):
            if lod and p.get('low') is False or not lod and p.get('low') == 'only': continue
            n = len(p['F']); tgt = {True: tris[0], False: tris[1]}[lod == 0] if i == 0 else (int(min(n, max(700, n * .22)) if lod == 0 else 280) if p.get('big') else n if lod == 0 and p.get('eye') else (44 if p.get('eye') else int(min(n, (p.get('cap') or 900) if lod == 0 else max(48, min(n, p.get('cap') or 900) * .22)))))
            W = warp(p['P']); s = np.ptp(W, 0).max(); at = np.concatenate([p['N'], p['UV'] / T.W, p['tw'][:, None]], 1); wn = .035 if lod == 0 else .02; jobs.append(dict(P=W, F=p['F'], target=tgt, A=at, w=[wn] * 3 + [.35, .35, .02], flags=['Prune'] if i == 0 else [])); who.append((lod, i))
    R = meshio.simplify(jobs); out = [[], []]
    for (lod, i), F in zip(who, R):
        p = parts[i]
        if not len(F): continue
        F, P, Nn, uv, C, tw = meshio.compact(F, p['P'], p['N'], p['UV'], p['C'], p['tw'])
        if lod and p.get('big'): P = P + Nn * .0022                                                   # coarse cloth must not dip into coarse skin
        if lod and p.get('eye'): P = p['centre'] + (P - p['centre']) * .965
        out[lod].append(dict(P=P, N=Nn, UV=uv, F=F, C=C, UV2=uv2(P, tw), mat=p['mat']))
    # --- locks (alpha), first level only
    if ribbons and g.cards:
        PP, NN, UU, FF, CC = [], [], [], [], []; o = 0
        for P, Nn, uv, F, br in g.cards:
            lash = br < 0; a = occlusion(tr, P, Nn, 16, rng, .2, .004); c = np.where(lash[:, None], np.array([.010, .007, .006]) * (1 if np.mean(g.hc) < .12 else 2.2), g.hc * 1.65 * np.abs(br)[:, None]) * (.25 + .8 * a)[:, None]; PP.append(P); NN.append(Nn); UU.append(uv); FF.append(F + o); CC.append(c); o += len(P)
        P, Nn, uv, F, C = map(np.concatenate, (PP, NN, UU, FF, CC)); k = (P[F][:, :, 1] > low + .1).any(1); F, P, Nn, uv, C = meshio.compact(F[k], P, Nn, uv, C); tw = np.clip((P[:, 1] - g.neck[1] + .02) / .12, 0, 1); out[0].append(dict(P=P, N=Nn, UV=uv, F=F, C=np.concatenate([np.clip(C, 0, 1), np.ones((len(C), 1))], 1), UV2=uv2(P, tw), mat='person_hair', locks=True))
    g.maps = (img, nrm, orm); g.lod = out; return g


def flat(h, y0, y1, x0, x1, mpt):
    """normals of a height field on a flat tile, mpt = metres per texel"""
    y0, x0 = max(y0, 0), max(x0, 0); q = h[y0:y1, x0:x1].astype(np.float32); gx = cv2.Sobel(q, cv2.CV_32F, 1, 0, ksize=3, scale=1 / 8) / mpt; gy = cv2.Sobel(q, cv2.CV_32F, 0, 1, ksize=3, scale=1 / 8) / mpt; n = np.stack([-gx, -gy, np.ones_like(gx)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True)


LOCKTEX = None
def locktex(n=768):
    """shared picture for the locks: rgb brightness, alpha; the lowest strip holds the lashes"""
    global LOCKTEX
    if LOCKTEX is None:
        rng = np.random.default_rng(4); C, A = np.zeros((n, n), np.float32), np.zeros((n, n), np.float32); h = n - 64; c, a = hair.lock_texture(n, h, LOCKS, rng); c = cv2.medianBlur((c * 255).astype(np.uint8), 3).astype(np.float32) / 255; C[:h], A[:h] = c, a; m = 46; X = np.zeros((m, 5, 2)); t = np.linspace(0, 1, 5); u = np.linspace(.02, .98, m) + rng.uniform(-.008, .008, m); L = rng.uniform(.55, 1, m) * (.55 + .45 * np.sin(u * np.pi * .85 + .4)); X[..., 0] = (u[:, None] + (u[:, None] - .42) * .10 * t ** 2) * 250 + 4 + rng.normal(0, 2.2, m)[:, None] * t; X[..., 1] = n - 58 + t * L[:, None] * 52; a, _ = strokes((n, n), X, np.full(m, 5), np.full(m, 3.0), np.full(m, 1.), np.full(m, 1.)); a[n - 60:n - 50, 4:254] = 1; A = np.maximum(A, a * (np.arange(n)[:, None] > n - 62)); C = np.where((np.arange(n)[:, None] > n - 62), 1., C); LOCKTEX = np.dstack([C, C, C, A]).astype(np.float32)
    return LOCKTEX
def lockuv(uv, n=768):
    """(column + across, along) -> texels of the lock picture"""
    lash = uv[:, 0] >= 99.5; h = n - 64; c = np.floor(np.where(lash, 0, uv[:, 0]) + 1e-6 * 0); return np.where(lash[:, None], np.stack([4 + (uv[:, 0] - 100) * 250, n - 57 + uv[:, 1] * 54], 1), np.stack([uv[:, 0] * n / LOCKS, 1.5 + uv[:, 1] * (h - 3)], 1))


def preview(g, eye, look, fov=16, w=480, h=480, lod=0, water=True, **k):
    img, nrm, orm = g.maps; M = []; wh = np.array([g.T.W, g.T.H]); L = locktex()
    for p in g.lod[lod]:
        if p.get('locks'): M.append(dict(V=p['P'], F=p['F'], N=p['N'], UV=lockuv(p['UV']) / 768, C=p['C'], tex=L, kind='hair', rough=.34, double=True, cut=.42, ghost=True)); continue
        M.append(dict(V=p['P'], F=p['F'], N=p['N'], UV=p['UV'] / wh, C=p['C'], tex=img[..., :3], nrm=nrm * .5 + .5, orm=orm, kind='skin' if p['mat'] == 'person_skin' else 'cloth'))
    if water and g.kind == 'bath': n_ = 24; gx, gz = np.meshgrid(np.linspace(-3, 3, n_ + 1), np.linspace(-3, 3, n_ + 1)); i_ = (np.arange(n_)[:, None] * (n_ + 1) + np.arange(n_)).ravel(); M.append(dict(V=np.stack([gx, 0 * gx, gz], -1).reshape(-1, 3), F=np.concatenate([np.stack([i_, i_ + n_ + 1, i_ + 1], 1), np.stack([i_ + 1, i_ + n_ + 1, i_ + n_ + 2], 1)]), albedo=(.20, .34, .36), rough=.2, kind='water', ghost=True))
    return view.render(M, eye, look, fov, w, h, **k)
