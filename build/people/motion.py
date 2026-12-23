"""Figures that move. A figure is built like the standing ones (figure.py), but in a rest pose, and keeps what it needs to be bent afterwards:
28 bones (fewer than MakeHuman's 163), up to four of them per vertex, and a few helper bones for hanging cloth. The poses themselves are
worked out by site/js/gait.js, in the page and here (through node), so what is drawn here is what the page shows.
    python3 motion.py sheet NAME [side|front|both] [speed]     eight phases of the gait    -> /tmp/guests/NAME_*.png
    python3 motion.py curves NAME [speed]                      joint angles against the textbook -> /tmp/guests/NAME_curves.png
    python3 motion.py build [NAME ...]                         figures into cache/walk_*.pkl
See motion_pack.py for the file that the page loads."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, json, os, sys, subprocess, pickle, mh, view, figure, topo
from rigpose import Pose, E_, Ro, frame, N_
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..')) + '/'; OUT = '/tmp/guests/'; os.makedirs(OUT, exist_ok=True)

# ours: name, parent, joint of the MakeHuman rig at its head, MakeHuman bones that go with it (prefixes; * = all the rest)
B = [('pelvis', None, 'root', 'root pelvis spine05'), ('spineA', 'pelvis', 'spine04', 'spine04'), ('spineB', 'spineA', 'spine03', 'spine03'), ('chest', 'spineB', 'spine02', 'spine02 spine01 breast'), ('neck', 'chest', 'neck01', 'neck01 neck02'), ('head', 'neck', 'neck03', '*')]
for S in 'LR': B += [('clav' + S, 'chest', 'clavicle.' + S, 'clavicle shoulder01'), ('arm' + S, 'clav' + S, 'upperarm01.' + S, 'upperarm01'), ('arm2' + S, 'arm' + S, 'upperarm02.' + S, 'upperarm02'), ('fore' + S, 'arm2' + S, 'lowerarm01.' + S, 'lowerarm01'), ('fore2' + S, 'fore' + S, 'lowerarm02.' + S, 'lowerarm02'), ('hand' + S, 'fore2' + S, 'wrist.' + S, 'wrist metacarpal finger')]
for S in 'LR': B += [('thigh' + S, 'pelvis', 'upperleg01.' + S, 'upperleg01'), ('thigh2' + S, 'thigh' + S, 'upperleg02.' + S, 'upperleg02'), ('shin' + S, 'thigh2' + S, 'lowerleg01.' + S, 'lowerleg01 lowerleg02'), ('foot' + S, 'shin' + S, 'foot.' + S, 'foot'), ('toes' + S, 'foot' + S, 'toe1-1.' + S, 'toe')]
NAMES = [b[0] for b in B]; IX = {n: i for i, n in enumerate(NAMES)}; NB = len(B)


def owners(rig):
    o = np.full(len(rig.names), IX['head'])
    for j, n in enumerate(rig.names):
        side = n[-1] if n[-2:] in ('.L', '.R') else ''; stem = n[:-2] if side else n
        for i, b in enumerate(B):
            if b[3] == '*' or b[0][-1] in 'LR' and b[0] not in NAMES[:6] and b[0][-1] != side: continue
            if any(stem.startswith(k) for k in b[3].split()): o[j] = i; break
    return o
OWN = owners(figure.RIG)
W28 = np.zeros((figure.RIG.W.shape[0], NB), np.float32)
for j, o in enumerate(OWN): W28[:, o] += figure.RIG.W[:, j]


# ------------------------------------------------------------------ rest poses
def legs(P, spread=.80, turn=6., back=.0):
    """upright, the feet flat under the hips and turned out a little"""
    P.solve(); a = P.J('foot.L')[1]; h = (P.p[P.ix['upperleg01.L']] + P.p[P.ix['upperleg01.R']]) / 2
    for sd, k in (('L', 1), ('R', -1)): hx = abs(P.p[P.ix['upperleg01.' + sd]][0]); P.leg(sd, (k * hx * spread, a, h[2] - .012 - back), (k * .06, 0, 1), E_(0, k * turn))


def loose(P, sd, curl=15, spread=-5, each=(.55, .9, 1.1, 1.3), thumb=(-20, 30, 26)):
    """a hand at rest: fingers together and curled more and more towards the little one, the thumb beside the index finger. thumb: bend of its root, swing towards the hand, bend of the other joints"""
    n = lambda b: b + '.' + sd; P.fingers(sd, curl, spread, 0, each); Wr = P.J(n('wrist')); pn = N_(np.cross(P.J(n('finger2-1')) - Wr, P.J(n('finger5-1')) - Wr) * (-1 if sd == 'L' else 1)); ax = N_(np.cross(N_(P.J(n('finger1-2')) - P.J(n('finger1-1'))), pn)); k = -1 if sd == 'L' else 1; r = lambda a, v: Ro.from_rotvec(np.asarray(a) * np.radians(v))
    P.loc[n('finger1-1')] = r(pn, k * thumb[1]) * r(ax, thumb[0]); P.loc[n('finger1-2')] = r(ax, thumb[2] * .5); P.loc[n('finger1-3')] = r(ax, thumb[2] * .6)


def arms_down(P, out=.018, fwd=.045, bend=.985, palm=.30):
    """the arms hang beside the body, a little bent, the palms towards the thighs"""
    P.solve()
    for sd, k in (('L', 1), ('R', -1)):
        S = P.p[P.ix['upperarm01.' + sd]]; l = sum(np.linalg.norm(P.J(a + '.' + sd) - P.J(b + '.' + sd)) for a, b in (('lowerarm01', 'upperarm01'), ('wrist', 'lowerarm01'))); d = N_([k * out / .5, -1, fwd / .5]); P.arm(sd, S + d * l * bend, (k * .16, -.1, -1), fingers=(k * .02, -1, .16), palm=(-k * .92, -.05, -palm)); loose(P, sd)


def rest_free(P, g): legs(P); arms_down(P, **g.c.get('arms', {})); return P


class Mover(figure.Figure):
    """a figure in its rest pose, with weights"""
    def pose(s):
        super().pose(); P = s.P; h = (P.p[P.ix['upperleg01.L']] + P.p[P.ix['upperleg01.R']]) / 2 - s.o; d = np.array([h[0], 0, h[2]])                 # the origin lies under the middle between the hips
        s.o = s.o + d; s.Vp -= d; s.Hp -= d; s.neck -= d; s.Y -= d; s.Y0 = s.Y.copy(); s.W = np.asarray(s.T.S @ W28); s.W /= np.maximum(s.W.sum(1, keepdims=True), 1e-9); return s

    def rig(s, sole=0.):
        """what gait.js needs to know. sole: thickness of the slippers"""
        P = s.P; J = np.array([P.p[P.ix[b[2]]] - s.o for b in B]); o = {}; el = {}
        for sd in 'LR':
            f = J[IX['foot' + sd]]; m = np.unique(s.T.F[s.T.fname == 'foot' + sd]); S, E, W = (J[IX[n + sd]] for n in ('arm', 'fore', 'hand')); el[sd] = N_(np.cross(E - S, W - E)).tolist()
            if not len(m): o[sd] = [.08, .05, .12, .1]; continue           # a swimmer: his legs stay under water
            V = s.Y0[m]; b3 = P.p[P.ix['toe3-1.' + sd]] - s.o if ('toe3-1.' + sd) in P.ix else J[IX['toes' + sd]]; a = np.arctan2(b3[0] - f[0], b3[2] - f[2]); u = np.array([np.sin(a), 0, np.cos(a)]); q = (V - f) @ u; low = V[:, 1] < .012
            o[sd] = [float(f[1] + sole), float(-(q[low].min()) - .008), float(((J[IX['toes' + sd]] - f) @ u) * .93), float(a)]
        return dict(rest=J.round(5).ravel().tolist(), foot=o, elbow=el, height=round(float(s.stature), 3))


def bare(cfg):
    """only the skin, quickly: for tests of the motion"""
    g = Mover(cfg); g.morph(); g.pose(); T = g.T; k = np.isin(T.fname, ('head', 'body', 'handL', 'handR', 'footL', 'footR')); F = T.F[k]; return g, dict(P=g.Y0, F=F, W=g.W)


# ------------------------------------------------------------------ poses from gait.js
def poses(jobs):
    """jobs: [{rig, style, speed, times: [...], seed, ...}] -> [[{q, p, root, ...}]]; see motion.mjs"""
    r = subprocess.run(['node', os.path.dirname(os.path.abspath(__file__)) + '/motion.mjs'], input=json.dumps(jobs), capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-3000:])
    return json.loads(r.stdout)


def bend(P, W, rest, q, p, N=None, dq=.65):
    """the vertex shader of walkers.js: linear blending and dual quaternions, mixed"""
    q = np.asarray(q, float).reshape(-1, 4); p = np.asarray(p, float).reshape(-1, 3); rest = np.asarray(rest, float).reshape(-1, 3); R = Ro.from_quat(q).as_matrix(); t = p - np.einsum('bij,bj->bi', R, rest); W = W[:, :len(q)]
    M = np.einsum('nb,bij->nij', W, R); L = np.einsum('nij,nj->ni', M, P) + W @ t; Q = q[:, [3, 0, 1, 2]]; D = .5 * qmul(np.concatenate([np.zeros((len(t), 1)), t], 1), Q); dom = W.argmax(1); sg = np.sign(Q @ Q.T); sg[sg == 0] = 1; w = W * sg[dom]; r, d = w @ Q, w @ D; n = np.linalg.norm(r, axis=1, keepdims=True); r /= n; d /= n
    from rigpose import qrot; X = qrot(r, P) + 2 * qmul(d, r * [1, -1, -1, -1])[:, 1:]; V = L * (1 - dq) + X * dq
    if N is None: return V
    n = qrot(r, N); return V, n / np.linalg.norm(n, axis=1, keepdims=True)
def qmul(a, b): from rigpose import qm; return qm(a, b)


CLAY = dict(albedo=(.62, .45, .36), rough=.5, kind='skin')
def ground(y=0., n=16, r=4., z=0.):
    """checked floor, squares of 25 cm"""
    k = np.arange(-n, n) * .25; X, Z = np.meshgrid(k, k + z); q = np.stack([X, 0 * X + y, Z], -1).reshape(-1, 3); V = np.stack([q, q + [0, 0, .25], q + [.25, 0, .25], q + [.25, 0, 0]], 1).reshape(-1, 3); i = np.arange(len(q)) * 4; F = np.concatenate([np.stack([i, i + 1, i + 2], 1), np.stack([i, i + 2, i + 3], 1)]); c = ((np.round(q[:, 0] / .25) + np.round(q[:, 2] / .25)).astype(int) % 2)[:, None]; C = np.repeat(.16 + .10 * c, 4, 0) * np.ones(3); return dict(V=V, F=F, C=C, rough=.9)


def label(im, t, x=8, y=22, s=.55):
    import cv2; im = np.ascontiguousarray(im); cv2.putText(im, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, s, (0, 0, 0), 3, cv2.LINE_AA); cv2.putText(im, t, (x, y), cv2.FONT_HERSHEY_SIMPLEX, s, (255, 255, 255), 1, cv2.LINE_AA); return im


def draw(g, mesh, pose, cam='side', w=210, h=430, dist=9., extra=(), **k):
    """one picture of a pose. The camera goes along with the walker, the floor stays"""
    parts = mesh if isinstance(mesh, list) else [mesh]; M = []; x, y, z, yaw = pose['root']
    for m in parts:
        V = bend(m['P'], m['W'], pose['rest'], pose['q'], pose['p']); M.append({**CLAY, **m, 'V': V, 'F': m['F'], 'N': None if m.get('N') is None else bend(m['P'], m['W'], pose['rest'], pose['q'], pose['p'], m['N'])[1]})
    c, s = np.cos(-yaw), np.sin(-yaw); f = ground(); f['V'] = f['V'] - [x % .5, 0, z % .5]; f['V'] = f['V'] @ np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]]).T; f['V'][:, 1] -= y; M.append(f)
    eye = dict(side=(dist, .95, 0), front=(0, .95, dist), back=(0, .95, -dist), half=(dist * .62, 1.25, dist * .78), rear=(dist * .62, 1.25, -dist * .78), top=(.3, dist, .01))[cam]; return view.render(M + list(extra), eye, (0, .93, 0), 2 * np.degrees(np.arctan(1.02 / dist)), w, h, key={'side': (.55, .7, .55), 'front': (.6, .6, .7)}.get(cam, (.6, .7, .4)), ao=4, **k)


def cycle(g, speed, style=None, n=8, seed=3, t0=9.0, **k):
    """n even phases of one double step in steady walking, phase 0: the left heel strikes"""
    r = g.rig(g.c.get('sole', 0.)); return poses([dict(rig=r, style={**g.c.get('style', {}), **(style or {})}, speed=speed, seed=seed, phases=n, from_=t0, **k)])[0]


CFG = dict(name='t1', kind='deck', gender=1, age=30, weight=.46, muscle=.62, height=.55, tone='olive', skin=dict(ym=1.), seed=99, face=10, pose=rest_free)
CFGW = dict(name='t2', kind='deck', gender=0, age=30, weight=.46, muscle=.5, height=.5, cup=.5, tone='fair', skin=dict(yf=1.), seed=81, face=6, pose=rest_free, style=dict(width=.035, drop=5.2, swing=17))


def main():
    import cv2; a = sys.argv[1:]
    if a[0] in ('sheet', 'curves'):
        cfg = dict(t1=CFG, t2=CFGW).get(a[1]) or __import__('motion_cast').WALK[a[1]]; g, m = bare(cfg); sp = float(a[-1]) if a[-1].replace('.', '').isdigit() else 1.3
        if a[0] == 'sheet':
            for cam in (('side', 'front') if len(a) < 3 or a[2] not in ('side', 'front', 'half', 'back', 'rear') else (a[2],)):
                S = cycle(g, sp); I = [label(draw(g, m, p, cam, 300, 620), '%d %%' % round(p['phase'] * 100)) for p in S]; cv2.imwrite(OUT + f'{a[1]}_{cam}.png', view.sheet(I, 8)); print(OUT + f'{a[1]}_{cam}.png')
        else: import motion_curves; motion_curves.plot(g, sp, OUT + a[1] + '_curves.png')


if __name__ == '__main__': main()
