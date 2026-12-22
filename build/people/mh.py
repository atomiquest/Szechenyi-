"""MakeHuman base mesh, morph targets, rig and weights as numpy arrays (all CC0 assets of the MakeHuman project).
Units: metres, Y up, the figure looks along +Z, its left side is +X, feet at y = 0 after morphing."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import os, json, re, numpy as np
from collections import defaultdict
D = ROOT+'/ext/makehuman/makehuman/data/'
CACHE = ROOT+'/build/people/cache/'
os.makedirs(CACHE, exist_ok=True)
NB = 13380                                     # the first NB vertices are the visible body, the rest are helpers


def load_base():
    p = CACHE + 'base.npz'
    if os.path.exists(p):
        z = np.load(p, allow_pickle=True); return {k: z[k] for k in z.files}
    v, vt, f, ft, g, cur = [], [], [], [], [], None
    for l in open(D + '3dobjs/base.obj'):
        p_ = l.split()
        if not p_ or p_[0] == '#': continue
        if p_[0] == 'v': v.append([float(x) for x in p_[1:4]])
        elif p_[0] == 'vt': vt.append([float(x) for x in p_[1:3]])
        elif p_[0] == 'g': cur = p_[1]
        elif p_[0] == 'f':
            q = [x.split('/') for x in p_[1:]]; f.append([int(x[0]) - 1 for x in q]); ft.append([int(x[1]) - 1 for x in q]); g.append(cur)
    o = dict(v=np.array(v), vt=np.array(vt), f=np.array(f), ft=np.array(ft), g=np.array(g))
    np.savez_compressed(p, **o); return o


_T = {}
def target(name):
    """name relative to data/targets without extension -> (indices, offsets in decimetres)"""
    if name not in _T:
        c = CACHE + 't_' + name.replace('/', '__') + '.npz'
        if os.path.exists(c): z = np.load(c); _T[name] = z['i'], z['d']
        else:
            i, d = [], []
            for l in open(D + 'targets/' + name + '.target'):
                if l[0] == '#' or not l.strip(): continue
                a = l.split(); i.append(int(a[0])); d.append([float(x) for x in a[1:4]])
            _T[name] = np.array(i, np.int64), np.array(d, float).reshape(-1, 3); np.savez_compressed(c, i=_T[name][0], d=_T[name][1])
    return _T[name]


def exists(name): return os.path.exists(D + 'targets/' + name + '.target')


def tri(x, lo, mid, hi):                      # weights of three neighbouring states for a slider 0..1
    a, b = max(0., x * 2 - 1), max(0., 1 - x * 2); return {hi: a, lo: b, mid: 1 - a - b}


def macro(gender, age, weight, muscle, height=.5, prop=.5, race=(0, 0, 1), cup=.5, firm=.5):
    """MakeHuman's macro sliders -> {target name: weight}. age in years (25..90), race = (african, asian, caucasian)"""
    G = {'male': gender, 'female': 1 - gender}
    a = np.clip((age - 25) / 65., 0, 1); A = {'young': 1 - a, 'old': a}
    W = tri(weight, 'minweight', 'averageweight', 'maxweight'); M = tri(muscle, 'minmuscle', 'averagemuscle', 'maxmuscle')
    H = tri(height, 'minheight', '', 'maxheight'); P = tri(prop, 'uncommonproportions', '', 'idealproportions')
    C = tri(cup, 'mincup', 'averagecup', 'maxcup'); F = tri(firm, 'minfirmness', 'averagefirmness', 'maxfirmness')
    R = dict(zip(('african', 'asian', 'caucasian'), np.array(race, float) / sum(race))); out = defaultdict(float)
    for g, gw in G.items():
        for y, yw in A.items():
            w0 = gw * yw
            if w0 <= 0: continue
            for r, rw in R.items():
                if rw > 0: out[f'macrodetails/{r}-{g}-{y}'] += w0 * rw
            for m, mw in M.items():
                for w, ww in W.items():
                    k = w0 * mw * ww
                    if k <= 0: continue
                    out[f'macrodetails/universal-{g}-{y}-{m}-{w}'] += k
                    for h, hw in H.items():
                        if h and hw > 0: out[f'macrodetails/height/{g}-{y}-{m}-{w}-{h}'] += k * hw
                    for p, pw in P.items():
                        if p and pw > 0: out[f'macrodetails/proportions/{g}-{y}-{m}-{w}-{p}'] += k * pw
                    if g == 'female':
                        for c, cw in C.items():
                            for q, qw in F.items():
                                if cw * qw > 0: out[f'breast/{g}-{y}-{m}-{w}-{c}-{q}'] += k * cw * qw
    return out


def morph(weights):
    """sum of base mesh and weighted targets, in metres, all 19158 vertices; the soles touch y = 0"""
    B = load_base(); V = B['v'].copy(); miss = []
    for n, w in weights.items():
        if abs(w) < 1e-4: continue
        if not exists(n): miss.append(n); continue
        i, d = target(n); np.add.at(V, i, d * w)
    if miss: print('   no such targets:', [m for m in miss if 'averagemuscle-averageweight' not in m and 'averagecup-averagefirmness' not in m][:6])
    V *= .1; V[:, 1] -= V[:NB, 1].min(); return V


# ------------------------------------------------------------------ rig
class Rig:
    def __init__(s, no_face=False):
        d = json.load(open(D + 'rigs/default.mhskel')); s.joints = d['joints']; b = d['bones']; s.names = []
        def add(n):
            if n in s.names: return
            p = b[n]['parent']
            if p: add(p)
            s.names.append(n)
        for n in b: add(n)
        s.ix = {n: i for i, n in enumerate(s.names)}; s.par = np.array([s.ix[b[n]['parent']] if b[n]['parent'] else -1 for n in s.names]); s.b = b
        w = json.load(open(D + 'rigs/default_weights.mhw'))['weights']; W = np.zeros((19158, len(s.names)), np.float32)
        for n, l in w.items():
            if n in s.ix and l: a = np.array(l, float); W[a[:, 0].astype(int), s.ix[n]] = a[:, 1]
        t = W.sum(1); W[t == 0, 0] = 1; W /= W.sum(1, keepdims=True); s.W = W

    def rest(s, V):
        """joint positions (centres of small helper cubes) for a morphed mesh"""
        J = {k: V[np.array(i)].mean(0) for k, i in s.joints.items()}
        return np.array([J[s.b[n]['head']] for n in s.names]), np.array([J[s.b[n]['tail']] for n in s.names])


if __name__ == '__main__':
    B = load_base(); print({k: v.shape for k, v in B.items()}); R = Rig(); print(len(R.names)); print(' '.join(R.names))
    for i, n in enumerate(R.names):
        if not re.search('finger|toe|metac|oris|levator|orbic|special|tongue|temporal|risor', n): print(n, '<-', R.names[R.par[i]] if R.par[i] >= 0 else None)
