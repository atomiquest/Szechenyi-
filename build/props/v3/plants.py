"""Oleanders in terracotta boxes, clipped conifers, Christmas tree, bare plane tree, potted shrubs."""
from kit import *
from stone import revolve, ngon, disc
G = 'foliage'
class Leaves:
    """collects single-sided leaf triangles (the material is two-sided)"""
    def __init__(s): s.V = []; s.C = []
    def tri(s, a, b, c, ca, cb, cc): s.V += [a, b, c]; s.C += [ca, cb, cc]
    def put(s, m): V = np.array(s.V, float); C = np.array(s.C, float); F = np.arange(len(V)).reshape(-1, 3); m.add(V, F, V[F][:, :, [0, 1]], G, C)
def terracotta_box(m, w=.47, d=.21, h=.34):
    c = np.array([.42, .155, .085]); p = square([(w - .035, 0), (w - .03, .01), (w - .012, h - .06), (w - .008, h - .058), (w, h - .052), (w, h - .004), (w - .006, h), (w - .026, h), (w - .030, h - .05)], .02, asp=d / w); m.add(*p, 'paint', np.ones((len(p[0]), 3)) * c * np.clip(.8 + .4 * fbm(p[0], 5, 3, 2), .5, 1.1)[:, None]); q = box((0, h - .055, 0), (w - .03, .004, d - .03), ch=.001); m.add(*q, G, np.ones((len(q[0]), 3)) * [.018, .012, .008])
def oleander_pot():
    m = Mesh(); rng = np.random.default_rng(12); terracotta_box(m); L = Leaves(); ns = 74; y0 = .28
    for i in range(ns):
        px = -.38 + .76 * ((i + rng.random()) / ns); pz = rng.uniform(-.13, .13); a = math.atan2(px * .8 + rng.normal(0, .15), pz * 2.2 + rng.normal(0, .25)); d = np.array([math.sin(a), 0, math.cos(a)]); Hh = rng.uniform(.62, 1.36); out = rng.uniform(.08, .50); t = np.linspace(0, 1, 6); path = np.stack([np.array([px, y0, pz]) + d * out * x ** 1.6 + [0, Hh * x, 0] for x in t]); path[1:] += rng.normal(0, .012, (5, 3)); st = tube(path, .006, 3, scale=np.linspace(1, .4, 6), up=(1, 0, .1)); m.add(*st, G, np.ones((len(st[0]), 3)) * [.085, .072, .034])
        nw = 12
        for w in range(nw):
            x = .16 + .84 * ((w + .5) / nw) ** .9; p = np.array([np.interp(x, t, path[:, k]) for k in range(3)]); T = np.array([np.interp(min(1, x + .05), t, path[:, k]) - np.interp(x - .05, t, path[:, k]) for k in range(3)]); T /= np.linalg.norm(T); s0 = np.cross(T, [.3, .1, .9]); s0 /= np.linalg.norm(s0); s1 = np.cross(T, s0)
            for q in range(3):
                b = 2 * math.pi * q / 3 + w * 1.05 + rng.normal(0, .25); o = s0 * math.cos(b) + s1 * math.sin(b); el = math.radians(rng.uniform(30, 62) + (20 if x > .9 else 0)); l = rng.uniform(.14, .22) * (.8 if x > .93 else 1); wd = rng.uniform(.013, .019); u = T * math.sin(el) + o * math.cos(el); n = T * math.cos(el) - o * math.sin(el); sd = np.cross(n, u); tip = p + u * l - n * l * rng.uniform(-.02, .14); a1 = p + u * l * .42 - sd * wd + n * .003; a2 = p + u * l * .46 + sd * wd + n * .003
                g = np.array([.128, .140, .034]) * rng.uniform(.6, 1.45) * (.45 + .70 * x) * (1 + .35 * rng.random() * np.array([1, .6, .2])); L.tri(p, a2, tip, g * .7, g, g * 1.15); L.tri(p, tip, a1, g * .7, g * 1.15, g * .86)
    L.put(m); return m, dict(angle={'*': 40, G: 50}, ao=(32, .45, True), amin=.12)
def _sprays(L, rng, H0, H1, radius, n, col, size, droop=0., up=.7, warm=None):
    """dense coat of short sprays around an axis: juniper / clipped spruce"""
    for i in range(n):
        f = ((i + rng.random()) / n); y = H0 + (H1 - H0) * f; R = radius(f); a = i * 2.39996 + rng.normal(0, .3); d = np.array([math.sin(a), 0, math.cos(a)]); r = R * rng.uniform(.62, .98) * (1 + .10 * math.sin(a * 3 + y * 5)); p = d * r + [0, y, 0]; tilt = up + rng.normal(0, .25); u = d * math.cos(tilt) + np.array([0, math.sin(tilt) - droop, 0]) + rng.normal(0, .18, 3); u /= np.linalg.norm(u); s = np.cross(u, d + rng.normal(0, .3, 3)); s /= np.linalg.norm(s) + 1e-9; l = size * rng.uniform(.7, 1.35) * (.55 + .6 * R / max(radius(0.), .01)); depth = np.clip((r / max(R, .01) - .55) / .45, 0, 1); g = np.array(col) * rng.uniform(.65, 1.4) * (.30 + .85 * depth)
        for k in range(3): v = u + s * (k - 1) * .55 + rng.normal(0, .08, 3); v /= np.linalg.norm(v); w = np.cross(v, d); w /= np.linalg.norm(w) + 1e-9; q = l * (1. if k == 1 else .75); L.tri(p - w * .030 - v * .03, p + w * .030 - v * .02, p + v * q, g * .6, g * .6, g * 1.25)
def conifer():
    """columnar juniper in a dark red box, 4.3 m, a chain of small warm lights"""
    m = Mesh(); rng = np.random.default_rng(21); c = np.array([.075, .022, .018]); p = square([(.36, 0), (.38, .02), (.40, .42), (.415, .43), (.415, .47), (.38, .475), (.375, .44)], .02); m.add(*p, 'paint', np.ones((len(p[0]), 3)) * c); q = box((0, .43, 0), (.37, .005, .37), ch=.001); m.add(*q, G, np.ones((len(q[0]), 3)) * [.02, .014, .01])
    rad = lambda f: .62 * (1 - f) ** .62 * (.72 + .28 * min(1, f * 6)) + .02; core = revolve([(.05, .5), (.20, .55), (.30, .9), (.29, 1.6), (.24, 2.4), (.17, 3.2), (.08, 3.8), (.01, 4.0)], np.linspace(0, 2 * math.pi, 14, endpoint=False), lambda t, j, r, y: (r * (1 + .14 * np.sin(t * 5 + j * 2.1)), y)); m.add(*core, G, np.ones((len(core[0]), 3)) * [.018, .026, .020]); L = Leaves(); _sprays(L, rng, .50, 4.28, rad, 2100, (.112, .138, .112), .25, up=.98); L.put(m); _lights(m, rng, lambda f: rad(f) * 1.0, .75, 4.1, 64, 6); return m, dict(angle={'*': 40, G: 50}, ao=(24, .5, True), amin=.10, ao_mats=[G, 'paint'])
def _lights(m, rng, rad, y0, y1, n, turns):
    o = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float); fo = np.array([(0, 2, 4), (4, 2, 1), (1, 2, 5), (5, 2, 0), (4, 3, 0), (1, 3, 4), (5, 3, 1), (0, 3, 5)]); fo = fo if signed_volume(o, fo) > 0 else fo[:, ::-1]
    for i in range(n): f = (i + .5) / n; f2 = 1 - (1 - f) ** .75; a = f * turns * 2 * math.pi + rng.normal(0, .1); y = y0 + (y1 - y0) * f2; r = rad((y - y0) / (y1 - y0) * .93 + .03) * rng.uniform(.95, 1.04) + .02; v = o * .011 + [r * math.sin(a), y + rng.normal(0, .04), r * math.cos(a)]; m.add(v, fo, v[fo][:, :, [0, 1]], 'fairy')
def xmas_tree():
    """fir on the upper Francsek terrace: 3.7 m high, 2.8 m wide, many warm lights"""
    m = Mesh(); rng = np.random.default_rng(31); m.add(*rod_((0, 0, 0), (0, 3.4, 0), .055), 'bark', (.7, .6, .5)); L = Leaves(); H_ = 3.7; tiers = 21
    core = revolve([(.05, .40), (.34, .44), (.46, .60), (.36, 1.2), (.24, 2.0), (.11, 2.9), (.01, 3.3)], np.linspace(0, 2 * math.pi, 14, endpoint=False), lambda t, j, r, y: (r * (1 + .16 * np.sin(t * 6 + j * 1.7)), y)); m.add(*core, G, np.ones((len(core[0]), 3)) * [.012, .022, .012])
    for k in range(tiers):
        f = k / (tiers - 1); y = .42 + (H_ - .60) * f ** .95; R = 1.38 * (1 - f) ** .9 + .07; nb = max(6, int(19 * (1 - f) ** .55))
        for b in range(nb):
            a = 2 * math.pi * (b + .5 * (k % 2)) / nb + rng.normal(0, .12); Lb = R * rng.uniform(.82, 1.1); o = np.array([math.sin(a), 0, math.cos(a)]); u = o + [0, -.34 * (1 - f) + (1.0 * f if f > .8 else .10) + rng.normal(0, .05), 0]; u /= np.linalg.norm(u); p = np.array([0, y + .06, 0]) + o * .05; tip = p + u * Lb + [0, Lb * .16, 0]; nn = np.cross(np.cross(u, [0, 1, 0]), u); nn /= np.linalg.norm(nn); s = np.cross(nn, u)
            for t in np.linspace(.16, .97, 9):
                q = p + (tip - p) * t; l = Lb * (.34 - .16 * t) + .055
                for sd in (-1, 1):
                    d = u * .70 + s * sd * .72 + [0, -.18, 0] + rng.normal(0, .07, 3); g = np.array([.050, .092, .042]) * rng.uniform(.7, 1.35) * (.35 + .8 * t); w = np.cross(d, nn); w /= np.linalg.norm(w) + 1e-9; L.tri(q - w * .045, q + w * .045, q + d * l, g * .75, g * .75, g * 1.2)
            g = np.array([.050, .092, .042]); L.tri(tip - s * .035 - u * .05, tip + s * .035 - u * .05, tip + u * .09, g, g, g * 1.3)
    L.put(m); _lights(m, rng, lambda f: 1.36 * (1 - f) ** .92 + .05, .55, 3.55, 150, 11); return m, dict(angle={'*': 40, G: 50}, ao=(24, .6, True), amin=.10, ao_mats=[G, 'bark'])
def rod_(a, b, r, n=7): return tube([np.asarray(a, float), np.asarray(b, float)], r, n, up=(1, 0, 0), scale=np.array([1, .35]))
def pot_shrub():
    """round clipped shrub in a dark pot (Francsek side)"""
    m = Mesh(); rng = np.random.default_rng(41); p = lathe([(.20, 0), (.215, .01), (.27, .34), (.29, .35), (.29, .40), (.265, .405), (.255, .36)], 20); m.add(*p, 'paint', np.ones((len(p[0]), 3)) * [.045, .040, .038]); d = disc(.26, .37, 14); m.add(*d, G, np.ones((15, 3)) * [.02, .014, .01]); L = Leaves()
    c = revolve([(.05, .46), (.22, .56), (.29, .78), (.24, 1.0), (.08, 1.12), (0, 1.13)], np.linspace(0, 2 * math.pi, 12, endpoint=False)); m.add(*c, G, np.ones((len(c[0]), 3)) * [.014, .022, .010])
    for i in range(900): z = 1 - 2 * (i + .5) / 900; a = i * 2.39996; rr = math.sqrt(1 - z * z); n = np.array([rr * math.sin(a), z, rr * math.cos(a)]); p = n * [.40, .42, .40] * rng.uniform(.82, 1.05) + [0, .80, 0]; t = np.cross(n, rng.normal(0, 1, 3)); t /= np.linalg.norm(t); b = np.cross(n, t); s = rng.uniform(.045, .075); g = np.array([.052, .088, .034]) * rng.uniform(.6, 1.5); L.tri(p - t * s * .4, p + t * s * .4, p + (n * .6 + b * .8) * s, g * .7, g * .7, g * 1.2); L.tri(p - b * s * .4, p + b * s * .4, p + (n * .7 - t * .7) * s, g * .7, g * .7, g * 1.2)
    L.put(m); return m, dict(angle={'*': 40, G: 50}, ao=(24, .35, True), amin=.12)
def _tree(seed, H_, crown, trunk, r0, detail=1.):
    """bare plane tree as in a reference picture: clear stem, then a fan of long arching branches that all turn upwards, fine straight twigs"""
    m = Mesh(); rng = np.random.default_rng(seed); C = {0: .75, 1: .82, 2: .9, 3: .95, 4: .95}
    def limb(p, d, L, r, lev):
        seg = [6, 5, 3, 2, 1][lev]; k = [9, 5, 3, 3, 3][lev]; P = [p]; q = p.copy(); dd = d / np.linalg.norm(d)
        for i in range(seg): dd = dd + rng.normal(0, [.03, .05, .07, .07, .05][lev], 3) + np.array([0, [.0, .20, .16, .10, .05][lev], 0]); dd /= np.linalg.norm(dd); q = q + dd * L / seg; P.append(q.copy())
        P = np.array(P); sc = np.linspace(1, [.55, .30, .35, .45, .4][lev], seg + 1); V, F, T = sweep(P, circ(r, k), up=(1, .02, .03) if abs(dd[1]) > .5 else (0, 1, 0), scale=sc, caps=False); m.add(V, F, T, 'bark', np.full((len(V), 3), C[lev])); return P, sc
    P, sc = limb(np.zeros(3), np.array([.02, 1, .01]), trunk + (H_ - trunk) * .45, r0, 0); m.add(*lathe([(r0 * 1.5, -.05), (r0 * 1.25, .06), (r0 * 1.06, .22), (r0, .40)], 9), 'bark', (.7, .7, .7)); n1 = int(26 * detail)
    for i in range(n1):
        t = (i + .5) / n1; y = trunk + (P[-1, 1] - trunk) * t ** .85; b = np.array([np.interp(y, P[:, 1], P[:, k]) for k in range(3)]); a = i * 2.39996 + rng.normal(0, .3); sp = math.radians(76 - 48 * t + rng.normal(0, 6)); d = np.array([math.sin(a) * math.sin(sp), math.cos(sp), math.cos(a) * math.sin(sp)]); L1 = min((H_ - y) * (1.02 - .1 * t), crown * 1.55) * rng.uniform(.82, 1.05); P1, s1 = limb(b, d, L1, r0 * (.36 - .12 * t), 1); n2 = int(7 * detail) + 1
        for j in range(n2 + 1):
            if j == n2: ax = P1[-1] - P1[-2]; ax /= np.linalg.norm(ax); L2 = L1 * rng.uniform(.26, .36); P2, s2 = limb(P1[-1] - ax * .02, ax, L2, r0 * (.36 - .12 * t) * .30, 2)      # the branch runs out into a long thin end
            else:
                u = .22 + .74 * (j + .6) / n2; x = u * (len(P1) - 1); k = min(int(x), len(P1) - 2); b2 = P1[k] + (P1[k + 1] - P1[k]) * (x - k); ax = P1[k + 1] - P1[k]; ax /= np.linalg.norm(ax); q = np.cross(ax, rng.normal(0, 1, 3)); q /= np.linalg.norm(q); d2 = ax * .78 + q * .55 + [0, .30, 0]; L2 = L1 * (.40 - .16 * u) * rng.uniform(.8, 1.25); P2, s2 = limb(b2, d2, L2, r0 * .085 * (1.1 - .45 * u), 2)
            for w in range(6):                          # twigs, and twigs on the twigs: together they are the haze around a winter crown
                z = .18 + .155 * w; x = z * (len(P2) - 1); k = min(int(x), len(P2) - 2); b3 = P2[k] + (P2[k + 1] - P2[k]) * (x - k); ax = P2[k + 1] - P2[k]; ax /= np.linalg.norm(ax); q = np.cross(ax, rng.normal(0, 1, 3)); q /= np.linalg.norm(q); L3 = max(L2 * rng.uniform(.34, .62) * (1.1 - .45 * z), .16); P3, s3 = limb(b3, ax * .8 + q * .52 + [0, .25, 0], L3, r0 * .036, 3)
                for v in (.34, .72):
                    x = v * 2; k = min(int(x), 1); b4 = P3[k] + (P3[k + 1] - P3[k]) * (x - k); ax = P3[k + 1] - P3[k]; ax /= np.linalg.norm(ax); q = np.cross(ax, rng.normal(0, 1, 3)); q /= np.linalg.norm(q); limb(b4, ax * .82 + q * .5 + [0, .2, 0], L3 * rng.uniform(.40, .66), r0 * .022, 4)
    return m, dict(angle=70, ao=None)
def tree_bare(): return _tree(5, 7.3, 2.3, 2.3, .155)
def tree_bare_wide(): return _tree(9, 8.6, 3.6, 2.4, .20)

def tub_shrub():
    """big black tub with a reddish winter shrub (left of the tree)"""
    m = Mesh(); rng = np.random.default_rng(51); p = lathe([(.34, 0), (.36, .015), (.42, .50), (.455, .515), (.455, .565), (.425, .572), (.415, .52)], 28); m.add(*p, 'paint', np.ones((len(p[0]), 3)) * [.020, .019, .019]); d = disc(.42, .53, 18); m.add(*d, G, np.ones((19, 3)) * [.035, .022, .015]); L = Leaves()
    for i in range(46):
        a = i * 2.39996; r = .30 * math.sqrt((i + .5) / 46); b = np.array([r * math.sin(a), .53, r * math.cos(a)]); u = np.array([math.sin(a) * r * 1.7, 1, math.cos(a) * r * 1.7]) + rng.normal(0, .12, 3); u /= np.linalg.norm(u); h = rng.uniform(.45, .85); st = tube(np.array([b, b + u * h * .5 + rng.normal(0, .02, 3), b + u * h]), .005, 3, up=(1, 0, .1), scale=np.array([1, .8, .4])); m.add(*st, G, np.ones((len(st[0]), 3)) * [.060, .030, .022])
        for k in range(22):
            t = .30 + .70 * rng.random(); q = b + u * h * t; v = u * .5 + rng.normal(0, .7, 3); v /= np.linalg.norm(v); w = np.cross(v, rng.normal(0, 1, 3)); w /= np.linalg.norm(w); l = rng.uniform(.035, .06); g = np.array([.105, .034, .026] if rng.random() < .75 else [.070, .062, .024]) * rng.uniform(.6, 1.5) * (.5 + .7 * t); L.tri(q - w * l * .3, q + w * l * .3, q + v * l * 1.4, g * .7, g * .7, g * 1.2)
    L.put(m); return m, dict(angle={'*': 40, G: 50}, ao=(24, .35, True), amin=.12)
