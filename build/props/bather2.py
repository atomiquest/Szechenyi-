"""Statue of the leisure pool, node statue_leisure: Hygieia, goddess of health, an invented figure in the ancient Roman type.
She stands on her right leg and lets a snake drink from a shallow bowl. Thin chiton, belted under the breast; himation round hips and legs, its upper edge
rolled, its end thrown over the left forearm; hair in a knot. The page's name for her maps stays `bather2`. (What really stands there: build/plan/STATUE2.md.)
Body: MakeHuman (CC0) posed with the rig; head: Three D Scans 'Nymph'; both garments fall on the body in drape.py, everything else are fields.
python3 bather2.py H [x0,x1,y0,y1,z0,z1]: preview   |   python3 bather2.py final [height in m]          about 7 minutes; 4 more when the cloth must be simulated anew (kept in cache/)"""
import venus, drape, json
from venus import *
from scipy.ndimage import gaussian_filter, distance_transform_edt
from scipy.interpolate import PchipInterpolator as PI
S, Y0, CX, CZ = 1.190, .089, -.058, -.030                       # scale of the body, height of the plinth, axis of the garments. Working size 2.03 m, final() scales it
WEI = FEM(weight=.44, muscle=.42, cup=.50, firm=.85, more={'neck/neck-scale-horiz-decr': .4, 'neck/neck-scale-depth-decr': .4, 'torso/torso-scale-vert-incr': .3, **{'armslegs/%s-%s-incr' % (s, l): w for s in 'rl' for l, w in (('lowerarm-fat', .4), ('upperarm-fat', .3), ('hand-fingers-diameter', .8))}})
def pose(P, b):
    g = b.to; P.glob['root'] = E_(2, 7, -7); P.shift = g([-.062, 1.095, -.098])-P.J('root')
    P.spine(bend=-1, side=12, turn=-6); P.shoulders(up=(-6, -11), fwd=(4, 2)); aim(P, 17, -13, 3, .45)
    P.arm('R', g([-.262, 1.275, .195]), pole=(-.42, -1, -.30), fingers=(.22, .16, 1), palm=(.86, .45, -.12)); P.fingers('R', curl=34, thumb=16)
    P.arm('L', g([.215, 1.250, .215]), pole=(.34, -1, -.25), fingers=(-.10, .06, 1), palm=(-.10, 1, -.05)); P.fingers('L', curl=17, thumb=6)
    P.leg('R', g([-.092, Y0+.075, -.030]), pole=(-.10, 0, 1), foot=E_(0, -14, 0)); P.leg('L', g([.135, Y0+.150, -.150]), pole=(.10, 0, 1), foot=E_(27, 17, 0))
venus.CAST['bather2'] = (WEI, pose, S, (0, Y0, 0), .006)
# ---------------------------------------------------------------- helpers
def on_grid(g, fn):
    G = np.stack(np.meshgrid(*[g.o[i]+g.h*np.arange(g.D.shape[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3); return Grid(fn(G, g.D.ravel()).reshape(g.D.shape).astype(np.float32), g.o, g.h)
def closed(g, r):
    """fills gaps narrower than 2r and rounds the bottoms of the folds: no chisel gets in there"""
    e = distance_transform_edt(g.D < r).astype(np.float32)*g.h; return Grid(np.minimum(g.D, gaussian_filter(r-e+.5*g.h, 1.2)+.62*g.h).astype(np.float32), g.o, g.h)
def box_grid(V, F, lo, hi, h, band=.04, blur=.7):
    """fine distance grid of a part of the closed mesh V,F (crossings below the box count too, so the parity is right)"""
    import vol; lo = np.array(lo, float); n = np.ceil((np.array(hi, float)-lo)/h).astype(int)+1; r = 2.5*h; T = V[F]; k = ((T.max(1) > lo-r) & (T.min(1) < np.array(hi)+r))[:, :2].all(1); D = vol._sdf(V.astype(float), F[k].astype(np.int64), lo, h, *[int(x) for x in n], r)
    far = np.abs(D) >= r*.999; e, (i, j, q) = distance_transform_edt(far, return_indices=True); A = np.abs(D[i, j, q])+e.astype(np.float32)*h*.97; D = np.where(far, np.sign(D)*np.minimum(A, band), D).astype(np.float32); return Grid(gaussian_filter(D, blur), lo, h)
def calm(g, b, s=2.2, r=(.040, .080)):
    """the body as the thin cloth meets it: no small forms at the breasts"""
    D = g.D.copy()
    for sd in 'LR':
        c = b.T('breast.'+sd); i0 = np.maximum(np.floor((c-r[1]-g.o)/g.h).astype(int)-8, 0); i1 = np.minimum(np.ceil((c+r[1]-g.o)/g.h).astype(int)+9, g.D.shape); sl = tuple(slice(int(a), int(e)) for a, e in zip(i0, i1))
        P = np.stack(np.meshgrid(*[g.o[i]+g.h*np.arange(i0[i], i1[i]) for i in range(3)], indexing='ij'), -1); w = 1-sst(np.linalg.norm(P-c, axis=3), *r); D[sl] = g.D[sl]*(1-w)+gaussian_filter(g.D[sl], s)*w
    return Grid(D.astype(np.float32), g.o, g.h)
def kept(fn, b, *a):
    """a simulated garment, kept on disk by its source"""
    k = hashlib.md5((b.file+inspect.getsource(fn)+inspect.getsource(calm)+inspect.getsource(upper_cut)+inspect.getsource(belt_row)+inspect.getsource(drape)+repr((TH, WY, UM, ME, MW))+''.join(hashlib.md5(x.tobytes()).hexdigest() for x in a)).encode()).hexdigest()[:14]; p = CA+'hygieia_%s_%s.npy' % (fn.__name__, k)
    if os.path.exists(p): return np.load(p)
    t = time.time(); X = fn(b, *a); [os.remove(CA+f) for f in os.listdir(CA) if f.startswith('hygieia_%s_' % fn.__name__)]; np.save(p, X); print('%s %.0f s' % (fn.__name__, time.time()-t), flush=True); return X
# ---------------------------------------------------------------- the garments
def upper_cut(d):
    """how deep the cloth is cut out at the angle d (degrees): armholes, neckline in front"""
    e = np.abs(d % 180-np.where(d < 180, 87.5, 92.5))/44.5; f = np.abs((d+180) % 360-180)/27.; return .250*np.sqrt(np.clip(1-e**2.4, 0, 1))+.088*np.clip(1-f**2, 0, 1)**.8
def belt_row(nu, nv, Ln=1.550):
    """points of the chiton .335 m below the shoulder, armholes and neckline counted"""
    v0 = upper_cut(np.arange(nu)/nu*360)/Ln; return np.arange(nu)*nv+np.round((.335/Ln-v0)/(1-v0)*(nv-1)).astype(int)
def chiton(b, nu=330, nv=160, C=1.86, Ln=1.550):
    """thin tube down to the ground: front and back edge meet on both shoulders, belt under the breast; below it clings to the legs -> points (nu, nv, 3)"""
    g = calm(b.without(('head', 'neck', 'arms')), b); u, v, F = drape.grid(nu, nv, True); a = u*2*np.pi; r = C/2/np.pi*(1+.34*sst(v, .30, .95)); v0 = upper_cut(np.degrees(a))/Ln; vv = v0+v*(1-v0); rest = np.stack([r*np.sin(a), -vv*Ln*(1-.068*np.clip(np.cos(a+.20), 0, 1)**1.5*sst(vv, .4, .9)), r*np.cos(a)], 1)      # armholes are cut out
    ph = a+.05*np.sin(a*5+1)+.03*np.sin(a*11+2); y = 1.63-vv*1.500; P = drape.around(g, (CX, CZ), ph, np.clip(y, .10, 1.60), .018); q = P-[CX, 0, CZ]; q[:, 1] = 0; q /= np.linalg.norm(q, axis=1)[:, None]; P = P+q*(.020+.020*np.sin(a*26+2.2*np.sin(a*3+.5)+1.3*np.sin(a*7)))[:, None]; P[:, 1] = y
    deg = np.degrees(a); top = v < 1e-9; pin = []; tgt = []
    for s, (X, Y, Z) in {1: (.056, 1.714, -.012), -1: (-.176, 1.677, -.018)}.items():
        for fr in (1, -1): c0 = (s*35) % 360 if fr > 0 else (180-s*40) % 360; e = (deg-c0+180) % 360-180; k = np.nonzero(top & (np.abs(e) < 8.0))[0]; pin += list(k); tgt += [(X+s*.024*x*fr, Y-.006*abs(x), Z+fr*.010+.007*np.cos(x*9)) for x in e[k]/8.]
    belt = belt_row(nu, nv, Ln)
    return drape.drape(P, F, rest, g, pin, tgt, th=.0055, tp=.45, seconds=2.3, bend=8e-5, mu=.20, cling=.0009*sst(vv*Ln, .36, .60)*(1-.6*sst(vv*Ln, 1.10, 1.50)), belt=belt, by=1.418+.012*np.sin(a[belt]-.5), br=.011, tb=.55, seed=3, damp=1.3, floor=Y0).reshape(nu, nv, 3)
TH = [82, 120, 150, 180, 225, 270, 310, 340, 365]; WY = [1.185, 1.185, 1.165, 1.140, 1.090, 1.045, 1.050, 1.080, 1.115]; UM = [0, .30, .54, .79, 1.10, 1.36, 1.58, 1.73, 1.84]      # upper edge round the hips: angle, height, metres of cloth up to there
ME, MW = 2.24, 3.06                                              # metre of the cloth that lies on the left forearm; whole length: the rest hangs down outside
def solid(b, X, h=.006):
    """body and chiton as one closed form: what the himation lies on"""
    nu, nv = X.shape[:2]; F = drape.grid(nu, nv, True)[2]; V = np.concatenate([X.reshape(-1, 3), X[:, :1].mean(0), X[:, -1:].mean(0)]); i = np.arange(nu); j = (i+1) % nu; n = nu*nv; F = np.concatenate([F, np.stack([i*nv, np.full(nu, n), j*nv], 1), np.stack([i*nv+nv-1, j*nv+nv-1, np.full(nu, n+1)], 1)]); c = mesh_grid(V, F, h, .06); c = Grid(gaussian_filter(c.D, .8), c.o, c.h)
    g = b.without(('head', 'neck')); return on_grid(g, lambda P, d: np.minimum(d, sample(c, P, .06)))
def himation(b, chi, nu=360, nv=96, H=.84):
    """one long cloth: from the left hip round the back and the right hip, across the front, up over the left forearm and down outside -> points (nu, nv, 3)"""
    J = b.J; g = solid(b, chi); u, v, F = drape.grid(nu, nv); m = u*MW; dn = v*H; rest = np.stack([m, -dn, 0*u], 1)
    th = PI(UM+[ME, MW], TH+[402, 430])(m); yw = PI(TH+[402, 430], WY+[1.20, 1.20])(np.clip(th, 82, 402)); a = np.radians(np.minimum(th, 402)); P = drape.around(g, (CX, CZ), a, np.clip(yw-dn*.95, .12, 1.2), .020); q = P-[CX, 0, CZ]; q[:, 1] = 0; q /= np.linalg.norm(q, axis=1)[:, None]
    full = np.interp(th, [82, 150, 230, 300, 370, 405], [1., 1., .7, .25, .3, .5]); P = P+q*(.014+.026*np.clip((th-330)/40, 0, 1)+.016*full*(1+np.sin(a*23+2.0*np.sin(a*3+.4)+1.4*np.sin(a*7+1))))[:, None]; P[:, 1] = yw-dn*.95
    out = np.maximum(m-ME, 0); P = P+q*out[:, None]*.96; P[:, 1] -= out*.15                                    # the free end starts as a stiff wing and falls
    A = np.nonzero((v < 1e-9) & (m <= UM[-1]+1e-9))[0]; T = drape.around(g, (CX, CZ), a[A], yw[A], .010)+q[A]*(.004*(1+np.sin(np.arange(len(A))*1.9)))[:, None]
    iE = int(round(ME/MW*(nu-1))); w = np.arange(nv)/(nv-1)*5.; k = np.floor(np.minimum(w, 4.999)); t = w-k; t = np.where(k % 2 == 0, t, 1-t); W0, E0 = J('wrist.L'), J('lowerarm01.L'); ax = unit(W0-E0); sd = unit(np.cross(A3(0, 1, 0), ax)); sd = sd*np.sign(sd[0]); up = np.cross(ax, sd); up = up*np.sign(up[1]); B = []; tb = []
    for j in range(-6, 8):                                          # five layers lie round the forearm, folded to and fro
        R = .050+.0042*(4-k)+.004*np.cos(t*np.pi*4+k); f = j*MW/(nu-1)/.062; B.append((iE+j)*nv+np.arange(nv)); tb.append(W0+(E0-W0)*(.12+.70*t)[:, None]+(sd*math.sin(f)+up*math.cos(f))*R[:, None])
    B = np.concatenate(B); tb = np.concatenate(tb)
    return drape.drape(P, F, rest, g, np.r_[A, B], np.r_[T, tb], th=.007, tp=.9, mu=.30, floor=Y0, seed=5, seconds=2.9, bend=5e-5, damp=1.2, cling=.0003).reshape(nu, nv, 3)
class Cloth:
    """a simulated sheet as a stone plate, th: half its thickness"""
    def __init__(s, X, th, soft_, wrap=False):
        X = np.stack([gaussian_filter(X[..., i], soft_, mode=('wrap' if wrap else 'nearest', 'nearest')) for i in range(3)], -1); s.S = Sheet(np.concatenate([X, X[:1]]) if wrap else X, th, .0055)
    def __call__(s, P, far=.05):
        S = s.S; d, i = S.tree.query(P, k=1, distance_upper_bound=far, workers=2); o = np.full(len(P), far); k = np.isfinite(d); i = i[k]; v = P[k]-S.Q[i]; a = np.einsum('ij,ij->i', v, S.N[i]); t = np.sqrt(np.maximum((v*v).sum(1)-a*a, 0)); o[k] = np.sqrt(a*a+np.maximum(t-S.f*.72, 0)**2)-S.T[i]; return o
def out_(X, wrap):
    """normals of a sheet of points"""
    Y = np.concatenate([X[-1:], X, X[:1]]) if wrap else X; A = np.gradient(Y, axis=0); A = A[1:-1] if wrap else A; N = np.cross(np.gradient(X, axis=1), A); return N/np.maximum(np.linalg.norm(N, axis=2), 1e-9)[..., None]
def crinkled(X, g):
    """thin linen: calm armholes, fine crinkles along the threads, pleats where it hangs free of the body"""
    nu, nv = X.shape[:2]; u, v = np.meshgrid(np.arange(nu)/nu, np.arange(nv)/(nv-1), indexing='ij'); Y = np.stack([gaussian_filter(X[..., i], (4, 2), mode=('wrap', 'nearest')) for i in range(3)], -1); m = np.maximum(sst(.135-np.minimum(np.abs(u-.243), np.abs(u-.757)), 0, .03)*sst(.22-v, 0, .10), sst(.090-np.minimum(u, 1-u), 0, .02)*sst(.07-v, 0, .06)); X = X*(1-m[..., None])+Y*m[..., None]; Y = np.stack([gaussian_filter(X[..., i], (7, 6), mode=('wrap', 'nearest')) for i in range(3)], -1); m = .95*sst(X[..., 1], 1.435, 1.465)*sst(-X[..., 1], -1.60, -1.55)*sst(X[..., 2], .02, .06); X = X*(1-m[..., None])+Y*m[..., None]
    N = gaussian_filter(out_(X, True), (1.5, 1.5, 0), mode=('wrap', 'nearest', 'nearest')); fr = gaussian_filter(sst(sample(g, X.reshape(-1, 3), .1).reshape(nu, nv), .012, .040), (4, 5), mode=('wrap', 'nearest'))
    c = 2*np.pi; w = u*62+.30*np.sin(c*(v*2.3+u*5))+.22*np.sin(c*(v*5.3+u*11)); z = u*52+.25*np.sin(c*(v*.9+u*4))+.12*np.sin(c*(v*2.1+u*9)); return X+N*(.0036*sst(v, 0, .03)*(1-.6*fr)*(.62-np.abs(np.sin(np.pi*w))**.8)+.0155*fr*sst(v, .28, .50)*(.60-np.abs(np.sin(np.pi*z))**.85))[..., None]
def pleated(X, g):
    """the end that hangs down from the forearm in pleats; some also at the left hip, where the cloth begins"""
    nu, nv = X.shape[:2]; m, d = np.meshgrid(np.arange(nu)/(nu-1)*MW, np.arange(nv)/(nv-1)*.84, indexing='ij'); N = gaussian_filter(out_(X, False), (2, 2, 0)); c = 2*np.pi; w = d/.056+.22*np.sin(c*(m*1.3+d*3))+.10*np.sin(c*(m*3.1+d*7)); a = ((.0045*sst(m, ME-.10, ME)+.0065*sst(m, ME+.02, ME+.16))*(.60-np.abs(np.sin(np.pi*w))**.85))
    fr = gaussian_filter(sst(sample(g, X.reshape(-1, 3), .1).reshape(nu, nv), .022, .050), (4, 4), mode='nearest'); w = m/.068+.20*np.sin(c*(d*.9+m*2))+.10*np.sin(c*(d*2.3+m*5)); return X+N*(a+.0085*fr*sst(.62-m, 0, .16)*sst(d, .03, .20)*(.60-np.abs(np.sin(np.pi*w))**.85))[..., None]
def even(q, n, w=31):
    """polyline -> n points at equal distances, softened"""
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); t = np.linspace(0, s[-1], n); q = np.stack([np.interp(t, s, q[:, i]) for i in range(3)], 1); k = np.hanning(w); k /= k.sum(); return np.stack([np.convolve(np.pad(q[:, i], w//2, 'edge'), k, 'valid') for i in range(3)], 1)
# ---------------------------------------------------------------- the figure
KF = np.stack([A3(1, 0, 0), unit([0, 1, -.22]), unit([0, -.22, -1])], 1)       # axis of the knot: back and a little down
def foot_gaps(b, sd):
    """grooves between the toes, lines where the nails end: (chain, radii)"""
    out = []; tip = [b.T('toe%d-%d.%s' % (i, 2 if i == 1 else 3, sd)) for i in range(1, 6)]; mid = [b.J('toe%d-2.%s' % (i, sd)) for i in range(1, 6)]
    for i in range(4): a, c = .5*(tip[i]+tip[i+1]), .5*(mid[i]+mid[i+1]); f = unit((a-c)*[1, .3, 1]); L = np.linalg.norm(a-c); out.append((np.array([c+f*L*.05+[0, .014, 0], c+f*L*.45+[0, .009, 0], a+[0, .004, 0], a+f*.016]), np.array([.0014, .0030, .0036, .0044])))
    return out
class Hygieia:
    LO, HI = A3(-.50, Y0-.014, -.42), A3(.46, 2.10, .50)
    def __init__(s):
        b = s.b = body('bather2'); J = s.J = b.J; g = calm(b.without(('head', 'neck')), b); s.g = Grid(gaussian_filter(g.D, .7), g.o, g.h); V, F = b.mesh(1); s.fine = []
        for sd in 'LR':                                         # hands and feet on finer grids
            p = np.array([J('wrist.'+sd)]+[b.T('finger%d-3.%s' % (i, sd)) for i in range(1, 6)]); s.fine.append((box_grid(V, F, p.min(0)-.045, p.max(0)+.045, .0034), p.min(0)-.045, p.max(0)+.045)); p = np.array([J('foot.'+sd), b.T('toe1-2.'+sd), b.T('toe5-3.'+sd)]); lo, hi = p.min(0)-[.05, .06, .09], p.max(0)+[.05, .05, .05]; s.fine.append((box_grid(V, F, lo, hi, .004), lo, hi))
        c = [.5*(J('finger%d-1.R' % i)+b.T('finger%d-3.R' % i)) for i in (2, 5)]; s.grip = (c[0]+(c[1]-c[0])*.10, c[0]+(c[1]-c[0])*.92)                 # the hollow of the right hand stays solid stone
        s.bust = [b.T('breast.'+sd) for sd in 'LR']; s.gap = [foot_gaps(b, sd) for sd in 'RL']; s.toe = [(b.T('toe2-3.'+sd), unit((b.T('toe2-3.'+sd)-J('foot.'+sd))*[1, 0, 1])) for sd in 'RL']
        X = kept(chiton, b); H = kept(himation, b, X); s.chi = Cloth(crinkled(X, s.g), .0055, .7, True); s.him = Cloth(pleated(H, s.g), .0078, 1.1)
        # twisted roll along the upper edge of the himation
        r = H[:int(round(ME/MW*(len(H)-1)))+1, 0]; r = even(np.concatenate([r[:-6], r[-1:]]), 260); under = lambda P: np.minimum(sample(s.g, P, .05), s.chi(P))
        for _ in range(3): G = np.stack([under(r+.004*e)-under(r-.004*e) for e in np.eye(3)], 1); G /= np.maximum(np.linalg.norm(G, axis=1), 1e-9)[:, None]; r = r+G*np.clip(.017-under(r), -.004, .03)[:, None]*.6
        r = even(r, 260); T = np.gradient(r, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; N = r-[CX, 0, CZ]; N[:, 1] = 0; N -= T*(N*T).sum(1)[:, None]; N /= np.linalg.norm(N, axis=1)[:, None]; t = np.linspace(0, 1, 260); from scipy.spatial import cKDTree
        s.ro = (cKDTree(r), r, T, N, np.cross(T, N), t*np.linalg.norm(np.diff(r, axis=0), axis=1).sum(), np.interp(t, [0, .05, .35, .6, .85, .97, 1], [.018, .026, .027, .025, .029, .026, .018])); s.rb = r.min(0)-.06, r.max(0)+.06
        # head of the scan with her own hair
        R = s.R = b.R('head'); s.Sh = 1.12; s.hc = np.mean([c for c, _ in b.eyes], 0)-R@A3(0, .004, .072)*s.Sh; s.head = Head(s.hc, R, s.Sh); s.kF = KF; s.n0 = J('neck01'); s.n1 = s.head.out([0, -.060, -.012])
        # shallow bowl on the left hand
        W, T = J('wrist.L'), b.T('finger3-3.L'); f = unit((T-W)*[1, .15, 1]); s.bc = W+f*.112+[0, .052, 0]; s.bR = .088; up = unit([-.10, 1, .02]); x = unit(np.cross(up, f)); s.bF = np.stack([x, up, np.cross(x, up)], 1)
        # snake: twice round the right forearm, over the hand, in waves through the air, its head bends into the bowl
        E, W = J('lowerarm01.R'), J('wrist.R'); ax = unit(W-E); L = np.linalg.norm(W-E); u = unit(np.cross(ax, [0, 1, 0])); w = np.cross(u, ax); q = []
        for t in np.linspace(0, 1, 22): a = math.radians(-150+690*t); q.append(E+ax*L*(.10+.86*t)+(u*math.cos(a)+w*math.sin(a))*np.interp(t, [0, .2, 1], [.062, .058, .046]))
        c = s.bc; h = W+unit(b.T('finger3-3.R')-W)*.075+[-.004, .060, 0]; s.sn = curve([q[0]+[-.012, -.060, -.020], q[0]+[-.012, -.030, -.004]]+q[1:]+[h, h+[.035, .040, .050], h+[.085, .040, .085], h+[.135, .006, .082], c+[-.165, .040, .030], c+[-.118, .086, .002], c+[-.076, .112, -.004], c+[-.040, .106, .003], c+[-.018, .074, .012]], 150)
        s.sr = np.interp(np.linspace(0, 1, 150), [0, .05, .2, .5, .8, .93, 1], [.0040, .0095, .0165, .0210, .0195, .0150, .0140]); f = unit(s.sn[-1]-s.sn[-4]); x = unit(np.cross(f, [0, 1, 0])); s.sF = np.stack([x, np.cross(x, f), f], 1)
        # belt with its bow
        r = X.reshape(-1, 3)[belt_row(*X.shape[:2])]; k = np.hanning(41); k /= k.sum(); r = np.stack([np.convolve(np.concatenate([r[-20:, i], r[:, i], r[:20, i]]), k, 'valid') for i in range(3)], 1); q = r-r.mean(0); q[:, 1] = 0; q /= np.linalg.norm(q, axis=1)[:, None]; r = r+q*.0095; s.belt = np.concatenate([r[::3], r[:1]]); s.knot = s.belt[int(np.argmax(s.belt[:, 2]-.3*np.abs(s.belt[:, 0]-CX)))]+[0, 0, .006]; s.bow = []; k = s.knot
        for a in (-1, 1):                                       # two loops and two ends, laid on the cloth
            for c, r in ((curve([k, k+[a*.028, .016, .0], k+[a*.050, .004, .0], k+[a*.030, -.011, .0], k], 14), np.full(14, .0074)), (curve([k, k+[a*.011, -.028, 0], k+[a*.020, -.062, 0], k+[a*.017, -.100, 0]], 10), np.linspace(.0070, .0092, 10))):
                for _ in range(4): f = s.chi; G = np.stack([f(c+.004*e)-f(c-.004*e) for e in np.eye(3)], 1); G /= np.maximum(np.linalg.norm(G, axis=1), 1e-9)[:, None]; c = c+G*np.clip(.0085-f(c), -.02, .02)[:, None]*.7
                s.bow.append((c, r))
    def flesh(s, P):
        d = sample(s.g, P, .05)
        for g, lo, hi in s.fine:
            m = ((P > lo) & (P < hi)).all(1)
            if m.any(): q = P[m]; e = sample(g, q, .04)-.0016; w = sst(np.minimum(q-lo, hi-q).min(1), .004, .024); d[m] = d[m]*(1-w)+np.where(e > .033, np.maximum(d[m], e), e)*w
        for G, (q, f) in zip(s.gap, s.toe):
            m = np.linalg.norm(P-q, axis=1) < .13
            if m.any():
                for c, r in G: d[m] = smax(d[m], -tubes(P[m], c, r, 0), .0035)
        for c in s.bust: d = d+.006*(1-sst(np.linalg.norm(P-c, axis=1), .035, .065))                             # under the chiton the breast gives way: the cloth alone makes the form there
        m = np.linalg.norm(P-s.grip[0], axis=1) < .12
        if m.any(): d[m] = smin(d[m], cone(P[m], s.grip[0], s.grip[1], .015, .012), .006)
        m = np.linalg.norm(P-s.bc, axis=1) < .12
        if m.any(): d[m] = smax(d[m], -s.bowl(P[m], True), .002)                                                 # fingers end under the bowl
        d = np.where(d > .045, .3, d); return smin(d, cone(P, s.n0+[0, -.055, -.004], s.n1, .066, .0525), .040)
    ZL = PI([-.20, -.14, -.095, -.060, -.030, -.006, .022, .050, .072, .090, .12], [-.100, -.100, -.094, -.080, -.063, -.050, -.024, .012, .037, .053, .058])
    LINE = staticmethod(lambda x, z: Hygieia.ZL(np.clip(z, -.19, .115))+.013*np.exp(-(x/.024)**2)*sst(z, .03, .07))                                              # hairline in the head's own space: height over depth, a peak at the parting
    SK = staticmethod(lambda h: ellipsoid(h, (.002, .003, -.015), (.083, .096, .103)))
    def face(s, P):
        """the scan's face, ears and throat; its own hair, nape and shoulders are cut off"""
        h = s.head.loc(P); d = sample(s.head.g, h, .04); d = np.where(d > .036, .3, d); x, y, z = h.T; x = x-.002; low = smin(np.hypot(x, z+.012)-.064, ellipsoid(np.stack([x, y, z], 1), (0, -.055, .045), (.083, .078, .080)), .01)-.35*np.clip(y+.085, 0, .03)
        d = np.where(y < -.055, smax(d, low, .008), d); d = np.where(y < .0, smax(d, -(z+.016+.35*np.clip(y+.055, 0, .05)), .012), d); k = s.SK(h); d = np.where(z < .05, smax(d, np.abs(x)-.0845, .006), d); d = smax(d, smin(k-.002, (y-s.LINE(x, z))*.75-.003, .006), .006); return smin(smax(d, -(y+.122+.12*z), .010), smax(k+.001, z-.005, .02), .010)*s.Sh
    def strands(s, h):
        """parting, waves over temples and ears, drawn together at the back: number of the strand, way along it, angle from the parting, distance from the knot"""
        n = (h-[.002, .003, -.015])/[.083, .096, .103]; n = n/np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]; B = unit([0, -.16, -1.]); u = unit(A3(0, 1, 0)-B*B[1]); r = np.arccos(np.clip(n@B, -1, 1)); a = np.arctan2(np.abs(n[:, 0]), n@u); q = 1.32*np.clip((r-.95)/1.60, 0, 1)**1.1; L = q+a*(1-q/1.95); t = .85*a-r; sd = np.sign(n[:, 0]); return L+(.036*np.sin(t*7.2+.8+.6*sd)+.012*np.sin(t*13+L*3+sd))*sst(a, .03, .5)*sst(r, .35, .9), t, a, r, sd
    def hair(s, P, fine=False):
        h = s.head.loc(P); d = s.SK(h); o = d.copy(); m = d < .075
        if m.any():
            q = h[m]; x, y, z = q.T; L, t, a, r, sd = s.strands(q); w = L*13.5+.5*np.sin(L*7+sd*1.3)+.25*np.sin(t*3.1+L*11); big = 1-np.abs(np.sin(w))**.8; f = np.abs(np.sin(w*2.5+.7*np.sin(t*5+sd)+.4)); dl = (y-s.LINE(x-.002, z))*.80; ear = sst(a, 1.0, 1.5)*sst(z, -.075, -.03)
            T = .0085+.0050*np.exp(-((a-1.30)/.45)**2)*sst(r, .7, 1.3)-.0045*np.exp(-(a/.075)**2)*sst(r, .95, 1.25); T = T*(.10+.45*ear+(.90-.45*ear)*sst(dl, -.002, .026)); e = d[m]-T-.0046*(big-.42)*sst(a, .0, .08)*(.35+.65*sst(dl, 0, .02))-(.0018 if fine else .0010)*(.5-f)
            if fine: e = e-.0007*np.sin(w*8.3+2.2*np.sin(t*7+L*5)+sd)
            o[m] = smax(e, -dl-.0030*(big-.4), .005)
        # knot: a twisted coil
        q = (h-[.002, -.022, -.124])@s.kF; g = np.hypot(q[:, 0], q[:, 1]); f = np.arctan2(q[:, 1], q[:, 0]); k = np.stack([g-.0225, q[:, 2]-.004], 1); v = np.arctan2(k[:, 1], k[:, 0]); u = v+f*3.; b = np.hypot(k[:, 0], k[:, 1]*.92)-.0215-.0052*(.62-np.abs(np.sin(u))**.7)-.0014*np.sin(u*6+1.5*np.sin(f*4)); b = smin(b, ellipsoid(q, (0, 0, .010), (.013, .013, .014)), .005)
        return smin(o, b, .005)*s.Sh
    def roll(s, P):
        tr, Q, T, N, B, L, R = s.ro; d, i = tr.query(P, k=1, distance_upper_bound=.09); o = np.full(len(P), .05); k = np.isfinite(d); i = i[k]; v = P[k]-Q[i]; z = np.einsum('ij,ij->i', v, T[i]); a = np.einsum('ij,ij->i', v, N[i]); b = np.einsum('ij,ij->i', v, B[i]); f = np.arctan2(b, a); l = L[i]+z
        u = f*1.5+l*13+.9*np.sin(l*7.3+1)+.5*np.sin(l*17); e = np.hypot(a, b)-R[i]*(1+.12*np.sin(l*11+.5))-.0105*(.65-np.abs(np.sin(u))**.75)-.0028*np.cos(f*3.5+l*21+1.1*np.sin(l*9)); o[k] = np.hypot(np.maximum(e, 0), np.maximum(np.abs(z)-.012, 0))+np.minimum(e, 0); return o
    def bowl(s, P, solid=False):
        """shallow bowl for offerings: rolled rim, button in the middle, flutes and a foot ring below; solid: what is inside it and above its middle surface"""
        q = (P-s.bc)@s.bF; r = np.hypot(q[:, 0], q[:, 2]); y = q[:, 1]; k = r/s.bR; g = .034*2.2*k**1.2/s.bR; m = y+.018-.034*k**2.2
        if solid: return np.maximum(-m-.001, r-s.bR-.002)
        t = np.where(m < 0, .0068+.0030*np.abs(np.sin(np.arctan2(q[:, 2], q[:, 0])*9))**.7*sst(r, .030, .045)*sst(s.bR-r, .004, .014), .0056); d = (np.abs(m)-t)/np.sqrt(1+g*g); d = smin(smax(d, r-s.bR, .004), np.hypot(r-s.bR+.003, y-.0150)-.0080, .003); return smin(smin(d, ellipsoid(q, (0, -.014, 0), (.016, .010, .016)), .004), np.hypot(r-.027, (y+.024)*1.2)-.0055, .003)
    def snake(s, P, fine=False):
        d = tubes(P, s.sn, s.sr, 0); q = (P-s.sn[-1])@s.sF; h = smin(ellipsoid(q, (0, .001, .012), (.0225, .0145, .026)), ellipsoid(q, (0, -.0015, .037), (.0135, .0095, .021)), .008); h = smin(h, ellipsoid(q, (0, .0065, .030), (.0085, .0070, .018)), .006)
        for k in (-1, 1): h = smin(h, ellipsoid(q, (k*.0112, .0085, .0255), (.0050, .0045, .0060)), .0015)
        h = h+.0016*np.exp(-((q[:, 1]+.0035)/.0016)**2)*sst(q[:, 2], .006, .016); d = smin(d, h, .006)
        if fine:                                                # scales, for the normal map only
            C = s.sn; T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; u = [unit(np.cross(T[0], [0, 1, 0]))]
            for t in T[1:]: w = u[-1]-t*(u[-1]@t); u.append(unit(w))
            u = np.array(u); w = np.cross(T, u); m = d < .012; i = np.linalg.norm(P[m][:, None]-C[None], axis=2).argmin(1) if m.any() else []; v = P[m]-C[i]; l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])[i]+(v*T[i]).sum(1); f = np.arctan2((v*w[i]).sum(1), (v*u[i]).sum(1))/2/np.pi*9; g = l/.0135; d[m] = d[m]-.0013*np.sqrt(np.abs(np.sin(np.pi*(g+f))*np.sin(np.pi*(g-f))))+.0006
        return d
    def girdle(s, P):
        n = np.full(len(s.belt), .0086); d = smin(tubes(P, s.belt+[0, .0092, 0], n, 0), tubes(P, s.belt-[0, .0092, 0], n, 0), .003); d = smin(d, ellipsoid(P, s.knot, (.015, .014, .012)), .004)
        for q, r in s.bow: d = smin(d, tubes(P, q, r, 0), .003)
        return d
    def __call__(s, P, fine=False):
        P = np.asarray(P, float); d = s.flesh(P); c = s.chi(P)
        for sd in 'RL': a = s.J('upperarm01.'+sd); u = unit(s.J('lowerarm01.'+sd)-a); t = (P-a)@u; c = np.where(t > 0, smax(c, .072-np.linalg.norm(P-a-np.clip(t, -.05, .4)[:, None]*u, axis=1), .006), c)       # the thin cloth ends where the bare arm comes out
        for (q, f), (ra, ru, rl, bk) in zip(s.toe, ((.078, .046, .060, .047), (.062, .040, .055, .036))):                   # the hem breaks over the instep and leaves the front of the foot free
            v = P-(q-f*bk+[0, .012, 0]); c = smax(c, -ellipsoid(np.stack([v@f, v[:, 1], v@np.array([f[2], 0, -f[0]])], 1), (0, 0, 0), (ra, ru, rl)), .008)
        d = smin(smin(d, c, .004), s.him(P), .003); d = add(d, P, s.roll, *s.rb, .005); d = add(d, P, lambda Q: smin(s.face(Q), s.hair(Q, fine), .003), s.hc-.25, s.hc+.25, .012); d = add(d, P, s.girdle, s.belt.min(0)-[.03, .13, .03], s.belt.max(0)+.035, .003); d = add(d, P, s.bowl, s.bc-.11, s.bc+.11, .0025); d = add(d, P, lambda Q: s.snake(Q, fine), s.sn.min(0)-.05, s.sn.max(0)+.05, .003)
        for q in (A3(.058, 1.722, .004), A3(-.176, 1.686, -.002)): d = add(d, P, lambda Q: smin(ellipsoid(Q, q, (.019, .013, .019)), sphere(Q, q+[0, .011, .005], .0065), .004), q-.03, q+.03, .003)                 # brooches
        return smax(d, Y0-.004-P[:, 1], .001)
def plinth(P):
    """thin oval plinth with a worn, slightly uneven edge"""
    q = P-A3(.0, 0, -.012); r = np.hypot(q[:, 0]/.325, q[:, 2]/.285); d = (r-1)*.285*.96+.0035*noise(P, 9, 3)+.0030*facet(P*[1, 1.4, 1], 13, 5)[0]; return smax(smax(d, P[:, 1]-Y0+.0022*fbm(P*[1, .3, 1], 14, 3, 6), .009), -P[:, 1], .001)
def mesh(f, lo, hi, h, r=.0072): g = polygonise(f, lo, hi, h, chunk=250_000)[2]; return soft((None, None, closed(g, r)), .6)
def height():
    """the real statue and Leda measure 1.19 and 1.295 widths of the lid they stand on; ours 1.24"""
    p = json.load(open(os.path.join(HERE, '..', 'layout_v4.json')))['platform']; return 1.24*2*p['lip_r'] if p['lip_r'] < .80 else 1.80
def stone(H=None, h=.0052, log=print):
    """the whole figure as a fine mesh in metres, points with finer normals for face, hair, hands, snake and bowl, places that deserve more triangles and texture"""
    import heads
    s = Hygieia(); t = time.time(); V, F, g = mesh(s, s.LO, s.HI, h); V, F = biggest(V, F, minfrac=.004); log('field %.0f s' % (time.time()-t), flush=True); k = (H or height())/V[:, 1].max(); log('height %.3f m, scale %.4f' % (V[:, 1].max()*k, k))
    c = lambda q: np.asarray(q, float)*k; J = s.J; hr = s.sn[60]*.5+J('wrist.R')*.5; W = J('wrist.R')
    def detail(f, lo, hi, e): V, F, _ = mesh(f, lo, hi, e, .003); return c(V), vnormals(V, F)
    skin = lambda P: np.minimum(np.minimum(s.flesh(P), s.bowl(P)), s.snake(P, True))
    fine = [detail(lambda P: smin(smin(s.face(P), s.hair(P, True), .003), s.flesh(P), .012), s.hc-[.16, .17, .22], s.hc+[.16, .16, .17], .0027), detail(skin, W-[.10, .10, .16], W+[.10, .13, .15], .0030), detail(skin, s.bc-[.20, .09, .13], s.bc+[.11, .16, .12], .0030)]
    fine += [detail(s.flesh, q+f*-.04-[.06, .05, .06], q+f*-.04+[.06, .05, .06], .0030) for q, f in s.toe]
    P, N = heads.cloud('N'); m = (P[:, 2] > .0) & (P[:, 1] < s.LINE(P[:, 0]-.002, P[:, 2])-.004) & (np.abs(P[:, 0]) < .082); fine.append((c(s.head.out(P[m])), N[m]@s.R.T)); log('details %.0f s' % (time.time()-t), flush=True)
    lens = [(c(s.hc), .12*k, .26*k, .75), (c(s.bc), .10*k, .20*k, .55), (c(hr), .10*k, .20*k, .50), (c(s.sn[105]), .09*k, .18*k, .45)]
    return dict(k=k, h=h*k, high=(V*k, F, Grid(g.D*k, g.o*k, g.h*k)), clouds=fine, lens=lens, tex=[(c(s.hc), .13*k, .20*k, .75), (c(s.bc), .12*k, .20*k, .25)])
def lean_bake(V, F, U, grid, clouds, px, scale, aomesh, nr=48, maxd=.45, parts=8):
    """bake.bake in parts: the same maps with a third of the memory (the whole one was killed for memory on this machine)"""
    import bake; from scipy.spatial import cKDTree
    ID, B = bake.raster(U, px); ys, xs = np.nonzero(ID >= 0); N = vnormals(V, F); im = np.zeros((px, px, 3), np.float32); im[..., 2] = 1; k = 2; A = np.full((px//k, px//k), np.nan, np.float32); h = grid.h; trees = [cKDTree(c[0]) for c in clouds]; E = np.eye(3)*h*.9
    def grad(Q): return np.stack([sample(grid, Q+e)-sample(grid, Q-e) for e in E], 1).astype(float)
    for q in np.array_split(np.arange(len(ys)), parts):
        y, x = ys[q], xs[q]; t = ID[y, x]; b = B[y, x]; P = np.einsum('ij,ijk->ik', b, V[F[t]]); Nn = np.einsum('ij,ijk->ik', b, N[F[t]]); Nn /= np.linalg.norm(Nn, axis=1)[:, None]; Q = P.copy()
        for _ in range(2): G = grad(Q); G /= np.maximum(np.linalg.norm(G, axis=1), 1e-9)[:, None]; Q = Q-G*np.clip(sample(grid, Q), -.012, .012)[:, None]
        H = grad(Q); H /= np.maximum(np.linalg.norm(H, axis=1), 1e-9)[:, None]; bad = np.einsum('ij,ij->i', H, Nn) < .05; H[bad] = Nn[bad]
        for (CP, CN), tr in zip(clouds, trees):
            d, i = tr.query(Q, k=3, distance_upper_bound=.006, workers=2); ok = np.isfinite(d[:, 0])
            if not ok.any(): continue
            ii = np.minimum(i[ok], len(CP)-1); w = np.where(np.isfinite(d[ok]), 1/(d[ok]+4e-4), 0); u = (CN[ii]*w[..., None]).sum(1); u /= np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]; f = np.clip(1-(d[ok, 0]-.0018)/.0030, 0, 1)*np.clip((np.einsum('ij,ij->i', u, H[ok])-.45)/.25, 0, 1); H[ok] = H[ok]*(1-f[:, None])+u*f[:, None]
        H /= np.linalg.norm(H, axis=1)[:, None]; T, Bt = bake.tangents(V, F, U, t, Nn); m = np.linalg.solve(np.stack([T, Bt, Nn], 2)+1e-9*np.eye(3), H[..., None])[..., 0]; m[:, 2] = np.maximum(m[:, 2], .08); m /= np.linalg.norm(m, axis=1)[:, None]; im[y, x] = m
        o = (y % k == 0) & (x % k == 0); A[y[o]//k, x[o]//k] = bake.ao(P[o], H[o]*.35+Nn[o]*.65, *aomesh, nr, maxd, False)
    _, (iy, ix) = distance_transform_edt(ID < 0, return_indices=True); im = im[iy, ix]; _, (iy, ix) = distance_transform_edt(np.isnan(A), return_indices=True); return im, gaussian_filter(A[iy, ix], .8)
def final(H=None, h=.0052, tris=24600, log=print, s=None):
    import finish2, bake; whole = bake.bake; bake.bake = lean_bake
    try: return shaped(H, h, tris, log, s)
    finally: bake.bake = whole
def shaped(H, h, tris, log, s):
    import finish2
    s = s or stone(H, h, log); k = s['k']
    return finish2.finish('statue_leisure', 'marble_bather2', None, None, None, s['h'], tris-900, s['lens'], s['tex'], maps='bather2', rock=(lambda P: plinth(P/k)*k, k*A3(-.36, -.01, -.33), k*A3(.36, .13, .31), .006, 900), high=s['high'], clouds=s['clouds'], log=log)
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'final': final(*[float(x) for x in sys.argv[2:3]]); sys.exit()
    t = time.time(); h = float(sys.argv[1]) if len(sys.argv) > 1 else .0075; s = Hygieia(); lo, hi = s.LO, s.HI
    if len(sys.argv) > 2: q = [float(x) for x in sys.argv[2].split(',')]; lo, hi = A3(*q[0::2]), A3(*q[1::2])
    V, F, g = mesh(s, lo, hi, h); print(len(F), V.min(0).round(3), V.max(0).round(3), '%.0f s' % (time.time()-t)); np.savez('/tmp/venus/prev2.npz', V=V, F=F)
