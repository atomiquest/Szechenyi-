"""Paints the skin of one figure: MakeHuman's CC0 skins give the broad colour, everything finer than 3 mm is added here
(blotches, moles, wrinkles, stubble, brows, lips, lids, nails). Template coordinates X are centimetres on the neutral figure."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, cv2, mh, view, os
from texel import *
SK = ROOT+'/ext/makehuman-data/public/data/skins/'
FILES = dict(ym='young_caucasian_male/textures/young_lightskinned_male_diffuse2', yf='young_caucasian_female/textures/young_lightskinned_female_diffuse2', mm='middleage_caucasian_male/textures/middleage_lightskinned_male_diffuse', mf='middleage_caucasian_female/textures/middleage_lightskinned_female_diffuse',
             om='old_caucasian_male/textures/old_lightskinned_male_diffuse', of='old_caucasian_female/textures/old_lightskinned_female_diffuse', am='young_asian_male/textures/young_lightskinned_male_diffuse3', af='young_asian_female/textures/young_lightskinned_female_diffuse3', bm='young_african_male/textures/young_darkskinned_male_diffuse', bf='young_african_female/textures/young_darkskinned_female_diffuse')
MASK = ROOT+'/ext/mpfb2/src/mpfb/data/textures/mpfb_'
_c = {}


def remap(im, ov, k=cv2.INTER_CUBIC):
    """sample a picture in MakeHuman's own texture layout at the coordinates ov (v up)"""
    h, w = im.shape[:2]; m = np.stack([ov[:, 0] * w - .5, (1 - ov[:, 1]) * h - .5], 1).astype(np.float32); n = len(m); W = 4096; pad = (-n) % W; m = np.concatenate([m, np.repeat(m[-1:], pad, 0)]).reshape(-1, W, 2); r = cv2.remap(im, m, None, k, borderMode=cv2.BORDER_REPLICATE); return r.reshape((-1,) + im.shape[2:])[:n]


class Canvas:
    """everything about a layout that does not depend on the person"""
    def __init__(s, topo, scale=1.):
        s.topo = topo; s.tm = tm = TexMap(topo, scale); V = mh.morph(mh.macro(gender=.5, age=30, weight=.5, muscle=.5)); s.V0 = V; s.Vt = topo.S @ V; s.X = tm.at(s.Vt) * 100; s.ov = tm.atw(topo.wov); s.N0 = view.vnormals(s.Vt, topo.F); s.nt = tm.at(s.N0)
        s.head = tm.name == 'head'; s.body = tm.name == 'body'; s.hand = np.char.startswith(tm.name.astype(str), 'hand'); s.foot = np.char.startswith(tm.name.astype(str), 'foot'); s.dens = tm.density(s.Vt) * 1000        # mm per texel
        s.px, s.py = tm.jac(s.Vt)
        for n in ('lips', 'eyelids', 'ears', 'face', 'fingernails', 'toenails'): setattr(s, n, remap(cv2.GaussianBlur(cv2.imread(MASK + n + '.jpg', 0), (0, 0), 1.2).astype(np.float32) / 255, s.ov, cv2.INTER_LINEAR))
        s.lips *= s.head; s.ears *= s.head; s.eyelids *= s.head; s.nails = np.maximum(s.fingernails * s.hand, s.toenails * s.foot); s.scalp = hairline(s.X) * s.head + (~s.head) * -9.

    def todir(s, i, d):
        """texel displacement per centimetre for the 3D directions d at the texels i"""
        a, b = s.px[i], s.py[i]; E, F, G = (a * a).sum(1), (a * b).sum(1), (b * b).sum(1); D = np.maximum(E * G - F * F, 1e-16); p, q = (a * d).sum(1), (b * d).sum(1); return np.stack([(G * p - F * q) / D, (E * q - F * p) / D], 1) * .01


HL = np.array([[0, 163.9], [12, 164.1], [22, 164.2], [33, 163.6], [42, 162.2], [50, 160.4], [57, 158.6], [63, 156.6], [68, 154.6], [73, 153.2], [78, 154.2], [84, 157.4], [100, 157.6], [106, 156.4], [113, 152.6], [124, 150.3], [140, 149.0], [155, 148.4], [180, 148.2]])
def polar(X): return np.degrees(np.arctan2(np.abs(X[:, 0]), X[:, 2] - 5.3))
def hairline(X, up=0., recede=0., crown=0., nape=0., side=0.):
    """> 0 (about centimetres) where scalp hair grows. recede: bald temples and forehead, crown: bald spot, nape: hairline at the neck higher"""
    t = polar(X); y = np.interp(t, HL[:, 0], HL[:, 1]); y = y + up * ss(50 - t, 0, 25) + recede * (ga(t, 36, 17) * 1.35 + .75 * ss(30 - t, 0, 20)) + nape * ss(t, 110, 140) + side * ss(t, 50, 60) * (1 - ss(t, 76, 82)); sl = np.gradient(np.interp(np.arange(0, 181), HL[:, 0], HL[:, 1])); s = np.interp(t, np.arange(0, 181), sl) / .13
    d = (X[:, 1] - y) / np.sqrt(1 + np.clip(s, -6, 6) ** 2 * .6)
    if crown: d = np.minimum(d, (np.sqrt(X[:, 0] ** 2 + (X[:, 2] - 1.5) ** 2 + (X[:, 1] - 166.5) ** 2) - crown) * .7)
    return d


def beardmask(X, style='full'):
    """> 0 inside the beard (cm)"""
    x, y, z = np.abs(X[:, 0]), X[:, 1], X[:, 2]; top = np.interp(x, [0, 1.4, 2.6, 3.4, 4.6, 5.6, 6.3, 6.9, 7.3], [152.2, 152.0, 151.0, 150.6, 151.2, 152.4, 153.8, 155.2, 156.2]); low = np.interp(z, [4, 7, 9, 12, 15], [150.5, 147.6, 145.2, 145.2, 145.0]); d = np.minimum(top - y, (y - low) * .9); d = np.minimum(d, (z - 5.6) * .8)
    lip = (np.sqrt((x / 2.55) ** 2 + ((y - 149.98) / 1.02) ** 2) - 1) * 1.1; d = np.where(z > 11, np.minimum(d, lip), d)
    if style == 'moustache': d = np.minimum(d, np.minimum(y - 150.55, 3.0 - x))
    if style == 'goatee': d = np.minimum(d, 2.9 - x)
    return d


def tone_of(name): return np.array(dict(pale=(.60, .405, .315), fair=(.55, .355, .265), medium=(.485, .295, .205), olive=(.42, .255, .165), tan=(.335, .19, .118), brown=(.21, .112, .068), dark=(.115, .060, .038))[name])


def base(cv, mix, tone, seed):
    s = sum(mix.values()); c = 0
    for k, w in mix.items():
        if k not in _c: im = view.lin(cv2.imread(SK + FILES[k] + '.png')[..., ::-1]); _c[k] = im
        c = c + remap(_c[k], cv.ov) * (w / s)
    c = np.maximum(c, .004); f = (cv.face > .8) & (cv.lips < .1) & (cv.eyelids < .1); m = np.median(c[f], 0); mb = np.median(c[cv.body & (cv.X[:, 1] > 115)], 0)
    w = np.where(cv.head, ss(cv.X[:, 1], 143, 148), 0.)[:, None]; mean = m * w + mb * (1 - w); r = c / mean; r = 1 + (r - 1) * np.array([.85, 1., 1.05])                  # deviation from the mean, transferred to the wanted tone
    sc = ss(hairline(cv.X), -1.3, .4) * cv.head * (1 - cv.ears); r = r * (1 - sc[:, None]) + sc[:, None]                         # painted crew cut of the source removed
    return np.clip(r, .12, 1.9) * np.asarray(tone), r


def paint(cv, cfg, rng):
    """returns albedo (linear), height (m), roughness, translucency as flat texel arrays, and lists of hair strokes drawn on top"""
    X, tm = cv.X, cv.tm; P = X * .01; sd = int(rng.integers(1e6)); age = cfg['age']; old = np.clip((age - 38) / 32, 0, 1); male = cfg['gender'] > .5; tone = tone_of(cfg['tone']) * np.array(cfg.get('tint', (1, 1, 1)))
    c, rel = base(cv, cfg['skin'], tone, sd); n = lambda w, o=1, k=0: noise(P, w, o, sd + k); x, y, z = X.T; ax = np.abs(x); fair = np.clip(tone[0] / .5, .3, 1.15)
    h = np.zeros(len(X)); face = cv.face * cv.head
    # --- colour: blood and melanin
    red = .10 * n(.045, 2, 1) + .07 * n(.012, 2, 2) + .05 * n(.0042, 2, 3)
    flush = cfg.get('flush', .5); red += flush * face * (.34 * ga(ax, 4.4, 1.9) * ga(y, 153.2, 2.0) + .30 * ga(ax, 0, 1.2) * ga(y, 153.4, 1.1) * ss(z, 14.5, 16) + .16 * ga(ax, 0, 2.4) * ga(y, 147.6, 1.2)) + .34 * cv.ears + flush * .12 * ss(y, 141, 128) * cv.body * ss(y, 105, 118)
    red += (.16 * cv.hand + .12 * cv.foot) * (.6 + n(.02, 1, 4)) - .06 * face * ga(y, 162, 2.5)
    c = c * np.exp(-np.clip(red, -.25, .9)[:, None] * np.array([.05, .52, .56]) * (.45 + .55 * fair)); c *= (1 + .035 * n(.0016, 1, 5) + .05 * n(.03, 2, 6))[:, None]
    mel = np.clip(n(.0034, 2, 7) * 1.6 - .62, 0, 1) * cfg.get('freckle', .15) * (ss(y, 118, 128) * .9 + .1) * (1.4 * face * ga(y, 154, 4) + .7 * (~cv.head)); c *= np.exp(-mel[:, None] * np.array([.6, 1.05, 1.35]))
    if old > 0: sp = np.clip(n(.0065, 3, 8) * 2.1 - 1.05, 0, 1) * old * (.45 * cv.hand + .24 * (y > 120) * cv.body + .22 * face * (ga(ax, 6, 2.4) + ga(y, 162, 3))); c *= np.exp(-sp[:, None] * np.array([.55, .9, 1.1]))
    for k in range(cfg.get('moles', 14)):
        i = rng.integers(len(X)); 
        if cv.scalp[i] > -1 or cv.lips[i] > .1 or cv.eyelids[i] > .1 or (cv.head[i] and rng.random() < .62): continue
        d = np.linalg.norm(P - P[i], axis=1); r = rng.uniform(.0007, .0020); w = (1 - ss(d, r * .55, r * 1.25)) * rng.uniform(.35, .85); c = c * (1 - w[:, None]) + c * np.array([.42, .24, .20]) * w[:, None]; h += .0005 * w * (r > .0014)
    # --- wrinkles and folds (height in metres), stronger with age
    wr = np.zeros(len(X)); q = n(.03, 2, 9) * .5
    if old > .05 or age > 33:
        a = .18 + .82 * old
        for yy, g in ((160.4, .8), (161.4, 1.), (162.5, .8)): t = y - yy - .35 * np.cos(x * .55) - .5 * q; wr += g * a * ga(t, 0, .075) * (1 - ss(ax, 3.4, 5.4)) * face * (.75 + n(.02, 1, 10))
        for q0, g in ((.0, 1.), (.45, .8), (-.45, .9), (.9, .5)): t = (y - 156.35) - (ax - 4.3) * np.tan(q0) - .12 * q; wr += g * a * ga(t, 0, .06) * ss(ax, 4.55, 4.9) * (1 - ss(ax, 5.6, 6.7)) * face
        nl = np.interp(y, [148.6, 150.0, 151.5, 153.0], [3.55, 3.25, 2.6, 1.95]); wr += 1.6 * a * ga(ax - nl - .1 * q, 0, .11) * ss(y, 148.4, 149.6) * (1 - ss(y, 152.2, 153.2)) * face
        for q0, g in ((155.05, 1.), (154.5, .6)): t = y - q0 + .30 * np.cos((ax - 3.0) * 1.15) - .1 * q; wr += g * a * ga(t, 0, .07) * ss(ax, 1.6, 2.2) * (1 - ss(ax, 3.9, 4.8)) * face
        wr += .9 * a * ga(ax, .62 + .1 * q, .07) * ga(y, 158.9, .9) * face
    for yy, g in ((144.6, .8), (142.9, 1.), (141.6, .7)): t = y - yy + .12 * (z - 8) + .4 * q; wr += (.10 + 1.0 * old) * g * ga(t, 0, .10 + .12 * (1 - old)) * (z > 3) * (cv.head | cv.body) * (1 - ss(ax, 5, 7))
    cr = n(.0048, 2, 11) * old * .35; h -= (.00055 * wr + .00010 * cr) ; c *= np.exp(-np.clip(wr, 0, 2.2)[:, None] * np.array([.16, .27, .30]))
    # --- source texture detail as relief (its dark lines are creases)
    lum = tm.image(rel.mean(1)); lo = cv2.GaussianBlur(lum, (0, 0), 6 * cv.topo.W / 768); h += np.clip((lum - lo)[tm.ok], -.25, .25) * .0009 * (1 - ss(cv.scalp, -1, .3))
    h += .000055 * n(.0019, 2, 12) * (.6 + .8 * face)                                                                              # pores
    # --- lips
    l = cv.lips; ln = n(.0012, 1, 13); lc = tone * np.array([.90, .50, .47]) + np.array([.02, 0, .004]); lc = lc * np.array(cfg.get('lip', (1, 1, 1))); w = np.clip(l * 1.15, 0, 1) * (.55 if male else .72); c = c * (1 - w[:, None]) + w[:, None] * lc * (1 + .10 * ln + .10 * n(.004, 1, 14))[:, None]; h += .00016 * l * n(.0011, 1, 15)
    c *= np.exp(-(1.1 * ga(y, 149.98, .10) * (ax < 2.35) * (z > 11) * face)[:, None] * np.array([.7, 1., 1.]))
    # --- lids: thin, a little darker and redder, the rim is moist and pink
    d = np.sqrt(((ax - 3.05) / 1.45) ** 2 + ((y - 156.35) / .78) ** 2); c *= np.exp(-(cfg.get('shade', .20) * ga(d, 1.05, .42) * face)[:, None] * np.array([.75, 1.05, .95])); c = c * (1 - cv.eyelids[:, None] * .5) + .5 * cv.eyelids[:, None] * tone * np.array([1.0, .62, .55])
    # --- nails
    w = cv.nails[:, None] * .75; c = c * (1 - w) + w * tone * np.array([1.12, .98, .95])
    # --- body: areola is always under swimwear or water, navel shade comes from the source
    rough = .43 + .05 * n(.02, 2, 16) + .05 * n(.003, 1, 17); oil = face * (ga(ax, 0, 2.0) * ga(y, 161, 2.6) * .5 + ga(ax, 0, 1.0) * ga(y, 154, 2.) + .5 * ga(ax, 4, 1.4) * ga(y, 154.6, 1.2)); rough -= .08 * oil + .13 * l + .16 * cv.eyelids + .15 * cv.nails
    wet = cfg.get('wet', .7); film = ss(n(.022, 3, 18), -.35, .30); rough = rough - wet * (.06 + .11 * film)                       # wet skin: a thin film with dry islands
    return dict(c=np.clip(c, .003, .95), h=h, rough=np.clip(rough, .16, .75), old=old, tone=tone, seed=sd)


def grow(cv, dens, dirs, length, rng, width=.9, alpha=.6, curl=.0, seg=4, bright=(.7, 1.3), jitter=.25):
    """random hair strokes: dens = expected hairs per texel, dirs = 3D direction per texel, length in cm. Returns coverage and brightness pictures"""
    k_ = cv.topo.W / 768; width = width * k_ ** .75; i = np.nonzero(rng.random(len(dens)) < dens / k_ ** 2)[0]
    if not len(i): z = np.zeros((cv.tm.H, cv.tm.W), np.float32); return z, z
    d = dirs[i] / np.maximum(np.linalg.norm(dirs[i], axis=1, keepdims=True), 1e-9); d = d + rng.normal(0, jitter, d.shape); L = (length[i] if np.ndim(length) else np.full(len(i), length)) * rng.uniform(.6, 1.25, len(i)); t = cv.todir(i, d) * L[:, None]; r = cv.tm.yx[i][:, ::-1] + rng.random((len(i), 2)); s = np.linspace(0, 1, seg); b = rng.normal(0, curl, len(i))[:, None] * np.stack([-t[:, 1], t[:, 0]], 1)
    Q = r[:, None] + t[:, None] * s[None, :, None] + b[:, None] * (s ** 2)[None, :, None]; return strokes((cv.tm.H, cv.tm.W), Q, np.full(len(i), seg), width * rng.uniform(.7, 1.3, len(i)), alpha * rng.uniform(.6, 1.2, len(i)), rng.uniform(*bright, len(i)))


def brows(cv, cfg, rng):
    b = cfg.get('brow', {}); x, y, z = cv.X.T; ax = np.abs(x); male = cfg['gender'] > .5; th = b.get('thick', .52 if male else .36); up = b.get('up', 0.); arch = b.get('arch', .25 if male else .45); x0, x1 = b.get('in', 1.35), b.get('out', 5.25)
    t = np.clip((ax - x0) / (x1 - x0), -.3, 1.3); yc = 158.05 + up + arch * np.sin(np.clip(t, 0, 1) ** 1.25 * np.pi * .92) + .22 * t - .25 * np.clip(t - .7, 0, 1) * 2; w = th * (.62 + .60 * ss(t, 0, .25) - .72 * ss(t, .45, 1.05)); m = np.exp(-np.abs((y - yc) / np.maximum(w, .05)) ** 2.6) * ss(t, -.05, .10) * (1 - ss(t, .93, 1.06)) * (z > 9) * cv.head
    d = np.stack([np.sign(x) * (.35 + 1.1 * ss(t, .0, .25)), 1.05 - 1.35 * ss(t, .02, .5) - .5 * ((y - yc) / np.maximum(w, .05)) * ss(t, .2, .5), np.zeros_like(x)], 1); g = b.get('dens', 1.); return grow(cv, m * .20 * g, d, .75 if male else .62, rng, 1.0, .62, .15, jitter=.16), m
