"""Where the guests stand in the true plan (called by `place.py 4`):  python3 crowd_place.py [--write] [--map FILE.png] [--copy FILE.js]
1. Places and what people do there: rows on the steps, at the walls and round the platform, couples, groups that talk, some alone, some on
   the terrace of the dome pavilion and on the deck. The density follows reference pictures: where heads are in them was projected on the
   water, nothing else was taken from them.
2. Who it is: a search gives every place a figure (and lets it stand mirrored or not), so that no two of a kind are near each other or look
   the same way in one of the VIEWS.
3. Checks: walls, rails, lamps, falling water, view points, the routes of those who move (site/js/routes.js), and whether a visitor can still
   walk and swim everywhere. From that comes the room that each guest gets (the sixth number of an entry).
Facing 0 looks along +z. Entry: [x, z, facing, height offset, scale, room, mirrored]."""
import json, sys, os, math, subprocess, pickle, numpy as np
W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..')) + '/'; D2R = math.pi / 180; rng = np.random.default_rng(23)
L = json.load(open(W + 'build/layout_v4.json')); COL = json.load(open(W + 'site/assets/colliders_v4.json')); INFO = {**json.load(open(W + 'build/people/cache/looks.json')), **json.load(open(W + 'build/people/cache/crowd.json'))}
JS = f"""import {{ ROUTES }} from '{W}site/js/routes.js'; import {{ Path }} from '{W}site/js/gait.js'; import {{ EXTRA, VIEWS }} from '{W}site/js/scene_data_v4.js';
const R = {{}}; for (const k in ROUTES) {{ const p = new Path(ROUTES[k].way), o = []; for (let s = 0; s < p.length; s += 0.2) o.push(p.at(s, [0, 0, 0]).slice(0, 2)); R[k] = {{ wide: ROUTES[k].wide, pts: o }}; }} console.log(JSON.stringify({{ routes: R, extra: EXTRA, views: VIEWS }}));"""
PAGE = json.loads(subprocess.run(['node', '--input-type=module', '-e', JS], capture_output=True, text=True, check=True).stdout)
YAW = {k: math.atan2(v['look'][0], v['look'][2]) for k, v in INFO.items()}; TERRACE = 2.05; FALL = (37.2, 0, 2.9); NEWLAMPS = [(s * 24.9, t * 5.35, .6) for s in (1, -1) for t in (1, -1)]
# who can do what
TALK = ['m2', 'm3', 'm5', 'm8', 'm10', 'w1', 'w2', 'w5', 'w7', 'w9']; ALONE = TALK + ['m4', 'w6', 'm9']; SEAT = ['m2', 'm3', 'm7', 'm8', 'm10', 'w1', 'w2', 'w3', 'w5', 'w7', 'w9']; RIM = ['m1', 'm6', 'm7', 'w4', 'w10']; DECK = ['d1', 'd4', 'd8', 'd9']
MOST = dict(m4=4, m6=5, m9=7, m11=3, w3=6, w4=5, w6=4, w7=6, w8=3, w11=4, w12=5, m1=7)                       # at most so many: caps and special poses are remembered
UNDER = {'m2', 'm3', 'm8', 'w1', 'w2', 'w3', 'w5', 'w6', 'w7', 'w12', 'm11'}                                  # arms under water: these may stand higher or lower


def seg(x, z, a, b):
    dx, dz = b[0] - a[0], b[1] - a[1]; t = max(0, min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / max(dx * dx + dz * dz, 1e-9))); return math.hypot(x - a[0] - t * dx, z - a[1] - t * dz)
def inside(P, x, z):
    c = False
    for a, b in zip(P, P[1:] + P[:1]):
        if (a[1] > z) != (b[1] > z) and x < (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) + a[0]: c = not c
    return c
def edge(x, z, pool=None):
    """metres to the water's edge, negative outside; the second number: to the nearest edge with steps"""
    P = L['pools'][pool or ('thermal' if x > 0 else 'leisure')]['pts']; d = [(seg(x, z, a, b), a[2]) for a, b in zip(P, P[1:] + P[:1])]; e = min(q[0] for q in d); return (e if inside(P, x, z) else -e), min((q[0] for q in d if q[1]), default=99.)
def depth(x, z): p = L['pools']['thermal' if x > 0 else 'leisure']; k = edge(x, z)[1] / p['step_w']; return (math.floor(k) + 1) * p['depth'] / (p['step_n'] + 1) if k < p['step_n'] else p['depth']


# ------------------------------------------------------------------ what must stay free
LANES = [(k, np.array(r['pts']), r['wide']) for k, r in PAGE['routes'].items()]
def lane(x, z, room):
    for k, P, w in LANES:
        d = np.hypot(P[:, 0] - x, P[:, 1] - z).min()
        if d < w + room: return f'route {k} {d:.2f}'
# place, radius that stays free, direction and length of the free line of sight, its half width (only where the eye is as low as the heads, or close in front)
SIGHT = []
for v in PAGE['views']:
    (x, y, z), (tx, _, tz) = v['pos'], v['look']; n = math.hypot(tx - x, tz - z); low = y < 1; SIGHT.append((v['name'], x, z, 1.75 if low else 1.3, (tx - x) / n, (tz - z) / n, 9.5 if low else 4.6, .80))
SIGHT = [s[:6] + ((8.2, .80) if s[0] == 'In the water' else (0., 0.) if s[0] in ('Leda by floodlight', 'From the terrace', 'Venus on the wall') else s[6:]) for s in SIGHT]        # from a standing eye the heads under Leda lie below the lower edge of the picture
# The pictures themselves: every view point as the page opens it (wide window and upright phone) and the cameras of the film. Nobody stands near
# the eye inside the picture, nobody in front of what it shows. Subject: x, lowest and highest point, z, half width.
LEDA, VENUS, GATE, LAMP = (34.1, 1.4, 3.7, 0., .9), (0., 1.3, 4.3, -10.75, 1.2), (69.4, .3, 6., 0., 3.), (28.75, .9, 5., 11.5, .45)
SUBJECT = {'Leda by floodlight': [LEDA], 'Shadow in the steam': [LEDA], 'In the water': [LEDA], 'Venus on the wall': [VENUS, (1., 2., 6., -13.2, 1.8)], 'From the terrace': [VENUS], 'The gate at the end': [GATE], 'A lamp in the steam': [LAMP]}
NEAR = {'A lamp in the steam': 4.0, 'In the water': 3.2}                             # metres; the eye is as low as the heads there
def cam(name, pos, look, vfov, aspect, near, subject):
    p = np.array(pos, float); f = np.array(look, float) - p; f /= np.linalg.norm(f); r = np.cross(f, [0, 1., 0]); r /= np.linalg.norm(r); t = math.tan(math.radians(vfov) / 2) * 1.07; return dict(name=name, p=p, f=f, r=r, u=np.cross(r, f), ty=t, tx=t * aspect, near=near, subject=subject)
PICTURES = []
for v in PAGE['views']:
    q = SUBJECT.get(v['name'], [(v['look'][0], v['look'][1] - 1, v['look'][1] + 1, v['look'][2], 1.)]); PICTURES += [cam(v['name'], v['pos'], v['look'], 62, 16 / 9, NEAR.get(v['name'], 2.5), q), cam(v['name'] + ', phone', v['pos'], v['look'], 76, .5, NEAR.get(v['name'], 2.5), q)]
PICTURES += [cam('film 1', (29.39, 1.98, 20.04), (36.55, 3.6, 1.44), 56, 9 / 16, 2.5, [LEDA]), cam('film 2', (27.15, 1.58, 2.12), (9.35, 3.61, -6.76), 47.6, 9 / 16, 2.5, [VENUS]), cam('film 3', (29.67, 1.66, 5.74), (37.63, 2.84, -3.16), 48, 9 / 16, 2.5, [LEDA]), cam('film 4', (25.5, 1.7, -1.), (36.8, 2.8, -8.2), 50, 16 / 9, 2.5, [(36.8, 1.8, 3.8, -8.2, 1.)])]
SHAPE = dict(water=(-.15, .50, .30), deck=(0., 1.80, .28), terrace=(2.05, 1.80, .28))          # where a guest stands, how high he reaches, his half width


def pictured(x, z, base='water', why=True):
    """too near in one of the pictures, or in front of what it shows? why=False: [(picture, metres)] of all pictures that show this guest"""
    y0, h, w = SHAPE[base]; Q = np.array([(x + a, y0 + b * h, z + c) for b in (0., .5, 1.) for a, c in ((0, 0), (w, 0), (-w, 0), (0, w), (0, -w))]); seen = []
    for c in PICTURES:
        d = Q - c['p']; dep = d @ c['f']; ins = (dep > .15) & (np.abs(d @ c['r']) < c['tx'] * dep) & (np.abs(d @ c['u']) < c['ty'] * dep)
        if not ins.any(): continue
        far = math.hypot(x - c['p'][0], z - c['p'][2]); seen.append((c['name'], round(far, 2)))
        if not why: continue
        if far < c['near'] + w: return f"near in the picture: {c['name']}"
        for sx, s0, s1, sz, sw in c['subject']:
            ds = math.hypot(sx - c['p'][0], sz - c['p'][2]); az = lambda a, b: math.atan2(a - c['p'][0], b - c['p'][2]); da = abs((az(x, z) - az(sx, sz) + math.pi) % (2 * math.pi) - math.pi)
            if far < ds and da < math.atan(sw / ds) + math.atan(w / far) and math.atan2(y0 + h - c['p'][1], far) > math.atan2(s0 - c['p'][1], ds): return f"covers the subject: {c['name']}"
    return None if why else seen


def blocked(x, z, base='water'):
    if base != 'terrace':
        for n, vx, vz, free, dx, dz, far, wide in SIGHT:
            u, v = (x - vx) * dx + (z - vz) * dz, abs((x - vx) * dz - (z - vz) * dx)
            if math.hypot(u, v) < free or (0 < u < far and v < wide): return 'view: ' + n
    return pictured(x, z, base)


class Guest:
    """role: look (turned so that the head looks at `at`), seat, wall, or a fixed facing; who: kinds that can take this place"""
    def __init__(s, x, z, role, who, at=None, face=None, y=0., tag='', near=(), flip=None, base='water', hold=False): s.__dict__.update(x=x, z=z, role=role, who=[who] if isinstance(who, str) else list(who), at=at, face=face, y=y, tag=tag, near=set(near), flips=(0, 1) if flip is None else (flip,), base=base, hold=hold, jit=rng.uniform(-1, 1, 3)); s.kind = s.who[0]; s.flip = s.flips[0]
    def turn(s, n, f):
        k = -1 if f else 1
        if s.role == 'look': return math.atan2(s.at[0] - s.x, s.at[1] - s.z) - .92 * YAW[n] * k + .06 * s.jit[0]
        if s.role == 'seat':                                                          # hips to the water, the upper body turned towards the neighbour if there is one
            a = s.face + .12 * s.jit[0]; w = (math.atan2(s.at[0] - s.x, s.at[1] - s.z) - .7 * YAW[n] * k if s.at else a + .25 * s.jit[1]); d = (w - a + math.pi) % (2 * math.pi) - math.pi; return a + max(-.75, min(.75, d))
        if s.role == 'wall': return s.face + {'m6': math.pi / 2, 'w10': -math.pi / 2, 'w4': math.pi}.get(n, 0.) * k + .07 * s.jit[0]
        return s.face + .03 * s.jit[0]
    def spot(s, n):
        """who leans on a wall stands as far from it as his back or his arm wants"""
        if s.role != 'wall': return s.x, s.z
        b = {'m1': .165, 'm7': .175, 'm6': .30, 'w10': .30, 'w4': .235}.get(n, .22); return s.x + math.sin(s.face) * b, s.z + math.cos(s.face) * b
    def height(s, n):
        if s.base != 'water': return s.y
        if s.role == 'wall': return (.085 if n in RIM else .01) + s.y
        return s.y + (.030 * s.jit[2] + .015 if n in UNDER and not s.hold else .012 * s.jit[2])


G, REFUSED = [], []
def fits(x, z, room=.42, tag=None, keep=.15, wall=False, lanes=.30):
    if not wall and edge(x, z)[0] < keep: return 'edge'
    if math.hypot(x - FALL[0], z - FALL[1]) < FALL[2] and x > 0: return 'falling water'
    for r in L['rails']:
        if seg(x, z, r[:2], r[2:]) < .56: return 'rail'
    w = L['whirl']; r = math.hypot(x - w['cx'], z - w['cz'])
    if x < 0 and (1.0 < r < 2.45 or 4.05 < r < 5.3): return 'whirl wall'
    b = blocked(x, z) or lane(x, z, lanes)
    if b: return b
    for q in G:
        if q.base == 'water' and math.hypot(q.x - x, q.z - z) < (.40 if tag and q.tag == tag else room): return f'near {q.tag or q.role} {q.x:.1f} {q.z:.1f}'
def add(x, z, *a, room=.42, wall=False, move=.0, **k):
    """puts somebody there, or up to `move` metres beside it"""
    for r in np.arange(0, move + .01, .10):
        for i in range(12 if r else 1):
            X, Z = x + math.cos(i * math.pi / 6 + r) * r, z + math.sin(i * math.pi / 6 + r) * r; w = fits(X, Z, room, k.get('tag'), wall=wall)
            if not w: g = Guest(X, Z, *a, **k); G.append(g); return g
            why = why if r else w
    REFUSED.append((round(x, 1), round(z, 1), why, k.get('tag', ''))); return None


# ------------------------------------------------------------------ groups in open water
n_ = [0]
def tag(t): n_[0] += 1; return f'{t}{n_[0]}'
def shiftable(P, room=.62, move=1.0):
    """the smallest move that lets a whole group stand; None if there is none"""
    for r in np.arange(0, move + .01, .12):
        for i in range(14 if r else 1):
            o = (math.cos(i * math.pi / 7 + r) * r, math.sin(i * math.pi / 7 + r) * r)
            if not any(fits(x + o[0], z + o[1], room) for x, z in P): return [(x + o[0], z + o[1]) for x, z in P]
    REFUSED.append((round(P[0][0], 1), round(P[0][1], 1), [fits(x, z, room) for x, z in P], 'group'))
def talk(x, z, ang, m=2, d=.68, who=TALK, move=1.0):
    """m people who look at each other: a pair, or a ring with a gap"""
    t = tag('talk'); a = ang * D2R; P = [(x + math.cos(a + k * math.pi) * d / 2, z + math.sin(a + k * math.pi) * d / 2) for k in range(2)] if m == 2 else [(x + math.sin(a + k * 2 * math.pi / m + rng.uniform(-.2, .2)) * d * .62, z + math.cos(a + k * 2 * math.pi / m + rng.uniform(-.2, .2)) * d * .62) for k in range(m)]; P = shiftable(P, move=move)
    if P is None: return
    c = np.mean(P, 0); speaker = int(rng.integers(m))                                  # all look at the one who speaks, he looks at one of them
    for k, (px, pz) in enumerate(P): q = P[1 - k] if m == 2 else P[speaker] if k != speaker else P[(speaker + 1) % m]; G.append(Guest(px, pz, 'look', who, at=q, tag=t))
    return t
def alone(x, z, tx, tz, who=ALONE, move=.8, **k): return add(x, z, 'look', who, at=(tx, tz), tag=tag('alone'), room=.75, move=move, **k)
def hug(x, z, face, flip, partner=('w1', 'w2', 'w5', 'w7', 'w9', 'm10'), move=1.0):
    """m9 lays an arm around somebody beside him"""
    f = face * D2R; s = 1 if flip else -1; c, n = math.cos(f), math.sin(f); P = shiftable([(x, z), (x + s * .43 * c, z - s * .43 * n)], move=move)
    if P: t = tag('hug'); G.append(Guest(*P[0], 'fixed', 'm9', face=f, flip=flip, tag=t, hold=True)); G.append(Guest(*P[1], 'look', partner, at=(P[1][0] + n + s * -.35 * c, P[1][1] + c - s * -.35 * n), tag=t, hold=True))
def embrace(x, z, face, behind=False, partner=('m10', 'm2', 'm5'), move=1.0):
    """w12 has her arms around the neck of somebody 0.33 m in front of her, who faces her or (behind) looks the same way"""
    f = face * D2R; P = shiftable([(x, z), (x + math.sin(f) * .33, z + math.cos(f) * .33)], move=move)
    if P: t = tag('couple'); G.append(Guest(*P[0], 'fixed', 'w12', face=f, tag=t, y=.035, hold=True)); G.append(Guest(*P[1], 'fixed', partner, face=f + (0. if behind else math.pi), tag=t, hold=True))
def rail(i, up, flip):
    """w11 holds the slanting brass rail number i of the plan. up: her height above the pose. Its axis lies 1.205 - 0.543 s above the water, s metres from the post"""
    x0, z0, x1, z1 = L['rails'][i]; l = math.hypot(x1 - x0, z1 - z0); u = ((x1 - x0) / l, (z1 - z0) / l); h = INFO['w11']['hand']; s = (1.205 - (h[1] - .035 + up)) / .543; k = -1 if flip else 1; f = math.atan2(-u[1] * k, u[0] * k); hx, hz = h[0] * k, h[2]
    x, z = x0 + u[0] * s - (hx * math.cos(f) + hz * math.sin(f)), z0 + u[1] * s - (-hx * math.sin(f) + hz * math.cos(f)); e = edge(x, z)[0]; w = blocked(x, z) or lane(x, z, .28) or ('edge' if e < .25 else None)
    if w: REFUSED.append((round(x, 1), round(z, 1), w, 'rail')); return
    G.append(Guest(x, z, 'fixed', 'w11', face=f, flip=flip, y=up, tag=tag('rail'), hold=True)); print(f'   rail {i}: ({x:.2f}, {z:.2f}), floor {depth(x, z):.2f} m deep, shoulders {.40 + up:.2f} m above the water'); return x, z


# ------------------------------------------------------------------ rows at the edge
def arc(s, deg, back): a = deg * D2R; r = 17.25 - back; return s * (33 + math.cos(a) * r), math.sin(a) * r, math.atan2(-math.cos(a) * s, -math.sin(a))
def row(s, degs, front=()):
    """sit side by side on the steps, turned towards each other in twos and threes; front: others who kneel or stand before them, 0.9 m nearer to the middle"""
    t = tag('row'); P = [arc(s, d, .60 + rng.uniform(-.05, .05)) for d in degs]; F = [arc(s, d, 1.50 + rng.uniform(-.08, .12)) for d in front]
    for k, (x, z, f) in enumerate(P): q = min(F, key=lambda p: math.hypot(p[0] - x, p[1] - z)) if F and rng.random() < .75 else P[k + 1 if k % 2 == 0 and k + 1 < len(P) else k - 1] if len(P) > 1 and rng.random() < .7 else None; add(x, z, 'seat', SEAT, at=q and q[:2], face=f, tag=t, room=.44)
    for x, z, f in F: q = min(P, key=lambda p: math.hypot(p[0] - x, p[1] - z)); add(x, z, 'look', TALK, at=q[:2], tag=t, room=.50, move=.25)
def rim(s, deg, who): x, z, f = arc(s, deg, 0.); add(x + math.sin(f) * .2, z + math.cos(f) * .2, 'wall', who, face=f, tag=tag('rim'), wall=True, room=.52) and unlean(f)
def unlean(f): g = G[-1]; g.x -= math.sin(f) * .2; g.z -= math.cos(f) * .2; g.y = -.065                              # the kerb of the round side is lower than the walls
def wall(x, z, out, who, t=None, **k):
    f = out * D2R
    if add(x + math.sin(f) * .2, z + math.cos(f) * .2, 'wall', who, face=f, tag=t or tag('wall'), wall=True, room=.46, **k): G[-1].x -= math.sin(f) * .2; G[-1].z -= math.cos(f) * .2
def platform(s, deg, who, t=None): p = L['platform']; a = deg * D2R; wall(s * (p['cx'] + math.cos(a) * p['r']), math.sin(a) * p['r'], math.atan2(math.cos(a) * s, math.sin(a)) / D2R, who, t)


def thermal():
    # the corner by the stairs: somebody holds the rail, others talk to her
    p = rail(6, 0., 0)
    if p: add(p[0] + .80, p[1] - .62, 'look', ['w1', 'w5', 'w9'], at=p, tag='rail1', room=.6, move=.5)
    q = rail(7, .02, 1)
    if q: add(q[0] + .95, q[1] + .45, 'look', ['m3', 'm8', 'm10'], at=q, tag='rail2', room=.6, move=.5)
    rail(4, .0, 0); alone(32.25, 11.55, 29.4, 19.5, ['m8']); alone(30.55, 10.45, 33.5, 9.0, ['w5', 'w9', 'w1'], move=.35)
    # the round platform under Leda: a row leans on its rim, as in his film; one of them films
    t = tag('platform'); platform(1, 44, ['m1', 'm7'], t); platform(1, 58, ['w10', 'm6'], t); platform(1, 72, ['m7', 'm1', 'm2'], t); add(31.05, 3.75, 'look', ['m11'], at=(36.8, .9), tag=t, room=.44, move=.4)
    platform(1, -50, ['m1', 'm7'], t + 'n'); platform(1, -66, ['w10', 'm6'], t + 'n'); platform(1, -84, ['w4'], t + 'n')
    # the straight walls beside it
    wall(30.34, 6.15, 88, ['w10', 'm6', 'w4']); wall(30.31, 6.85, 90, ['m7', 'm1']); wall(30.27, 8.75, 90, ['w4', 'w10', 'm7']); wall(30.62, -4.5, 100, ['m7', 'm1']); wall(30.27, -9.0, 90, ['m7', 'm1', 'm6']); wall(30.9, -11.8, 180, ['m1', 'm7'])
    # couples first: they need the right neighbours
    embrace(31.9, 8.35, 150, True); hug(36.6, 7.4, -20, 0); hug(44.4, -4.6, -52, 0); embrace(43.7, 10.6, 205); hug(33.9, -9.6, 40, 1); embrace(38.4, -5.0, -20, False)
    # groups. South half: the picture from the urn shows seventy heads here
    talk(35.5, 10.7, 20, 4, .95, TALK + ['m11']); talk(33.6, 12.55, 35, 2); talk(38.1, 9.0, 110, 2); talk(42.2, 8.3, 150, 3, .85); talk(40.9, 11.7, 15, 3, .9); talk(43.0, 6.3, 40, 2); talk(45.4, 7.4, 80, 2)
    alone(33.2, 6.5, 36, 3, ['m2', 'm3', 'm5', 'm10']); alone(33.4, 10.7, 38, 5); alone(35.0, 8.9, 30, 5, ['w5', 'w2', 'w9']); alone(35.2, 3.5, 33, 9, ['m2', 'm10', 'm5']); alone(41.5, 5.1, 36, 9); alone(44.2, 12.0, 38, 4, ['m4', 'w6']); alone(35.0, 13.1, 40, 11.5, ['w8']); alone(39.6, 13.9, 44, 9, ['w6', 'm8'], move=.6)
    rim(1, 86.5, ['m6']); alone(34.7, 15.75, 31.5, 15.2, ['m4'], move=.4); talk(32.2, 15.75, 25, 2, .74); alone(35.9, 15.2, 33, 15.6, ['w9', 'w1', 'w5'], move=.6)
    talk(37.0, 10.9, 60, 2); talk(38.3, 6.9 - .6, 20, 2, move=.8); talk(43.9, 8.9 + .2, 10, 2); alone(37.2, 8.0, 41, 12)
    # north half
    talk(33.0, -5.9, 60, 2); talk(36.0, -4.8, 130, 2, .74); talk(38.9, -10.7, 75, 2, .74); talk(43.6, -8.0, 160, 3, .9); talk(46.1, -2.9, 80, 2); talk(36.9, -13.6, 10, 2)
    alone(34.0, -11.3, 41, -10, ['w8', 'w6']); alone(33.6, -7.9, 38, -13, ['m2', 'm3', 'm5', 'm10']); alone(42.6, -6.0, 34, -2, ['m4', 'w6']); alone(44.6, -.9, 38, -4)
    # the round steps: thick clusters with gaps between them
    row(1, (18.4, 20.6, 22.8), (20.4,)); row(1, (25.8, 28.0, 30.4)); row(1, (34.4, 36.6), (35.4,)); row(1, (47.4, 49.8), (48.6,)); row(1, (55.6, 57.8, 64.0)); row(1, (71.0, 73.4, 79.6))
    row(1, (3.4, 5.9)); row(1, (-4.6, -7.1)); row(1, (-20.6, -22.9), (-21.8,)); row(1, (-29.6, -31.9)); row(1, (-48.6, -51.0)); row(1, (-63.6, -66.0)); row(1, (-73.2,))
    for d, w in ((11.4, ['m1', 'm6']), (41.6, ['w10', 'm1']), (67.4, ['w4', 'm6']), (-11.6, ['w4', 'w10']), (-34.3, ['m1', 'm6']), (-69.6, ['w10', 'm7'])): rim(1, d, w)


def leisure():
    """quieter; some sit in the bubbling ring"""
    row(-1, (6.6, 9.0)); row(-1, (22.0, 24.4), (23.4,)); row(-1, (40.2,)); row(-1, (-24.6, -26.8), (-25.6,)); row(-1, (-42.0,)); row(-1, (-62.6,)); rim(-1, 52, ['m1', 'm6']); rim(-1, -9, ['w10', 'w4'])
    t = tag('platform'); platform(-1, 60, ['w4', 'm7'], t); platform(-1, -52, ['m1'], t + 'n'); platform(-1, -72, ['w10', 'm6'], t + 'n')
    talk(-37.0, 7.6, 40, 2); hug(-37.6, -10.6, 15, 0); alone(-33.6, 11.6, -39, 8, ['m4', 'w6', 'm2']); 
    for a in (15,): x, z = L['whirl']['cx'] + 0.92 * math.cos(a * D2R), L['whirl']['cz'] + .92 * math.sin(a * D2R); add(x, z, 'look', SEAT, at=(L['whirl']['cx'] - .3 * math.cos(a * D2R), L['whirl']['cz'] - .3 * math.sin(a * D2R)), tag='whirl', room=.6)


# ------------------------------------------------------------------ dry land
def props():
    """[(name, x, z, turn, half extents x0, x1, z0, z1, height)] of everything that lies or stands on the deck"""
    sys.path.insert(0, W + 'build/props/v3'); size = {}
    for n in PAGE['extra']:
        if n.startswith('tree_bare') or n == 'tree_guard': size[n] = (-.4, .4, -.4, .4, 3.); continue
        try: q = pickle.load(open(W + f'build/props/v3/parts/{n}.pkl', 'rb')); size[n] = (q.lo[0], q.hi[0], q.lo[2], q.hi[2], q.hi[1])
        except Exception: size[n] = (-.8, .8, -.38, .25, .86) if 'bench' in n else (-.35, .35, -.35, .35, 1.)
    return [(n, q[0], q[2], q[3], size[n]) for n, l in PAGE['extra'].items() for q in l if q[1] < .5 and size[n][4] > .05 and n != 'pool_lift']


def away(x, z, P, skip=()):
    d = 9.
    for i, (n, px, pz, t, (x0, x1, z0, z1, _)) in enumerate(P):
        if i in skip or abs(px - x) + abs(pz - z) > 9: continue
        c, s = math.cos(t), math.sin(t); u, v = (x - px) * c - (z - pz) * s, (x - px) * s + (z - pz) * c; d = min(d, math.hypot(max(x0 - u, 0, u - x1), max(z0 - v, 0, v - z1)))
    return d


def solid(x, z):
    """metres to the nearest wall, post, lamp or pool on the level of the deck"""
    d = 9.
    for p in L['pools'].values(): e = min(seg(x, z, a, b) for a, b in zip(p['pts'], p['pts'][1:] + p['pts'][:1])); d = min(d, -e if inside(p['pts'], x, z) else e)
    for c in [*COL['circles'], *NEWLAMPS, *[(q[0], q[1], .45) for q in L['lamps'] + L['urns']], *[(f[0], f[1], f[2] + .1) for f in L['fountains'] + L['planters']]]: d = min(d, math.hypot(x - c[0], z - c[1]) - c[2])
    for b in COL['boxes']: d = min(d, math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - z, 0, z - b[3])))
    for f in L['fence']: d = min(d, seg(x, z, f[:2], f[2:4]))
    w = L['walk']; e = min(seg(x, z, a, b) for a, b in zip(w, w[1:] + w[:1])); return min(d, e) if inside(w, x, z) else -1


LAND = []
def stand(x, z, tx, tz, who, t='', move=2.0, apart=.62, **k):
    """somebody on the deck, moved to the nearest place where he is in nobody's way"""
    for r in np.arange(0, move + .01, .12):
        for i in range(14 if r else 1):
            X, Z = x + math.cos(i * math.pi / 7 + r) * r, z + math.sin(i * math.pi / 7 + r) * r
            if away(X, Z, PROPS) > .42 and solid(X, Z) > .42 and not blocked(X, Z, 'deck') and not lane(X, Z, .34) and all(math.hypot(X - q.x, Z - q.z) > apart for q in G if q.base != 'water'): g = Guest(X, Z, 'look', who, at=(tx, tz), tag=t or tag('deck'), base='deck', **k); G.append(g); return g
    REFUSED.append((round(x, 1), round(z, 1), 'no room on the deck', '')); return None
def pair(x, z, ang, a, b, d=.85, **k):
    t = tag('deck'); c, s = math.cos(ang * D2R) * d / 2, math.sin(ang * D2R) * d / 2; p = stand(x + c, z + s, x - c, z - s, a, t, **k); q = stand(x - c, z - s, x + c, z + s, b, t, **k)
    if p and q: p.at, q.at = (q.x, q.z), (p.x, p.z)
def sit(x, z):
    c = [(math.hypot(px - x, pz - z), px, pz, t) for i, (n, bx, bz, t, _) in enumerate(PROPS) if n in ('bench', 'bench_iron') for o in (.30, -.30) for px, pz in ((bx + math.cos(t) * o + math.sin(t) * .025, bz - math.sin(t) * o + math.cos(t) * .025),) if away(px, pz, PROPS, (i,)) > .3 and not blocked(px, pz, 'deck') and not lane(px, pz, .30)]
    if not c or min(c)[0] > 5: REFUSED.append((x, z, 'no bench', '')); return
    d, px, pz, t = min(c); G.append(Guest(px, pz, 'fixed', 'd3', face=t, tag=tag('bench'), base='deck'))
def terrace(x, z, who, tx, tz, t='', role='look', face=None, **k): G.append(Guest(x, z, role, who, at=(tx, tz), face=face, tag=t or tag('terrace'), base='terrace', y=TERRACE, **k))
def lean(x): e = INFO['d6']['edge']; terrace(x, -23.28 - e, 'd6', 0, 0, role='fixed', face=0.)


def land():
    # terrace of the dome pavilion on the right: some lean on the balustrade, one films, some wait at the door
    lean(50.95); terrace(51.70, -23.80, ['d9'], 50.95, -23.3, 't1'); terrace(49.25, -23.72, ['d7'], 40.5, -8.0); lean(45.45); terrace(44.72, -23.92, ['d4'], 45.45, -23.3, 't2')
    terrace(47.95, -24.95, ['d8', 'd4'], 47.25, -25.35, 't3'); terrace(47.20, -25.45, ['d1'], 47.95, -24.95, 't3'); terrace(53.15, -24.35, ['d8', 'd4', 'd1'], 54.6, -21.0); terrace(52.35, -24.75, ['d1', 'd4', 'd9'], 53.15, -24.35)
    # the same terrace on the left, far away from the crowd
    lean(-46.1); terrace(-46.9, -23.85, ['d9', 'd1'], -46.1, -23.3, 't4')
    # clothes racks under the terrace, stacked loungers, the wide deck in front of the gate and the arcade
    stand(41.9, -21.35, 41.7, -20.1, ['d9', 'd1']); stand(38.7, -21.5, 39.6, -20.1, ['d4', 'd8']); pair(60.0, -22.9, 20, ['d8'], ['d1', 'd9'], .95); pair(57.6, 8.6, 60, ['d4', 'd8'], ['d1', 'd9'], .9); stand(45.9, 15.0, 41, 9.5, ['d4', 'd1'])
    sit(50.62, 12.44); sit(39.9, 20.5); stand(21.2, 14.3, 8, 4, ['d1', 'd9']); stand(-14.4, 13.6, -6, 3, ['d4', 'd8']); sit(-48.63, 14.77); pair(-55.6, 10.9, 100, ['d8', 'd4'], ['d1', 'd9'], .9)


# ------------------------------------------------------------------ who stands where
CAMS = [(v['pos'][0], v['pos'][2], math.atan2(v['look'][0] - v['pos'][0], v['look'][2] - v['pos'][2]), 1.05) for v in PAGE['views']] + [(29.39, 20.04, math.atan2(.358, -.930), .52), (28.98, 19.29, math.atan2(.806, -.588), .52), (28.2, 7.99, math.atan2(.6236, -.7797), .5), (29.07, 6.89, math.atan2(.637, -.767), .5)]       # place, direction, half angle: the page's views and the places of his pictures
def cast(steps=300000):
    N = len(G); kinds = sorted({n for g in G for n in g.who}); X = np.array([(g.x, g.z) for g in G]); D = np.hypot(X[:, None, 0] - X[None, :, 0], X[:, None, 1] - X[None, :, 1]); same = np.exp(-(D / 7.) ** 2) * 2.6 + 14. * np.exp(-(D / 2.8) ** 2) + 3. * (D < 4.2); seen = []
    for cx, cz, a, h in CAMS:
        b = np.arctan2(X[:, 0] - cx, X[:, 1] - cz); r = np.hypot(X[:, 0] - cx, X[:, 1] - cz); on = np.abs((b - a + np.pi) % (2 * np.pi) - np.pi) < h; w = on / (1 + (r / 9.) ** 1.5); seen.append((b, w))
    turn = [{(n, f): g.turn(n, f) for n in g.who for f in g.flips} for g in G]
    def pair_cost(i, j, a, b):
        """two copies of one figure: worse when near, and when a camera sees them turned the same way"""
        c = same[i, j]
        for B, w in seen:
            q = w[i] * w[j]
            if q > .002: d = (a[1] - B[i] - b[1] + B[j]) if a[0] == b[0] else (a[1] - B[i] + b[1] - B[j]); c += q * 3. * math.exp(-(((d + math.pi) % (2 * math.pi) - math.pi) / .7) ** 2)
        return c
    state = []; by = {n: set() for n in kinds}
    for i, g in enumerate(G): n = g.who[int(rng.integers(len(g.who)))]; f = g.flips[int(rng.integers(len(g.flips)))]; state.append((n, f)); by[n].add(i)
    def cost(i, n, f): t = turn[i][n, f]; m = sum(j != i for j in by[n]); return sum(pair_cost(i, j, (f, t), (state[j][1], turn[j][state[j]])) for j in by[n] if j != i) + .045 * m + (3. * (m + 1 - MOST[n]) if n in MOST and m >= MOST[n] else 0.)
    free = [i for i, g in enumerate(G) if len(g.who) * len(g.flips) > 1]; T0, T1 = .8, .012
    for k in range(steps):
        T = T0 * (T1 / T0) ** (k / steps); i = free[int(rng.integers(len(free)))]; g = G[i]; n, f = state[i]; q = (g.who[int(rng.integers(len(g.who)))], g.flips[int(rng.integers(len(g.flips)))])
        if q == (n, f): continue
        a, b = cost(i, n, f), cost(i, *q)
        if b <= a or rng.random() < math.exp((a - b) / T): by[n].discard(i); by[q[0]].add(i); state[i] = q
    for g, (n, f) in zip(G, state): g.kind, g.flip = n, f
    near = sorted((round(float(D[i, j]), 1), n) for n in kinds for i in by[n] for j in by[n] if i < j)[:6]; print('   nearest copies:', near, ' copies:', {n: len(by[n]) for n in kinds})


def rooms():
    """room = metres that a visitor keeps from the middle of somebody. 1.15 where there is space, less in a crowd, so that there is always a way between two groups"""
    P = np.array([g.spot(g.kind) for g in G]); D = np.hypot(P[:, None, 0] - P[None, :, 0], P[:, None, 1] - P[None, :, 1]); out = []
    for i, g in enumerate(G):
        o = [D[i, j] for j, q in enumerate(G) if j != i and q.tag != g.tag and D[i, j] > .95 and (q.base == 'terrace') == (g.base == 'terrace')]; r = (min(o, default=9.) - .66) / 2; e = abs(edge(*P[i])[0]) if g.base == 'water' else 9.; out.append(round(max(.42, min(1.15 if g.base != 'terrace' else .5, r, 9. if e < 1.2 else e - .40)), 2))
    return out


def swim_check(R, png=None):
    """flood of the water (and of the deck) by a body of 0.28 m, as in controls.js. Which share is reached, are the view points free?"""
    from scipy import ndimage; import cv2
    K = 12; X0, Z0, X1, Z1 = -72, -30, 72, 30; H, Wd = (Z1 - Z0) * K, (X1 - X0) * K; ix = lambda x, z: (int((z - Z0) * K), int((x - X0) * K)); zz, xx = np.mgrid[0:H, 0:Wd]; xx = xx / K + X0; zz = zz / K + Z0; ok = True; P = [g.spot(g.kind) for g in G]
    for pool in ('thermal', 'leisure', 'deck'):
        m = np.zeros((H, Wd), np.uint8); poly = lambda q, v: cv2.fillPoly(m, [np.array([ix(*p[:2])[::-1] for p in q], np.int32)], v)
        if pool == 'deck': poly(L['walk'], 1); [poly(p['pts'], 0) for p in L['pools'].values()]
        else: poly(L['pools'][pool]['pts'], 1)
        free = cv2.distanceTransform(m, cv2.DIST_L2, 5) / K > .30
        if pool == 'deck':
            for a, b, c, d in COL['boxes']: free &= ~((xx > a - .28) & (xx < c + .28) & (zz > b - .28) & (zz < d + .28))
            for c in [*COL['circles'], *[(q[0], q[1], .45) for q in L['lamps']], *[(q[0], q[1], .5) for q in L['urns']], *NEWLAMPS]: free &= (xx - c[0]) ** 2 + (zz - c[1]) ** 2 > (c[2] + .28) ** 2
        else: free &= (np.abs(xx) - 34.1) ** 2 + zz ** 2 > (.95 + .28) ** 2
        for (x, z), r, g in zip(P, R, G):
            if g.base == 'terrace': continue
            free &= (xx - x) ** 2 + (zz - z) ** 2 > (r + .28) ** 2
        lab, n = ndimage.label(free); size = ndimage.sum(free, lab, range(1, n + 1)); big = int(np.argmax(size)) + 1; share = size.max() / free.sum(); txt = []
        for v in PAGE['views']:
            x, _, z = v['pos']; w = v.get('water')
            if (w or 'deck') != pool or v['name'] == 'From the terrace': continue                      # that place is on the arcade's terrace, where nobody else is
            i = ix(x, z); txt.append(f"{v['name']}: {'free' if free[i] else 'BLOCKED'}{'' if lab[i] == big else ', CUT OFF'}"); ok &= bool(free[i]) and lab[i] == big
        ways = '' if pool == 'deck' else f", ways out {sum(lab[ix(*arc(1 if pool == 'thermal' else -1, d, .55)[:2])] == big for d in range(-84, 85, 3))} of 57"; print(f'   {pool}: {share * 100:.1f} % of the free space hangs together{ways}; ' + '; '.join(txt))
    return ok


def report():
    P = [g.spot(g.kind) for g in G]; bad = []
    for i, (g, (x, z)) in enumerate(zip(G, P)):
        if g.base == 'water': w = lane(x, z, .28) or blocked(x, z) or ('outside' if edge(x, z)[0] < .1 else None)
        else: w = (lane(x, z, .30) if g.base == 'deck' else None) or blocked(x, z, g.base)
        if w: bad.append((g.kind, round(x, 1), round(z, 1), w))
    S = {}
    for g, (x, z) in zip(G, P):
        for n, d in pictured(x, z, g.base, False): S.setdefault(n, []).append(d)
    print('   pictures, guests in them and the nearest (m):', '; '.join(f'{n} {len(S.get(n, []))}/{min(S.get(n, [99.]))}' for n in [c['name'] for c in PICTURES]))
    n = {k: sum(g.base == b and (s is None or (g.x > 0) == s) for g in G) for k, b, s in (('thermal pool', 'water', True), ('leisure pool', 'water', False), ('terrace right', 'terrace', True), ('terrace left', 'terrace', False), ('deck', 'deck', None))}; print('  ', n, 'together', len(G), '; mirrored', sum(g.flip for g in G)); print('   in the way:', bad or 'nobody'); print(f'   {len(REFUSED)} places refused:', REFUSED)


def draw(png, R):
    import cv2; K = 26; X0, Z0, X1, Z1 = 24, -27, 63, 27; im = np.full(((Z1 - Z0) * K, (X1 - X0) * K, 3), 225, np.uint8); px = lambda x, z: (int((x - X0) * K), int((z - Z0) * K)); cv2.fillPoly(im, [np.array([px(*p[:2]) for p in L['pools']['thermal']['pts']], np.int32)], (225, 190, 120))
    for k, Q, w in LANES: cv2.polylines(im, [np.array([px(*q) for q in Q], np.int32)], True, (200, 220, 240) if k != 'wader' else (240, 225, 190), int(2 * w * K))
    for f in L['fence']: cv2.line(im, px(*f[:2]), px(*f[2:4]), (0, 90, 0), 2)
    for r in L['rails']: cv2.line(im, px(*r[:2]), px(*r[2:]), (0, 180, 230), 3)
    for u in L['urns']: cv2.circle(im, px(*u[:2]), 10, (90, 110, 140), -1)
    for n, x, z, _, dx, dz, far, wd in SIGHT: cv2.arrowedLine(im, px(x, z), px(x + dx * far, z + dz * far), (60, 160, 60), 2)
    tint = {n: tuple(int(v) for v in np.random.default_rng(i + 5).integers(30, 210, 3)) for i, n in enumerate(sorted(INFO))}
    for g, r in zip(G, R): x, z = g.spot(g.kind); f = g.turn(g.kind, g.flip) + .92 * YAW[g.kind] * (-1 if g.flip else 1); cv2.circle(im, px(x, z), int(r * K), (150, 150, 150), 1); cv2.circle(im, px(x, z), 7, tint[g.kind], -1); cv2.line(im, px(x, z), px(x + math.sin(f) * .55, z + math.cos(f) * .55), (0, 0, 220), 2); cv2.putText(im, g.kind + ("'" if g.flip else ''), (px(x, z)[0] + 7, px(x, z)[1] + 4), 0, .40, (0, 0, 0), 1, cv2.LINE_AA)
    for v in range(25, 63, 5): cv2.putText(im, str(v), px(v, Z0 + .6), 0, .5, (0, 0, 200), 1)
    for v in range(-25, 27, 5): cv2.putText(im, str(v), px(X0 + .1, v), 0, .5, (0, 0, 200), 1)
    cv2.imwrite(png, im); print('  ', png, im.shape)


def entries(R):
    A = {}
    for g, r in zip(G, R): x, z = g.spot(g.kind); f = (g.turn(g.kind, g.flip) + math.pi) % (2 * math.pi) - math.pi; k = 1 + .035 * g.jit[1] - (.045 if g.kind == 'd7' else 0); e = [round(x, 2), round(z, 2), round(f, 2), round(g.height(g.kind), 3), round(k, 3), r]; A.setdefault(g.kind, []).append(e + ([1] if g.flip else []))
    return A


PROPS = props()
def main():
    thermal(); leisure(); land(); cast(); R = rooms(); report(); ok = swim_check(R); png = sys.argv[sys.argv.index('--map') + 1] if '--map' in sys.argv else None
    if png: draw(png, R)
    json.dump(entries(R), open(W + 'build/people/cache/placed4.json', 'w')); return entries(R), ok


def run():
    A, ok = main()
    if '--write' in sys.argv or '--copy' in sys.argv: import crowd_write; crowd_write.write(A, sys.argv[sys.argv.index('--copy') + 1] if '--copy' in sys.argv else None)


if __name__ == '__main__': run()
