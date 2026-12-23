"""More guests: people who do what the first cast does not (lean on a balustrade, film with a phone, hold the rail, embrace somebody).
Faces and bodies are invented, with other numbers than in cast.py. No new pictures: every figure has the same texture layout, so each of
these takes its colours from slots of the atlas that exist (`slots`: whose head, whose body and clothes). They cost geometry only.
crowd_build.py builds them, crowd_pack.sh puts them into the model."""
import numpy as np
from cast import C, SM, SM2, At, Body, CAST, under, float_, feet
from rigpose import E_, N_, Ro
OLD = {c['name']: c for c in CAST}
ROBE = OLD['d2']['robe']


def person(name, head, body=None, torso=None, **k):
    """head: whose head picture (hair, beard, eyes, skin), body: whose body picture; what these pictures show must be built the same way.
    torso: a bather who lends the skin above the waistband (bare-chested people on the deck)"""
    body = body or head; c = {q: v for q, v in OLD[head].items() if q not in ('pose', 'sh', 'kind', 'suit', 'low', 'off', 'name', 'gaze', 'expr', 'hat', 'glasses', 'chest', 'scarf', 'cape', 'wrap', 'robe', 'slip')}
    if 'suit' in OLD[body]: c['suit'] = OLD[body]['suit']
    if OLD[body].get('kind'): c['kind'] = 'deck'; c['wet'] = .28
    if OLD[head].get('hat'): c['hat'] = OLD[head]['hat']
    c.update(k); c['name'] = name; c['slots'] = dict(head=head, body=body, torso=torso); return c


# ------------------------------------------------------------------ in the water. x to the figure's left, y above the water, z forward
PHONE = dict(w=.076, h=.158, d=.0085)


def film(turn=0, nod=0, y=.30, z=.36):
    """films with the phone: both hands at eye level"""
    def f(P, g):
        P.spine(3, 0, turn * .2).head(turn * .8, nod - 1).shoulders((6, 6), (12, 12)); W = At(P, g); g.phone = dict(at=W(-.012, y + .055, z + .050), n=(.02, .10, -1), up=(-.03, 1, .10))
        P.arm('R', W(-.058, y - .035, z - .030), (-1, -1.15, -.1), fingers=(.10, .72, .72), palm=(.72, .05, .30)); P.arm('L', W(.040, y - .045, z - .022), (1, -1.15, -.1), fingers=(-.12, .70, .74), palm=(-.70, .05, .30))
        P.fingers('R', 26, 2, 16, (.55, 1.0, 1.15, 1.3)); P.fingers('L', 28, 2, 16, (.55, 1.0, 1.15, 1.3)); return P
    return f


def railing(turn=24, nod=1):
    """stands on the steps, waist-deep, the right hand on the slanting rail in front"""
    def f(P, g):
        P.glob['root'] = E_(4, 0, -2); P.spine(5, 3, 4).head(turn, nod - 4, -3).shoulders((3, 9), (2, 14)); W = At(P, g)
        P.arm('R', W(*g.c['grip']), (-1, -.95, -.15), fingers=(.88, -.20, .32), palm=(.05, -1, .22)); P.fingers('R', 52, 0, 38); P.arm('L', W(.31, -.02, .13), (.9, -.55, -.75), fingers=(.10, -.75, .55), palm=(-.75, -.3, -.35)); P.fingers('L', 20); return P
    return f


def embrace(P, g):
    """both arms around the neck of somebody who stands 0.33 m in front (or, seen from behind, in front of the breast)"""
    P.spine(7, -2, 3).head(20, -3, 9).shoulders((13, 13), (15, 15)); W = At(P, g)
    P.arm('L', W(.075, .135, .475), (1, .02, -.10), fingers=(-.88, -.22, .22), palm=(-.10, -.55, -.80)); P.arm('R', W(-.060, .165, .465), (-1, .02, -.10), fingers=(.90, -.10, .10), palm=(.10, -.45, -.85)); P.fingers('L', 26); P.fingers('R', 24); return P


# ------------------------------------------------------------------ on the terrace and the deck
TOP = .92                                                # the balustrade: height above the terrace


def d_lean(P, g):
    """leans on the balustrade with both forearms, the hands folded, and looks down to the pool"""
    P.spine(23, 0, 3).shoulders((15, 15), (10, 10)); w = [P.ix['upperarm01.L'], P.ix['upperarm01.R']]; best = None
    for t in np.linspace(14, 46, 33):                    # bends until the elbows come down to the stone
        P.glob['root'] = E_(t, 0, 0); P.solve(); r = P.p[0].copy(); feet(P, g, (.12, 0, -.24), (-.14, .012, -.38), E_(0, 9), E_(18, -10), dy=-.050 - .0022 * (t - 14)); y = P.p[w][:, 1].mean(); e = abs(y - TOP - .292)
        if best is None or e < best[0]: best = (e, t)
    t = best[1]; P.glob['root'] = E_(t, 0, 0); feet(P, g, (.12, 0, -.24), (-.14, .012, -.38), E_(0, 9), E_(18, -10), dy=-.050 - .0022 * (t - 14)); P.head(-14, -(t + 23) * .62, -2); P.solve(); o = P.p[w].mean(0); g.edge = o[2] + .035; y = TOP + .048
    P.arm('L', [o[0] - .040, y + .004, o[2] + .355], (1, -.62, -.10), fingers=(-.93, .02, .36), palm=(-.10, -1, .05)); P.arm('R', [o[0] + .050, y + .030, o[2] + .372], (-1, -.62, -.10), fingers=(.94, -.06, .26), palm=(.10, -1, .05)); P.fingers('L', 26); P.fingers('R', 34); return P


def d_film(P, g):
    """films the pool from above with both hands"""
    P.glob['root'] = E_(1, -4, 2); feet(P, g, (.15, 0, .05), (-.115, 0, -.03), E_(0, 16), E_(0, -9)); P.spine(2, -2, 3).head(3, 9, 1).shoulders((6, 6), (11, 11)); W = Body(P); T = lambda x, y, z: W(x, y, z)
    g.phone = dict(at=T(-.010, .105, .420), n=W.R.apply([0, .22, -1]), up=W.R.apply([0, 1, .22]))
    P.arm('R', T(-.070, .010, .345), (-1, -1.2, 0), fingers=W.R.apply([.12, .74, .66]), palm=W.R.apply([.72, .05, .25])); P.arm('L', T(.054, .002, .352), (1, -1.2, 0), fingers=W.R.apply([-.12, .72, .68]), palm=W.R.apply([-.70, .05, .25])); P.fingers('R', 26, 2, 16, (.55, 1., 1.15, 1.3)); P.fingers('L', 28, 2, 16, (.55, 1., 1.15, 1.3)); return P


def d_hips(P, g):
    """both hands on the hips, weight on one leg"""
    P.glob['root'] = E_(-3, 5, 4); feet(P, g, (.125, 0, .075), (-.135, 0, -.02), E_(0, 20), E_(0, -12)); P.spine(-2, -5, -3).head(18, 5, -2).shoulders((3, 3), (-7, -7)); P.solve(); h = P.J('upperleg01.L')[1]; o = P.p[0]; wd = g.c.get('hipw', .165)
    for sd, k in (('L', 1), ('R', -1)): P.arm(sd, [o[0] + k * wd, h + .105 + (.012 if k > 0 else 0), o[2] - .035], (k, -.05, -.62), fingers=(-k * .30, -.42, .86), palm=(-k * .95, .05, -.30)); P.fingers(sd, 24, 3, 14)
    return P


def d_cross(P, g):
    """in the bathrobe, arms crossed against the cold"""
    P.glob['root'] = E_(1, -6, -3); feet(P, g, (.095, 0, .06), (-.115, 0, .0), E_(0, 14), E_(0, -10)); P.spine(3, 3, 4).head(24, 4, 4).shoulders((7, 7), (12, 12)); W = Body(P)
    P.arm('L', W(-.052, -.225, .200), (1, -.62, -.18), fingers=W.R.apply([-.96, .14, -.20]), palm=W.R.apply([0, .10, -1])); P.arm('R', W(.050, -.178, .232), (-1, -.62, -.18), fingers=W.R.apply([.93, .26, -.24]), palm=W.R.apply([-.15, .10, -1])); P.fingers('L', 34); P.fingers('R', 38); return P


NEW = [
    # in the water
    person('m11', 'm1', age=33, weight=.50, muscle=.60, height=.58, seed=203, face=8, sh=.135, chest=.5, gaze=(0, -1), pose=film(0, -1)),
    person('w11', 'w9', age=29, weight=.44, muscle=.52, height=.50, race=(0, .15, .85), skin=dict(yf=1), seed=211, face=15, sh=.40, cup=.5, grip=(-.20, .385, .36), gaze=(6, -2), expr=SM, pose=railing()),
    person('w12', 'w1', age=30, weight=.42, muscle=.5, height=.48, seed=223, face=8, sh=.150, gaze=(4, -4), expr=SM2, pose=embrace),
    # on the terrace and the deck
    person('d6', 'm9', 'd2', age=45, weight=.60, muscle=.55, height=.58, seed=231, face=15, robe=ROBE, slip=(.02, .022, .03), chest=.4, gaze=(-4, -10), expr=SM, pose=d_lean),
    person('d7', 'm3', 'd4', 'm3', age=26, weight=.42, muscle=.68, height=.62, seed=239, face=2, slip=(.02, .02, .022), chest=.3, gaze=(0, -4), pose=d_film),
    person('d8', 'm7', 'd3', 'm7', age=52, weight=.98, muscle=.52, height=.52, seed=241, face=11, slip=(.03, .05, .12), chest=.8, hipw=.215,
           shape={'stomach/stomach-pregnant-incr': .52, 'stomach/stomach-tone-decr': .9, 'torso/torso-vshape-decr': .8, 'torso/torso-scale-depth-incr': .35, 'torso/torso-muscle-pectoral-incr': .4}, gaze=(8, -3), expr=SM, pose=d_hips),
    person('d9', 'w10', 'd2', 'w10', age=34, weight=.46, muscle=.5, height=.50, cup=.5, seed=251, face=8, robe=ROBE, slip=(.02, .022, .03), gaze=(7, -3), expr=SM, pose=d_cross),
]
CROWD = {c['name']: c for c in NEW}
