"""Eyeballs with a corneal bulge, their texture tile, lashes and what is seen between lips and lids."""
import numpy as np, cv2, mh
from texel import *
B = mh.load_base()
def _quads(g): return B['f'][B['g'] == g]
HE = {s: np.unique(_quads(f'helper-{s}-eye')) for s in 'lr'}
IRIS = dict(brown=((.060, .026, .010), (.13, .062, .022)), dark=((.022, .011, .006), (.045, .022, .010)), blue=((.070, .115, .165), (.20, .27, .32)), grey=((.085, .105, .115), (.21, .235, .24)), green=((.060, .080, .042), (.17, .165, .080)), hazel=((.075, .055, .022), (.19, .135, .055)))
IE = .56                                               # edge of the iris in the texture disc (share of the radius)


def paint_eye(n, col, rng, pupil=.46, red=.3):
    """albedo and roughness tile of n x n texels: pupil, iris, limbus, sclera"""
    y, x = np.mgrid[0:n, 0:n] + .5; x = x / n * 2 - 1; y = y / n * 2 - 1; r = np.hypot(x, y) / .97; a = np.arctan2(y, x); q = r / IE; c0, c1 = map(np.array, IRIS[col]); s = int(rng.integers(1e6)); P = lambda f, g: np.stack([np.cos(a) * f, np.sin(a) * f, q * g], -1).reshape(-1, 3)
    fib = noise(P(5., 1.2), 1, 2, s).reshape(n, n) * .8 + noise(P(11., 2.5), 1, 1, s + 5).reshape(n, n) * .4; t = np.clip(.45 + .55 * fib + .35 * ga(q, .58, .10) - .25 * ss(q, .7, .95), 0, 1)[..., None]; iris = (c0 * (1 - t) + c1 * t) * .72; iris = iris * (1 - .72 * ss(q, .84, .98))[..., None] * (1 - .35 * ss(-y, .0, .5))[..., None]
    pu = ss(q, pupil + .035, pupil - .035)[..., None]; iris = iris * (1 - pu) + .004 * pu
    vein = np.clip(noise(np.stack([x * 6, y * 6, 0 * x], -1).reshape(-1, 3), 1, 3, s + 9).reshape(n, n) * 1.6 - .35, 0, 1) * ss(r, .62, .95); sc = np.array([.44, .395, .355]) * (1 - .10 * ss(r, .6, 1))[..., None]; sc = sc * np.exp(-(red * (vein * .8 + .35 * ss(np.abs(x) * r, .45, .85)))[..., None] * np.array([.12, .95, .85]))
    k = ss(q, 1.05, .95)[..., None]; c = sc * (1 - k) + iris * k; rough = .16 - .10 * ss(q, 1.25, 1.0); return c.astype(np.float32), rough.astype(np.float32)


def ball(V, side, gaze, tile, W, seg=14):
    """V: rest or posed base mesh. gaze: unit vector. tile: (x, y, size) in texels of the slot"""
    p = V[HE[side]]; lo, hi = p.min(0), p.max(0); C = (lo + hi) / 2; R = float(np.median(np.linalg.norm(p - C, axis=1))); g = np.asarray(gaze, float); g /= np.linalg.norm(g); u = np.cross([0, 1., 0], g); u /= np.linalg.norm(u); v = np.cross(g, u)
    th = np.radians([0, 9, 17, 23.5, 29, 38, 50, 64, 82, 100]); ro = np.interp(np.degrees(th), [0, 23.5, 100], [0, IE, 1.]); P, N, T = [C + g * R * 1.052], [g], [(0, 0)]; F = []
    for k in range(1, len(th)):
        for j in range(seg): a = 2 * np.pi * (j + .5 * (k % 2)) / seg; d = np.cos(th[k]) * g + np.sin(th[k]) * (np.cos(a) * u + np.sin(a) * v); q = np.clip(1 - (np.degrees(th[k]) / 27) ** 2, 0, 1); P.append(C + d * R * (1 + .052 * q)); nn = d + (d - g * np.dot(d, g)) * .9 * (q > 0) * np.sqrt(q); N.append(nn / np.linalg.norm(nn)); T.append((np.cos(a) * ro[k], -np.sin(a) * ro[k]))
    ix = lambda k, j: 0 if k == 0 else 1 + (k - 1) * seg + j % seg
    for j in range(seg): F.append((0, ix(1, j), ix(1, j + 1)))
    for k in range(1, len(th) - 1):
        for j in range(seg):
            a, b, c, d = ix(k, j), ix(k, j + 1), ix(k + 1, j), ix(k + 1, j + 1); F += [(a, c, d), (a, d, b)] if k % 2 else [(a, c, b), (b, c, d)]
    P, N, F, T = np.array(P), np.array(N), np.array(F), np.array(T); a = P[F]; w = (np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) * (a.mean(1) - C)).sum(1); F[w < 0] = F[w < 0][:, ::-1]; uv = np.array(tile[:2]) + (T * .97 * .5 + .5) * tile[2]; return P, N, F, uv, C, R


def rim_loops(F, keepq):
    """boundary loops of the visible skin (lips, both lids) as ordered vertex lists"""
    e = np.concatenate([keepq[:, [i, (i + 1) % 4]] for i in range(4)]); s = {(a, b) for a, b in e.tolist()}; b = {a: c for a, c in s if (c, a) not in s}; L = []
    while b:
        a, c = next(iter(b.items())); l = [a]; del b[a]
        while c != l[0] and c in b: l.append(c); c = b.pop(c)
        L.append(np.array(l))
    return L
