"""Places the people:  python3 place.py 1|4 [--write]   (plan 1 = old plan, plan 4 = true plan) -> BATHERS in site/js/scene_data_v1|v4.js
Rules: nobody on stairs with rails, under the fountain, in the free zones of the view points or in front of them; everybody keeps
0.44 m distance (couples closer); copies of one figure stay far apart. Facing 0 looks along +Z. Names d*: on the deck."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import json, sys, re, math, os, numpy as np
if sys.argv[1:2] == ['4']: import crowd_place; crowd_place.run(); sys.exit()                 # the true plan has a script of its own; what follows is for plan 1 (and shows how plan 4 was filled at first)
W = ROOT+'/'; PLAN = sys.argv[1]; info = json.load(open(W + 'build/people/cache/looks.json')); rng = np.random.default_rng(11); L = json.load(open(W + ('build/layout.json' if PLAN == '1' else 'build/layout_v4.json'))); D2R = math.pi / 180
FREE = ['m3', 'm4', 'm5', 'm8', 'm9', 'm10', 'w1', 'w5', 'w6', 'w7', 'w9', 'm2', 'w2', 'w8']            # stand in open water
SEAT = ['m2', 'w2', 'w3', 'w7', 'm10', 'm8', 'w5', 'w9', 'm7', 'm3']                                    # sit on steps or a bench, arms in the water
yaw = {k: math.atan2(v['look'][0], v['look'][2]) for k, v in info.items()}; out = []                     # (name, x, z, facing, dy, scale)
if PLAN == '1': CX, RR, VIEW = 30., {1: 20.7, -1: 19.5}, [((40.5, 2.5), (28.4, 0), 2.6, 9.), ((52.4, 4.95), (28.4, 0), 3.0, 3.2), ((27.3, -2.85), (37.5, -8.2), 2., 6.), ((28.75, -3.2), (36.4, -10.4), 2., 6.), ((28.9, 6.4), (31, -18), 2., 5.)]; FALL = (31.6, 0, 3.0)
else: CX, RR, VIEW = 33., {1: 17.25, -1: 17.25}, [((43.6, 3.2), (34.1, 0), 2.6, 8.), ((52.2, 1.89), (34.1, 0), 3.0, 4.5), ((29.9, 5.4), (36.6, -2), 1.8, 4.5), ((29.05, -5.3), (37.2, -11), 1.8, 5.), ((27.6, -5.5), (38, -11.2), 1.8, 6.)]; FALL = (37.2, 0, 2.9)
RAILS = [r for r in L.get('rails', [])] if PLAN == '4' else [[44.6, 14.9, 43.2, 13.5], [44.6, -14.9, 43.2, -13.5]]


def seg(x, z, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9))); return math.hypot(x - a[0] - t * dx, z - a[1] - t * dz)


def edge(x, z):
    """distance to the edge of the half pool, negative outside"""
    s = 1 if x > 0 else -1
    if PLAN == '1': return min(RR[s] - math.hypot(x - s * CX, z), s * x - 30)
    p = L['pools']['thermal' if s > 0 else 'leisure']['pts']; ins = False; d = 9e9
    for a, b in zip(p, p[1:] + p[:1]):
        d = min(d, seg(x, z, a, b))
        if (a[1] > z) != (b[1] > z) and x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]: ins = not ins
    return d if ins else -d


def bad(x, z, near=.44, keep=.12):
    if edge(x, z) < keep: return 'edge %.2f' % edge(x, z)
    s = 1 if x > 0 else -1
    if math.hypot(s * x - FALL[0], z) < FALL[2]: return 'fountain'
    for r in RAILS:
        if seg(x, z, r[:2], r[2:]) < .62: return 'rail'
    if PLAN == '4' and s < 0 and math.hypot(x - L['whirl']['cx'], z - L['whirl']['cz']) < 5.4: return 'whirl'
    if s > 0:
        for (vx, vz), (tx, tz), free, far in VIEW:
            if math.hypot(x - vx, z - vz) < free: return 'view point'
            n = math.hypot(tx - vx, tz - vz); e = (vx + (tx - vx) / n * far, vz + (tz - vz) / n * far)
            if seg(x, z, (vx, vz), e) < .85: return 'view axis'
    for q in out:
        if math.hypot(q[1] - x, q[2] - z) < near: return 'near ' + q[0]


def pick(pool, x, z, avoid=()):
    """the figure used least, whose copies are farthest away"""
    best = None
    for n in pool:
        if n in avoid: continue
        d = min([math.hypot(q[1] - x, q[2] - z) for q in out if q[0] == n], default=60.); c = sum(q[0] == n for q in out); s = min(d, 26) / 26 - .30 * c + rng.uniform(0, .12) - (9 if d < 6.5 else 0)
        if best is None or s > best[0]: best = (s, n)
    return best[1]


def put(n, x, z, facing, dy=0., near=.44, keep=.12, quiet=False):
    w = bad(x, z, near, keep)
    if w:
        if not quiet: print('   refused', n, round(x, 2), round(z, 2), w, file=sys.stderr)
        return False
    out.append((n, x, z, (facing + math.pi) % (2 * math.pi) - math.pi, dy + rng.uniform(-.02, .02), rng.uniform(.965, 1.035))); return True


def to(n, x, z, tx, tz): return math.atan2(tx - x, tz - z) - .92 * yaw[n]
def seat(s, deg, n=None, back=None, turn=0.):
    """on the steps (plan 4) or the bench (plan 1) of the round wall, facing the pool"""
    a = deg * D2R; r = RR[s] - (back if back is not None else .62 if PLAN == '4' else .2); x, z = s * (CX + math.cos(a) * r), math.sin(a) * r; n = n or pick(SEAT, x, z); return put(n, x, z, math.atan2(-math.cos(a) * s, -math.sin(a)) + turn + rng.uniform(-.12, .12))


def wall(s, x, z, out_, n, turn=0.):
    """leans on an upright wall whose outward direction (into the water) is out_ (radians, 0 = +z); x, z: point on the wall"""
    back = {'m1': .165, 'm7': .175, 'm6': .30, 'w10': .30, 'w4': .235}.get(n, .2); f = out_ + {'m6': math.pi / 2, 'w10': -math.pi / 2, 'w4': math.pi}.get(n, 0.); return put(n, x + math.sin(out_) * back, z + math.cos(out_) * back, f + turn, .085 if n in ('m1', 'm7', 'm6', 'w10', 'w4') else 0., .46, .1)


def one(x, z, tx, tz, n=None): n = n or pick(FREE, x, z); return put(n, x, z, to(n, x, z, tx, tz))
def pair(x, z, ang, a=None, b=None, d=.62):
    """two people who talk to each other"""
    a = a or pick(FREE, x, z); b = b or pick(FREE, x, z, (a,)); c, s = math.cos(ang) * d / 2, math.sin(ang) * d / 2; p, q = (x + c, z + s), (x - c, z - s)
    if bad(*p) or bad(*q): print('   pair refused', round(x, 1), round(z, 1), bad(*p), bad(*q), file=sys.stderr); return
    put(a, *p, to(a, *p, *q)); put(b, *q, to(b, *q, *p))
def three(x, z, ang, names, d=.72):
    P = [(x + math.sin(ang + k * 2.094) * d * .6, z + math.cos(ang + k * 2.094) * d * .6) for k in range(3)]
    for n, (px, pz) in zip(names, P): put(n, px, pz, to(n, px, pz, x + rng.uniform(-.1, .1), z + rng.uniform(-.1, .1)))
def hug(x, z, facing, partner):
    """m9 lays his right arm around the shoulders of somebody at his right side"""
    c, s = math.cos(facing), math.sin(facing); qx, qz = x - .43 * c, z + .43 * s
    if bad(x, z) or bad(qx, qz): print('   hug refused', x, z, bad(x, z), bad(qx, qz), file=sys.stderr); return
    put('m9', x, z, facing); put(partner, qx, qz, to(partner, qx, qz, qx + s + .3 * c, qz + c - .3 * s), 0, .3)


if PLAN == '1':
    for d, n in ((13.5, 'm1'), (18.8, 'w2'), (21.0, 'm2'), (26.5, 'm7'), (29.6, 'w7'), (33.5, 'w3'), (37.2, 'm10'), (39.0, 'w9'), (54.6, 'w5'), (58.5, 'm8'), (67.0, 'm1'), (72.5, 'w2'), (75.0, 'm2'), (80.0, 'w7'), (-4.8, 'm8'), (-8.2, 'w5'), (-13.5, 'm7'), (-16.5, 'w3'), (-21.5, 'm2'), (-23.6, 'w2'), (-33.0, 'm1'), (-52.6, 'w9'), (-55.0, 'm10'), (-66.5, 'w3'), (-72.6, 'w7'), (-79.0, 'm7')): seat(1, d, n, .165 if n in ('m1', 'm7') else .2)
    rim = lambda s, d, n: wall(s, s * (30 + math.cos(d * D2R) * RR[s]), math.sin(d * D2R) * RR[s], math.atan2(-math.cos(d * D2R) * s, -math.sin(d * D2R)), n)
    for s, d, n in ((1, 24, 'w4'), (1, 62.5, 'w10'), (1, 7.0, 'm6'), (1, -28.5, 'w4'), (1, -38.4, 'w10'), (1, -60.5, 'm6'), (-1, -28.5, 'w4'), (-1, -24, 'm6'), (-1, 70, 'w10')): rim(s, d, n)
    wall(1, 30, -6.6, math.pi / 2, 'm2'); wall(1, 30, -8.9, math.pi / 2, 'w7'); wall(1, 30, 9.4, math.pi / 2, 'm1'); wall(1, 30, 11.3, math.pi / 2, 'w9')
    hug(38.9, -6.9, .5, 'w10'); pair(37.6, 7.4, .5, 'w1', 'm3'); one(40.3, 7.4, 34, 3, 'w6'); pair(45.4, -4.4, 1.9, 'm5', 'w9'); one(46.4, 7.6, 33, 0, 'm4'); pair(43.0, 9.9, 2.6, 'm5', 'w5', .66); one(39.8, 11.6, 44, 6, 'm8'); one(36.4, 12.4, 31, 5, 'w8'); pair(34.4, 15.2, .9, 'w7', 'm10'); one(45.9, 11.2, 50, 13, 'w2'); one(33.4, 8.6, 36, 5, 'm3')
    one(42.3, -8.6, 33, -2, 'm3'); pair(46.4, -9.0, .4, 'w1', 'm10'); one(37.9, -11.2, 33, -4, 'w6'); pair(41.0, -13.0, 1.3, 'm4', 'w2'); one(34.9, -13.0, 40, -14, 'w8'); pair(34.6, -16.2, 2.2, 'm3', 'w1'); one(41.6, -4.0, 30, 0, 'w7'); one(49.0, -1.6, 36, -2, 'm10')
    for d, n in ((10, 'w2'), (14, 'm2'), (22, 'm1'), (31, 'w3'), (38, 'm8'), (54, 'm7'), (63, 'w7'), (-6, 'm10'), (-15, 'w5'), (-33, 'w9'), (-54, 'm1'), (-62, 'w2')): seat(-1, d, n, .165 if n in ('m1', 'm7') else .2)
    pair(-38.6, 6.2, .7, 'm3', 'w1'); one(-43.2, -3.6, -32, 0, 'w6'); hug(-40.6, -8.4, -.4, 'w9'); one(-36.0, -11.0, -40, -8, 'm5'); one(-37.4, 12.6, -42, 8, 'w8'); one(-44.6, 8.4, -34, 2, 'm4')
    lanes = [('w8', 8.5, 3.4, -1.5708), ('w8', -12.5, -1.6, 1.5708), ('w8', 18.2, -6.3, -1.5708)]
else:
    # round steps of the thermal pool, thick clusters with gaps, as in a film of that evening
    for d, n in ((3.2, 'w2'), (5.6, 'm2'), (12.6, 'w7'), (20.6, 'w9'), (22.9, 'm10'), (25.4, 'w5'), (29.8, 'w3'), (34.2, 'm8'), (37.0, 'w2'), (39.4, 'm2'), (44.6, 'm7'), (54.0, 'w7'), (56.6, 'm10'), (61.8, 'w3'), (66.0, 'm8'), (68.8, 'w5'), (74.6, 'm2'), (77.0, 'w2'),
                 (-4.0, 'm8'), (-9.4, 'w3'), (-12.4, 'm3'), (-21.0, 'm7'), (-23.6, 'w5'), (-28.2, 'm10'), (-31.0, 'w9'), (-36.8, 'm2'), (-39.2, 'w2'), (-44.0, 'w3'), (-54.4, 'm8'), (-57.2, 'w7'), (-63.4, 'm7'), (-69.0, 'm2'), (-71.4, 'w2'), (-77.0, 'w5')): seat(1, d, n, {'w3': .78, 'm7': .55}.get(n))
    # upright walls: beside the platform and at its rim
    q = math.pi / 2; pl = L['platform']; plat = lambda s, deg, n, t=0.: wall(s, s * (pl['cx'] + math.cos(deg * D2R) * pl['r']), math.sin(deg * D2R) * pl['r'], math.atan2(math.cos(deg * D2R) * s, math.sin(deg * D2R)), n, t)
    plat(1, 62, 'm1'); plat(1, 83, 'w4'); plat(1, -58, 'm6'); plat(1, -78, 'w10'); wall(1, 30.28, 8.6, q, 'm7'); wall(1, 30.75, -3.75, q - .07, 'm1'); wall(1, 30.27, -9.2, q, 'w4')
    # open water
    three(38.9, -5.3, .4, ('m5', 'w9', 'm3')); pair(37.6, 5.6, .5, 'w1', 'm4'); one(40.4, 6.9, 36, 2, 'w6'); hug(44.4, -4.6, -.9, 'w10'); one(46.6, 6.6, 36, 1, 'm3'); pair(42.6, 8.9, 2.6, 'm5', 'w5', .66); one(38.4, 9.7, 44, 6, 'm8'); one(35.2, 8.2, 38, 3, 'w8'); pair(34.0, 12.6, .9, 'w7', 'm10'); one(37.6, 12.9, 33, 14, 'w1')
    one(41.6, -8.4, 35, -2, 'm4'); pair(45.6, -8.2, .4, 'w1', 'm10'); one(37.0, -13.2, 33, -7, 'w6'); pair(40.6, -11.6, 1.3, 'm9', 'w2'); one(33.9, -12.7, 40, -13, 'w8'); one(34.0, 5.6, 40, 8, 'm9'); one(41.0, -2.4, 36, 0, 'w7'); one(47.4, .2, 38, 1, 'm5') if not bad(47.4, .2) else None
    # leisure pool: quieter, some in the whirl circle's lee
    for d, n in ((6, 'w5'), (12, 'm2'), (23, 'w3'), (31, 'm10'), (40, 'w2'), (61, 'm8'), (-7, 'm7'), (-26, 'w9'), (-29, 'm3'), (-42, 'w7'), (-60, 'm2')): seat(-1, d, n, {'w3': .78, 'm7': .55}.get(n))
    plat(-1, 60, 'w4'); plat(-1, -66, 'm1'); pair(-37.4, 7.4, .7, 'm5', 'w1'); one(-35.4, -8.6, -40, -9, 'w6'); hug(-38.6, -10.8, .3, 'w10'); one(-40.4, 11.0, -35, 5, 'm4')
    lanes = [('w8', 8.5, 3.0, -1.5708), ('w8', -13.5, -1.6, 1.5708), ('w8', 17.8, -5.9, -1.5708), ('w8', -5.5, 5.4, 1.5708)]
deck = json.load(open(W + f'build/people/deck{PLAN}.json')); A = {}
for n, x, z, f, dy, k in out: A.setdefault(n, []).append([round(x, 2), round(z, 2), round(f, 2), round(dy, 3), round(k, 3)])
for n, x, z, f in lanes: A.setdefault(n, []).append([x, z, round(f, 2), 0, 1])


# ---- the deck. deck1.json / deck4.json hold wishes; the props may have been moved since, so everybody is fitted to what stands there now
def props():
    """[(name, x, z, turn, half extents x0, x1, z0, z1)] of everything that lies or stands on the deck"""
    import subprocess, pickle
    r = subprocess.run(['node', '--input-type=module', '-e', f"const m = await import('{W}site/js/scene_data_v{PLAN}.js'); console.log(JSON.stringify(m.EXTRA))"], capture_output=True, text=True, check=True); size = {}
    sys.path.insert(0, W + 'build/props/v3')
    for n in (E := json.loads(r.stdout)):
        if n.startswith('tree_bare') or n == 'tree_guard': size[n] = (-.4, .4, -.4, .4, 3.); continue             # one stands beside the trunk, below the crown
        try: q = pickle.load(open(W + f'build/props/v3/parts/{n}.pkl', 'rb')); size[n] = (q.lo[0], q.hi[0], q.lo[2], q.hi[2], q.hi[1])
        except Exception: size[n] = (-.8, .8, -.38, .25, .86) if 'bench' in n else (-.35, .35, -.35, .35, 1.)
    return [(n, q[0], q[2], q[3], size[n]) for n, l in E.items() for q in l if q[1] < .5 and size[n][4] > .05]


def away(x, z, P, skip=()):
    """metres to the nearest prop"""
    d = 9.
    for i, (n, px, pz, t, (x0, x1, z0, z1, _)) in enumerate(P):
        if i in skip or abs(px - x) + abs(pz - z) > 9: continue
        c, s = math.cos(t), math.sin(t); u, v = (x - px) * c - (z - pz) * s, (x - px) * s + (z - pz) * c        # into the prop's own axes
        d = min(d, math.hypot(max(x0 - u, 0, u - x1), max(z0 - v, 0, v - z1)))
    return d


def fit_deck(deck):
    P = props(); col = json.load(open(W + ('site/assets/colliders.json' if PLAN == '1' else 'site/assets/colliders_v4.json'))); taken = []; new = {}
    benches = [i for i, q in enumerate(P) if q[0] in ('bench', 'bench_iron')]
    def solid(x, z):
        """metres to the nearest wall, post or pool edge"""
        d = min(-edge(x, z), abs(x) - 25 if abs(x) > 25 else 9., 9.) if abs(x) > 25 else abs(z) - 9
        for c in col.get('circles', []): d = min(d, math.hypot(x - c[0], z - c[1]) - c[2])
        for b in col.get('boxes', []): d = min(d, math.hypot(max(min(b[0], b[2]) - x, 0, x - max(b[0], b[2])), max(min(b[1], b[3]) - z, 0, z - max(b[1], b[3]))))
        for q in L.get('lamps', []) + L.get('urns', []): d = min(d, math.hypot(x - q[0], z - q[1]) - .45)
        if 'walk' in L:
            w = L['walk']; d = min(d, min(seg(x, z, a, b) for a, b in zip(w, w[1:] + w[:1])))
            ins = False
            for a, b in zip(w, w[1:] + w[:1]):
                if (a[1] > z) != (b[1] > z) and x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]: ins = not ins
            if not ins: d = -1
        return d
    def seen(x, z): return any(math.hypot(x - v[0][0], z - v[0][1]) < v[2] or seg(x, z, v[0], v[1]) < .85 for v in VIEW)
    for n in sorted(deck, key=lambda n: n != 'd3'):                                  # who sits chooses first
        new[n] = []
        for x, z, f, dy, k in deck[n]:
            if n == 'd3':
                cand = []
                for i in benches:
                    _, bx, bz, t, _s = P[i]
                    for o in (.30, -.30):
                        px, pz = bx + math.cos(t) * o + math.sin(t) * .025, bz - math.sin(t) * o + math.cos(t) * .025; d = math.hypot(px - x, pz - z)
                        if away(px, pz, P, (i,)) > .3 and not seen(px, pz): cand.append((d, px, pz, t))
                if not cand or min(cand)[0] > 14: print('   no bench for', n, x, z, file=sys.stderr); continue
                d, px, pz, f = min(cand)
            else:
                spots = [(x + math.cos(a * .5236 + r) * r, z + math.sin(a * .5236 + r) * r, r) for r in [i * .15 for i in range(25)] for a in range(12 if r else 1)]
                good = [(px, pz, r) for px, pz, r in spots if away(px, pz, P) > .5 and solid(px, pz) > .5 and not seen(px, pz) and all(math.hypot(px - q[0], pz - q[1]) > 1. for q in taken)]
                if not good: print('   no room for', n, x, z, file=sys.stderr); continue
                px, pz, d = good[0]
            if d > .05: print(f'   {n} moved by {d:.2f} m to {px:.2f} {pz:.2f}', file=sys.stderr)
            taken.append((px, pz)); new[n].append([round(px, 2), round(pz, 2), round((f + math.pi) % (2 * math.pi) - math.pi, 2), dy, k])
    return {n: new[n] for n in deck if new[n]}


deck = fit_deck(deck)
for n, l in deck.items(): A[n] = l
have = json.load(open(W + 'build/people/cache/info.json'))
for n in [n for n in A if n not in have]: print(f'   {n} is not in the model: {len(A.pop(n))} left out', file=sys.stderr)
order = sorted(A, key=lambda n: ('dmw'.index(n[0]), int(n[1:])));     # the deck first: ray tracing looks out for the first 64 only, and only these stand on lightmapped ground
js = 'export const BATHERS = {\n' + ''.join(f"  {n}: {json.dumps(A[n]).replace(' ', '').replace('],[', '], [')},\n" for n in order) + '};'
t = sum(q[1] > 0 for q in out); print(f'plan {PLAN}: thermal {t}, other pool {len(out) - t}, lanes {len(lanes)}, deck {sum(map(len, deck.values()))}', {n: len(A[n]) for n in order}, file=sys.stderr)
json.dump(A, open(W + f'build/people/cache/placed{PLAN}.json', 'w'))
def replaced(p):
    """the file with a new block of BATHERS; stops unless node can load the result and finds everybody and every other export in it"""
    import subprocess
    s = open(p).read(); head = '// Everybody: { figure: [[x, z, facing, height offset, scale], ...] }, made by build/people/place.py. m*, w*: in the water, d*: on the deck.\n'
    a = s.index('\n// Everybody:') + 1 if '\n// Everybody:' in s else s.index('\nexport const BATHERS = {') + 1; b = s.index('\n};', s.index('export const BATHERS = {', a)) + 3; t = p[:-3] + '.tmp.mjs'; n = s[:a] + head + js + s[b:]; open(t, 'w').write(n)
    r = subprocess.run(['node', '--input-type=module', '-e', f"const m = await import('{t}'); console.log(JSON.stringify([Object.keys(m).sort(), Object.fromEntries(Object.entries(m.BATHERS).map(([k, l]) => [k, l.length]))]))"], capture_output=True, text=True); os.remove(t)
    if r.returncode: sys.exit('NOT written, node cannot load the result:\n' + r.stderr[-800:])
    names, count = json.loads(r.stdout); want = {n: len(A[n]) for n in A}; miss = {'VIEWS', 'BATHERS', 'EXTRA', 'SCANS', 'LIGHTMAPS'} - set(names)
    if miss or count != want: sys.exit(f'NOT written: missing exports {miss}, people {count}, wanted {want}')
    return n


if '--write' in sys.argv or '--copy' in sys.argv:           # --copy: only the test copy _people_data_v*.js
    src = W + f'site/js/scene_data_v{PLAN}.js'; dst = src if '--write' in sys.argv else W + f'site/js/_people_data_v{PLAN}.js'; n = replaced(src); open(dst + '.tmp', 'w').write(n); os.replace(dst + '.tmp', dst); print('loaded in node, everybody present, written:', dst, file=sys.stderr)
else: print(js)
