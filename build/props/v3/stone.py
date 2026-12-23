"""Tiered fountain (portal end), rim urns with pansies, planters."""
from kit import *
from kit import _clean
def revolve(prof, th, mod=None, uvr=None, c=(0, 0, 0)):
    """lathe with free angles th (radians, increasing); mod(th, j, r, y) -> r, y"""
    prof = np.asarray(prof, float); th = np.asarray(th, float); m, n = len(prof), len(th); P = np.empty((m, n, 3))
    for j, (r, y) in enumerate(prof):
        rr, yy = (np.full(n, r), np.full(n, y)) if mod is None else mod(th, j, r, y); P[j] = np.stack([rr * np.sin(th), np.broadcast_to(yy, n), rr * np.cos(th)], 1)
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(prof, axis=0).T))]); R = uvr or max(prof[:, 0].mean(), 1e-3); t2 = np.append(th, th[0] + 2 * math.pi) * R
    U = np.stack(np.broadcast_arrays(t2[None], L[:, None]), -1); V, F, T = strip(P, U, True); V, F = weld(V + np.asarray(c, float), F); return _clean(V, F, T)
def ngon(prof, n, phase=0., c=(0, 0, 0)):
    """n-sided prism body with flat faces: prof [(circumradius, y)]"""
    return revolve(prof, np.arange(n) * 2 * math.pi / n + phase, c=c)
def disc(r, y, n, up=True, phase=0., c=(0, 0, 0)):
    th = np.arange(n) * 2 * math.pi / n + phase; V = np.vstack([[0, y, 0], np.stack([r * np.sin(th), np.full(n, y), r * np.cos(th)], 1)]) + np.asarray(c, float); f = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)]); f = f if up else f[:, ::-1]; return V, f, V[f][:, :, [0, 2]]
def tint(part, col): return part, np.ones((len(part[0]), 3)) * np.asarray(col)

RED = np.array([.86, .60, .52]); MOSS = np.array([.30, .42, .16])
def fountain_tiered(basin=True):
    m = Mesh(); S = 'stone_light'; rng = np.random.default_rng(3); ph = math.radians(22.5)
    stain = lambda V, base, lo=.62: np.asarray(base) * (lo + (1 - lo) * np.clip(.62 + .55 * fbm(V * [1, .45, 1], 1.9, 3, 5) + .25 * fbm(V, 7., 2, 9), 0, 1.15))[:, None]
    def put(p, base=RED, lo=.66): m.add(*p, S, stain(p[0], base, lo))
    if basin:
        # octagonal step and basin
        put(ngon([(2.42, -.02), (2.42, .150), (2.405, .172), (2.38, .178), (1.80, .178)], 8, ph), RED * .92)
        wall = [(1.985, .176), (1.985, .215), (1.955, .235), (1.930, .245), (1.900, .275), (1.872, .335), (1.858, .400), (1.862, .445), (1.885, .480), (1.915, .505), (1.925, .535), (1.918, .570), (1.895, .598), (1.860, .612), (1.700, .612), (1.672, .598), (1.655, .560), (1.650, .330)]
        put(ngon(wall, 8, ph)); f = disc(1.66, .335, 8, True, ph); m.add(*f, S, np.array([.36, .30, .26]) * np.ones((len(f[0]), 1)))
        # corner posts on every second corner: base, sunk panel with a bronze slot, flared cap
        for k in range(4):
            a = ph + math.pi / 4 + k * math.pi / 2 - math.pi / 4; R = rot('y', math.degrees(a)); at = R @ np.array([0, 0, 1.840])
            pf = [(.205, .170), (.205, .235), (.196, .246), (.182, .262), (.170, .290), (.164, .330), (.164, .520), (.170, .555), (.184, .585), (.202, .606), (.216, .618), (.222, .640), (.222, .672), (.212, .690), (.190, .702), (.0, .706)]
            put(xf(square(pf, .012), R, at)); put(xf(box((0, .425, .158), (.112, .100, .012), ch=.008), R, at), RED * 1.04); m.add(*xf(box((0, .440, .171), (.050, .010, .006), ch=.003), R, at), 'iron_black')
    # shaft: eight soft hollows
    th = np.linspace(0, 2 * math.pi, 32, endpoint=False)
    def flute(k): return lambda t, j, r, y: (r - k[j] * np.abs(np.sin(t * 4)) ** .8, y)
    sh = [(.330, .33), (.330, .41), (.315, .43), (.290, .45), (.272, .48), (.262, .56), (.252, .75), (.248, .90), (.256, 1.00), (.276, 1.08), (.300, 1.13), (.322, 1.155), (.326, 1.175), (.312, 1.19)]
    put(revolve(sh, th, flute([0, 0, 0, 0, .004, .012, .014, .014, .012, .008, .003, 0, 0, 0])))
    # great bowl: gadroons below, overhanging lip cut into leaves
    n = 20; pp = np.array([0, .26, .74]); th = np.sort(((np.arange(n)[:, None] + pp) * 2 * math.pi / n).ravel())
    def gad(k): return lambda t, j, r, y: (r - k[j] * (1 - np.abs(np.sin(t * n / 2)) ** .55) * r * .10, y)
    b = [(.20, 1.185), (.31, 1.190), (.400, 1.212), (.520, 1.262), (.625, 1.330), (.695, 1.400), (.728, 1.455), (.735, 1.480)]
    put(revolve(b, th, gad([.2, .7, 1, 1.1, 1, .8, .4, 0])))
    def leaf(t, j, r, y): d = np.abs(np.sin(t * n / 2)); w = [0, 0, 1, 1, .4, 0, 0, 0, 0][j]; return r - .012 * w * (1 - d), y - .026 * w * d ** .7 + .010 * w
    lip = [(.700, 1.478), (.760, 1.492), (.803, 1.500), (.812, 1.535), (.806, 1.585), (.785, 1.612), (.750, 1.622), (.700, 1.612), (.640, 1.560)]
    p = revolve(lip, th, leaf); put(p, RED * .95); put(revolve([(.640, 1.560), (.45, 1.50), (.20, 1.49)], np.linspace(0, 2 * math.pi, 24, endpoint=False)), np.array([.34, .33, .24]))
    # second stem: octagonal baluster
    put(ngon([(.330, 1.50), (.330, 1.555), (.300, 1.575), (.255, 1.590), (.236, 1.62), (.222, 1.70), (.226, 1.78), (.248, 1.84), (.290, 1.885), (.300, 1.905)], 8, ph))
    th = np.linspace(0, 2 * math.pi, 44, endpoint=False); wob = lambda t, j, r, y: (r * (1 + .012 * np.sin(t * 11 + j)), y)
    put(revolve([(.20, 1.895), (.300, 1.905), (.400, 1.940), (.490, 2.000), (.548, 2.060), (.570, 2.095)], th)); put(revolve([(.555, 2.092), (.588, 2.102), (.594, 2.125), (.590, 2.158), (.572, 2.176), (.535, 2.180), (.47, 2.150)], th, wob), RED * .9)
    # cushion of moss in the second bowl, spilling over one side
    def moss(t, j, r, y): h = .5 + .5 * np.sin(t - 1.0); k = [0, .4, 1, 1, .6][j]; w = 1 + .05 * np.sin(t * 7 + 2 * j) + .04 * np.sin(t * 17 + j * 5); return r * w * (1 + .09 * h * (j < 2)), y - .055 * h * (j == 0) + k * (.028 * h + .018 * np.sin(t * 5 + j * 2.3) + .012 * np.sin(t * 13 + j))
    p = revolve([(.585, 2.135), (.560, 2.185), (.42, 2.215), (.26, 2.220), (.12, 2.225)], np.linspace(0, 2 * math.pi, 40, endpoint=False), moss); g = np.clip(.55 + .7 * fbm(p[0], 11, 3, 2), .25, 1.3)[:, None]; m.add(*p, 'foliage', np.array([.060, .085, .028]) * g)
    put(revolve([(.170, 2.20), (.168, 2.225), (.140, 2.240), (.118, 2.262), (.112, 2.305), (.124, 2.350), (.156, 2.385), (.165, 2.400)], np.linspace(0, 2 * math.pi, 16, endpoint=False)))
    n2 = 14; th = np.linspace(0, 2 * math.pi, 42, endpoint=False); put(revolve([(.09, 2.392), (.165, 2.398), (.225, 2.425), (.270, 2.470), (.288, 2.510)], th, lambda t, j, r, y: (r - [0, .010, .016, .012, 0][j] * (1 - np.abs(np.sin(t * n2 / 2)) ** .6), y)))
    put(revolve([(.280, 2.508), (.306, 2.516), (.312, 2.540), (.304, 2.568), (.285, 2.580), (.262, 2.574), (.20, 2.545), (0, 2.535)], np.linspace(0, 2 * math.pi, 28, endpoint=False)), RED * .92)
    return m, dict(angle={'*': 34, 'foliage': 80}, ao=(72, .7, True))

# ------------------------------------------------------------------ urn
def pansies(m, y, R, seed=7, nleaf=95, nfl=17):
    """low winter pansies: dark leaf rosettes, a few large yellow and violet faces"""
    rng = np.random.default_rng(seed); G = 'foliage'; dome = lambda r: y + .010 + .050 * (1 - (r / R) ** 2)
    for i in range(nleaf):
        r = R * math.sqrt((i + .5) / nleaf) * .99; a = i * 2.39996 + rng.normal(0, .2); s = rng.uniform(.020, .033); p = np.array([r * math.sin(a), dome(r) + rng.uniform(-.012, .012), r * math.cos(a)]); Rm = rot('y', rng.random() * 360) @ rot('x', rng.uniform(-42, 5))
        V = np.array([(0, 0, 0), (-.52 * s, .12 * s, .75 * s), (0, -.02 * s, .85 * s), (.52 * s, .12 * s, .75 * s), (0, -.10 * s, 1.65 * s)]) @ Rm.T + p; f = np.array([[0, 2, 1], [0, 3, 2], [1, 2, 4], [2, 3, 4]]); f = f if np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]) @ (Rm @ [0, 1, 0]) > 0 else f[:, ::-1]
        g = np.array([.022, .058, .016]) * rng.uniform(.55, 1.6); m.add(V, f, V[f][:, :, [0, 2]], G, g * np.array([[.6], [1.], [.8], [1.], [1.25]]))
    YEL = (.80, .52, .010); VIO = (.080, .022, .26); EYE = (.030, .008, .035)
    for i in range(nfl):
        r = R * .90 * math.sqrt((i + .6) / nfl); a = i * 2.39996 + 1.1 + rng.normal(0, .25); c = np.array([r * math.sin(a), dome(r) + rng.uniform(.018, .042), r * math.cos(a)]); s = rng.uniform(.021, .029)
        n = np.array([math.sin(a), 0, math.cos(a)]) * (.35 + .7 * r / R) + rng.normal(0, .25, 3) + [0, .85, 0]; n /= np.linalg.norm(n); up = np.array([0, 1., 0]); u = up - n * (up @ n); u /= np.linalg.norm(u); w = np.cross(u, n); B = np.stack([w, u, n], 1)
        # five petals: two on top, two at the sides, a broad one below
        V = [(0, 0, -.004)]; F = []; C = [EYE if rng.random() < .8 else (.6, .38, .02)]; base = np.array(YEL if (i % 3 != 1) else VIO) * rng.uniform(.85, 1.15)
        for ang, l, wd in ((62, 1.0, .62), (118, 1.0, .62), (2, .92, .58), (178, .92, .58), (270, 1.08, .92)):
            q = math.radians(ang); d = np.array([math.cos(q), math.sin(q)]); t = np.array([-d[1], d[0]]); k = len(V); z = .004 if l > 1.05 else .001
            for x, yy in ((.42, -wd * .62), (.92, -wd * .60), (1.10, 0), (.92, wd * .60), (.42, wd * .62)): e = d * x * l * s + t * yy * s; V.append((e[0], e[1], z - .35 * s * x * x * .3))
            F += [(0, k, k + 1), (0, k + 1, k + 2), (0, k + 2, k + 3), (0, k + 3, k + 4)]; C += [base * .35 + np.array(EYE) * .65, base, base * 1.08, base, base * .35 + np.array(EYE) * .65]
        V = np.array(V) @ B.T + c; F = np.array(F); m.add(V, F, V[F][:, :, [0, 2]], G, np.array(C))
def _urn():
    m = Mesh(); S = 'stone_light'; bowl = np.array([.86, .79, .70]); ped = np.array([.92, .79, .66]); Y = .54
    mott = lambda V, b, k=.20: np.asarray(b) * (1 - k + 2 * k * np.clip(.5 + .8 * fbm(V, 3.1, 3, 4) + .4 * fbm(V, 14, 2, 8), 0, 1))[:, None]
    def put(p, b=bowl, k=.16): m.add(*p, S, mott(p[0], b, k))
    # pedestal, its lower block reaches down to the water on the pool side
    put(square([(.300, -.52), (.300, .205), (.293, .222), (.284, .228), (.284, .236), (.293, .240), (.293, .262), (.286, .270), (.272, .276), (.258, .290), (.247, .310), (.243, .326), (.232, .330), (.230, .338), (.230, .530), (.222, .540)], .010), ped)
    # foot: egg moulding, scotia, ring
    n = 18; t = np.sort(((np.arange(n)[:, None] + np.array([0, .30, .70])) * 2 * math.pi / n).ravel())
    egg = lambda k: (lambda th, j, r, y: (r - k[j] * .026 * (1 - np.abs(np.sin(th * n / 2)) ** .5), y))
    put(revolve([(.232, Y), (.246, Y + .016), (.250, Y + .040), (.240, Y + .066), (.215, Y + .084), (.186, Y + .090)], t, egg([.5, .9, 1, 1, .8, 0])), bowl * .93)
    t28 = np.linspace(0, 2 * math.pi, 28, endpoint=False)
    put(revolve([(.190, Y + .088), (.186, Y + .100), (.160, Y + .110), (.138, Y + .126), (.131, Y + .142), (.136, Y + .150), (.150, Y + .154), (.153, Y + .163), (.146, Y + .172), (.130, Y + .175)], t28), bowl * .9)
    # bowl: sixteen broad lobes with a narrow rib between them
    n = 16; pp = np.array([.0, .10, .38, .66, .76, .815, .945]); hh = np.array([0, .72, 1, .72, 0, .55, .55]); P = (np.arange(n)[:, None] + pp).ravel(); t = P * 2 * math.pi / n + 2 * math.pi / n * (.5 - .38); sh = np.tile(hh, n)
    k = [.25, .75, 1, 1, 1, 1, .85, .2]
    def lob(th, j, r, y): return r - .021 * k[j] * (1 - sh), y - (.020 * (1 - sh) if j == 6 else .008 * (1 - sh) if j == 7 else 0)
    put(revolve([(.120, Y + .172), (.205, Y + .182), (.272, Y + .214), (.322, Y + .262), (.348, Y + .312), (.357, Y + .356), (.350, Y + .392), (.326, Y + .408)], t, lob))
    t40 = np.linspace(0, 2 * math.pi, 40, endpoint=False)
    put(revolve([(.330, Y + .400), (.314, Y + .412), (.306, Y + .428), (.308, Y + .444), (.322, Y + .455), (.338, Y + .460), (.347, Y + .470), (.345, Y + .481), (.339, Y + .485), (.341, Y + .490), (.353, Y + .496), (.355, Y + .508), (.346, Y + .523), (.324, Y + .533), (.300, Y + .534), (.284, Y + .524), (.279, Y + .505), (.279, Y + .462)], t40))
    d = disc(.281, Y + .468, 20); m.add(*d, 'foliage', np.ones((21, 3)) * [.020, .013, .008])
    # four scroll handles on the diagonals: roll under the rim, tongue running down the bowl
    sec = [(-1, -.010), (-1, .008), (-.80, .013), (-.42, .013), (-.30, .006), (.30, .006), (.42, .013), (.80, .013), (1, .008), (1, -.010)]
    q = np.concatenate([[(.316, Y + .446, 0), (.346, Y + .470, 0)], spiral((.394, Y + .424, 0), .053, .050, 118, -62, 7), [(.402, Y + .366, 0), (.376, Y + .338, 0), (.349, Y + .290, 0), (.311, Y + .238, 0), (.256, Y + .202, 0)]])
    w = np.concatenate([[.044, .050], np.full(7, .055), [.052, .044, .035, .024, .010]]); v = np.concatenate([np.ones(9), [1, 1, 1, .9, .7]])
    for a in range(45, 405, 90):
        put(xf(sweep(q, [(b, s) for s, b in sec], up=(0, 0, 1), scale=np.stack([v, w], 1)), rot('y', a)), bowl * .97)
        put(xf(tube([(.392, Y + .423, -.0535), (.392, Y + .423, .0535)], .0425, 10), rot('y', a)), bowl * .9); put(xf(tube([(.388, Y + .425, -.0590), (.388, Y + .425, .0590)], .0150, 7), rot('y', a)), bowl)
    pansies(m, Y + .470, .270)
    return m, dict(angle={'*': 36, 'foliage': 60}, ao=(72, .40, False), ao_mats=['stone_light', 'foliage'])

def scaled(mesh, k, at=(0, 0, 0), into=None):
    """copy of a Mesh, scaled about the origin and moved; texture coordinates stay in metres"""
    V, F, U, M, C = mesh.get(); o = into or Mesh(); V = V * k + np.asarray(at, float)
    for n in dict.fromkeys(M.tolist()): f = M == n; ix, inv = np.unique(F[f], return_inverse=True); o.add(V[ix], inv.reshape(-1, 3), U[f] * k, n, C[ix])
    return o
def urn():
    """true size from the scan: rim .62 m, .92 m above the coping; on the pool side (-z) a round nozzle in the pedestal"""
    m, o = _urn(); m = scaled(m, .87); T = rot('x', -90); at = (0, .372, -.2005)
    m.add(*xf(lathe([(.034, .003), (.036, .009), (.043, .013), (.052, .012), (.056, .006), (.056, -.004)][::-1], 20), T, at), 'steel', np.ones((120, 3)) * [.62, .60, .55]); d = lathe([(.036, .004), (0, .004)], 20); m.add(*xf(d, T, at), 'paint', np.ones((len(d[0]), 3)) * [.018, .022, .024]); return m, dict(o, ao=(72, .36, False))
def planter_tiered():
    """leisure side: the old fountain is planted. Round stone ring (r 1.83, step r 2.16), red-brown earth with low shrubs, the three bowls in the middle (scan: top 2.15 m)"""
    m = Mesh(); S = 'stone_light'; rng = np.random.default_rng(17); st = lambda V, b, lo=.70: np.asarray(b) * (lo + (1 - lo) * np.clip(.6 + .6 * fbm(V, 1.9, 3, 5) + .25 * fbm(V, 7., 2, 9), 0, 1.15))[:, None]; LG = np.array([.80, .76, .70])
    n = np.linspace(0, 2 * math.pi, 56, endpoint=False); r = revolve([(2.16, -.03), (2.16, .115), (2.145, .135), (1.850, .140), (1.835, .160), (1.790, .190), (1.775, .230), (1.775, .350), (1.795, .385), (1.835, .400), (1.850, .420), (1.850, .465), (1.830, .490), (1.450, .495), (1.425, .480), (1.415, .330)], n); m.add(*r, S, st(r[0], LG))
    for k in range(4): q = xf(box((0, .270, 1.640), (.170, .270, .245), ch=.022), rot('y', 90 * k)); m.add(*q, S, st(q[0], LG * 1.02))
    e = revolve([(1.43, .400), (1.20, .425), (.80, .440), (.40, .435), (.0, .430)], np.linspace(0, 2 * math.pi, 40, endpoint=False), lambda t, j, r, y: (r, y + .016 * np.sin(t * 7 + j * 2.1) * (0 < j < 4))); m.add(*e, 'foliage', np.array([.100, .044, .030]) * (.55 + .9 * np.clip(.5 + .8 * fbm(e[0], 9, 3, 2), 0, 1))[:, None])
    c, _ = fountain_tiered(False); scaled(c, .90, (0, 0, 0), m); V = []; C = []
    for k in range(26):
        a = k * 2.39996; R = .78 + .52 * rng.random(); at = np.array([R * math.sin(a), .425, R * math.cos(a)]); h = rng.uniform(.14, .30); col = np.array([.060, .068, .026]) if rng.random() < .6 else np.array([.115, .040, .030])
        for i in range(34): b = rng.uniform(0, 6.283); el = rng.uniform(.35, 1.35); d = np.array([math.sin(b) * math.cos(el), math.sin(el), math.cos(b) * math.cos(el)]); o = at + d * h * rng.uniform(.25, .7) + rng.normal(0, .02, 3); w = np.cross(d, [math.cos(b), 0, -math.sin(b)]); w /= np.linalg.norm(w) + 1e-9; l = rng.uniform(.05, .09); g = col * rng.uniform(.6, 1.5); V += [o - w * .012, o + w * .012, o + d * l]; C += [g * .7, g * .7, g * 1.25]
    V = np.array(V); F = np.arange(len(V)).reshape(-1, 3); m.add(V, F, V[F][:, :, [0, 1]], 'foliage', np.array(C)); return m, dict(angle={'*': 38, 'foliage': 60}, ao=(48, .5, True), amin=.10)
