"""The guests that move. Faces and bodies are new (other numbers for face, age, weight), their pictures are those of the standing guests: every
figure shares the same texture layout, so the head may take its colours from one slot of the atlas and body and clothes from others."""
import numpy as np, cast
from cast import C, Body
from rigpose import E_, N_, Ro
from motion import legs, arms_down, loose, rest_free
OLD = {c['name']: c for c in cast.CAST}


def person(name, head, body, **k):
    """head: whose head picture (hair, beard, eyes, skin), body: whose body picture"""
    c = {q: v for q, v in OLD[head].items() if q not in ('pose', 'sh', 'kind', 'suit', 'low', 'off', 'name', 'gaze', 'expr', 'hat')}; c.update(name=name, kind='deck', slots=dict(head=head, body=body, cloth=body, slip=body), wet=.28); s = k.pop('slots', {}); c.update(k); c['slots'].update(s); return c


# ---- rest poses. What the arms hold stays where it is, so the rest pose is the pose of the arms while walking
def arms_free(P, g): legs(P); arms_down(P, **g.c.get('arms', {})); return P


def collar(P, g):
    """bathrobe in the cold: the right hand keeps the collar closed, the left arm lies across the belly"""
    legs(P); P.spine(5).head(0, 1).shoulders((7, 7), (9, 9)); W = Body(P)
    P.arm('R', W(-.012, -.085, .150), (-1, -1.1, .10), fingers=W.R.apply([.62, .62, -.22]), palm=W.R.apply([.30, .12, -1])); P.fingers('R', 46, 0, 26); P.arm('L', W(-.085, -.315, .180), (1, -.75, -.15), fingers=W.R.apply([-1, .10, -.16]), palm=W.R.apply([0, .1, -1])); P.fingers('L', 24); return P


def wrapped(P, g):
    """arms folded on the chest under the towel"""
    legs(P); P.spine(7).head(0, 0).shoulders((12, 12), (13, 13)); W = Body(P)
    P.arm('L', W(-.120, -.245, .190), (1, -.95, .05), fingers=W.R.apply([-.95, .22, -.25]), palm=W.R.apply([0, .15, -1])); P.arm('R', W(.120, -.205, .212), (-1, -.95, .05), fingers=W.R.apply([.95, .22, -.25]), palm=W.R.apply([0, .15, -1])); P.fingers('L', 34); P.fingers('R', 38); return P


def behind(P, g):
    """an elderly gentleman: hands clasped behind the back"""
    legs(P); P.spine(5).head(0, 2).shoulders((0, 0), (-10, -10)); W = Body(P)
    P.arm('L', W(.055, -.425, -.165), (1, -.25, -.55), fingers=W.R.apply([-.80, -.55, .10]), palm=W.R.apply([-.10, .20, -1])); P.arm('R', W(-.030, -.400, -.190), (-1, -.25, -.55), fingers=W.R.apply([.80, -.55, .10]), palm=W.R.apply([.10, .20, -1])); P.fingers('L', 34); P.fingers('R', 34); return P


def wide(P, g):
    """a swimmer: arms stretched out sideways, half way between all the places where a stroke takes them"""
    P.shoulders((4, 4), (4, 4)); P.solve()
    for sd, k in (('L', 1), ('R', -1)): S = P.p[P.ix['upperarm01.' + sd]]; l = sum(np.linalg.norm(P.J(a + '.' + sd) - P.J(b + '.' + sd)) for a, b in (('lowerarm01', 'upperarm01'), ('wrist', 'lowerarm01'))); P.arm(sd, S + N_([k, .04, .30]) * l * .975, (k * .1, -.35, -1), fingers=(k, .0, .34), palm=(0, -1, .08)); loose(P, sd, 7, -3, (.6, .8, .9, 1.))
    return P


def swimmer(name, slot, **k):
    c = {q: v for q, v in OLD[slot].items() if q not in ('pose', 'sh', 'low', 'off', 'name', 'gaze', 'expr', 'suit')}; c.update(name=name, slots=dict(head=slot, body=slot), sh=0., cut=-.55, swims=True, pose=wide); suit = OLD[slot].get('suit')
    if suit: c['suit'] = {q: v for q, v in suit.items() if q != 'low'}
    s = k.pop('style', {}); c.update(k); c['style'] = s; return c


ROBE = dict(col=(.70, .69, .665))
WALK = {c['name']: c for c in [
    # a couple in bathrobes
    person('him', 'm9', 'd2', age=39, weight=.58, muscle=.56, height=.60, face=31, robe=ROBE, slip=(.02, .02, .03), chest=.4, pose=arms_free, arms=dict(out=.055), style=dict(ratio=.0063, width=.05, swing=13, lean=2.5, sway=.022, heel=15, push=52, elbow=6), tint=(1.0, .99, .965)),
    person('her', 'w6', 'd5', age=31, weight=.46, muscle=.48, height=.50, cup=.30, face=33, robe=ROBE, suit=dict(type='onepiece', col=(.015, .016, .02), strap=1.7), slip=(.30, .02, .05), slots=dict(cloth='d2', slip='d1'), pose=arms_free, arms=dict(out=.055), style=dict(ratio=.0063, width=.036, swing=12, drop=5.4, twist=5.5, lean=2, heel=14, push=52, elbow=8), tint=(.70, .80, .97)),
    # hurries over the deck in a bathrobe, a hand at the collar
    person('robe', 'w9', 'd5', age=36, weight=.50, muscle=.5, height=.50, cup=.30, face=36, race=(0, .35, .65), robe=ROBE, suit=dict(type='onepiece', col=(.015, .016, .02), strap=1.7), slip=(.02, .02, .03), slots=dict(cloth='d2', slip='d3'), pose=collar, style=dict(ratio=.0056, width=.034, lean=7, leanGo=2.5, drop=4.6, twist=5, counter=4, heel=17, push=56, hold=[0, 0, 0, 0, 2.2, 0, 0], look=[0, 6, 0]), tint=(.98, .80, .77)),
    # runs from the warm water to the changing rooms, wrapped in a towel
    person('towel', 'm3', 'd4', age=27, weight=.44, muscle=.66, height=.60, face=40, suit=dict(type='shorts', col=(.30, .035, .02)), scarf=dict(col=(.58, .57, .53)), slip=(.02, .02, .03), pose=wrapped, chest=.35, style=dict(ratio=.0055, width=.045, lean=5, leanGo=2, counter=3.5, heel=18, push=58, hold=[0, 0, 0, 0, 1.4, 0, 0], look=[0, 7, 0]), tint=(1., .99, .97)),
    # walks to the steps, down into the thermal pool, through it and out again
    person('wader', 'd5', 'd5', age=38, weight=.47, muscle=.54, height=.52, cup=.55, face=44, suit=dict(type='onepiece', col=(.015, .016, .02), strap=1.7), slip=None, pose=arms_free, arms=dict(out=.03), style=dict(ratio=.0062, width=.036, drop=5.0, twist=5.2, swing=17, heel=15, push=55)),
    # strolls along the leisure pool, hands behind the back
    person('old', 'm10', 'd2', age=68, weight=.64, muscle=.42, height=.46, face=47, robe=ROBE, slip=(.02, .02, .03), pose=behind, chest=.4, style=dict(ratio=.0060, width=.055, lean=5, sway=.026, drop=3.2, twist=3.5, counter=2.5, heel=12, push=46, kneeLand=9, kneeMid=14, hold=[0, 0, 0, 0, 1.0, 0, 0], look=[0, 5, 0]), tint=(.72, .84, .76)),
]}
# in the lanes of the swimming pool; only what may come out of the water
WALK.update({c['name']: c for c in [
    swimmer('swim1', 'w10', age=41, weight=.56, muscle=.48, height=.50, cup=.55, face=52, style=dict(stroke='breast', beat=2.5)),
    swimmer('swim2', 'w8', age=29, weight=.44, muscle=.60, height=.56, cup=.42, face=55, style=dict(stroke='crawl', beat=2.7)),
    swimmer('swim3', 'm2', age=71, weight=.74, muscle=.45, height=.48, face=58, style=dict(stroke='breast', beat=2.9)),
]})
