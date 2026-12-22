"""Hair and beards. Everything is laid out on the neutral template head (centimetres) and then carried to the person:
  flow()   combing direction as a vector field        lic()   noise smeared along it -> strands, locks, relief, irregular hairline
  cap()    scalp pushed outwards by the hair layer     ribbons() locks as narrow strips with alpha on top and at the ends"""
import numpy as np, numba as nb, math, cv2
from texel import *
from skin import hairline, beardmask
import view
O = np.array([0., 158.5, 5.3])                          # centre of the skull
COL = dict(black=(.0105, .0088, .0080), dark=(.021, .0135, .0095), brown=(.043, .0255, .0155), chestnut=(.062, .029, .0145), light=(.105, .066, .036), blond=(.235, .160, .083), red=(.115, .039, .0145), grey=(.175, .168, .160), white=(.42, .405, .38), salt=(.085, .080, .076))
nrm = lambda a: a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class Head:
    """star-shaped map of the template head around O, without the ears"""
    N = (240, 480)
    def __init__(s, cv):
        T = cv.topo; F = T.F[T.fname == 'head']; X = cv.Vt * 100; c = X[F].mean(1); a = np.degrees(np.arctan2(np.abs(c[:, 0]), c[:, 2] - 5.3)); ear = (np.abs(c[:, 0]) > 6.9) & (c[:, 1] < 157.35) & (c[:, 1] > 151.6) & (c[:, 2] > 3.0) & (c[:, 2] < 6.7); F = F[~ear]
        th = (np.arange(s.N[0]) + .5) / s.N[0] * np.pi; ph = (np.arange(s.N[1]) + .5) / s.N[1] * 2 * np.pi; A, B = np.meshgrid(th, ph, indexing='ij'); D = np.stack([np.sin(A) * np.sin(B), np.cos(A), np.sin(A) * np.cos(B)], -1).reshape(-1, 3)
        tr = view.Tracer([X], [F]); s.tr = tr; q = tr.scene.run(np.repeat(O[None], len(D), 0).astype(np.float32), D.astype(np.float32), query='DISTANCE'); r = np.where(q < 1e30, q, np.nan).reshape(s.N); r[np.abs(r) > 40] = np.nan
        bad = np.isnan(r); from scipy.ndimage import distance_transform_edt as edt; p = np.tile(r, (1, 3)); i = edt(np.isnan(p), return_distances=False, return_indices=True); p = p[i[0], i[1]]; p2 = cv2.GaussianBlur(p.astype(np.float32), (0, 0), 6, borderType=cv2.BORDER_REPLICATE); p = np.where(np.isnan(np.tile(r, (1, 3))), p2, p); s.r = cv2.GaussianBlur(p.astype(np.float32), (0, 0), 1.2)[:, s.N[1]:2 * s.N[1]]
        s.F, s.X = F, X
    def rad(s, P):
        d = P - O; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; a = np.arccos(np.clip(d[:, 1], -1, 1)) / np.pi * s.N[0] - .5; b = (np.arctan2(d[:, 0], d[:, 2]) % (2 * np.pi)) / (2 * np.pi) * s.N[1] - .5; r = bil(np.hstack([s.r[:, -2:], s.r, s.r[:, :2]]), b + 2, a); return L, r, d
    def on(s, P, h=0.): L, r, d = s.rad(P); return O + d * (r + h)[:, None] if np.ndim(h) else O + d * (r + h)[:, None]
    def normal(s, P):
        e = .35; g = np.stack([s._f(P + e * a) - s._f(P - e * a) for a in np.eye(3)], 1); return nrm(g)
    def _f(s, P): L, r, d = s.rad(P); return L - r


def tangent(v, n): return nrm(v - n * (v * n).sum(1, keepdims=True))


def flow(P, n, st):
    """combing direction (unit tangent) at the points P (cm) with normals n"""
    x, y, z = P.T; k = st['flow']; sx = np.sign(x) + (x == 0); one = np.ones_like(x); up = ss(y, 159, 166)
    if k == 'back':
        b = ss(z, 3.0, -2.5); s = 1 - up; d = np.stack([-.10 * x * b + st.get('spread', .0) * x * .1, .25 * up * ss(z, 6, 13) - .40 * s - 1.5 * b, -one * (1 - .75 * b)], 1)
    elif k == 'tie':
        Q = np.array(st['tie'], float); d = Q - P; d = d + np.stack([0 * x, .9 * ss(z, 7, 13) * one, 0 * x], 1) * st.get('lift', 1.)
    elif k == 'crown':
        C = np.array(st.get('crown', (.9, 166.6, 1.2))); d = tangent(P - C, n); r = np.linalg.norm(P - C, axis=1); a = np.radians(st.get('swirl', 34)) * np.exp(-r / 7.); t = np.cross(n, d); d = d * np.cos(a)[:, None] + t * np.sin(a)[:, None]; w = ss(z, 7, 13) * ss(y, 160, 164); d = d + w[:, None] * np.array([st.get('sweep', .9), .1, -.15 + st.get('front', 0)]); d = d + ((1 - ss(y, 156, 162)) * ss(z, 4, 9))[:, None] * np.array([0, -.8, -.45]) + (ss(-z, -2, 3) * (1 - ss(y, 154, 162)))[:, None] * np.array([0, -1., 0])
    elif k == 'part':
        xp = st.get('part', 0.); q = np.tanh((x - xp) / .45); top = ss(y, 158.5, 165.5) * ss(z, -3.5, 1.5); b = ss(z, 5, -2); d = np.stack([q * (1.35 * top + .12), -(1 - top) * 1.25 - .10, -one * (.30 + .25 * top + .25 * b) * (1 - .6 * b)], 1)
    elif k == 'down': d = np.stack([.12 * x, -one, -.15 * one], 1)
    elif k == 'beard': m = (y > 150.6) & (np.abs(x) < 3.4); d = np.stack([np.where(m, sx * (.55 + .12 * np.abs(x)), .04 * x), -one, np.where(m, 0, .22 * ss(np.abs(x), 3, 6)) - .10], 1)
    d = tangent(d, n); w = st.get('wave', 0.)
    if w: f = st.get('wl', 3.); a = w * np.stack([noise(P * .01, f * .01, 1, 40 + i) for i in range(3)], 1); d = tangent(d + a, n)
    return d


class Field:
    """flow on a 4 mm grid for fast integration"""
    lo = np.array([-10., 138., -9.]); h = .4; n = (51, 82, 68)
    def __init__(s, head, st):
        g = np.stack(np.meshgrid(*[s.lo[i] + s.h * np.arange(s.n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); s.head = head; s.st = st; s.V = flow(g, head.normal(g), st).reshape(s.n + (3,)).astype(np.float32)


@nb.njit(cache=True, inline='always')
def _tri(V, lo, h, x, y, z):
    a, b, c = (x - lo[0]) / h, (y - lo[1]) / h, (z - lo[2]) / h; a = min(max(a, 0.), V.shape[0] - 1.001); b = min(max(b, 0.), V.shape[1] - 1.001); c = min(max(c, 0.), V.shape[2] - 1.001); i, j, k = int(a), int(b), int(c); a -= i; b -= j; c -= k; o0 = o1 = o2 = 0.
    for p in range(8):
        u, v, w = p & 1, (p >> 1) & 1, p >> 2; q = (a if u else 1 - a) * (b if v else 1 - b) * (c if w else 1 - c); o0 += q * V[i + u, j + v, k + w, 0]; o1 += q * V[i + u, j + v, k + w, 1]; o2 += q * V[i + u, j + v, k + w, 2]
    L = math.sqrt(o0 * o0 + o1 * o1 + o2 * o2) + 1e-9; return o0 / L, o1 / L, o2 / L


@nb.njit(cache=True, inline='always')
def _rad(R, x, y, z):
    L = math.sqrt(x * x + y * y + z * z) + 1e-9; a = math.acos(min(max(y / L, -1.), 1.)) / math.pi * R.shape[0] - .5; b = math.atan2(x, z) / (2 * math.pi) * R.shape[1] - .5; a = min(max(a, 0.), R.shape[0] - 1.001); i = int(a); j = math.floor(b); f = a - i; g = b - j; j = int(j); W = R.shape[1]; return ((R[i, j % W] * (1 - g) + R[i, (j + 1) % W] * g) * (1 - f) + (R[i + 1, j % W] * (1 - g) + R[i + 1, (j + 1) % W] * g) * f) / L


@nb.njit(cache=True, parallel=True)
def _lic(P, V, lo, h, R, O, step, ns, fr, seed, out):
    for q in nb.prange(P.shape[0]):
        for f in range(len(fr)): out[q, f] = 0
        w = 0.
        for sg in (-1, 1):
            x, y, z = P[q, 0], P[q, 1], P[q, 2]; s = _rad(R, x - O[0], y - O[1], z - O[2]); x, y, z = O[0] + (x - O[0]) * s, O[1] + (y - O[1]) * s, O[2] + (z - O[2]) * s
            for k in range(ns + 1):
                if k or sg > 0:
                    c = .5 + .5 * math.cos(math.pi * k / (ns + 1)); w += c
                    for f in range(len(fr)): out[q, f] += c * noise1(x * fr[f], y * fr[f], z * fr[f], seed + f)
                a, b, c_ = _tri(V, lo, h, x, y, z); x += sg * step * a; y += sg * step * b; z += sg * step * c_; s = _rad(R, x - O[0], y - O[1], z - O[2]); x, y, z = O[0] + (x - O[0]) * s, O[1] + (y - O[1]) * s, O[2] + (z - O[2]) * s
        for f in range(len(fr)): out[q, f] /= w


def lic(fld, P, waves=(.11, .30, .75), length=1.6, seed=0):
    """noise of the given wavelengths (cm) smeared +-length along the flow; unit variance"""
    o = np.empty((len(P), len(waves)), np.float32); st = .07; _lic(np.ascontiguousarray(P, dtype=np.float64), fld.V, fld.lo, fld.h, fld.head.r.astype(np.float64), O, st, int(length / st), 1 / np.array(waves), seed, o); return (o - o.mean(0)) / np.maximum(o.std(0), 1e-6)


def paint(cv, fld, st, sk, rng):
    """draws scalp hair into the arrays of skin.paint(). Returns the per-texel hair cover"""
    d = hairline(cv.X, **st.get('line', {})); i = np.nonzero(cv.head & (d > -1.2))[0]; P = cv.X[i]; L = lic(fld, P, seed=int(rng.integers(1000)), length=st.get('len', 1.8)); f, m, k = L.T; d = d[i]
    lock = np.clip(np.abs(k + .35 * m) / st.get('lock', .85), 0, 1) ** .55; mid = np.clip(np.abs(m) / .8, 0, 1) ** .6; dens = st.get('dens', 1.); thin = st.get('thin', 0.); wet = st.get('wet', 1.)
    a = ss(d + .32 * f + .22 * m + .20 * noise(P * .01, .006, 1, 77), -.05, .52) ; cov = a * np.clip(dens * (1.32 - .22 * (1 - lock) - thin * (.55 + .5 * (1 - lock) + .35 * (f < 0))), 0, 1)
    hc = np.array(COL[st['col']] if isinstance(st['col'], str) else st['col']); g = np.array(st.get('streak', hc)); t = np.clip(.5 + .35 * f * .8 + .25 * m, 0, 1)[:, None]; col = hc * (1 - t * st.get('mix', .25)) + g * t * st.get('mix', .25); col = col * (.42 + .58 * lock * mid ** .5)[:, None] * np.clip(1 + .26 * f, .35, 1.9)[:, None]
    c = sk['c']; c[i] = c[i] * (1 - .5 * a[:, None] * ss(d, -.2, .6)[:, None]) * (1 - cov[:, None]) + col * cov[:, None]
    rel = (.00085 * lock + .00036 * mid + .00012 * f) * st.get('relief', 1.); sk['h'][i] = sk['h'][i] * (1 - a) + a * rel; sk['rough'][i] = sk['rough'][i] * (1 - cov) + cov * ((.30 if wet > .5 else .44) + .10 * (1 - lock) + .03 * f); hair = np.zeros(len(cv.X), np.float32); hair[i] = cov; sk['lock'] = np.zeros(len(cv.X), np.float32); sk['lock'][i] = lock * a
    j = np.zeros(len(cv.X)); j[i] = ss(d, -.75, -.1) * (1 - ss(d, .1, .7)) * .085 * dens; D = np.zeros((len(cv.X), 3)); D[i] = flow(P, cv.nt[i], fld.st); return hair, j, D, hc


# ------------------------------------------------------------------ geometry on the template head
@nb.njit(cache=True)
def _walk(P, V, lo, h, R, O, step, n, out):
    for q in range(P.shape[0]):
        x, y, z = P[q]
        for k in range(n):
            s = _rad(R, x - O[0], y - O[1], z - O[2]); x, y, z = O[0] + (x - O[0]) * s, O[1] + (y - O[1]) * s, O[2] + (z - O[2]) * s; out[q, k, 0] = x; out[q, k, 1] = y; out[q, k, 2] = z
            a, b, c = _tri(V, lo, h, x, y, z); x += step[q] * a; y += step[q] * b; z += step[q] * c


def walk(fld, P, L, n):
    """n points per strand, starting at P, along the flow over a total length L (cm), on the bare head"""
    o = np.empty((len(P), n, 3)); L = np.broadcast_to(np.asarray(L, float), len(P)); _walk(np.ascontiguousarray(P, dtype=np.float64), fld.V, fld.lo, fld.h, fld.head.r.astype(np.float64), O, L / (n - 1), n, o); return o


class Carrier:
    """moves points from the template head to the posed person: foot point on the skin + height along the normal"""
    def __init__(s, head, Y, N): s.h, s.Y, s.N = head, Y, N
    def __call__(s, P, extra=0., bias=None):
        q = P.reshape(-1, 3); L, r, d = s.h.rad(q); hit = s.h.tr.scene.run(np.repeat(O[None], len(q), 0).astype(np.float32), d.astype(np.float32), output=1); t = hit['primID']; bad = t < 0; t = np.where(bad, 0, t); f = s.h.F[t]; b = np.stack([1 - hit['u'] - hit['v'], hit['u'], hit['v']], 1)
        # embree reports the mean of coordinates for the 2nd and 3rd corner: verify with the hit point
        X = s.h.X[f]; p = O + d * hit['tfar'][:, None]; e1, e2, e = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0], p - X[:, 0]; a11, a12, a22, b1, b2 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1), (e * e1).sum(1), (e * e2).sum(1); D = np.maximum(a11 * a22 - a12 * a12, 1e-12); u, v = (a22 * b1 - a12 * b2) / D, (a11 * b2 - a12 * b1) / D; b = np.stack([1 - u - v, u, v], 1)
        n = nrm(np.einsum('ij,ijk->ik', b, s.N[f])); g = np.einsum('ij,ijk->ik', b, s.Y[f]) + n * ((L - r + extra) * .01)[:, None]; 
        if bad.any() and (~bad).sum() > 8:                                                             # rays through the ear openings: similarity transform plus the error of the nearest good points
            from scipy.spatial import cKDTree
            if not hasattr(s, 'sim'):
                f_ = s.h.F; a_, g_ = s.h.X[f_].mean(1), s.Y[f_].mean(1); a0, g0 = a_.mean(0), g_.mean(0); U_, S_, Vt_ = np.linalg.svd((a_ - a0).T @ (g_ - g0)); D_ = np.diag([1, 1, np.sign(np.linalg.det(U_ @ Vt_))]); s.sim = (U_ @ D_ @ Vt_).T, (S_ * np.diag(D_)).sum() / ((a_ - a0) ** 2).sum(), a0, g0
            Rm, k_, a0, g0 = s.sim; M = (q - a0) @ Rm.T * k_ + g0; e_, j_ = cKDTree(q[~bad]).query(q[bad], 6); w_ = 1 / (e_ + .1); w_ /= w_.sum(1, keepdims=True); g[bad] = M[bad] + ((g[~bad] - M[~bad])[j_] * w_[..., None]).sum(1); n[bad] = d[bad] @ Rm.T
        elif bad.any(): g[bad] = np.nan
        return g.reshape(P.shape), n.reshape(P.shape)


def ribbons(C, Nn, width, var, rng, roll=18, bright=None, v0=0., v1=1., bend=.55):
    """strips along the centre lines C (m,k,3) with surface normals Nn; width (m,k). Two triangles per segment, rounded normals"""
    m, k = C.shape[:2]; T = np.gradient(C, axis=1); T = nrm(T); S = nrm(np.cross(T, Nn)); U = np.cross(S, T); a = np.radians(rng.normal(0, roll, m))[:, None, None]; S2 = S * np.cos(a) + U * np.sin(a); U2 = U * np.cos(a) - S * np.sin(a); w = (np.asarray(width) * .5)[..., None]
    P = np.stack([C - S2 * w, C + S2 * w], 2).reshape(-1, 3); N = nrm(np.stack([U2 - S2 * bend, U2 + S2 * bend], 2)).reshape(-1, 3); v = np.broadcast_to(np.linspace(0, 1, k) * (v1 - v0) + v0, (m, k)); UV = np.stack([np.stack([np.broadcast_to(np.asarray(var)[:, None], (m, k)) + .0, v], -1), np.stack([np.broadcast_to(np.asarray(var)[:, None], (m, k)) + 1., v], -1)], 2).reshape(-1, 2)
    i = (np.arange(m)[:, None] * 2 * k + np.arange(k - 1)[None] * 2).ravel(); F = np.concatenate([np.stack([i, i + 1, i + 3], 1), np.stack([i, i + 3, i + 2], 1)]); br = np.repeat(rng.uniform(.75, 1.25, m) if bright is None else bright, 2 * k); return P, N, UV, F, br


def tube(C, r, sides, up=(0, 1, 0), squash=1.):
    """closed tube along C with radii r; UV: x around 0..1, y arc length in metres"""
    C = np.asarray(C, float); k = len(C); T = nrm(np.gradient(C, axis=0)); u = np.asarray(up, float); fr = []
    for t in T: u = u - t * np.dot(u, t); u = u / max(np.linalg.norm(u), 1e-9); fr.append(u)
    U = np.array(fr); W = np.cross(T, U); a = np.arange(sides + 1) / sides * 2 * np.pi; r = np.broadcast_to(r, k); D = U[:, None] * np.cos(a)[None, :, None] + W[:, None] * np.sin(a)[None, :, None] * squash; P = C[:, None] + D * r[:, None, None]; N = nrm(D); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]); UV = np.stack(np.broadcast_arrays(np.arange(sides + 1)[None] / sides, L[:, None]), -1)
    i = (np.arange(k - 1)[:, None] * (sides + 1) + np.arange(sides)[None]).ravel(); j = i + sides + 1; F = np.concatenate([np.stack([i, i + 1, j + 1], 1), np.stack([i, j + 1, j], 1)]); return P.reshape(-1, 3), N.reshape(-1, 3), UV.reshape(-1, 2), F


def lock_texture(W, H, cols, rng):
    """RGBA picture of wet locks: cols columns, root at the top, tip at the bottom. Neutral brightness, alpha = cover"""
    A, C = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32); cw = W / cols
    for c in range(cols):
        kind = c % 5; n = [40, 34, 26, 44, 18][kind]; conv = [.80, .62, .45, .9, .72][kind]; k = 12; t = np.linspace(0, 1, k); X = np.zeros((n, k, 2)); x0 = np.sort(rng.uniform(-.40, .40, n)); mid = rng.uniform(-.10, .10); wig = rng.uniform(-.05, .05, 3)
        for i in range(n):
            e = rng.uniform(.80, 1.0) if kind != 4 else rng.uniform(.55, 1.); s = t * e; x = (x0[i] * (1 - conv * s ** 1.3) + (mid + wig[0] * np.sin(3 * s) + wig[1] * np.sin(7 * s + 1)) * s + .02 * rng.normal() * np.sin(9 * s + i)); X[i, :, 0] = (c + .5 + x * .98) * cw; X[i, :, 1] = s * (H - 6) + 1
        a, b = strokes((H, W), X, np.full(n, k), rng.uniform(2.2, 4.2, n) * W / 768, np.full(n, 1.), rng.uniform(.42, 1.0, n)); m = a > A; C = np.where(m, b, C); A = np.maximum(A, a)
        # body of the lock: a filled core so that it stays solid from afar
        yy, xx = np.mgrid[0:H, 0:int(cw)]; s = (yy / H); w = .40 * (1 - conv * s ** 1.3) * .92; cx = (mid + wig[0] * np.sin(3 * s) + wig[1] * np.sin(7 * s + 1)) * s; q = np.abs((xx + .5) / cw - .5 - cx); core = ss(q, w, w * .72) * ss(s, .97, .55); x0i = int(c * cw); sl = (slice(None), slice(x0i, x0i + int(cw))); f = core * .96; C[sl] = np.where(A[sl] > .25, C[sl], .40); A[sl] = np.maximum(A[sl], f)
    A *= ss(np.arange(H) / H, -.001, .012)[:, None]; g = cv2.GaussianBlur(A * C, (0, 0), 5) / np.maximum(cv2.GaussianBlur(A, (0, 0), 5), 1e-3); C = np.where(A > .02, C, g); return C, A
