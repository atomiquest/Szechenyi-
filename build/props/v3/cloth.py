"""Cloth: extended position-based dynamics in numba. Bars (capsules), boxes, floor, self-collision. Results are cached."""
from kit import *
import hashlib, inspect, subprocess, tempfile
CACHE = os.path.join(H, 'cache'); os.makedirs(CACHE, exist_ok=True)
@njit(cache=True, fastmath=True)
def _collide(p, x, cap, box, floor, th, mu):
    for i in range(len(p)):
        for c in range(len(cap)):
            ax, ay, az, bx, by, bz, r = cap[c]; dx = bx - ax; dy = by - ay; dz = bz - az; l2 = dx * dx + dy * dy + dz * dz + 1e-12; t = min(1., max(0., ((p[i, 0] - ax) * dx + (p[i, 1] - ay) * dy + (p[i, 2] - az) * dz) / l2)); nx = p[i, 0] - ax - t * dx; ny = p[i, 1] - ay - t * dy; nz = p[i, 2] - az - t * dz; d = math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12; R = r + th
            if d < R:
                nx /= d; ny /= d; nz /= d; q = R - d; p[i, 0] += nx * q; p[i, 1] += ny * q; p[i, 2] += nz * q; _fric(p, x, i, nx, ny, nz, q, mu)
        for c in range(len(box)):
            b = box[c]; vx = p[i, 0] - b[0]; vy = p[i, 1] - b[1]; vz = p[i, 2] - b[2]; q0 = vx * b[6] + vy * b[9] + vz * b[12]; q1 = vx * b[7] + vy * b[10] + vz * b[13]; q2 = vx * b[8] + vy * b[11] + vz * b[14]
            r = b[15] + th; e0 = abs(q0) - (b[3] - b[15]); e1 = abs(q1) - (b[4] - b[15]); e2 = abs(q2) - (b[5] - b[15]); m0 = max(e0, 0.); m1 = max(e1, 0.); m2 = max(e2, 0.); out = math.sqrt(m0 * m0 + m1 * m1 + m2 * m2); s = out + min(max(e0, max(e1, e2)), 0.)
            if s < r:
                if out > 1e-9: g0 = m0 / out * (1 if q0 > 0 else -1); g1 = m1 / out * (1 if q1 > 0 else -1); g2 = m2 / out * (1 if q2 > 0 else -1)
                else:
                    g0 = g1 = g2 = 0.
                    if e0 >= e1 and e0 >= e2: g0 = 1. if q0 > 0 else -1.
                    elif e1 >= e2: g1 = 1. if q1 > 0 else -1.
                    else: g2 = 1. if q2 > 0 else -1.
                nx = g0 * b[6] + g1 * b[7] + g2 * b[8]; ny = g0 * b[9] + g1 * b[10] + g2 * b[11]; nz = g0 * b[12] + g1 * b[13] + g2 * b[14]; q = r - s; p[i, 0] += nx * q; p[i, 1] += ny * q; p[i, 2] += nz * q; _fric(p, x, i, nx, ny, nz, q, mu)
        if p[i, 1] < floor + th: q = floor + th - p[i, 1]; p[i, 1] += q; _fric(p, x, i, 0., 1., 0., q, mu)
@njit(cache=True, fastmath=True)
def _fric(p, x, i, nx, ny, nz, q, mu):
    dx = p[i, 0] - x[i, 0]; dy = p[i, 1] - x[i, 1]; dz = p[i, 2] - x[i, 2]; k = dx * nx + dy * ny + dz * nz; dx -= k * nx; dy -= k * ny; dz -= k * nz; l = math.sqrt(dx * dx + dy * dy + dz * dz)
    if l > 1e-12: s = min(1., mu * q / l + .02) if q < l else min(1., mu); p[i, 0] -= dx * s; p[i, 1] -= dy * s; p[i, 2] -= dz * s
@njit(cache=True, fastmath=True)
def _self(p, x, w, rest, R, head, nxt, lo, n):
    head[:] = -1; inv = 1 / R
    for i in range(len(p)):
        a = int((p[i, 0] - lo[0]) * inv); b = int((p[i, 1] - lo[1]) * inv); c = int((p[i, 2] - lo[2]) * inv); h = ((a * 73856093) ^ (b * 19349663) ^ (c * 83492791)) & (n - 1); nxt[i] = head[h]; head[h] = i
    for i in range(len(p)):
        a = int((p[i, 0] - lo[0]) * inv); b = int((p[i, 1] - lo[1]) * inv); c = int((p[i, 2] - lo[2]) * inv)
        for da in range(-1, 2):
            for db in range(-1, 2):
                for dc in range(-1, 2):
                    j = head[(((a + da) * 73856093) ^ ((b + db) * 19349663) ^ ((c + dc) * 83492791)) & (n - 1)]
                    while j >= 0:
                        if j > i:
                            dx = p[i, 0] - p[j, 0]; dy = p[i, 1] - p[j, 1]; dz = p[i, 2] - p[j, 2]; d2 = dx * dx + dy * dy + dz * dz
                            if d2 < R * R and d2 > 1e-14:
                                rx = rest[i, 0] - rest[j, 0]; ry = rest[i, 1] - rest[j, 1]; rz = rest[i, 2] - rest[j, 2]; r2 = rx * rx + ry * ry + rz * rz
                                if r2 > R * R * 1.05:
                                    d = math.sqrt(d2); ws = w[i] + w[j]
                                    if ws > 0:
                                        s = (R - d) / d / ws * .8; p[i, 0] += dx * s * w[i]; p[i, 1] += dy * s * w[i]; p[i, 2] += dz * s * w[i]; p[j, 0] -= dx * s * w[j]; p[j, 1] -= dy * s * w[j]; p[j, 2] -= dz * s * w[j]
                                        # layers in contact stick a little
                                        for k in range(3): m = ((p[i, k] - x[i, k]) - (p[j, k] - x[j, k])) * .15 / ws; p[i, k] -= m * w[i]; p[j, k] += m * w[j]
                        j = nxt[j]
@njit(cache=True, fastmath=True)
def _run(x, w, rest, E, L, comp, cap, box, floor, th, mu, R, steps, dt, damp, wind, grav):
    v = np.zeros_like(x); p = x.copy(); n = 1
    while n < 2 * len(x): n *= 2
    head = np.empty(n, np.int64); nxt = np.empty(len(x), np.int64); lo = np.array([-50., -50., -50.])
    for s in range(steps):
        ease = min(1., s / (steps * .25)); k = damp if s < steps * .8 else damp * 4
        for i in range(len(x)):
            if w[i] > 0:
                v[i, 1] -= grav * dt; v[i, 2] += wind * math.sin(s * .004 + x[i, 0] * 5 + x[i, 1] * 3) * dt * (1 - ease)
                for q in range(3): v[i, q] *= (1 - k * dt)
            for q in range(3): p[i, q] = x[i, q] + v[i, q] * dt * (1 if w[i] > 0 else 0)
        for e in range(len(E)):
            i = E[e, 0]; j = E[e, 1]; dx = p[i, 0] - p[j, 0]; dy = p[i, 1] - p[j, 1]; dz = p[i, 2] - p[j, 2]; d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12; ws = w[i] + w[j]
            if ws == 0: continue
            c = d - L[e]; a = comp[e] / (dt * dt); lam = -c / (ws + a) / d; p[i, 0] += dx * lam * w[i]; p[i, 1] += dy * lam * w[i]; p[i, 2] += dz * lam * w[i]; p[j, 0] -= dx * lam * w[j]; p[j, 1] -= dy * lam * w[j]; p[j, 2] -= dz * lam * w[j]
        if R > 0 and s % 3 == 0: _self(p, x, w, rest, R, head, nxt, lo, n)
        _collide(p, x, cap, box, floor, th, mu)
        for i in range(len(x)):
            if w[i] == 0: p[i] = x[i]; continue
            m = 0.
            for q in range(3): v[i, q] = (p[i, q] - x[i, q]) / dt; m += v[i, q] * v[i, q]
            if m > 9.: f = 3. / math.sqrt(m); v[i, 0] *= f; v[i, 1] *= f; v[i, 2] *= f; p[i, 0] = x[i, 0] + v[i, 0] * dt; p[i, 1] = x[i, 1] + v[i, 1] * dt; p[i, 2] = x[i, 2] + v[i, 2] * dt
            for q in range(3): x[i, q] = p[i, q]
    return x
def boxc(c, hs, R=None, r=.008): R = np.eye(3) if R is None else R; return [*c, *hs, *np.asarray(R).ravel(), r]
def edges(F): e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); return np.unique(e, axis=0)
def bends(F):
    d = {}; out = []
    for t in F.tolist():
        for i in range(3):
            k = (min(t[i], t[(i + 1) % 3]), max(t[i], t[(i + 1) % 3])); o = t[(i + 2) % 3]
            if k in d: out.append((d.pop(k), o))
            else: d[k] = o
    return np.array(out)
def simulate(X, F, rest, pins=(), caps=(), boxes=(), floor=-1e9, seconds=3.2, stretch=2e-7, bend=2.5e-4, th=.006, mu=.6, self_r=.013, dt=1 / 720., damp=1.2, wind=.5, seed=0, grav=9.8):
    """X start positions, rest = rest shape (n,3) that fixes the lengths"""
    X = np.asarray(X, float).copy(); rest = np.asarray(rest, float); E = edges(F); B = bends(F); rng = np.random.default_rng(seed); A = np.concatenate([E, B]); L = np.linalg.norm(rest[A[:, 0]] - rest[A[:, 1]], axis=1); c = np.concatenate([np.full(len(E), stretch), np.full(len(B), bend)]); o = rng.permutation(len(A)); m = np.zeros(len(X)); a = np.linalg.norm(np.cross(rest[F[:, 1]] - rest[F[:, 0]], rest[F[:, 2]] - rest[F[:, 0]]), axis=1) / 6; [np.add.at(m, F[:, k], a) for k in range(3)]
    w = 1 / np.maximum(m / m.mean(), .3); w[list(pins)] = 0
    return _run(X, w, rest, A[o].astype(np.int64), L[o], c[o], np.array(caps, float).reshape(-1, 7), np.array(boxes, float).reshape(-1, 16), float(floor), th, mu, self_r, int(seconds / dt), dt, damp, wind, grav)
def grid(nx, ny):
    i, j = np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij'); k = lambda a, b: a * ny + b; f = []
    for a in range(nx - 1):
        for b in range(ny - 1): q = (k(a, b), k(a + 1, b), k(a + 1, b + 1), k(a, b + 1)); f += [(q[0], q[1], q[2]), (q[0], q[2], q[3])] if (a + b) % 2 else [(q[0], q[1], q[3]), (q[1], q[2], q[3])]
    return i.ravel() / (nx - 1), j.ravel() / (ny - 1), np.array(f)
def simplify(V, N, F, target):
    with tempfile.TemporaryDirectory() as d:
        open(d + '/a', 'wb').write(V.astype('<f4').tobytes() + N.astype('<f4').tobytes() + F.astype('<u4').tobytes()); subprocess.run(['node', H + '/simp.mjs', d + '/a', d + '/b', str(len(V)), str(len(F)), str(target)], check=True, capture_output=True); G = np.fromfile(d + '/b', '<u4').reshape(-1, 3)
    return G.astype(np.int64)
def cached(fn):
    """memoise a simulation by its source, arguments and the solver source"""
    core = ''.join(inspect.getsource(f) for f in (simulate, grid)) + 'v3'
    def g(*a, **k):
        key = hashlib.md5((core + inspect.getsource(fn) + repr(a) + repr(sorted(k.items()))).encode()).hexdigest()[:16]; p = '%s/%s_%s.npz' % (CACHE, fn.__name__, key)
        if os.path.exists(p): d = np.load(p); return d['V'], d['F'], d['U']
        V, F, U = fn(*a, **k); np.savez_compressed(p, V=V, F=F, U=U); return V, F, U
    return g
@cached
def towel_over(bar, W, Ln, front, squeeze=.8, nx=34, ny=66, seed=0, waves=2.3, r=.0135, skew=0., other=()):
    """towel laid over a round bar along x at (0, bar y, 0): `front` = share of the length that hangs in front (+z)"""
    u, v, F = grid(nx, ny); rng = np.random.default_rng(seed); s = (v - (1 - front)) * Ln; rest = np.stack([(u - .5) * W, 0 * u, s], 1)
    x = (u - .5) * W * squeeze; y = bar + r + .010 + .5 * W * math.sqrt(max(0, 1 - squeeze ** 2)) / waves * .62 * (1 + np.sin(2 * math.pi * waves * u + rng.uniform(0, 6))) * (.8 + .4 * noise(np.stack([u * 3, v * 2, 0 * u], 1), 1., seed)); X = np.stack([x + skew * s, y, s * .995], 1)
    X = simulate(X, F, rest, caps=[(-3, bar, 0, 3, bar, 0, r), *other], seed=seed, seconds=3.0, bend=1.6e-4); return X, F, np.stack([rest[:, 0], rest[:, 2]], 1)
@cached
def towel_hook(y, W, Ln, at=.5, nx=40, ny=60, seed=0, gather=.05, bar=None):
    """towel hung on a hook by one spot of its upper edge"""
    u, v, F = grid(nx, ny); rng = np.random.default_rng(seed); rest = np.stack([(u - at) * W, -v * Ln, 0 * u], 1); a = np.abs(u - at) * W; X = np.stack([(u - at) * W * .55, y - v * Ln * .97 - a * .55, .02 + .055 * np.sin(u * 19 + rng.uniform(0, 6)) * (.4 + v) + .03 * noise(np.stack([u * 4, v * 3, 0 * u], 1), 1., seed)], 1)
    pin = np.where((v == 0) & (np.abs(u - at) * W < gather))[0]; X[pin] = np.stack([(u[pin] - at) * W * .35, np.full(len(pin), y), .012 + .012 * (np.arange(len(pin)) % 2)], 1)
    X = simulate(X, F, rest, pins=pin, caps=[(-3, y - .03, -.004, 3, y - .03, -.004, .013)] if bar else (), seed=seed, seconds=3.4, bend=1.2e-4, wind=.8); return X, F, rest[:, :2]
def robe_mesh(h=.021, L=1.18, wide=1.):
    """bathrobe in rest shape, open in front: neck at the origin, sleeves hanging outwards"""
    from vol import cone, smin; from skimage.measure import marching_cubes
    lo = np.array([-24 * h * 1.35, -L - .10, -.30]); n = np.array([int(round(2 * 24 * 1.35)), int((L + .22) / h), int(.62 / h)]) ; n[0] += n[0] % 2; lo[0] = -n[0] / 2 * h; ax = [lo[i] + h * np.arange(n[i] + 1) for i in range(3)]; P = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3); x, y, z = P.T
    a = np.interp(-y, [0, .06, .14, .35, .70, L + .1], [.075, .17, .215, .245, .275, .330]) * wide; b = np.interp(-y, [0, .06, .14, .35, .70, L + .1], [.062, .085, .105, .135, .150, .175]) * wide; q = np.hypot(x / a, z / b); d = (q - 1) * np.minimum(a, b) * .9; d = np.maximum(d, y + .004)
    for s in (-1, 1): d = smin(d, cone(P, (s * .175 * wide, -.135, 0), (s * .46 * wide, -.60, .03), .098, .112), .035)
    V, F, _, _ = marching_cubes(d.reshape(n + 1), 0, spacing=(h, h, h)); V = V + lo; F = F.astype(np.int64)
    if signed_volume(V, F) < 0: F = F[:, ::-1]
    c = V[F].mean(1); e = np.array([.285, -.465, .03]); e /= np.linalg.norm(e); sl = np.maximum(np.stack([c[:, 0] - .175 * wide, c[:, 1] + .135, c[:, 2]], 1) @ e, np.stack([-c[:, 0] - .175 * wide, c[:, 1] + .135, c[:, 2]], 1) @ e)
    out = (c[:, 1] < -L) | ((sl > .52) & (np.abs(c[:, 0]) > .30 * wide)) | ((np.hypot(c[:, 0] / .072, (c[:, 2] - .012) / .058) < 1) & (c[:, 1] > -.05)); F = F[~out]
    # slit down the front
    front = (np.abs(V[:, 0]) < 1e-6) & (V[:, 2] > .01); right = V[F].mean(1)[:, 0] > 0; new = -np.ones(len(V), int); ix = np.where(front)[0]; new[ix] = len(V) + np.arange(len(ix)); V = np.concatenate([V, V[ix]]); G = F.copy(); k = right[:, None] & front[F]; G[k] = new[F[k]]; u, inv = np.unique(G, return_inverse=True); V = V[u]; F = inv.reshape(-1, 3)
    from vol import biggest; V, F = biggest(V, F)
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); ue, ct = np.unique(E, axis=0, return_counts=True); rim = np.zeros(len(V), bool); rim[ue[ct == 1].ravel()] = True
    from scipy.sparse import coo_matrix; e = np.concatenate([ue, ue[:, ::-1]]); A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(V),) * 2).tocsr(); dg = np.asarray(A.sum(1)).ravel()[:, None]
    for i in range(16): V = np.where(rim[:, None], V, V + .5 * (A @ V / dg - V) * (1 if i % 2 == 0 else -1.04))
    return V, F
@cached
def robe_hook(y, L=1.18, wide=1., seed=0, bar=None, turn=0.):
    """robe hung by the loop at its neck; hook at (0, y, 0)"""
    V, F = robe_mesh(L=L, wide=wide); rng = np.random.default_rng(seed); d = np.hypot(V[:, 0], (V[:, 2] + .055)) + np.abs(V[:, 1] + .02); pin = np.argsort(d)[:5]; X = V * [.62, .97, .75] + .012 * np.stack([noise(V, 7, seed + k) for k in range(3)], 1); X = X @ rot('y', turn).T; c = X[pin].mean(0); X = X - c + [0, y, .012]; X[pin] = X[pin] * [.4, .4, .4] + np.array([0, y, .012]) * .6
    X = simulate(X, F, V, pins=pin, caps=[(-3, y - .035, -.012, 3, y - .035, -.012, .013)] if bar else (), seed=seed, seconds=3.6, bend=1.0e-4, wind=1.0, self_r=.015); return X, F, V[:, :2]
@cached
def over_boxes(W, Ln, start, boxes, caps=(), squeeze=.85, nx=34, ny=66, seed=0, waves=2., floor=0., yaw=0., seconds=3.0, bend=1.8e-4, crumple=0., along='z', stiff=1.):
    """sheet dropped over boxes. start = (x, y, z0) of its middle; its length runs along z (or x)"""
    u, v, F = grid(nx, ny); rng = np.random.default_rng(seed); rest = np.stack([(u - .5) * W, 0 * u, (v - .5) * Ln], 1); c = 1 - crumple; f = noise(np.stack([u * 5, v * 6, 0 * u], 1), 1., seed + 3)
    y = .5 * W * math.sqrt(max(0, 1 - squeeze ** 2)) / waves * .6 * (1 + np.sin(2 * math.pi * waves * u + rng.uniform(0, 6))) + crumple * .16 * f; X = np.stack([rest[:, 0] * squeeze * c + crumple * .05 * noise(np.stack([u * 4, v * 4, 0 * u + 2], 1), 1., seed), y, rest[:, 2] * .99 * c + crumple * .05 * noise(np.stack([u * 4, v * 4, 0 * u + 7], 1), 1., seed)], 1)
    X = X @ rot('y', yaw).T + np.asarray(start, float); X = simulate(X, F, rest, caps=caps, boxes=boxes, floor=floor, seed=seed, seconds=seconds, bend=bend); return X, F, rest[:, [0, 2]]
def emit(m, sim, tris, col, at=(0, 0, 0), yaw=0., mirror=False, stripes=None, mat='cloth_terry', shade=.40):
    """simulated sheet -> simplified part of a Mesh; normals of the fine mesh are kept in m.keep"""
    V, F, U = sim; V = V.astype(float)
    if mirror: V = V * [-1, 1, 1]; F = F[:, ::-1]
    N = vnormals(V, F); a, _ = occlusion(np.concatenate([V, V]), np.concatenate([N, -N]), V, F, 32, .12, False, two=np.ones(len(F), bool)); n = len(V); A = np.minimum(a[:n], a[n:]) * .22 + .78 * np.maximum(a[:n], a[n:]); G = simplify(V, N, F, tris); ix, inv = np.unique(G, return_inverse=True); f = inv.reshape(-1, 3); R = rot('y', yaw); v = V[ix] @ R.T + np.asarray(at, float); c = np.ones((len(ix), 3)) * np.asarray(col)
    if stripes is not None: c = stripes(U[ix], c)
    c = c * (1 - shade + shade * np.clip(A[ix] * 1.15, 0, 1))[:, None]; m.add(v, f, U[ix][f], mat, c); m.keep = getattr(m, 'keep', []) + [(v, N[ix] @ R.T)]
def keepnormals(m):
    """normal override for finish(): fine-mesh normals looked up by position"""
    P = np.concatenate([v for v, n in m.keep]); N = np.concatenate([n for v, n in m.keep]); from scipy.spatial import cKDTree; t = cKDTree(P)
    def fn(V, F, old): d, i = t.query(V[F].reshape(-1, 3)); n = N[i].reshape(-1, 3, 3); g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); s = np.sign(np.einsum('ij,ij->i', g, n.sum(1))); return n * np.where(s == 0, 1, s)[:, None, None]
    return fn
