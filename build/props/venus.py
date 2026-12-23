"""The Venus group on the cascade wall of the swimming pool, sculpted as one distance field.
All positions were measured: joints and landmarks triangulated from photographs with cameras fitted to the photogrammetry scan.
Space: metres, y up, front +z, y=0 on the pedestal block, x=z=0 = position of the node in the layout.
Bodies: MakeHuman base mesh posed with the rig (bodies.py); Venus' head: Three D Scans 'Nymph'. Robe, shell, dolphins, rock and waves are fields."""
import os, sys, math, hashlib, inspect, time
import numpy as np
from vol import *
import bodies
from bodies import Body, E_, Ro, mh
from rocks import rough
HERE = os.path.dirname(os.path.abspath(__file__)); CA = HERE+'/cache/'
A3 = lambda *p: np.array(p, float)
def sst(x, a, b): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def unit(v): v = np.asarray(v, float); return v/np.linalg.norm(v)
def curve(pts, n=24):
    from scipy.interpolate import CubicSpline
    p = np.asarray(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p[:, :3], axis=0), axis=1))]); return CubicSpline(s, p)(np.linspace(0, s[-1], n))
def frame(fwd, up=(0, 1, 0)):
    """columns: forward, up, side (side = forward x up)"""
    f = unit(fwd); u = np.asarray(up, float); u = unit(u-f*(u@f)); return np.stack([f, u, np.cross(f, u)], 1)
def boxed(fn, P, lo, hi, m=.05):
    """fn inside the box, a safe distance outside"""
    q = np.maximum(np.maximum(np.asarray(lo, float)-P, P-np.asarray(hi, float)), 0); d = np.linalg.norm(q, axis=1)+m; k = d <= m+1e-9
    if k.any(): d[k] = np.minimum(fn(P[k]), .3)
    return d
def add(d, P, fn, lo, hi, k=.01, sub=False):
    """smooth union (or cut) of a boxed part into the running field d"""
    lo = np.asarray(lo, float)-k; hi = np.asarray(hi, float)+k; q = np.maximum(np.maximum(lo-P, P-hi), 0); o = np.linalg.norm(q, axis=1); m = o <= 0
    if m.any(): e = fn(P[m]); d[m] = smax(d[m], -e, k) if sub else smin(d[m], e, k)
    if not sub: d[~m] = np.minimum(d[~m], o[~m]+k+.03)
    return d
def tubes(P, C, r, k=0.):
    """distance to a chain of rounded cones, C (n,3), r (n,)"""
    d = None
    for i in range(len(C)-1): e = cone(P, C[i], C[i+1], r[i], r[i+1]+1e-6); d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d

# ---------------------------------------------------------------- folds: ridges drawn as curves on a surface
class Folds:
    def __init__(s): s.P = []; s.w = []; s.h = []; s.T = []; s.k = []; s.N = []
    def add(s, pts, w=.03, h=.018, surf=None, tip=(.35, .35), step=.008, lift=0., nf=None):
        """pts: control points; w, h: half width and height of the ridge (number or list along the curve); surf: field the curve is laid on; nf: field that gives the direction of the surface (default surf)"""
        p = np.asarray(pts, float); L = np.linalg.norm(np.diff(p, axis=0), axis=1).sum(); n = max(4, int(L/step)); q = curve(p, n) if len(p) > 2 else p[0]+(p[1]-p[0])*np.linspace(0, 1, n)[:, None]
        if surf is not None:
            for _ in range(4):
                e = 4e-3; g = np.stack([surf(q+e*np.eye(3)[i])-surf(q-e*np.eye(3)[i]) for i in range(3)], 1); g /= np.maximum(np.linalg.norm(g, axis=1), 1e-9)[:, None]; q = q-g*np.clip(surf(q)-lift, -.05, .05)[:, None]
        t = np.linspace(0, 1, n); a = np.interp(t, np.linspace(0, 1, np.size(w)), np.atleast_1d(w)) if np.size(w) > 1 else np.full(n, float(w)); b = np.interp(t, np.linspace(0, 1, np.size(h)), np.atleast_1d(h)) if np.size(h) > 1 else np.full(n, float(h))
        b = b*sst(t, -.001, tip[0]+1e-6)*sst(1-t, -.001, tip[1]+1e-6) if tip else b; T = np.gradient(q, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]
        s.P.append(q); s.w.append(a); s.h.append(b); s.T.append(T); s.k.append(np.full(n, len(s.k)))
        g = nf or surf; e = 7e-3; N = np.zeros_like(q)
        if g is not None: N = np.stack([g(q+e*np.eye(3)[i])-g(q-e*np.eye(3)[i]) for i in range(3)], 1).astype(float); N -= T*np.einsum('ij,ij->i', N, T)[:, None]; N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]; k = np.ones(7)/7; N = np.stack([np.convolve(np.pad(N[:, i], 3, 'edge'), k, 'valid') for i in range(3)], 1); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-6)[:, None]
        s.N.append(N); return q
    def done(s):
        from scipy.spatial import cKDTree
        s.P, s.w, s.h, s.T, s.N = [np.concatenate(x) for x in (s.P, s.w, s.h, s.T, s.N)]; s.tree = cKDTree(s.P); s.R = np.sqrt(s.w.max()**2+(np.abs(s.h).max()*1.5+.01)**2); return s
    def __call__(s, P, e=1.45, n=36):
        """height of the folds above the base surface: rounded crests, soft valleys"""
        if len(P) > 50000: return np.concatenate([s(P[k:k+50000], e, n) for k in range(0, len(P), 50000)])      # keeps the memory small
        d, i = s.tree.query(P, k=n, distance_upper_bound=s.R, workers=2); out = np.zeros(len(P)); ok = np.isfinite(d[:, 0])
        if not ok.any(): return out
        i = i[ok]; f = np.isfinite(d[ok]); i = np.where(f, i, 0); v = P[ok][:, None]-s.P[i]; a = np.einsum('ijk,ijk->ij', v, s.T[i]); m = np.einsum('ijk,ijk->ij', v, s.N[i]); r = np.sqrt(np.maximum((v*v).sum(2)-np.clip(a, -.0095, .0095)**2-m*m, 0)); w = s.w[i]; near = f & (np.abs(m) < np.abs(s.h[i])*1.4+.02); x = (np.sqrt((r/w)**2+.09)-.3)/.744; y = np.where(near, s.h[i]*np.clip(1-x, 0, 1)**e, 0)
        o = np.maximum(y.max(1), 0)+np.minimum(np.where(near, np.minimum(s.h[i], 0)*np.clip(1-x, 0, 1)**1.6, 0).min(1), 0); out[ok] = o; return out

# ---------------------------------------------------------------- lines traced in the photographs -> points on the sculpture
CAMS = dict(A=((17.98986, 2.07141, 8.32053, 0.78655, 0.07264, -0.01006, 2703.25352), 1512, 2016), B=((24.62813, 1.40839, 1.77782, 1.08130, 0.11541, 0.00586, 2679.71181), 1512, 2016), D=((25.30344, 1.45126, 4.18623, 1.11918, 0.09912, -0.00150, 3442.35373), 1450, 2576))
def cast(cam, px, f, axis=(-.15, .28), near=.75, far=.45, n=150):
    """rays of the fitted camera through picture points -> first hit with the field f (or the nearest approach)"""
    (cx, cy, cz, yaw, pit, roll, fl), W, H = CAMS[cam]; px = np.asarray(px, float); cyw, syw = math.cos(yaw), math.sin(yaw); fw = A3(-syw, 0, -cyw); rt = A3(cyw, 0, -syw); up = A3(0, 1, 0); cp, sp = math.cos(pit), math.sin(pit); F = fw*cp+up*sp; U = up*cp-fw*sp; cr, sr = math.cos(roll), math.sin(roll); R, U = rt*cr+U*sr, U*cr-rt*sr
    d = F+R*((px[:, :1]-W/2)/fl)+U*((H/2-px[:, 1:2])/fl); d /= np.linalg.norm(d, axis=1)[:, None]; o = A3(cx, cy, cz)-A3(0, 1.3, -10.75); t0 = math.hypot(o[0]-axis[0], o[2]-axis[1]); T = t0-near+np.arange(n+1)/n*(near+far); P = o+d[:, None]*T[None, :, None]; v = f(P.reshape(-1, 3)).reshape(len(px), n+1)
    neg = v < 0; hit = neg.any(1); i = np.where(hit, neg.argmax(1), v.argmin(1)); j = np.maximum(i-1, 0); a, b = v[np.arange(len(px)), j], v[np.arange(len(px)), i]; w = np.where(hit & (i > 0), a/np.maximum(a-b, 1e-9), 1.); t = T[j]*(1-w)+T[i]*w; return o+d*t[:, None]
# ---------------------------------------------------------------- bodies
FEM = lambda **k: {**mh.macro(0, 25, k.get('weight', .36), k.get('muscle', .40), .5, k.get('prop', 1.), (0, 0, 1), k.get('cup', .5), k.get('firm', .85)), **{'head/head-scale-vert-decr': .3, 'head/head-scale-horiz-decr': .3, 'head/head-scale-depth-decr': .3}, **k.get('more', {})}
def pose_venus(P, b):
    g = b.to; P.glob['root'] = E_(0, 4, -2); P.shift = g([-.175, 2.07, .200])-P.J('root')
    P.spine(bend=-5, side=9, turn=2); P.shoulders(up=(-27, 50), fwd=(12, -24)); P.head(turn=0, nod=75, tilt=0, neck=.3)      # her own head is replaced by the scan: bent out of the way of the hand
    P.arm('R', g([-.322, 3.158, .125]), pole=(-.95, 1.1, 1.0), fingers=(.26, -.78, -.57), palm=(-.10, -.60, .78)); P.fingers('R', curl=20, thumb=10)
    P.arm('L', g([-.035, 2.615, .490]), pole=(.16, -1, .10), fingers=(-.34, .86, .10), palm=(-.42, .05, -.85)); P.fingers('L', curl=52, thumb=26)
    P.leg('R', g([-.205, .950, .280]), pole=(-.1, 0, 1), foot=E_(0, -10, 0)); P.leg('L', g([.075, 1.12, .20]), pole=(-.30, 0, 1), foot=E_(24, 4, 0))
def pose_nymph(P, b):
    """the reclining woman in front: head at the left, feet at the right end"""
    g = b.to; u = unit([-.907, .20, .36]); l = A3(-.10, .46, -.88); l = unit(l-u*(l@u)); n = np.cross(l, u); P.glob['root'] = Ro.from_matrix(np.stack([l, u, n], 1)); P.shift = g([.955, .550, .400])-P.J('root')
    P.spine(bend=-8, side=-2, turn=10); P.head(turn=8, nod=-16, tilt=10, neck=.5); P.shoulders(up=(0, -10), fwd=(0, 4))
    P.arm('R', g([.985, .575, .735]), pole=(.0, -1, .55), fingers=(.93, -.02, -.36), palm=(.0, -.45, -.9)); P.fingers('R', curl=14)
    P.arm('L', g([.585, .800, .620]), pole=(.55, .15, -.8), fingers=(-.30, -.22, .9), palm=(0, -1, -.2)); P.fingers('L', curl=24)
    t = unit([.86, -.30, -.24]); s = unit(np.cross(A3(-.2, .75, .5), t)); FT = Ro.from_matrix(np.stack([s, np.cross(t, s), t], 1))
    P.leg('R', g([1.875, .375, -.005]), pole=(-.05, .60, .60), foot=FT); P.leg('L', g([1.885, .465, -.080]), pole=(.0, .95, -.10), foot=FT)
def aim(P, az, el, roll=0, neck=.45):
    """turns the head so that the face looks towards azimuth az (0 = front +z, 90 = +x) and elevation el; the neck takes its share"""
    a, e = math.radians(az), math.radians(el); f = A3(math.sin(a)*math.cos(e), math.sin(e), math.cos(a)*math.cos(e)); u = unit(A3(0, 1, 0)-f*f[1]); G = Ro.from_matrix(rot(f, roll)@np.stack([np.cross(u, f), u, f], 1)); P.solve(); rel = P.R[P.ix['spine01']].inv()*G; v = rel.as_rotvec()
    for n in ('neck01', 'neck02', 'neck03'): P.loc[n] = Ro.from_rotvec(v*neck/3)
    P.glob['head'] = G
def pose_left(P, b):
    """second reclining figure on the left, mirror of the first: only her raised knee, thigh and shoulder show in the photographs"""
    g = b.to; u = unit([.90, .27, .16]); n = unit(A3(-.25, .80, .50)); n = unit(n-u*(n@u)); l = np.cross(u, n); P.glob['root'] = Ro.from_matrix(np.stack([l, u, n], 1)); P.shift = g([-1.09, .400, .165])-P.J('root')
    P.spine(bend=8, side=0, turn=4); P.head(turn=-10, nod=6, tilt=0); P.shoulders(up=(0, 6))
    P.arm('L', g([-.90, .42, .66]), pole=(.7, -.6, .6), fingers=(-.9, -.25, .15), palm=(-.1, -.6, -.8)); P.fingers('L', curl=26)
    P.arm('R', g([-1.05, .56, -.22]), pole=(.2, .3, -1), fingers=(-1, -.2, .2), palm=(0, -1, 0)); P.fingers('R', curl=30)
    P.leg('L', g([-1.60, .17, .43]), pole=(-.45, .80, .10), foot=E_(20, -60, 0)); P.leg('R', g([-1.95, .235, .02]), pole=(-.2, 1, -.1), foot=E_(40, -75, 0))
def pose_putto(P, b):
    """boy behind her hip: sits turned away, leans back on his right arm, looks down over his right shoulder"""
    g = b.to; P.glob['root'] = Ro.from_euler('yxz', [155.5, 18.6, 17.7], degrees=True); P.shift = g([.700, .895, -.020])-P.J('root')
    P.spine(bend=2, side=-15, turn=-46.4); P.shoulders(up=(-2.7, -9.5), fwd=(0, -4)); aim(P, 68, -26, 28, .55)
    for n, k in (('neck01', .4), ('neck02', .35), ('neck03', .25)): P.loc[n] = P.loc[n]*Ro.from_euler('xyz', [-12*k, -1.2*k, -5.8*k], degrees=True)
    P.arm('R', g([.640, .965, .160]), pole=(1, .1, .5), fingers=(-.35, -.55, .8), palm=(0, -1, -.4)); P.fingers('R', curl=16)
    P.arm('L', g([.720, 1.215, -.250]), pole=(.4, .1, -1), fingers=(-.6, -.3, -.4), palm=(-.4, -.6, .5)); P.fingers('L', curl=26)
    toes = lambda z, y: (lambda z, y: Ro.from_matrix(np.stack([np.cross(y, z), y, z], 1)))(unit(A3(*z)), unit(A3(*y)-unit(A3(*z))*(unit(A3(*z))@A3(*y))))
    P.leg('R', g([.715, 1.015, -.250]), pole=(.06, 1, -.30), foot=toes((.45, -.75, -.35), (.3, .6, -.4))); P.leg('L', g([.56, .83, -.38]), pole=(-.5, .7, -.5), foot=toes((-.3, -.7, -.5), (0, .6, -.6)))
CAST = dict(
    venus=(FEM(cup=.62, more={'torso/torso-scale-vert-incr': .6, 'neck/neck-scale-horiz-decr': 1., 'neck/neck-scale-depth-decr': 1., 'measure/measure-shoulder-dist-decr': 1., 'breast/breast-trans-up': 1., 'breast/breast-volume-vert-up': .6, 'armslegs/l-lowerarm-fat-incr': .9, 'armslegs/r-lowerarm-fat-incr': .7, 'armslegs/r-lowerarm-scale-horiz-incr': .5, 'armslegs/r-upperarm-scale-horiz-incr': .5, 'armslegs/l-upperarm-fat-incr': .4}), pose_venus, 1.42, (-.15, .97, .25), .006),
    nymph=(FEM(weight=.42, cup=.62, more={}), pose_nymph, 1.42, (0, 0, 0), .007),
    left=(FEM(weight=.42, cup=.5, more={}), pose_left, 1.32, (0, 0, 0), .008),
    putto=({**bodies.child_macro(.20, .85, .5, 1.), 'armslegs/upperlegs-height-incr': .8, 'head/head-scale-vert-incr': .8, 'head/head-scale-horiz-incr': .8, 'head/head-scale-depth-incr': .8, 'neck/neck-scale-vert-incr': .2, 'torso/torso-scale-horiz-incr': .5, 'torso/torso-scale-depth-incr': 1.1, 'stomach/stomach-tone-decr': 1., **{'armslegs/%s-%s-fat-incr' % (s, l): w for s in 'rl' for l, w in (('upperleg', 1.1), ('lowerleg', .8), ('upperarm', .45), ('lowerarm', .4))}}, pose_putto, 1.46, (0, 0, 0), .006))
_B = {}
def body(n, grid=True):
    """posed body with its distance grid (cached on disk by its source)"""
    if n not in _B:
        w, pose, S, o, h = CAST[n]; b = Body(w, pose, S, o); _B[n] = b
        key = hashlib.md5((repr(sorted(w.items()))+inspect.getsource(pose)+repr((S, tuple(o), h))+inspect.getsource(bodies)).encode()).hexdigest()[:16]; b.file = CA+'venus_%s_%s.npz' % (n, key); b.h = h
    b = _B[n]
    if grid and not hasattr(b, 'g'):
        if os.path.exists(b.file): z = np.load(b.file); b.g = Grid(z['D'], z['o'], float(z['h']))
        else:
            for f in os.listdir(CA):
                if f.startswith('venus_%s_' % n): os.remove(CA+f)
            g = b.grid(b.h); np.savez(b.file, D=g.D, o=g.o, h=g.h)
    return b
def part_of(b, drop):
    """grid without head / arms (cached on disk)"""
    k = '_no_'+'_'.join(drop)
    if not hasattr(b, k):
        f = b.file[:-4]+k+'.npz'
        if os.path.exists(f): g = Grid(np.load(f)['D'], b.g.o, b.g.h)
        else: g = b.without(drop); np.savez(f, D=g.D)
        setattr(b, k, g)
    return getattr(b, k)
def blurred(g, s):
    """soft hull of a grid: hollows filled as by cloth"""
    from scipy.ndimage import gaussian_filter
    return Grid(gaussian_filter(g.D, s/g.h), g.o, g.h)

# ---------------------------------------------------------------- Venus' head (scan)
class Head:
    """head of the Nymph with its carved waves; R columns = face's left, up, forward; c = point between the eyes' level and the middle of the head"""
    def __init__(s, c, R, S):
        import heads
        p = CA+'headgrid_N.npz'
        if os.path.exists(p): z = np.load(p); s.g = Grid(z['D'], z['o'], float(z['h']))
        else: V, F = heads.build('N'); s.g = mesh_grid(V, F, .0025, .04); np.savez(p, D=s.g.D, o=s.g.o, h=s.g.h)
        s.c = np.asarray(c, float); s.R = np.asarray(R, float); s.S = S
    def loc(s, P): return (P-s.c)@s.R/s.S
    skull = staticmethod(lambda h: ellipsoid(h, (0, .004, -.014), (.086, .099, .106)))
    def face(s, h):
        x, y, z = h.T; x = x-.002; d = sample(s.g, h, .04); d = np.where(d > .036, .3, d); low = smin(np.hypot(x, z+.012)-.064, ellipsoid(np.stack([x, y, z], 1), (0, -.055, .045), (.083, .078, .080)), .01); d = np.where(y < -.055, smax(d, low-.35*np.clip(y+.085, 0, .03), .006), d)
        return smax(np.where(z < -.03, smax(d, s.skull(h)-.004-.3*np.clip(z+.06, 0, .03), .008), d), -(y+.108+.16*z), .006)
    def __call__(s, P): return s.face(s.loc(P))*s.S
    def hair(s, P):
        """thick curls over forehead, ear and nape, a roll in the neck and a lock that falls to the left shoulder"""
        h = s.loc(P); x, y, z = h.T; line = np.interp(z, [-.14, -.095, -.048, -.006, .030, .062, .092], [-.108, -.100, -.078, -.036, .008, .052, .070])+.006*np.sin(np.abs(x)*90+1.)+.012*noise(h, 33, 8)
        w = h+.010*np.stack([noise(h, 20, 30+k) for k in range(3)], 1); a, c = worley(w, 23., 9); r = .021*np.clip(c-a, 0, .46)-.004+.005*np.sin(14.5*a+6*noise(w, 14, 3))+.004*(1-2*np.abs(noise(w, 26, 5)))
        d = smin(s.face(h), s.skull(h), .01)-.012-.014*sst(-z, -.07, .06)-.008*sst(-y, -.02, .06)-r; d = smax(d, line-y, .010)
        d = smin(d, ellipsoid(h, (.050, -.066, -.092), (.046, .040, .046))-.7*r, .010)
        return smin(d, tubes(h, s.lock, np.linspace(.026, .012, 14), 0)-.35*r, .010)*s.S
    lock = curve([(.045, -.075, -.110), (.052, -.105, -.145), (.050, -.135, -.165), (.056, -.160, -.185)], 14)
    def out(s, h): return np.asarray(h, float)*s.S@s.R.T+s.c

# ---------------------------------------------------------------- lower group
class Sheet:
    """thin curved plate given by a grid of points (m,n,3): cloth, shell, fins. th: half thickness (number or (m,n))"""
    def __init__(s, G, th=.012, fine=.007, relief=None):
        from scipy.ndimage import zoom; from scipy.spatial import cKDTree
        G = np.asarray(G, float); a = np.linalg.norm(np.diff(G, axis=0), axis=2).max(1).sum(); b = np.linalg.norm(np.diff(G, axis=1), axis=2).max(0).sum(); m, n = max(4, int(a/fine)), max(4, int(b/fine))
        from scipy.interpolate import RectBivariateSpline as RB
        u, v = np.linspace(0, 1, G.shape[0]), np.linspace(0, 1, G.shape[1]); U, V_ = np.linspace(0, 1, m), np.linspace(0, 1, n); k = (min(3, len(u)-1), min(3, len(v)-1)); Q = np.stack([RB(u, v, G[..., i], kx=k[0], ky=k[1])(U, V_) for i in range(3)], -1)
        T = np.broadcast_to(np.asarray(th, float), G.shape[:2]) if np.ndim(th) else np.full(G.shape[:2], float(th)); T = RB(u, v, T, kx=1, ky=1)(U, V_); N = np.cross(np.gradient(Q, axis=0), np.gradient(Q, axis=1)); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-12)[..., None]
        if relief is not None: Q = Q+N*relief(U[:, None], V_[None])[..., None]; N = np.cross(np.gradient(Q, axis=0), np.gradient(Q, axis=1)); N /= np.maximum(np.linalg.norm(N, axis=2), 1e-12)[..., None]
        s.Q, s.N, s.T = Q.reshape(-1, 3), N.reshape(-1, 3), T.ravel(); s.tree = cKDTree(s.Q); s.f = fine; s.lo = s.Q.min(0)-T.max()-.02; s.hi = s.Q.max(0)+T.max()+.02
    def __call__(s, P):
        d, i = s.tree.query(P, k=1, distance_upper_bound=.14); o = np.full(len(P), .12); k = np.isfinite(d); i = i[k]; v = P[k]-s.Q[i]; a = np.einsum('ij,ij->i', v, s.N[i]); t = np.sqrt(np.maximum((v*v).sum(1)-a*a, 0)); o[k] = np.sqrt(a*a+np.maximum(t-s.f*.72, 0)**2)-s.T[i]; return o
def shell_part():
    """deep half pipe that opens towards the pool, its right edge rolled outwards; corner points measured"""
    H = [.90, 1.03, 1.18, 1.40, 1.55, 1.66, 1.73]
    L = [(.10, .06), (.06, .05), (-.01, .00), (-.125, -.045), (-.11, -.03), (-.075, -.01), (-.06, -.005)]; M1 = [(.09, .00), (.05, -.05), (.00, -.13), (-.06, -.20), (-.05, -.205), (-.03, -.19), (-.02, -.17)]; M2 = [(.17, .00), (.18, -.05), (.20, -.13), (.18, -.21), (.17, -.215), (.15, -.19), (.13, -.16)]
    R = [(.21, .14), (.225, .135), (.300, .085), (.355, .060), (.330, .035), (.295, .005), (.24, -.01)]; E1 = [(.28, .15), (.31, .10), (.40, .02), (.450, -.07), (.415, -.10), (.36, -.11), (.30, -.10)]; E2 = [(.33, .10), (.38, .03), (.46, -.08), (.500, -.19), (.455, -.21), (.38, -.21), (.31, -.19)]
    top = lambda q: np.interp(q, [0, .25, .5, .7, .85, 1], [1.690, 1.705, 1.680, 1.610, 1.50, 1.39]); G = []
    for a, h in zip(zip(L, M1, M2, R, E1, E2), H):
        w = (h-.90)/.83; G.append([(p[0], .90+(top(q)-.90)*w, p[1]) for p, q in zip(a, (0, .25, .5, .7, .85, 1))])
    rel = lambda u, v: (.0075*np.cos(v*math.pi*17)*np.clip(u*1.6, 0, 1)*(1-.5*np.clip(v-.7, 0, .3)/.3)); S = Sheet(np.array(G), np.array([[.030, .026, .026, .034, .030, .024]]*7)*np.array([1.1, 1, 1, 1, 1, .95, .8])[:, None], relief=rel)
    S2 = Sheet([[(-.085, .95, .02), (-.03, .95, .09), (.02, .95, .10)], [(-.12, 1.25, .00), (-.06, 1.25, .10), (.0, 1.25, .13)], [(-.13, 1.50, .02), (-.075, 1.52, .12), (-.03, 1.50, .155)], [(-.12, 1.585, .04), (-.075, 1.60, .125), (-.035, 1.585, .15)]], .016)   # edge of the second valve
    ledge = [curve([(.215, 1.03, .15), (.17, .985, .22), (.08, .965, .27), (-.02, .96, .31)], 10)]
    return [(S, S.lo, S.hi, .012), (S2, S2.lo, S2.hi, .010), (lambda P: tubes(P, ledge[0], np.linspace(.050, .030, 10), .01), [-.10, .88, .08], [.30, 1.10, .38], .03)]
def dolphins():
    """three baroque dolphin heads with flared lips and round water spouts; eyes, brows and lip lines are traced in photograph D"""
    out = []
    def drawn(base, lines, ax, k=(.10, .15)):
        fo = Folds(); va = A3(math.sin(math.radians(51)), 0, math.cos(math.radians(51)))
        for px, w, h_ in lines: fo.add(cast('D', px, base, ax, .7, .5), w, h_, None, k, nf=base)
        fo.done()
        def fn(P):
            d = base(P); m = np.abs(d) < .05
            if m.any(): d[m] = d[m]-fo(P[m])
            return d
        return fn
    f = unit([-.035, .03, .999]); o = A3(-.100, .300, .960); R = frame(f, [.19, .98, 0])                                       # looks straight to the pool, broad bill, rolled a little to its left
    def big0(P):
        q = (P-o)@R; x, u, s = q.T; a = np.abs(s); Q = np.stack([x, u, a], 1)
        d = ellipsoid(q, (-.075, .235, .0), (.272, .262, .232)); d = smin(d, ellipsoid(q, (-.42, .06, .0), (.30, .30, .25)), .12); d = smin(d, ellipsoid(q, (.06, .150, 0), (.135, .085, .185)), .07)
        lip = curve([[.218, .104, 0], [.216, .103, .085], [.196, .096, .155], [.110, .066, .202], [-.05, .004, .226], [-.22, -.062, .236]], 16); d = smin(d, tubes(Q, lip, np.interp(np.linspace(0, 1, 16), [0, .35, 1], [.036, .040, .030]), 0), .022)
        cav = np.maximum(np.sqrt((s/.200)**2+((u+.022-.33*np.minimum(x, 0))/.112)**2)*.12-.12, -.18-x); return smax(d, -cav, .016)+.003*fbm(q, 8, 3, 3)
    big1 = drawn(big0, [([(889, 1587), (896, 1582.5), (904, 1578), (911, 1577.5), (916, 1581)], (.014, .022, .024, .016), (.012, .024, .026, .014)), ([(892, 1590.5), (899, 1586.5), (906, 1582.5), (912, 1582.5)], .013, (-.016, -.024, -.020)), ([(902, 1588), (905, 1592), (911, 1594.5)], .011, (-.018, -.020)), ([(877, 1590.5), (888, 1592), (899, 1597), (911, 1601.5), (924, 1608)], .014, (.014, .020, .016)), ([(880, 1594), (890, 1596.5), (901, 1602), (914, 1607)], .009, -.014), ([(896, 1597), (906, 1599.5), (917, 1603)], .010, .010), ([(884, 1575), (890, 1569), (897, 1565)], .016, -.006)], (0, .95)); eye = cast('D', [(908.5, 1587.5)], big0, (0, .95), .7, .5)[0]
    def big(P):
        q = (P-o)@R; x, u, s = q.T; d = smin(big1(P), sphere(P, eye-.012*unit(eye-A3(-.2, .5, .7)), .034), .005)
        j = np.sqrt((s/.188)**2+((u+.030)/.086)**2); jaw = np.maximum((j-1)*.10, np.maximum(x-.128+.55*np.clip(u+.02, 0, 1), -.42-x)); dish = np.maximum((np.sqrt((s/.160)**2+((u-.005)/.085)**2)-1)*.09, .070-x); jaw = smax(jaw, -dish, .010); jaw = smax(jaw, -np.maximum(np.hypot((s-.015)*.62, u-.034)-.038, -.20-x), .008); ring = np.hypot((j-.95)*.11, x-.120+.5*np.clip(u+.02, 0, 1))-.013; return smin(smin(d, jaw, .008), np.maximum(ring, u-.02), .006)
    out.append((big, o-[.42, .36, .76], o+[.42, .60, .34], .014))
    f2 = unit([-1., .035, .10]); o2 = A3(1.045, .200, .715); R2 = frame(f2, [0, 1, 0])
    def mid0(P):
        q = (P-o2)@R2; x, u, s = q.T; a = np.abs(s); Q = np.stack([x, u, a], 1)
        d = ellipsoid(q, (-.10, .125, 0), (.185, .150, .140)); d = smin(d, ellipsoid(q, (-.29, .085, .03), (.21, .120, .135)), .09); d = smin(d, ellipsoid(q, (.045, .060, 0), (.115, .055, .085)), .05)
        lip = curve([[.175, .030, 0], [.148, .026, .045], [.06, .016, .100], [-.06, .012, .135], [-.22, .030, .152]], 12); d = smin(d, tubes(Q, lip, np.linspace(.024, .016, 12), 0), .014)
        cav = np.maximum(np.sqrt((s/.110)**2+((u+.040)/.066)**2)*.07-.07, -.26-x); return smax(d, -cav, .010)+.003*fbm(q, 10, 3, 5)
    mid1 = drawn(mid0, [([(1002, 1604), (1007, 1599.5), (1014, 1597.5), (1021, 1599.5)], .015, (.012, .020, .012)), ([(1006, 1609.5), (1011, 1607), (1016, 1604), (1021, 1602)], .010, (-.014, -.020, -.012)), ([(992, 1619), (1003, 1616.8), (1017, 1616.8), (1032, 1614.5), (1045, 1611)], .010, (.010, .014, .010)), ([(996, 1621), (1010, 1620.4), (1026, 1619), (1044, 1615.5)], .008, -.012), ([(1016, 1610), (1027, 1608), (1039, 1604.5)], .012, .007)], (1.1, .7)); eye2 = cast('D', [(1010.5, 1604.2)], mid0, (1.1, .7), .7, .5)[0]
    def mid(P):
        q = (P-o2)@R2; x, u, s = q.T; d = smin(mid1(P), sphere(P, eye2-.010*unit(eye2-A3(1.15, .30, .60)), .020), .004)
        jaw = np.maximum(np.sqrt((s/.082)**2+((u+.070-.16*np.clip(-x, -.1, .3))/.034)**2)*.045-.045, np.maximum(x-.050, -.30-x)); jaw = smax(jaw, -np.maximum(np.hypot(s, u+.052)-.020, -.03-x), .005); return smin(d, jaw, .010)
    out.append((mid, o2-[.22, .17, .24], o2+[.60, .32, .24], .012))
    f3 = unit([-.26, -.62, .74]); o3 = A3(-1.075, .245, .800); R3 = frame(f3, [0, .75, .66])
    def small(P):
        q = (P-o3)@R3; x, u, s = q.T; a = np.abs(s); Q = np.stack([x, u, a], 1); d = ellipsoid(q, (-.12, .035, 0), (.185, .088, .088)); d = smin(d, ellipsoid(q, (-.30, .02, 0), (.17, .10, .10)), .05); lip = curve([[.060, .015, 0], [.045, .008, .045], [.0, -.005, .080], [-.08, -.015, .095]], 9); d = smin(d, tubes(Q, lip, np.linspace(.019, .012, 9), .004), .010); cav = np.maximum(np.sqrt((s/.070)**2+((u+.030)/.040)**2)*.045-.045, -.12-x); d = smax(d, -cav, .008); jaw = np.maximum(np.sqrt((s/.062)**2+((u+.062)/.022)**2)*.03-.03, np.maximum(x-.030, -.18-x)); d = smin(d, jaw, .008); return smin(d, ellipsoid(Q, (-.10, .070, .060), (.020, .016, .016)), .006)
    out.append((small, o3-[.20, .24, .36], o3+[.28, .40, .22], .012)); return out
def nymph_part():
    """the reclining woman: body, long hair that falls over the rock, cloth over the hip, along the legs and under her arm (lines traced in photograph D)"""
    N = body('nymph'); g = N.g; head = part_of(N, ('head',)); hs = N.at('head', [0, 1.505, .03]); face = N.at('head', [0, 1.49, .10]); Hr = N.R('head'); base0 = lambda P: sample(g, P, .06)
    def skull(P): q = (P-hs)@Hr; return smin(ellipsoid(q, (0, .015, -.015), (.135, .150, .160)), ellipsoid(q, (0, .06, -.09), (.125, .120, .110)), .04)
    mass = [curve([hs+[-.02, .02, .03], [.12, .60, .90], [.195, .42, .925], [.250, .27, .905], [.295, .185, .865]], 14)]
    def bulk(P): return smin(skull(P), tubes(P, mass[0], np.interp(np.linspace(0, 1, 14), [0, .35, .8, 1], [.12, .105, .070, .040]), .02), .05)
    lk = [([(938, 1545), (925, 1548), (915, 1557), (911.5, 1569), (914, 1581), (920, 1592), (929, 1602), (935, 1613), (938, 1624)], .030, .030), ([(941, 1551), (930, 1554), (921, 1562), (918.5, 1573), (922, 1585), (929, 1596), (937, 1606), (941.5, 1618)], .026, .034), ([(943, 1557), (935, 1561), (928, 1569), (927, 1580), (931, 1591), (938, 1601), (944, 1611)], .024, .030), ([(943, 1564), (938, 1571), (935, 1581), (937, 1591), (943, 1601), (948, 1608)], .020, .028), ([(915, 1561), (920, 1567), (928, 1569)], .014, -.024), ([(913, 1574), (918, 1578), (924, 1584)], .012, -.020), ([(926, 1588), (934, 1600), (939, 1612)], .010, -.016)]
    hf = Folds()
    for px, w, h_ in lk: hf.add(cast('D', px, bulk, (.2, .85), .6, .5), w, h_, None, (.15, .25), nf=bulk)
    hf.done()
    def hair(P):
        d = bulk(P); m = np.abs(d) < .06
        if m.any(): q = P[m]; u = q@A3(30, -8, 34)+2.2*noise(q, 9, 5); d[m] = d[m]-hf(q)-.0035*(1-2*np.abs(np.sin(u))**.7)
        return smax(d, -ellipsoid((P-face)@Hr, (0, 0, .02), (.092, .125, .105)), .02)
    # cloth: a layer on the far leg and hip, a curtain below the near thigh, a bunch below her arm
    hipL, kneeL, ankL = N.J('upperleg01.L'), N.J('lowerleg01.L'), N.J('foot.L'); hipR, kneeR, ankR = N.J('upperleg01.R'), N.J('lowerleg01.R'), N.J('foot.R'); elR, wrR = N.J('lowerarm01.R'), N.J('wrist.R')
    def layer(P):
        d = np.minimum(base0(P), .055)-.016; hull = smin(cone(P, hipL+[.02, .01, .0], kneeL, .125, .085), cone(P, kneeL, ankL-[.10, -.03, 0], .083, .050), .03); d = smin(d, hull, .03); lim = (P-A3(.985, .80, .42))@unit([-1., .10, .62]); between = (P-(hipL*.45+kneeL*.55))@unit([-.05, -.62, .78])-.045; return smax(smax(d, lim, .012), between, .015)
    fold = lambda t, p=.72: 1-np.abs(np.sin(math.pi*t))**p                                                   # sharp crests at whole numbers, soft valleys
    drop = Sheet([[(1.30, .480, .420), (1.43, .505, .335), (1.61, .445, .210), (1.80, .370, .070), (1.95, .315, -.03)], [(1.315, .400, .475), (1.46, .375, .425), (1.65, .320, .310), (1.83, .290, .165), (1.97, .270, .03)], [(1.345, .300, .490), (1.50, .265, .420), (1.68, .235, .305), (1.86, .225, .170), (2.00, .225, .04)], [(1.40, .205, .445), (1.54, .180, .360), (1.71, .170, .250), (1.88, .170, .130), (2.02, .180, .02)]], .014, relief=lambda u, v: .036*fold(u*3.6+.35*np.sin(v*4+.5)-.25*v)*np.clip(1.15-1.0*v, .15, 1)*np.clip(v*7, .25, 1)-.012)
    bunch = Sheet([[tuple(elR+[.02, -.035, -.03]), tuple(elR*.55+wrR*.45+[0, -.035, -.03]), tuple(elR*.1+wrR*.9+[0, -.045, -.03])], [(.655, .315, .835), (.765, .345, .800), (.875, .390, .745)], [(.625, .240, .815), (.740, .260, .770), (.855, .300, .705)], [(.590, .170, .775), (.715, .175, .725), (.830, .200, .650)]], .022)
    web = Sheet([[(1.08, .775, .340), (1.26, .800, .250), (1.44, .755, .150), (1.64, .625, .055), (1.84, .490, -.030)], [(1.10, .715, .410), (1.29, .735, .320), (1.47, .700, .225), (1.66, .585, .115), (1.85, .455, .005)], [(1.13, .640, .490), (1.33, .665, .400), (1.50, .650, .300), (1.68, .545, .180), (1.86, .425, .035)]], .016, relief=lambda u, v: .026*fold(u*2.6+.3*np.sin(v*5+1)-.2)*np.clip(1.25-v, .3, 1)-.008)
    def cloth(P): return np.minimum(np.minimum(smin(layer(P), web(P), .025), drop(P)), bunch(P))
    near = lambda P: np.minimum(cloth(P), base0(P))
    tr = [([(1019.5, 1545.5), (1023.5, 1551.5), (1031, 1557.5), (1043, 1561), (1055, 1562.5)], .024, .019), ([(1020, 1546), (1025, 1552), (1034, 1558.5), (1048, 1561.5)], .018, .020), ([(1030, 1543), (1034, 1550), (1043, 1556), (1058, 1560.5)], .020, .024), ([(1025.5, 1546), (1030, 1552.5), (1040, 1558.5)], .013, -.014), ([(1036, 1543), (1040, 1549), (1050, 1555.5)], .013, -.014), ([(1042, 1536.5), (1047, 1543), (1055, 1552), (1064, 1561)], .022, (.022, .026, .020)), ([(1049, 1539.5), (1056, 1547.5), (1064, 1555)], .014, -.014), ([(1056, 1540), (1064, 1549), (1074, 1558)], .022, (.012, .014, .010)), ([(1050, 1593), (1056, 1602), (1066, 1609), (1080, 1613.5), (1098, 1615)], .018, (.022, .026, .018)), ([(1055, 1592), (1063, 1601), (1074, 1607.5), (1090, 1611), (1110, 1611.5)], .017, (.020, .024, .016)), ([(1062, 1591), (1070, 1600), (1080, 1606.5), (1095, 1609)], .015, (.018, .020, .010)), ([(1053, 1593), (1060, 1602.5), (1070, 1608.8), (1084, 1612.3)], .011, -.018), ([(1060, 1590), (1067, 1600), (1077, 1607), (1090, 1610)], .012, -.022), ([(1066, 1590), (1074, 1599), (1084, 1605)], .013, -.022), ([(947, 1602), (955, 1597), (967, 1591), (981, 1586.5), (996, 1583)], .016, (.018, .022, .018)), ([(957, 1607), (966, 1599), (978, 1592), (992, 1588)], .015, (.016, .020, .014)), ([(966, 1610), (974, 1602), (984, 1594.5), (997, 1589)], .015, (.018, .020, .014)), ([(975, 1611), (983, 1603), (992, 1595)], .015, .018), ([(952, 1606), (962, 1599), (974, 1592.5), (988, 1587.5)], .011, -.016), ([(962, 1610), (970, 1601), (981, 1594), (994, 1588.8)], .011, -.016), ([(971, 1611), (979, 1602.5), (988, 1595)], .011, -.016)]
    cf = Folds()
    for px, w, h_ in tr: cf.add(cast('D', px, near, (1.1, .5), .8, .7), w, h_, None, (.14, .22), nf=near)
    cf.done()
    def draped(P):
        d = cloth(P); m = np.abs(d) < .06
        if m.any(): d[m] = d[m]-cf(P[m])
        return d
    top = g.o+g.h*(np.array(g.D.shape)-1); skinf = lambda P: np.where(hd_(P) < 0, smax(sample(g, P, .06), -(skull(P)+.0), .004), sample(g, P, .06)); hd_ = lambda P: np.linalg.norm(P-hs, axis=1)-.30
    return [(base0, g.o, top, .012), (hair, [-.10, .05, .58], [.52, 1.02, 1.12], .012), (draped, [.55, .05, -.12], [2.02, 1.0, 1.0], .010)]
def left_part():
    """second reclining figure on the left; in the photographs only knee, thigh with hanging cloth, shoulder"""
    B = body('left'); g = B.g; top = g.o+g.h*(np.array(g.D.shape)-1); hip, kn, an = B.J('upperleg01.L'), B.J('lowerleg01.L'), B.J('foot.L'); base = lambda P: sample(g, P, .06); m1 = hip*.35+kn*.65; m2 = hip*.80+kn*.20
    def cloth(P):
        d = np.minimum(base(P), .055)-.012; ax = unit(kn-hip); t = (P-hip)@ax; L = np.linalg.norm(kn-hip); band = smax(d, np.maximum(-.02-t, t-L*.70), .010)
        q = P-(m1+m2)/2; s_ = q@unit([kn[0]-hip[0], 0, kn[2]-hip[2]]); o_ = q@unit([-(kn[2]-hip[2]), 0, kn[0]-hip[0]]); o_ = -o_ if unit([-(kn[2]-hip[2]), 0, kn[0]-hip[0]])[2] < 0 else o_; y = P[:, 1]; w = .5*np.abs((m1-m2)@unit([kn[0]-hip[0], 0, kn[2]-hip[2]]))+.05*(.60-y); cur = np.maximum(np.maximum(np.abs(s_)-w, np.abs(o_-.075-.10*np.clip(.55-y, 0, .5))-.030), np.maximum(y-hip[1]*.5-kn[1]*.5, .06-y)); u = s_*34+.9*np.sin(y*6)+1.1*np.sin(s_*23+1); cur = cur-.026*(1-np.abs(np.sin(u))**.75)+.008; u2 = t*40+1+.8*np.sin(t*19); band = band-.012*(1-np.abs(np.sin(u2))**.8); return smin(band, cur, .02)
    hs = B.at('head', [0, 1.52, .0]); Hr = B.R('head')
    def hair(P): q = (P-hs)@Hr; d = smin(ellipsoid(q, (0, .02, -.02), (.118, .125, .140)), ellipsoid(q, (0, -.02, -.12), (.09, .10, .08)), .04); u = np.arctan2(q[:, 0], q[:, 1]+.05)*9+3*noise(P, 7, 3)+q[:, 2]*20; return smax(d-.008*(1-2*np.abs(np.sin(u))**.7), -ellipsoid(q, (0, -.045, .085), (.08, .11, .085)), .015)
    lo = np.minimum(np.minimum(hip, kn), an)-[.25, .5, .2]; hi = np.maximum(np.maximum(hip, kn), an)+[.25, .25, .35]; lo[1] = .04
    return [(base, g.o, top, .014), (cloth, lo, hi, .010), (hair, hs-.24, hs+.24, .012)]
def child_part():
    """head and shoulder of the child behind the big dolphin"""
    c = A3(-.400, .885, .735); f = unit([-.75, .10, .55]); R = frame(f)
    def fn(P):
        q = (P-c)@R; d = ellipsoid(q, (-.008, .010, 0), (.104, .104, .092)); a, e = worley(P+.02*np.stack([noise(P, 11, 40+w) for w in range(3)], 1), 17., 5); d = d-(.034*np.clip(e-a, 0, .6)+.008*noise(P, 32, 6))*sst(-q[:, 0]+.06, 0, .05); fa = ellipsoid(q, (.045, -.030, 0), (.062, .070, .068)); d = smin(d, fa, .012); d = smin(d, ellipsoid(q, (.112, -.028, 0), (.016, .014, .013)), .012); d = smin(d, ellipsoid(q, (.075, -.052, .032), (.028, .026, .024)), .02); d = smin(d, ellipsoid(q, (.075, -.052, -.032), (.028, .026, .024)), .02); d = smax(d, -ellipsoid(q, (.105, .000, .030), (.012, .010, .014)), .010); d = smax(d, -ellipsoid(q, (.105, .000, -.030), (.012, .010, .014)), .010)
        b = smin(cone(P, c+[.01, -.07, .0], c+[.05, -.15, .01], .046, .055), ellipsoid(P, c+[.07, -.27, .0], (.125, .150, .115)), .05); return smin(d, b, .015)
    return [(fn, c-[.32, .46, .20], c+[.24, .16, .36], .014)]
def putto_part():
    """boy who sits turned away, leans back on his right arm and looks down over his shoulder"""
    B = body('putto'); g = B.g; top = g.o+g.h*(np.array(g.D.shape)-1); H = B.V0[:mh.NB, 1].max(); hc = B.at('head', [0, H-.088, .012]); R = B.R('head'); S = B.S/1.55
    fat = [(B.J('upperarm01.R'), B.J('lowerarm01.R'), .046, .040), (B.J('lowerarm01.R'), B.J('wrist.R'), .042, .031), (B.J('upperleg01.R'), .55*B.J('upperleg01.R')+.45*B.J('lowerleg01.R'), .078, .074)]; ey = [c for c, r in B.eyes]
    def flesh(P):
        d = sample(g, P, .06)-.006
        for a_, b_, r0, r1 in fat: d = smin(d, cone(P, a_, b_, r0*S, r1*S), .02)
        for c in ey: d = smin(d, sphere(P, c, .019*S), .003)
        return d
    def curls(P):                                             # hair grows from the skull: hairline from the forehead over the ears to the nape, thick locks
        p = (P-hc)@R/B.S+[0, -.088, .012]; x, y, z = p.T; line = np.interp(z, [-.06, -.02, .035, .07, .11], [-.175, -.160, -.105, -.062, -.052])+.010*np.sin(x*95+z*40)
        a, e = worley(P+.022*np.stack([noise(P, 10, 30+w) for w in range(3)], 1), 15., 3); d = sample(g, P, .06)-.012-.030*np.clip(e-a, 0, .6)-.008*noise(P, 30, 5)-.010*sst(y, -.09, -.02)
        return smax(d, np.maximum((line-y)*B.S, (np.linalg.norm(p-[0, -.088, .012], axis=1)-.155)*B.S), .010)
    out = [(flesh, g.o, top, .012), (curls, hc-.24, hc+.24, .005)]
    # his twin on the other side of Venus (half hidden in photograph A): mirrored, a little lower and turned
    ry = rot('y', -9); c = A3(-.16, 0, 0); a0, t = A3(-.83, 0, 0), A3(.08, -.012, -.09); mv = lambda P: ((P-t-a0)@ry+a0)*[-1, 1, 1]+c; bk = lambda q: ((q-c)*[-1, 1, 1]-a0)@ry.T+a0+t
    q = bk(np.array([[x, y, z] for x in (g.o[0], top[0]) for y in (g.o[1], top[1]) for z in (g.o[2], top[2])])); hq = bk(hc)
    return out+[(lambda P: flesh(mv(P)), q.min(0), q.max(0), .012), (lambda P: curls(mv(P)), hq-.25, hq+.25, .005)]
SLAB = .115
def foam_part():
    """curls of foam round the feet of Venus and the hem of her robe"""
    foam = curve([(-.47, .96, .10), (-.46, .975, .30), (-.36, .985, .47), (-.20, .975, .56), (-.02, .965, .56), (.12, .955, .49), (.20, .95, .40)], 22); low = curve([(-.58, .84, .16), (-.53, .84, .40), (-.38, .83, .60), (-.18, .82, .68), (.06, .84, .66), (.22, .86, .55), (.30, .88, .44)], 22); t = np.arange(22)
    def fn(P):
        e = tubes(P*[1, .9, 1]+[0, .094, 0], foam, .054+.014*np.sin(t*1.9), 0); e = smin(e, tubes(P, low, .062+.014*np.sin(t*1.3+1), 0), .05); m = np.abs(e) < .12; q = P[m]
        w = q+.05*np.stack([noise(q, 7, 70+z) for z in range(3)], 1); a, b = worley(w*[1, 1.2, 1], 11., 7); e[m] = e[m]-.022*(1-1.6*a)-.010*np.sin(18*a+8*noise(w, 5, 3))-.016*fbm(q, 5, 2, 8); return e
    return [(fn, A3(-.74, .70, -.02), A3(.46, 1.12, .82), .03)]
def rock_part():
    """base block with straight walls, on it hewn rock and waves that carry the figures"""
    E = lambda c, r: (lambda P: ellipsoid(P, c, r)); h0 = SLAB
    blobs = [E((-.12, .42, .20), (.43, .565, .36)), E((-.02, .40, -.20), (.64, .50, .50)), E((.70, .34, -.18), (.46, .52, .40)), E((1.10, .22, .02), (.62, .36, .40)), E((1.60, .12, -.06), (.54, .22, .32)), E((-.80, .28, .16), (.60, .42, .46)), E((-.84, .33, -.16), (.44, .53, .40)), E((-1.35, .14, .16), (.58, .24, .36)), E((-1.80, .10, .16), (.34, .15, .30)), E((.42, .16, .52), (.42, .22, .30)), E((-.35, .14, .70), (.52, .24, .32)), E((.10, .16, -.60), (1.26, .30, .32)), E((1.95, .15, -.10), (.20, .09, .13)), E((.62, .15, .60), (.36, .135, .20)), E((.30, .15, .80), (.17, .13, .14)), E((1.55, .13, .20), (.42, .085, .17)), E((.65, .70, .05), (.23, .235, .25)), E((-.72, .69, -.04), (.23, .235, .25))]
    waves = [((-1.05, .20, -.42), .24, .15, .035, -40, 200, 160), ((.95, .20, -.48), .25, .15, .035, -40, 210, 200), ((.05, .34, -.62), .22, .13, .03, -40, 215, 185), ((-1.86, .17, .26), .13, .085, .022, -50, 200, 20), ((1.62, .16, -.42), .17, .10, .025, -50, 205, 170)]
    from rocks import crest
    tip = curve([(1.80, .20, .02), (1.98, .215, -.07), (2.10, .205, -.13), (2.19, .215, -.17)], 8)
    def fn(P):
        d = None
        for b in blobs: e = b(P); d = e if d is None else smin(d, e, .08)
        for c, R, r0, r1, a0, a1, yaw in waves: d = smin(d, crest(P, c, R, r0, r1, a0, a1, 0, .06, 9, 1., yaw)*.9, .05)
        o = outline(P); y = P[:, 1]; m = np.abs(d) < .14; q = P[m]
        if len(q): f_, e_ = facet(q*[1, .8, 1]+.05*np.stack([noise(q, 3.1, 60+k) for k in range(3)], 1), 4.6, 23); w_ = np.sin(q@A3(6, 30, 5)+3.4*noise(q, 2.4, 9)+1.5*noise(q, 6, 19)); d[m] = d[m]-.015*f_-.013*(1-np.abs(w_))**1.3-.013*fbm(q*[1, 1.6, 1], 8, 4, 5)
        d = smax(d, o+.035+.22*np.clip(y-h0, 0, .8), .04)
        d = smin(d, smax(o+.02, y-h0-.012-.016*fbm(P*[1, 0, 1], 6, 3, 4), .02), .04)                           # the hewn surface of the block shows between the figures
        stone = box(P, (1.900, .165, .080), (.110, .075, .085), rot('y', 40)@rot('x', -24)@rot('z', 10), .030)+.022*fbm(P, 6, 4, 11)+.012*facet(P, 9, 4)[0]; d = smin(d, stone, .015)
        d = smin(d, tubes(P, tip, np.linspace(.085, .012, 8), .02)+.012*fbm(P, 11, 3, 3), .05)
        return smax(d, h0-.03-y, .003)
    return (fn, [-2.25, .06, -1.12], [2.30, 1.14, 1.20], .012)
def slab():
    """the cut base block as a clean body: straight walls with a worn upper edge, two open drains, a joint beside the big dolphin -> V, F"""
    rng = np.random.default_rng(5); Q = [np.array(p) for p in PLAN]; n1 = A3(.442, 0, .897)[[0, 2]]; n2 = A3(-.37, 0, .93)[[0, 2]]
    def notch(a, b, n, d): return [np.array(a), np.array(a)-n*d, np.array(b)-n*d, np.array(b)]
    out = []
    for i, p in enumerate(Q):
        if i == 2: out += notch(Q[2], Q[3], n1, .24); continue
        if i == 3: continue
        out.append(p)
        if i == 4: out += [p+np.array([-.022, .018])-n1*.045, p+np.array([-.030, .024])]                       # joint
        if i == 10: t = unit(Q[11]-Q[10]); m = Q[10]+t*.115; out += notch(m-t*.02, m+t*.115, n2, .20)
    P = []
    for i in range(len(out)):
        a, b = out[i-1], out[i]; k = max(1, int(np.linalg.norm(b-a)/.16)); P += [a+(b-a)*j/k for j in range(k)]
    P = np.array(P); n = len(P); e = np.roll(P, -1, 0)-np.roll(P, 1, 0); e /= np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None]; N = np.stack([-e[:, 1], e[:, 0]], 1); ar = (P[:, 0]*np.roll(P[:, 1], -1)-np.roll(P[:, 0], -1)*P[:, 1]).sum(); N = N if ar < 0 else -N
    w = .5+.5*noise(np.stack([P[:, 0], 0*P[:, 0], P[:, 1]], 1), 4, 3); c = .006+.016*w**2; q0 = P+N*.0; q1 = P-N*c[:, None]; h = SLAB
    V = np.concatenate([np.column_stack([q0[:, 0], np.zeros(n), q0[:, 1]]), np.column_stack([q0[:, 0], h-c*.9, q0[:, 1]]), np.column_stack([q1[:, 0], np.full(n, h), q1[:, 1]])]); i = np.arange(n); j = (i+1) % n; F = np.concatenate([np.stack([i, j, j+n], 1), np.stack([i, j+n, i+n], 1), np.stack([i+n, j+n, j+2*n], 1), np.stack([i+n, j+2*n, i+2*n], 1)])
    sys.path.insert(0, HERE+'/v3'); from kit import earclip; cap = earclip(q1 if ar > 0 else q1[::-1]); cap = cap if ar > 0 else n-1-cap; F = np.concatenate([F, cap[:, ::-1]+2*n]); 
    T = V[F]; nn = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); up = nn[-len(cap):, 1]
    if up.sum() < 0: F[-len(cap):] = F[-len(cap):, ::-1]
    m = nn[:2*n]; c0 = np.array([0, 0, .1]); out_ = np.einsum('ij,ij->i', m, V[F[:2*n]].mean(1)-c0).sum()
    if out_ < 0: F[:4*n] = F[:4*n, ::-1]
    return V, F
# ---------------------------------------------------------------- the robe
def robe_parts():
    b = body('venus'); S = sample; g0 = part_of(b, ('head', 'neck', 'arms')); g1 = blurred(g0, .020); g2 = blurred(g0, .045); far = float(g0.D.max())
    def cling(P):                                              # thin wet cloth over the body, hollows bridged
        a = S(g0, P, far); return np.where(a > .055, .3, np.minimum(a-.007, np.minimum(S(g1, P, far)-.012, S(g2, P, far)-.020)))
    return b, cling
def build(h=.006, parts=('venus', 'nymph', 'left', 'putto', 'shell', 'fish', 'rock')):
    """-> field f(P), info"""
    b, cling = robe_parts(); J = b.J; far = .06
    # ---- head
    az, el = math.radians(-41), math.radians(22); fw = A3(math.sin(az)*math.cos(el), math.sin(el), math.cos(az)*math.cos(el)); up = unit(A3(0, 1, 0)-fw*fw[1]); roll = rot(fw, 4); up = roll@up; lf = np.cross(up, fw); HR = np.stack([lf, up, fw], 1); hc = A3(-.322, 3.010, .233); head = Head(hc, HR, 1.02)
    neck0 = J('neck01'); neck1 = head.out([0, -.048, .012])
    # ---- standing leg and torso in cloth: region limits
    armR = [J('upperarm01.R'), J('lowerarm01.R'), J('wrist.R'), b.T('finger3-3.R')]; armL = [J('upperarm01.L'), J('lowerarm01.L'), J('wrist.L'), b.T('finger3-3.L')]
    kneeL, ankL, hipL = J('lowerleg01.L'), J('foot.L'), J('upperleg01.L'); kneeR, ankR, hipR = J('lowerleg01.R'), J('foot.R'), J('upperleg01.R')
    # the robe hangs as a slender column around the standing leg; widths measured in the photographs from two directions
    YC = [.88, 1.05, 1.20, 1.30, 1.45, 1.60, 1.75, 1.90, 2.05, 2.20, 2.35, 2.50, 2.62, 2.72, 2.80]
    CX = [-.11, -.12, -.13, -.145, -.165, -.165, -.165, -.17, -.17, -.17, -.17, -.165, -.155, -.15, -.15]; CZ = [.21, .22, .235, .26, .285, .285, .285, .295, .30, .30, .30, .29, .275, .27, .27]
    RC = [.235, .208, .192, .180, .176, .163, .176, .195, .212, .226, .234, .232, .206, .165, .105]
    from scipy.interpolate import PchipInterpolator as PI
    yf = np.linspace(YC[0], YC[-1], 200); cx, cz, rc = [np.convolve(np.pad(PI(YC, q)(yf), 9, 'edge'), np.hanning(21)[1:-1]/np.hanning(21).sum(), 'valid') for q in (CX, CZ, RC)]
    def column(P, folds=True):
        x, y, z = P.T; X = x-np.interp(y, yf, cx); Z = z-np.interp(y, yf, cz); r = np.interp(y, yf, rc); e = 1+.10*sst(y, 1.7, 2.1); a = np.arctan2(X, Z); q = np.hypot(X/e, Z/(2-e)*1.0); d = (q-r)*.94
        if folds:                                                 # hanging folds, deep at the back and on her right side, quiet where the photographs show their own lines
            bk = sst(np.abs(np.arctan2(np.sin(a+.35), np.cos(a+.35))), .95, 1.7); t = sst(2.70-y, .0, 1.2)
            u = a*6.1+.7*np.sin(a*1.9+.6)+.35*np.sin(y*2.1+a*2.2); f = 1-np.abs(np.sin(u))**.72; u2 = a*12.7+1.+.8*np.sin(a*3+y*2.6); f2 = 1-np.abs(np.sin(u2))**.8
            w_ = .62+.75*noise(np.stack([a*1.7, y*.7, 0*y], 1), 1., 41); d = d-((.034*f*w_+.010*f2)*(.30+.70*t)-.010*t)*bk
        return smax(smax(d, y-2.80, .03), .88-y, .02)
    fo = Folds(); va = A3(math.sin(math.radians(51)), 0, math.cos(math.radians(51)))
    nl_n = unit([-.20, .93, .34]); nl_p = A3(-.12, 2.828, .337); trunk = part_of(b, ('head', 'neck', 'arms'))
    from scipy.ndimage import gaussian_filter
    hang = Grid(gaussian_filter(trunk.D, (.030/b.g.h, .120/b.g.h, .030/b.g.h)), b.g.o, b.g.h)
    def cloth0(P):
        """robe without its drawn folds"""
        y = P[:, 1]; c = cling(P)+.010*sst(1.55-y, 0, .25); e = sample(hang, P, .06); c = smin(c, np.where(e > .055, .3, e-.012), .03); c = smin(c, column(P), .035)
        return smin(c, np.minimum(ellipsoid(P, (-.302, 2.648, .436), (.074, .068, .076)), ellipsoid(P, (-.130, 2.630, .420), (.074, .070, .074))), .04)
    TR = [  # (points in photograph D, half width, height)
     # ribbons from the hand to the knot
     ([(954.5, 1346), (954, 1357), (953.2, 1366), (951.7, 1375), (950.6, 1383), (950.5, 1391)], (.016, .018, .016), (.016, .022, .018)), ([(959, 1351), (959.2, 1361), (957.8, 1369), (955.6, 1377), (954, 1386), (953.4, 1394)], (.016, .019, .017), (.016, .024, .020)),
     ([(963.2, 1366), (963.8, 1376), (963, 1385), (961.5, 1394)], .017, (.018, .014)), ([(967, 1370), (968.6, 1378), (968, 1387), (965.5, 1398)], .018, (.014, .012)),
     ([(956.6, 1350), (956.6, 1361), (954.6, 1371), (952.4, 1381), (951.8, 1388)], .012, -.018), ([(961, 1357), (960.8, 1366), (960, 1374), (957.6, 1383), (956, 1392)], .014, -.022), ([(971, 1373), (972, 1383), (971, 1391)], .016, -.018), ([(944.5, 1348), (944.5, 1362), (945, 1376), (946, 1388)], .022, .006),
     # knot
     ([(953.6, 1393), (952.4, 1398), (949.4, 1402.6), (945.4, 1406), (942.4, 1410), (940.6, 1415)], (.018, .021, .017), (.026, .034, .020)), ([(944, 1394), (947.4, 1397), (951, 1402)], .017, .022), ([(945, 1404), (947.6, 1400), (951.6, 1395)], .015, .020),
     # sweep round the hip and down between the thighs
     ([(956.5, 1404), (952.4, 1411), (948.4, 1416.5), (945.6, 1423), (944.6, 1431), (944.6, 1444), (945.4, 1458), (947, 1468)], (.017, .020, .018, .015), (.014, .024, .022, .014)), ([(951.6, 1406), (947.4, 1411), (944.6, 1415.5), (943, 1421), (942.4, 1428)], .014, -.016), ([(959.5, 1408), (954, 1415), (950, 1421), (948, 1428), (947.4, 1438), (947.4, 1450), (947.8, 1461), (949, 1467)], (.013, .015, .016, .014), (-.010, -.020, -.026, -.014)),
     ([(967.4, 1388), (965.2, 1398), (961.4, 1407), (956, 1414)], .020, -.008),
     # hanging folds below the knee
     ([(946.8, 1472), (950, 1484), (954, 1498), (955.4, 1512), (953.6, 1534)], (.016, .026, .030), (.016, .030, .038)), ([(952.6, 1481), (956.8, 1493), (958.8, 1506), (958, 1534)], (.014, .018, .020), (.018, .026, .030)), ([(958.4, 1487), (963.4, 1498), (966, 1510), (966.6, 1534)], (.014, .020, .024), (.018, .032, .042)), ([(966.6, 1498), (970.2, 1509), (971, 1534)], (.014, .018), (.018, .030)), ([(972.4, 1502), (976, 1513), (978.4, 1534)], (.015, .020), (.018, .030)),
     ([(948.4, 1474), (954.2, 1487), (958.2, 1497), (960.8, 1508), (961.6, 1526)], (.010, .013, .015), (-.012, -.022, -.030)), ([(955.4, 1484), (961, 1495), (963, 1510), (963, 1526)], .010, (-.010, -.016)), ([(971, 1500), (974, 1511), (975, 1526)], .010, (-.010, -.020)), ([(978, 1505), (982, 1516), (984, 1528)], .016, (-.020, -.030)),
     ([(953.4, 1475), (960.4, 1483), (968.4, 1495), (978, 1508), (986, 1522)], (.014, .020, .020), (-.028, -.042, -.036)),
     # robe behind the bent leg
     ([(980.6, 1408), (979.4, 1424), (976.4, 1439), (973.6, 1454), (974.6, 1466)], (.013, .014, .012), (.012, .018, .014)), ([(986.4, 1408), (984.6, 1424), (981.8, 1440), (981, 1456), (983, 1474)], .014, (.012, .016, .010)), ([(983.6, 1410), (981.6, 1425), (978.6, 1440), (977.4, 1455), (979, 1470)], .010, -.014), ([(976.6, 1412), (974.6, 1424), (971.8, 1436)], .012, -.016),
     ([(984, 1350), (983.6, 1362), (983.4, 1378), (983.6, 1392), (983.4, 1410), (982.6, 1436)], (.012, .015, .016, .014), (.012, .020, .016, .010)), ([(988.6, 1345), (988, 1362), (987.6, 1380), (988.4, 1396), (989.2, 1414), (988.4, 1440)], .015, (.008, .014, .014, .008)), ([(985.8, 1348), (985.8, 1366), (985.6, 1384), (986, 1404), (985.6, 1430)], .013, (-.014, -.018, -.012)), ([(977, 1372), (976.4, 1386), (975.4, 1402), (975, 1420)], (.034, .034, .026), (-.034, -.026, -.010)), ([(969.6, 1366), (970.4, 1380), (969, 1396), (965.6, 1410)], (.016, .020, .018), (.016, .014, .008))]
    SF = [  # short sleeve and the gathered cloth between hand and neck
     ([(954, 1324.5), (959, 1320.5), (965, 1316.5), (972, 1313.5)], (.012, .014, .012), .022), ([(956.5, 1328.5), (963, 1323), (969, 1318.4), (975, 1316)], (.012, .014, .012), .022), ([(959.5, 1333), (966, 1327), (971, 1321)], .013, .013), ([(955.5, 1326.6), (961, 1322), (967, 1317.6), (973, 1315)], .013, -.026), ([(958, 1331), (964.5, 1325), (970, 1320)], .013, -.026),
     ([(963, 1326), (967, 1335), (970.6, 1345)], (.014, .020), .010), ([(967.4, 1326), (970.6, 1334), (973.6, 1343)], (.012, .018), -.010), ([(972, 1321), (974.6, 1331), (977, 1340)], (.014, .022), .010), ([(978.4, 1320), (976, 1328), (975.4, 1336)], .014, -.008), ([(983, 1322), (982, 1330), (983, 1338)], .020, .007)]
    for px, w, h_ in TR: fo.add(cast('D', px, cloth0), w, h_, None, (.18, .22) if np.max(h_) > 0 else (.12, .12), nf=cloth0)
    # her right side and the back, not visible in the photographs: long lines that hang from shoulder and hip
    for a0, y0, a1, y1, w, h_ in ((-1.15, 2.05, -.75, 1.35, .022, .020), (-1.45, 2.12, -1.05, 1.0, .026, .024), (-.80, 1.75, -.45, 1.0, .020, .020), (-1.75, 2.35, -1.45, 1.0, .026, .022), (-.45, 1.62, -.2, 1.0, .018, .018)):
        yy = np.linspace(y0, y1, 7); aa = np.interp(yy, [y1, y0], [a1, a0]); q = np.stack([np.interp(yy, YC, CX)+np.sin(aa)*.17, yy, np.interp(yy, YC, CZ)+np.cos(aa)*.17], 1); fo.add(q, w, h_, cloth0, (.3, .25))
    fo.done()
    slit = cast('D', [(986, 1341), (985, 1350), (984, 1359), (983, 1369), (982, 1380), (981.5, 1392)], cloth0)
    gap = cast('D', [(973.6, 1428), (970.6, 1438), (967.6, 1447), (967.4, 1456), (971.6, 1465), (974.6, 1471)], cloth0); gap = gap-.014*va
    LOV, HIV = b.g.o+.02, b.g.o+b.g.h*(np.array(b.g.D.shape)-1)-.02; nohead = part_of(b, ('head', 'neck')); H1, H2, hn = A3(.085, 2.535, .380), A3(.160, 2.622, .228), unit([.342, -.878, -.335]); hu = (H2-H1)/((H2-H1)@(H2-H1)); SL, EL = armL[0], armL[1]
    def sleeve0(P):
        """short sleeve: cloth from the neck over the shoulder, drooping to a corner behind the arm"""
        s = (P-H1)@hn; c = (P-H1)@hu; e = sample(hang, P, .06); e = np.where(e > .055, .3, e-.016); d = smin(e, cone(P, SL+[.015, .012, -.012], EL+[.02, 0, -.01], .078, .064), .07)-.010; return d-(.004+.030*sst(c, .25, 1.1))*sst(s+.17, 0, .17)
    fs = Folds()
    for px, w, h_ in SF: fs.add(cast('D', px, sleeve0), w, h_, None, (.25, .25), nf=sleeve0)
    fs.done()
    def sleeve(P):
        d = sleeve0(P); s = (P-H1)@hn; m = np.abs(d) < .05
        if m.any(): d[m] = d[m]-fs(P[m])
        d = d-.006*sst(s+.034, 0, .006)+.006*np.exp(-((s+.020)/.0045)**2); d = smax(d, s, .005); d = smax(d, (P-nl_p)@nl_n, .008); return smax(d, -.17-P[:, 0], .05)
    vq = A3(-.505, 2.790, .325)
    def pit(P): q = P-vq; q = q-(q@va)[:, None]*va; return np.linalg.norm(q, axis=1)-.078
    def robe(P):
        c = cloth0(P); m = np.abs(c) < .06
        if m.any(): c[m] = c[m]-fo(P[m])
        c = smax(c, -np.minimum(np.minimum(np.minimum(cone(P, armL[0], armL[1], .072, .070), cone(P, armL[1], armL[2], .070, .052)), cone(P, armL[0]+[.020, 0, -.034], armL[1]+[.018, 0, -.030], .062, .062)), tubes(P, slit, np.array([.022, .022, .022, .020, .016, .008])))+.004, .022); c = smax(c, -(tubes(P, gap, np.array([.010, .022, .030, .031, .024, .012]))), .010); c = smax(c, (P-nl_p)@nl_n, .008); return smax(smin(c, sleeve(P), .008), -pit(P), .03)
    hr_ = max(.0055, min(h, .008)); rg = polygonise(robe, [-.62, .84, -.02], [.30, 2.98, .66], hr_, chunk=300_000)[2] if 'venus' in parts else None
    if rg is not None: rg = Grid(gaussian_filter(rg.D, .0062/hr_, mode='nearest'), rg.o, rg.h)
    hol = cast('D', [(951.5, 1308), (954, 1312), (954.6, 1316.5), (953, 1321)], lambda P: smin(sample(nohead, P, .06), cone(P, A3(-.258, 2.775, .295), neck1, .058, .050), .035))
    def venus(P):
        x, y, z = P.T; d = sample(nohead, P, .06); d = smin(d, cone(P, A3(-.258, 2.775, .295), neck1, .058, .050), .035); d = smax(d, -tubes(P, hol, np.array([.008, .015, .017, .012])), .02); d = smin(d, head(P), .014); d = add(d, P, head.hair, hc-.26, hc+.24, .012)
        c = sample(rg, P, .3); return smin(d, c, .004)
    F = []
    if 'venus' in parts: F.append((venus, LOV, np.maximum(HIV, [.35, 3.40, .8]), .010))
    for n_, fn_ in (('nymph', nymph_part), ('left', left_part), ('left', child_part), ('putto', putto_part), ('shell', shell_part), ('fish', dolphins), ('rock', foam_part)):
        if n_ in parts: F += fn_()
    if 'rock' in parts: F.append(rock_part())
    def f(P):
        d = np.full(len(P), .3)
        for fn, lo, hi, k in F: d = add(d, P, fn, lo, hi, k)
        return smax(d, -P[:, 1], .003)
    def figures(P):
        d = np.full(len(P), .3)
        for fn, lo, hi, k in (F[:-1] if 'rock' in parts else F): d = add(d, P, fn, lo, hi, k)
        return smax(d, -P[:, 1], .003)
    return f, dict(lo=[-2.30, -.02, -1.15], hi=[2.36, 3.42, 1.34], F=F, head=head, b=b, figures=figures, rock=F[-1])
# plan of the base block: straight walls right and left of the big dolphin (four measured points on the right wall), all inside the pedestal top (x +-2.25)
PLAN = np.array([[2.16, -.13], [1.886, .083], [1.237, .398], [.887, .570], [.316, .852], [.17, .985], [-.02, 1.075], [-.24, 1.115], [-.46, 1.085], [-.66, 1.005], [-.90, .895], [-1.129, .802], [-1.48, .690], [-1.825, .575], [-2.04, .43], [-2.12, .16], [-2.10, -.30], [-1.92, -.66], [-1.40, -.90], [-.70, -1.02], [0, -1.06], [.70, -1.02], [1.40, -.90], [1.92, -.66], [2.13, -.36]])
_ol = [None]
def outline(P):
    """signed distance to the plan of the base (negative inside)"""
    if _ol[0] is None:
        X, Z = np.meshgrid(np.arange(-2.7, 2.71, .01), np.arange(-1.7, 1.81, .01), indexing='ij'); q = np.stack([X.ravel(), Z.ravel()], 1); d = np.full(len(q), 1e9); ins = np.zeros(len(q), bool)
        for i in range(len(PLAN)):
            a, b = PLAN[i-1], PLAN[i]; ab = b-a; t = np.clip((q-a)@ab/(ab@ab), 0, 1); d = np.minimum(d, np.linalg.norm(q-a-t[:, None]*ab, axis=1)); c = (a[1] > q[:, 1]) != (b[1] > q[:, 1]); ins ^= c & (q[:, 0] < (b[0]-a[0])*(q[:, 1]-a[1])/np.where(c, b[1]-a[1], 1)+a[0])
        D = np.where(ins, -d, d).reshape(X.shape); _ol[0] = Grid(np.repeat(D[:, None], 3, 1).astype(np.float32), [-2.7, -.01, -1.7], .01)
    return sample(_ol[0], np.stack([P[:, 0], np.zeros(len(P)), P[:, 2]], 1), .5)
def soft(m, s=.75):
    """rounds the finest edges of the field by less than a voxel: weathered stone, no stair steps"""
    from scipy.ndimage import gaussian_filter; from skimage.measure import marching_cubes
    g = m[2]; D = gaussian_filter(g.D, s, mode='nearest'); V, F, _, _ = marching_cubes(D, 0., spacing=(g.h,)*3); V = V+g.o; F = F[:, ::-1] if signed_volume(V, F) < 0 else F; return V, F.astype(np.int64), Grid(D, g.o, g.h)
def final(h=.0065, tris=33600, log=print):
    import finish2
    f, I = build(h); hc = I['head'].c; N = body('nymph'); Pu = body('putto'); nh = N.at('head', [0, 1.52, .04]); ph = Pu.at('head', [0, Pu.V0[:mh.NB, 1].max()-.09, .03])
    lens = [(hc, .17, .42, .75), (A3(-.10, 2.70, .47), .08, .22, .45), (nh, .16, .40, .30), (ph, .12, .30, .35)]
    tex = [(hc, .16, .24, .75), (ph, .13, .20, .30)]
    r = I['rock']; return finish2.finish('venus_group', 'marble_venus', I['figures'], I['lo'], I['hi'], h, tris-8200, lens, tex, maps='venus', rock=(r[0], np.array(r[1])-.03, np.array(r[2])+.03, .014, 7600), hard=slab(), log=log)
if __name__ == '__main__':
    BX = [float(x) for x in sys.argv[3].split(',')] if len(sys.argv) > 3 else None
    if len(sys.argv) > 1 and sys.argv[1] == 'final': final(*[float(x) for x in sys.argv[2:3]]); sys.exit()
    t = time.time(); h = float(sys.argv[1]) if len(sys.argv) > 1 else .014; parts = sys.argv[2].split(',') if len(sys.argv) > 2 else ('venus', 'nymph', 'left', 'putto', 'shell', 'fish', 'rock')
    f, I = build(h, parts); print('fields %.1f s' % (time.time()-t)); lo, hi = np.array(I['lo']), np.array(I['hi'])
    if len(parts) < 4: L = np.min([q[1] for q in I['F']], 0); H = np.max([q[2] for q in I['F']], 0); lo = np.maximum(lo, L-.03); hi = np.minimum(hi, H+.03)
    if BX: lo = np.array(BX[0::2]); hi = np.array(BX[1::2])
    V, F, g = soft(polygonise(f, lo, hi, h)); print(len(F), V.min(0).round(2), V.max(0).round(2), '%.1f s' % (time.time()-t)); np.savez('/tmp/venus/prev.npz', V=V, F=F)
