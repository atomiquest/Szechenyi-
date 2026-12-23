"""Benches, tables, bins, signs' frames, ladders, floodlights, chairs."""
from kit import *
from metal import rod, bar, lathe_on, bead, G, K, BR
from stone import revolve, ngon, disc
PLANK = np.array([1.15, .82, .70])
def plank(m, c, hs, rng, R=None, ch=.005, col=PLANK, mat='wood_door'): p = box(c, hs, R, ch); m.add(*p, mat, np.ones((len(p[0]), 3)) * np.clip(col * rng.uniform(.72, 1.0), 0, 1))
def scroll_end(m, x, w=.021, t=.0095):
    """cast-iron end of a park bench: sprung legs, arm ending in a big spiral"""
    P = lambda q, ww=w, tt=t, n=6: m.add(*bar([(x, y, z) for z, y in q], ww, tt, (1, 0, 0), n), G)
    P(smoothpath([(-.335, .0), (-.262, .045), (-.205, .150), (-.190, .280), (-.205, .400), (-.232, .520), (-.268, .660), (-.318, .800), (-.345, .845)], 13)); P(smoothpath([(.300, .0), (.240, .040), (.190, .130), (.170, .230), (.182, .330), (.215, .415)], 9))
    P(smoothpath([(-.192, .240), (-.150, .335), (-.060, .392), (.050, .392), (.135, .330), (.172, .235)], 9), w * .8, t * .8, 5)
    s = [(q[2], q[1]) for q in spiral((0, .575, .165), .088, .020, 96, -330, 19, 'zy')]; P(np.concatenate([smoothpath([(-.250, .585), (-.190, .640), (-.090, .672), (.030, .672)], 6), [(.095, .668)], s]))
    P(smoothpath([(.215, .415), (.232, .455), (.225, .500), (.190, .515), (.168, .497)], 6), w * .8, t * .8, 5)
    for z in (-.325, .292): m.add(*box((x, .006, z), (.024, .006, .040), ch=.002), G)
def bench_frame(m, L=1.74, seed=1, inset=.034):
    rng = np.random.default_rng(seed); h = L / 2
    for x in (-h + inset, h - inset): scroll_end(m, x)
    for i, z in enumerate((-.150, -.052, .046, .144)): plank(m, (0, .432 + .004 * i, z), (h, .014, .0455), rng)
    plank(m, (0, .425, .232), (h, .014, .036), rng, rot('x', 16)); B = rot('x', -17.5)
    for y, z in ((.560, -.232), (.675, -.262), (.790, -.298)): plank(m, (0, y, z), (h, .0485, .0125), rng, B)
    m.add(*rod((-h + inset, .205, -.185), (h - inset, .205, -.185), .008, 6), G)
def bench_iron(): m = Mesh(); bench_frame(m); return m, dict(angle=42, ao=(40, .35, True))
def table_frame(m, L=1.50):
    rng = np.random.default_rng(4); h = L / 2
    for i, z in enumerate((-.245, -.123, 0, .123, .245)): plank(m, (0, .705, z), (h, .015, .0575), rng)
    for x in (-h + .20, h - .20):
        P = lambda q, w=.017, t=.0085: m.add(*bar([(x, y, z) for z, y in q], w, t, (1, 0, 0), 6), G)
        for s in (-1, 1):
            P([(s * z, y) for z, y in smoothpath([(.300, 0), (.232, .035), (.165, .120), (.105, .250), (.095, .370), (.150, .480), (.215, .575), (.235, .680)], 13)]); sp = [(s * q[2], q[1]) for q in spiral((0, .555, .128), .012, .066, -260, 60, 13, 'zy')]; P(sp, .013, .006); m.add(*box((x, .006, s * .295), (.024, .006, .035), ch=.002), G)
        m.add(*box((x, .684, 0), (.020, .006, .270), ch=.002), G); m.add(*rod((x, .262, -.105), (x, .262, .105), .010, 6), G)
    m.add(*rod((-h + .20, .262, 0), (h - .20, .262, 0), .0085, 7), G); m.add(*xf(lathe([(.0085, -.030), (.020, -.018), (.024, 0), (.020, .018), (.0085, .030)], 10), rot('z', 90), (0, .262, 0)), G)
def chair_iron(): m = Mesh(); bench_frame(m, .70, 5); return m, dict(angle=42, ao=(40, .35, True))
def table_iron(): m = Mesh(); table_frame(m); return m, dict(angle=42, ao=(40, .35, True))

# ------------------------------------------------------------------ bins and posts
def bin_dome():
    """dark litter bin with a vaulted hood, mouth in front and behind"""
    m = Mesh(); C = np.array([.040, .022, .024]); w, d, h = .300, .215, .60; a = np.radians(np.linspace(0, 180, 13)); top = np.stack([w * np.cos(a), h + .265 * np.sin(a)], 1); rr = np.array([(w - .012, .03), (w, .06)]); out = np.concatenate([[(-w + .012, .02), (w - .012, .02), (w, .05)], top, [(-w, .05)]])
    p = poly(out, -d + .012, d - .012); m.add(*p, 'paint', C * np.ones((len(p[0]), 3)))
    for s in (1, -1):
        q = poly(np.array([(x * .955, .045 + (y - .045) * .985) for x, y in out]), 0, .013); q = q if s > 0 else xf(q, rot('y', 180)); q = (q[0] + [0, 0, s * (d - .012)], q[1], q[2]); m.add(*q, 'paint', C * 1.15 * np.ones((len(q[0]), 3)))
        a2 = np.radians(np.linspace(12, 168, 9)); o = np.concatenate([np.stack([.205 * np.cos(a2), h + .012 + .165 * np.sin(a2)], 1)]); q = poly(o, 0, .004); q = q if s > 0 else xf(q, rot('y', 180)); q = (q[0] + [0, 0, s * (d + .001)], q[1], q[2]); m.add(*q, 'paint', np.full((len(q[0]), 3), .004))
        m.add(*box((0, h - .012, s * (d + .004)), (.225, .010, .010), ch=.004), 'paint', C * 1.6 * np.ones((52, 3))[:len(box((0, 0, 0), (.225, .010, .010), ch=.004)[0])]); m.add(*box((0, .33, s * (d + .002)), (.004, .24, .003), ch=.001), 'paint', C * .5 * np.ones((len(box((0, 0, 0), (.004, .24, .003), ch=.001)[0]), 3)))
    return m, dict(angle=32, ao=(40, .35, True))
def bin_ribbed():
    """slim ribbed bin beside the racks"""
    m = Mesh(); w, d, h = .205, .175, .80; m.add(*box((0, h / 2 + .01, 0), (w - .012, h / 2 - .01, d - .012), ch=.006), K)
    for i in range(9):
        for s in (1, -1): m.add(*cube((-w + .022 + i * .0452, h / 2 - .03, s * (d - .008)), (.0135, h / 2 - .07, .008)), K)
    for i in range(7):
        for s in (1, -1): m.add(*cube((s * (w - .008), h / 2 - .03, -d + .024 + i * .0505), (.008, h / 2 - .07, .0135)), K)
    for y in (.035, h - .075): m.add(*box((0, y, 0), (w, .028, d), ch=.006), K)
    m.add(*square([(w - .002, h - .035), (w + .008, h - .028), (w + .008, h + .004), (w - .010, h + .018), (.11, h + .024)], .02, asp=d / w), K); m.add(*box((0, h + .022, 0), (.115, .003, .075), ch=.002), 'paint', np.full((len(box((0, 0, 0), (.115, .003, .075), ch=.002)[0]), 3), .006)); return m, dict(angle=35, ao=(32, .25, True))
def ash_post():
    m = Mesh(); m.add(*lathe([(.115, 0), (.115, .012), (.105, .016), (.105, .845), (.108, .850), (.108, .905), (.103, .915), (.070, .915), (.066, .900), (.0, .895)], 24), 'steel')
    for s in (1, -1): p = box((0, .800, s * .1035), (.045, .013, .003), ch=.002); m.add(*p, 'paint', np.full((len(p[0]), 3), .008))
    return m, dict(angle=35, ao=(32, .3, True))
def stanchion():
    m = Mesh(); m.add(*lathe([(.165, 0), (.165, .008), (.150, .018), (.045, .030), (.034, .040), (.0325, .055), (.0325, .930), (.040, .936), (.040, .985), (.032, .992), (0, .994)], 18), K); return m, dict(angle=35, ao=(32, .3, True))

# ------------------------------------------------------------------ roof hardware (Czigler side)
def _hooks(m, y0, w=.21, top=.62, back=.30, r=.017):
    for x in (-w, w): m.add(*tube(np.concatenate([[(x, y0, 0), (x, y0 + top - back / 2, 0)], [(x, y, z) for x_, y, z in arc((0, y0 + top - back / 2, -back / 2), back / 2, 0, 180, 13, 'zy')][1:], [(x, y0 + .10, -back)]]), r, 7, up=(1, 0, 0)), K)
def roof_ladder():
    """3.3 m of ladder with walking-stick ends over the roof edge; stands 14 cm in front of the wall (z=0 is the wall)"""
    m = Mesh(); H = 3.3; w = .21; m2 = Mesh()
    for x in (-w, w): m.add(*tube(np.concatenate([[(x, 0, .14), (x, 1.5, .14), (x, H, .14)], [(x, y, z) for x_, y, z in arc((0, H + .30, -.02), .16, 0, 180, 13, 'zy')], [(x, H + .02, -.18)]]), .017, 7, up=(1, 0, 0)), K)
    for i in range(11): m.add(*rod((-w, .22 + i * .30, .14), (w, .22 + i * .30, .14), .011, 6), K)
    for y in (.35, 1.70, 3.05):
        for x in (-w, w): m.add(*rod((x, y, .0), (x, y, .14), .010, 5, (0, 1, 0)), K)
    return m, dict(angle=45, ao=(24, .2, False))
def roof_hooks(): m = Mesh(); _hooks(m, 0, .21, .95, .32); return m, dict(angle=45, ao=(24, .2, False))
def _flood(m, x, lens, tilt=14):
    R = rot('x', tilt); at = lambda p: xf(p, R, (x, .36, 0)); W, Hh = .205, .235; body = 'flood_body'; grey = 'roof_zinc'
    m.add(*at(box((0, 0, -.045), (W, Hh, .045), ch=.010)), grey); m.add(*at(box((0, -Hh + .075, -.115), (W * .82, .070, .035), ch=.010)), body)
    for i in range(7): m.add(*at(cube((-.150 + i * .05, .045, -.105), (.004, .150, .020))), body)
    for c, h in (((0, Hh - .012, .004), (W, .012, .012)), ((0, -Hh + .135, .004), (W, .010, .012)), ((-W + .012, .06, .004), (.012, Hh - .065, .012)), ((W - .012, .06, .004), (.012, Hh - .065, .012))): m.add(*at(box(c, h, ch=.003)), grey)
    y0, y1 = -Hh + .144, Hh - .022; V = np.array([(-W + .022, y0, .003), (W - .022, y0, .003), (W - .022, y1, .003), (-W + .022, y1, .003)]); f = np.array([[0, 1, 2], [0, 2, 3]]); m.add(*at((V, f, V[f][:, :, :2])), lens)
    q = np.array([(-W - .018, .36, -.04), (-W - .018, .12, -.04), (-W + .01, .062, -.04), (W - .01, .062, -.04), (W + .018, .12, -.04), (W + .018, .36, -.04)]) + [x, 0, 0]; m.add(*sweep(q, flat(.004, .018), up=(0, 0, 1)), body)
def _floods(lens):
    m = Mesh(); 
    for x in (-.42, .42): _flood(m, x, lens); m.add(*rod((x, 0, -.04), (x, .07, -.04), .016, 7), K)
    m.add(*box((0, .022, -.04), (.66, .018, .022), ch=.004), 'roof_zinc'); m.add(*tube(smoothpath([(.62, .25, -.10), (.72, .12, -.12), (.80, .03, -.10), (.98, .012, -.06), (1.10, .010, -.08)], 9), .008, 5), K); m.add(*tube(smoothpath([(-.22, .25, -.12), (-.10, .10, -.14), (.10, .05, -.12), (.22, .20, -.12)], 8), .007, 5), K)
    m.add(*box((.0, .10, -.11), (.055, .075, .030), ch=.005), 'roof_zinc'); return m, dict(angle=35, ao=(32, .3, True), ao_mats=['roof_zinc', 'flood_body', 'iron_black'])
def flood_pair(): return _floods('flood_lens')
def flood_pair_off(): return _floods('glass_off')
def vent_elbow():
    m = Mesh(); q = np.concatenate([[(0, 0, 0), (0, .22, 0)], [(0, .22 + .24 * math.sin(a), .24 - .24 * math.cos(a)) for a in np.radians(np.linspace(0, 100, 8))][1:], [(0, .405, .40)]]); m.add(*tube(q, .125, 18, up=(1, 0, 0)), 'steel')
    for i in (0, 1): m.add(*lathe([(.126, .02 + i * .18), (.132, .025 + i * .18), (.132, .045 + i * .18), (.126, .05 + i * .18)], 18), 'steel')
    m.add(*lathe_on([(.126, -.02), (.134, -.015), (.134, .012), (.118, .014), (.112, -.03), (0, -.05)], 18, q[-1] - q[-2], q[-1]), 'steel'); return m, dict(angle=40, ao=(32, .3, True))
def sat_dish():
    m = Mesh(); m.add(*rod((0, 0, 0), (0, 2.35, 0), .021, 8), 'roof_zinc'); a = align([0, 1, 0], [.25, .62, .75]); p = lathe([(0, 0), (.12, .012), (.24, .048), (.34, .100), (.40, .142), (.404, .146), (.400, .150), (.336, .108), (.236, .056), (.118, .020), (0, .008)], 22); p = (p[0], p[1], p[2]); m.add(*xf(p, a, (.02, 1.42, .06)), 'paint', np.full((len(p[0]), 3), .46))
    c = np.array([.02, 1.42, .06]); f = c + a @ np.array([0, .50, .0]); m.add(*tube([c + a @ np.array([0, .10, -.36]), c + a @ np.array([0, .34, -.24]), f], .011, 6), 'roof_zinc'); m.add(*lathe_on([(0, -.07), (.030, -.065), (.034, 0), (.022, .03), (0, .034)], 10, -(a @ np.array([0, 1., 0])), f), 'paint', np.full((50, 3), .40)[:len(lathe_on([(0, -.07), (.030, -.065), (.034, 0), (.022, .03), (0, .034)], 10, (0, 1, 0), f)[0])])
    m.add(*rod((0, 2.35, 0), (0, 2.95, 0), .008, 6), 'roof_zinc'); return m, dict(angle=40, ao=(24, .3, True))
def lightning_rod(): m = Mesh(); m.add(*rod((0, 0, 0), (0, 1.2, 0), .014, 7), 'roof_zinc'); m.add(*rod((0, 1.2, 0), (0, 2.6, 0), .008, 6), 'roof_zinc'); m.add(*lathe([(.05, 0), (.05, .02), (.016, .035)], 10), 'roof_zinc'); return m, dict(angle=45, ao=(24, .2, True))
def wall_speakers():
    """two small loudspeakers and their cable under the cornice (left of the window). Origin on the wall, middle"""
    m = Mesh(); D = np.array([.035, .034, .034])
    for x, w, h, y in ((-.24, .105, .135, 0), (.22, .070, .100, .03)):
        p = xf(box((0, 0, 0), (w, h, .085), ch=.018), rot('x', 14) @ rot('y', -18 if x < 0 else 16), (x, y, .150)); m.add(*p, 'paint', D * np.ones((len(p[0]), 3)) * 1.5); q = xf(box((0, 0, .086), (w * .82, h * .84, .004), ch=.003), rot('x', 14) @ rot('y', -18 if x < 0 else 16), (x, y, .150)); m.add(*q, 'paint', D * np.ones((len(q[0]), 3)) * .5); m.add(*rod((x, y, 0), (x, y, .09), .018, 7, (0, 1, 0)), K)
    m.add(*tube(smoothpath([(-.24, -.10, .05), (-.14, -.26, .02), (.0, -.30, .012), (.10, -.22, .012), (.16, -.06, .03), (.22, -.02, .06)], 14), .0055, 5), K); m.add(*tube(smoothpath([(.22, -.05, .05), (.30, -.20, .015), (.42, -.16, .010), (.55, -.02, .010), (1.2, .02, .010)], 12), .0055, 5), K); return m, dict(angle=40, ao=(32, .25, False))
def cable_run():
    """3 m of cable clipped along a wall; origin on the wall at its left end, runs along +x"""
    m = Mesh(); x = np.linspace(0, 3, 13); q = np.stack([x, -.018 * np.abs(np.sin(x * math.pi / 1.0)), np.full(13, .012)], 1); m.add(*tube(q, .006, 5, up=(0, 1, 0)), K); q2 = q + [0, -.022 - 0, 0]; q2[:, 1] -= .010 * np.sin(x * 2.1) ** 2; m.add(*tube(q2, .004, 4, up=(0, 1, 0)), K)
    for i in range(4): m.add(*cube((i * 1.0, -.010, .010), (.008, .022, .010)), K)
    m.add(*box((1.5, -.085, .025), (.055, .055, .025), ch=.006), 'roof_zinc'); return m, dict(angle=50, ao=None)

def tree_guard():
    """green iron cage round a tree: four posts of two bars, each ending in a curl, two hoops (A1, A5; h 1.95 m)"""
    m = Mesh(); R = .38
    for i in range(4):
        a = math.radians(45 + 90 * i); o = np.array([math.sin(a), 0, math.cos(a)]); t = np.array([o[2], 0, -o[0]])
        for k in (-.034, .034): q = [o * R + t * k + [0, y, 0] for y in (0, .6, 1.2, 1.76)] + [o * (R + .058 - .058 * math.cos(b)) + t * k + [0, 1.79 + .070 * math.sin(b), 0] for b in np.radians(np.linspace(20, 250, 9))]; m.add(*sweep(np.array(q), flat(.017, .010), up=tuple(t)), G)
        q = [o * (R + .010) + [0, y, 0] for y in (1.30, 1.42)] + [o * (R + .056 - .046 * math.cos(b)) + [0, 1.440 + .055 * math.sin(b), 0] for b in np.radians(np.linspace(10, 240, 7))]; m.add(*sweep(np.array(q), flat(.016, .007), up=tuple(t)), G)
        for y in (.03, .62, 1.40, 1.70): m.add(*xf(box((0, y, R), (.056, .020, .014), ch=.003), rot('y', 45 + 90 * i)), G)
    for y in (.62, 1.40): th = np.linspace(0, 2 * math.pi, 29); m.add(*sweep(np.stack([(R + .014) * np.sin(th), np.full(29, y), (R + .014) * np.cos(th)], 1), flat(.020, .006), up=(0, 1, 0)), G)
    return m, dict(angle=45, ao=(24, .2, True))
def _lounger(ang):
    """summer lounger: dark green moulded frame with arched arms, pale textile (A1, A5; the scan shows them on the leisure deck). Feet towards +z"""
    m = Mesh(); C = np.array([.030, .052, .040]); T = np.array([.50, .475, .43]); P = lambda p, k=1.: m.add(*p, 'paint', np.ones((len(p[0]), 3)) * C * k); S = lambda z, y, x: np.stack([np.full(len(z), x), y, z], 1)
    seat = smoothpath([(0, .285, .97), (0, .335, .84), (0, .355, .50), (0, .345, .10), (0, .335, -.16)], 9); c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); back = np.array([(0, .335 + s * l, -.16 - c * l) for l in np.linspace(0, .82, 7)]); back[:, 1] += .012 * np.sin(np.linspace(0, 1, 7) * math.pi)
    for x in (-.305, .305):
        P(sweep(seat + [x, 0, 0], oval(.020, .026) if False else flat(.024, .018), up=(1, 0, 0))); P(sweep(back + [x * .97, 0, 0], flat(.022, .017), up=(1, 0, 0)))
        a = smoothpath([(0, .0, .60), (0, .13, .585), (0, .33, .50), (0, .50, .33), (0, .575, .08), (0, .555, -.18), (0, .42, -.40), (0, .21, -.54), (0, .0, -.60)], 21); w = .024 + .008 * np.sin(np.linspace(0, 1, len(a)) * math.pi); P(sweep(a + [x * 1.15, 0, 0], flat(.024, .017), up=(1, 0, 0), scale=np.stack([w / .024, np.ones(len(a))], 1)), 1.1)
        for z in (.60, -.60): P(box((x * 1.15, .010, z), (.030, .010, .034), ch=.004))
    for q, r in (((.285, .97), .021), ((.335, -.16), .016), ((.17, .56), .017), ((.17, -.555), .017), ((back[-1, 1], back[-1, 2]), .021)): P(rod((-.33, q[0], q[1]), (.33, q[0], q[1]), r, 7))
    for path in (seat, back):
        n = len(path); X = np.linspace(-.292, .292, 5); sag = np.array([0, .7, 1, .7, 0]) * .016; V = np.array([[(x, q[1] + .012 - g, q[2]) for x, g in zip(X, sag)] for q in path]).reshape(-1, 3); f = np.array([[(i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1), (i * 5 + j, (i + 1) * 5 + j + 1, (i + 1) * 5 + j)] for i in range(n - 1) for j in range(4)]).reshape(-1, 3); g = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]); f = f if g[1] > 0 else f[:, ::-1]; m.add(V, f, V[f][:, :, [0, 2]], 'cloth_terry', np.ones((len(V), 3)) * T)
    return m, dict(angle={'*': 40, 'cloth_terry': 60}, ao=(40, .4, True))
def lounger(): return _lounger(3)
def lounger_up(): return _lounger(38)
def guard_podium():
    """place of the pool attendants: low wooden podium, two ochre armchairs, a round yellow table (survey)"""
    m = Mesh(); rng = np.random.default_rng(8); O = np.array([.60, .34, .095]); Y = np.array([.74, .50, .055]); P = lambda p, c: m.add(*p, 'paint', np.ones((len(p[0]), 3)) * c)
    for i in range(10): plank(m, (0, .385, -.63 + i * .14), (1.10, .015, .066), rng, col=np.array([.95, .74, .60]))
    for z in (-.69, .69): plank(m, (0, .285, z), (1.10, .080, .012), rng, col=np.array([.85, .64, .52])); plank(m, (0, .110, z), (1.10, .080, .012), rng, col=np.array([.85, .64, .52]))
    for x in (-1.09, 1.09): plank(m, (x, .285, 0), (.012, .080, .69), rng, col=np.array([.85, .64, .52])); plank(m, (x, .110, 0), (.012, .080, .69), rng, col=np.array([.85, .64, .52]))
    plank(m, (0, .20, .86), (.45, .015, .15), rng); plank(m, (0, .10, .99), (.45, .10, .012), rng, col=PLANK * .8)
    for x, a in ((-.62, 14), (.62, -14)):
        R = rot('y', a); at = lambda p: xf(p, R, (x, .40, -.08))
        for sx in (-.27, .27):
            for z0, z1, y1 in ((.24, .21, .64), (-.25, -.20, .62)): P(at(rod((sx, 0, z0), (sx * .96, y1, z1), .017, 7)), O)
            P(at(box((sx * .98, .655, .0), (.030, .013, .245), ch=.006)), O)
        P(at(box((0, .400, .02), (.245, .016, .235), rot('x', 4), ch=.008)), O * 1.05)
        for i in range(5): P(at(box((-.19 + i * .095, .665, -.262), (.036, .255, .009), rot('x', -14), ch=.004)), O)
        P(at(box((0, .925, -.325), (.245, .034, .012), rot('x', -14), ch=.006)), O)
    P(xf(lathe([(0, .655), (.29, .655), (.305, .648), (.305, .632), (.285, .625), (.045, .620), (.036, .60), (.030, .08), (.10, .055), (.20, .012), (.205, 0)][::-1], 24), None, (0, .40, .12)), Y); return m, dict(angle=38, ao=(40, .5, True))
def pool_lift():
    """blue steel lift for guests who cannot take the stairs, 1.8 m; the arm reaches over the water (+z)"""
    m = Mesh(); B = np.array([.018, .085, .30]); P = lambda p, c=B: m.add(*p, 'paint', np.ones((len(p[0]), 3)) * c); W = np.array([.74, .75, .75])
    P(box((0, .010, 0), (.20, .010, .20), ch=.004)); P(rod((0, .02, 0), (0, 1.80, 0), .045, 14)); P(lathe([(.075, .02), (.060, .05), (.050, .10)], 16)); P(tube(smoothpath([(0, 1.45, .03), (0, 1.62, .25), (0, 1.68, .60), (0, 1.60, .92), (0, 1.35, 1.02)], 13), .028, 9, up=(1, 0, 0))); P(rod((0, .75, .05), (0, 1.52, .42), .022, 9), np.array([.55, .56, .57])); P(rod((0, 1.36, 1.02), (0, .62, 1.05), .020, 8), np.array([.55, .56, .57]))
    P(box((0, .55, 1.10), (.22, .022, .21), ch=.012), W); P(box((0, .83, .905), (.21, .24, .018), rot('x', -8), ch=.012), W); [P(tube(np.array([(x, .60, .92), (x, .75, .95), (x, .77, 1.22)]), .012, 6, up=(1, 0, 0)), W) for x in (-.23, .23)]; P(box((0, .24, 1.34), (.18, .012, .10), ch=.006), W); [P(rod((x, .53, 1.28), (x, .25, 1.34), .010, 6), W) for x in (-.12, .12)]; P(box((0, 1.05, -.085), (.085, .15, .045), ch=.012), np.array([.60, .61, .60])); return m, dict(angle=40, ao=(32, .4, True))
