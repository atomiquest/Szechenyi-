"""Topology shared by all figures: visible skin faces, one Catmull-Clark step as a sparse matrix, and the texture layout.
Layout of one figure in the atlas: SW x SH texels. Face and hair at 0.5 mm per texel, shoulders about 2 mm."""
import numpy as np, os, mh
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components
KS = 4 / 3                                          # texture scale: 1 = 768 texels per slot
R_ = lambda x: int(round(x * KS))
SW, SH = R_(768), {'bath': R_(768), 'deck': 1344}            # slot size in texels
G = 5                                               # gutter


def charts():
    B = mh.load_base(); body = B['g'] == 'body'; f = B['f'][body]; ft = B['ft'][body]
    e = np.concatenate([ft[:, [i, (i + 1) % 4]] for i in range(4)]); n = len(B['vt'])
    l = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)[1][ft[:, 0]]
    c = B['vt'][ft].mean(1); name = np.empty(len(f), object)
    for k in np.unique(l):
        m = l == k; u, v = c[m].mean(0); q = m.sum()
        name[m] = {3938: 'body', 3116: 'head', 398: 'mouth', 293: 'socket'}.get(q) or (('handL' if u > .56 else 'handR') if q == 1598 else ('footR' if u < .19 else 'footL'))
    return f, ft, name.astype(str), B['vt']


def warp(x, knots, dens):
    """monotone map of x: integral of a piecewise linear density"""
    k = np.asarray(knots, float); d = np.asarray(dens, float); g = np.linspace(k[0], k[-1], 4001); y = np.interp(g, k, d); c = np.concatenate([[0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(g))]); return np.interp(x, g, c)


def layout(kind, name, ft, vt):
    """new texture coordinates (texels, y down) per face corner"""
    uv = vt[ft].copy(); u, v = uv[..., 0], uv[..., 1]; o = np.zeros_like(uv); H = SH[kind]; m = name == 'head'
    # head: turned upright. across = v, down = u
    D = 1600.; x = warp(v[m], [.10, .27, .335, .632, .697, .87], np.array([.40, .42, 1, 1, .42, .40]) * D); y = warp(u[m], [.60, .72, .80, .945, .975, 1.0], np.array([.50, .58, 1, 1, .70, .60]) * D)
    x -= x.min(); y -= y.min(); s = (SW - 2 * G) / x.max(); x *= s; y *= s; o[m] = np.stack([x + G, y + G], -1); y0 = y.max() + 2 * G + 2
    # body: upper part favoured for people in the water
    m = name == 'body'; h = H - y0 - G
    if kind == 'bath':
        yb = warp(1 - v[m], [0, .30, .42, .56, .87, 1.], [1, 1, .8, .32, .10, .10]); sel = 1 - v[m] < .56; k = h / (yb[sel].max() - yb.min()); yb = (yb - yb.min()) * k; xb = (u[m] - u[m].min()) * min(k, R_(588) / .743)
        yb = np.where(1 - v[m] < .575, yb, h + (1 - v[m] - .575) * 40)          # legs of bathers are cut away: park them (never sampled)
    else: k = min(h / .84, R_(588) / .743); xb = (u[m] - u[m].min()) * k; yb = (.974 - v[m]) * k
    o[m] = np.stack([xb + G, yb + y0], -1); x1 = xb.max() + 2 * G + 2
    W = SW - x1 - G; hy = y0
    for n in ('handL', 'handR') + (('footL', 'footR') if kind == 'deck' else ()):
        m = name == n; a = np.stack([u[m] - u[m].min(), v[m].max() - v[m]], -1); nh = 2 if kind == 'bath' else 4; k = min((W if kind == 'deck' else W * .80) / a[..., 0].max(), (h - (nh - 1) * 2 * G) / nh / a[..., 1].max()); o[m] = a * k + [x1, hy]; hy += a[..., 1].max() * k + 2 * G
    for n in ('mouth', 'socket'): o[name == n] = [G + 6, y0 - 16]
    return o, y0


def subdivide(q, nv, corner):
    """one Catmull-Clark step. q: quads (m,4), corner: list of (m,4,k) per-corner attributes (bilinear).
    returns new quads, sparse matrix new_vertices = S @ old_vertices, subdivided corner attributes, parent quad index"""
    m = len(q); e = np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)]); es = np.sort(e, 1); key = es[:, 0].astype(np.int64) * nv + es[:, 1]; uq, first, inv, cnt = np.unique(key, return_index=True, return_inverse=True, return_counts=True); ne = len(uq); E = es[first]; ei = inv.reshape(4, m).T
    R, C, X = [], [], []; add = lambda r, c, x: (R.append(np.ravel(r)), C.append(np.ravel(c)), X.append(np.broadcast_to(x, np.shape(np.ravel(r))).astype(float)))
    fp = nv + ne + np.arange(m); fp4 = np.repeat(fp, 4); add(fp4, q, .25)
    inner = cnt == 2; ev = nv + np.arange(ne)
    for j in range(2): add(ev[inner], E[inner, j], .25); add(ev[~inner], E[~inner, j], .5)
    # interior edges also take a quarter of each neighbouring face point
    fi = np.tile(np.arange(m), 4); k = inner[inv]
    for j in range(4): add(nv + inv[k], q[fi[k], j], .25 * .25)
    used = np.unique(q); val = np.zeros(nv); np.add.at(val, q.ravel(), 1); bnd = np.zeros(nv, bool); bnd[E[~inner].ravel()] = True
    iv = used[~bnd[used]]; n = np.maximum(val, 1)
    add(iv, iv, (n[iv] - 3) / n[iv] + 0.)                                                            # interior: (n-3)/n P + 1/n F + 2/n R
    ok = ~bnd[q]; r = np.repeat(q[:, :, None], 4, 2); c = np.repeat(q[:, None, :], 4, 1); w = np.repeat((1 / n[q] ** 2)[:, :, None] * .25, 4, 2); kk = np.repeat(ok[:, :, None], 4, 2); add(r[kk], c[kk], 0); X[-1] = w[kk]
    for a, b in ((0, 1), (1, 0)):                                                                  # 2/n * mean of edge midpoints
        va, vb = E[:, a], E[:, b]; o = ~bnd[va]; w = 2 / n[va[o]] ** 2 * .5; add(va[o], va[o], 0); X[-1] = w; add(va[o], vb[o], 0); X[-1] = w
    be = E[~inner]; bv = used[bnd[used]]; deg = np.zeros(nv); np.add.at(deg, be.ravel(), 1); add(bv, bv, np.where(deg[bv] == 2, .75, 1.))
    for a, b in ((0, 1), (1, 0)): o = deg[be[:, a]] == 2; add(be[o, a], be[o, b], .125)
    S = coo_matrix((np.concatenate(X), (np.concatenate(R), np.concatenate(C))), (nv + ne + m, nv)).tocsr()
    ep = nv + ei; Q = np.stack([np.stack([q[:, i], ep[:, i], fp, ep[:, (i + 3) % 4]], 1) for i in range(4)], 1).reshape(-1, 4); out = []
    for c in corner:
        c = np.asarray(c, float); mid = [(c[:, i] + c[:, (i + 1) % 4]) / 2 for i in range(4)]; ce = c.mean(1); out.append(np.stack([np.stack([c[:, i], mid[i], ce, mid[(i + 3) % 4]], 1) for i in range(4)], 1).reshape((-1, 4) + c.shape[2:]))
    return Q, S, out, np.repeat(np.arange(m), 4)


class Topo:
    """skin of one layout kind after one subdivision step"""
    def __init__(s, kind):
        p = mh.CACHE + f'topo_{kind}.npz'; s.kind = kind; s.W, s.H = SW, SH[kind]
        f, ft, name, vt = charts(); s.f0, s.name0 = f, name; uv, s.y0 = layout(kind, name, ft, vt); keep = ~np.isin(name, ('mouth', 'socket')); s.keep0 = keep
        Q, S, (UV, OV), par = subdivide(f, 19158, [uv, vt[ft]])                                       # subdivide with the hidden parts so that lips and lids stay smooth
        k = keep[par]; s.S = S; s.Q = Q[k]; UV = UV[k]; OV = OV[k]; s.name = name[par][k]; s.par = par[k]
        s.F = np.concatenate([s.Q[:, [0, 1, 2]], s.Q[:, [0, 2, 3]]]); s.UV = np.concatenate([UV[:, [0, 1, 2]], UV[:, [0, 2, 3]]]); s.OV = np.concatenate([OV[:, [0, 1, 2]], OV[:, [0, 2, 3]]]); s.fname = np.concatenate([s.name, s.name])
        hid = Q[~k]; s.hidQ = hid; s.hidname = name[par][~k]
        # vertices split along texture seams: (vertex, uv) pairs
        key = np.round(s.UV * 64).astype(np.int64); key = s.F.astype(np.int64) * (1 << 40) + key[..., 0] * (1 << 20) + key[..., 1]; u, first, inv = np.unique(key, return_index=True, return_inverse=True); s.vi = s.F.ravel()[first]; s.wuv = s.UV.reshape(-1, 2)[first]; s.WF = inv.reshape(-1, 3); s.wov = s.OV.reshape(-1, 2)[first]


if __name__ == '__main__':
    import cv2
    for kind in ('bath', 'deck'):
        t = Topo(kind); print(kind, 'verts', t.S.shape, 'quads', len(t.Q), 'wedges', len(t.vi), 'y0', round(t.y0, 1), 'row sums', t.S[np.unique(t.F)].sum(1).min(), t.S[np.unique(t.F)].sum(1).max())
        im = np.full((t.H * 2, t.W * 2, 3), 255, np.uint8); V = mh.morph(mh.macro(gender=.5, age=30, weight=.5, muscle=.5))
        for q, n in zip(np.concatenate([t.UV]), t.fname): cv2.polylines(im, [(q * 2).astype(np.int32)], True, {'head': (180, 80, 60), 'body': (60, 140, 60)}.get(n, (60, 60, 180)), 1)
        cv2.imwrite(f'/tmp/people/layout_{kind}.png', im); P = t.S @ V; a = P[t.F]; A3 = .5 * np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1); b = t.UV; A2 = .5 * np.abs((b[:, 1, 0] - b[:, 0, 0]) * (b[:, 2, 1] - b[:, 0, 1]) - (b[:, 2, 0] - b[:, 0, 0]) * (b[:, 1, 1] - b[:, 0, 1])); d = np.sqrt(A3 / np.maximum(A2, 1e-9)) * 1000; c = a.mean(1); top = P[:, 1].max()
        for n, m in dict(face=(t.fname == 'head') & (c[:, 2] > .09), scalp=(t.fname == 'head') & (c[:, 1] > top - .1) & (c[:, 2] < .05), nape=(t.fname == 'head') & (c[:, 2] < 0), chest=(t.fname == 'body') & (c[:, 1] > top - .5), hand=t.fname == 'handL').items(): print('  ', n, 'mm per texel', np.percentile(d[m], [10, 50, 90]).round(2))
