"""Leda with the swan (Dezso Lanyi, 1916, marble; the sculptor died in 1951), on the round pedestal in front of the thermal pool.
One smooth distance field: a posed body, head and hair, two hands, the swan, the rough slab. All of it was measured in photographs (cameras of 23 pictures solved
together, outlines of 14 views) and a smooth displacement moves the field onto these outlines; lines read in the pictures are laid on as ridges and grooves.
leda2_data.npz holds the numbers only: body (metres), pose of the head, plan of the swan per height, finger chains, displacement, lines.
Space: metres, x = her left, y up, z = front, origin = middle of the pedestal's lid, on the lid. final() scales by K to the size in the page (1.94 m with the slab).
python3 v3/build.py part statue_thermal   (about 5 minutes)"""
import os, sys, math, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
from vol import *
from venus import curve, unit, add, tubes, Folds, Sheet, sst, A3, Head, soft
from scipy.ndimage import gaussian_filter
K = .716/.749; DATA = HERE+'/leda2_data.npz'
# ---------------------------------------------------------------- slab: a thin rough plate
SLP = np.array([[.298, -.357], [-.379, -.351], [-.391, .252], [.306, .065]])          # plan of the foot (x,z): back left, back right, front right, front left
TOPS = np.array([[.298, -.357, .075], [-.379, -.351, .092], [-.391, .252, .050], [.306, .065, .052], [-.040, -.215, .130], [-.09, -.10, .098], [-.14, .02, .066], [-.15, .17, .050], [.05, -.31, .120], [.15, -.23, .118], [.07, -.08, .092], [.10, .05, .062], [.27, -.17, .078], [-.27, -.08, .074], [-.27, -.28, .092], [-.37, .0, .066], [.22, .08, .048], [.29, -.05, .058], [-.05, .20, .045]])   # x, z, height of the upper side
def slab_top(x, z):
    d2 = (x[:, None]-TOPS[None, :, 0])**2+(z[:, None]-TOPS[None, :, 1])**2; w = 1/(d2+.0012)**1.6; return (w*TOPS[None, :, 2]).sum(1)/w.sum(1)
def slab(P, fine=True):
    x, y, z = P.T; c = SLP.mean(0); e = np.full(len(P), -9.); q = np.stack([x, z], 1)+.016*np.stack([noise(P*[1, 0, 1], 5., 3), noise(P*[1, 0, 1], 5., 4)], 1)
    for i in range(4):
        a, b = SLP[i], SLP[(i+1) % 4]; t = unit(b-a); n = np.array([t[1], -t[0]]); n = -n if (c-a)@n > 0 else n; e = smax(e, (q-a)@n, .03)
    top = y-slab_top(x, z); side = e-.012*np.clip(1-y/.07, 0, 1)+.010*np.clip(y/.10, 0, 1.3)
    if fine:
        m = (np.maximum(top, side) < .05); r = np.zeros(len(P)); r2 = np.zeros(len(P)); p = P[m]
        if len(p): f1, e1 = facet(p*[1, 1.3, 1], 17, 3); f2, e2 = facet(p+.7, 41, 5); pit = worley(p, 34, 8)[0]; r[m] = .0045*f1+.0020*f2+.004*fbm(p, 14, 3, 2)-.0045*np.clip(.30-pit, 0, .3)/.3; r2[m] = .008*f1+.003*f2+.007*fbm(p*[1, .6, 1], 11, 3, 6)
        top = top-r; side = side-r2
    return smax(smax(top*.94, side, .016), -y, .002)
# ---------------------------------------------------------------- body: the posed figure as a grid; head and hands are left out
def body_grid(Z, h=.006):
    from bodies import quads, catmull, tris, mh; from scipy.spatial import cKDTree
    B = Z['body'].astype(float); V, Q = catmull(B, quads()); F = tris(Q); u, i = np.unique(F, return_inverse=True); V = V[u]; F = i.reshape(-1, 3); F = F if signed_volume(V, F) > 0 else F[:, ::-1]
    g = mesh_grid(V, F, h, .06); I = np.argwhere(g.D < .0599); d, i = cKDTree(B).query(g.o+I*g.h, workers=2); J = I[Z['bad'][i]]; g.D[J[:, 0], J[:, 1], J[:, 2]] = .06
    g.D = gaussian_filter(g.D, .5); return g
# ---------------------------------------------------------------- swan
class Hull:
    """convex plan at every height, from the outlines (support function on 72 directions)"""
    def __init__(s, Z): s.ys = Z['ys']; H = Z['H'].astype(float); W = gaussian_filter(H, (.055/(s.ys[1]-s.ys[0]), 0), mode='nearest'); w = sst(s.ys, .20, .32)[:, None]; s.H = np.ascontiguousarray(H*(1-w)+W*w); s.ax = Z['ax'].astype(float); n = s.H.shape[1]; t = np.arange(n)*2*math.pi/n; s.N = np.stack([np.sin(t), np.cos(t)], 1)
    def __call__(s, P, k=.012): P = np.ascontiguousarray(P, float); o = np.empty(len(P)); _hull(P, s.H, float(s.ys[0]), float(s.ys[1]-s.ys[0]), s.ax, s.N, k, o); return o
@njit(cache=True, parallel=True)
def _hull(P, H, y0, dy, ax, N, k, o):
    m = H.shape[1]; ny = H.shape[0]
    for q in prange(len(P)):
        j = min(max((P[q, 1]-y0)/dy, 0.), ny-1.001); i = int(j); w = j-i; x = P[q, 0]-ax[0]; z = P[q, 2]-ax[1]; M = -9.
        for a in range(m):
            d = x*N[a, 0]+z*N[a, 1]-(H[i, a]*(1-w)+H[i+1, a]*w)
            if d > M: M = d
        S = 0.
        for a in range(m):
            d = x*N[a, 0]+z*N[a, 1]-(H[i, a]*(1-w)+H[i+1, a]*w)-M
            if d > -8*k: S += math.exp(d/k)
        o[q] = (M+k*math.log(max(S/m*12, 1e-9)))*.96
NECK = np.array([[-.226, 1.350, .160], [-.236, 1.310, .150], [-.248, 1.255, .146], [-.254, 1.200, .150], [-.246, 1.140, .158], [-.222, 1.072, .158], [-.181, 1.004, .146], [-.134, .942, .132], [-.082, .872, .130], [-.036, .805, .120], [.01, .73, .10]]); NR = np.array([.044, .040, .036, .036, .039, .044, .053, .063, .077, .097, .13])
def swan_neck(P):
    c = curve(np.column_stack([NECK, NR]), 34); d = tubes(P, c[:, :3], c[:, 3], 0)
    d = smin(d, ellipsoid(P, (-.226, 1.332, .160), (.037, .058, .041), rot('z', 8)), .012)                         # head, then the beak with the knob at its root, the eye
    d = smin(d, tubes(P, curve([(-.222, 1.372, .168), (-.207, 1.43, .171), (-.184, 1.476, .160)], 7), np.array([.022, .0185, .016, .0135, .011, .0085, .006]), 0), .010); d = smin(d, sphere(P, (-.229, 1.380, .186), .0125), .008)
    return smin(d, sphere(P, (-.243, 1.322, .1915), .0075), .0025)
AZ = math.radians(47.)                                                                # the bird's back looks to azimuth 47 degrees (front, her left)
def frame_s(P): q = P-np.array([0, 0, .05]); return q[:, 0]*math.cos(AZ)-q[:, 2]*math.sin(AZ), P[:, 1], q[:, 0]*math.sin(AZ)+q[:, 2]*math.cos(AZ)
YR = [.10, .20, .30, .40, .50, .60, .70, .74]; RX = [-.02, -.06, -.12, -.165, -.19, -.20, -.193, -.19]; RZ = [.12, .12, .105, .095, .10, .12, .145, .15]      # rear edge of the right wing
LX = [-.055, -.053, -.040, -.036, -.044, -.045, -.035, -.02]; LZ = [-.225, -.220, -.168, -.122, -.100, -.095, -.085, -.07]                                          # rear edge of the left wing: round her left leg down to the right heel
def swan_body(P, hull):
    """back and wings: everything of the measured plan that lies in front of the legs"""
    x, y, z = P.T; h = hull(P); a = np.stack([np.interp(y, YR, RX), np.interp(y, YR, RZ)], 1); b = np.stack([np.interp(y, YR, LX), np.interp(y, YR, LZ)], 1); e = b-a; L = np.linalg.norm(e, axis=1); n = np.stack([-e[:, 1], e[:, 0]], 1)/L[:, None]; q = np.stack([x, z], 1)-a; back = -(q*n).sum(1)
    back = np.where(n@np.array([math.sin(AZ), math.cos(AZ)]) > 0, back, -back); s_ = frame_s(P)[0]; top = np.interp(s_, [-.24, -.20, -.17, -.10, -.02, .05, .09, .14, .25], [.60, .715, .735, .79, .84, .80, .755, .735, .73]); return smax(smax(h, back, .030), y-top, .035)
def feathers(P):
    """overlapping feathers in rows round the bird, tips downwards (it stands upright), short above and long below: height above the smooth body"""
    x, y, z = P.T; a = np.arctan2(x-.03, z+.02)*24/(2*math.pi); v = np.clip((.80-y)/.80, 0, 1)**.75*5.5; h = 0.
    for o in (0., .5): u = (a+o) % 1.-.5; w = (v+o+.50*(2*u)**2) % 1.; h = np.maximum(h, w**1.3*(1-sst(w, .93, 1.))+.22*np.exp(-(u/.07)**2)*w)
    return .0030*sst(.80-y, 0, .10)*(h-.45)
def tail_(back=0., wide=1., thick=None):
    """folded tail: a leaf whose tip rests on the slab; rows from above to below, columns across"""
    Y = [.300, .240, .190, .140, .090, .045, .015]; SC = [.040, .045, .048, .053, .060, .066, .070]; HW = [.070, .100, .116, .112, .092, .064, .045]; TC = [.165, .180, .192, .205, .222, .240, .250]; G = []
    for y, c, h, t in zip(Y, SC, HW, TC):
        r = []
        for u in (-1, -.55, 0, .55, 1): S = c+u*h*wide+(.010 if back else 0.); T = t-.030*u*u-back; r.append((S*math.cos(AZ)+T*math.sin(AZ), y, -S*math.sin(AZ)+T*math.cos(AZ)+.05))
        G.append(r)
    return Sheet(np.array(G), np.array([[.010, .018, .026, .018, .010]]*7) if thick is None else thick, .008)
_T = []
WEB = np.array([[-.050, .560, .045, .055], [-.055, .400, .020, .062], [-.055, .260, -.010, .058], [-.055, .150, -.015, .050], [-.060, .070, .000, .050]])          # stone left standing between the legs and the bird
def swan(P, hull):
    if not _T: _T.extend([tail_(), tail_(.034, .80, .030)])
    s_, y, t = frame_s(P); B = swan_body(P, hull); wl = sst(s_, .02, .09)*sst(.13-t, 0, .08)
    front = np.interp(s_, [-.27, -.205, -.160, -.115, -.065, .000, .063, .105, .150, .20], [.24, .195, .215, .325, .270, .212, .182, .245, .315, .32]); yb = (1-wl)*front+wl*np.interp(t, [-.25, -.19, -.05, .08, .15, .20], [.105, .120, .215, .320, .320, .30])+.013*np.abs(np.sin((1-wl)*s_*62+wl*t*52+.6))
    B = B+.016*sst(yb+.085-y, 0, .085); k = .012; h = np.clip(.5-.5*((yb-y)*.85-B)/k, 0, 1); d = (yb-y)*.85*(1-h)+B*h+k*h*(1-h)                                                     # lower edge of the wings
    core = smin(cone(P, (.020, .46, .010), (.025, .26, -.030), .130, .112), cone(P, (.025, .26, -.030), (.035, .04, -.050), .112, .112), .03); d = smin(d, core, .010)
    for a, b, r0, r1, kk in (((.045, .26, .080), (.140, .030, .125), .062, .050, .03), ((.100, .30, .020), (.185, .025, .085), .058, .048, .03), ((.110, .34, -.040), (.128, .08, -.055), .030, .022, .02)): d = smin(d, cone(P, a, b, r0, r1), kk)
    d = smin(d, cone(P, (.045, .37, .052), (.060, .05, .072), .080, .094), .032)                                                                                                    # filling under the wing, towards the front
    m = np.abs(d) < .03; d[m] = d[m]-feathers(P[m]); d = smin(d, swan_neck(P), .045); d = smin(d, _T[1](P), .02); d = smin(d, _T[0](P), .009); c = curve(WEB, 14); d = smin(d, tubes(P, c[:, :3], c[:, 3], 0), .03)
    return smin(d, smin(cone(P, (.004, .24, .120), (-.010, .075, .150), .016, .012), ellipsoid(P, (-.014, .060, .178), (.025, .015, .042), rot('y', -18)), .016), .022)               # foot
FAN = [  # long feathers of the left wing: they fan out to the slab from the tail round her left side to the right heel (seen from her left and from behind): root on the wing, tip on the slab
 ((-.030, .58, -.085), (-.050, .090, -.228)), ((-.005, .56, -.100), (-.012, .085, -.198)), ((.025, .53, -.112), (.025, .082, -.186)), ((.060, .50, -.115), (.065, .080, -.166)), ((.100, .48, -.100), (.110, .076, -.135)),
 ((.140, .46, -.060), (.160, .070, -.095)), ((.175, .44, .000), (.205, .066, -.040)), ((.200, .42, .070), (.235, .060, .030)), ((.210, .40, .120), (.250, .055, .100))]
def fan(P):
    d = None; ax = np.array([.03, 0, -.02])
    for a, b in FAN:
        a, b = np.array(a), np.array(b); o = (a+b)/2-ax; o[1] = 0; o = o/np.linalg.norm(o); c = curve(np.array([[*a, .024], [*(a+(b-a)*.33+o*.016), .034], [*(a+(b-a)*.68+o*.014), .031], [*b, .019]]), 9); e = tubes(P, c[:, :3], c[:, 3], 0); d = e if d is None else smin(d, e, .021)
    return d
# ---------------------------------------------------------------- hands: chains of the fingers, read in two pictures
class HandR:
    """on the neck of the swan; order: index, middle, ring, little"""
    def __init__(s, W, D): s.W = np.asarray(W, float); s.D = [(d[:, :3].astype(float), d[:, 3].astype(float)) for d in D]
    def __call__(s, P):
        d = None; pal = None
        for X, r in s.D: c = curve(np.column_stack([X, r]), 9); e = tubes(P, c[:, :3], c[:, 3], 0); d = e if d is None else smin(d, e, .0075)
        for X, r in s.D: e = cone(P, s.W+(X[0]-s.W)*.12, X[0]+[0, 0, -.006], .0255, r[0]*1.25); pal = e if pal is None else smin(pal, e, .020)
        m = np.mean([X[0] for X, _ in s.D], 0); pal = smin(pal, ellipsoid(P, s.W*.42+m*.58+[0, 0, -.012], (.036, .036, .026)), .02); pal = smin(pal, sphere(P, s.W, .0265), .02); I = s.D[0][0]
        th = curve(np.column_stack([np.array([s.W+[.012, -.006, .006], I[0]+[.012, .022, -.012], I[1]+[.006, .026, -.016], I[2]+[.0, .020, -.018]]), [.020, .0165, .0140, .0100]]), 9); d = smin(d, tubes(P, th[:, :3], th[:, 3], 0), .006); return smin(d, pal, .009)
class HandL:
    """in the hair; order: thumb, index, middle, ring, little"""
    def __init__(s, W, D): s.W = np.asarray(W, float); s.D = [(d[:, :3].astype(float), d[:, 3].astype(float)) for d in D]
    def __call__(s, P):
        d = None; pal = None
        for X, r in s.D: c = curve(np.column_stack([X, r]), 9); e = tubes(P, c[:, :3], c[:, 3], 0); d = e if d is None else smin(d, e, .0045)
        for i, (X, r) in enumerate(s.D): e = cone(P, s.W+(X[0]-s.W)*.18, X[0], .0215 if i else .018, r[0]*1.12); pal = e if pal is None else smin(pal, e, .012)
        return smin(d, smin(pal, sphere(P, s.W, .0275), .02), .008)
class Face(Head):
    """head of the scan with its features cut deeper; the eyes are closed, as the photographs show her"""
    def __init__(s, c, R, S):
        Head.__init__(s, c, R, S); D = s.g.D; D = D+.8*(D-gaussian_filter(D, 1.6)); s.fine = Grid(D, s.g.o, s.g.h); s.g = Grid(gaussian_filter(D, .9), s.g.o, s.g.h)
    def face(s, h):
        d = Head.face(s, h); x = h[:, 0]+.002; y = h[:, 1]; m = (h[:, 2] > .04) & (np.abs(x) < .062) & (y > -.076) & (y < .022)
        if m.any():
            X = np.abs(x[m]); Y = y[m]; u = (X-.033)/.016; lash = .0017*np.exp(-((Y+.0045-.0032*u*u)/.0021)**2)*sst(1.25-np.abs(u), 0, .35); lid = .0011*np.exp(-(((X-.033)/.013)**2+((Y-.0035)/.0075)**2)); v = x[m]/.022
            d = d.copy(); d[m] = d[m]+lash-lid+.0012*np.exp(-((Y+.0595-.0018*v*v)/.0017)**2)*sst(1.15-np.abs(v), 0, .3)
        return d
# ---------------------------------------------------------------- hair: a heavy mass that falls behind her left shoulder
class Hair:
    cap = [((0., .022, -.020), (.088, .092, .100)), ((0, -.012, -.062), (.080, .082, .072))]
    front = np.array([[-.135, 1.885, -.045, .034], [-.085, 1.825, .000, .038], [-.042, 1.765, .030, .042], [-.014, 1.710, .045, .044], [-.012, 1.688, .045, .039]])
    mid = np.array([[-.150, 1.890, -.120, .055], [-.085, 1.825, -.090, .052], [-.020, 1.765, -.060, .050], [.012, 1.720, -.028, .046], [.014, 1.695, .000, .040]])
    back = np.array([[-.150, 1.845, -.200, .066], [-.110, 1.770, -.185, .066], [-.080, 1.700, -.150, .060], [-.072, 1.668, -.130, .046]])
    def __init__(s, R, C, S): s.R, s.C, s.S = R, C, S; s.hand = np.full(3, 9.)                      # hand: middle of the hand that lies in the hair (the hair keeps its thickness under it)
    def __call__(s, P, mass=False):
        h = (P-s.C)@s.R/s.S; d = None
        for c, r in s.cap: e = ellipsoid(h, c, r)*s.S; d = e if d is None else smin(d, e, .03)
        for k, L in ((.05, s.back), (.05, s.mid), (.045, s.front)): c = curve(L, 16); d = smin(d, tubes(P, c[:, :3], c[:, 3], 0), k)
        f = ellipsoid(h, (.0, -.016, .088), (.073, .102, .094))*s.S; return smax(d if mass else d+.015*(1-sst(f, .0, .050))*sst(np.linalg.norm(P-s.hand, axis=1), .075, .135), -f, .016)                 # thin at the hairline: no rim round the face
class Web:
    """stone left standing where two parts come closer than 2 r: closing of the field on a small grid, kept as the amount by which the field is lowered"""
    def __init__(s, f, lo, hi, r=.016, h=.004, edge=.03):
        from scipy.ndimage import distance_transform_edt as edt
        s.lo = np.asarray(lo, float); s.hi = np.asarray(hi, float); n = np.ceil((s.hi-s.lo)/h).astype(int)+1; X = [h*np.arange(k) for k in n]; d = f(np.stack(np.meshgrid(*[s.lo[k]+X[k] for k in range(3)], indexing='ij'), -1).reshape(-1, 3)).reshape(n)
        closed = edt(d < r)*h > r; sd = gaussian_filter((edt(~closed)-edt(closed))*h, 1.); w = [sst(np.minimum(x, x[-1]-x), 0, edge) for x in X]; s.g = Grid((np.clip(d-sd-.003, 0, None)*w[0][:, None, None]*w[1][None, :, None]*w[2][None, None, :]).astype(np.float32), s.lo, h)
    def __call__(s, P, d):
        m = (P > s.lo).all(1) & (P < s.hi).all(1)
        if m.any(): d = d.copy(); d[m] = d[m]-sample(s.g, P[m], 0.)
        return d
# ---------------------------------------------------------------- displacement onto the outlines
LO = np.array([-.56, -.06, -.54]); HF = .02
@njit(cache=True)
def _at(U, q, o):
    for k in range(len(q)):
        x = min(max(q[k, 0], 0.), U.shape[0]-1.001); y = min(max(q[k, 1], 0.), U.shape[1]-1.001); z = min(max(q[k, 2], 0.), U.shape[2]-1.001); i = int(x); j = int(y); l = int(z); a = x-i; b = y-j; c = z-l
        for m in range(3): o[k, m] = ((U[i, j, l, m]*(1-c)+U[i, j, l+1, m]*c)*(1-b)+(U[i, j+1, l, m]*(1-c)+U[i, j+1, l+1, m]*c)*b)*(1-a)+((U[i+1, j, l, m]*(1-c)+U[i+1, j, l+1, m]*c)*(1-b)+(U[i+1, j+1, l, m]*(1-c)+U[i+1, j+1, l+1, m]*c)*b)*a
# ---------------------------------------------------------------- the whole figure
class Leda:
    def __init__(s, f=DATA):
        Z = np.load(f); s.B = body_grid(Z); s.hull = Hull(Z); s.R, s.C, s.S = Z['HR'].astype(float), Z['HC'].astype(float), float(Z['HS']); s.head = Face(s.C, s.R, s.S); s.headf = s.head.fine; s.hair = Hair(s.R, s.C, s.S)
        s.nk = [Z['neck01'].astype(float), s.C+s.R@np.array([0, -.075, -.012])*s.S]; s.W = Z['W'].astype(float); s.WL = Z['WL'].astype(float); s.WR = Z['WR'].astype(float); s.hl = HandL(s.W, Z['handL']); s.hair.hand = np.concatenate([Z['handL'][..., :3].reshape(-1, 3).astype(float), s.W[None]]).mean(0); s.hr = HandR(s.WR, Z['handR']); s.U = Z['U'].astype(np.float32)
        s.web = None; s.web = Web(s.base, [-.31, 1.37, -.04], [-.16, 1.57, .15])                                                    # right armpit: no hole between arm and ribs
        s.F = Folds(); s.F.P, s.F.w, s.F.h, s.F.T, s.F.N = [[Z['L'+k].astype(float)] for k in 'PwhTN']; s.F.done(); s.lo, s.hi = s.F.P.min(0)-.05, s.F.P.max(0)+.05
    def back(s, P): o = np.empty((len(P), 3)); _at(s.U, (np.asarray(P, float)-LO)/HF, o); return P-o              # place in the finished figure -> place in the sculpted solids
    def base(s, P):
        hc = s.C; box = lambda D, W: (np.min([X.min(0) for X, _ in D]+[W], 0)-.05, np.max([X.max(0) for X, _ in D]+[W], 0)+.05); d = sample(s.B, P, .06).astype(float)
        m = np.linalg.norm(P-hc, axis=1) < .24; d[m] = smax(d[m], -ellipsoid((P[m]-hc)@s.R/s.S, (0, -.030, .074), (.088, .106, .078))*s.S, .020)          # nothing of the body's own face may show through the scan
        d = add(d, P, lambda q: smin(cone(q, s.nk[0], s.nk[1], .056, .052), s.head(q), .014), hc-[.2, .34, .2], hc+[.2, .2, .2], .02); d = add(d, P, s.hair, hc-[.17, .28, .20], hc+[.27, .16, .24], .014); d = add(d, P, s.hl, *box(s.hl.D, s.W), .005)
        d = add(d, P, lambda q: ellipsoid(q, (-.055, 1.015, .088), (.052, .055, .040)), [-.12, .95, .03], [.01, 1.08, .14], .035); d = add(d, P, lambda q: cone(q, s.WL, s.W, .0275, .0265), np.minimum(s.WL, s.W)-.05, np.maximum(s.WL, s.W)+.05, .012)     # stone between belly and neck; wrist
        d = add(d, P, lambda q: swan(q, s.hull), [-.33, .05, -.24], [.34, 1.52, .36], .018); d = add(d, P, fan, [-.10, .03, -.27], [.30, .64, .17], .020); d = add(d, P, s.hr, *box(s.hr.D, s.WR), .009); return d if s.web is None else s.web(P, d)
    def lines(s, P, d):
        m = (np.abs(d) < .035) & (P > s.lo).all(1) & (P < s.hi).all(1)
        if m.any(): d = d.copy(); d[m] = d[m]-s.F(P[m])
        return d
    def locks(s, P, d):
        """fine locks in the hair, along its fall"""
        hc = s.C; m = (np.abs(d) < .022) & (P[:, 1] > 1.60) & (np.linalg.norm(P-(hc+[.07, -.08, .03]), axis=1) < .30)
        if m.any():
            q = s.back(P[m]); h = s.hair(q); on = np.clip(1-np.abs(h-d[m])/.012, 0, 1)*np.clip((.020-h)/.012, 0, 1); r = q-hc; f = unit(A3(.55, -.80, .10)); u = unit(np.cross(f, [0, .25, 1.])); w = np.cross(f, u); a = r@u; b = r@w; an = np.arctan2(b+.03, a+.02); l = r@f
            big = 1-2*np.abs(np.sin(an*4.2+1.1*noise(q, 6, 3)+6.*l))**.8; mid = 1-2*np.abs(np.sin(an*15+2.2*noise(q, 11, 5)+l*9))**.8; fine = noise(np.stack([an*9, l*5, b*3], 1), 4, 8); d = d.copy(); d[m] = d[m]-on*(.0042*big+.0020*mid+.0008*fine)
        return d
    def __call__(s, P): return smax(s.locks(P, s.lines(P, s.base(s.back(P)))), .055-P[:, 1], .004)
# ---------------------------------------------------------------- weather: soot on the hair, dark seams of the blocks, dirt in the creases, the mended ankle
def st(x, a, b): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
SEAM = [  # height at x=z=0, slope along x, along z, half width, strength, -1: only at the back
 (1.182, .055, -.03, .0030, .55, 0), (1.335, .10, .05, .0026, .33, 0), (1.075, -.02, .09, .0030, .45, -1), (.936, .03, .05, .0032, .50, -1)]
def stain(P, N, A, s):
    """factor on the occlusion map; the shader of the page turns low values into brown dust"""
    x, y, z = P.T; k = np.ones(len(P)); n1 = noise(P, 9, 31); n2 = noise(P, 31, 32); n3 = noise(P, 85, 33); fine = fbm(P, 26, 4, 34); wob = .010*noise(P*[1, .3, 1], 6, 35)+.0035*noise(P*[1, .3, 1], 24, 36); body = (x > -.24) | (z < .02)
    for y0, ax, az, w, dark, side in SEAM:
        Y = y0+ax*x+az*z+wob; m = st(noise(P, 7, int(y0*100)), -.75, .15)*(.55+.45*n2); m = m*st(-z, -.03, .05) if side < 0 else m; m = np.clip(m, 0, 1)*body
        k *= 1-dark*m*np.exp(-((y-Y)/w)**2); k *= 1-.16*m*np.exp(-np.maximum(Y-y, 0)/.020)*(y < Y)*np.clip(.5+.7*n2, 0, 1)
    L = s['L']; q = L.back(P); hair = st(.011-L.hair(q, True), 0, .006)*st(L.hl(q), .001, .006)*st(np.abs(sample(L.B, q, .06)), .002, .006)*(np.linalg.norm(P-s['C'], axis=1) < .36); f = unit(A3(.55, -.80, .10)); r = q-s['C']; n3 = noise(r-np.outer(r@f, f)*.88, 75, 33); so = np.clip(.35+.65*fine+.45*n1, 0, 1)          # soot in streaks along the strands
    k *= 1-hair*(.16+.42*so*st(N[:, 1]*.5-N[:, 2]*.6-N[:, 0]*.35, -.35, .6)); k *= 1-.25*hair*np.clip(n3, 0, 1); k *= 1-.40*st(.62-A, 0, .22)*np.clip(.6+.5*n2, 0, 1)
    k *= 1-.20*st(N[:, 1], .55, .95)*np.clip(.5+.6*fine, 0, 1); k *= 1-.30*np.clip(.45*n1+.75*fine-.12, 0, 1)*st(1.02-y, 0, .75)               # level places; towards the feet more
    r = np.hypot(x+.05, z+.215); q = st(.10-r, 0, .02); a = .262+.25*(x+.05)+wob*.6; b = .222-.30*(x+.05)+wob*.6; k *= (1-q*.34*np.exp(-((y-a)/.0035)**2))*(1-q*.30*np.exp(-((y-b)/.0035)**2))*(1-q*.14*((y < a) & (y > b))); return np.clip(k, .12, 1)
# ---------------------------------------------------------------- light mesh, charts, maps
def shape(h=.0056, tris=23000, stris=2700, log=print):
    """light meshes of figure and slab, everything that hides, and the grids the normals are read from (whole figure; head; right hand)"""
    import finish2, view, props; t0 = time.time(); say = lambda s: log('%s %.0f s' % (s, time.time()-t0), flush=True); view.scene(); L = Leda()
    V, F, g = soft(polygonise(L, [-.48, .03, -.42], [.40, 2.06, .40], h, chunk=120_000), .65); V, F = biggest(V, F, minfrac=.004); SV, SF, _ = soft(polygonise(slab, [-.46, -.02, -.44], [.38, .18, .34], .0058, chunk=120_000), .55); say('field %d + %d' % (len(F), len(SF))); G = [(g.D, g.o, g.h, np.full(3, -9.), np.full(3, 9.))]; L.head.g = L.headf
    fc = L.C+L.R@np.array([0, -.025, .070])*L.S                                           # middle of the face: its own, finest grid
    for lo, hi, hh in (([-.42, 1.575, -.33], [.13, 2.055, .13], .0028), ([-.32, .86, .08], [-.02, 1.09, .27], .0028), (fc-.100, fc+.100, .0019)): f = polygonise(L, lo, hi, hh, chunk=120_000)[2]; G.append((gaussian_filter(f.D, .6), f.o, f.h, np.array(lo)+.006, np.array(hi)-.006))
    say('fine grids'); mid = props.decimate(V, F, 80000)[:2]; smid = props.decimate(SV, SF, 20000)[:2]; occ = (np.concatenate([mid[0], smid[0]]), np.concatenate([mid[1], smid[1]+len(mid[0])]))
    LV, LF = finish2.light(V, F, tris, [(L.C, .14, .34, .65), (RH, .08, .22, .40), (SH, .07, .20, .35)], occ, mid, log, t0); QV, QF = finish2.light(SV, SF, stris, (), occ, smid, log, t0); say('light mesh %d + %d' % (len(LF), len(QF))); return dict(LV=LV, LF=LF, QV=QV, QF=QF, OV=occ[0], OF=occ[1], G=G, C=L.C, R=L.R, S=L.S, L=L)
RH = A3(-.12, .91, .18); SH = A3(-.225, 1.35, .16)                                     # right hand, swan's head: finer triangles and texels there, and on her head
def texels(V, F, U, s, px, log):
    """normal and occlusion map in portions of 150000 texels (keeps the memory small); row 0 = v 0"""
    import bake; from scipy.ndimage import distance_transform_edt; N = vnormals(V, F); ID, B = bake.raster(U, px); ys, xs = np.nonzero(ID >= 0); t = ID[ys, xs].astype(np.int32); b = B[ys, xs].astype(np.float32); del B; miss = ID < 0; del ID; n = len(t); O = np.empty((n, 3), np.float32); W = np.empty((n, 3), np.float32); X = np.empty((n, 3), np.float32); G = [(Grid(D, o, float(h)), lo, hi) for D, o, h, lo, hi in s['G']]
    for k in range(0, n, 150_000):
        c = slice(k, k+150_000); f = F[t[c]]; P = np.einsum('ij,ijk->ik', b[c], V[f]); M = np.einsum('ij,ijk->ik', b[c], N[f]); M /= np.linalg.norm(M, axis=1)[:, None]; H = M.copy()
        for g, lo, hi in G:
            d = np.minimum(P-lo, hi-P).min(1); j = np.nonzero(d > 0)[0]
            if not len(j): continue
            Q = P[j]; I = np.eye(3)*g.h*.9; grad = lambda q: (lambda e: e/np.maximum(np.linalg.norm(e, axis=1), 1e-9)[:, None])(np.stack([sample(g, q+I[i])-sample(g, q-I[i]) for i in range(3)], 1).astype(float))
            for _ in range(3): Q = Q-grad(Q)*np.clip(sample(g, Q), -.011, .011)[:, None]
            e = grad(Q); w = (np.clip(d[j]/.012, 0, 1)*((e*M[j]).sum(1) > .05)*(np.linalg.norm(Q-P[j], axis=1) < .02))[:, None]; H[j] = H[j]*(1-w)+e*w; H[j] /= np.linalg.norm(H[j], axis=1)[:, None]
        Ta, Bt = bake.tangents(V, F, U, t[c], M); m = np.linalg.solve(np.stack([Ta, Bt, M], 2)+1e-9*np.eye(3), H[..., None])[..., 0]; m[:, 2] = np.maximum(m[:, 2], .08); O[c] = m/np.linalg.norm(m, axis=1)[:, None]; W[c] = H*.35+M*.65; X[c] = P
    im = np.zeros((px, px, 3), np.float32); im[ys, xs] = O; del O; iy, ix = distance_transform_edt(miss, return_distances=False, return_indices=True); im = np.clip((im[iy, ix]+1)*127.5+.5, 0, 255).astype(np.uint8); del iy, ix; k = (ys % 2 == 0) & (xs % 2 == 0); ys, xs = ys[k]//2, xs[k]//2; W = W[k].astype(float); X = X[k].astype(float); log('normals', flush=True)
    a = ao(X, W, s['OV'], s['OF'], 32, .14, False); A = np.full((px//2, px//2), np.nan); A[ys, xs] = a; q = np.isnan(A) | (A < .07); iy, ix = distance_transform_edt(q, return_distances=False, return_indices=True); A = .36+.64*np.clip(gaussian_filter(A[iy, ix], 1.35)*1.05, 0, 1)
    f = np.ones_like(A); f[ys, xs] = stain(X, W/np.linalg.norm(W, axis=1)[:, None], A[ys, xs], s); q = np.ones(A.shape, bool); q[ys, xs] = False; iy, ix = distance_transform_edt(q, return_distances=False, return_indices=True); return im, np.clip(np.clip(A*f[iy, ix], .02, 1)*255, 0, 255).astype(np.uint8)
def final(h=.0056, tris=23000, px=2048, log=print, out=None, size=(1.15e6, .34e6), s=None):
    """figure (material marble_leda, with maps) and slab (material marble, no maps) as one node; writes the two maps"""
    import finish2, charts, shutil; from PIL import Image; sys.path.insert(0, HERE+'/v3'); import kit; t0 = time.time(); say = lambda s: log('%s %.0f s' % (s, time.time()-t0), flush=True); out = out or finish2.OUT; TMP = finish2.TMP; os.makedirs(TMP, exist_ok=True); s = s or shape(h, tris, log=log); LV, LF, QV, QF, occ = s['LV'], s['LF'], s['QV'], s['QF'], (s['OV'], s['OF']); part = kit.Part('statue_thermal')
    def prim(V_, N_, C_, F_, U_, mat): q = np.concatenate([F_.reshape(-1, 1), np.round(U_.reshape(-1, 2)*2e4)], 1).astype(np.int64); _, i, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); v = F_.reshape(-1)[i]; part.prims[mat] = dict(P=(V_[v]*K).astype('f4'), N=N_[v].astype('f4'), U=U_.reshape(-1, 2)[i].astype('f4'), C=C_[v].astype('f4'), I=inv.ravel().astype('u4'))
    shade = lambda V_, N_: (np.clip(ao(V_+N_*.004, N_, *occ, 96, .60, True)*1.08, .05, 1)[:, None]*np.ones(3))
    lab, P, E = charts.segment(LV, LF, 78., 230); F2, U = charts.unwrap(LV, LF, lab, P, E, area=finish2.Lens([(s['C'], .15, .26, .70), (RH, .08, .18, .30), (SH, .07, .16, .35)]).factor(LV[LF].mean(1))); charts.report(LV, F2, U, lab, log); say('charts'); im, A = texels(LV, F2, U, s, px, log); say('maps'); fn = [TMP+'leda_%s.jpg' % q for q in ('normal', 'ao')]
    for q in range(90, 62, -3):
        Image.fromarray(im[::-1]).save(fn[0], quality=q, subsampling=0, optimize=True)
        if os.path.getsize(fn[0]) < size[0]: break
    for q in range(90, 60, -4):
        Image.fromarray(A[::-1]).save(fn[1], quality=q, optimize=True)
        if os.path.getsize(fn[1]) < size[1]: break
    N = vnormals(LV, LF); prim(LV, N, shade(LV, N), F2, U, 'marble_leda'); QN = vnormals(QV, QF); prim(QV, QN, shade(QV, QN), QF, kit.boxuv(QV*K, QF), 'marble'); D = part.prims.values(); part.tris = sum(len(d['I'])//3 for d in D); part.lo = np.min([d['P'].min(0) for d in D], 0); part.hi = np.max([d['P'].max(0) for d in D], 0)
    for f in fn: n = os.path.basename(f); shutil.copy(f, out+'.'+n+'.tmp'); os.replace(out+'.'+n+'.tmp', out+n)
    say('statue_thermal: %d triangles %s, %s %s, maps %d + %d kB,' % (part.tris, {m: (len(d['I'])//3, len(d['P'])) for m, d in part.prims.items()}, part.lo.round(3), part.hi.round(3), os.path.getsize(fn[0])//1000, os.path.getsize(fn[1])//1000)); return part
