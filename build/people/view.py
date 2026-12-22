"""Quick software renderer for checking the figures: numba rasteriser (alpha test, 2x2 supersampling), embree shadows and
occlusion, warm floodlight + blue sky like the courtyard. Meshes are dicts: V, F, and optionally N, UV, C (linear rgb),
tex (H,W,3|4 linear float), nrm (H,W,3 0..1), orm (H,W,3), rough, kind ('skin'|'hair'|'cloth'|'eye')."""
import numpy as np, numba as nb, cv2, math
from embreex import rtcore_scene as rtcs
from embreex.mesh_construction import TriangleMesh


def vnormals(V, F):
    a = V[F]; n = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); N = np.zeros_like(V)
    for i in range(3): np.add.at(N, F[:, i], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


@nb.njit(cache=True, fastmath=True)
def raster(P, F, UV, A, cut, mid, Z, ID, B, soft):
    """P: screen x, y, 1/w. Z holds the largest 1/w so far."""
    H, W = Z.shape; ah, aw = A.shape
    for t in range(F.shape[0]):
        a, b, c = F[t, 0], F[t, 1], F[t, 2]
        x0, y0, w0 = P[a]; x1, y1, w1 = P[b]; x2, y2, w2 = P[c]
        if w0 <= 0 or w1 <= 0 or w2 <= 0: continue
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(d) < 1e-12: continue
        xa = max(int(math.floor(min(x0, x1, x2) - .5)), 0); xb = min(int(math.ceil(max(x0, x1, x2) + .5)), W - 1)
        ya = max(int(math.floor(min(y0, y1, y2) - .5)), 0); yb = min(int(math.ceil(max(y0, y1, y2) + .5)), H - 1)
        for y in range(ya, yb + 1):
            for x in range(xa, xb + 1):
                px, py = x + .5, y + .5
                l1 = ((px - x0) * (y2 - y0) - (x2 - x0) * (py - y0)) / d; l2 = ((x1 - x0) * (py - y0) - (px - x0) * (y1 - y0)) / d; l0 = 1 - l1 - l2
                if l0 < -1e-6 or l1 < -1e-6 or l2 < -1e-6: continue
                w = l0 * w0 + l1 * w1 + l2 * w2
                if w <= Z[y, x]: continue
                b0, b1, b2 = l0 * w0 / w, l1 * w1 / w, l2 * w2 / w
                if cut > 0:
                    u = b0 * UV[a, 0] + b1 * UV[b, 0] + b2 * UV[c, 0]; v = b0 * UV[a, 1] + b1 * UV[b, 1] + b2 * UV[c, 1]
                    fx = (u - math.floor(u)) * aw - .5; fy = (v - math.floor(v)) * ah - .5; ix = int(math.floor(fx)); iy = int(math.floor(fy)); fx -= ix; fy -= iy
                    al = (A[iy % ah, ix % aw] * (1 - fx) + A[iy % ah, (ix + 1) % aw] * fx) * (1 - fy) + (A[(iy + 1) % ah, ix % aw] * (1 - fx) + A[(iy + 1) % ah, (ix + 1) % aw] * fx) * fy
                    th = cut
                    if soft: th = .12 + .76 * ((((x & 1) * 2 + (y & 1) * 3) & 3) + .5) / 4
                    if al < th: continue
                Z[y, x] = w; ID[y, x, 0] = mid; ID[y, x, 1] = t; B[y, x, 0] = b0; B[y, x, 1] = b1; B[y, x, 2] = b2


def sample(T, uv):
    h, w = T.shape[:2]; x = (uv[:, 0] % 1) * w - .5; y = (uv[:, 1] % 1) * h - .5; i = np.floor(x).astype(int); j = np.floor(y).astype(int); fx = (x - i)[:, None]; fy = (y - j)[:, None]
    g = lambda a, b: T[b % h, a % w]
    return ((g(i, j) * (1 - fx) + g(i + 1, j) * fx) * (1 - fy) + (g(i, j + 1) * (1 - fx) + g(i + 1, j + 1) * fx) * fy).astype(np.float32)


class Tracer:
    def __init__(s, Vs, Fs):
        s.scene = rtcs.EmbreeScene(); o = 0; V = []; F = []
        for v, f in zip(Vs, Fs): V.append(v); F.append(f + o); o += len(v)
        s.mesh = TriangleMesh(s.scene, np.concatenate(V).astype(np.float32), np.concatenate(F).astype(np.int32))

    def blocked(s, o, d, far=1e6):
        r = s.scene.run(o.astype(np.float32), d.astype(np.float32), dists=np.full(len(o), far, np.float32), query='OCCLUDED'); return r != -1


def hemi(n, k, rng):
    """k cosine-weighted directions around each normal"""
    u = rng.random((len(n), k)); v = rng.random((len(n), k)) * 2 * np.pi; r = np.sqrt(u); a = np.where(np.abs(n[:, :1]) < .7, [[1., 0, 0]], [[0, 1., 0]]); t = np.cross(n, a); t /= np.linalg.norm(t, axis=1, keepdims=True); b = np.cross(n, t)
    return (r * np.cos(v))[..., None] * t[:, None] + (r * np.sin(v))[..., None] * b[:, None] + np.sqrt(1 - u)[..., None] * n[:, None]


def ggx(N, V, L, rough, f0):
    H = V + L; H /= np.linalg.norm(H, axis=1, keepdims=True); a2 = np.maximum(rough, .03) ** 4; nh = np.clip((N * H).sum(1), 0, 1); nl = np.clip((N * L).sum(1), 0, 1); nv = np.clip((N * V).sum(1), 1e-3, 1); vh = np.clip((V * H).sum(1), 0, 1)
    D = a2 / (np.pi * (nh * nh * (a2 - 1) + 1) ** 2); k = a2 ** .5; G = .5 / np.maximum(nl * np.sqrt(nv * nv * (1 - a2) + a2) + nv * np.sqrt(nl * nl * (1 - a2) + a2), 1e-4)
    return D * G * (f0 + (1 - f0) * (1 - vh) ** 5) * nl


def render(meshes, eye, look, fov=20, w=480, h=480, key=(-.55, .45, .7), keycol=(3.6, 2.7, 1.6), sky=(.10, .16, .34), fill=(.35, .26, .17), ss=2, ao=6, exposure=1., bg=(.03, .05, .12), shadows=True, plane=None, up=(0, 1, 0), soft=True):
    W, H = w * ss, h * ss; eye = np.asarray(eye, float); f = np.asarray(look, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); s = .5 * H / math.tan(math.radians(fov) / 2)
    Z = np.zeros((H, W)); ID = np.full((H, W, 2), -1, np.int32); B = np.zeros((H, W, 3), np.float32); one = np.ones((2, 2), np.float32)
    for i, m in enumerate(meshes):
        q = m['V'] - eye; d = q @ f; iw = np.where(d > .02, 1 / np.maximum(d, .02), -1); P = np.stack([W / 2 + (q @ r) * iw * s, H / 2 - (q @ u) * iw * s, iw], 1); T = m.get('tex'); cut = m.get('cut', .5) if T is not None and T.shape[2] == 4 else 0.
        raster(P, m['F'].astype(np.int64), np.asarray(m.get('UV', np.zeros((len(P), 2))), float), np.ascontiguousarray(T[..., 3]).astype(np.float32) if cut else one, cut, i, Z, ID, B, soft)
    hit = ID[..., 0] >= 0; img = np.empty((H, W, 3)); img[:] = bg
    solid = [m for m in meshes if not m.get('ghost')]; tr = Tracer([m['V'] for m in solid], [m['F'] for m in solid]) if (shadows or ao) and solid else None; K = np.asarray(key, float); K /= np.linalg.norm(K); rng = np.random.default_rng(1)
    for i, m in enumerate(meshes):
        k = ID[..., 0] == i
        if not k.any(): continue
        t = ID[..., 1][k]; b = B[k]; F = m['F'][t]; N = m.get('N'); N = vnormals(m['V'], m['F']) if N is None else N; g = lambda a: np.einsum('ij,ijk->ik', b, a[F])
        p = g(m['V']); n = g(N); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); V = eye - p; V /= np.linalg.norm(V, axis=1, keepdims=True); tri = m['V'][F]; gn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); gn /= np.maximum(np.linalg.norm(gn, axis=1, keepdims=True), 1e-12)
        flip = np.sign((gn * V).sum(1))[:, None]; flip[flip == 0] = 1
        if m.get('double'): n = n * np.where((n * V).sum(1, keepdims=True) < 0, -1, 1)
        alb = np.ones((len(p), 3), np.float32) * np.asarray(m.get('albedo', (1, 1, 1)), np.float32)
        if m.get('C') is not None: alb = alb * g(m['C'][:, :3])
        rough = np.full(len(p), m.get('rough', .5)); occ = np.ones(len(p)); thin = np.zeros(len(p))
        if m.get('UV') is not None:
            uv = g(m['UV'])
            if m.get('tex') is not None: alb = alb * sample(m['tex'][..., :3], uv)
            if m.get('orm') is not None: o = sample(m['orm'], uv); occ = o[:, 0]; rough = o[:, 1] * m.get('rs', 1.); thin = o[:, 2]
            if m.get('nrm') is not None:
                U = m['UV'][F]; e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]; d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]
                T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det; Bt = (e2 * d1[:, :1] - e1 * d2[:, :1]) / det; sc = np.maximum(np.maximum(np.linalg.norm(T, axis=1), np.linalg.norm(Bt, axis=1)), 1e-9)[:, None]
                T = T / sc; Bt = Bt / sc; T -= n * (T * n).sum(1, keepdims=True); Bt -= n * (Bt * n).sum(1, keepdims=True); q = sample(m['nrm'], uv) * 2 - 1; q[:, :2] *= m.get('ns', 1.); n = T * q[:, :1] + Bt * q[:, 1:2] + n * q[:, 2:]; n /= np.linalg.norm(n, axis=1, keepdims=True)
        gn = gn * flip; o = p + gn * .0025; vis = np.ones(len(p)); nl = (n * K).sum(1)
        if shadows and tr: s_ = (gn * K).sum(1) > 0; vis = np.zeros(len(p)); j = rng.normal(0, .02, (s_.sum(), 3)); L = K + j; L /= np.linalg.norm(L, axis=1, keepdims=True); vis[s_] = ~tr.blocked(o[s_], L); vis = np.where(s_, vis, 0)
        a = np.ones(len(p)); bent = np.zeros_like(p)
        if ao and tr: dd = hemi(gn, ao, rng); oo = np.repeat(o, ao, 0); free = ~tr.blocked(oo, dd.reshape(-1, 3)); free = free.reshape(-1, ao); a = free.mean(1)
        skin = m.get('kind') == 'skin'; wrap = np.array([.34, .14, .09]) if skin else np.zeros(3)
        dif = np.clip((nl[:, None] + wrap) / (1 + wrap), 0, None) ** (1 + wrap * .6); dif = dif * np.where(nl[:, None] > 0, vis[:, None], np.clip(1 + nl[:, None] / np.maximum(wrap, 1e-3), 0, 1) * .55)
        up_ = .5 + .5 * n[:, 1:2]; amb = np.asarray(sky) * up_ + np.asarray(fill) * (1 - .6 * up_); col = alb * (np.asarray(keycol) * dif / np.pi * 1. + amb * (a * occ)[:, None])
        f0 = m.get('f0', .046 if m.get('kind') == 'hair' else .028); sp = ggx(n, V, np.broadcast_to(K, n.shape), rough, f0) * vis; col = col + (np.asarray(keycol) * sp[:, None]) * m.get('spec', 1.)
        R = 2 * (n * V).sum(1, keepdims=True) * n - V; fr = f0 + (1 - f0) * (1 - np.clip((n * V).sum(1), 0, 1)) ** 5 * (1 - rough) ** 1.5; env = np.asarray(sky) * np.clip(.5 + R[:, 1:2], 0, 1) * 1.6 + np.asarray(fill) * .8; col = col + env * (fr * a * occ)[:, None]
        for lp, lc, lr in m.get('lamps', ()): pass
        img[k] = col
    img = img * exposure; img = np.clip((img * (2.51 * img + .03)) / (img * (2.43 * img + .59) + .14), 0, 1); img = cv2.resize(img.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)
    return (np.clip(np.where(img <= .0031308, img * 12.92, 1.055 * np.maximum(img, 1e-8) ** (1 / 2.4) - .055), 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1]


def lin(img): x = img.astype(np.float32) / 255; return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4).astype(np.float32)
def srgb(x): x = np.clip(x, 0, 1); return np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-8) ** (1 / 2.4) - .055)
def load(p, flip=True):
    """texture as linear float, v axis upwards like OBJ when flip"""
    im = cv2.imread(p, -1)
    if im.ndim == 2: im = np.repeat(im[..., None], 3, 2)
    c = lin(im[..., 2::-1]); o = np.concatenate([c, im[..., 3:4].astype(np.float32) / 255], 2) if im.shape[2] == 4 else c; return o[::-1] if flip else o
def sheet(I, cols): 
    I = list(I); 
    while len(I) % cols: I.append(np.zeros_like(I[0]))
    return np.vstack([np.hstack(I[i:i + cols]) for i in range(0, len(I), cols)])
