"""Railings as they are, the stone feet of the four lamps at the short ends of the swimming pool, and the largest dome of the bath on the skyline.
Railing: measured in reference pictures (round Leda's platform), reference pictures (swimming pool). Handrail of 42 mm tube 0.74 m over
the coping, below it two flat bars side by side with rungs between them (0.615), the same at the foot (0.105); each baluster is a pair of flats with two eyes on top; round
bars go from the ground to the handrail at every third or fourth baluster; posts with a ball at the ends, at corners and every 1.5 m, rusty at the foot.
Where the railings run: gen_layout_v4.py ('fence' for the straight runs, which world.js fills with fence_bar_unit, and 'fence_curves' for the pieces made here).
A summer picture from the web (for looking only) and the scan show that both long sides of the swimming pool have them, and that they reach the lamps at (+-28.75, +-11.5)."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))
import json
from kit import *
from metal import rod, lathe_on, G
from yardiron import plank, PLANK
HR, RR, CH, BH, GAP = .740, .0208, .615, .105, .0165             # handrail: height of its axis, radius; channel; lower bars; half the distance of two flats
UNIT, N = 1.55, 9                                                 # straight unit: length, number of spaces between its balusters (world.js stretches it by up to 12 %)
RUST, RUST2, PAINTED = np.array([.150, .056, .017]), np.array([.060, .026, .012]), np.array([.029, .070, .061])
OPT = dict(angle=40, ao=(24, .22, True), amin=.45)

def hexa(c, r, h, R): a = np.arange(6)*math.pi/3; V = np.array([(r*math.cos(q), r*math.sin(q), z) for z in (-h, h) for q in a])@R.T+c; F = np.array([(i, (i+1) % 6, (i+1) % 6+6) for i in range(6)]+[(i, (i+1) % 6+6, i+6) for i in range(6)]+[(0, i+1, i) for i in range(1, 5)]+[(6, 6+i, 7+i) for i in range(1, 5)]); return V, F, boxuv(V, F)
def flats(m, P, T, y, hh, off, ht=.0035, C=None):
    """flat bar on edge along the path P (n,2), T unit tangents: hh half its height, off its distance from the middle line (left and right)"""
    S = np.stack([-T[:, 1], T[:, 0]], 1); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for o in (off, -off):
        G_ = np.stack([np.column_stack([P[:, 0]+S[:, 0]*(o+a), np.full(len(P), y+b), P[:, 1]+S[:, 1]*(o+a)]) for a, b in ((-ht, -hh), (ht, -hh), (ht, hh), (-ht, hh))], 1); n = len(P); V = G_.reshape(-1, 3); F = []; U = []
        for i in range(n-1):
            for k in range(4): a, b, c, d = i*4+k, i*4+(k+1) % 4, (i+1)*4+(k+1) % 4, (i+1)*4+k; w = (0, 2*ht)[k % 2 == 0] or 2*hh; F += [(a, c, b), (a, d, c)]; U += [[(L[i], 0), (L[i+1], w), (L[i], w)], [(L[i], 0), (L[i+1], 0), (L[i+1], w)]]
        for e, q in ((0, (0, 1, 2, 3)), (n-1, (3, 2, 1, 0))): b = e*4; F += [(b+q[0], b+q[1], b+q[2]), (b+q[0], b+q[2], b+q[3])]; U += [[(0, 0), (.01, 0), (.01, .01)]]*2
        F = np.array(F); m.add(V, F if signed_volume(V-V.mean(0), F) > 0 else F[:, ::-1], np.array(U, float), G)
def frame(p, t): return np.array([p[0], 0, p[1]]), np.array([[t[0], 0, -t[1]], [0, 1, 0], [t[1], 0, t[0]]])      # columns: along, up, across
def foot(m, p, r=.024): V = lathe([(r, 0), (r, .005), (.0099, .011)], 7); m.add(V[0]+p, V[1], V[2], 'paint', RUST2)
def baluster(m, p, t, up=False, plain=False):
    c, R = frame(p, t); q = lambda x, y, z: c+R@np.array([x, y, z]); w = .0205 if up else .0105; y0, y1 = BH-.010, CH-.012
    if plain: m.add(*cube(q(0, (y0+y1)/2, 0), (.017 if not up else .026, (y1-y0)/2, .010), R), G)
    else:
        for s in (-1, 1): m.add(*cube(q(s*w, (y0+y1)/2, 0), (.0060, (y1-y0)/2, .0108), R), G); m.add(*hexa(q(s*(w+.0125), CH-.037, 0), .0112, .0070, R), G)
        m.add(*cube(q(0, .345, 0), (w, .0055, .0055), R), G); m.add(*cube(q(0, CH+.0110, 0), (.012, .0022, .0135), R), G)
    if up:
        if plain: m.add(*cube(q(0, (CH+HR)/2, 0), (.0095, (HR-CH)/2, .0095), R), G)
        else: m.add(*rod(q(0, .010, 0), q(0, HR-.012, 0), .0098, 7), G); foot(m, q(0, 0, 0))
def post(m, p=(0, 0), rng=None, rusty=.09):
    """rusty: how far up the rust reaches"""
    c = np.array([p[0], 0, p[1]]); rng = rng or np.random.default_rng(3)
    Y = np.array([0, .3, .55, .8, 1.05, 1.35])*rusty; Y[-1] = max(Y[-1], .10); V, F, U = lathe([(.0212, y) for y in Y], 10); f = np.clip((V[:, 1]/rusty-.3)/.85+.45*(fbm(V*[1, .45, 1]+rng.uniform(0, 9, 3), 26., 3, 5)), 0, 1)[:, None]; rust = RUST*(.65+.7*np.clip(.5+fbm(V+3.1, 60., 2, 8), 0, 1))[:, None]; f = np.where(V[:, 1:2] > Y[-1]-.005, 1, f*f*(3-2*f)); m.add(V+c, F, U, 'paint', rust*(1-f)+PAINTED*f)
    m.add(*rod(c+[0, Y[-1], 0], c+[0, HR, 0], .0212, 10), G); b = lathe([(.0212, HR-.029), (.0272, HR-.019), (.0308, HR-.003), (.0292, HR+.013), (.0205, HR+.026), (0, HR+.0315)], 12); m.add(b[0]+c, b[1], b[2], G)
    b = lathe([(.064, 0), (.064, .006), (.030, .013), (.0214, .022)], 14); m.add(b[0]+c, b[1], b[2], 'paint', RUST2*(1+.8*fbm(b[0], 30., 2, 4))[:, None])
    c0 = lathe([(.0212, CH-.021), (.0258, CH-.018), (.0258, CH+.018), (.0212, CH+.021)], 10); m.add(c0[0]+c, c0[1], c0[2], G)

def follow(P):
    """polyline with rounded corners -> functions of the length: place, tangent"""
    P = np.asarray(P, float); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); at = lambda s: np.array([np.interp(s, L, P[:, 0]), np.interp(s, L, P[:, 1])]); e = .012
    def tan(s): a, b = at(np.clip(s-e, 0, L[-1])), at(np.clip(s+e, 0, L[-1])); return (b-a)/np.linalg.norm(b-a)
    return at, tan, L[-1]
def curve(m, P, n, ups, posts, plain=False, step=.14):
    """railing along the points P: n spaces; numbers of the balusters that are round bars up to the handrail, and of the posts"""
    at, tan, L = follow(P); k = max(2, int(math.ceil(L/(step if not plain else .32)))); S = np.linspace(0, L, k+1); Q = np.array([at(s) for s in S]); T = np.array([tan(s) for s in S])
    m.add(*tube(np.column_stack([Q[:, 0], np.full(len(Q), HR), Q[:, 1]]), RR if not plain else RR*1.05, 12 if not plain else 4, up=(0, 1, 0)), G)
    if plain:
        for y, h in ((CH, .0145), (BH, .012)): m.add(*band(Q, np.stack([-T[:, 1], T[:, 0]], 1), y, h, .017), G)
    else: flats(m, Q, T, CH, .0145, GAP); flats(m, Q, T, BH, .012, GAP)
    for i in range(0, n+1):
        s = L*i/n; p, t = at(s), tan(s)
        if i in posts: (m.add(*cube((p[0], HR/2, p[1]), (.020, HR/2, .020)), G) if plain else post(m, p, np.random.default_rng(i+7), .17 if i == 9 else .10))
        elif 0 < i < n: baluster(m, p, t, i in ups, plain)
def band(Q, S, y, h, w):
    """one box section along the path, for the ray tracer's version"""
    G_ = np.stack([np.column_stack([Q[:, 0]+S[:, 0]*a, np.full(len(Q), y+b), Q[:, 1]+S[:, 1]*a]) for a, b in ((-w, -h), (w, -h), (w, h), (-w, h))], 1); V = G_.reshape(-1, 3); F = np.array([f for i in range(len(Q)-1) for k in range(4) for f in ((i*4+k, (i+1)*4+(k+1) % 4, i*4+(k+1) % 4), (i*4+k, (i+1)*4+k, (i+1)*4+(k+1) % 4))]); T = V[F]; c = T.mean(1); n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); i = np.repeat(np.arange(len(Q)-1), 8); mid = (np.column_stack([Q[:, 0], np.full(len(Q), y), Q[:, 1]])[i]+np.column_stack([Q[:, 0], np.full(len(Q), y), Q[:, 1]])[i+1])/2
    F = np.where(((n*(c-mid)).sum(1) < 0)[:, None], F[:, ::-1], F); return V, F, boxuv(V, F)

# ------------------------------------------------------------------ the pieces
def _unit(plain): m = Mesh(); curve(m, [(-UNIT/2, 0), (UNIT/2, 0)], N, (3, 6), (), plain, step=9.); return m
def fence_bar_unit(): return _unit(False), OPT
def fence_post(): m = Mesh(); post(m); return m, dict(OPT, ao_mats=[G])
def round_(c, r, a0, a1, n): return [(c[0]+r*math.cos(math.radians(a)), c[1]+r*math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]
def fillet(P, r=.10, n=7):
    """rounds the corners of a polyline"""
    P = [np.asarray(p, float) for p in P]; o = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b)/np.linalg.norm(a-b), (c-b)/np.linalg.norm(c-b); k = min(r, .45*np.linalg.norm(a-b), .45*np.linalg.norm(c-b)); o += [(1-t)**2*(b+u*k)+2*t*(1-t)*b+t*t*(b+v*k) for t in np.linspace(0, 1, n)]
    return np.array(o+[P[-1]])
def _half(plain):
    """both curves round the platform of a pool statue (circle r 2.88 about its middle, (31.2, 0) in the courtyard = origin of the model) and both ends at the lamps (28.75, +-11.5); turned by 180 degrees for the leisure pool"""
    m = Mesh(); X = 31.2
    for s in (1, -1):
        A = [(2.88*math.cos(a), s*2.88*math.sin(a)) for a in np.radians(np.linspace(21.2, 90, 36))]+[(30.80-X, s*2.88)]; curve(m, A, 23, (3, 6, 12, 16, 20), (0, 9), plain)
        B = fillet([(30.08-X, s*9.55), (29.80-X, s*9.74), (29.35-X, s*10.08), (29.15-X, s*10.60), (29.09-X, s*11.06)], .3); curve(m, B, 11, (4, 8), (11,), plain)
    return m
def fence_half(): return _half(False), OPT
def _swim(side, plain):
    """the bastions of the swimming pool: round the glass kiosk (z < 0) and its counterpart (z > 0), between the runs beside the lamps"""
    m = Mesh(); f = lambda P: [(side*x, z) for x, z in P]; c = 24.51
    curve(m, f([(c-1.38, -9.15)]+round_((c, -8.83), 1.38, 180, 90, 40)+[(24.83, -7.45)]), 18, (3, 6, 12, 15), (9,), plain)
    curve(m, f([(c-1.38, 9.05)]+round_((c, 8.25), 1.38, 180, 270, 40)+[(24.83, 6.87)]), 21, (3, 7, 14, 18), (10,), plain); return m
def fence_swim_r(): return _swim(1, False), OPT
def fence_swim_l(): return _swim(-1, False), OPT
RT = {'fence_bar_unit': lambda: _unit(True), 'fence_half': lambda: _half(True), 'fence_swim_r': lambda: _swim(1, True), 'fence_swim_l': lambda: _swim(-1, True)}      # for the ray tracer: one box for each baluster

# ------------------------------------------------------------------ pedestal of a lamp (same profile as after.py gives the others), with a foot that goes down into the water
def lamp_base():
    m = Mesh(); P = square([(.375, -1.72), (.375, -.02), (.370, .025), (.335, .040), (.333, .305), (.247, .415), (.247, .775), (.262, .785), (.280, .797), (.302, .806), (.306, .815), (.306, .935), (.210, 1.048), (.150, 1.050)], .010)
    c = lambda p: np.array([.97, .90, .82])*np.clip(.86+.3*fbm(p[0], 2.6, 3, 6), .62, 1.06)[:, None]; m.add(*P, 'stone_light', c(P))
    for a in range(0, 360, 90): q = xf(box((0, .595, .250), (.154, .135, .012), ch=.007), rot('y', a)); m.add(*q, 'stone_light', c(q))
    return m, dict(angle=30, ao=(40, .35, False), amin=.35)

# ------------------------------------------------------------------ back of the pier at the right end of the cascade: the stone facing is gone, brick shows (his)
def broken_pier():
    """origin: foot of the pier's back face, middle; reaches .15 m backwards (-z). Courses of brick .075 m high, their ends broken off unevenly"""
    m = Mesh(); rng = np.random.default_rng(12); H_ = .0745
    for j in range(14):
        y = .035+j*H_; w = .25-.012*max(0, 5-j)+rng.uniform(-.012, .006); x = -w; k = 0
        while x < w-.03:
            l = min(rng.uniform(.10, .13) if (j+k) % 2 else rng.uniform(.20, .24), w-x); d = .135+rng.uniform(-.045, .012)-(.05 if j > 11 else 0); c = np.array([.440, .190, .080])*rng.uniform(.62, 1.12)*np.array([1, rng.uniform(.86, 1.14), rng.uniform(.8, 1.2)])
            p = cube((x+l/2, y+.032, -d/2+.02), (l/2-.005, .0315, d/2+.02)); V = p[0].copy(); _, ix = np.unique(np.round(V, 5), axis=0, return_inverse=True); ix = ix.reshape(-1); V += np.where(V[:, 2:] < -.03, rng.uniform(-.011, .011, (ix.max()+1, 3))[ix], 0); m.add(V, p[1], p[2], 'paint', c*np.clip(.9+.6*fbm(V, 22., 3, 6), .55, 1.15)[:, None]); x += l; k += 1
        m.add(*cube((0, y-.0045, -.045), (w-.012, .0065, .058)), 'paint', np.array([.30, .262, .205])*rng.uniform(.8, 1.05))
    m.add(*box((0, .5, -.035), (.225, .50, .052), ch=.004), 'paint', np.array([.27, .235, .185])); return m, dict(angle=35, ao=(32, .15, True), amin=.35)

# ------------------------------------------------------------------ place of the lifeguard in a corner bastion of the swimming pool
def guard_podium():
    """wooden podium 1.4 m square (scan), one ochre armchair that looks at the pool (-z), a round yellow table; the step is on the +z side"""
    m = Mesh(); rng = np.random.default_rng(8); O = np.array([.60, .34, .095]); Y = np.array([.74, .50, .055]); P = lambda p, c: m.add(*p, 'paint', np.ones((len(p[0]), 3))*c); w = .70
    for i in range(10): plank(m, (0, .385, -.63+i*.14), (w, .015, .066), rng, col=np.array([.95, .74, .60]))
    for z in (-.69, .69): plank(m, (0, .285, z), (w, .080, .012), rng, col=np.array([.85, .64, .52])); plank(m, (0, .110, z), (w, .080, .012), rng, col=np.array([.85, .64, .52]))
    for x in (-w+.01, w-.01): plank(m, (x, .285, 0), (.012, .080, .69), rng, col=np.array([.85, .64, .52])); plank(m, (x, .110, 0), (.012, .080, .69), rng, col=np.array([.85, .64, .52]))
    plank(m, (0, .20, .86), (.36, .015, .15), rng); plank(m, (0, .10, .99), (.36, .10, .012), rng, col=PLANK*.8)
    R = rot('y', 166); at = lambda p: xf(p, R, (-.20, .40, .16))
    for sx in (-.27, .27):
        for z0, z1, y1 in ((.24, .21, .64), (-.25, -.20, .62)): P(at(rod((sx, 0, z0), (sx*.96, y1, z1), .017, 7)), O)
        P(at(box((sx*.98, .655, .0), (.030, .013, .245), ch=.006)), O)
    P(at(box((0, .400, .02), (.245, .016, .235), rot('x', 4), ch=.008)), O*1.05)
    for i in range(5): P(at(box((-.19+i*.095, .665, -.262), (.036, .255, .009), rot('x', -14), ch=.004)), O)
    P(at(box((0, .925, -.325), (.245, .034, .012), rot('x', -14), ch=.006)), O)
    P(xf(lathe([(0, .655), (.25, .655), (.262, .648), (.262, .632), (.245, .625), (.045, .620), (.036, .60), (.030, .08), (.10, .055), (.19, .012), (.195, 0)][::-1], 20), None, (.40, .40, -.34)), Y); return m, dict(angle=38, ao=(40, .5, True))

# ------------------------------------------------------------------ the two low walls of the whirl corridor in the leisure pool
def whirl_walls():
    """They stand 0.2 m out of the water, with copings of white rounded tiles (scan, survey). Numbers: layout 'whirl'; origin = its middle at deck level, angles from +x towards +z, each wall open towards -x."""
    L = json.load(open(ROOT+'/build/layout_v4.json'))['whirl']; m = Mesh(); top = L.get('top', .05); rng = np.random.default_rng(5)
    for k, n in (('inner_ring', 40), ('outer_wall', 72)):
        q = L[k]; r0, r1 = q['r_in'], q['r_out']; A = np.radians(np.linspace(q['gap_deg'][1], q['gap_deg'][0]+360, n+1)); e = min(.07, (r1-r0)*.3)
        prof = [(r0, -1.40), (r0, top-.075), (r0+.012, top-.035), (r0+e*.5, top-.008), (r0+e, top), (r1-e, top), (r1-e*.5, top-.008), (r1-.012, top-.035), (r1, top-.075), (r1, -1.40)]
        G_ = np.array([[(r*math.cos(a), y, r*math.sin(a)) for a in A] for r, y in prof]); Lp = np.concatenate([[0], np.cumsum([math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(prof, prof[1:])])]); U = np.stack(np.broadcast_arrays(((A-A[0])*(r0+r1)/2)[None], Lp[:, None]), -1)
        V, F, T = strip(G_, U, False); t = V[F[len(F)//2]]; up = np.cross(t[1]-t[0], t[2]-t[0]); c = t.mean(0)
        if up @ (c*[1, 0, 1]/max(np.hypot(c[0], c[2]), 1e-9)*(1 if np.hypot(c[0], c[2]) > (r0+r1)/2 else -1)+[0, 1e-3, 0]) < 0: F = F[:, ::-1]; T = T[:, ::-1]
        wet = np.clip((V[:, 1]-(-.15))/.03, 0, 1)[:, None]; tile = np.clip(.93+.10*fbm(V*[1, 3, 1], 9., 2, 3), .82, 1.02)[:, None]; m.add(V, F, T, 'paint', ((1-wet)*np.array([.36, .50, .52])+wet*np.array([.80, .81, .79]))*tile)
        for j, s in ((0, 1), (n, -1)):                                 # the two ends
            P_ = G_[:, j]; f = np.array([(0, i, i+1) for i in range(1, len(prof)-1)]); f = f if s > 0 else f[:, ::-1]; nrm = np.cross(P_[1]-P_[0], P_[2]-P_[0]); d = np.array([-math.sin(A[j]), 0, math.cos(A[j])])*(-s)
            if np.cross(P_[f[0][1]]-P_[f[0][0]], P_[f[0][2]]-P_[f[0][0]]) @ d < 0: f = f[:, ::-1]
            m.add(P_, f, np.stack([np.stack([np.hypot(P_[:, 0], P_[:, 2]), P_[:, 1]], 1)[f[:, i]] for i in range(3)], 1), 'paint', np.array([.78, .79, .77])*np.clip((P_[:, 1:2]+.15)/.03, .5, 1))
    return m, dict(angle=50, ao=None)

# ------------------------------------------------------------------ the entrance dome behind the wing, 79 m away: only seen over the roofs
def skyline_dome():
    """Heights over the deck, from the scan (block, drum) and a summer picture of the thermal side (shell, lantern, spire; the scan melted them). Same plan as the two domes of the courtyard: a square with cut corners."""
    m = Mesh(); RHO = 1.21; SL, ST = np.array([.50, .68, 1.0]), np.array([.105, .118, .145])      # cooler than the material: out there the light volume still gives it the warm light of the courtyard
    def ring(A, y, rho, n=6):
        t = rho*math.sqrt(2)-1; o = []
        for k in range(8):
            for u in np.linspace(-1, 1, n, endpoint=False): d = (rho*A if k % 2 else A); s = (rho*A*math.tan(math.pi/4-math.atan(t)) if k % 2 else A*t)*u; b = k*math.pi/4; o.append((d*math.sin(b)+s*math.cos(b), y, d*math.cos(b)-s*math.sin(b)))
        return np.array(o)
    def skin(tab, rho, mat, col):
        R = np.array([ring(A, y, rho) for A, y in tab]); n = R.shape[1]; L = np.concatenate([[0], np.cumsum([math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(tab, tab[1:])])]); w = 2*math.pi*max(a for a, _ in tab); U = np.stack(np.broadcast_arrays((np.arange(n+1)/n*w)[None], L[:, None]), -1); V, F, T = strip(R, U, True); m.add(V, F, T, mat, col)
    skin([(6.9, 12.), (6.9, 19.6), (7.15, 19.7), (7.15, 20.1), (5.95, 20.2), (5.95, 22.9), (6.25, 23.0), (6.25, 23.3), (5.6, 23.4), (5.5, 24.3), (4.4, 24.4)], 1.16, 'paint', ST)
    skin([(4.62, 24.2), (4.62, 24.9), (4.45, 25.0), (4.48, 26.0), (4.46, 26.9), (4.22, 27.7), (3.80, 28.6), (3.28, 29.4), (2.65, 30.1), (2.02, 30.65), (1.45, 31.0), (1.18, 31.2), (1.22, 31.45), (.92, 31.6)], RHO, 'copper_dark', SL)
    skin([(.86, 31.5), (.86, 32.0), (1.38, 32.45), (1.42, 32.65), (.90, 32.9), (.86, 33.3), (.88, 34.4), (1.02, 34.6), (1.02, 34.8), (.86, 35.1), (.55, 35.6), (.28, 35.95), (.20, 36.1)], 1.12, 'copper_dark', SL)
    P = lathe([(.20, 36.0), (.36, 36.3), (.38, 36.6), (.20, 36.85), (.13, 37.1), (.12, 37.6), (.30, 37.75), (.32, 37.95), (.12, 38.1), (.075, 38.4), (.06, 40.5), (.17, 40.6), (.18, 40.8), (.05, 41.0), (0, 41.05)], 10); m.add(*P, 'copper_dark', SL)
    for k in range(4):                                             # round gables over the windows of the drum, and the windows themselves as dark fields
        R = rot('y', 90*k); a = np.radians(np.linspace(0, 180, 13)); g = [(2.9*math.cos(q), 23.2+1.9*math.sin(q)) for q in a]; p = poly([(-2.9, 22.6), (2.9, 22.6)]+g, 5.0, 6.15); m.add(*xf(p, R), 'paint', ST*1.05)
        g = [(2.1*math.cos(q), 22.6+1.5*math.sin(q)) for q in a]; p = poly([(-2.1, 20.4), (2.1, 20.4)]+g, 5.9, 6.19); m.add(*xf(p, R), 'paint', ST*.25)
    for k in range(8): b = math.pi/8+k*math.pi/4; P = lathe([(.30, 23.3), (.30, 24.2), (.42, 24.3), (.34, 24.7), (.16, 25.1), (.30, 25.4), (.12, 25.8), (0, 25.9)], 6); m.add(P[0]+[6.55*math.sin(b), 0, 6.55*math.cos(b)], P[1], P[2], 'paint', ST)
    for k in range(4): b = k*math.pi/2; P = box((4.5*math.sin(b), 26.2, 4.5*math.cos(b)), (.65 if k % 2 == 0 else .5, .55, .5 if k % 2 == 0 else .65), ch=.12); m.add(*P, 'copper_dark', SL)           # dormers
    return m, dict(angle=44, ao=None)
