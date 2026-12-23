"""Rails, lamps, shower, benches, bins, roof hardware."""
from kit import *
from stone import revolve, ngon, disc
G, K, BR = 'iron_green', 'iron_black', 'brass'
def rod(a, b, r, n=8, up=None):
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; return tube([a, b], r, n, up=up or ((1, 0, 0) if abs(d[0]) < .8 * np.linalg.norm(d) else (0, 1, 0)))
def bar(path, w, t, up=(1, 0, 0), n=6, scale=None):
    """bar with rounded section: w across `up`..., t along it"""
    return sweep(path, oval(w, t, n), up=up, scale=scale)
def lathe_on(prof, n, axis, at):
    """lathe whose axis (local y) points along `axis`, origin at `at`"""
    return xf(lathe(prof, n), align([0, 1., 0], axis), at)
def bead(r, h, b, y): return [(b, y - h), (r * .9, y - h * .7), (r, y), (r * .9, y + h * .7), (b, y + h)]

# ------------------------------------------------------------------ pool rails
def _rail(slope, top, lowest, end_post):
    """tube of 55 mm: walking-stick curl, post on the coping at the origin, straight down into the water along +z"""
    m = Mesh(); a = math.radians(slope); d = np.array([0, -math.sin(a), math.cos(a)]); nu = np.array([0, math.cos(a), math.sin(a)]); r = .0275; R = .145
    J = np.array([0, top, 0]); P1 = J - d * .27; C = P1 - nu * R; t0 = math.degrees(math.atan2(nu[1], nu[2])); A = arc((0, C[1], C[2]), R, t0, t0 + 180, 15, 'zy'); L = (top - lowest) / math.sin(a)
    path = np.concatenate([[A[-1] + d * .13, A[-1] + d * .05], A[::-1], [J, J + d * L * .33, J + d * L * .66, J + d * L]]); worn = lambda V: np.clip(.86 + .22 * fbm(V * [6, 3, 3], 1.6, 3, 4), .6, 1.05)[:, None] * [1, 1, 1]
    p = tube(path, r, 14, up=(1, 0, 0)); m.add(*p, BR, worn(p[0]))
    e = A[-1] + d * .13; m.add(*lathe_on([(r, -.002), (r * .93, .006), (r * .6, .012), (0, .014)], 14, d, e), BR)
    dark = lambda p: m.add(*p, BR, np.full((len(p[0]), 3), 1.) * [.66, .62, .60])
    dark(rod((0, 0, 0), (0, top - .012, 0), .0215, 12)); dark(lathe([(.056, 0), (.056, .007), (.034, .012), (.027, .030), (.0225, .034)], 16))
    if end_post: q = J + d * (L - .05); dark(rod((0, end_post, q[2]), (0, q[1], q[2]), .0215, 10))
    return m
def stair_rail(): return _rail(28.5, .93, -1.05, -1.62), dict(angle=50, ao=(24, .25, False))
def swim_rail(): return _rail(36., .93, -1.00, -1.55), dict(angle=50, ao=(24, .25, False))

# ------------------------------------------------------------------ pool lamps
SH = .22; GD = .50                       # globe distance from the axis
def hexglobe(r, cut_top=.86, cut_bottom=-.94):
    """glass blown in a honeycomb mould: dual of a subdivided icosahedron, one flat facet per cell"""
    p = (1 + 5 ** .5) / 2; V = np.array([(-1, p, 0), (1, p, 0), (-1, -p, 0), (1, -p, 0), (0, -1, p), (0, 1, p), (0, -1, -p), (0, 1, -p), (p, 0, -1), (p, 0, 1), (-p, 0, -1), (-p, 0, 1)], float); V /= np.linalg.norm(V[0])
    F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]); n = 3; P = []; T = []; ix = {}
    def vid(q): q = q / np.linalg.norm(q); k = tuple(np.round(q, 5) + 0.); return ix.setdefault(k, (P.append(q), len(P) - 1)[1])
    for a, b, c in V[F]:
        g = {(i, j): vid(a * (n - i - j) + b * i + c * j) for i in range(n + 1) for j in range(n + 1 - i)}
        for i in range(n):
            for j in range(n - i): T.append((g[i, j], g[i + 1, j], g[i, j + 1]))
        for i in range(n):
            for j in range(n - i - 1): T.append((g[i + 1, j], g[i + 1, j + 1], g[i, j + 1]))
    P = np.array(P); T = np.array(T); cen = P[T].mean(1); cen /= np.linalg.norm(cen, axis=1)[:, None]; OV = []; OF = []; OC = []; rng = np.random.default_rng(2)
    for v in range(len(P)):
        f = np.where((T == v).any(1))[0]; c = P[v]
        if len(f) < 3 or c[1] > cut_top or c[1] < cut_bottom: continue
        u = np.cross(c, [.3, .2, .93]); u /= np.linalg.norm(u); w = np.cross(c, u); q = cen[f]; o = np.argsort(np.arctan2(q @ w, q @ u)); q = q[o] * r; k = len(OV)
        if len(q) < 3: continue
        q = q - np.outer((q - q.mean(0)) @ c, c) * .6; OV += list(q); OF += [(k, k + i, k + i + 1) for i in range(1, len(q) - 1)]; OC += [[rng.uniform(.80, 1.0)] * 3] * len(q)
    OV = np.array(OV); OF = np.array(OF); s = np.cross(OV[OF[:, 1]] - OV[OF[:, 0]], OV[OF[:, 2]] - OV[OF[:, 0]]); fl = np.einsum('ij,ij->i', s, OV[OF[:, 0]]) < 0; OF[fl] = OF[fl][:, ::-1]; return (OV, OF, boxuv(OV, OF)), np.array(OC)
def globe_head(m, x, y, lit):
    """crown of leaves, globe r .20, dark lower cap with drops; (x,y,0) = centre of the globe"""
    A = lambda p, c=None: m.add(*xf(p, t=(x, y, 0)), G, c)
    A(lathe([(.150, .128), (.150, .150), (.137, .158), (.141, .170), (.150, .178), (.146, .190), (.128, .200), (.122, .216), (.118, .226), (.040, .246), (.024, .252)], 18))
    for ring, (nl, r0, y0, r1, y1, w, o) in enumerate(((14, .124, .192, .200, .262, .035, 0.), (14, .110, .205, .164, .284, .030, .5))):
        for i in range(nl):
            a = (i + o) * 2 * math.pi / nl; d = np.array([math.sin(a), 0, math.cos(a)]); t = np.array([d[2], 0, -d[0]]); P = lambda r, yy, s: d * r + [0, yy, 0] + t * s
            V = np.array([P(r0, y0, -w * .8), P(r0, y0, w * .8), P((r0 + r1) / 2 - .008, (y0 + y1) / 2 + .006, w), P(r1, y1 - .006, 0), P((r0 + r1) / 2 - .008, (y0 + y1) / 2 + .006, -w)]); f = np.array([[0, 1, 2], [0, 2, 4], [4, 2, 3]]); nn = np.cross(V[1] - V[0], V[2] - V[0]); f = f if nn @ d > 0 else f[:, ::-1]
            V2 = np.concatenate([V, V - d * .0016]); F = np.concatenate([f, f[:, ::-1] + 5]); A((V2, F, V2[F][:, :, [0, 1]]))          # two coincident sheets, each seen from its own side
    A(lathe([(0, -.300), (.010, -.294), (.014, -.284), (.008, -.274), (.012, -.262), (.019, -.254), (.012, -.244), (.018, -.234), (.052, -.212), (.092, -.186), (.108, -.170), (.108, -.162), (.100, -.158)], 16), np.array([.6, .6, .6]))
    if lit: e = np.linspace(-.56, .50, 11) * math.pi / 2 * 1.02; m.add(*xf(lathe([(.200 * math.cos(q), .200 * math.sin(q)) for q in np.linspace(-1.03, .80, 11)], 24), t=(x, y, 0)), 'glass_lamp')
    else: p, c = hexglobe(.200); m.add(*xf(p, t=(x, y, 0)), 'glass_off', c * np.clip(.72 + 1.2 * (p[0][:, 1:2] + .2), .7, 1.02))
def lamp_iron(m, y0, half):
    """cast-iron part; y0 = top of the pedestal, globes at y0 + 3.62"""
    S_ = lambda y: y if y < 1.2 else y - SH * min(1., (y - 1.2) / 2.0); Y = lambda pr: [(r, y0 + S_(y)) for r, y in pr]; yg = y0 + 3.77 - SH; n = 12
    m.add(*ngon(Y([(.150, 0), (.150, .014), (.126, .030), (.112, .060), (.104, .100), (.0985, .20), (.0905, .700)]), n), G); m.add(*lathe(Y(bead(.106, .016, .088, .705)), 20), G)
    m.add(*ngon(Y([(.0895, .710), (.082, 1.045)]), n), G); m.add(*lathe(Y([(.082, 1.035), (.095, 1.045), (.095, 1.060), (.086, 1.068), (.084, 1.090), (.098, 1.104), (.112, 1.112), (.112, 1.132), (.094, 1.142), (.070, 1.152), (.060, 1.165)]), 20), G)
    m.add(*ngon(Y([(.0605, 1.155), (.0555, 1.80)]), n), G); m.add(*lathe(Y(bead(.070, .013, .054, 1.803)), 16), G); m.add(*ngon(Y([(.0550, 1.805), (.0500, 2.52)]), n), G); m.add(*lathe(Y(bead(.064, .012, .049, 2.523)), 16), G); m.add(*ngon(Y([(.0495, 2.525), (.0445, 3.24)]), n), G)
    m.add(*lathe(Y([(.044, 3.225), (.056, 3.235), (.056, 3.248), (.050, 3.256), (.050, 3.274), (.060, 3.284), (.082, 3.304), (.084, 3.326), (.076, 3.334), (.082, 3.342), (.082, 3.362), (.068, 3.380), (.052, 3.412), (.042, 3.450), (.038, 3.480)]), 20), G)
    m.add(*tube([(0, y0 + 3.46 - SH, 0), (0, y0 + 4.26 - SH, 0)], .0375, 14, up=(1, 0, 0)), G)
    for y in (3.70, 3.98): m.add(*lathe(Y(bead(.044, .008, .037, y)), 14), G)
    m.add(*lathe(Y([(.036, 4.245), (.050, 4.255), (.052, 4.268), (.044, 4.280), (.046, 4.292), (.036, 4.322), (.016, 4.358), (0, 4.372)]), 14), G)
    xi = .098; R = (GD - xi) / 2; yc = yg + .43
    for s in (1, -1):
        A = arc((s * (xi + R), yc, 0), R, 180 if s > 0 else 0, 0 if s > 0 else 180, 17); m.add(*tube(np.concatenate([[(s * xi, yg - .235, 0), (s * xi, yg + .1, 0)], A, [(s * GD, yg + .245, 0)]]), .0235, 10, up=(0, 0, 1)), G)
        m.add(*xf(lathe([(0, -.024), (.018, -.020), (.029, -.006), (.030, .012), (.0235, .020)], 12), t=(s * xi, yg - .235, 0)), G)
        for y in (3.74, 4.02): m.add(*box((s * .066, y0 + y - SH, 0), (.036, .011, .010), ch=.003), G); m.add(*xf(lathe(bead(.031, .012, .023, 0), 10), t=(s * xi, y0 + y - SH, 0)), G)
        globe_head(m, s * GD, yg, not (half and s < 0))
def lamp_stone(m):
    c = lambda p: np.array([.97, .90, .82]) * np.clip(.86 + .3 * fbm(p[0], 2.6, 3, 6), .62, 1.06)[:, None]
    for q in (square([(.352, 0), (.360, .010), (.360, .215), (.350, .226), (.332, .232), (.318, .246), (.300, .272), (.294, .290), (.284, .296), (.284, .700), (.292, .708), (.292, .724), (.300, .740), (.322, .760), (.345, .772), (.392, .780), (.398, .788), (.398, .868), (.390, .878), (.300, .884), (.292, .888), (.292, .970), (.284, .980)], .010),): m.add(*q, 'stone_light', c(q))
    for a in range(0, 360, 90):
        for q in (box((0, .500, .286), (.190, .165, .010), ch=.006),): q = xf(q, rot('y', a)); m.add(*q, 'stone_light', c(q))
LAMP = dict(angle=dict(iron_green=32, stone_light=36, glass_lamp=60, glass_off=5), ao=(40, .35, True), ao_mats=['iron_green', 'stone_light'])
def _lamp(ped, half):
    """the stone pedestal (top y 1.05) belongs to the architecture (sec_cz2.pedestal); ped=True adds one for places without it. Globes at (+-.50, 4.60, 0)"""
    m = Mesh(); lamp_iron(m, 1.045, half); ped and lamp_stone(m); return m, LAMP
def lamp(): return _lamp(False, False)
def lamp_half(): return _lamp(False, True)
def lamp_ped(): return _lamp(True, False)

def terrace_lamp():
    m = Mesh(); m.add(*ngon([(.150, 0), (.150, .016), (.138, .026), (.108, .044), (.098, .060), (.070, .098), (.056, .130), (.050, .150)], 8, math.pi / 8), G)
    m.add(*lathe([(.048, .145), (.056, .152), (.058, .166), (.050, .178), (.038, .186), (.034, .205)], 14), G); m.add(*ngon([(.0330, .19), (.0300, .72)], 10), G); m.add(*lathe(bead(.040, .013, .028, .725), 14), G); m.add(*ngon([(.0275, .73), (.0240, 1.17)], 10), G)
    m.add(*lathe([(.024, 1.155), (.033, 1.165), (.034, 1.178), (.028, 1.188), (.034, 1.215), (.052, 1.258), (.072, 1.290), (.084, 1.302), (.084, 1.318), (.074, 1.324)], 16), G)
    m.add(*xf(lathe([(.125 * math.cos(q), .125 * math.sin(q)) for q in np.linspace(-.95, 1.5707, 11)], 22), t=(0, 1.425, 0)), 'glass_lamp'); return m, dict(angle=40, ao=(40, .3, True), ao_mats=['iron_green'])
def wall_lantern():
    """bracket as in a reference picture: plate on the wall, U-shaped arm, globe standing in a cup. Origin on the wall at globe height, globe centre z=.42"""
    m = Mesh(); z = .42; r = .135; yp = -.285
    m.add(*lathe_on([(.088, 0), (.090, .012), (.080, .022), (.056, .034), (.034, .046), (0, .054)], 18, (0, 0, 1), (0, yp, 0)), G)
    q = np.array([(0, yp, .03), (0, yp - .015, .095), (0, yp - .085, .165), (0, yp - .150, .235), (0, yp - .165, .300), (0, yp - .125, .365), (0, yp - .045, .405), (0, yp + .045, z)]); m.add(*tube(smoothpath(q, 18), .0125, 9, up=(1, 0, 0)), G)
    m.add(*xf(lathe([(.012, -.262), (.022, -.254), (.026, -.236), (.052, -.226), (.098, -.216), (.108, -.208), (.104, -.198), (.078, -.190), (.072, -.176), (.078, -.150), (.088, -.128), (.094, -.116), (.090, -.104)], 18), t=(0, 0, z)), G)
    m.add(*xf(lathe([(r * math.cos(q), r * math.sin(q)) for q in np.linspace(-.90, 1.17, 11)], 22), t=(0, 0, z)), 'glass_lamp')
    m.add(*xf(lathe([(.056, .121), (.060, .128), (.052, .138), (.030, .152), (.014, .170), (.008, .186), (.012, .198), (.006, .222), (0, .232)], 14), t=(0, 0, z)), G); return m, dict(angle=40, ao=(40, .2, False), ao_mats=['iron_green'])

def shower_post():
    """green cast-iron shower at the pool edge (right): square plinth, octagonal shaft, four double pipes that arch out to shower heads"""
    m = Mesh(); m.add(*square([(.185, 0), (.185, .115), (.176, .125), (.150, .130)], .012), G); m.add(*ngon([(.158, .125), (.150, .140), (.142, .165), (.138, 1.03)], 8, math.pi / 8), G)
    m.add(*lathe([(.128, 1.02), (.150, 1.030), (.152, 1.048), (.142, 1.058), (.142, 1.070)], 20), G); m.add(*ngon([(.146, 1.065), (.132, 1.10), (.102, 1.300)], 8, math.pi / 8), G); m.add(*lathe([(.092, 1.290), (.112, 1.298), (.114, 1.314), (.104, 1.324), (.106, 1.350), (.112, 1.362), (.108, 1.378), (.082, 1.390)], 20), G)
    m.add(*ngon([(.080, 1.38), (.068, 2.17), (.063, 2.36)], 12), G)
    for y in (2.19, 2.25, 2.31): m.add(*lathe(bead(.082, .018, .064, y), 16), G)
    m.add(*lathe([(.062, 2.31), (.060, 2.385), (.070, 2.400), (.106, 2.412), (.110, 2.426), (.090, 2.438), (.040, 2.448), (.030, 2.470)], 18), G); m.add(*tube([(math.sin(t) * .105, 2.578 + math.cos(t) * .118, 0) for t in np.linspace(math.pi, 3 * math.pi, 21)], .011, 6, up=(0, 0, 1)), G)
    for a in range(0, 360, 90):
        R = rot('y', a + 28); P = lambda q: xf(q, R); T = lambda pts, r, n=6, up=(0, 0, 1): m.add(*P(tube(pts, r, n, up=up)), G)
        A = arc((.375, 2.33, 0), .275, 180, 8, 15); E = np.array([(.652, 2.27, 0), (.640, 2.16, 0), (.610, 2.06, 0), (.592, 2.02, 0)]); B = arc((.375, 2.325, 0), .238, 180, 10, 12)
        T(np.concatenate([[(.100, 1.12, 0), (.100, 1.9, 0)], A, E]), .0105, 7); T(np.concatenate([[(.104, 2.16, 0), (.128, 2.25, 0)], B, [(.622, 2.27, 0), (.640, 2.19, 0)]]), .0068, 5)
        T(np.concatenate([[(.104, 2.215, 0)], spiral((.178, 2.165, 0), .058, .016, 128, -190, 13)]), .0062, 5); T(np.concatenate([[(.648, 2.225, 0)], spiral((.583, 2.195, 0), .050, .014, 48, 370, 13)]), .0062, 5); T(np.concatenate([[(.630, 2.115, 0)], spiral((.578, 2.092, 0), .036, .012, 30, 330, 10)]), .0055, 5)
        T([(.055, 2.19, 0), (.104, 2.19, 0)], .008, 5, (0, 1, 0)); T([(.055, 1.37, 0), (.104, 1.37, 0)], .008, 5, (0, 1, 0))
        m.add(*P(xf(lathe([(0, -.026), (.034, -.030), (.036, -.022), (.030, -.004), (.014, .012), (.011, .022)], 12), rot('z', -24), (.584, 2.000, 0))), G)      # rose
        m.add(*P(xf(lathe([(.017, -.03), (.019, -.02), (.019, .02), (.017, .03)], 10), t=(.100, 1.12, 0))), G); m.add(*P(lathe_on([(.013, 0), (.013, .022), (.021, .026), (.021, .036), (.014, .042), (0, .044)], 10, (1, 0, 0), (.112, 1.12, 0))), 'roof_zinc')   # push valve
    return m, dict(angle=38, ao=(40, .35, True))
