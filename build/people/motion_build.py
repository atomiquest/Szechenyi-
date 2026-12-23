"""From a config of motion_cast.py to a figure that can be bent: skin, clothes, hair with weights, two levels of detail, texture coordinates
into the atlas of the standing guests (nothing is painted anew).  python3 motion_build.py [-f] [NAME ...] -> cache/walk_NAME.pkl"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, sys, os, pickle, time, view, meshio, hair, topo, cloth, cast, finish, pack, motion
from motion import Mover, NAMES, IX, NB, Ro
from figure import EYE, HAIRTILE, MOUTH, TEETH
from texel import *
from scipy.spatial import cKDTree
CA = motion.ROOT + 'build/people/cache/'; S = topo.SW; AW, AH = pack.AW, pack.AH
SLOT = {}
_b = _d = 0
for c in cast.CAST:
    if c.get('kind') == 'deck': SLOT[c['name']] = (_d * S, pack.ROWS * S); _d += 1
    else: SLOT[c['name']] = ((_b % pack.COLS) * S, (_b // pack.COLS) * S); _b += 1
COLS = 10; TS = [0, .36, .70, 1.]                       # helper bones of a skirt: columns around, rows from the waist to the hem (row 0 = the pelvis)


class Walk(Mover):
    def tagged(s, tag, f):
        a, b = len(s.parts), len(s.cards); f()
        for p in s.parts[a:]: p.setdefault('tag', tag)
        s.ctag = getattr(s, 'ctag', []) + [tag] * (len(s.cards) - b)

    def build(s):
        c = s.c; s.morph(); s.pose(); s.paint(); s.cover(); s.tagged('head', s.hat); s.tagged('hair', s.locks); s.suit(); s.sv0 = s.sv.copy(); s.tagged('dress', lambda: s.dress()); s.tagged('head', s.face)
        if c.get('glasses'): s.tagged('head', s.glasses)
        return s

    def dress(s):
        """cloth.dress() lays the garments on in a fixed order; that tells which is which"""
        c = s.c; a = len(s.parts)
        if s.kind != 'deck': return s                    # swimmers
        if c.get('cape'): s.hull_arms()
        keep = cloth.skirt, cloth.cape; cloth.skirt, cloth.cape = skirt, cape; cloth.dress(s); cloth.skirt, cloth.cape = keep; n = s.parts[a:]; q = []
        if c.get('wrap'): q += ['skirt']
        if c.get('robe'): q += ['grown', 'skirt', 'belt', 'end', 'end', 'belt']
        if c.get('shawl'): q += ['grown']
        if c.get('cape'): q += ['cape']
        if c.get('scarf'): q += ['scarf']
        if c.get('slip'): q += ['slipL', 'slipL', 'slipR', 'slipR']
        assert len(q) == len(n), (len(q), len(n))
        for t, p in zip(q, n): p['tag'] = t
        if c.get('robe') and c['gender'] < .5:
            for p in n:
                if p['tag'] == 'grown': old = p['P']; flatten(p); s.occl = [(p['P'] if P is old else P, F) for P, F in s.occl]      # what shades other parts has the new shape, too
        return s

    def hull_arms(s):
        """the towel goes around the folded arms as well"""
        s.capeall = True


def flatten(p, lo=1.06, hi=1.36, it=150):
    """thick towelling lies over a woman's chest in one even curve, it does not show every shape below"""
    P, F = p['P'].copy(), p['F']; y = P[:, 1] / P[:, 1].max() * 1.45; w = ss(y, lo, lo + .06) * ss(y, hi, hi - .06) * ss(P[:, 2], .015, .05) * ss(np.abs(P[:, 0]), .24, .17); n = len(P); key = np.unique(np.round(P, 5), axis=0, return_inverse=True)[1].ravel(); m = key.max() + 1     # seams stay closed
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); a, b = key[e[:, 0]], key[e[:, 1]]; from scipy.sparse import coo_matrix; A = coo_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), (m, m)).tocsr(); A.data[:] = 1; d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)[:, None]
    cnt = np.bincount(key, minlength=m)[:, None]; Q = np.stack([np.bincount(key, P[:, i], m) for i in range(3)], 1) / cnt; W = (np.bincount(key, w, m) / cnt[:, 0])[:, None]; edge = np.zeros(m, bool); se = np.sort(np.stack([a, b], 1), 1); u, c = np.unique(se, axis=0, return_counts=True); edge[u[c == 1].ravel()] = True; W[edge] = 0; Q0 = Q.copy()
    nn = view.vnormals(P, F); N0 = np.stack([np.bincount(key, nn[:, i], m) for i in range(3)], 1); N0 /= np.maximum(np.linalg.norm(N0, axis=1, keepdims=True), 1e-9)
    up = lambda A0, lim: N0 * np.maximum(((A0 - Q) * N0).sum(1, keepdims=True) - lim, 0)
    for _ in range(50): Q = Q + W * .6 * (A @ Q / d - Q); Q += up(Q0, .010)          # small bumps go (the cloth is thick enough to sink in by a centimetre) ...
    Q1 = Q.copy()
    for _ in range(it): Q = Q + W * .6 * (A @ Q / d - Q); Q += up(Q1, 0)              # ... and between the heights it is stretched
    p['P'] = Q[key]; p['N'] = view.vnormals(p['P'], F)


_skirt = cloth.skirt
def skirt(*a, **k): return _skirt(*a, **{**k, 'folds': k.get('folds', .012) * .6})      # softer folds than on the standing guests: they are bent and have fewer triangles
_cape = cloth.cape
def cape(g, k, X, isbody, paint_rect, add):
    if not getattr(g, 'capeall', False): return _cape(g, k, X, isbody, paint_rect, add)
    T = g.T; arms = np.zeros(len(X), bool)
    for n in ('handL', 'handR'): arms[np.unique(T.F[T.fname == n])] = True
    up = (isbody & ((np.abs(X[:, 0]) < 21) & (X[:, 1] > 88) | (np.abs(X[:, 0]) >= 21) & (X[:, 1] > 60))) | arms | (g.isHead & (X[:, 1] < 146)); W = g.W[:, [IX[n + s] for n in ('arm', 'arm2', 'fore', 'fore2', 'hand') for s in 'LR']].sum(1); up &= (np.abs(X[:, 0]) < 21) | (W > .3) | (X[:, 1] > 120)
    B = g.Y[up]; from rigpose import part
    R = part(g.P.R[g.P.ix['spine01']], .8); o = g.P.p[g.P.ix['neck01']] - g.o; B = R.inv().apply(B - o); q = lambda y, d: B[np.abs(B[:, 1] - y) < d][:, [0, 2]].mean(0)
    P, N, uv, F, V = _skirt(B, k.get('up', .015), -k.get('len', .42), q(0, .03) * .5 + q(-.16, .04) * .5, gap=.012, flare=.02, folds=.013, nf=7, seed=g.c['seed'], open_=k.get('open', .12), lap=.7, twist=.05, top=.004, nh=30); P = R.apply(P) + o; N = R.apply(N); L = k.get('len', .42) + k.get('up', .015); paint_rect(cloth.CHEST, k['col'], k.get('stripe'), k.get('period', .2), k.get('duty', .8), L, g.c['seed']); add(P, N, uv, F, cloth.CHEST)
    y = R.inv().apply(g.Y - o)[:, 1]; under = (up | arms) & (y < k.get('up', .015) - .07) & (y > -k.get('len', .42) + .07); g.sv = np.maximum(g.sv, np.where(under, 9., -9.))          # nobody sees the arms


# ------------------------------------------------------------------ weights
def onehot(n, i, total): w = np.zeros((n, total), np.float32); w[:, i] = 1; return w
def hairs(P, g, total):
    """hair goes with the head; what hangs down over the neck and the back goes over to the chest"""
    y = P[:, 1]; n = g.neck[1]; a = ss(y, n - .02, n + .055); b = ss(y, n - .16, n - .03); w = np.zeros((len(P), total), np.float32); w[:, IX['head']] = a; w[:, IX['neck']] = (1 - a) * b; w[:, IX['chest']] = (1 - a) * (1 - b); return w


def skirt_grid(p):
    """(rows, columns + 1, 3) grid of a part made by cloth.skirt()"""
    return p['P'].reshape(-1, 97, 3)


def rig_skirt(g, p, first, open_):
    """rest places of the helper bones of a skirt and the weights of its vertices"""
    G = skirt_grid(p); n = len(G) - 2; row = np.concatenate([[0], np.linspace(0, 1, n), [1]]); T = np.repeat(row[:, None], 97, 1); A = (np.arange(97) / 96 * 2 * np.pi + open_)[None].repeat(len(G), 0); J = []
    for t in TS[1:]:
        i = 1 + t * (n - 1); a = int(min(i, n - 1)); f = i - a; ring = G[a] * (1 - f) + G[min(a + 1, n)] * f
        for k in range(COLS): q = ((k / COLS * 2 * np.pi - open_) % (2 * np.pi)) / (2 * np.pi) * 96; b = int(q); J.append(ring[b] * (1 - q + b) + ring[min(b + 1, 96)] * (q - b))
    return np.array(J), skirt_weights(T.ravel(), A.ravel(), first)


def skirt_weights(t, a, first):
    m = len(t); w = np.zeros((m, first + (len(TS) - 1) * COLS), np.float32); r = np.clip(np.searchsorted(TS, t, 'right') - 1, 0, len(TS) - 2); f = np.clip((t - np.array(TS)[r]) / (np.array(TS)[r + 1] - np.array(TS)[r]), 0, 1); c = (a % (2 * np.pi)) / (2 * np.pi) * COLS; k = np.floor(c).astype(int); h = c - k; i = np.arange(m)
    for dr, wr in ((0, 1 - f), (1, f)):
        for dc, wc in ((0, 1 - h), (1, h)):
            q = r + dr; j = np.where(q == 0, IX['pelvis'], first + (q - 1) * COLS + (k + dc) % COLS); np.add.at(w, (i, j), wr * wc)
    return w


def leg_radii(g, rows):
    """how far cloth and flesh reach out from the axis of a leg at the heights of the helper bones (rest pose)"""
    P = g.P; o = []
    for y in rows:
        r = []
        for sd in 'LR':
            H, K, A = (P.p[P.ix[n + '.' + sd]] - g.o for n in ('upperleg01', 'lowerleg01', 'foot')); a, b = (H, K) if y > K[1] else (K, A); c = a + (b - a) * (a[1] - y) / (a[1] - b[1]); w = g.W[:, [IX[n + sd] for n in ('thigh', 'thigh2', 'shin', 'foot')]].sum(1); m = (np.abs(g.Y0[:, 1] - y) < .02) & (w > .6); d = np.linalg.norm(g.Y0[m][:, [0, 2]] - c[[0, 2]], axis=1); r.append(np.percentile(d, 85) if m.any() else .06)
        o.append(float(np.mean(r)))
    return o


# ------------------------------------------------------------------ last steps, after finish.py
def finish_walk(g, tris=(5600, 1300)):
    T, rng, c = g.T, g.rng, g.c; Y, N = g.Y, g.N; slots = c['slots']; at = lambda who: np.array(SLOT[slots.get(who, slots['body'])], float); cv = g.cv
    occ = [(Y, T.F)] + g.occl + [(p['P'], p['F']) for p in g.parts if p.get('eye')]; tr = view.Tracer([p for p, f in occ], [f for p, f in occ])
    # helper bones
    first = NB; J = [g.P.p[g.P.ix[b[2]]] - g.o for b in motion.B]; info = {}; sk = [p for p in g.parts if p.get('tag') == 'skirt']
    if sk:
        op = .10 if c.get('robe') else .45; R, w = rig_skirt(g, sk[0], first, op); sk[0]['W'] = w; info['skirt'] = dict(first=first, rows=len(TS) - 1, cols=COLS, r=[round(x, 4) for x in leg_radii(g, [R[i * COLS:(i + 1) * COLS, 1].mean() for i in range(len(TS) - 1)])]); J += list(R); first += len(R); y0, y1 = skirt_grid(sk[0])[1][:, 1].mean(), skirt_grid(sk[0])[-2][:, 1].mean()
    if any(p.get('tag') in ('cape', 'scarf') for p in g.parts): info['hem'] = first; J.append(g.P.p[g.P.ix['neck01']] - g.o + [0, -.06, 0]); first += 1
    total = first; full = lambda w: np.concatenate([w, np.zeros((len(w), total - w.shape[1]), np.float32)], 1)
    # bones of a part. Grown clothes know their place on the body by their texture coordinates
    body = np.nonzero(np.isin(T.fname, ('body',)))[0]; wi = np.unique(T.WF[body]); kd = cKDTree(T.wuv[wi]); WV = full(g.W[T.vi])
    def grown(uv): e, j = kd.query(uv, 3); q = 1 / (e + .05); q /= q.sum(1, keepdims=True); return (WV[wi[j]] * q[..., None]).sum(1)
    def weights(p):
        t = p.get('tag')
        if t == 'grown': return grown(p['UV'])
        if t == 'skirt': return full(p['W'])
        if t == 'belt': return full(onehot(len(p['P']), IX['pelvis'], NB))
        if t == 'end': a = np.arctan2(p['P'][:, 0], p['P'][:, 2]); return full(skirt_weights(np.clip((y0 - p['P'][:, 1]) / (y0 - y1), 0, 1), a, NB))
        if t in ('slipL', 'slipR'): sd = t[-1]; f = J[IX['foot' + sd]]; u = J[IX['toes' + sd]] - f; u = u * [1, 0, 1]; l = np.linalg.norm(u); q = ((p['P'] - f) @ u) / l; a = ss(q, l - .012, l + .030); w = np.zeros((len(q), total), np.float32); w[:, IX['foot' + sd]] = 1 - a; w[:, IX['toes' + sd]] = a; return w
        if t in ('cape', 'scarf'):                      # shoulders carry it, the lower edge follows a little late
            y = p['P'][:, 1]; top = g.neck[1]; a = ss(top - y, .10, .50); q = np.abs(p['P'][:, 0]); s_ = ss(q, .08, .20) * (1 - a) * .45; w = np.zeros((len(y), total), np.float32); w[:, IX['chest']] = (1 - a) - s_; w[:, info['hem']] = a; w[np.arange(len(y)), np.where(p['P'][:, 0] > 0, IX['armL'], IX['armR'])] += s_; return w
        if t == 'hair': return hairs(p['P'], g, total)
        return full(onehot(len(p['P']), IX['head'], NB))
    # --- skin, without what clothes cover
    breathe = ss(cv.Vt[:, 1] * 100, 112, 124) * ss(cv.Vt[:, 1] * 100, 146, 134) * (np.abs(cv.Vt[:, 0]) < .2); Ys = Y - N * (.0024 * ss(g.sv, .0, .55))[:, None]; off = np.zeros((len(T.vi), 2)); off[:] = at('body'); off[np.unique(T.WF[T.fname == 'head'])] = at('head')
    low = c.get('cut', -9.); WF = T.WF[~(g.sv[T.F] > .5).all(1) & (Y[T.F][..., 1].max(1) > low)]; WF, P, Nn, uv, br, w, ov = meshio.compact(WF, Ys[T.vi], N[T.vi], T.wuv + off, breathe[T.vi], WV, T.wuv); C = np.ones((len(P), 4)); C[:, 3] = br; parts = [dict(P=P, N=Nn, UV=uv, F=WF, C=C, W=w, mat='person_skin')]
    if hasattr(g, 'suit_'):
        s = g.suit_; s['F'] = s['F'][s['P'][s['F']][..., 1].max(1) > low]; gone = ((g.sv > .5) & (g.sv > g.sv0 + .05))[T.vi][wi]; hid = gone[kd.query(s['UV'])[1]]; F, P, Nn, uv = meshio.compact(s['F'][~hid[s['F']].all(1)], s['P'], s['N'], s['UV'])                       # what the bathrobe hides stays at home
        s = None; o = finish.occlusion(tr, P, Nn, 40, rng, .35, .005); C = np.zeros((len(P), 4)); C[:, :3] = np.clip(.10 + .95 * o, 0, 1)[:, None]; parts.append(dict(P=P, N=Nn, UV=uv + at('suit' if 'suit' in slots else 'body'), F=F, C=C, W=grown(uv), mat='person_cloth', big=True))
    where = dict(grown='cloth', skirt='cloth', belt='cloth', end='cloth', cape='cape', scarf='scarf', slipL='slip', slipR='slip')
    for p in g.parts:
        w = weights(p); F, P, Nn, uv, C, w = meshio.compact(p['F'], p['P'], p['N'], p['UV'], p['C'], w); C = np.concatenate([C[:, :3], np.zeros((len(C), 1))], 1)
        if p.get('eye'): o = finish.occlusion(tr, P, Nn, 40, rng, .06, .0012); C[:, :3] *= (np.clip(o * 1.12, .05, 1) ** 1.6)[:, None]
        elif p['mat'] != 'person_eye': o = finish.occlusion(tr, P, Nn, 32, rng, .3, .004); C[:, :3] *= np.clip(.12 + .95 * o, 0, 1)[:, None]
        cap = p.get('cap'); t = p.get('tag'); cap = min(cap, 170) if cap and p['mat'] == 'person_eye' else cap; cap = {'grown': 1500, 'skirt': 1600, 'cape': 1500, 'belt': 160, 'end': 60}.get(t, cap); parts.append(dict(P=P, N=Nn, UV=uv + at(where.get(t, 'head')), F=F, C=C, W=w, mat=p['mat'], low=p.get('low', True), eye=p.get('eye'), cap=cap, tag=t, centre=p.get('centre')))
    # --- fewer triangles: the face counts more, the bones keep enough of them where they bend
    fc = g.tohead_t(np.array([[0, 154.2, 11.]]), cv.Vt[T.F[T.fname == 'head']].mean(1) * 100, g.Y0[T.F[T.fname == 'head']].mean(1))[0]
    def warp(P): d = P - fc; r = np.linalg.norm(d, axis=1); a = np.linspace(0, 3, 3000); m = 1 + 2.0 * (1 - ss(a, .085, .20)); G = np.concatenate([[0], np.cumsum((m[1:] + m[:-1]) / 2 * np.diff(a))]); return fc + d * (np.interp(r, a, G) / np.maximum(r, 1e-9))[:, None]
    pair = [[IX[n + s] for s in 'LR'] for n in ('clav', 'arm', 'arm2', 'fore', 'fore2', 'hand', 'thigh', 'thigh2', 'shin', 'foot', 'toes')] + [[IX[n]] for n in ('pelvis', 'spineA', 'spineB', 'chest', 'neck', 'head')]; jobs, who = [], []
    for lod in (0, 1):
        for i, p in enumerate(parts):
            if lod and p.get('low') is False or not lod and p.get('low') == 'only': continue
            n = len(p['F']); t = p.get('tag'); tgt = tris[lod] if i == 0 else (int(min(n, max(600, n * .18)) if lod == 0 else 260) if p.get('big') else n if lod == 0 and p.get('eye') else (36 if p.get('eye') else int(min(n, p.get('cap') or 800) if lod == 0 else max(40, min(n, p.get('cap') or 800) * .24)))); W = warp(p['P']); wn = .035 if lod == 0 else .02; A = [p['N'], p['UV'] / S]; ws = [wn] * 3 + [.35, .35]
            if i == 0 or p.get('big') or t == 'grown': A.append(np.stack([p['W'][:, q].sum(1) for q in pair], 1)); ws += [.03] * len(pair)
            jobs.append(dict(P=W, F=p['F'], target=tgt, A=np.concatenate(A, 1), w=ws, flags=['Prune'] if i == 0 else [])); who.append((lod, i))
    out = [[], []]
    for (lod, i), F in zip(who, meshio.simplify(jobs)):
        p = parts[i]
        if not len(F): continue
        F, P, Nn, uv, C, w = meshio.compact(F, p['P'], p['N'], p['UV'], p['C'], p['W'])
        if lod and p.get('big'): P = P + Nn * .0022
        if lod and p.get('eye'): P = p['centre'] + (P - p['centre']) * .965
        out[lod].append(dict(P=P, N=Nn, UV=uv / [AW, AH], F=F, C=C, W=w, mat=p['mat']))
    if g.cards:
        L = [[] for _ in range(6)]; o = 0
        for (P, Nn, uv, F, br), tag in zip(g.cards, g.ctag):
            lash = br < 0; a = finish.occlusion(tr, P, Nn, 16, rng, .2, .004); col = np.where(lash[:, None], np.array([.010, .007, .006]) * (1 if np.mean(g.hc) < .12 else 2.2), g.hc * 1.65 * np.abs(br)[:, None]) * (.25 + .8 * a)[:, None]
            for l, q in zip(L, (P, Nn, uv, F + o, np.concatenate([np.clip(col, 0, 1), np.ones((len(col), 1))], 1), hairs(P, g, total))): l.append(q)
            o += len(P)
        P, Nn, uv, F, C, w = map(np.concatenate, L); lash = C[:, 3] < 0; F = meshio.simplify([dict(P=warp(P), F=F, target=int(len(F) * g.c.get('locks', .45)), A=np.concatenate([Nn, uv * [.1, 1]], 1), w=[.035] * 3 + [.35, .35], flags=[])])[0]; F, P, Nn, uv, C, w = meshio.compact(F, P, Nn, uv, C, w); out[0].append(dict(P=P, N=Nn, UV=finish.lockuv(uv, S) / S, F=F, C=C, W=w, mat='person_hair', locks=True))
    r = g.rig(c.get('sole', .0 if not c.get('slip') else .018)); r['rest'] = np.array(J).round(5).ravel().tolist(); r.update(info); return dict(name=g.name, lod=out, rig=r, style=c.get('style', {}), tint=c.get('tint', (1, 1, 1)))


def make(cfg, force=False):
    p = CA + f"walk_{cfg['name']}.pkl"
    if os.path.exists(p) and not force: return pickle.load(open(p, 'rb'))
    t = time.time(); g = Walk(cfg).build(); o = finish_walk(g, cfg.get('tris', (4300, 1000) if cfg.get('robe') else (3600, 800) if cfg.get('swims') else (5400, 1300))); pickle.dump(o, open(p, 'wb')); print(cfg['name'], f'{time.time() - t:.0f} s', [sum(len(q['F']) for q in l) for l in o['lod']], [sum(len(q['P']) for q in l) for l in o['lod']], len(o['rig']['rest']) // 3, 'bones', flush=True); return o


# ------------------------------------------------------------------ pictures with the textures of the page
_tex = None
def textures():
    global _tex
    if _tex is None:
        import cv2; T = motion.ROOT + 'site/tex/people_'; a = cv2.imread(T + 'a.webp', -1); n = cv2.imread(T + 'n.jpg')[..., ::-1].astype(np.float32) / 255; o = cv2.imread(T + 'orm.jpg')[..., ::-1].astype(np.float32) / 255; l = cv2.imread(T + 'locks.webp', -1)
        _tex = dict(a=view.lin(a[..., 2::-1]), n=n, o=o, l=np.dstack([view.lin(l[..., 2::-1]), l[..., 3].astype(np.float32) / 255]))
    return _tex


def meshes(o, lod=0):
    """parts for motion.draw()"""
    t = textures(); M = []
    for p in o['lod'][lod]:
        k = dict(P=p['P'], W=p['W'], F=p['F'], N=p['N'], UV=p['UV'], C=p['C'][:, :3], albedo=(1, 1, 1))
        if p.get('locks'): M.append(dict(k, tex=t['l'], kind='hair', rough=.34, double=True, cut=.42, ghost=True))
        else: q = np.array(o['tint']) if p['mat'] == 'person_cloth' else 1; M.append(dict(k, C=k['C'] * q, tex=t['a'], nrm=t['n'], orm=t['o'], kind='skin' if p['mat'] == 'person_skin' else 'cloth'))
    return M


if __name__ == '__main__':
    import motion_cast; a = [x for x in sys.argv[1:] if x[0] != '-']
    for n, c in motion_cast.WALK.items():
        if not a or n in a: make(c, '-f' in sys.argv)
