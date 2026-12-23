"""Builds one person: morph -> pose -> hair, hat, swimwear -> occlusion -> textures of the slot -> two levels of detail."""
import numpy as np, cv2, time, mh, view, topo, skin, hair, eyes, meshio, cloth
from texel import *
from rigpose import Pose, E_
RIG = mh.Rig(); ES = 'expression/units/caucasian/'
r_ = topo.R_
EYE = (r_(664), r_(466), r_(100)); HAIRTILE = (r_(664), r_(572), r_(100), r_(150)); MOUTH = (r_(664), r_(728), r_(46), r_(34)); TEETH = (r_(716), r_(728), r_(48), r_(34))      # x, y, w, h in the slot (texels)
_cv = {}
def canvas(kind):
    if kind not in _cv: cv = skin.Canvas(topo.Topo(kind)); _cv[kind] = cv, hair.Head(cv)
    return _cv[kind]


# face variation: (target, negative, positive, spread)
VAR = [('nose/nose-hump', 'decr', 'incr', .35), ('nose/nose-scale-vert', 'decr', 'incr', .35), ('nose/nose-scale-horiz', 'decr', 'incr', .4), ('nose/nose-scale-depth', 'decr', 'incr', .35), ('nose/nose-point-width', 'decr', 'incr', .4), ('nose/nose-point', 'down', 'up', .35), ('nose/nose-curve', 'concave', 'convex', .3), ('nose/nose-width2', 'decr', 'incr', .35), ('nose/nose-base', 'down', 'up', .3),
       ('mouth/mouth-scale-horiz', 'decr', 'incr', .35), ('mouth/mouth-upperlip-volume', 'decr', 'incr', .45), ('mouth/mouth-lowerlip-volume', 'decr', 'incr', .4), ('mouth/mouth-trans', 'down', 'up', .25), ('mouth/mouth-cupidsbow', 'decr', 'incr', .4), ('chin/chin-width', 'decr', 'incr', .4), ('chin/chin-height', 'decr', 'incr', .35), ('chin/chin-prominent', 'decr', 'incr', .4), ('chin/chin-bones', 'decr', 'incr', .4), ('chin/chin-jaw-drop', 'decr', 'incr', .3),
       ('head/head-scale-horiz', 'decr', 'incr', .22), ('head/head-scale-vert', 'decr', 'incr', .22), ('head/head-fat', 'decr', 'incr', .3), ('forehead/forehead-trans', 'backward', 'forward', .35), ('forehead/forehead-temple', 'decr', 'incr', .3), ('eyebrows/eyebrows-trans', 'down', 'up', .3), ('neck/neck-scale-horiz', 'decr', 'incr', .15),
       ('LR:cheek/{s}-cheek-bones', 'decr', 'incr', .45), ('LR:cheek/{s}-cheek-volume', 'decr', 'incr', .4), ('LR:eyes/{s}-eye-height2', 'decr', 'incr', .35), ('LR:eyes/{s}-eye-eyefold', 'down', 'up', .35), ('LR:eyes/{s}-eye-corner2', 'down', 'up', .35), ('LR:eyes/{s}-eye-trans', 'in', 'out', .25), ('LR:ears/{s}-ear-wing', 'decr', 'incr', .4), ('LR:ears/{s}-ear-scale', 'decr', 'incr', .3)]


class Figure:
    def __init__(s, cfg):
        s.c = c = dict(cfg)
        if c.get('kind') == 'deck': c.setdefault('wet', .28)
        s.name = c['name']; s.kind = c.get('kind', 'bath'); s.cv, s.head = canvas(s.kind); s.T = s.cv.topo; s.rng = np.random.default_rng(c.get('seed', 1)); s.t0 = time.time(); s.male = c['gender'] > .5; s.parts = []      # extra opaque parts: dict(P N UV F C mat)
        s.cards = []; s.occl = []
        if s.male and s.kind == 'bath' and 'suit' not in c: c['suit'] = dict(type='shorts', col=[(.012, .018, .05), (.05, .012, .014), (.008, .045, .05), (.02, .02, .022)][c.get('seed', 0) % 4])

    def build(s):
        s.morph(); s.pose(); s.paint(); s.cover(); s.hat(); s.locks(); s.suit()
        if s.kind == 'deck': cloth.dress(s)
        s.face()
        if s.c.get('glasses'): s.glasses()
        return s

    # ---------------------------------------------------------------- shape
    def morph(s):
        c = s.c; w = dict(mh.macro(c['gender'], c['age'], c['weight'], c['muscle'], c.get('height', .5), c.get('prop', .6), c.get('race', (0, 0, 1)), c.get('cup', .5), c.get('firm', .5))); r = np.random.default_rng(c.get('face', c.get('seed', 1)) + 500); k = c.get('vary', 1.)
        for n, a, b, sd in VAR:
            v = np.clip(r.normal(0, sd * k), -2 * sd, 2 * sd); suf = b if v > 0 else a
            if n[:3] == 'LR:':
                for i in 'lr': w[n[3:].format(s=i) + '-' + suf] = abs(v) * (1 + r.normal(0, .12))
            else: w[n + '-' + suf] = abs(v)
        for n in ('eye-1', 'eye-3', 'nose-1', 'mouth-1', 'jaw-1', 'brown-1', 'cheek-1', 'ear-2'): w['asym/asym-' + n + '-' + 'lr'[r.integers(2)]] = r.uniform(0, .22)
        for n, v in c.get('shape', {}).items():
            for m in ([n.format(s=i) for i in 'lr'] if '{s}' in n else [n]): w[m] = w.get(m, 0) + v
        for n, v in c.get('expr', {}).items():
            for m in ([n.format(s=i) for i in ('left', 'right')] if '{s}' in n else [n]): w[ES + m] = v
        s.V = mh.morph(w); s.stature = s.V[:mh.NB, 1].max()
        if c.get('seal', 1.) > 0 and c.get('expr', {}).get('mouth-open', 0) < .05: s.seal(c.get('seal', 1.))
        return s

    def seal(s, k):
        """brings the lips together: the neutral MakeHuman mouth stands slightly open"""
        V = s.V; L = [l for l in eyes.rim_loops(None, s.T.f0[s.T.keep0]) if abs(V[l][:, 0].mean()) < .008][0]; i = int(np.argmin(V[L][:, 0])); L = np.roll(L, -i); j = int(np.argmax(V[L][:, 0])); a, b = L[:j + 1], np.concatenate([L[j:], L[:1]])[::-1]
        if V[a][:, 1].mean() < V[b][:, 1].mean(): a, b = b, a
        x = np.linspace(V[L][:, 0].min(), V[L][:, 0].max(), 60); up = np.interp(x, V[a][:, 0], V[a][:, 1]); lo = np.interp(x, V[b][:, 0], V[b][:, 1]); g = np.maximum(up - lo, 0) * k + .00025 * k; n = np.arange(mh.NB); P = V[n]; near = (np.abs(P[:, 0]) < x[-1] + .012) & (np.abs(P[:, 1] - up.mean()) < .03) & (P[:, 2] > V[L][:, 2].min() - .012); n = n[near]; P = V[n]; X = np.clip(P[:, 0], x[0], x[-1]); u, l, q = (np.interp(X, x, t) for t in (up, lo, g)); mid = (u + l) / 2; top = P[:, 1] > mid; onu, onl = np.isin(n, a), np.isin(n, b); top = np.where(onu, True, np.where(onl, False, top)); d = np.where(top, np.maximum(P[:, 1] - u, 0), np.maximum(l - P[:, 1], 0)); w = np.exp(-(d / .0065) ** 2) * np.exp(-(np.maximum(np.abs(P[:, 0]) - x[-1], 0) / .006) ** 2); V[n, 1] += np.where(top, -.5, .5) * q * w

    def pose(s):
        s.P = Pose(RIG, s.V); s.c['pose'](s.P, s); s.P.solve(); s.Vp = s.P.skin(s.V, RIG.W, s.c.get('dq', .65)); ix = s.P.ix; sh = (s.P.p[ix['upperarm01.L']] + s.P.p[ix['upperarm01.R']]) / 2
        if s.kind == 'bath': o = np.array([sh[0], sh[1] - s.c.get('sh', .12), sh[2]])
        else: o = np.array([s.P.p[0][0], s.Vp[:mh.NB, 1].min() if s.c.get('floor') is None else s.c['floor'], s.P.p[0][2]])
        o = o + s.c.get('off', (0, 0, 0)); s.o = o; s.Vp = s.Vp - o; s.Hr = s.P.R[ix['head']]; s.Hp = s.P.p[ix['head']] - o; s.Hh = s.P.h[ix['head']]; s.neck = s.P.p[ix['neck01']] - o; s.Y = s.T.S @ s.Vp; s.N = view.vnormals(s.Y, s.T.F); s.Y0, s.N0 = s.Y.copy(), s.N.copy(); return s

    def tohead(s, p): return s.Hr.apply(np.asarray(p, float) - s.Hh) + s.Hp                                 # rest pose -> posed, rigidly with the head

    # ---------------------------------------------------------------- paint
    def paint(s):
        c, cv, tm, rng = s.c, s.cv, s.cv.tm, s.rng; s.sk = sk = skin.paint(cv, c, rng); lay = []; (bc, bb), _ = skin.brows(cv, c, rng); st = c.get('hair'); hc = np.array(hair.COL['brown']); s.hairmask = np.zeros(len(cv.X), np.float32)
        if st:
            hc = np.array(hair.COL[st['col']] if isinstance(st['col'], str) else st['col']); s.fld = hair.Field(s.head, st)
            s.hairmask, j, D, _ = hair.paint(cv, s.fld, st, sk, rng); lay.append((skin.grow(cv, j, D, 1.0, rng, 1.0, .5, .12, jitter=.18), hc * 1.25))
        s.hc = hc; bcol = np.array(c['brow']['col']) if 'col' in c.get('brow', {}) else hc * (1.15 if hc.mean() < .1 else .72) + .003; lay.append(((bc, bb), bcol)); s.browcol = bcol
        b = c.get('beard')
        if b:
            bcl = np.array(hair.COL[b['col']]) if 'col' in b else hc; d = skin.beardmask(cv.X, b.get('style', 'full')); fl = hair.flow(cv.X, cv.nt, dict(flow='beard')); m = ss(d, -.25, .7) * cv.head
            if b.get('len', 0) > 0:                                                                     # grown beard: strands as on the scalp
                f2 = hair.Field(s.head, dict(flow='beard')); i = np.nonzero(m > 0)[0]; L = hair.lic(f2, cv.X[i], (.10, .22, .5), .8, 31); k = np.clip(np.abs(L[:, 2] + .4 * L[:, 1]) / .8, 0, 1) ** .6; a = m[i] * np.clip(b.get('dens', 1.) * (1.30 + .22 * L[:, 0] - .22 * (1 - k)), 0, 1); q = bcl * ((.45 + .55 * k) * np.clip(1 + .3 * L[:, 0], .3, 2))[:, None]; sk['c'][i] = sk['c'][i] * (1 - a[:, None]) + q * a[:, None]; sk['h'][i] += a * (.0006 * k + .00015 * L[:, 0]); sk['rough'][i] = sk['rough'][i] * (1 - a) + a * .42; s.hairmask[i] = np.maximum(s.hairmask[i], a); s.beard = f2
            lay.append((skin.grow(cv, m * b.get('dens', 1.) * .16, fl, .16 + .35 * (b.get('len', 0) > 0), rng, .85, b.get('alpha', .5), .1, 3, jitter=.3), bcl * 1.1)); w = (m * .30 * b.get('shadow', 1.))[:, None]; sk['c'] = sk['c'] * (1 - w) + w * (bcl * .6 + sk['c'] * np.array([.42, .47, .55]))
        if c.get('chest'):                                                                              # body hair: at 2 mm per texel single hairs would look like scratches, so it is a soft, streaky darkening
            x, y, z = cv.X.T; d = (ga(np.abs(x), 0, 8.0) * ga(y, 125, 7) + .6 * ga(np.abs(x), 0, 1.8) * ga(y, 108, 14)) * (z > 6) * cv.body * c['chest']; q = np.clip(.55 + .45 * noise(cv.X * .01 * np.array([1, .38, 1]), .0046, 2, 91), 0, 1); w = np.clip(d * (.10 + .30 * q), 0, .45)[:, None]; sk['c'] = sk['c'] * (1 - w) + w * (hc * 1.4 + sk['c'] * .30)
        ex = np.array([13.1, -12.4, 18.4]) / 25.7; q = (cv.X - [35.3, 120.8, 2.0]) @ ex; w = ss(np.abs(q - 22.3), .95, .70) * (cv.X[:, 0] > 30) * (cv.body | cv.hand) * (c.get('band', 1) > 0)      # the bath's wristband
        sk['c'] = sk['c'] * (1 - w[:, None]) + w[:, None] * np.array([.012, .085, .33]) * (.9 + .2 * ga(q, 22.3, .5))[:, None]; sk['h'] = sk['h'] + .0011 * w; sk['rough'] = sk['rough'] * (1 - w) + .38 * w; s.wristband = w
        img = tm.image(sk['c']); h = tm.image(sk['h'])
        for (a, b_), col in lay: img = img * (1 - a[..., None]) + a[..., None] * np.asarray(col) * b_[..., None]; h = h + .00010 * a * b_
        s.img, s.himg = img, h; s.trn = np.zeros(len(cv.X)); return s

    # ---------------------------------------------------------------- hair cap, hat
    def cover(s):
        st = s.c.get('hair'); X = s.cv.Vt * 100; hd = np.zeros(len(X), bool); hd[np.unique(s.T.F[s.T.fname == 'head'])] = True; s.isHead = hd
        if st:
            d = np.where(hd, hair.hairline(X, **st.get('line', {})), -9); vol = st.get('vol', .42) * (.4 if st.get('hidden') else 1); x, y, z = X.T; t = vol * ss(d, -.15, 1.7) * (1 + st.get('top', .25) * ss(y, 161, 166) + st.get('back', .0) * ss(-z, -1, 4) * ss(y, 151, 156)); lk = s.cv.tm.image(s.sk['lock']); q = np.zeros(len(X)); q[s.T.vi] = lk[np.clip(s.T.wuv[:, 1].astype(int), 0, s.T.H - 1), np.clip(s.T.wuv[:, 0].astype(int), 0, s.T.W - 1)]; t = t + st.get('chunk', .10) * (q - .5) * ss(d, .1, 1.2); s.Y = s.Y + s.N0 * (np.maximum(t, 0) * .01)[:, None]; s.capth = t
        b = s.c.get('beard')
        if b and b.get('len', 0) > 0: d = np.where(hd, skin.beardmask(X, b.get('style', 'full')), -9); s.Y = s.Y + s.N0 * (b['len'] * ss(d, -.2, 1.1) * .01)[:, None]
        s.N = view.vnormals(s.Y, s.T.F); s.carry = hair.Carrier(s.head, s.Y0, s.N0); return s

    # ---------------------------------------------------------------- locks
    def locks(s):
        st = s.c.get('hair')
        if not st or st.get('noribbons'): return s
        rng = s.rng; X = s.cv.X; d = hair.hairline(X, **st.get('line', {})) * s.cv.head + (~s.cv.head) * -9; vol = st.get('vol', .42); fl = st['flow']; area = s.cv.dens ** 2; hid = st.get('hidden')
        def roots(w, n): w = np.clip(w, 0, None) * area; return X[rng.choice(len(X), n, p=w / w.sum())]
        def put(P, L, k, w, h0, h1, tip, var=None, taper=.35, roll=16, lift=2.0, v1=1.):
            n = len(P); Q = hair.walk(s.fld, P, L, k); t = np.linspace(0, 1, k); H = (np.asarray(h0)[..., None] * (1 - t) + np.asarray(h1)[..., None] * t if np.ndim(h0) or np.ndim(h1) else h0 * (1 - t) + h1 * t) + np.asarray(tip)[..., None] * t ** lift
            G, Nn = s.carry(Q + (Q - hair.O) / np.linalg.norm(Q - hair.O, axis=2, keepdims=True) * np.broadcast_to(H, Q.shape[:2])[..., None]); ok = ~np.isnan(G).any((1, 2)); wd = (np.broadcast_to(np.asarray(w)[..., None], (n, k)) * (1 - taper * t ** 2)) * .01; var = rng.integers(0, 10, n) if var is None else var; s.cards.append(hair.ribbons(G[ok], Nn[ok], wd[ok], var[ok], rng, roll, v1=v1))
        x, y, z = X.T; nape = ss(-z, -4, 1) * (y < 153); front = (z > 8) * 1.
        if fl == 'crown' and not hid:
            L0 = st.get('short', 2.6); n = int(st.get('n', 190) * 1.55); P = roots((d > .15) * (1 + .8 * (y > 160)), n); L = rng.uniform(.65, 1.25, n) * L0 * np.where(P[:, 1] < 156, .65, 1.); put(P, L, 4, rng.uniform(.38, .75, n), .02, vol * .95, rng.uniform(.10, .55, n) * st.get('spike', 1.), taper=.5, roll=26)
            nf = 26 if st.get('line', {}).get('recede') else 84; P = roots(ss(d, -.05, .15) * ss(d, .75, .45) * (.35 + front), nf); put(P, rng.uniform(1.4, 2.6, nf) * st.get('fringe', .55 if nf < 60 else 1.), 4, rng.uniform(.28, .55, nf), .02, .12, rng.uniform(.03, .30, nf), taper=.5, roll=22)
        elif fl in ('back', 'tie', 'part') and not hid:
            n = int(st.get('n', 95) * 1.7); P = roots((d > .2) * 1., n); put(P, rng.uniform(4, 8, n) * st.get('long', 1.), 7, rng.uniform(.5, .95, n), vol * .8, vol + .05, rng.uniform(-.02, .16, n), roll=12)
            P = roots(ss(d, -.05, .12) * ss(d, .6, .35) * (.25 + front), 80); put(P, rng.uniform(3, 6.5, 80), 6, rng.uniform(.28, .6, 80), .02, vol + .06, rng.uniform(-.02, .12, 80), roll=14)
        if fl in ('back', 'crown', 'part') or hid:                                                       # ends at the nape and beside the ears
            f2 = hair.Field(s.head, dict(flow='down')); keep, s.fld = s.fld, f2; hl = st.get('line', {}); m = 34 if not s.male or hid else 26; dn = d if not hid else np.minimum(-(s.hatline(X)) + .35, d + .25); w = ss(dn, -.1, .2) * ss(dn, 1.1, .6) * (nape + .35 * ss(np.abs(x), 6.2, 7) * (z > 6.6) * (z < 9.5) + (.5 * (z < 3.2) * (y < 155) if hid else 0)); P = roots(w, m); put(P, rng.uniform(1.2, 2.6, m) * st.get('nape', 1.), 5, rng.uniform(.3, .6, m), .05 if not hid else .0, .10, rng.uniform(0, .22, m), taper=.55, roll=24); s.fld = keep
        if fl == 'tie' and not hid:                                                                      # wisps that slipped out
            f2 = hair.Field(s.head, dict(flow='down')); keep, s.fld = s.fld, f2; P = roots(ss(d, -.1, .1) * ss(d, .5, .3) * (.5 * nape + 1. * ((z > 6.6) & (z < 8.8) & (y < 159))), 16); put(P, rng.uniform(1.5, 4.5, 16), 6, rng.uniform(.18, .36, 16), .02, .12, rng.uniform(.05, .35, 16), taper=.6, roll=30); s.fld = keep
        if st.get('bun'): s.bun(st)
        if st.get('pony'): s.pony(st)
        if st.get('hang'): s.hang(st)
        return s

    def tile(s, uv, box, turns=1., per=.10):
        """texture coordinates of tubes (x around, y metres along) inside a slot tile that is mirrored back and forth"""
        x0, y0, w, h = box; f = lambda a: 1 - np.abs((a % 2) - 1); return np.stack([x0 + 2 + f(uv[:, 0] * turns * 2) * (w - 4), y0 + 2 + f(uv[:, 1] / per) * (h - 4)], 1)

    def solid(s, P, N, UV, F, mat, C=None, w=1., low=True):
        s.parts.append(dict(P=P, N=N, UV=UV, F=F, mat=mat, C=np.ones((len(P), 3)) if C is None else C, hw=w, low=low))

    def bun(s, st):
        b = st['bun']; Q = np.array(st['tie'], float); G, n = s.carry(s.head.on(Q[None])); c, n = G[0], n[0]; r = b.get('r', 2.6) * .01; tr = r * .52; up = np.array([0, 1., 0]); u = up - n * n[1]; u /= np.linalg.norm(u); v = np.cross(n, u); a = np.linspace(0, 2 * np.pi * b.get('turns', 1.75), 30); t = a / a[-1]; R = r * (1 - .62 * t ** 1.2); C = c + n * (tr * .55 + t * r * .62)[:, None] + (np.cos(a) * R)[:, None] * u + (np.sin(a) * R)[:, None] * v; C += s.rng.normal(0, .0006, C.shape); rr = tr * (1 - .25 * t) * (1 + .10 * np.sin(a * 5)); rr[0] *= .4; rr[-1] *= .3
        P, N, UV, F = hair.tube(C, rr, 9, n); s.solid(P, N, s.tile(UV, HAIRTILE, 1., .07), F, 'person_skin', low=True); s.occl.append((P, F))
        m = 14; k = 6; an = s.rng.uniform(0, 2 * np.pi, m); tt = np.linspace(0, 1, k); A = an[:, None] + tt[None] * s.rng.uniform(.8, 1.8, m)[:, None]; RR = (r + tr * .7) * (1 + s.rng.uniform(-.1, .15, m)[:, None] * tt[None]); C2 = c + n * (tr * s.rng.uniform(.3, 2.2, m))[:, None, None] * .8 + np.cos(A)[..., None] * RR[..., None] * u + np.sin(A)[..., None] * RR[..., None] * v; s.cards.append(hair.ribbons(C2, hair.nrm(C2 - c), np.full((m, k), .005), s.rng.integers(0, 10, m), s.rng, 25))

    def chain(s, p, d, L, k, rad, stiff=.55, clear=.7):
        """centre line of hanging hair: leaves at p along d, falls, and rests on neck, shoulders and back"""
        from scipy.spatial import cKDTree
        if not hasattr(s, 'kd'): s.kd = cKDTree(s.Y0[::2]); s.kn = s.N0[::2]
        C = [np.asarray(p, float)]; d = np.asarray(d, float); st = L / (k - 1)
        for i in range(k - 1):
            d = d * stiff + np.array([0, -1., 0]) * (1 - stiff); d /= np.linalg.norm(d); q = C[-1] + d * st
            for _ in range(3):
                e, j = s.kd.query(q, 6); w = 1 / (e + 1e-4); n = (s.kn[j] * w[:, None]).sum(0); n /= np.linalg.norm(n); h = ((q - s.Y0[::2][j]) @ n * w).sum() / w.sum(); need = rad * clear * (1 - .5 * i / k)
                if h < need: q = q + n * (need - h)
            d = q - C[-1]; d /= np.linalg.norm(d); C.append(C[-1] + d * st)
        return np.array(C)

    def pony(s, st):
        b = st['pony']; Q = np.array(st['tie'], float); G, n = s.carry(s.head.on(Q[None])); c, n = G[0], n[0]; L = b.get('len', 24) * .01; r = b.get('r', 1.7) * .01; k = 14; C = s.chain(c + n * .004, n * .8 + [0, .15, 0], L, k, r); t = np.linspace(0, 1, k); rr = r * np.interp(t, [0, .05, .15, .5, .85, 1], [.55, .62, .95, 1., .62, .12]); P, N, UV, F = hair.tube(C, rr, 9, [1, 0, 0], .82); s.solid(P, N, s.tile(UV, HAIRTILE, 1., .13), F, 'person_skin'); s.occl.append((P, F))
        m = 30; a = s.rng.uniform(0, 2 * np.pi, m); T = hair.nrm(np.gradient(C, axis=0)); U = hair.nrm(np.cross(T, [0, 0, 1.]) + 1e-6); W = np.cross(T, U); D = np.cos(a)[:, None, None] * U + np.sin(a)[:, None, None] * W; j0 = s.rng.integers(1, 6, m); kk = 7; out, nn = [], []
        for i in range(m): idx = np.clip(np.linspace(j0[i], min(j0[i] + s.rng.uniform(6, 9), k - 1 + .0), kk), 0, k - 1); f = lambda A: np.stack([np.interp(idx, np.arange(k), A[:, q]) for q in range(3)], 1); o = f(D[i]); rq = np.interp(idx, np.arange(k), rr); out.append(f(C) + o * (rq * 1.02 + .0015 + .004 * s.rng.random() * np.linspace(0, 1, kk) ** 2)[:, None] - np.array([0, 1, 0]) * .012 * np.linspace(0, 1, kk)[:, None] ** 2); nn.append(o)
        s.cards.append(hair.ribbons(np.array(out), np.array(nn), np.full((m, kk), .0075) * (1 - .4 * np.linspace(0, 1, kk) ** 2), s.rng.integers(0, 10, m), s.rng, 14))

    def hang(s, st):
        """wet long hair that falls from the lower edge of the scalp on neck, shoulders and back"""
        b = st['hang']; m = b.get('n', 46); rng = s.rng; a = np.linspace(-1, 1, m) + rng.uniform(-.02, .02, m); ang = np.radians(180 + a * b.get('wide', 92)); L = rng.uniform(.75, 1.1, m) * b.get('len', 26) * .01; P = []
        for q in ang: y = np.interp(abs(np.degrees(q) - 180), [0, 40, 70, 92, 110], [153.5, 154.0, 155.5, 157.8, 158.2]); P.append([np.sin(q) * 9, y, 5.3 + np.cos(q) * 9])
        P = np.array(P); P = s.head.on(P, st.get('vol', .42) + .05); G, n = s.carry(P); k = 10; C = np.stack([s.chain(G[i], n[i] * .25 + [0, -.8, -.12], L[i], k, .0065 + .004 * (i % 3), .45, .9) for i in range(m)]); C = np.concatenate([(G - (G - s.carry(s.head.on(P + [0, 3., 0], st.get('vol', .42) + .02))[0]))[:, None], C], 1); N2 = np.repeat(n[:, None], k + 1, 1)
        from scipy.spatial import cKDTree
        i3, k3 = np.arange(0, m, 3), np.linspace(0, k, 4).round().astype(int); self_ = hair.ribbons(C[i3][:, k3], hair.nrm(s.kn[s.kd.query(C[i3][:, k3].reshape(-1, 3), 4)[1]].sum(1)).reshape(len(i3), 4, 3), np.full((len(i3), 4), .040) * [1, 1, .9, .55], np.zeros(len(i3), int), rng, 4); x_, y_, w_, h_ = HAIRTILE; s.parts.append(dict(P=self_[0], N=self_[1], UV=np.stack([x_ + 3 + (self_[2][:, 0] % 1.0001) * (w_ - 6), y_ + 3 + self_[2][:, 1] * (h_ - 6)], 1), F=self_[3], mat='person_skin', C=np.ones((len(self_[0]), 3)), hw=.6, low='only'))
        e, j = s.kd.query(C.reshape(-1, 3), 4); N2 = hair.nrm(s.kn[j].sum(1)).reshape(C.shape) * .8 + N2 * .2; t = np.linspace(0, 1, k + 1); s.cards.append(hair.ribbons(C, hair.nrm(N2), rng.uniform(.012, .020, m)[:, None] * (1 - .45 * t ** 2), rng.integers(0, 10, m), rng, 9)); C2 = C + rng.normal(0, .003, C.shape) + N2 * .003; q = rng.random(m) < .55; s.cards.append(hair.ribbons(C2[q], hair.nrm(N2[q]), rng.uniform(.006, .012, q.sum())[:, None] * (1 - .5 * t ** 2), rng.integers(0, 10, q.sum()), rng, 16))

    def hatline(s, X): return X[:, 1] - 157.2

    # ---------------------------------------------------------------- swimwear
    def suit(s):
        k = s.c.get('suit'); s.suitF = None; X = s.cv.Vt * 100
        if not k: s.sv = np.full(len(X), -9.); s.bald(); return s
        cut = lambda q: suitmask(q, k) ; body = np.zeros(len(X), bool); body[np.unique(s.T.F[s.T.fname == 'body'])] = True; sv = np.where(body, cut(X), -9.); s.sv = sv; fat = np.clip(s.c['weight'] - .4, 0, .6) * 1.4; s.Y = s.Y + s.N * ((.16 * fat * ga(sv, -.9, .7) - .10 * ga(sv, 0, .5)) * .01 * body)[:, None]
        # paint
        t = cut(s.cv.X) * s.cv.body + (~s.cv.body) * -9; a = ss(t, -.32, -.05); X_ = s.cv.X; P = X_ * .01; col = np.array(k.get('col', (.02, .03, .10))); c = np.repeat(col[None], len(P), 0)
        if k.get('trim') is not None: q = ss(t, k.get('trimw', .8) + .14, k.get('trimw', .8) - .14)[:, None]; c = c * (1 - q) + q * np.array(k['trim'])
        if k.get('stripe') is not None: q = np.sin(X_[:, 1 if k.get('dir', 'h') == 'h' else 0] * 2 * np.pi / k.get('period', 3.)); c = np.where((q > k.get('duty', 0.))[:, None] & (t > .8)[:, None], np.array(k['stripe']), c)
        if k.get('print') is not None: q = noise(P, .034, 2, s.c.get('seed', 1) + 70); c = np.where((q > .16)[:, None], np.array(k['print']), c); q = noise(P, .021, 2, s.c.get('seed', 1) + 90); c = np.where((q > .33)[:, None], np.array(k.get('print2', k['print'])), c)
        c = c * (1 + .10 * noise(P, .012, 2, 71) + .06 * noise(P, .0022, 1, 72))[:, None]; img = s.cv.tm.image(c); A = s.cv.tm.image(a)[..., None]; s.img = s.img * (1 - A) + img * A; h = .00030 * noise(P * np.array([1, .35, 1]), .016, 2, 73) * k.get('fold', 1.) + .00006 * noise(P, .0024, 1, 74) - .0004 * ga(t, .55, .10); s.himg = s.himg * (1 - A[..., 0]) + s.cv.tm.image(h) * A[..., 0]; s.sk['rough'] = s.sk['rough'] * (1 - a) + a * (k.get('rough', .56 if s.kind == 'bath' else .70) + .05 * noise(P, .02, 2, 75)); s.notskin = a
        # geometry: cut along the hem, pushed out, with a thin edge
        T = s.T; wf = T.WF[T.fname == 'body']; sw = sv[T.vi]; F, (Pc, Nc, uv, X2), edge = meshio.clip(wf, sw, [s.Y[T.vi], s.N[T.vi], T.wuv, X[T.vi]]); F, Pc, Nc, uv, X2, idx = meshio.compact(F, Pc, Nc, uv, X2, np.arange(len(Pc))); mp = np.full(int(idx.max()) + 1, -1); mp[idx] = np.arange(len(idx)); edge = mp[edge]
        th = np.full(len(Pc), k.get('gap', .15)); x, y, z = X2.T
        if k['type'] == 'shorts': q = ss(y, 97, 66); th = .25 + 1.5 * q + (.35 + .75 * q) * np.clip(noise(X2 * np.array([.01, .003, .01]), .05, 2, 76) * 1.8, -.8, 1.2); th = np.maximum(th, .2)
        Pn = Pc + hair.nrm(Nc) * (th * .01)[:, None]
        if not s.male:                                                                                 # cloth bridges the cleavage
            from scipy.spatial import cKDTree
            w = (ga(x, 0, 6.5) * ga(y, 122.5, 5.5) * (z > 5))[:, None]; kd = cKDTree(Pn); 
            if w.max() > .1:
                e, j = kd.query(Pn, 10)
                for _ in range(26): Pn = Pn + w * .8 * (Pn[j].mean(1) - Pn)
                Pn = Pn + hair.nrm(Nc) * (w * .0025)
        nv = len(Pn); u = np.unique(edge); m2 = np.full(nv, -1); m2[u] = np.arange(len(u)); Pi = Pc[u] - hair.nrm(Nc[u]) * .0012; a_, b_ = edge.T; F2 = np.concatenate([F, np.stack([a_, m2[a_] + nv, m2[b_] + nv], 1), np.stack([a_, m2[b_] + nv, b_], 1)]); Pa = np.concatenate([Pn, Pi]); Na = view.vnormals(Pa, F2); g = F2[:, :]; nn = np.cross(Pa[g[:, 1]] - Pa[g[:, 0]], Pa[g[:, 2]] - Pa[g[:, 0]])
        s.suitcover = sv; s.suit_ = dict(P=Pa, N=Na, UV=np.concatenate([uv, uv[u]]), F=F2, mat='person_cloth', C=np.ones((len(Pa), 3)), hw=0., low=True, big=True); s.N = view.vnormals(s.Y, T.F); s.bald(); return s

    def bald(s):
        """the scalp under a hat is never seen"""
        if getattr(s, 'underhat', False): X = s.cv.Vt * 100; s.sv = np.maximum(s.sv, np.where(s.isHead & (s.hatline(X) > .9) & (np.abs(X[:, 0]) < 7.9), 9., -9.))

    # ---------------------------------------------------------------- eyes, lashes, mouth
    def face(s):
        g0 = np.array(s.c.get('gaze', (0, 0)), float); rng = s.rng; img, rgh = eyes.paint_eye(EYE[2], s.c.get('eye', 'brown'), rng, s.c.get('pupil', .48), .25 + .25 * np.clip((s.c['age'] - 40) / 30, 0, 1)); x, y, n = EYE; s.img[y:y + n, x:x + n] = img; s.eyer = rgh
        for sd in 'lr':
            p = s.V[eyes.HE[sd]]; C0 = (p.min(0) + p.max(0)) / 2; g = s.Hr.apply(E_(-g0[1], g0[0] + (-1.6 if sd == 'l' else 1.6)).apply([0, 0, 1.])); P, N, F, uv, C, R = eyes.ball(s.V, sd, [0, 0, 1], EYE, s.T.W, 12); Rg = E_(-g0[1], g0[0] + (-1.6 if sd == 'l' else 1.6)); P = s.tohead(Rg.apply(P - C) + C); N = s.Hr.apply(Rg.apply(N)); s.parts.append(dict(P=P, N=N, UV=uv, F=F, mat='person_eye', C=np.ones((len(P), 3)), hw=1., low=s.c.get('expr', {}).get('eye-{s}-closure', 0) < .6, eye=True, centre=s.tohead(C)))
        # upper lashes as one strip per eye
        loops = [l for l in eyes.rim_loops(None, s.T.Q)]
        for sd in 'lr':
            q = mh.load_base(); q = q['f'][q['g'] == f'helper-{sd}-eyelashes-2']; a, b = strip_rows(q, s.Vp); lid = np.concatenate([s.Y[l] for l in loops]); d = lambda r: np.min(np.linalg.norm(s.Vp[r][:, None] - lid[None], axis=2), 1).mean(); (a, b) = (a, b) if d(a) < d(b) else (b, a); k = np.linspace(0, len(a) - 1, 7).round().astype(int); P = np.concatenate([s.Vp[a[k]], s.Vp[a[k]] + (s.Vp[b[k]] - s.Vp[a[k]]) * (1.0 if not s.male else .8)]); t = np.linspace(0, 1, 7); UV = np.concatenate([np.stack([t, 0 * t], 1), np.stack([t, 0 * t + 1], 1)]) + [100, 0]; i = np.arange(6); F = np.concatenate([np.stack([i, i + 1, i + 8], 1), np.stack([i, i + 8, i + 7], 1)]); N = np.repeat(s.Hr.apply([[0, .3, 1.]]), 14, 0); s.cards.append((P, N, UV, F, np.full(14, -1.)))
        # dark plug behind the lips; teeth when the mouth is open
        l = [l for l in loops if abs(s.cv.Vt[l][:, 0].mean()) < .005][0]; P = s.Y[l][::2]; c = P.mean(0) + s.Hr.apply([0, 0, -.016]); Q = np.concatenate([P + s.Hr.apply([0, 0, -.0015]), [c]]); n = len(P); F = np.stack([np.arange(n), np.roll(np.arange(n), -1), np.full(n, n)], 1); a = Q[F]
        if (np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) @ s.Hr.apply([0, 0, 1.])).sum() < 0: F = F[:, ::-1]
        x, y, w, h = MOUTH; s.img[y - 3:y + h + 3, x - 3:x + w + 3] = (.020, .0045, .004); s.parts.append(dict(P=Q, N=np.repeat(s.Hr.apply([[0, 0, 1.]]), n + 1, 0), UV=np.repeat([[x + w / 2., y + h / 2.]], n + 1, 0), F=F, mat='person_eye', C=np.ones((n + 1, 3)), hw=1., low=False)); x, y, w, h = TEETH; s.img[y - 3:y + h + 3, x - 1:x + w + 3] = (.50, .46, .38)
        if s.c.get('expr', {}).get('mouth-open', 0) > .15 or s.c.get('teeth'):
            q = mh.load_base(); q = q['f'][q['g'] == 'helper-upper-teeth']; F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); F, P = meshio.compact(F, s.Vp); s.parts.append(dict(P=P, N=view.vnormals(P, F), UV=np.repeat([[x + w / 2., y + h / 2.]], len(P), 0), F=F, mat='person_eye', C=np.ones((len(P), 3)), hw=1., low=False))
        x, y, w, h = HAIRTILE; yy, xx = np.mgrid[0:h, 0:w]; q = noise(np.stack([xx.ravel() * .10, yy.ravel() * .006, 0 * xx.ravel()], 1), 1, 2, 5).reshape(h, w); q2 = noise(np.stack([xx.ravel() * .38, yy.ravel() * .012, 0 * xx.ravel()], 1), 1, 1, 6).reshape(h, w); lk = np.clip(np.abs(q) / .28, 0, 1) ** .55; s.img[y:y + h, x:x + w] = s.hc * ((.40 + .60 * lk) * np.clip(1 + .75 * q2, .4, 1.9))[..., None]; s.himg[y:y + h, x:x + w] = .0011 * lk + .0004 * q2; return s

    def glasses(s):
        """thin dark frame, fitted to the eyes and ears of the rest pose"""
        C = [(lambda p: (p.min(0) + p.max(0)) / 2)(s.V[eyes.HE[q]]) for q in 'lr']; X = s.cv.Vt * 100; Y0 = s.T.S @ s.V; a = np.linspace(0, 2 * np.pi, 25); z = max(c[2] for c in C) + .030; x, y, w, h = MOUTH; uv = lambda n: np.repeat([[x + w * .5, y + h * .5]], n, 0)
        def put(L, r, sides=6, sq=1.): P, N, _, F = hair.tube(s.tohead(L), r, sides, s.Hr.apply([0, 1, 0]), sq); s.solid(P, N, uv(len(P)), F, 'person_eye', low=False); s.parts[-1]['cap'] = 400
        for c in C: q = np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .72, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .78; put(np.stack([c[0] + .0255 * q[0], c[1] - .003 + .0185 * q[1], z - .010 * (q[0] * np.sign(c[0]) * .5 + .5) ** 2], 1), .0012)
        t = np.linspace(-1, 1, 7); m = (C[0] + C[1]) / 2; hw = abs(C[0][0] - C[1][0]) / 2 - .0255; put(np.stack([m[0] + hw * t, m[1] + .003 + .004 * (1 - t ** 2), np.full(7, z + .001)], 1), .0013)
        for sd, c in zip((1, -1), C): e = Y0[s.isHead & (np.abs(X[:, 1] - 157.0) < .5) & (np.abs(X[:, 2] - 5.0) < .8) & (X[:, 0] * sd > 6)]; e = e[np.argmin(np.abs(e[:, 0]))]; p0 = np.array([c[0] + sd * .0262, c[1] + .005, z - .0095]); p1 = np.array([e[0] + sd * .004, e[1] + .002, e[2] + .012]); t = np.linspace(0, 1, 8)[:, None]; L = p0 * (1 - t) + p1 * t; L[:, 0] += sd * .006 * np.sin(t[:, 0] * np.pi); L = np.concatenate([L, p1 + np.array([[-sd * .001, -.006, -.014], [-sd * .003, -.020, -.021]])]); put(L, .0014)
        return s

    # ---------------------------------------------------------------- hats
    def hat(s):
        k = s.c.get('hat'); 
        if not k: return s
        ty = k['type']; O = hair.O; na, nh = 48, 13; s.underhat = True; col = np.array(k['col']); a = np.arange(na + 1) / na * 2 * np.pi + np.pi; f, b = k.get('front', 161.6), k.get('rear', 152.8); s.hatline = lambda X: X[:, 1] - (f + (b - f) * (15 - X[:, 2]) / 19.)
        # rays from the rim to the crown
        P = np.zeros((nh, na + 1, 3)); d0 = np.stack([np.sin(a), 0 * a, np.cos(a)], 1); lo = np.zeros(na + 1)
        for it in range(26):
            e = np.radians(np.linspace(-70, 60, 26))[it]; q = s.head.on(O + (d0 * np.cos(e) + [0, np.sin(e), 0]) * 9); m = (s.hatline(q) < 0); lo = np.where(m, np.degrees(e), lo)
        lo = lo + .0
        for it in range(8): q = s.head.on(O + (d0 * np.cos(np.radians(lo))[:, None] + np.stack([0 * a, np.sin(np.radians(lo)), 0 * a], 1)) * 9); lo -= s.hatline(q) * 4.5
        lo = np.convolve(np.concatenate([lo[-4:-1], lo, lo[1:4]]), np.ones(7) / 7, 'valid'); t = np.linspace(0, 1, nh) ** .9
        for i in range(nh): e = np.radians(lo + (90 - lo) * t[i] * .998); P[i] = s.head.on(O + (d0 * np.cos(e)[:, None] + np.stack([0 * a, np.sin(e), 0 * a], 1)) * 9)
        ear = ga(np.abs(P[..., 0]), 7.4, 1.3) * ga(P[..., 1], 156.5, 1.8) * ga(P[..., 2], 4.8, 2.6); th = np.full(P.shape[:2], .30)
        if ty == 'beanie': th = .75 + 1.0 * k.get('loose', .6) * ss(t, .45, 1)[:, None] + .75 * ear + .55 * (t < .26)[:, None]; th[0] -= .25
        if ty == 'swimcap': th = .34 + .5 * ear + .12 * noise(P.reshape(-1, 3) * .01, .035, 2, 3).reshape(P.shape[:2]) * ss(t, .05, .3)[:, None] + .35 * ss(t, .7, 1)[:, None]; th[0] = .12
        if ty == 'cap': th = .55 + .75 * ss(t, .1, .7)[:, None] + .4 * ear; th[0] = .35
        if ty == 'towel': th = 1.4 + 1.5 * ss(t, .2, .8)[:, None] + .8 * ear + .55 * noise(P.reshape(-1, 3) * np.array([.012, .02, .012]), .06, 2, 9).reshape(P.shape[:2]); th[0] = .5
        G, n = s.carry(P + (P - O) / np.linalg.norm(P - O, axis=2, keepdims=True) * th[..., None]); G = G.reshape(P.shape); G[:, -1] = G[:, 0]; x0, y0, w, h = topo.R_(24), topo.R_(22), topo.R_(300), topo.R_(116); UV = np.stack(np.broadcast_arrays(x0 + (a - np.pi) / (2 * np.pi) * w, (y0 + (1 - t) * h)[:, None]), -1); i = (np.arange(nh - 1)[:, None] * (na + 1) + np.arange(na)[None]).ravel(); j = i + na + 1; F = np.concatenate([np.stack([i, i + 1, j + 1], 1), np.stack([i, j + 1, j], 1)])
        rim, _ = s.carry(P[:1] + (P[:1] - O) / np.linalg.norm(P[:1] - O, axis=2, keepdims=True) * -.05); G = np.concatenate([rim, G]); UV = np.concatenate([UV[:1], UV]); F = np.concatenate([F + na + 1, np.stack([np.arange(na), np.arange(na) + 1, np.arange(na) + na + 2], 1), np.stack([np.arange(na), np.arange(na) + na + 2, np.arange(na) + na + 1], 1)]); G = G.reshape(-1, 3); UV = UV.reshape(-1, 2); w3 = G[F]; vn = view.vnormals(G, F); vn = vn.reshape(nh + 1, na + 1, 3); sm = hair.nrm(vn[:, 0] + vn[:, -1]); vn[:, 0] = vn[:, -1] = sm; vn[-1] = hair.nrm(vn[-1].sum(0)); s.solid(G, vn.reshape(-1, 3), UV, F, 'person_cloth'); s.occl.append((G, F))
        pd = 4; yy, xx = np.mgrid[-pd:h + pd, -pd:w + pd] + .5; u, v = xx / w, 1 - yy / h; HH, WW = yy.shape; nn = lambda f1, f2, sd, o=2: noise(np.stack([np.cos(u * 2 * np.pi).ravel() * f1, np.sin(u * 2 * np.pi).ravel() * f1, v.ravel() * f2], 1), 1, o, sd).reshape(HH, WW)
        if ty == 'beanie': rib = np.cos(u * 2 * np.pi * 62); st_ = np.cos(v * 2 * np.pi * 52 + np.sign(rib) * 1.2); c = col * (.72 + .26 * rib + .07 * st_ + .10 * nn(6, 5, 3))[..., None]; hh = .0011 * rib + .00025 * st_; r = .85; fold = ga(v, .27, .018); c = c * (1 - .55 * fold)[..., None]; hh = hh - .002 * fold; c = np.where((v > k.get('band', 2))[..., None] & (v < k.get('band', 2) + .1)[..., None], np.array(k.get('col2', col)) * (.8 + .25 * rib)[..., None], c)
        elif ty == 'towel': c = col * (1 + .10 * nn(9, 9, 3) + .10 * nn(40, 30, 4, 1))[..., None]; hh = .0012 * nn(3, 9, 5) + .0004 * nn(60, 50, 6, 1); r = .8
        elif ty == 'cap': pan = np.abs(np.sin(u * np.pi * 6)); c = col * (1 + .05 * nn(30, 30, 3))[..., None] * (1 - .35 * ss(.06, .0, pan))[..., None]; hh = -.0005 * ss(.10, .0, pan); r = .62
        else: c = col * (1 + .05 * nn(5, 6, 3))[..., None]; hh = .0010 * nn(2.4, 5, 5, 3) + .0004 * nn(6, 3, 8, 2); r = .24
        s.img[y0 - pd:y0 + h + pd, x0 - pd:x0 + w + pd] = np.clip(c, .002, .9); s.himg[y0 - pd:y0 + h + pd, x0 - pd:x0 + w + pd] = hh; s.hatbox = (x0, y0, w, h, r)
        if ty == 'beanie' and k.get('pom'):
            c0 = G.reshape(nh + 1, na + 1, 3)[-1, 0]; up = hair.nrm(c0 - s.tohead([0, 0, 0]) if False else s.Hr.apply([0, 1., -.15])); r_ = .034; m = 200; u_ = np.linspace(-.98, 1, m); ph = np.arange(m) * 2.39996; D = np.stack([np.sqrt(1 - u_ ** 2) * np.cos(ph), u_, np.sqrt(1 - u_ ** 2) * np.sin(ph)], 1); from scipy.spatial import ConvexHull; hu = ConvexHull(D).simplices; q = D[hu]; fl = (np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]) * q.mean(1)).sum(1) < 0; hu[fl] = hu[fl][:, ::-1]; PP = c0 + up * r_ * .8 + D * (r_ * (1 + .16 * noise(D, .5, 2, 4)))[:, None]; pc = np.array(k.get('pomcol', col)); xx_ = x0 + w + 12; s.img[y0:y0 + 40, xx_:xx_ + 24] = pc; s.solid(PP, D, np.repeat([[xx_ + 12., y0 + 20.]], m, 0) + s.rng.uniform(-5, 5, (m, 2)), hu, 'person_cloth', np.clip(.75 + .5 * noise(D, .22, 2, 5), .3, 1)[:, None] * np.ones(3)); s.occl.append((PP, hu))
        if ty == 'cap':                                                                                 # peak
            back = -1 if k.get('back') else 1; m, kk = 13, 5; ang = np.linspace(-1, 1, m) * np.radians(62) + (0 if back > 0 else np.pi); base = []; q0 = P[0] if back > 0 else P[0]; aa = np.arctan2(P[0][:-1, 0], P[0][:-1, 2] - O[2]); o_ = np.argsort(aa); B0 = np.stack([np.interp(((ang + np.pi) % (2 * np.pi)) - np.pi, aa[o_], P[0][:-1][o_, i], period=2 * np.pi) for i in range(3)], 1); B0 = B0 + hair.nrm((B0 - O) * [1, 0, 1]) * .45; tt = np.linspace(0, 1, kk); w_ = np.cos(np.linspace(-1, 1, m) * np.pi / 2 * .98) ** .55; out = hair.nrm((B0 - O) * [.45, 0, 1]); Q = B0[None] + out[None] * (tt[:, None, None] * (7.2 * w_)[None, :, None]) + np.array([0, -1, 0]) * ((tt[:, None] ** 1.3 * 1.7 + 1.5 * (np.linspace(-1, 1, m) ** 2)[None] * tt[:, None])[..., None]); G0, n0 = s.carry(B0); R = s.Hr; Q3 = s.tohead_t(Q.reshape(-1, 3), B0, G0).reshape(Q.shape); i = (np.arange(kk - 1)[:, None] * m + np.arange(m - 1)[None]).ravel(); F = np.concatenate([np.stack([i, i + 1, i + m + 1], 1), np.stack([i, i + m + 1, i + m], 1)]); P3 = Q3.reshape(-1, 3); vn = view.vnormals(P3, F)
            if (vn @ s.Hr.apply([0, 1., 0])).mean() < 0: F = F[:, ::-1]; vn = -vn
            P4 = P3 - vn * .003; n_ = len(P3); e = [(i, i + 1) for i in range((kk - 1) * m, kk * m - 1)]; E = np.array(e); F = np.concatenate([F, F[:, ::-1] + n_, np.stack([E[:, 0], E[:, 1], E[:, 1] + n_], 1), np.stack([E[:, 0], E[:, 1] + n_, E[:, 0] + n_], 1)]); s.solid(np.concatenate([P3, P4]), np.concatenate([vn, -vn]), np.repeat([[x0 + w * .5, y0 + h * .3]], 2 * n_, 0), F, 'person_cloth', np.concatenate([np.full((n_, 3), .9), np.full((n_, 3), .6)])); s.occl.append((np.concatenate([P3, P4]), F))
        return s

    def tohead_t(s, X, A, G):
        """rigid + scale fit from template centimetres (points A) to the posed head (points G), applied to X"""
        a, g = A.mean(0), G.mean(0); U, S, Vt = np.linalg.svd((A - a).T @ (G - g)); D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]); R = (U @ D @ Vt).T; k = (S * np.diag(D)).sum() / ((A - a) ** 2).sum(); return (X - a) @ R.T * k + g


def strip_rows(q, V):
    """the two long borders of a strip of quads, in matching order"""
    e = {(a, b) for r in q.tolist() for a, b in zip(r, r[1:] + r[:1])}; nx = {a: b for a, b in e if (b, a) not in e}; cnt = np.unique(q, return_counts=True); corner = [v for v, c in zip(*cnt) if c == 1]; l = [corner[0]]
    while nx[l[-1]] != l[0]: l.append(nx[l[-1]])
    k = [i for i, v in enumerate(l) if v in corner] + [len(l)]; l.append(l[0]); sides = [l[a:b + 1] for a, b in zip(k[:-1], k[1:])]; sides.sort(key=lambda x: -len(x)); return np.array(sides[0]), np.array(sides[1][::-1])


def suitmask(X, k):
    """> 0 inside the garment, in centimetres of the template body"""
    x, y, z = X.T; ax = np.abs(x); ty = k['type']; f = ss(z, 1.5, 4.5)
    if ty == 'shorts': return np.where(ax > 21.5, -9, np.minimum(k.get('waist', 97.5) - y, y - k.get('hem', 60)))
    leg = 80.5 + k.get('leg', .75) * np.maximum(ax - 2.5, 0) * (.75 + .25 * f)
    if ty == 'onepiece':
        nk = k.get('neck', 126.) + 2.6 * ss(ax, 2.5, 8.5); nb = k.get('low', 119.) + 3.5 * ss(ax, 3, 10); top = nk * f + nb * (1 - f); arm = 13.3 + .75 * np.maximum(124.5 - y, 0) - .5 * np.maximum(y - 124.5, 0); b = np.minimum(np.minimum(top - y, arm - ax), y - leg); w = k.get('strap', 1.5); xs = (9.4 * f + k.get('xb', 7.6) * (1 - f)) + .12 * np.maximum(y - 134, 0) * (1 - f); return np.maximum(b, np.where(y > top - 4, np.minimum(w - np.abs(ax - xs), y - top + 3.5), -9))
    if ty == 'bikini':
        band = .9 - np.abs(y - (117.6 * f + 119.6 * (1 - f))); cup = np.minimum(np.minimum(y - 117., 127.6 - .85 * np.abs(ax - 9.) - y), 7.6 - np.abs(ax - 9.4)); cup = np.where(z > 5, cup, -9); w = k.get('strap', .55); xs = 9.0 * f + 9.6 * (1 - f); st = np.where(y > np.where(z > 3, 125.5, 119), w - np.abs(ax - xs), -9); low = np.minimum(k.get('waist', 91.) - y, y - leg - 1.5); b = np.maximum(np.maximum(band, cup), np.maximum(st, low)); return np.where(ax > 17.5, -9, b)
    raise ValueError(ty)
