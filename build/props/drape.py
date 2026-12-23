"""Garments for the sculpted statues: cloth as extended position based dynamics in numba. It falls on a body given as a distance grid, collides with itself,
has moving pins (brooches, edges that are gathered), a belt and a pull towards the skin (thin wet cloth). Used by bather2.py."""
import os, sys, math, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'v3'))
from numba import njit
from cloth import _self, _fric, edges, bends
from vol import sample
@njit(cache=True, fastmath=True)
def _dist(D, o, h, x, y, z, g):
    """trilinear distance; its direction goes to g"""
    a = (x-o[0])/h; b = (y-o[1])/h; c = (z-o[2])/h; n0, n1, n2 = D.shape
    if a < 0 or b < 0 or c < 0 or a >= n0-1.001 or b >= n1-1.001 or c >= n2-1.001: return 1.
    i = int(a); j = int(b); k = int(c); a -= i; b -= j; c -= k
    v000 = D[i, j, k]; v001 = D[i, j, k+1]; v010 = D[i, j+1, k]; v011 = D[i, j+1, k+1]; v100 = D[i+1, j, k]; v101 = D[i+1, j, k+1]; v110 = D[i+1, j+1, k]; v111 = D[i+1, j+1, k+1]
    x0 = (v000*(1-c)+v001*c)*(1-b)+(v010*(1-c)+v011*c)*b; x1 = (v100*(1-c)+v101*c)*(1-b)+(v110*(1-c)+v111*c)*b
    y0 = (v000*(1-c)+v001*c)*(1-a)+(v100*(1-c)+v101*c)*a; y1 = (v010*(1-c)+v011*c)*(1-a)+(v110*(1-c)+v111*c)*a
    z0 = (v000*(1-b)+v010*b)*(1-a)+(v100*(1-b)+v110*b)*a; z1 = (v001*(1-b)+v011*b)*(1-a)+(v101*(1-b)+v111*b)*a
    g[0] = x1-x0; g[1] = y1-y0; g[2] = z1-z0; m = math.sqrt(g[0]*g[0]+g[1]*g[1]+g[2]*g[2])+1e-9; g[0] /= m; g[1] /= m; g[2] /= m; return x0*(1-a)+x1*a
@njit(cache=True, fastmath=True)
def _run(x, w, rest, E, L, comp, D, o, h, th, mu, R, steps, dt, damp, grav, floor, pin, p0, p1, tp, belt, by, br, tb, cling):
    n = len(x); v = np.zeros_like(x); p = x.copy(); g = np.zeros(3); m = 1
    while m < 2*n: m *= 2
    head = np.empty(m, np.int64); nxt = np.empty(n, np.int64); lo = np.array([-50., -50., -50.])
    for s in range(steps):
        t = s*dt; k = damp if s < steps*.75 else damp*5
        for i in range(n):
            if w[i] > 0:
                v[i, 1] -= grav*dt
                for q in range(3): v[i, q] *= (1-k*dt)
            for q in range(3): p[i, q] = x[i, q]+(v[i, q]*dt if w[i] > 0 else 0.)
        f = min(1., t/tp); f = f*f*(3-2*f)
        for a in range(len(pin)):                                       # pins travel to their places
            for q in range(3): p[pin[a], q] = p0[a, q]*(1-f)+p1[a, q]*f
        for e in range(len(E)):                                         # threads keep their length, bends resist a little
            i = E[e, 0]; j = E[e, 1]; dx = p[i, 0]-p[j, 0]; dy = p[i, 1]-p[j, 1]; dz = p[i, 2]-p[j, 2]; d = math.sqrt(dx*dx+dy*dy+dz*dz)+1e-12; ws = w[i]+w[j]
            if ws == 0: continue
            a = comp[e]/(dt*dt); l = -(d-L[e])/(ws+a)/d; p[i, 0] += dx*l*w[i]; p[i, 1] += dy*l*w[i]; p[i, 2] += dz*l*w[i]; p[j, 0] -= dx*l*w[j]; p[j, 1] -= dy*l*w[j]; p[j, 2] -= dz*l*w[j]
        if R > 0 and s % 3 == 0: _self(p, x, w, rest, R, head, nxt, lo, m)
        if t > tb:
            for a in range(len(belt)):
                i = belt[a]; p[i, 1] += (by[a]-p[i, 1])*.25; d = _dist(D, o, h, p[i, 0], p[i, 1], p[i, 2], g)
                if d > br and d < .9:
                    for q in range(3): p[i, q] -= g[q]*(d-br)*.25
        for i in range(n):
            if w[i] == 0: continue
            d = _dist(D, o, h, p[i, 0], p[i, 1], p[i, 2], g)
            if d > th and d < .09 and cling[i] > 0:
                for q in range(3): p[i, q] -= g[q]*(d-th)*cling[i]
            if d < th: q_ = th-d; p[i, 0] += g[0]*q_; p[i, 1] += g[1]*q_; p[i, 2] += g[2]*q_; _fric(p, x, i, g[0], g[1], g[2], q_, mu)
            if p[i, 1] < floor+th: q_ = floor+th-p[i, 1]; p[i, 1] += q_; _fric(p, x, i, 0., 1., 0., q_, mu)
        for i in range(n):
            q2 = 0.
            for q in range(3): v[i, q] = (p[i, q]-x[i, q])/dt; q2 += v[i, q]*v[i, q]
            if q2 > 6.25:
                f = 2.5/math.sqrt(q2)
                for q in range(3): v[i, q] *= f; p[i, q] = x[i, q]+v[i, q]*dt
            for q in range(3): x[i, q] = p[i, q]
    return x
def grid(nu, nv, wrap=False):
    """rectangle (wrap: tube, closed in u); point i*nv+j -> u, v, faces that look outwards when u runs counterclockwise seen from above"""
    A, B = np.meshgrid(np.arange(nu if wrap else nu-1), np.arange(nv-1), indexing='ij'); a, b = A.ravel(), B.ravel(); c = (a+1) % nu; k = lambda i, j: i*nv+j; q = np.stack([k(a, b), k(c, b), k(c, b+1), k(a, b+1)], 1); o = (a+b) % 2 == 1
    F = np.concatenate([q[o][:, [0, 1, 2]], q[o][:, [0, 2, 3]], q[~o][:, [0, 1, 3]], q[~o][:, [1, 2, 3]]])[:, ::-1]; i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing='ij'); return i.ravel()/(nu if wrap else nu-1), j.ravel()/(nv-1), F
def drape(X, F, rest, g, pins, target, th=.006, tp=.5, seconds=2., stretch=2e-8, bend=2e-4, mu=.35, self_r=.0095, dt=1/600., damp=1., grav=9.8, floor=-9., belt=(), by=0., br=.012, tb=.4, cling=0., seed=0):
    """X: start, rest: shape that fixes all lengths, g: distance grid of the body, pins -> target: points that are led to a place, belt: points held at height by, br from the body"""
    X = np.asarray(X, float).copy(); rest = np.asarray(rest, float); E = edges(F); A = np.concatenate([E, bends(F)]); L = np.linalg.norm(rest[A[:, 0]]-rest[A[:, 1]], axis=1); c = np.concatenate([np.full(len(E), stretch), np.full(len(A)-len(E), bend)]); o = np.random.default_rng(seed).permutation(len(A))
    a = np.linalg.norm(np.cross(rest[F[:, 1]]-rest[F[:, 0]], rest[F[:, 2]]-rest[F[:, 0]]), axis=1); m = np.zeros(len(X)); np.add.at(m, F.ravel(), np.repeat(a/6, 3)); w = 1/np.maximum(m/m.mean(), .3); pins = np.asarray(pins, np.int64); w[pins] = 0; belt = np.asarray(belt, np.int64)
    return _run(X, w, rest, A[o].astype(np.int64), L[o], c[o], g.D.astype(np.float32), np.asarray(g.o, float), float(g.h), th, mu, self_r, int(seconds/dt), dt, damp, grav, floor, pins, X[pins].copy(), np.ascontiguousarray(np.asarray(target, float)), tp, belt, np.broadcast_to(np.asarray(by, float), (len(belt),)).copy(), br, tb, np.broadcast_to(np.asarray(cling, float), (len(X),)).copy())
def around(g, c, ang, y, out, rmax=.6):
    """points at angle ang (0 = front, + = her left) and height y, `out` in front of the outermost surface as seen from the axis c"""
    ang = np.asarray(ang, float); y = np.asarray(y, float); r = np.linspace(rmax, .02, 140); P = np.stack([c[0]+np.sin(ang)[:, None]*r, np.repeat(y[:, None], len(r), 1), c[1]+np.cos(ang)[:, None]*r], 2); D = sample(g, P.reshape(-1, 3), 1.).reshape(len(ang), -1); k = np.argmax(D < out, 1); return P[np.arange(len(ang)), np.maximum(k-1, 0)]
