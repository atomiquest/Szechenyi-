"""Small parametric architecture kit.
Everything is modelled in wall space (s, y, d): s = running length along a wall (to the right for
a viewer in front of it), y = height, d = distance out of the wall. A Path bends that space to the
world (three.js axes: x, y up, z). Every primitive carries UV0 in metres and one lightmap chart."""
import bpy, math, numpy as np, numba as nb
from mathutils.geometry import delaunay_2d_cdt
from mathutils import Vector
import shapely.geometry as sg
from shapely.prepared import prep

pi = math.pi
TAGD = {'loggia top': .55, 'fr tower': .8, 'loggia back': .85}; TAGD.update(dome=.38, back=.4, drum=.6, turret=.5, attic=.7, loggia=.85, portal=.9); PROF = False; HOG = {}; PX = {}

# ---------------------------------------------------------------- paths
class Line:
    ds = None
    def __init__(s, x, z, nx, nz, s0=0.0):
        L = math.hypot(nx, nz); s.o = (x, z); s.n = (nx/L, nz/L); s.t = (nz/L, -nx/L); s.s0 = s0
    def frames(s, S):
        o = np.ones_like(S)
        return s.t[0]*o, s.t[1]*o, s.n[0]*o, s.n[1]*o
    def basis(s, S):
        tx, tz, nx, nz = s.frames(S); z = np.zeros_like(tx); u = np.ones_like(tx)
        return np.stack([tx, z, tz, z, u, z, nx, z, nz], 1)
    def map(s, V):
        S = V[:, 0]-s.s0; D = V[:, 2]
        return np.stack([s.o[0]+s.t[0]*S+s.n[0]*D, V[:, 1], s.o[1]+s.t[1]*S+s.n[1]*D], 1)
    def frame(s, S=0., d=0.):
        p = s.map(np.array([[S, 0, d]], float))[0]
        return Line(p[0], p[2], s.n[0], s.n[1])

class Arc:
    """convex: wall seen from outside (apse). concave: seen from inside (court ring)."""
    def __init__(s, cx, cz, R, th0, convex, ds):
        s.c = (cx, cz); s.R = R; s.th0 = th0; s.sg = 1 if convex else -1; s.ds = ds
    basis = Line.basis
    def th(s, S): return s.th0 + s.sg*S/s.R
    def frames(s, S):
        a = s.th(S); nx = s.sg*np.sin(a); nz = s.sg*np.cos(a)
        return nz, -nx, nx, nz
    def map(s, V):
        a = s.th(V[:, 0]); r = s.R + s.sg*V[:, 2]
        return np.stack([s.c[0]+r*np.sin(a), V[:, 1], s.c[1]+r*np.cos(a)], 1)
    def frame(s, S=0., d=0.):
        p = s.map(np.array([[S, 0, d]], float))[0]
        _, _, nx, nz = s.frames(np.array([float(S)]))
        return Line(p[0], p[2], nx[0], nz[0])

class Off:
    """the same wall moved out by off"""
    def __init__(s, path, off): s.p = path; s.off = off; s.ds = path.ds; s.frames = path.frames; s.basis = path.basis
    def map(s, V): V = np.array(V, float); V[:, 2] += s.off; return s.p.map(V)
    def frame(s, S=0., d=0.): return s.p.frame(S, d+s.off)

class Tilt:
    """free frame: origin and an aim direction (local +d points along the aim)"""
    ds = None
    def __init__(s, o, aim):
        N = np.array(aim, float); N /= np.linalg.norm(N); T = np.cross([0, 1, 0] if abs(N[1]) < .999 else [0, 0, 1], N); T /= np.linalg.norm(T); U = np.cross(N, T)
        s.o = np.array(o, float); s.M = np.stack([T, U, N])
    def map(s, V): return s.o+np.asarray(V)@s.M
    def basis(s, S): return np.repeat(s.M.reshape(1, 9), len(S), 0)
    def frame(s, S=0., d=0.): return s

class Floor:
    """horizontal plane as a wall space: (s, t, d) -> x = s, z = -t, y = d"""
    ds = None
    def map(s, V): V = np.asarray(V, float); return np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1)
    def basis(s, S): return np.repeat(np.array([[1., 0, 0, 0, 0, -1., 0, 1., 0]]), len(S), 0)
    def frame(s, S=0., d=0.): return s

def rot(fr, ang, s=0., d=0.):
    """frame at (s,d) of a Line, turned about the vertical by ang (rad, positive = facing right)"""
    f = fr.frame(s, d); c, k = math.cos(ang), math.sin(ang)
    return Line(f.o[0], f.o[1], f.n[0]*c+f.t[0]*k, f.n[1]*c+f.t[1]*k)

def sbreaks(path, a, b):
    if not path.ds: return []
    k0 = math.floor(min(a, b)/path.ds+1e-6)+1; out = []
    while k0*path.ds < max(a, b)-1e-6: out.append(k0*path.ds); k0 += 1
    return out if b > a else out[::-1]

# ---------------------------------------------------------------- profiles
def prof(o, y, *ops, n=3):
    """moulding profile builder. ops: ('h',do) ('v',dy) ('l',do,dy) ('ov',do,dy) quarter round out,
    ('ca',do,dy) cavetto, ('cy',do,dy) cyma recta, ('cr',do,dy) cyma reversa, ('to',dy) half round"""
    P = [(o, y)]
    def add(a, b): P.append((a, b))
    for op in ops:
        o, y = P[-1]; k = op[0]
        if k == 'h': add(o+op[1], y)
        elif k == 'v': add(o, y+op[1])
        elif k == 'l': add(o+op[1], y+op[2])
        elif k in ('ov', 'ca'):
            for i in range(1, n+1):
                a = pi/2*i/n
                if k == 'ov': add(o+op[1]*math.sin(a), y+op[2]*(1-math.cos(a)))
                else: add(o+op[1]*(1-math.cos(a)), y+op[2]*math.sin(a))
        elif k in ('cy', 'cr'):
            h = (op[1]/2, op[2]/2)
            for half in (0, 1):
                a0, b0 = P[-1]
                for i in range(1, n+1):
                    a = pi/2*i/n
                    cav = (half == 0) == (k == 'cy')
                    if cav: add(a0+h[0]*(1-math.cos(a)), b0+h[1]*math.sin(a))
                    else: add(a0+h[0]*math.sin(a), b0+h[1]*(1-math.cos(a)))
        elif k == 'to':
            r = op[1]/2
            for i in range(1, 2*n+1):
                a = -pi/2+pi*i/(2*n)
                add(o+r*math.cos(a), y+r+r*math.sin(a))
    return P

# ---------------------------------------------------------------- object
class Obj:
    def __init__(self, name, atlas): self.name = name; self.p = []; self.atlas = atlas; self.tag = ''; self.stat = {}
    # raw emission -------------------------------------------------
    def emit(self, path, V, faces, mat, uv0, uv1, dens=1., ang=50., cell=None):
        """faces: list of index lists; uv0/uv1: per corner arrays; dens: lightmap density factor"""
        V = np.asarray(V, float)
        if path.ds: V, faces, uv0, uv1 = cut(V, faces, uv0, uv1, path.ds)
        sz = np.array([len(f) for f in faces], np.int32)
        if not len(sz): return
        L = np.fromiter((i for f in faces for i in f), np.int32, int(sz.sum()))
        W = path.map(V)
        self.p.append(dict(V=V, W=W, F=path.basis(V[:, 0]), L=L, sz=sz, uv0=np.asarray(uv0, float).reshape(-1, 2),
                           uv1=np.asarray(uv1, float).reshape(-1, 2), mat=mat, dens=dens*TAGD.get(self.tag, 1.), ang=ang, cell=cell))
        self.stat[self.tag] = self.stat.get(self.tag, 0)+int((sz-2).sum())
        if PROF:
            import sys
            f = sys._getframe(1); nm = []
            while f and f.f_code.co_name not in ('<module>', 'stage'):
                if f.f_code.co_name not in ('grid', 'emit', 'mould', 'curve', 'poly', 'lathe', 'disc', 'fan', '<lambda>'): nm.append(f.f_code.co_name)
                f = f.f_back
            k = '<'.join(nm[:2]); HOG[k] = HOG.get(k, 0)+int((sz-2).sum()); e_ = np.ptp(self.p[-1]['uv1'], axis=0)*self.p[-1]['dens']*18; c_ = self.p[-1]['cell']; A_ = (c_[0]+2)*(c_[1]+2) if c_ else (max(e_[0], 1)+4)*(max(e_[1], 1)+4); PX[k] = PX.get(k, 0)+A_/2048**2
    # grids --------------------------------------------------------
    def grid(self, path, P, mat, closed=False, uv='box', dens=1., ang=50., cell=None, u0=0., v0=0., U0=None, V0=None, vclosed=False):
        P = np.asarray(P, float); nu, nv = P.shape[:2]
        du = np.linalg.norm(np.diff(P, axis=0), axis=2); dv = np.linalg.norm(np.diff(P, axis=1), axis=2)
        cu = np.concatenate([[0], np.cumsum(du.max(1))]); cv = np.concatenate([[0], np.cumsum(dv.max(0))])
        ncol = nu-1 if closed else nu
        nrow = nv-1 if vclosed else nv
        V = P[:ncol, :nrow].reshape(-1, 3)
        I, J = np.meshgrid(np.arange(nu-1), np.arange(nv-1), indexing='ij'); I = I.ravel(); J = J.ravel()
        ci = np.stack([I, I+1, I+1, I], 1); cj = np.stack([J, J, J+1, J+1], 1)
        idx = (ci % ncol)*nrow+(cj % nrow)
        Q = P[ci, cj]                        # f,4,3
        a = Q[:, 2]-Q[:, 0]; b = Q[:, 3]-Q[:, 1]; N = np.cross(a, b); ar = np.linalg.norm(N, axis=1)
        keep = ar > 1e-9
        uv1 = np.stack([cu[ci], cv[cj]], 2)
        if uv == 'box': uv0 = boxuv(Q, N)
        else:
            A = cu+u0 if U0 is None else np.asarray(U0); B = cv+v0 if V0 is None else np.asarray(V0)
            uv0 = np.stack([A[ci], B[cj]], 2)
        # degenerate corners -> triangles
        same = [np.linalg.norm(Q[:, k]-Q[:, (k+1) % 4], axis=1) < 1e-7 for k in range(4)]
        deg = same[0] | same[1] | same[2] | same[3]
        faces = []; o0 = []; o1 = []
        if not (deg & keep).any():
            f = idx[keep]; faces = f.tolist(); o0 = uv0[keep].reshape(-1, 2); o1 = uv1[keep].reshape(-1, 2)
        else:
            for f in np.nonzero(keep)[0]:
                ks = [k for k in range(4) if not same[k][f]]
                if len(ks) < 3: continue
                faces.append([int(idx[f, k]) for k in ks]); o0 += [uv0[f, k] for k in ks]; o1 += [uv1[f, k] for k in ks]
        if len(faces): self.emit(path, V, faces, mat, o0, o1, dens, ang, cell)
    # planar polygons ----------------------------------------------
    def poly(self, path, outer, mat, d=0., holes=(), plane='sy', flip=False, dens=1., cell=None, ang=50.):
        """plane 'sy' at depth d faces +d; 'sd' at height d faces up; 'dy' at s=d faces -s. flip reverses."""
        pts, tris = tri(outer, holes)
        if not len(tris): return
        a, b = pts[:, 0], pts[:, 1]; c = np.full(len(pts), float(d))
        if plane == 'sy': V = np.stack([a, b, c], 1); fl = False
        elif plane == 'sd': V = np.stack([a, c, b], 1); fl = True
        else: V = np.stack([c, b, a], 1); fl = False
        if fl != flip: tris = tris[:, ::-1]
        uvp = pts.copy()
        self.emit(path, V, tris.tolist(), mat, uvp[tris].reshape(-1, 2), uvp[tris].reshape(-1, 2), dens, ang, cell)
    # sweeps ---------------------------------------------------------
    def mould(self, path, plan, pr, mat, closed=False, caps=(True, True), dens=1., ang=50., cell=None, top=None, bottom=None):
        """profile pr [(out,y)] swept along the plan polyline [(s,d)] with mitres; 'out' is to the left of
        travel (+d when travelling +s). closed plans give pedestals; top/bottom = y of closing caps"""
        pl = [plan[0]]
        n = len(plan)
        for i in range(1, n+(1 if closed else 0)):
            a = pl[-1]; b = plan[i % n]
            for s in (sbreaks(path, a[0], b[0]) if abs(b[0]-a[0]) > 1e-6 else []):
                t = (s-a[0])/(b[0]-a[0]); pl.append((s, a[1]+t*(b[1]-a[1])))
            pl.append(b)
        if closed: pl = pl[:-1]
        A = np.array(pl, float); m = len(A)
        M, cu = mitre(A, closed)
        pr = np.asarray(pr, float)
        P = np.zeros((m+(1 if closed else 0), len(pr), 3))
        for i in range(P.shape[0]):
            k = i % m
            P[i, :, 0] = A[k, 0]+M[k, 0]*pr[:, 0]; P[i, :, 1] = pr[:, 1]; P[i, :, 2] = A[k, 1]+M[k, 1]*pr[:, 0]
        V0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])+pr[0, 1]
        self.grid(path, P, mat, closed=closed, uv='par', dens=dens, ang=ang, cell=cell, U0=cu+A[0, 0], V0=V0)
        if not closed:
            for e, i in ((0, 0), (1, m-1)):
                if caps[e] and len(pr) > 2:
                    q = np.stack([P[i, :, 2], P[i, :, 1]], 1)
                    s_ = P[i, 0, 0]
                    if np.ptp(P[i, :, 0]) < 1e-6 and sg.Polygon(q).area > 1e-6:
                        self.poly(path, q, mat, s_, plane='dy', flip=bool(e), dens=dens, cell=cell)
        else:
            if top is not None: self.poly(path, P[:-1, -1][:, [0, 2]], mat, top, plane='sd', dens=dens, cell=cell)
            if bottom is not None: self.poly(path, P[:-1, 0][:, [0, 2]], mat, bottom, plane='sd', flip=True, dens=dens, cell=cell)
    def curve(self, path, pts, pr, mat, closed=False, dens=1., ang=50., uv='par', ends=False, cell=None):
        """profile pr [(offset, d)] along a polyline in the wall plane [(s,y)]; offset to the left of travel"""
        A = np.array(pts, float); M, cu = mitre(A, closed); pr = np.asarray(pr, float); m = len(A)
        P = np.zeros((m+(1 if closed else 0), len(pr), 3))
        for i in range(P.shape[0]):
            k = i % m
            P[i, :, 0] = A[k, 0]+M[k, 0]*pr[:, 0]; P[i, :, 1] = A[k, 1]+M[k, 1]*pr[:, 0]; P[i, :, 2] = pr[:, 1]
        V0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
        self.grid(path, P, mat, closed=closed, uv=uv, dens=dens, ang=ang, U0=cu, V0=V0, cell=cell)
        if ends and not closed:
            for i, w in ((0, A[0]-A[1]), (m-1, A[-1]-A[-2])): self.fan(path, P[i], mat, (w[0], w[1], 0.), dens, cell)
    def fan(self, path, q, mat, want, dens=1., cell=None):
        """flat cap through the 3D outline q, facing the direction want"""
        q = np.asarray(q, float); o = q[0]; e1 = q-o; k = np.argmax(np.linalg.norm(e1, axis=1)); ax = e1[k]/np.linalg.norm(e1[k])
        for w in range(1, len(q)):
            nn = np.cross(ax, e1[w])
            if np.linalg.norm(nn) > 1e-6: break
        nn /= np.linalg.norm(nn); ay = np.cross(nn, ax)
        p2 = np.stack([e1@ax, e1@ay], 1); pts, tris = tri(p2)
        V = o+pts[:, :1]*ax+pts[:, 1:]*ay
        if nn@np.asarray(want, float) < 0: tris = tris[:, ::-1]
        N = np.cross(V[tris[:, 1]]-V[tris[:, 0]], V[tris[:, 2]]-V[tris[:, 0]])
        self.emit(path, V, tris.tolist(), mat, boxuv(V[tris], N).reshape(-1, 2), pts[tris].reshape(-1, 2), dens, 50., cell)
    # solids -----------------------------------------------------------
    def slab(self, path, poly, d0, d1, mat, c=0.012, dens=1., back=False, sides=True):
        """extruded wall-plane polygon with a chamfered front edge"""
        q = np.asarray(poly, float)
        if signed(q) > 0: q = q[::-1]          # clockwise so that the offset points outwards
        if len(q) < 3: return
        pr = [(-c, d1), (0, d1-c), (0, d0)] if sides else [(-c, d1), (0, d1-c)]
        M, _ = mitre(q, True)
        self.curve(path, q, pr, mat, closed=True, dens=dens, uv='box')
        self.poly(path, (q-M*c)[::-1], mat, d1, dens=dens)
    def blocks(self, path, polys, d, mat, c=0.015, dens=1.):
        """many flat stones with chamfered edges that touch in V joints; one common planar chart"""
        V = []; F = []
        for q in polys:
            q = np.asarray(q, float)
            if np.linalg.norm(q[0]-q[-1]) < 1e-9: q = q[:-1]
            if signed(q) < 0: q = q[::-1]
            n = len(q)
            if n < 3 or abs(signed(q)) < 1e-4: continue
            M, _ = mitre(q[::-1], True); r = q-M[::-1]*c; o = len(V)
            V += [(a, b, d-c) for a, b in q]
            pts, tr = tri(r)
            V += [(a, b, d) for a, b in pts]
            m = [int(np.argmin(np.abs(pts-w).sum(1))) for w in r]
            for i in range(n):
                j = (i+1) % n; F.append([o+i, o+j, o+n+m[j], o+n+m[i]])
            F += [[o+n+int(a) for a in t] for t in tr]
        if not F: return
        V = np.array(V); uv = [V[i, :2] for f in F for i in f]
        self.emit(path, V, F, mat, uv, uv, dens, 50.)
    def box(self, path, s0, s1, y0, y1, d0, d1, mat, c=0.01, dens=1., top=True, bottom=False, back=True, cell=None):
        pl = [(s0, d1), (s1, d1), (s1, d0), (s0, d0)] if back else [(s0, d0), (s0, d1), (s1, d1), (s1, d0)]
        pr = [(0, y0), (0, y1)] if c <= 0 else ([(-c, y0), (0, y0+c)] if bottom else [(0, y0)])+[(0, y1-c), (-c, y1)]
        if back: self.mould(path, pl, pr, mat, closed=True, top=y1 if top else None, bottom=y0 if bottom else None, dens=dens, cell=cell)
        else:
            self.mould(path, pl, pr, mat, caps=(False, False), dens=dens, cell=cell)
            i = 0 if c <= 0 else c
            if top: self.poly(path, [(s0+i, d0), (s1-i, d0), (s1-i, d1-i), (s0+i, d1-i)], mat, y1, plane='sd', dens=dens, cell=cell)
            if bottom: self.poly(path, [(s0+i, d0), (s1-i, d0), (s1-i, d1-i), (s0+i, d1-i)], mat, y0, plane='sd', flip=True, dens=dens, cell=cell)
    def lathe(self, path, s, d, pr, mat, n=16, dens=1., cell=None, ang=None, a0=0., a1=2*pi, f=None, sq=None, ds=1., dd=1.):
        """pr [(r,y)] bottom to top around the vertical axis at (s,d). f(a,j,r)->r radial modulation"""
        full = abs(a1-a0-2*pi) < 1e-6
        A = np.linspace(a0, a1, n+1); pr = np.asarray(pr, float)
        R = np.repeat(pr[None, :, 0], n+1, 0)
        if f is not None: R = f(A[:, None], pr[None, :, 1], R)
        P = np.stack([s+R*np.sin(A)[:, None]*ds, np.repeat(pr[None, :, 1], n+1, 0), d+R*np.cos(A)[:, None]*dd], 2)
        fr = path if not path.ds else path.frame(s, 0.)
        if path.ds: P[:, :, 0] -= s
        rm = pr[:, 0].max()
        V0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])+pr[0, 1]
        self.grid(fr, P, mat, closed=full, uv='par', dens=dens, cell=cell, ang=ang or max(50., 360./n*(a1-a0)/(2*pi)+6), U0=A*rm, V0=V0)
    def disc(self, path, s, y, pr, mat, n=24, dens=1., cell=None, a0=0., a1=2*pi, ang=None, sx=1., sy=1.):
        """lathe around an axis that points out of the wall. pr [(r,d)] from the rim inwards"""
        full = abs(a1-a0-2*pi) < 1e-6
        A = np.linspace(a0, a1, n+1); pr = np.asarray(pr, float)
        P = np.stack([s+pr[None, :, 0]*np.cos(A)[:, None]*sx, y+pr[None, :, 0]*np.sin(A)[:, None]*sy, np.repeat(pr[None, :, 1], n+1, 0)], 2)
        rm = pr[:, 0].max(); V0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
        self.grid(path, P, mat, closed=full, uv='par', dens=dens, cell=cell, ang=ang or max(40., 360./n+6), U0=A*rm, V0=V0)
    def relief(self, path, s0, y0, w, h, H, mat, d=0., thr=0.002, dens=1., ang=60., mirror=False):
        """height field ornament: H is an array [nx,ny] of heights in metres; cells at or below thr are left out"""
        H = np.asarray(H, float); nx, ny = H.shape
        xs = np.linspace(s0, s0+w, nx); ys = np.linspace(y0, y0+h, ny)
        P = np.stack([np.repeat(xs[:, None], ny, 1), np.repeat(ys[None], nx, 0), d+H], 2)
        I, J = np.meshgrid(np.arange(nx-1), np.arange(ny-1), indexing='ij'); I = I.ravel(); J = J.ravel()
        idx = np.stack([I*ny+J, (I+1)*ny+J, (I+1)*ny+J+1, I*ny+J+1], 1)
        V = P.reshape(-1, 3); hh = H.reshape(-1)[idx]; k = hh.max(1) > thr
        idx = idx[k]
        if not len(idx): return
        used, inv = np.unique(idx, return_inverse=True); idx = inv.reshape(-1, 4); V = V[used]
        q = V[idx]; uv = q[:, :, :2]
        # split along the better diagonal
        z = q[:, :, 2]; alt = np.abs(z[:, 0]-z[:, 2]) > np.abs(z[:, 1]-z[:, 3])
        t1 = np.where(alt[:, None], np.array([0, 1, 3]), np.array([0, 1, 2])); t2 = np.where(alt[:, None], np.array([1, 2, 3]), np.array([0, 2, 3]))
        r = np.arange(len(idx))[:, None]
        T = np.concatenate([idx[r, t1], idx[r, t2]]); U = np.concatenate([uv[r, t1], uv[r, t2]])
        self.emit(path, V, T.tolist(), mat, U.reshape(-1, 2), U.reshape(-1, 2), dens, ang)

# ---------------------------------------------------------------- helpers
def signed(q): 
    q = np.asarray(q, float); r = np.roll(q, -1, 0); return 0.5*float((q[:, 0]*r[:, 1]-r[:, 0]*q[:, 1]).sum())

def mitre(A, closed):
    m = len(A); M = np.zeros((m, 2))
    D = np.diff(np.concatenate([A, A[:1]]), axis=0) if closed else np.diff(A, axis=0)
    L = np.linalg.norm(D, axis=1); T = D/np.maximum(L, 1e-9)[:, None]; N = np.stack([-T[:, 1], T[:, 0]], 1)
    for i in range(m):
        if closed: a, b = N[i-1], N[i]
        else: a = N[max(i-1, 0)]; b = N[min(i, m-2)]
        k = 1+a@b; M[i] = (a+b)/max(k, 0.25)
    return M, np.concatenate([[0], np.cumsum(L)])

def boxuv(Q, N):
    """Q f,k,3 corners; N f,3"""
    a = np.abs(N); ax = np.where((a[:, 2] >= a[:, 0]*0.999) & (a[:, 2] >= a[:, 1]*0.999), 2, np.where(a[:, 0] >= a[:, 1], 0, 1))
    out = np.zeros(Q.shape[:2]+(2,))
    m = ax == 2; out[m] = Q[m][:, :, :2]
    m = ax == 0; sg_ = np.where(N[m, 0] > 0, -1., 1.)[:, None]; out[m] = np.stack([Q[m][:, :, 2]*sg_, Q[m][:, :, 1]], 2)
    m = ax == 1; out[m] = np.stack([Q[m][:, :, 0], -Q[m][:, :, 2]], 2)
    return out

def tri(outer, holes=()):
    loops = [np.asarray(outer, float)]+[np.asarray(h, float) for h in holes]
    pts = []; edges = []
    for l in loops:
        if np.linalg.norm(l[0]-l[-1]) < 1e-9: l = l[:-1]
        o = len(pts); pts += [Vector((float(a), float(b))) for a, b in l]
        edges += [(o+i, o+(i+1) % len(l)) for i in range(len(l))]
    v, e, f, *_ = delaunay_2d_cdt(pts, edges, [], 0, 1e-6, False)
    P = np.array([(q[0], q[1]) for q in v]); 
    pg = sg.Polygon(loops[0], [h for h in loops[1:]])
    if not pg.is_valid: pg = pg.buffer(0)
    pp = prep(pg); T = []
    for t in f:
        for k in range(1, len(t)-1):
            a, b, c = t[0], t[k], t[k+1]; g = (P[a]+P[b]+P[c])/3
            if pp.contains(sg.Point(g)):
                ar = (P[b, 0]-P[a, 0])*(P[c, 1]-P[a, 1])-(P[c, 0]-P[a, 0])*(P[b, 1]-P[a, 1])
                if abs(ar) < 1e-10: continue
                T.append((a, b, c) if ar > 0 else (a, c, b))
    return P, np.array(T, int).reshape(-1, 3)

def cut(V, faces, uv0, uv1, ds):
    """split faces along the planes s = k*ds so that bent walls follow the curve"""
    uv0 = np.asarray(uv0, float).reshape(-1, 2); uv1 = np.asarray(uv1, float).reshape(-1, 2)
    S = V[:, 0]; sz = [len(f) for f in faces]; need = False
    lo = np.floor(S/ds+1e-5); hi = np.ceil(S/ds-1e-5)
    flags = []
    for f in faces:
        c = max(hi[i] for i in f)-min(lo[i] for i in f) > 1.5
        flags.append(c); need |= c
    if not need: return V, faces, uv0, uv1
    newV = list(V); ed = {}; F = []; A = []; B = []; o = 0
    for f, fl, n in zip(faces, flags, sz):
        pl = [(i, uv0[o+k], uv1[o+k]) for k, i in enumerate(f)]; o += n
        if fl:
            k0 = int(min(lo[i] for i in f))+1; k1 = int(max(hi[i] for i in f))
            for k in range(k0, k1):
                x = k*ds; L = []; R = []
                m = len(pl)
                for q in range(m):
                    a = pl[q]; b = pl[(q+1) % m]; sa = newV[a[0]][0]-x; sb = newV[b[0]][0]-x
                    if abs(sa) < 1e-7: L.append(a); R.append(a)
                    elif sa < 0: L.append(a)
                    else: R.append(a)
                    if (sa < -1e-7 and sb > 1e-7) or (sa > 1e-7 and sb < -1e-7):
                        t = sa/(sa-sb); key = (min(a[0], b[0]), max(a[0], b[0]), k)
                        if key not in ed: ed[key] = len(newV); newV.append(newV[a[0]]+(newV[b[0]]-newV[a[0]])*t)
                        c = (ed[key], a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t); L.append(c); R.append(c)
                if len(L) >= 3: F.append([c[0] for c in L]); A += [c[1] for c in L]; B += [c[2] for c in L]
                pl = R
                if len(pl) < 3: break
        if len(pl) >= 3: F.append([c[0] for c in pl]); A += [c[1] for c in pl]; B += [c[2] for c in pl]
    return np.array(newV), F, np.array(A), np.array(B)

@nb.njit(cache=True)
def loop_normals(V, L, fs, sz, cosang):
    nF = len(fs); nL = len(L); nV = len(V)
    FN = np.zeros((nF, 3)); lf = np.zeros(nL, np.int64); w = np.zeros(nL)
    for f in range(nF):
        a, n = fs[f], sz[f]; nx = ny = nz = 0.
        for k in range(n):
            p = V[L[a+k]]; q = V[L[a+(k+1) % n]]
            nx += (p[1]-q[1])*(p[2]+q[2]); ny += (p[2]-q[2])*(p[0]+q[0]); nz += (p[0]-q[0])*(p[1]+q[1])
        l = math.sqrt(nx*nx+ny*ny+nz*nz)+1e-30
        FN[f, 0] = nx/l; FN[f, 1] = ny/l; FN[f, 2] = nz/l
        for k in range(n):
            lf[a+k] = f; p = V[L[a+k]]; q = V[L[a+(k+1) % n]]-p; r = V[L[a+(k-1) % n]]-p
            c = (q*r).sum()/(math.sqrt((q*q).sum()*(r*r).sum())+1e-30); w[a+k] = math.acos(min(1., max(-1., c)))*l
    head = np.zeros(nV+1, np.int64)
    for i in range(nL): head[L[i]+1] += 1
    for i in range(nV): head[i+1] += head[i]
    pos = head[:-1].copy(); lst = np.zeros(nL, np.int64)
    for i in range(nL): lst[pos[L[i]]] = i; pos[L[i]] += 1
    out = np.zeros((nL, 3))
    for i in range(nL):
        f = lf[i]; v = L[i]; x = y = z = 0.
        for j in range(head[v], head[v+1]):
            m = lst[j]; g = lf[m]
            if FN[f, 0]*FN[g, 0]+FN[f, 1]*FN[g, 1]+FN[f, 2]*FN[g, 2] >= cosang[f]-1e-9:
                x += FN[g, 0]*w[m]; y += FN[g, 1]*w[m]; z += FN[g, 2]*w[m]
        l = math.sqrt(x*x+y*y+z*z)
        if l < 1e-12: out[i] = FN[f]
        else: out[i, 0] = x/l; out[i, 1] = y/l; out[i, 2] = z/l
    return out

# ---------------------------------------------------------------- lightmap packing
@nb.njit(cache=True)
def skyline(w, h, W, H):
    """bottom-left skyline packing of rectangles sorted by height; returns positions, x=-1 when full"""
    n = len(w); X = np.full(n, -1, np.int64); Y = np.zeros(n, np.int64)
    sx = np.zeros(4*n+16, np.int64); sy = np.zeros(4*n+16, np.int64); sw = np.zeros(4*n+16, np.int64)
    m = 1; sw[0] = W
    for i in range(n):
        by = 1 << 40; bk = -1; bx = 0; waste = 1 << 60
        for k in range(m):
            x = sx[k]
            if x+w[i] > W: break
            y = 0; j = k; r = w[i]; area = 0
            while r > 0:
                if sy[j] > y: y = sy[j]
                r -= sw[j]; j += 1
                if j >= m and r > 0: y = 1 << 40; break
            if y+h[i] > H: continue
            if y < by or (y == by and sw[k] < waste): by = y; bk = k; bx = x; waste = sw[k]
        if bk < 0: return X, Y, False
        X[i] = bx; Y[i] = by
        # insert node
        xe = bx+w[i]; j = bk
        while j < m and sx[j]+sw[j] <= xe: j += 1
        rem = j-bk
        if j < m and sx[j] < xe: sw[j] -= xe-sx[j]; sx[j] = xe
        sh = 1-rem
        if sh > 0:
            for q in range(m-1, bk+rem-1, -1): sx[q+sh] = sx[q]; sy[q+sh] = sy[q]; sw[q+sh] = sw[q]
        elif sh < 0:
            for q in range(bk+rem, m): sx[q+sh] = sx[q]; sy[q+sh] = sy[q]; sw[q+sh] = sw[q]
        m += sh; sx[bk] = bx; sy[bk] = by+h[i]; sw[bk] = w[i]
        # merge neighbours of equal height
        q = max(bk-1, 0)
        while q < min(bk+2, m-1):
            if sy[q] == sy[q+1]:
                sw[q] += sw[q+1]
                for t in range(q+1, m-1): sx[t] = sx[t+1]; sy[t] = sy[t+1]; sw[t] = sw[t+1]
                m -= 1
            else: q += 1
    return X, Y, True

def pack(objs, size=2048):
    """one shared atlas. charts keep their metric shape at a common density (texel/m) times dens."""
    ch = [p for o in objs for p in o.p if not p.get('fixed')]
    mn = np.array([p['uv1'].min(0) for p in ch]); ex = np.array([np.ptp(p['uv1'], axis=0) for p in ch])
    dn = np.array([p['dens'] for p in ch]); cell = np.array([p['cell'] or (0, 0) for p in ch])
    fixed = cell[:, 0] > 0
    def dims(k):
        sz = np.where(fixed[:, None], cell, np.maximum(np.ceil(ex*(k*dn)[:, None]), 1.0))
        pad = np.where(fixed | (sz.min(1) <= 2), 1, 2)
        return sz, pad
    def attempt(k):
        sz, pad = dims(k); full = (sz+2*pad[:, None]+1).astype(np.int64)
        turn = full[:, 1] > full[:, 0]; w = np.where(turn, full[:, 1], full[:, 0]); h = np.where(turn, full[:, 0], full[:, 1])
        order = np.lexsort((-w, -h)); X, Y, ok = skyline(w[order], h[order], size, size)
        return ok, sz, pad, turn, order, X, Y
    lo, hi = 2., 60.
    for _ in range(12):
        k = (lo+hi)/2
        if attempt(k)[0]: lo = k
        else: hi = k
    ok, sz, pad, turn, order, X, Y = attempt(lo)
    pos = np.zeros((len(ch), 2)); pos[order, 0] = X; pos[order, 1] = Y
    for i, p in enumerate(ch):
        u = (p['uv1']-mn[i])/np.maximum(ex[i], 1e-9)*sz[i]+pad[i]+0.5
        if turn[i]: u = np.stack([u[:, 1], sz[i][0]+2*pad[i]+1-u[:, 0]], 1)
        p['uvL'] = (u+pos[i])/size
    fill = float((sz.prod(1)).sum()/size**2)
    return lo, fill, len(ch)

# ---------------------------------------------------------------- to Blender
def build(o, bpy):
    ps = o.p; mats = []
    for p in ps:
        if p['mat'] not in mats: mats.append(p['mat'])
    ps = sorted(ps, key=lambda p: mats.index(p['mat']))
    nv = np.cumsum([0]+[len(p['V']) for p in ps])
    V = np.concatenate([p['V'] for p in ps]); W = np.concatenate([p['W'] for p in ps]); F = np.concatenate([p['F'] for p in ps])
    L = np.concatenate([p['L']+nv[i] for i, p in enumerate(ps)]).astype(np.int64); sz = np.concatenate([p['sz'] for p in ps]).astype(np.int64)
    fs = np.concatenate([[0], np.cumsum(sz)[:-1]]).astype(np.int64)
    ca = np.concatenate([np.full(len(p['sz']), math.cos(math.radians(p['ang']))) for p in ps])
    mi = np.concatenate([np.full(len(p['sz']), mats.index(p['mat'])) for p in ps]).astype(np.int32)
    f = F[L]
    if 'N' in ps[0]: NW = np.concatenate([p['N'] for p in ps])
    else: N = loop_normals(V, L, fs, sz, ca); NW = N[:, :1]*f[:, 0:3]+N[:, 1:2]*f[:, 3:6]+N[:, 2:]*f[:, 6:9]
    B = np.stack([W[:, 0], -W[:, 2], W[:, 1]], 1); NB = np.stack([NW[:, 0], -NW[:, 2], NW[:, 1]], 1)
    me = bpy.data.meshes.new(o.name); me.vertices.add(len(B)); me.vertices.foreach_set('co', B.astype(np.float32).ravel())
    me.loops.add(len(L)); me.loops.foreach_set('vertex_index', L.astype(np.int32)); me.polygons.add(len(sz))
    me.polygons.foreach_set('loop_start', fs.astype(np.int32)); me.polygons.foreach_set('material_index', mi)
    for m in mats: me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    u0 = me.uv_layers.new(name='UVMap'); u1 = me.uv_layers.new(name='Lightmap')
    u0.data.foreach_set('uv', np.concatenate([p['uv0'] for p in ps]).astype(np.float32).ravel())
    u1.data.foreach_set('uv', np.concatenate([p['uvL'] for p in ps]).astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(sz), bool))
    me.update(calc_edges=True)
    me.normals_split_custom_set(NB.astype(np.float32))
    ob = bpy.data.objects.new(o.name, me); bpy.context.scene.collection.objects.link(ob)
    return ob, int((sz-2).sum()), mats
