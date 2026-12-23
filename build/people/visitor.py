"""The visitor's own body, never seen, only its shadow: python3 visitor.py -> site/assets/visitor.json
Closed skin (3-6k triangles) with 17 bones, feet at y = 0, 1.76 m tall, facing -Z, rest pose = MakeHuman's A pose.
Typed arrays are base64. A bone's `rest` is its world matrix in the rest pose (column major): only a translation, its axes are the world axes.
`poses`: per key pose a quaternion [x, y, z, w] per bone, LOCAL (relative to the parent, about the world axes of the rest pose), and the shift of the hips.
Skinning: world[b] = world[parent] * translate(rest[b] - rest[parent]) * rotate(q); vertex = sum w * world[b] * inverse(rest[b]) * vertex."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, json, base64, math, os, mh, topo, hair, skin, view, meshio, figure
from rigpose import Pose, E_, Ro
from texel import *
OUT = ROOT+'/site/assets/visitor.json'
# our bones: name, parent, joint of the MakeHuman rig at the head of the bone, MakeHuman bones that move with it
B = [('hips', None, 'root', 'root pelvis spine05'), ('spine', 'hips', 'spine04', 'spine04 spine03'), ('chest', 'spine', 'spine02', 'spine02 spine01 breast clavicle shoulder01'), ('neck', 'chest', 'neck01', 'neck'), ('head', 'neck', 'head', '*')]
for s, S in (('Left', 'L'), ('Right', 'R')): B += [(f'upperArm{s}', 'chest', f'upperarm01.{S}', f'upperarm01.{S} upperarm02.{S}'), (f'forearm{s}', f'upperArm{s}', f'lowerarm01.{S}', f'lowerarm01.{S} lowerarm02.{S}'), (f'hand{s}', f'forearm{s}', f'wrist.{S}', f'wrist.{S} metacarpal finger'), (f'thigh{s}', 'hips', f'upperleg01.{S}', f'upperleg01.{S} upperleg02.{S}'), (f'shin{s}', f'thigh{s}', f'lowerleg01.{S}', f'lowerleg01.{S} lowerleg02.{S}'), (f'foot{s}', f'shin{s}', f'foot.{S}', f'foot.{S} toe')]
NAMES = [b[0] for b in B]


def owner(n):
    """which of our bones a MakeHuman bone belongs to"""
    side = n[-1] if n[-2:] in ('.L', '.R') else ''
    for i, (_, _, _, keys) in enumerate(B):
        for k in keys.split():
            if k == '*': continue
            if n == k or (n.startswith(k) and (k[-2:] not in ('.L', '.R')) and (i < 5 or side == ('L' if i < 11 else 'R'))): return i
    return 4                                              # jaw, eyes, lips, tongue ... move with the head


def body():
    w = dict(mh.macro(.62, 32, .5, .55, .55, .7)); V = mh.morph(w); cv, hd = figure.canvas('deck'); T = cv.topo; Y = T.S @ V; N = view.vnormals(Y, T.F); X = cv.Vt * 100; head = np.zeros(len(X), bool); head[np.unique(T.F[T.fname == 'head'])] = True
    # short tousled hair: the scalp pushed out in uneven tufts
    d = np.where(head, hair.hairline(X), -9.); P = X * .01; tuft = noise(P * [1, .55, 1], .030, 1, 5) * 1.5 + noise(P * [1, .6, 1], .016, 1, 6) * .8; r = np.sqrt(X[:, 0] ** 2 + (X[:, 2] - 5) ** 2); t = ss(d, -.1, 1.3) * (1.6 + 1.7 * ss(X[:, 1], 161, 167) * (1 - ss(r, 2, 8)) + 2.0 * tuft * ss(d, .2, 2)); Y = Y + (N * .65 + np.array([.12, .5, .1])) * (np.maximum(t, .15 * (d > 0)) * .01)[:, None]      # uneven tufts, highest on the crown
    # swimwear: loose shorts and nothing else that a shadow could show
    m = np.zeros(len(X), bool); m[np.unique(T.F[T.fname == 'body'])] = True; s = np.where(m & (np.abs(X[:, 0]) < 21.5), np.minimum(98 - X[:, 1], X[:, 1] - 61), -9.); Y = Y + N * (ss(s, 0, 1.2) * (.5 + 1.5 * ss(X[:, 1], 97, 64)) * .01)[:, None]
    return V, Y, T


def close(F, P):
    """caps every open rim with a fan, so that the skin is watertight"""
    e = {(a, b) for f in F.tolist() for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0]))}; nx = {}
    for a, b in e:
        if (b, a) not in e: nx[b] = a
    add, newP = [], []
    while nx:
        a = next(iter(nx)); l = [a]; c = nx.pop(a)
        while c != l[0] and c in nx: l.append(c); c = nx.pop(c)
        if len(l) < 3: continue
        q = len(P) + len(newP); newP.append(P[l].mean(0)); add += [(l[i], l[(i + 1) % len(l)], q) for i in range(len(l))]
    return (np.concatenate([F, np.array(add)]), np.concatenate([P, np.array(newP)]), len(newP)) if add else (F, P, 0)


def main():
    V, Y, T = body(); rig = figure.RIG; own = np.array([owner(n) for n in rig.names]); W = np.zeros((len(V), len(B)))
    for i, o in enumerate(own): W[:, o] += rig.W[:, i]
    WS = np.asarray(T.S @ W); F, P, w = meshio.compact(T.F, Y, WS); F, P2, caps = close(F, P)
    if caps: w = np.concatenate([w, np.stack([w[np.argsort(np.linalg.norm(P - c, axis=1))[:6]].mean(0) for c in P2[len(P):]])])
    P = P2; fine = P.copy(); hand = w[:, [NAMES.index('handLeft'), NAMES.index('handRight')]].max(1); q = P * 1.; c = P.mean(0)
    hx = np.sign(P[:, :1]) * (np.abs(P[:, :1]) > .3) * hand[:, None]                              # hands enlarged for the decimation, so that fingers survive
    ctr = {s: P[(hand > .9) & (np.sign(P[:, 0]) == s)].mean(0) for s in (1, -1)}; q = np.where(hand[:, None] > 0, P + (P - np.where(P[:, :1] > 0, ctr[1], ctr[-1])) * 1.3 * ss(hand, 0, .9)[:, None], P); hc = P[w[:, 4] > .9].mean(0); q = np.where(w[:, 4:5] > .5, hc + (P - hc) * 1.9, q)          # so does the outline of the hair
    F = meshio.simplify([dict(P=q, F=F, target=5200, A=w, w=[.02] * len(B), flags=[])])[0]; F, P, w = meshio.compact(F, P, w)
    h = P[:, 1].max() - P[:, 1].min(); body_h = 1.76; k = body_h / h; J, _ = rig.rest(V); rest = np.array([J[rig.ix[b[2]]] for b in B]); y0 = P[:, 1].min(); fix = lambda p: (np.asarray(p) - [0, y0, 0]) * k * np.array([-1, 1, -1]); P, rest = fix(P), fix(rest)          # turned to face -Z
    top = np.argsort(-w, 1)[:, :4]; sw = np.take_along_axis(w, top, 1); sw[sw < .01] = 0; sw /= sw.sum(1, keepdims=True)
    # ---- key poses, made with the same tools as the figures: rotations of the rig -> our bones, turned to face -Z
    turn = Ro.from_euler('y', 180, degrees=True); poses = {}
    def key(name, f):
        p = Pose(rig, V); f(p); p.solve(); G = [turn * p.R[rig.ix[b[2]]] * turn.inv() for b in B]; loc = [G[i] if b[1] is None else G[NAMES.index(b[1])].inv() * G[i] for i, b in enumerate(B)]; hip = (p.p[0] - p.h[0]) * k * np.array([-1, 1, -1]); poses[name] = dict(hips=hip.round(4).tolist(), q=[r.as_quat().round(5).tolist() for r in loc])
    def arms(p, l, r, lp=(.6, -.2, -1), rp=(-.6, -.2, -1), palm=None):
        p.solve(); o = (p.p[p.ix['upperarm01.L']] + p.p[p.ix['upperarm01.R']]) / 2
        for sd, t, pole, s in (('L', l, lp, 1), ('R', r, rp, -1)): fd = np.array(t, float) - [s * .17, 0, 0]; p.arm(sd, o + t, pole, fingers=fd + np.array([0, -.1, .12]) if palm is None else palm[0], palm=(-s, 0, .15) if palm is None else palm[1])
    def feet(p, l, r, fl=0, fr=0, dy=0.):
        p.shift = np.array([0, dy, 0.]); p.solve(); a = p.J('foot.L')[1]; z = p.p[0][2] + .06; p.leg('L', (.095, a + l[1], z + l[0]), (.05, 0, 1), E_(fl)); p.leg('R', (-.095, a + r[1], z + r[0]), (-.05, 0, 1), E_(fr))
    def idle(p): feet(p, (.0, 0), (.02, 0), dy=-.004); p.spine(2).head(0, 1); arms(p, (.27, -.50, .05), (-.27, -.50, .05))
    key('idle', idle)
    # one walking cycle in eight steps; phase 0: left heel strikes
    zl = lambda t: .30 * math.cos(2 * math.pi * t); lift = lambda t: (.13 * math.sin(math.pi * (t - .5) / .5) ** 1.4 if .5 < t < 1 else .0); heel = lambda t: np.interp(t, [0, .10, .30, .50, .62, .80, .95, 1.], [-16, 0, 4, 26, 42, 8, -14, -16])
    for i in range(8):
        t = i / 8; u = (t + .5) % 1
        def walk(p, t=t, u=u):
            up = lambda q: lift(q) + (.055 * ss(np.array(q), .36, .5) if q <= .5 else 0) + (.05 * (1 - ss(np.array(q), .5, .62)) if .5 < q < .62 else 0); p.glob['root'] = E_(3, 5 * math.cos(2 * math.pi * t), 0); feet(p, (zl(t), float(up(t))), (zl(u), float(up(u))), heel(t), heel(u), -.026 + .014 * math.cos(4 * math.pi * (t - .25))); p.spine(2, 0, -9 * math.cos(2 * math.pi * t)).head(4 * math.cos(2 * math.pi * t), 0); a = .20 * math.cos(2 * math.pi * t); arms(p, (.27, -.47 + .05 * abs(a) / .2, .04 - a), (-.27, -.47 + .05 * abs(a) / .2, .04 + a))
        key(f'walk{i}', walk)
    def raised(p): feet(p, (.0, 0), (.02, 0), dy=-.004); p.spine(-3).head(0, -8).shoulders((26, 26), (0, 0)); arms(p, (.34, .53, .04), (-.34, .53, .04), (1, .1, -.6), (-1, .1, -.6), None)
    key('armsUp', raised)
    # nobody sinks into the ground: the lowest point of every pose lies at y = 0
    TR = lambda p: np.block([[np.eye(3), np.reshape(p, (3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]); RO = lambda q: np.block([[Ro.from_quat(q).as_matrix(), np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]); H = np.c_[P, np.ones(len(P))]
    for n, v in poses.items():
        Wd = []
        for i, b in enumerate(B): j = NAMES.index(b[1]) if b[1] else None; Wd.append((Wd[j] if b[1] else np.eye(4)) @ TR(rest[i] - (rest[j] if b[1] else 0) + (0 if b[1] else np.array(v['hips']))) @ RO(v['q'][i]))
        M = np.array([m @ np.linalg.inv(TR(r)) for m, r in zip(Wd, rest)]); low = np.einsum('nk,nkij,nj->ni', sw, M[top], H)[:, 1].min(); v['hips'][1] = round(v['hips'][1] - float(low), 4)
    b64 = lambda a, t: base64.b64encode(np.ascontiguousarray(a, dtype=t).tobytes()).decode(); mat = lambda p: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, *np.round(p, 5).tolist(), 1]; o = dict(format='visitor 1', note=__doc__.split('\n', 1)[1].strip(), units='metres, feet at y = 0, facing -Z', height=body_h, vertices=len(P), triangles=len(F), types=dict(position='float32 x3', index='uint16', skinIndex='uint8 x4', skinWeight='float32 x4'), bones=[dict(name=b[0], parent=b[1], rest=mat(rest[i])) for i, b in enumerate(B)], position=b64(P, '<f4'), index=b64(F, '<u2'), skinIndex=b64(top, 'u1'), skinWeight=b64(sw, '<f4'), poses=poses, walkCycle=[f'walk{i}' for i in range(8)], strideMetres=1.2)
    t = OUT + '.tmp'; json.dump(o, open(t, 'w'), separators=(',', ':')); json.load(open(t)); os.replace(t, OUT); print(len(P), 'vertices', len(F), 'triangles', caps, 'rims closed', os.path.getsize(OUT) // 1000, 'kB')


if __name__ == '__main__': main()
