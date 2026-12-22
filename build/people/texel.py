"""Texture space tools: which surface point lies under each texel of a figure's slot, 3D noise, height -> normal map, strokes."""
import numpy as np, numba as nb, math, cv2
from scipy.ndimage import distance_transform_edt


@nb.njit(cache=True)
def _ras(uv, F, W, H, T, B):
    e = -1e-4
    for t in range(F.shape[0]):
        a, b, c = F[t]; x0, y0 = uv[a]; x1, y1 = uv[b]; x2, y2 = uv[c]; d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 1e-9: continue
        for y in range(max(int(min(y0, y1, y2) - .5), 0), min(int(max(y0, y1, y2) + .5), H - 1) + 1):
            for x in range(max(int(min(x0, x1, x2) - .5), 0), min(int(max(x0, x1, x2) + .5), W - 1) + 1):
                px, py = x + .5, y + .5; l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / d; l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / d; l0 = 1 - l1 - l2
                if l0 >= e and l1 >= e and l2 >= e: T[y, x] = t; B[y, x, 0] = l0; B[y, x, 1] = l1; B[y, x, 2] = l2


class TexMap:
    """texel -> triangle and barycentric weights for one layout; arrays below are flat over the valid texels"""
    def __init__(s, topo, scale=1.):
        s.k = scale; s.W, s.H = int(round(topo.W * scale)), int(round(topo.H * scale)); T = np.full((s.H, s.W), -1, np.int32); B = np.zeros((s.H, s.W, 3), np.float32); _ras(topo.wuv * scale, topo.WF, s.W, s.H, T, B)
        s.ok = T >= 0; s.t = T[s.ok]; s.b = B[s.ok]; s.F = topo.F[s.t]; s.WFt = topo.WF[s.t]; s.name = topo.fname[s.t]; s.near = distance_transform_edt(~s.ok, return_distances=False, return_indices=True); s.yx = np.stack(np.nonzero(s.ok), 1); s.uvtri = topo.wuv[topo.WF[s.t]] * scale
    def at(s, A): return np.einsum('ij,ij...->i...', s.b, A[s.F])                       # per-vertex array -> texels
    def atw(s, A): return np.einsum('ij,ij...->i...', s.b, A[s.WFt])                    # per-wedge array -> texels
    def image(s, a, fill=True):
        o = np.zeros((s.H, s.W) + a.shape[1:], np.float32); o[s.ok] = a; return o[s.near[0], s.near[1]] if fill else o
    def jac(s, P):
        """derivatives of position with respect to texel x and y, per texel (constant per triangle)"""
        p = P[s.F]; e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]; d1, d2 = s.uvtri[:, 1] - s.uvtri[:, 0], s.uvtri[:, 2] - s.uvtri[:, 0]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-9, 1e-9, det)[:, None]
        return (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det
    def normal(s, h, P):
        """tangent-space normals (x right, y down in the picture) of a height field h (metres, image) on the surface P.
        three.js uses the gradients of u and v as frame, scaled by the longer one"""
        px, py = s.jac(P); E, F_, G = (px * px).sum(1), (px * py).sum(1), (py * py).sum(1); D = np.maximum(E * G - F_ * F_, 1e-14); gx, gy = np.sqrt(G / D), np.sqrt(E / D); m = np.maximum(gx, gy)
        hx = cv2.Sobel(h, cv2.CV_32F, 1, 0, ksize=3, scale=1 / 8, borderType=cv2.BORDER_REPLICATE)[s.ok]; hy = cv2.Sobel(h, cv2.CV_32F, 0, 1, ksize=3, scale=1 / 8, borderType=cv2.BORDER_REPLICATE)[s.ok]
        n = np.stack([-hx * m, -hy * m, np.ones_like(hx)], 1); return n / np.linalg.norm(n, axis=1, keepdims=True)
    def density(s, P): px, py = s.jac(P); return np.sqrt(np.maximum(np.linalg.norm(np.cross(px, py), axis=1), 1e-14))        # metres per texel


@nb.njit(cache=True, inline='always')
def _h(i, j, k, s):
    n = (i * 374761393 + j * 668265263 + k * 2147483647 + s * 1274126177) & 0xffffffff; n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff; n = ((n ^ (n >> 15)) * 2246822519) & 0xffffffff; return ((n ^ (n >> 16)) & 0xffffff) / 16777215.0 * 2 - 1


@nb.njit(cache=True, inline='always')
def noise1(x, y, z, s):
    i, j, k = math.floor(x), math.floor(y), math.floor(z); f, g, h = x - i, y - j, z - k; i = int(i); j = int(j); k = int(k); u, v, w = f * f * (3 - 2 * f), g * g * (3 - 2 * g), h * h * (3 - 2 * h)
    a = (_h(i, j, k, s) * (1 - u) + _h(i + 1, j, k, s) * u) * (1 - v) + (_h(i, j + 1, k, s) * (1 - u) + _h(i + 1, j + 1, k, s) * u) * v
    b = (_h(i, j, k + 1, s) * (1 - u) + _h(i + 1, j, k + 1, s) * u) * (1 - v) + (_h(i, j + 1, k + 1, s) * (1 - u) + _h(i + 1, j + 1, k + 1, s) * u) * v
    return a * (1 - w) + b * w


@nb.njit(cache=True)
def _noise(P, f, o, s, out):
    for q in range(P.shape[0]):
        a, w, r, x, y, z = 1., 0., 0., P[q, 0] * f, P[q, 1] * f, P[q, 2] * f
        for k in range(o): r += a * noise1(x, y, z, s + k); w += a * a; a *= .55; x, y, z = 2.03 * (x * .8 + z * .6) + 5.1, 2.03 * y + 3.7, 2.03 * (-x * .6 + z * .8) + 1.3
        out[q] = r / math.sqrt(w)


def noise(P, wave, oct=1, seed=0):
    """value noise, wave = wavelength in metres, about -1..1 (sd 0.35)"""
    o = np.empty(len(P)); _noise(np.ascontiguousarray(P, dtype=np.float64), 1 / wave, oct, seed, o); return o


def ss(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def ga(x, c, s): return np.exp(-((x - c) / s) ** 2)


@nb.njit(cache=True)
def _strokes(X, n, wid, alp, col, A, C, O):
    """thin antialiased polylines: X (m,k,2) texel points, n used points, widths, opacities, brightness -> max-blended coverage"""
    H, W = A.shape
    for q in range(X.shape[0]):
        for i in range(n[q] - 1):
            x0, y0, x1, y1 = X[q, i, 0], X[q, i, 1], X[q, i + 1, 0], X[q, i + 1, 1]; dx, dy = x1 - x0, y1 - y0; L2 = dx * dx + dy * dy + 1e-9
            t0, t1 = i / (n[q] - 1), (i + 1) / (n[q] - 1); R = wid[q] * .5 + 1.
            for y in range(max(int(min(y0, y1) - R), 0), min(int(max(y0, y1) + R) + 1, H)):
                for x in range(max(int(min(x0, x1) - R), 0), min(int(max(x0, x1) + R) + 1, W)):
                    px, py = x + .5 - x0, y + .5 - y0; t = min(max((px * dx + py * dy) / L2, 0.), 1.); d = math.sqrt((px - t * dx) ** 2 + (py - t * dy) ** 2); s = t0 + (t1 - t0) * t; w = wid[q] * (1 - .55 * s * s); c = min(max(w * .5 + .5 - d, 0.), min(w, 1.)) * alp[q] * (1 - .5 * s ** 3)
                    if c > A[y, x]: C[y, x] = col[q]
                    A[y, x] = A[y, x] + c * (1 - A[y, x]) if O else max(A[y, x], c)


def strokes(shape, X, n, wid, alp, col, over=True):
    A = np.zeros(shape, np.float64); C = np.zeros(shape, np.float64); _strokes(np.asarray(X, np.float64), np.asarray(n, np.int64), np.asarray(wid, np.float64), np.asarray(alp, np.float64), np.asarray(col, np.float64), A, C, over); return A.astype(np.float32), C.astype(np.float32)


@nb.njit(cache=True)
def _bil(A, x, y, o):
    H, W = A.shape
    for q in range(len(x)):
        a = min(max(x[q], 0.), W - 1.001); b = min(max(y[q], 0.), H - 1.001); i = int(a); j = int(b); a -= i; b -= j; o[q] = (A[j, i] * (1 - a) + A[j, i + 1] * a) * (1 - b) + (A[j + 1, i] * (1 - a) + A[j + 1, i + 1] * a) * b


def bil(A, x, y):
    """bilinear lookup in a 2D array at pixel positions (0 = centre of the first pixel)"""
    o = np.empty(len(x)); _bil(np.ascontiguousarray(A, dtype=np.float64), np.asarray(x, np.float64), np.asarray(y, np.float64), o); return o
