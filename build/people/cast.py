"""The people. Bathers stand or sit with their shoulder joints `sh` metres above the water; everybody looks along +Z.
Poses get targets for the wrists in metres: x to the figure's left, y above the water, z forward, origin between the shoulders."""
import numpy as np
from rigpose import E_, Ro


class At:
    """targets relative to shoulders and water"""
    def __init__(s, P, g): P.solve(); s.P, s.g = P, g; a, b = P.p[P.ix['upperarm01.L']], P.p[P.ix['upperarm01.R']]; s.o = (a + b) / 2; s.o[1] -= g.c.get('sh', .12)
    def __call__(s, x, y, z): return s.o + [x, y, z]


def under(P, W, sd, x=.10, y=-.42, z=.30, curl=24):
    k = 1 if sd == 'L' else -1; P.arm(sd, W(k * x, y + W.g.c.get('sh', .12), z), (k, -.75, -.25), fingers=(-k * .8, -.15, .6), palm=(0, -.5, -.6)); P.fingers(sd, curl)
def float_(P, W, sd, x=.42, z=.30):
    k = 1 if sd == 'L' else -1; P.arm(sd, W(k * x, -.07, z), (k * .5, -1, -.4), fingers=(k * .45, -.12, 1), palm=(0, -1, .1)); P.fingers(sd, 14, 3)
def onrim(P, W, sd, x=.60, z=-.26, y=.215, curl=16, dirz=.35):
    k = 1 if sd == 'L' else -1; P.arm(sd, W(k * x, y, z), (k * .1, -.45, -1), fingers=(k * .95, -.10, dirz), palm=(0, -1, .05)); P.fingers(sd, curl, 2)


def stand(turn=0, nod=2, tilt=0, bend=5, lean=0, l=under, r=under, side=0):
    def f(P, g):
        P.spine(bend, lean, turn * .14).head(turn * .86, nod - bend * .6, tilt - lean * .5); W = At(P, g); l(P, W, 'L'); r(P, W, 'R'); return P
    return f


def rim(turn=0, nod=0, tilt=0, l=onrim, r=onrim, bend=-7):
    def f(P, g):
        P.spine(bend, 0, turn * .1).head(turn * .9, nod - bend * .7, tilt).shoulders(((9 if l is onrim else 0), (9 if r is onrim else 0)), ((-8 if l is onrim else 0), (-8 if r is onrim else 0))); W = At(P, g); l(P, W, 'L'); r(P, W, 'R'); return P
    return f


def relax(P, g): P.spine(-15).head(10, -13, 5).shoulders((4, 4), (0, 0)); W = At(P, g); under(P, W, 'L', .16, -.40, .26); under(P, W, 'R', .10, -.44, .30); return P


def folded(turn=0, nod=6, tilt=0):
    def f(P, g):
        P.spine(15, 0, 0).head(turn, nod - 11, tilt).shoulders((7, 7), (14, 14)); W = At(P, g); P.arm('L', W(-.055, .212, .375), (1, -.55, -.2), fingers=(-1, -.04, -.05), palm=(0, -1, .1)); P.arm('R', W(.075, .258, .335), (-1, -.45, -.25), fingers=(1, -.22, -.10), palm=(0, -1, .1)); P.fingers('L', 12); P.fingers('R', 22); return P
    return f


def side(sd='L', turn=0, nod=0, tilt=0):
    """sits sideways to the wall, one forearm on the coping"""
    k = 1 if sd == 'L' else -1; o = 'R' if sd == 'L' else 'L'
    def f(P, g): P.spine(4, -4 * k, turn * .1).head(turn * .9, nod - 2, tilt).shoulders((10, 0) if k > 0 else (0, 10)); W = At(P, g); P.arm(sd, W(k * .36, .215, .27), (k * .9, -.4, -.5), fingers=(-k * .25, -.10, 1), palm=(0, -1, 0)); P.fingers(sd, 20); under(P, W, o); return P
    return f


def swim(P, g):
    P.glob['root'] = E_(64, 0, 0); P.spine(-12).head(6, -52, 0, .62).shoulders((6, 6), (10, 10)); W = At(P, g)
    for sd, k in (('L', 1), ('R', -1)): P.arm(sd, W(k * .30, -.13, .42), (k, -.35, -.2), fingers=(k * .30, -.05, 1), palm=(k * .4, -1, 0)); P.fingers(sd, 6)
    return P


def talk(turn=0, nod=0, tilt=0, sd='R'):
    k = 1 if sd == 'L' else -1; o = 'R' if sd == 'L' else 'L'
    def f(P, g): P.spine(5, 0, turn * .14).head(turn * .86, nod - 3, tilt); W = At(P, g); P.arm(sd, W(k * .20, .10, .34), (k * .7, -1, -.2), fingers=(k * .22, .75, .75), palm=(-k * .55, .45, -.55)); P.fingers(sd, 24, 4); under(P, W, o); return P
    return f


def comb(P, g):
    """smooths the wet hair back with both hands"""
    P.spine(-2).head(-8, -4, 3).shoulders((20, 18), (4, 4)); P.solve(); H = P.R[P.ix['head']]; c = H.apply(np.array([0, g.V[:13380, 1].max() - .035, .055]) - P.h[P.ix['head']]) + P.p[P.ix['head']]
    for sd, k in (('L', 1), ('R', -1)): P.arm(sd, c + H.apply([k * .105, -.012, .040]), (k, .10, .55), fingers=H.apply([-k * .55, .42, -.80]), palm=H.apply([-k * .75, -.65, -.05])); P.fingers(sd, 16, 3)
    return P


def neck(turn=0, sd='R'):
    k = 1 if sd == 'L' else -1; o = 'R' if sd == 'L' else 'L'
    def f(P, g): P.spine(2, 0, turn * .1).head(turn * .9, 3, -6 * k).shoulders((12, 0) if k > 0 else (0, 12)); W = At(P, g); n = P.p[P.ix['neck01']]; P.arm(sd, n + [k * .085, .062, -.045], (k, -.25, .75), fingers=(-k * .75, .15, -.65), palm=(-k * .6, -.35, .5)); P.fingers(sd, 26); under(P, W, o); return P
    return f


C = lambda **k: k
SM, SM2 = {'mouth-corner-puller': .28}, {'mouth-corner-puller': .5, 'eye-{s}-slit': .35}
CAST = [
    # ---- in the water: men
    C(name='m1', gender=1, age=36, weight=.55, muscle=.62, height=.6, tone='fair', skin=dict(ym=.5, mm=.5), seed=3, face=13, eye='brown', hair=dict(flow='crown', col='dark'), beard=dict(style='full', len=0, dens=.9, alpha=.45), chest=.8, sh=.15, expr=SM, gaze=(-6, -4), pose=rim(-22, 2, -3)),
    C(name='m2', gender=1, age=66, weight=.78, muscle=.42, height=.45, tone='pale', skin=dict(om=.7, mm=.3), seed=12, face=6, eye='blue', flush=.9, hair=dict(flow='crown', col='white', vol=.25, n=80, short=1.7, dens=.85, thin=.25, line=dict(recede=3.4, crown=6.5)), brow=dict(col=(.30, .285, .265), dens=.8), chest=.5, sh=.13, gaze=(5, -3), expr=C(**{'mouth-corner-puller': .12}), pose=rim(20, 3, 2, under, under, -4)),
    C(name='m3', gender=1, age=29, weight=.46, muscle=.72, height=.62, tone='olive', skin=dict(ym=.8, mm=.2), seed=21, face=16, eye='brown', hair=dict(flow='back', col='black', n=110), beard=dict(style='full', len=.35, dens=1.), brow=dict(thick=.55), chest=.7, sh=.20, expr=SM2, gaze=(6, -2), pose=talk(26, 1, 4, 'R')),
    C(name='m4', gender=1, age=54, weight=.88, muscle=.5, height=.5, tone='fair', skin=dict(mm=.8, om=.2), seed=33, face=10, eye='grey', flush=1.0, hair=dict(flow='crown', col='salt', hidden=True), hat=dict(type='swimcap', col=(.42, .018, .016)), beard=dict(style='moustache', len=.35, dens=1.1, col='salt'), brow=dict(col=(.10, .085, .07)), chest=.7, sh=.10, gaze=(0, -6), pose=stand(-14, 3, 0, 4)),
    C(name='m5', gender=1, age=23, weight=.40, muscle=.55, height=.55, race=(0, .55, .45), tone='medium', skin=dict(am=.7, ym=.3), seed=41, face=5, eye='dark', hair=dict(flow='crown', col='black', sweep=1.4, fringe=1.5, short=3.2, vol=.5), brow=dict(dens=.9), sh=.05, expr=SM2, gaze=(-8, 0), pose=stand(-28, 0, -4, 3, 0, float_, under)),
    C(name='m6', gender=1, age=47, weight=.62, muscle=.55, height=.52, tone='medium', skin=dict(mm=1.), seed=55, face=4, eye='green', hair=dict(flow='crown', col='brown', hidden=True), hat=dict(type='cap', col=(.030, .055, .135), front=161.8, rear=153.4), beard=dict(style='full', len=0, dens=.8, alpha=.4), chest=.4, sh=.16, gaze=(8, -4), pose=side('L', -34, 2, 0)),
    C(name='m7', gender=1, age=59, weight=.52, muscle=.48, height=.55, tone='tan', skin=dict(mm=.5, om=.5), seed=62, face=14, eye='brown', hair=dict(flow='back', col='grey', line=dict(recede=1.6), thin=.12, vol=.36), beard=dict(style='full', len=.45, dens=1.05, col='grey'), brow=dict(col=(.13, .12, .11)), chest=.6, sh=.12, expr=SM, gaze=(-5, -8), pose=rim(-12, 5, 2, onrim, under)),
    # ---- in the water: women
    C(name='w1', gender=0, age=28, weight=.42, muscle=.5, height=.5, cup=.5, tone='fair', skin=dict(yf=1), seed=8, face=9, eye='green', hair=dict(flow='tie', tie=(0, 156.5, -5.), col='brown', bun=dict(r=2.6)), suit=dict(type='bikini', col=(.012, .10, .11)), expr=SM2, sh=.13, gaze=(6, -2), pose=stand(30, 1, 5)),
    C(name='w2', gender=0, age=63, weight=.80, muscle=.4, height=.42, cup=.7, firm=.3, tone='pale', skin=dict(of=.7, mf=.3), seed=17, face=5, eye='blue', flush=.8, hair=dict(flow='crown', col='grey', short=3.4, vol=.6, n=230, sweep=.6, fringe=1.4), suit=dict(type='onepiece', col=(.010, .014, .055), strap=2.2, trim=(.5, .5, .5), trimw=.45), sh=.16, gaze=(-4, -3), expr=SM, pose=rim(-18, 3, -4, under, under, -3)),
    C(name='w3', gender=0, age=41, weight=.50, muscle=.45, height=.5, cup=.6, tone='fair', skin=dict(mf=.6, yf=.4), seed=26, face=13, eye='hazel', hair=dict(flow='part', part=.6, col='chestnut', hang=dict(len=24, n=50)), suit=dict(type='onepiece', col=(.006, .006, .007), strap=1.1), sh=.02, expr=C(**{'eye-{s}-closure': 1., 'mouth-corner-puller': .18}), pose=relax),
    C(name='w4', gender=0, age=25, weight=.40, muscle=.55, height=.55, cup=.45, tone='pale', skin=dict(yf=1), seed=37, face=18, eye='blue', freckle=.5, hair=dict(flow='tie', tie=(0, 165.5, .5), col='blond', lift=.4, bun=dict(r=2.9, turns=2.0)), brow=dict(col=(.10, .062, .034)), suit=dict(type='bikini', col=(.30, .012, .030)), sh=.255, gaze=(0, 0), expr=SM, pose=folded(-12, 4, 6)),
    C(name='w5', gender=0, age=35, weight=.55, muscle=.5, height=.5, cup=.6, race=(.45, 0, .55), tone='brown', skin=dict(bf=.6, mf=.4), seed=44, face=1, eye='dark', hair=dict(flow='tie', tie=(0, 160., -4.2), col='black', wave=.55, wl=1.1, vol=.6, bun=dict(r=3.4, turns=1.5)), brow=dict(thick=.42), suit=dict(type='onepiece', col=(.33, .20, .015), strap=1.3), sh=.17, expr=SM2, gaze=(-6, -2), pose=talk(-28, 0, -4, 'L')),
    C(name='w6', gender=0, age=31, weight=.44, muscle=.55, height=.52, cup=.5, tone='medium', skin=dict(yf=.7, mf=.3), seed=52, face=10, eye='brown', hair=dict(flow='back', col='dark', hang=dict(len=20, n=44, wide=80)), suit=dict(type='bikini', col=(.45, .43, .40), print=(.05, .12, .20), print2=(.40, .10, .10)), sh=.16, expr=C(**{'eye-{s}-closure': .85}), pose=comb),
    C(name='w7', gender=0, age=57, weight=.62, muscle=.42, height=.46, cup=.6, firm=.35, tone='fair', skin=dict(mf=.5, of=.5), seed=68, face=6, eye='grey', flush=.9, hair=dict(flow='back', col='light', hidden=True), hat=dict(type='beanie', col=(.36, .33, .29), col2=(.30, .02, .025), band=.52, pom=True, pomcol=(.40, .37, .33)), suit=dict(type='onepiece', col=(.05, .012, .05), strap=1.8), sh=.08, gaze=(5, -5), expr=SM, pose=stand(16, 2, 3, 2)),
    C(name='w8', gender=0, age=33, weight=.42, muscle=.58, height=.55, cup=.45, tone='fair', skin=dict(yf=.8, mf=.2), seed=73, face=1, eye='grey', hair=dict(flow='tie', tie=(0, 157., -5.), col='light', pony=dict(len=20)), suit=dict(type='onepiece', col=(.01, .02, .09), strap=1.2, low=122), sh=-.005, gaze=(0, -4), pose=swim),
]
