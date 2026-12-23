"""Racks with awnings and laundry, benches with towels, heaps, stacked loungers under a tarp."""
from cloth import *
from metal import rod, G, K
from yardiron import bench_frame, table_frame, PLANK
WH = np.array([.80, .80, .795]); CREAM = np.array([.70, .66, .58]); NAVY = np.array([.020, .030, .095]); INDIGO = np.array([.060, .055, .26]); CORAL = np.array([.78, .115, .105]); ORANGE = np.array([.72, .27, .065]); OCHRE = np.array([.56, .25, .085]); TEAL = np.array([.015, .30, .36]); MAG = np.array([.52, .018, .16]); PINK = np.array([.80, .05, .22]); TAUPE = np.array([.40, .30, .25]); ROSE = np.array([.55, .37, .33]); GREY = np.array([.30, .35, .40]); LILAC = np.array([.54, .47, .58]); BLACK = np.array([.022, .022, .026]); SLATE = np.array([.075, .12, .175]); GREEN = np.array([.02, .17, .13]); YEL = np.array([.72, .66, .20])
def stripes(period, col2, share=.4, axis=1):
    def f(U, c): k = (np.mod(U[:, axis] / period, 1) < share)[:, None]; return np.where(k, np.asarray(col2), c)
    return f
W = 'iron_white'
def rack_frame(m, L=2.42):
    """steel rack: two rails, end posts on feet, vaulted awning of two milky sheets"""
    h = L / 2 - .06
    for x in (-h, h):
        m.add(*rod((x, .02, 0), (x, 2.29, 0), .020, 8), W); m.add(*rod((x, .025, -.42), (x, .025, .42), .018, 7, (1, 0, 0)), W)
        for s in (-1, 1): m.add(*rod((x, 1.92, 0), (x, 2.215, s * .40), .012, 6), W); m.add(*rod((x, .30, 0), (x, .03, s * .30), .010, 5), W)
    for y, r in ((1.70, .0135), (.98, .0125), (.10, .0135)): m.add(*rod((-h, y, 0), (h, y, 0), r, 7), W)
    a = np.radians(np.linspace(50, 130, 10)); R = .86; yc = 2.335 - R; arcp = np.stack([R * np.cos(a), yc + R * np.sin(a)], 1); inner = np.stack([(R - .007) * np.cos(a), yc + (R - .007) * np.sin(a)], 1)
    for i in (0, 1):
        x0 = -L / 2 + i * (L / 2) + .006; p = poly(np.concatenate([arcp, inner[::-1]]), x0, x0 + L / 2 - .012); p = (p[0][:, [2, 1, 0]] * [1, 1, -1], p[1], p[2]); m.add(*p, 'paint', np.full((len(p[0]), 3), 1.) * [.74, .765, .77])
    for x in (-L / 2, 0, L / 2): q = np.stack([np.full(10, x), arcp[:, 1] - .010, -arcp[:, 0]], 1); m.add(*sweep(q, flat(.013, .009), up=(1, 0, 0)), W)
    for s in (-1, 1): m.add(*box((0, arcp[0, 1] - .012, s * arcp[0, 0]), (L / 2 + .012, .020, .010), ch=.004), 'paint', np.full((len(box((0, 0, 0), (1, .02, .01), ch=.004)[0]), 3), .80))
RACK = dict(angle={'*': 40, 'cloth_terry': 60}, ao=(40, .45, True), amin=.16)
KX = .895
def _rack(items, L=2.42):
    m = Mesh(); rack_frame(m, L)
    for k, a in items: k(m, a)
    return m, dict(RACK, normals={'cloth_terry': keepnormals(m)})
UP, LOW = 1.70, .98
def over(x, col, seed, W_=.72, L_=1.40, front=.55, sq=.62, y=UP, tris=780, st=None, wv=2.2, sk=0., yaw=0): return (lambda m, a: emit(m, towel_over(y, W_, L_, front, squeeze=sq, seed=seed, waves=wv, skew=sk), tris, col, (x * KX, 0, 0), stripes=st)), 0
def hook(x, col, seed, W_=.75, L_=1.35, at=.5, y=UP + .015, tris=720, z=.020, st=None, yaw=0): return (lambda m, a: emit(m, towel_hook(y, W_, L_, at, seed=seed, bar=1), tris, col, (x * KX, 0, z), yaw, stripes=st)), 0
def robe(x, col, seed, L_=1.15, wide=1., y=UP + .02, tris=1350, z=.022, turn=0., yaw=0.): return (lambda m, a: emit(m, robe_hook(y, L_, wide, seed=seed, bar=1, turn=turn), tris, col, (x * KX, 0, z), yaw)), 0
def towel_rack_a():
    return _rack([over(-1.08, CORAL, 11, .55, 1.25, .60, .55), hook(-.84, SLATE, 12, .60, 1.10), over(-.42, WH, 13, .95, 1.20, .52, .80, wv=2.6), hook(.02, INDIGO, 14, .62, 1.15), robe(.42, WH, 15, 1.15), over(.46, TEAL * 1.1 + .08, 16, .34, .80, .50, .70, tris=260), robe(.90, WH * .97, 17, 1.05, .95, turn=25),
        over(-.98, TAUPE, 18, .50, 1.05, .55, .60, LOW, 360), hook(-.60, NAVY, 19, .60, .92, .12, LOW + .01, 360), over(-.20, LILAC, 20, .60, 1.05, .52, .55, LOW, 380), over(.10, OCHRE, 21, .45, 1.00, .56, .55, LOW, 360), over(1.12, WH, 23, .40, .80, .55, .70, UP, 260)])
def towel_rack_b():
    return _rack([robe(-1.06, WH, 31, 1.18), hook(-.76, WH * .98, 32, .80, 1.30, .45), hook(-.52, MAG, 33, .85, 1.52, .5), hook(-.24, GREY, 34, .85, 1.15, .40), hook(.02, ORANGE, 35, .70, 1.05, .52), robe(.36, WH, 36, 1.22, 1.05, turn=-20), hook(.62, BLACK, 37, .60, .75, .5, tris=300), over(.86, GREEN, 38, .42, 1.00, .52, .60, tris=320), robe(1.12, WH * .96, 39, 1.12, turn=15), over(-.30, ROSE, 40, .50, 1.00, .55, .60, LOW, 340), over(.55, CREAM, 41, .50, 1.05, .52, .62, LOW, 340)])
def towel_rack_c():
    return _rack([hook(-1.12, TAUPE * .8, 51, .60, 1.30, .3), over(-.72, TEAL, 52, 1.00, 1.30, .56, .72, tris=620, wv=1.8), hook(-.22, BLACK, 53, .55, .80, tris=300), robe(.02, WH, 54, 1.10), hook(.28, ROSE, 55, .70, 1.35, .5), hook(.46, ROSE * .92, 56, .70, 1.38, .45), hook(.64, ROSE * 1.05, 57, .68, 1.32, .55), hook(.84, WH, 58, .60, .85, .3, tris=300), hook(1.02, NAVY * .8, 59, .80, 1.55, .5, st=stripes(.22, SLATE * 1.6, .35, 0)), hook(1.18, SLATE, 60, .62, 1.25, .5), over(-.55, SLATE * .7, 61, .60, 1.05, .55, .62, LOW, 340), over(.98, PINK, 62, .36, .90, .52, .6, LOW, 300, st=stripes(.09, WH, .5, 0))])

# ------------------------------------------------------------------ benches
def seat_boxes(h, inset=.034):
    """collision shapes of a bench or chair of half length h"""
    e = h - inset; return (boxc((0, .672, -.262), (h, .168, .014), rot('x', -17.5), .010), boxc((0, .428, .036), (h, .017, .238), None, .010)), tuple((s * e, .672, -.09, s * e, .668, .11, .020) for s in (-1, 1)) + tuple((s * e, .585, -.25, s * e, .672, -.09, .020) for s in (-1, 1)) + tuple((s * e, .66, .13, s * e, .52, .23, .034) for s in (-1, 1))
B_BENCH = seat_boxes(.87); B_CHAIR = seat_boxes(.35)
def on_back(m, x, col, seed, W_=.55, L_=1.30, fr=.60, sq=.82, tris=900, st=None, yaw=0., on=B_BENCH): z = (fr - .5) * L_ - .305; emit(m, over_boxes(W_, L_, (x, .872, z), list(on[0]), on[1], sq, seed=seed, yaw=yaw), tris, col, stripes=st)
def heap(m, at, col, seed, W_=.75, L_=.95, tris=1300, boxes=B_BENCH[0][1:], caps=B_BENCH[1], c=.62, y=.60, yaw=25.): emit(m, over_boxes(W_, L_, (at[0], y, at[1]), list(boxes), caps, .8, seed=seed, crumple=c, yaw=yaw, nx=36, ny=46), tris, col)
def on_arm(m, s, col, seed, h=.87, on=B_BENCH, W_=.42, L_=1.05): emit(m, over_boxes(W_, L_, (s * (h - .02), .74, .01), list(on[0]), on[1], .85, seed=seed, yaw=90, nx=24, ny=54), 640, col)
def _bench(fn, seed): m = Mesh(); bench_frame(m, seed=seed); fn(m); return m, dict(angle={'*': 42, 'cloth_terry': 60}, ao=(40, .35, True), amin=.14, normals={'cloth_terry': keepnormals(m)})
def _chair(fn, seed): m = Mesh(); bench_frame(m, .70, seed); fn(m); return m, dict(angle={'*': 42, 'cloth_terry': 60}, ao=(40, .35, True), amin=.14, normals={'cloth_terry': keepnormals(m)})
def cb(m, x, col, seed, W_, L_, fr=.60, sq=.86, **k): on_back(m, x, col, seed, W_, L_, fr, sq, k.pop('tris', 800), on=B_CHAIR, **k)
def chair_towels_a():
    """orange towel, patterned white one, a white towel over the arm"""
    blot = lambda U, c: np.where((np.abs(U[:, 0] + .05) < .05)[:, None] & ((U[:, 1] > .05) & (U[:, 1] < .30))[:, None], [.62, .10, .14], np.where((np.abs(U[:, 0] - .02) < .022)[:, None] & (U[:, 1] > .02)[:, None], [.05, .05, .06], c))
    def f(m): cb(m, -.155, ORANGE * 1.1, 121, .32, 1.00, .56); cb(m, .155, WH, 122, .36, 1.05, .60, yaw=-7, st=blot); on_arm(m, -1, WH * .98, 123, .35, B_CHAIR, .40, .95)
    return _chair(f, 6)
def chair_towels_b():
    """one large grey-blue towel over the whole chair"""
    def f(m): cb(m, .01, SLATE * 1.35, 131, .66, 1.25, .62, .90, tris=1200)
    return _chair(f, 7)
def chair_towels_c():
    """two white towels, a dark jacket behind them"""
    def f(m): cb(m, .0, BLACK * 1.3, 141, .54, .62, .42, .80, tris=600); cb(m, -.165, WH, 142, .28, 1.05, .60, .88); cb(m, .150, WH * .97, 143, .30, 1.10, .62, .88, yaw=3)
    return _chair(f, 8)
def chair_towels_d():
    """bright pink and violet things on the seat, a grey jacket over the back"""
    def f(m): cb(m, .06, SLATE * .55, 151, .46, .80, .52, .74, tris=700); heap(m, (-.12, .06), PINK, 152, .55, .75, 1000, B_CHAIR[0], B_CHAIR[1], .55, .70); heap(m, (.14, .03), np.array([.17, .05, .40]), 153, .40, .55, 800, B_CHAIR[0], B_CHAIR[1], .60, .72, 60)
    return _chair(f, 9)
def bench_towels_a():
    def f(m): on_back(m, -.42, WH, 71, .60, 1.40, .62); on_back(m, -.05, ROSE * 1.15, 72, .30, 1.45, .64, .7, 600, yaw=8); on_back(m, .28, WH * .98, 73, .56, 1.35, .60); on_back(m, .64, GREY * 1.1, 74, .38, 1.05, .55, .8, 700); heap(m, (-.60, .02), WH, 75, .5, .7, 900)
    return _bench(f, 2)
def bench_towels_d():
    """one white towel over the back and the seat, a white heap at the other end"""
    def f(m): on_back(m, -.52, WH, 161, .42, 1.30, .62, .84, 900); heap(m, (.46, .07), WH * .98, 162, .50, .70, 1000)
    return _bench(f, 5)
def bench_towels_b():
    def f(m): on_back(m, -.28, ORANGE, 81, .46, 1.05, .60, .84); on_back(m, .30, WH, 82, .62, 1.10, .58, .72, yaw=-9); on_arm(m, -1, WH * .98, 83)
    return _bench(f, 3)
def bench_towels_c():
    def f(m): on_back(m, -.05, SLATE * 1.25, 91, 1.10, 1.55, .66, .86, 1500, yaw=3); heap(m, (.56, .06), PINK, 92, .55, .75, 1000); heap(m, (-.62, .03), WH, 93, .5, .6, 900)
    return _bench(f, 4)
TOP = boxc((0, .703, 0), (.75, .017, .303), None, .008)
def bottle(m, at, h=.24, r=.034, col=(.05, .10, .05)): p = lathe([(0, 0), (r, .003), (r, h * .58), (r * .82, h * .68), (r * .38, h * .80), (r * .36, h * .97), (r * .42, h * .97), (r * .42, h), (0, h)], 12); m.add(*xf(p, t=at), 'paint', np.ones((len(p[0]), 3)) * col)
def table_towels():
    m = Mesh(); table_frame(m)
    for at, c, s in (((-.28, .02), TEAL * 1.2 + .03, 101), ((.12, .0), WH, 102), ((.44, .05), WH * .97, 103)): heap(m, at, c, s, .62, .82, 1400, (TOP,), (), .60, .88, 30 * s)
    bottle(m, (-.60, .720, .06)); bottle(m, (-.66, .720, -.08), .20, .032, (.30, .02, .02)); return m, dict(angle={'*': 42, 'cloth_terry': 60}, ao=(40, .35, True), amin=.14, normals={'cloth_terry': keepnormals(m)})
def lounger_stack():
    """two piles of summer loungers put together for the winter, dark tarpaulin over them, barrier tape. 4.1 m along x, back against a wall at z=-.45"""
    m = Mesh(); rng = np.random.default_rng(6); F_ = np.array([.36, .345, .315]); q = np.array([(-.95, .00), (-.88, .085), (-.74, .185), (-.50, .262), (-.20, .285), (.15, .255), (.50, .185), (.95, .085)])
    for x0 in (-1.03, 1.03):
        for i in range(11):
            y = .10 + i * .085; j = rng.normal(0, .010); pth = smoothpath([(x0 + a + j, y + b, 0) for a, b in q], 15); k = len(pth); cz = rng.normal(0, .012)
            for z in (.40, -.36): m.add(*sweep(pth + [0, 0, z + cz], flat(.012, .020), up=(0, 0, 1)), 'iron_white', np.tile(F_ * rng.uniform(.75, 1.05) / .72, (k * 4, 1)))
            V = np.concatenate([pth + [0, .010, .39 + cz], pth + [0, .010, -.35 + cz]]); f = np.array([[(a, a + 1, a + 1 + k), (a, a + 1 + k, a + k)] for a in range(k - 1)]).reshape(-1, 3); n = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]); f = f if n[1] > 0 else f[:, ::-1]; m.add(V, f, V[f][:, :, [0, 2]], 'cloth_terry', np.tile([.13, .125, .115], (len(V), 1)))
            for p in (pth[0], pth[-1]): m.add(*rod((p[0], p[1], .40 + cz), (p[0], p[1], -.36 + cz), .013, 5), 'iron_white', np.tile(F_ * .9 / .72, (10, 1)))
        for x in (x0 - .955, x0 + .955):
            for z in (.41, -.37): m.add(*rod((x, 0, z), (x + .015, 1.06, z), .015, 6), 'iron_white', np.tile(F_ * .85 / .72, (12, 1)))
    tape = np.array([.75, .75, .75])
    for a, b in (((-2.00, .95), (-.08, .92)), ((-.08, .92), (-1.98, .26)), ((-1.98, .26), (-.08, .30)), ((.08, .90), (2.0, .95)), ((2.0, .95), (.08, .25)), ((.08, .25), (2.0, .29)), ((-.08, .92), (.08, .30))):
        n = max(3, int(np.hypot(b[0] - a[0], b[1] - a[1]) / .105)); t = np.linspace(0, 1, n + 1); p = np.stack([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t - .045 * np.sin(t * math.pi), .440 + .012 * np.sin(t * 9)], 1); w = .032
        for i in range(n): V = np.array([p[i] - [0, w, 0], p[i + 1] - [0, w, 0], p[i + 1] + [0, w, 0], p[i] + [0, w, 0]]); f = np.array([[0, 1, 2], [0, 2, 3]]); f = f if np.cross(V[1] - V[0], V[2] - V[0])[2] > 0 else f[:, ::-1]; m.add(V, f, V[f][:, :, :2], 'cloth_terry', np.tile([.55, .015, .02] if i % 2 else tape, (4, 1)))
    bx = [boxc((-1.03, .62, .02), (.96, .62, .43), None, .05), boxc((1.03, .60, .02), (.96, .62, .43), None, .05)]; sim = over_boxes(1.85, 4.40, (.05, 1.32, .10), bx, (), .95, nx=44, ny=100, seed=113, waves=3.4, yaw=86, crumple=.05, bend=4e-5, seconds=3.2)
    emit(m, sim, 2600, np.array([.064, .074, .053]), shade=.45, stripes=None); return m, dict(angle={'*': 45, 'cloth_terry': 60}, ao=(40, .5, True), amin=.10, normals={'cloth_terry': keepnormals(m)})
