"""Garments for the people on the deck: wrapped towel, bathrobe, towel over the shoulders or around the neck, slippers.
Tight parts grow out of the body mesh (same texture chart), hanging parts are rings around the hull of the body."""
import numpy as np, cv2, topo, hair, meshio, view
from texel import *
from scipy.spatial import cKDTree
R_ = topo.R_
RECT = (R_(112), R_(668), R_(276), R_(124))            # hidden belly of the chart: holds the picture of a skirt or towel
CHEST = (R_(142), R_(516), R_(228), R_(116))           # hidden chest under a towel around the shoulders
SIDE = (R_(664), R_(770), R_(96), R_(134))             # free column beside the chart: towel around the neck
SMALL = (R_(664), R_(910), R_(96), R_(60))             # flat colours: slippers, soles


def ring_hull(P, y, ang, c, dy=.028):
    """radius of the convex outline of the points P near height y, seen from c = (x, z), for the angles ang (0 = forwards)"""
    q = P[np.abs(P[:, 1] - y) < dy]
    if len(q) < 8: return None
    U = np.stack([np.sin(ang), np.cos(ang)], 1); h = ((q[:, [0, 2]] - c) @ U.T).max(0); D = ang[:, None] - ang[None]; k = np.cos(D); r = np.where(k > .08, h[None] / np.maximum(k, .08), 9).min(1); return r


def skirt(P, y0, y1, c0, gap=.007, flare=.0, folds=.012, nf=11, seed=0, na=96, nh=26, open_=.45, lap=.9, twist=.25, top=.006):
    """rings from y0 (top) down to y1. open_: angle of the visible edge, lap: width of the overlap in radians"""
    ang = np.arange(na + 1) / na * 2 * np.pi + open_; ys = y0 + (y1 - y0) * np.linspace(0, 1, nh) ** .92; V, last = [], None; rng = np.random.default_rng(seed); ph = rng.uniform(0, 6.28, 6); am = rng.uniform(.5, 1, 6)
    for i, y in enumerate(ys):
        t = (y0 - y) / (y0 - y1); r = ring_hull(P, y, ang[:-1], c0); r = last.copy() if r is None else r + gap
        r = np.convolve(np.concatenate([r[-3:], r, r[:3]]), [.05, .12, .2, .26, .2, .12, .05], 'valid')
        if last is not None: r = np.maximum(r, last - .0022 + flare * (y0 - y1) / nh)                    # hangs straight below the widest part
        last = r.copy(); a = ang[:-1] + twist * t; f = sum(am[k] * np.sin(a * round(nf + (k - 2) * 1.7) + ph[k] + 1.2 * np.sin(2.1 * t + ph[k])) for k in range(5)) / 2.4; f = np.sign(f) * np.abs(f) ** .8; q = r + folds * f * ss(t, .02, .85) * (.35 + .65 * t); w = (ang[:-1] - ang[0]) / (2 * np.pi); q = np.append(q, q[0]); w = np.append(w, 1.); s = w * 2 * np.pi
        q = q + .0065 * (1 - ss(s, lap * .80, lap)) + (top if i < 3 else 0) * (1 if i else .4); b = ang; V.append(np.stack([c0[0] + np.sin(b) * q, np.full(na + 1, y) + .010 * np.sin(b * 2 + ph[0]) * t, c0[1] + np.cos(b) * q], 1))
    V = np.array(V); inner = V[-1] * 1.; inner[:, [0, 2]] = c0 + (inner[:, [0, 2]] - c0) * .955; inner[:, 1] += .03; rim = V[0] * 1.; rim[:, [0, 2]] = c0 + (rim[:, [0, 2]] - c0) * .93; rim[:, 1] -= .012; V = np.concatenate([rim[None], V, inner[None]]); n = len(V); i = (np.arange(n - 1)[:, None] * (na + 1) + np.arange(na)[None]).ravel(); j = i + na + 1; F = np.concatenate([np.stack([i, j, j + 1], 1), np.stack([i, j + 1, i + 1], 1)]); e0 = np.arange(n - 1) * (na + 1); e1 = e0 + na; nx = na + 1; F = np.concatenate([F, np.stack([e1, e1 + nx, e0 + nx], 1), np.stack([e1, e0 + nx, e0], 1)]); t = np.concatenate([[0], np.linspace(0, 1, n - 2), [1]]); UV = np.stack(np.broadcast_arrays(np.linspace(0, 1, na + 1)[None], t[:, None]), -1)
    W = V.reshape(-1, 3); N = view.vnormals(W, F).reshape(n, na + 1, 3)
    if (N[4][:, [0, 2]] * (V[4][:, [0, 2]] - c0)).sum() < 0: F = F[:, ::-1]; N = -N
    return W, N.reshape(-1, 3), UV.reshape(-1, 2), F, V


def terry(shape, seed):
    h, w = shape; yy, xx = np.mgrid[0:h, 0:w]; q = np.stack([xx.ravel(), yy.ravel(), 0 * xx.ravel()], 1).astype(float); return noise(q, 2.2, 1, seed).reshape(h, w), noise(q, 14, 2, seed + 1).reshape(h, w)


def dress(g):
    c = g.c; X = g.cv.Vt * 100; g.rects = []; isbody = np.zeros(len(X), bool); isbody[np.unique(g.T.F[g.T.fname == 'body'])] = True
    low = isbody & (np.abs(X[:, 0]) < 21) & (X[:, 1] < 141); arm = np.abs(X[:, 0]) > 17.0; core = low & ~(arm & (X[:, 1] > 100)); B = g.Y[core]
    def paint_rect(rect, col, stripe=None, period=.1, duty=.5, height=.5, seed=3, hem=True):
        x, y, w, h = rect; a, b = terry((h + 8, w + 8), seed); v = (np.arange(-4, h + 4) + .5) / h * height; C = np.repeat(np.repeat(np.array(col)[None, None], h + 8, 0), w + 8, 1)
        if stripe is not None: m = (((v / period) % 1) > duty) & (v > .06) & (v < height - .06); C[m] = np.array(stripe)
        C = C * (1 + .10 * a + .10 * b)[..., None]
        if hem: e = np.minimum(np.abs(v - .025), np.abs(height - v - .025)); C = C * (1 - .30 * ga(e, 0, .004))[:, None, None]
        g.img[y - 4:y + h + 4, x - 4:x + w + 4] = np.clip(C, .003, .92); g.himg[y - 4:y + h + 4, x - 4:x + w + 4] = .0009 * a + .0012 * b; g.rects.append((x, y, w, h, .86, .0040))
    def add(P, N, uv01, F, rect, cap=4000):
        x, y, w, h = rect; g.parts.append(dict(P=P, N=N, UV=np.stack([x + uv01[:, 0] * w, y + uv01[:, 1] * h], 1), F=F, mat='person_cloth', C=np.ones((len(P), 3)), hw=0., low=True, cap=cap)); g.occl.append((P, F))
    H = g.stature / 1.70
    if c.get('wrap'):
        k = c['wrap']; top, bot = k['top'] * (g.P.p[g.P.ix['upperarm01.L']][1] - g.o[1]), k['bottom'] * H; ctr = B[np.abs(B[:, 1] - .85 * H) < .05][:, [0, 2]].mean(0); P, N, uv, F, V = skirt(B, top, bot, ctr, folds=.010, seed=c['seed']); paint_rect(RECT, k['col'], k.get('stripe'), k.get('period', .1), k.get('duty', .5), top - bot, c['seed']); add(P, N, uv, F, RECT); g.sv = np.maximum(g.sv, np.where(low & (g.Y[:, 1] < top - .035) & (g.Y[:, 1] > bot + .10), 9., -9.))
    if c.get('robe'):
        k = c['robe']; garment(g, 'robe', k); w = g.P.p[g.P.ix['spine03']][1] - g.o[1] - .02; ctr = B[np.abs(B[:, 1] - w) < .05][:, [0, 2]].mean(0); P, N, uv, F, V = skirt(B, w - .002, .36 * H, ctr, gap=.024, flare=.075, folds=.022, nf=9, seed=c['seed'], open_=.10, lap=1.1, twist=.1, top=.0); paint_rect(RECT, k['col'], height=w - .3, seed=c['seed']); add(P, N, uv, F, RECT, 3000); g.sv = np.maximum(g.sv, np.where(low & (g.Y[:, 1] < w + .02) & (g.Y[:, 1] > .36 * H + .13), 9., -9.))
        # belt with a knot and two ends
        a = np.linspace(0, 2 * np.pi, 49); r = ring_hull(np.concatenate([B, P[P[:, 1] > w - .03]]), w + .012, a[:-1], ctr, .03); r = np.append(r, r[0]) + .010; C = np.stack([ctr[0] + np.sin(a) * r, np.full(49, w + .012), ctr[1] + np.cos(a) * r], 1); Q, M, t, G = hair.tube(C, .021, 8, [0, 1, 0], .40); add(Q, M, t % 1 * [.2, .2] + .4, G, RECT, 300); f = C[0]
        for sd, L in ((-1, .30), (1, .36)):
            n = 9; s = np.linspace(0, 1, n); D = np.stack([f[0] + sd * (.012 + .035 * s ** .6), f[1] - L * s, f[2] + .018 + .012 * np.sin(s * 5 + sd) + .02 * (1 - s)], 1); Q, M, t, G = hair.tube(D, .019 * np.interp(s, [0, .1, .95, 1], [.5, 1, 1, .6]), 7, [1, 0, 0], .38); add(Q, M, t % 1 * [.2, .2] + .4, G, RECT, 120)
        K = f + [0, 0, .02]; u = np.linspace(0, 2 * np.pi, 13); D = np.stack([K[0] + .020 * np.cos(u), K[1] + .014 * np.sin(u), K[2] + .008 * np.sin(2 * u)], 1); Q, M, t, G = hair.tube(D, .015, 7, [0, 0, 1]); add(Q, M, t % 1 * [.2, .2] + .4, G, RECT, 120)
    if c.get('shawl'): garment(g, 'shawl', c['shawl'])
    if c.get('cape'): cape(g, c['cape'], X, isbody, paint_rect, add)
    if c.get('scarf'): scarf(g, c['scarf'], core, X, paint_rect, add)
    if c.get('slip'): slippers(g, c['slip'], X)
    return g


def scarf(g, k, core, X, paint_rect, add):
    """towel around the neck, both ends hang on the chest"""
    sm = lambda A, n: np.stack([np.convolve(np.pad(A[:, i], n // 2, 'edge'), np.ones(n) / n, 'valid') for i in range(3)], 1)
    W = np.array([[7.4, 114, 15], [8.2, 121, 14.5], [8.6, 129, 12.5], [8.6, 136, 9], [8.6, 141, 4.2], [7.6, 143.4, .6], [4.4, 144.3, -2.8], [0, 144.6, -4.2]]); W = np.concatenate([W, W[-2::-1] * [-1, 1, 1]]); t = np.linspace(0, len(W) - 1, 46); W = sm(np.stack([np.interp(t, np.arange(len(W)), W[:, i]) for i in range(3)], 1), 5); own = np.nonzero(core | (g.isHead & (X[:, 1] < 146)))[0]; e, j = cKDTree(X[own]).query(W, 8); q = 1 / (e + .3); q /= q.sum(1, keepdims=True); j = own[j]; n = hair.nrm((g.N[j] * q[..., None]).sum(1)); C = sm((g.Y[j] * q[..., None]).sum(1) + n * .020, 7)
    drop = lambda a, L: a + np.array([0, -1, .04]) * np.linspace(0, 1, 9)[1:, None] * L; C = np.concatenate([drop(C[0], .20)[::-1], C, drop(C[-1], .24)]); n = np.concatenate([np.repeat(n[:1], 8, 0), n, np.repeat(n[-1:], 8, 0)]); T = hair.nrm(np.gradient(C, axis=0)); S = hair.nrm(np.cross(T, n)); m = 14; a = np.arange(m + 1) / m * 2 * np.pi; s = np.linspace(0, 1, len(C)); wd = .050 * (1 + .12 * np.sin(s * 23)) * np.interp(s, [0, .02, .98, 1], [.8, 1.05, 1.05, .8]); th = .016 * (1 + .25 * np.sin(s * 31 + 1)); lob = 1 + .16 * np.cos(a * 3 + .7)
    P = C[:, None] + S[:, None] * (np.cos(a) * lob)[None, :, None] * wd[:, None, None] + np.cross(S, T)[:, None] * (np.sin(a) * lob)[None, :, None] * th[:, None, None]; i = (np.arange(len(C) - 1)[:, None] * (m + 1) + np.arange(m)[None]).ravel(); j2 = i + m + 1; F = np.concatenate([np.stack([i, i + 1, j2 + 1], 1), np.stack([i, j2 + 1, j2], 1)]); P = P.reshape(-1, 3); N = view.vnormals(P, F)
    if (N * (P - np.repeat(C, m + 1, 0))).sum() < 0: F = F[:, ::-1]; N = -N
    paint_rect(SIDE, k['col'], k.get('stripe', (.05, .12, .30)), .9, .93, 1.1, g.c['seed'], hem=False); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); L /= L[-1]; ends = np.minimum(L, 1 - L); add(P, N, np.stack([np.tile(np.abs(np.arange(m + 1) / m * 2 - 1), len(C)), np.repeat(np.where(ends < .10, .93, .3 + .4 * L), m + 1)], 1), F, SIDE, 900)


def cape(g, k, X, isbody, paint_rect, add):
    """big towel around shoulders and upper arms, held closed in front"""
    up = (isbody | (g.isHead & (X[:, 1] < 147))) & ((np.abs(X[:, 0]) < 21) & (X[:, 1] > 84) | (np.abs(X[:, 0]) >= 21) & (np.abs(X[:, 0]) * .7 - X[:, 1] * .7 < -57)); B = g.Y[up]; 
    from rigpose import Ro, part
    R = part(g.P.R[g.P.ix['spine01']], .8); o = g.P.p[g.P.ix['neck01']] - g.o; B = R.inv().apply(B - o); q = lambda y, d: B[np.abs(B[:, 1] - y) < d][:, [0, 2]].mean(0)
    P, N, uv, F, V = skirt(B, k.get('up', .015), -k.get('len', .42), q(0, .03) * .5 + q(-.16, .04) * .5, gap=.013, flare=.03, folds=.016, nf=7, seed=g.c['seed'], open_=k.get('open', .12), lap=.7, twist=.05, top=.004, nh=30); P = R.apply(P) + o; N = R.apply(N); L = k.get('len', .42) + k.get('up', .015); paint_rect(CHEST, k['col'], k.get('stripe'), k.get('period', .2), k.get('duty', .8), L, g.c['seed']); add(P, N, uv, F, CHEST); yy = R.inv().apply(g.Y - o)[:, 1]; g.sv = np.maximum(g.sv, np.where(up & (yy < k.get('up', .015) - .07) & (yy > -k.get('len', .42) + .09), 9., -9.))


def slippers(g, col, X):
    x, y, w, h = SMALL; g.img[y:y + h, x:x + w] = col; g.img[y:y + h, x + w // 2:x + w] = np.array(col) * .5 + .02; g.rects.append((x, y, w, h, .55, .004))
    for n in ('footL', 'footR'):
        ix = np.unique(g.T.F[g.T.fname == n]); t = X[ix]; s = t[:, 1] < 3.2; P = g.Y[ix[s]]; tt = t[s]; a = np.linspace(0, 2 * np.pi, 25)[:-1]; u = np.stack([np.sin(a), np.cos(a)], 1); ce = (tt[:, [0, 2]].min(0) + tt[:, [0, 2]].max(0)) / 2; hh = ((tt[:, [0, 2]] - ce) @ u.T).max(0); D = a[:, None] - a[None]; k = np.cos(D); r = np.where(k > .1, hh[None] / np.maximum(k, .1), 99).min(1) + .5; o = ce + u * r[:, None]
        M = np.linalg.lstsq(np.concatenate([tt, np.ones((len(tt), 1))], 1), P, rcond=None)[0]; f = lambda y_: np.concatenate([np.stack([o[:, 0], np.full(24, y_), o[:, 1]], 1), np.ones((24, 1))], 1) @ M; top_, bot_ = f(.15), f(-2.1); V = np.concatenate([top_, bot_, top_, bot_]); i = np.arange(24); j = (i + 1) % 24; F = np.concatenate([np.stack([i, j, j + 24], 1), np.stack([i, j + 24, i + 24], 1), np.stack([np.full(22, 48), 48 + i[1:-1], 48 + j[1:-1]], 1), np.stack([np.full(22, 72), 72 + j[1:-1], 72 + i[1:-1]], 1)]); N = view.vnormals(V, F)
        if (N[48:72] @ (top_.mean(0) - bot_.mean(0))).sum() < 0: F = F[:, ::-1]; N = -N
        g.parts.append(dict(P=V, N=N, UV=np.repeat([[x + w * .75, y + h * .5]], len(V), 0), F=F, mat='person_cloth', C=np.ones((len(V), 3)), hw=0., low=True, cap=92)); g.occl.append((V, F))
        q = np.array([[-4.3, .4, 2.2], [-3.2, 4.9, 3.4], [.2, 4.6, 7.0], [3.2, 4.9, 3.4], [4.3, .4, 2.2]]) + [ce[0], 0, ce[1]]; tq = np.linspace(0, 4, 13); q = np.stack([np.interp(tq, np.arange(5), q[:, i]) for i in range(3)], 1); base = np.concatenate([q, np.ones((13, 1))], 1) @ M; Q, Mn, uv, G = hair.tube(base, .009, 6, [0, 1, 0], .5); g.parts.append(dict(P=Q, N=Mn, UV=np.repeat([[x + w * .25, y + h * .5]], len(Q), 0), F=G, mat='person_cloth', C=np.ones((len(Q), 3)), hw=0., low=False)); g.occl.append((Q, G))


VN = ([100, 104, 115, 125, 135, 141], [-.5, .3, 3.4, 5.6, 7.0, 7.6])      # half width of the robe's opening over height
def cover_mask(X, kind):
    x, y, z = X.T; ax = np.abs(x)
    if kind == 'robe': V = np.where(z > 2.5, ax - np.interp(y, *VN), 9.); neck = np.where(ax < 9, 142.3 - y, 9.); t = ax * .7 - y * .7; return np.minimum(np.minimum(np.minimum(V, neck), -46.5 - t), y - 97)
    if kind == 'shawl': f = ss(z, 0, 5); return np.minimum(np.minimum(y - (104 + 8 * f + 1.2 * np.sin(x * .5)), np.where(z > 3, ax - 4.6 - .04 * (141 - y), 9)), np.minimum(29.5 - ax - .10 * (140 - y), 142.0 - y))


def garment(g, kind, k):
    """thick cloth that follows the body: robe top with sleeves, or a towel over the shoulders"""
    T, tm = g.T, g.cv.tm; X = g.cv.Vt * 100; isb = np.zeros(len(X), bool); isb[np.unique(T.F[T.fname == 'body'])] = True; m = np.where(isb, cover_mask(X, kind), -9.); g.sv = np.maximum(g.sv, m * .55); x, y, z = X.T; ax = np.abs(x); P = X * .01
    fold = noise(P * np.array([1., .35, 1.]), .055, 2, 31) * .55 + .30 * noise(P * np.array([1., .5, 1.]), .024, 2, 32); th = np.full(len(X), .016 if kind == 'robe' else .014) + .011 * fold; V = g.Y + g.N * np.maximum(th, .006)[:, None]
    if kind == 'robe':
        e = np.where(z > 2.5, ax - np.interp(y, *VN), np.where(ax < 9, 142.3 - y, 9.)); col = (1 - ss(e, 5.6, 6.4)) * (y > 103); V = V + g.N * (.010 * col * ss(e, -.2, 1.2))[:, None]
        for sd, s in (('L', 1), ('R', -1)):                                                              # wide sleeves around the arm bones
            S, E, W = (g.P.p[g.P.ix[b + '.' + sd]] - g.o for b in ('upperarm01', 'lowerarm01', 'wrist')); a = (x * s > 16) & isb; Q = g.Y[a]; r = np.full(len(Q), 9.); C = np.zeros_like(Q); t = np.zeros(len(Q))
            for A, B_, t0 in ((S, E, 0.), (E, W, 1.)): d = B_ - A; tt = np.clip(((Q - A) @ d) / (d @ d), 0 if t0 else -.2, 1); c_ = A + tt[:, None] * d; rr = np.linalg.norm(Q - c_, axis=1); b = rr < r; r = np.where(b, rr, r); C = np.where(b[:, None], c_, C); t = np.where(b, tt + t0, t)
            n = (Q - C) / r[:, None]; R = np.interp(t, [0, .3, 1, 1.4, 1.9], [.082, .078, .076, .080, .088]) * (1 + .22 * np.clip(-n[:, 1], 0, 1) - .10 * np.clip(n[:, 1], 0, 1)) + .008 * noise(np.stack([t * .35, n[:, 0] * .02, n[:, 1] * .02], 1), .05, 2, 33 + s) + .005 * noise(P[a], .028, 2, 35) + .005 * ss(t, 1.62, 1.66); w = ss(x[a] * s, 17, 23.5)[:, None]; V[a] = V[a] * (1 - w) + (C + n * np.maximum(R, r + .010)[:, None]) * w
    else: V = V - np.array([0, 1, 0]) * (.012 * ss(ax, 20, 28))[:, None]
    q = cover_mask(g.cv.X, kind) * g.cv.body + (~g.cv.body) * -9.; a = ss(q, -.9, -.3); c = np.repeat(np.array(k['col'])[None], len(q), 0)      # paint on the chart
    if k.get('edge') is not None: c = np.where(((q > 1.2) & (q < 3.0))[:, None], np.array(k['edge']), c)
    F3 = g.cv.X * .01; c = c * (1 + .09 * noise(F3, .0045, 1, 36) + .07 * noise(F3, .02, 2, 37))[:, None]; A = tm.image(a)[..., None]; g.img = g.img * (1 - A) + tm.image(np.clip(c, .003, .92)) * A; h = .0007 * noise(F3, .0046, 1, 36) + .0010 * noise(F3 * [1, .4, 1], .02, 2, 38); g.himg = g.himg * (1 - A[..., 0]) + tm.image(h) * A[..., 0]; g.sk['rough'] = g.sk['rough'] * (1 - a) + a * .86; g.notskin = np.maximum(getattr(g, 'notskin', 0), a)
    wf = T.WF[T.fname == 'body']; F, (Pc, Nc, uv), edge = meshio.clip(wf, m[T.vi], [V[T.vi], g.N[T.vi], T.wuv]); F, Pc, Nc, uv, idx = meshio.compact(F, Pc, Nc, uv, np.arange(len(Pc))); mp = np.full(int(idx.max()) + 1, -1); mp[idx] = np.arange(len(idx)); edge = mp[edge]; u = np.unique(edge); m2 = np.full(len(Pc), -1); m2[u] = np.arange(len(u)); nv = len(Pc); Pi = Pc[u] - hair.nrm(Nc[u]) * .013; a_, b_ = edge.T; F2 = np.concatenate([F, np.stack([a_, m2[a_] + nv, m2[b_] + nv], 1), np.stack([a_, m2[b_] + nv, b_], 1)]); Pa = np.concatenate([Pc, Pi]); N = view.vnormals(Pa, F2)
    g.parts.append(dict(P=Pa, N=N, UV=np.concatenate([uv, uv[u]]), F=F2, mat='person_cloth', C=np.ones((len(Pa), 3)), hw=0., low=True, cap=3200)); g.occl.append((Pa, F2))
