"""Czigler side (z<0), pool rims, statue platforms, cascade and paving. Measures: the photogrammetry scan, detail: photographs.
The building is mirrored about x = AX (0.4), pools and rims about x = 0. The right half is written with real x coordinates and mirrored afterwards."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
from common import *
import common as K
AX = .4
YA, YF, YB, YS, YT = 7.82, 8.2, 8.54, 8.86, 9.2           # architrave, frieze, bed mould, soffit, top of the main cornice
WW, TD, TC, PC, IG = 'wood_white', 'tile_dark', 'tile_cream', 'plaster_cream', 'iron_green'
ZW, ZP, ZA, ZW2, ZB = -29.42, -25.2, -25.93, -26.75, -26.68   # wing, dome pavilion, small corner blocks, double window bay, three-window block
G0 = Line(0, 0, 0, 1)                                      # plan space: s = x, d = z
def wz(z): return Line(0, z, 0, 1)                         # wall facing the pool, s = x
def wl(x): return Line(x, 0, -1, 0)                        # wall facing -x, s = z
def wr(x): return Line(x, 0, 1, 0)                         # wall facing +x, s = -z

def mirror(o, k0, ax=AX):
    """adds the mirror image (about x = ax) of all primitives from index k0 on"""
    for p in o.p[k0:]:
        q = dict(p); sz = p['sz']; fs = np.concatenate([[0], np.cumsum(sz)[:-1]]); f = np.repeat(np.arange(len(sz)), sz); i = 2*fs[f]+sz[f]-1-np.arange(int(sz.sum()))
        q['V'] = p['V']*np.array([-1., 1, 1]); q['W'] = p['W']*np.array([-1., 1, 1])+np.array([2*ax, 0, 0]); q['L'] = p['L'][i]; q['uv0'] = p['uv0'][i]; q['uv1'] = p['uv1'][i]
        F = p['F'].copy(); F[:, 0] *= -1; F[:, 3] *= -1; F[:, 6] *= -1; F[:, 0:3] *= -1; q['F'] = F; o.p.append(q)
        o.stat[o.tag+' (mirror)'] = o.stat.get(o.tag+' (mirror)', 0)+int((sz-2).sum())

def tagged(o, name, dens=1.): o.tag = name; TAGD[name] = dens

# ------------------------------------------------------------------ small parts
def mullions(o, path, x0, x1, y0, y1, d, nx=3, bars=(.18, .5, .84), mat=IB, fr=.05, bw=.022, gmat=GW, tilt=0.):
    """one casement: frame, thin glazing bars (more of them near top and bottom), one pane quad per cell; tilt: leans in at the top (radians)"""
    p = path
    if tilt:
        q_ = rect(x0-.012, x1+.012, y0-.012, y1+.012); pane(o, path, q_, d-.32, gmat); o.curve(path, q_, [(0, d-.325), (0, d+.03)], mat, closed=True, uv='box', dens=.4)
        f = path.frame(0, 0) if not path.ds else path.frame((x0+x1)/2, 0); s = (x0+x1)/2; w = f.map(np.array([[s if not path.ds else 0., y0, d]]))[0]; n = f.basis(np.zeros(1))[0][6:9]
        p = Tilt(w, n*math.cos(tilt)+np.array([0, math.sin(tilt), 0])); x0, x1, y0, y1, d = x0-s, x1-s, 0., y1-y0-.02, 0.
    q = rect(x0, x1, y0, y1); o.curve(p, q, [(-fr, d), (-fr, d+.04), (0, d+.04), (0, d-.03)], mat, closed=True, uv='box', dens=.4)
    X = np.linspace(x0+fr, x1-fr, nx+1); H = [y0+fr]+[y0+fr+(y1-y0-2*fr)*b for b in bars]+[y1-fr]
    for x in X[1:-1]: bar(o, p, (x, H[0]), (x, H[-1]), bw, d, d+.02, mat, .3)
    for y in H[1:-1]: bar(o, p, (X[0], y), (X[-1], y), bw, d, d+.018, mat, .3)
    for i in range(nx):
        for j in range(len(H)-1): pane(o, p, rect(X[i], X[i+1], H[j], H[j+1]), d+.003, gmat)

def fanlight(o, path, c, ys, r, d, mat=IB, spokes=6, rings=(.3, .52), fr=.05, bw=.024, gmat=GW, base=True, n=14):
    """half round light: frame, spokes, two inner rings"""
    A = [pi-pi*i/n for i in range(n+1)]; P = lambda q, a: (c+q*math.cos(a), ys+q*math.sin(a))
    o.curve(path, [P(r, a) for a in A], [(-fr, d), (-fr, d+.04), (0, d+.04)], mat, uv='box', dens=.4)
    if base: bar(o, path, (c-r, ys+fr/2), (c+r, ys+fr/2), fr, d, d+.04, mat, .4)
    rr = [r*q for q in rings]
    for q in rr: o.curve(path, [P(q, pi-pi*i/8) for i in range(9)], [(-bw/2, d), (-bw/2, d+.022), (bw/2, d+.022), (bw/2, d)], mat, uv='box', dens=.3)
    for k in range(1, spokes):
        a = pi*k/spokes; bar(o, path, P(rr[0], a), P(r-fr/2, a), bw, d, d+.02, mat, .3)
    R0 = rr+[r]
    for k in range(spokes):
        a0, a1 = pi-pi*k/spokes, pi-pi*(k+1)/spokes; e = 1/math.cos((a0-a1)/2)*.99
        for q0, q1 in zip(R0, R0[1:]): pane(o, path, [P(q0, a0), P(q1*(e if q1 == r else 1), a0), P(q1*(e if q1 == r else 1), a1), P(q0, a1)], d+.003, gmat)
    for a0, a1 in ((pi, pi/2), (pi/2, 0)): pane(o, path, [(c, ys), P(rr[0], a0), P(rr[0]*1.05, (a0+a1)/2), P(rr[0], a1)], d+.003, gmat)

def flat(o, path, s0, s1, y0, y1, d, mat=Y, holes=(), dens=1.): o.poly(path, [(s0, y0), (s1, y0), (s1, y1), (s0, y1)], mat, d, holes=holes, dens=dens)

def strip(o, path, s, w, y0, y1, d=.09, d0=-.02, mat=Y, foot=True):
    """banded pilaster"""
    a, b = s-w/2, s+w/2; banded(o, path, a, b, y0+(.3 if foot else 0), y1, d, mat, pitch=.43, g=.028, d0=d0)
    if foot: banded(o, path, a-.0, b+.0, y0, y0+.3, d+.012, mat, pitch=.3, g=.02, d0=d0)

def architrave(o, path, s0, s1, pils, y=YA, dp=.09, back=-.02, ends=(False, False), mat=Y):
    """architrave whose fillets step forward over the pilasters; pils: [(centre, width)]"""
    pl = [(s0, back)]
    for c, w in pils:
        a, b = max(c-w/2-.0, s0), min(c+w/2+.0, s1)
        for q in ((a, back), (a, dp), (b, dp), (b, back)):
            if q != pl[-1]: pl.append(q)
    if pl[-1] != (s1, back): pl.append((s1, back))
    h = YF-y; k = h/.38; pr = [(0, y), (.03, y+.01), (.03, y+.11*k), (.05, y+.12*k), (.05, y+.24*k), (.07, y+.255*k), (.1, y+.32*k), (.1, y+h-.02), (-.09, y+h)]
    o.mould(path, pl, pr, mat, caps=ends)

CORN = [(-.17, YF), (0, YF), (0, YB), (.03, YB+.01), (.03, YB+.045)]+prof(.03, YB+.045, ('ov', .07, .08), ('v', .02), ('h', .03))[1:]+[(.13, YS)]
CORN2 = [(.13, YS), (.56, YS), (.56, YS-.03), (.6, YS-.03), (.6, YS+.1), (.62, YS+.115)]+prof(.62, YS+.12, ('cy', .11, .15))[1:]+[(.745, YS+.285), (.745, YT)]
def cornice(o, plan, path=G0, gutter=False, caps=(False, False), top=True):
    """main cornice along plan [(x,z)], the pool on the left of travel"""
    o.mould(path, plan, CORN, Y, caps=caps); o.mould(path, plan, CORN2, Y, caps=caps)
    o.mould(path, plan, [(.745, YT-.012), (.765, YT-.012), (.765, YT+.012), (.1, YT+.09)] if top else [(.745, YT-.012), (.765, YT-.012), (.765, YT+.012), (.6, YT+.03)], ZN, caps=(False, False), dens=.5)
    if gutter: o.mould(path, plan, [(.70, YT-.0), (.79, YT+.0), (.84, YT+.05), (.84, YT+.12), (.81, YT+.12), (.8, YT+.06), (.68, YT+.05)], CU, caps=(False, False), dens=.6)

def brackets(o, path, S, d=0., w=.46, y=YS, h=.17, out=.42, mat=SL):
    """light stone blocks under the eave with a row of drops at the front"""
    for s in S:
        o.box(path, s-w/2, s+w/2, y-h, y+.0, d+.1, d+.13+out, mat, c=.012, back=False, bottom=True, top=False, dens=.55)
        for k in range(4): x = s-w/2+w*(k+.5)/4; o.box(path, x-w*.085, x+w*.085, y-h-.035, y-h+.002, d+.13+out-.16, d+.13+out-.03, mat, c=0, back=True, bottom=True, top=False, cell=(3, 3))

def basement(o, path, s0, s1, wins, stone=True, H=2.03, d=.13, hw=.52, y0=.6, ys=1.05, caps=(True, True), plinth=True, first=0):
    """foot of the wall: plinth courses, big ashlar with voussoired half round cellar windows, coping that climbs over the key stones.
    stone: grey ashlar (apse, wing, dome pavilion), otherwise yellow plaster above a stone plinth. wins: [centre or (centre, half width)]"""
    W = [(w if isinstance(w, tuple) else (w, hw)) for w in wins]; m = SG if stone else Y; yp = .56; yt = H-.31
    if plinth:
        S = [s0]
        o.mould(path, [(s0, 0), (s1, 0)], [(d-.02, 0), (d+.1, 0), (d+.1, .22), (d+.085, .245), (d+.05, .25), (d+.05, .5), (d+.03, .54), (d-.01, yp)], SL if not stone else SL, caps=caps)
    polys = []; outs = []
    for c, r in W:
        w = .3; n = 7; y1 = ys; O = sg.Polygon(arch(c, r+w, yp, y1, n=2*n)); outs.append(O); f = lambda q, a: (c+q*math.cos(a), y1+q*math.sin(a))
        for i in range(n):
            if i == n//2: continue
            a0, a1 = pi-pi*i/n, pi-pi*(i+1)/n; am = (a0+a1)/2; polys.append([f(r, a0), f(r+w, a0), f(r+w, am), f(r+w, a1), f(r, a1), f(r, am)])
        a0 = pi-pi*(n//2)/n; k = [f(r, a0), (c-.29, H+.24), (c+.29, H+.24), f(r, pi-a0)]; outs.append(sg.Polygon(k)); o.slab(path, k, d-.03, d+.05, m, c=.015)
        for sd in (-1, 1): q = sorted((c+sd*r, c+sd*(r+w))); polys.append([(q[0], yp), (q[1], yp), (q[1], y1), (q[0], y1)])
        P = arch(c, r, y0, y1, n=2*n); o.curve(path, P, [(0, d-.42), (0, d-.008)], m, closed=True, uv='box', ang=30); o.poly(path, rect(c-r, c+r, yp-.02, y0), SL if stone else m, d); o.poly(path, [(c-r, d-.03), (c+r, d-.03), (c+r, d), (c-r, d)], SL if stone else m, y0+.001, plane='sd', dens=.5)
        D = d-.3; o.poly(path, arch(c, r+.01, y0-.01, y1, n=12), IB, D-.1, dens=.2)
        o.curve(path, P, [(-.055, D), (-.055, D+.05), (0, D+.05), (0, D)], WD, closed=True, uv='box', dens=.4)
        o.curve(path, [(c+r*.62*math.cos(pi-pi*i/8), y1+r*.62*math.sin(pi*i/8)) for i in range(9)], [(-.02, D), (-.02, D+.045), (.02, D+.045), (.02, D)], WD, uv='box', dens=.4)
        bar(o, path, (c-r, y1), (c+r, y1), .04, D, D+.045, WD, .4)
        for a in (pi*.3, pi*.7): bar(o, path, f(r*.62, a), f(r, a), .035, D, D+.04, WD, .4)
        for sd in (-1, 1): bar(o, path, (c+sd*r*.62, y0), (c+sd*r*.62, y1), .035, D, D+.04, WD, .4)
        o.poly(path, arch(c, r, y0, y1, n=12), GW, D+.006, dens=.3)
    U = unary_union(outs) if outs else None
    for r_, (a0, a1) in enumerate(((yp, yt), (yt, H))):
        n = max(1, int(round((s1-s0)/(1.5 if stone else 1e3)))); p = (s1-s0)/n; J = sorted({round(min(max(j, s0), s1), 4) for j in [s0, s1]+[s0+(i+(.5 if (r_+first) % 2 else 0))*p for i in range(n+1)]})
        if not stone: J = [s0]+sorted({round(c, 4) for c, _ in W})+[s1] if W else [s0, s1]
        for a, b in zip(J, J[1:]):
            q = sg.box(a, a0, b, a1)
            if U is not None: q = q.difference(U)
            for g in (q.geoms if hasattr(q, 'geoms') else [q]):
                g = g.simplify(1e-4)
                if g.area > 2e-3: polys.append(np.array(g.exterior.coords)[:-1])
    o.blocks(path, polys, d, m, c=.012)
    # coping
    P = [(s0, H)]; sh = [(-.8, 0), (-.68, .015), (-.56, .06), (-.47, .13), (-.42, .22), (-.415, .27)]
    for c, r in W:
        P += [(c+a, H+b) for a, b in sh]+[(c-a, H+b) for a, b in sh[::-1]]; o.poly(path, [(c+a, H-.001+b) for a, b in sh]+[(c-a, H-.001+b) for a, b in sh[::-1]], m, d)
    P.append((s1, H)); P = [q for i, q in enumerate(P) if i == 0 or q[0] > P[i-1][0]+1e-6]; Q = []
    for a, b in zip(P, P[1:]):
        Q.append(a)
        if b[0]-a[0] > .9: Q += [(x, a[1]+(x-a[0])/(b[0]-a[0])*(b[1]-a[1])) for x in sbreaks(path, a[0], b[0])]
    Q.append(P[-1])
    o.curve(path, Q, [(-.03, d-.01), (-.015, d+.05), (0, d+.075), (.03, d+.075), (.045, d+.06), (.075, -.03)], ZN if not stone else SG, ends=True)

def plinth_run(o, plan, d=.13, mat=SL):
    """plinth of the walls along a plan with corners [(x,z)], the pool on the left of travel"""
    o.mould(G0, plan, [(d-.02, 0), (d+.1, 0), (d+.1, .22), (d+.085, .245), (d+.05, .25), (d+.05, .5), (d+.03, .54), (d-.01, .56)], mat, caps=(False, False))

def roundel(o, path, s, y, r, d, mat=SL):
    """wreathed clock-like disc"""
    o.disc(path, s, y, [(r*1.18, d-.02), (r*1.2, d+.06), (r*1.08, d+.09), (r*.94, d+.07), (r*.9, d+.035), (r*.82, d+.045), (0, d+.055)], mat, n=20, dens=.7)

def attic_pier(o, path, s, d, y, h, w=.72, t=.62, mat=SL, faces=('f',)):
    """pier of the stone attic: panel, rounded head with roundel, hanging garland at the sides"""
    q = path.frame(s, d); top = y+h; r = w/2
    pr = [(.07, y), (.07, y+.2), (.03, y+.26), (0, y+.28), (0, top-r)]
    o.mould(q, [(-r, 0), (r, 0), (r, -t), (-r, -t)], pr, mat, closed=True)
    out = [(-r, top-r-.001)]+[(r*math.cos(pi-pi*i/12), top-r+r*math.sin(pi*i/12)) for i in range(13)]+[(r, top-r-.001)]; o.slab(q, [out[0]]+out[2:-2]+[out[-1]], -t, 0., mat, c=.02)
    g = rot(q, pi, 0, 0).frame(0, t); o.poly(g, [out[0]]+out[2:-2]+[out[-1]], mat, 0., dens=.4)
    roundel(o, q, 0, top-r*1.02, r*.62, .0, mat); o.slab(q, rect(-r*.52, r*.52, y+.42, top-r*2.0), -.01, .035, mat, c=.012)
    for k in range(3): x = (k-1)*r*.3; o.box(q, x-.03, x+.03, y+.5, top-r*2.05, .03, .055, mat, c=0, back=False, cell=(3, 6))
    for sd in (-1, 1): o.relief(q, sd*r*.86-.09, y+.75, .18, h-.95-r*.3, h_acanth(9, 14, .07), mat, .0, dens=.5)

def pyramid(o, path, s, d, y, mat=SL, k=1.):
    """stepped block with a small ribbed bud: the acroteria on the roof edges"""
    o.box(path, s-.26*k, s+.26*k, y, y+.16*k, d-.26*k, d+.26*k, mat, c=.02)
    pr = [(.23, .16), (.24, .2), (.2, .24), (.19, .26), (.17, .36), (.12, .47), (.085, .53), (.1, .55), (.075, .59), (.045, .64), (0, .67)]
    o.lathe(path, s, d, [(a*k, y+b*k) for a, b in pr], mat, n=8, dens=.5, a0=pi/8, a1=pi/8+2*pi, f=lambda a, yy, r: r*(1+.05*np.cos(4*a)))

def flat_baluster(o, path, s, d, y0, h, w=.2, t=.17, mat=SL):
    """tapered square baluster with a sunk panel (lower terrace)"""
    y1 = y0+h; a, b = w/2, t/2
    pr = [(.0, y0), (.0, y0+.12), (-.018, y0+.15), (-.05, y1-.2), (-.02, y1-.17), (-.0, y1-.13), (0, y1)]
    o.mould(path, [(s-a, d+b), (s+a, d+b), (s+a, d-b), (s-a, d-b)], pr, mat, closed=True, cell=(9, 9), ang=30)

def terrace_rail(o, path, s0, s1, posts, y0, d, h=.98, w=.3, pitch=.31, mat=SL):
    """balustrade of the lower terrace: flat tapered balusters between panelled posts. posts [(centre, width)]"""
    a = w/2; pb = .14; pr = .17
    for q in ([(s0, d+a), (s1, d+a)], [(s1, d-a), (s0, d-a)]):
        o.mould(path, q, [(.03, y0), (.03, y0+pb*.6), (0, y0+pb), (-.04, y0+pb)], mat, caps=(False, False))
        o.mould(path, q, [(-.04, y0+h-pr), (-.0, y0+h-pr), (.0, y0+h-pr+.03), (.035, y0+h-pr+.05), (.05, y0+h-pr+.08), (.05, y0+h-.03), (.03, y0+h), (-a, y0+h)], mat, caps=(False, False))
    for s_, fl in ((s0, False), (s1, True)):
        o.poly(path, [(d-a-.03, y0), (d+a+.03, y0), (d+a+.03, y0+pb*.6), (d+a, y0+pb), (d-a, y0+pb), (d-a-.03, y0+pb*.6)], mat, s_, plane='dy', flip=fl, dens=.6)
        o.poly(path, [(d-a, y0+h-pr), (d+a, y0+h-pr), (d+a, y0+h-pr+.03), (d+a+.035, y0+h-pr+.05), (d+a+.05, y0+h-pr+.08), (d+a+.05, y0+h-.03), (d+a+.03, y0+h), (d-a-.03, y0+h), (d-a-.05, y0+h-.03), (d-a-.05, y0+h-pr+.08), (d-a-.035, y0+h-pr+.05), (d-a, y0+h-pr+.03)], mat, s_, plane='dy', flip=fl, dens=.6)
    for yy, fl in ((y0+pb, False), (y0+h-pr, True)): o.poly(path, [(s0, d-a+.04), (s1, d-a+.04), (s1, d+a-.04), (s0, d+a-.04)], mat, yy, plane='sd', flip=fl, dens=.6)
    E = [s0]
    for c, pw in posts:
        o.box(path, c-pw/2, c+pw/2, y0+pb-.01, y0+h-pr+.01, d-a+.01, d+a-.01, mat, c=.01, top=False); o.slab(path, rect(c-pw/2+.07, c+pw/2-.07, y0+pb+.1, y0+h-pr-.1), d+a-.02, d+a+.008, mat, c=.012); E += [c-pw/2, c+pw/2]
    E.append(s1)
    for a0, a1 in zip(E[::2], E[1::2]):
        L = a1-a0
        if L < .25: continue
        n = max(1, int(round(L/pitch))); p = L/n
        for i in range(n): flat_baluster(o, path, a0+(i+.5)*p, d, y0+pb, h-pb-pr, mat=mat)

def balus_run(o, path, s0, s1, y0, d, posts, h=1.05, plinth=.3, w=.3, k=1.2, lod=0, tips=(), pitch=.27, pw=.62):
    """stone balustrade of the upper terraces: tall plinth, ringed balusters, posts with bud finials"""
    if plinth: o.box(path, s0, s1, y0, y0+plinth, d-w/2-.04, d+w/2+.04, SL, c=.015)
    E = [s0]
    for c in posts:
        a, b = max(c-pw/2, s0), min(c+pw/2, s1); E += [a, b]; o.box(path, a, b, y0, y0+h+plinth-.14, d-w/2-.07, d+w/2+.07, SL, c=.02, top=False); o.box(path, a-.05, b+.05, y0+h+plinth-.15, y0+h+plinth+.02, d-w/2-.12, d+w/2+.12, SL, c=.03, bottom=True)
        if b-a > .4: o.slab(path, rect(a+.1, b-.1, y0+plinth+.02, y0+h+plinth-.26), d+w/2+.06, d+w/2+.09, SL, c=.012)
    E.append(s1)
    for a, b in zip(E[::2], E[1::2]):
        if b-a > .2: balustrade(o, path, a, b, y0+plinth, d, h, pitch, w=w, lod=lod, k=k)
    for c in tips: pyramid(o, path, c, d, y0+h+plinth+.02, k=1.)

def hood(o, path, c, w, y, d=0., mat=Y, ped=True):
    """bracketed hood over a small window: ledge, two scroll consoles, low scrolled crest"""
    a = w/2
    o.mould(path, [(c-a, d), (c+a, d)], [(-.01, y-.11), (.05, y-.1), (.07, y-.05), (.16, y-.04), (.16, y+.02), (.0, y+.045)], mat, caps=(True, True)); o.mould(path, [(c-a-.02, d), (c+a+.02, d)], [(.0, y+.03), (.185, y+.012), (.185, y+.032), (.0, y+.07)], ZN, caps=(True, True), dens=.5)
    for e in (-1, 1):
        x = c+e*(a-.17)
        o.mould(path, [(x-.09, d), (x+.09, d)], [(-.01, y-.62), (.03, y-.6), (.05, y-.54), (.03, y-.48), (.05, y-.4), (.09, y-.3), (.09, y-.18), (.11, y-.12), (.0, y-.1)], mat, dens=.7)
    if ped:
        o.relief(path, c-a*.62, y+.06, a*1.24, .28, _crest(26, 11, .07), mat, d+.0, dens=.8)

def _crest(nx, ny, h):
    x, y = K.np.meshgrid(np.linspace(-1, 1, nx), np.linspace(0, 1, ny), indexing='ij')
    H = np.where(y < .92*np.sqrt(np.clip(1-(x/.62)**2, 0, 1)), .55, 0)+np.where((y < .62*np.sqrt(np.clip(1-(x/.42)**2, 0, 1))), .35, 0)
    for s in (-1, 1): H = np.maximum(H, scrollh(x*s, y, .72, .28, .3, 1, .6)*.9)
    H[[0, -1]] = 0; H[:, -1] = 0
    return np.where(H > .12, H*h, -.01)

# ------------------------------------------------------------------ straight wing between apse and dome pavilion
def wing(o):
    tagged(o, 'wing'); P = wz(ZW); C = [14.4+3.264*i for i in range(6)]; pil = [(12.75, .5)]+[((a+b)/2, .78) for a, b in zip(C, C[1:])]+[(32.25, .5)]
    x0, x1 = 12.4, 35.9; H = []
    for c in C: H += [rect(c-1.0, c-.14, 6.36, 7.46), rect(c+.14, c+1.0, 6.36, 7.46)]
    flat(o, P, x0, 32.6, 2.0, YA+.02, 0., holes=H); flat(o, P, 32.6, x1, 6.4, YA+.02, 0.)
    for i, c in enumerate(C):
        for k, e in enumerate((-1, 1)):
            a, b = sorted((c+e*.14, c+e*1.0)); o.curve(P, rect(a, b, 6.36, 7.46), [(0, -.24), (0, 0)], Y, closed=True, uv='box')
            mullions(o, P, a+.01, b-.01, 6.37, 7.45, -.2, 3, (.22, .8), tilt=.16 if (i*2+k) % 3 == 1 else 0.)
        # little stone colonnette, sill, panel above, shallow band
        o.lathe(P, c, -.03, [(.11, 6.36), (.11, 6.44), (.075, 6.49), (.085, 6.56), (.075, 7.1), (.09, 7.14), (.08, 7.18), (.13, 7.33), (.14, 7.46)], SL, n=10, dens=.6)
        o.mould(P, [(c-1.08, 0), (c+1.08, 0)], [(-.01, 6.24), (.03, 6.25), (.05, 6.33), (.05, 6.36), (-.01, 6.375)], Y)
        o.curve(P, rect(c-1.02, c+1.02, 7.55, 7.74), [(-.02, -.01), (-.02, .018), (.02, .018), (.02, -.01)], Y, closed=True, uv='box', dens=.6)
        o.mould(P, [(c-1.24, 0), (c+1.24, 0)], [(0, 2.95), (.02, 2.96), (.02, 3.14), (0, 3.15)], Y, dens=.6)
    for c, w in pil: strip(o, P, c, w, 2.03, YA+.02)
    architrave(o, P, x0, x1, pil); basement(o, P, x0, 32.4, C, caps=(False, False))
    brackets(o, P, [x for c in C for x in (c-.82, c+.82)]+[33.2, 34.6]); downpipe(o, P, 29.1, .2, .1, YT-.35, .06)
    o.lathe(P, 29.1, .42, [(.06, YT-.42), (.06, YT+.02)], CU, n=8, cell=(5, 6))

# ------------------------------------------------------------------ small corner block left of the pavilion: window, balustraded roof
def corner_block(o):
    tagged(o, 'corner block'); F = wz(ZA); S = wl(32.3); x0, x1 = 32.3, 35.9; yc = 6.42
    def face(P, a, b, c, pil, ww=.4, y0=3.22, y1=5.06):
        flat(o, P, a, b, 2.0, yc-.2, 0., holes=[rect(c-ww, c+ww, y0, y1)]); o.curve(P, rect(c-ww, c+ww, y0, y1), [(0, -.3), (0, 0)], Y, closed=True, uv='box'); mullions(o, P, c-ww+.01, c+ww-.01, y0+.01, y1-.01, -.25, 3, (.12, .66, .93))
        o.mould(P, [(c-ww-.1, 0), (c+ww+.1, 0)], [(-.01, y0-.16), (.03, y0-.15), (.05, y0-.06), (.08, y0-.05), (.08, y0-.01), (-.01, y0+.01)], Y); hood(o, P, c, 2*ww+.75, 5.52)
        for s, w in pil: strip(o, P, s, w, 2.03, yc-.27)
        for s in np.linspace(a+.35, b-.35, 5): o.mould(P, [(s-.13, 0), (s+.13, 0)], [(0, yc-.45), (.02, yc-.44), (.03, yc-.38), (.07, yc-.28), (.07, yc-.2)], Y, dens=.6)
    face(F, x0, x1, 34.4, [(x0+.42, .84)]); face(S, ZW, ZA, (ZW+ZA)/2-.1, [(ZA-.42, .84)])
    basement(o, F, x0-.13, x1, [34.4], plinth=False); basement(o, S, ZW, ZA+.13, [(ZW+ZA)/2-.1], plinth=False); plinth_run(o, [(x0, ZW), (x0, ZA), (35.8, ZA), (35.8, ZP), (45.7, ZP), (45.7, ZA)])
    pl = [(x0, ZW+.02), (x0, ZA), (x1, ZA)]
    o.mould(G0, pl, [(0, yc-.22), (.03, yc-.21), (.03, yc-.13)]+prof(.03, yc-.13, ('ov', .08, .07), ('v', .02), ('h', .12), ('v', .08), ('cy', .06, .09))[1:]+[(.31, yc+.16), (.0, yc+.2)], Y, caps=(False, False)); o.mould(G0, pl, [(.31, yc+.15), (.33, yc+.15), (.33, yc+.175), (0, yc+.22)], ZN, caps=(False, False), dens=.5)
    o.poly(G0, [(x0, ZW), (x1, ZW), (x1, ZA), (x0, ZA)], ZN, yc+.2, plane='sd', dens=.4); t = yc+.2
    z = -.26; Q = wz(ZA+z); balus_run(o, Q, x0+.42+.0, x1, t, 0., [], plinth=.24, h=.94); R_ = wl(x0+.26); balus_run(o, R_, ZW+.1, ZA-.45, t, 0., [], plinth=.24, h=.94)
    pier_box(o, Q, x0+.3, 0., t, 1.2, .74, .74); pyramid(o, Q, x0+.3, 0., t+1.2)

def pier_box(o, path, s, d, y, h, w, t, mat=SL):
    """square pier with panels on the front and the sides"""
    a, b = w/2, t/2; o.mould(path, [(s-a, d+b), (s+a, d+b), (s+a, d-b), (s-a, d-b)], [(.03, y), (.03, y+.2), (0, y+.24), (0, y+h-.17), (.02, y+h-.16), (.06, y+h-.12), (.06, y+h-.03), (.04, y+h)], mat, closed=True, top=y+h)
    f = path.frame(s, d)
    for k, L in ((0, (w, t)), (1, (t, w)), (3, (t, w))): g = rot(f, k*pi/2, 0, 0).frame(0, L[1]/2); o.slab(g, rect(-L[0]/2+.1, L[0]/2-.1, y+.34, y+h-.28), -.01, .025, mat, c=.012)

# ------------------------------------------------------------------ dome pavilion
def pavilion(o):
    tagged(o, 'pavilion'); P = wz(ZP); c = 40.75; x0, x1 = 35.8, 45.7; r = 1.36; y0, ys = 5.05, 6.45
    flat(o, P, x0, x1, 2.0, YA+.02, 0., holes=[arch(c, r, y0, ys, n=22), rect(c-3.98, c-2.97, 3.0, 7.68), rect(c+2.97, c+3.98, 3.0, 7.68)])
    # window: deep reveal, dark steel grid, arched band and key stone
    o.curve(P, arch(c, r, y0, ys, n=22), [(0, -.42), (0, 0)], Y, closed=True, uv='box', ang=30); d = -.38
    o.poly(P, arch(c, r-.005, y0, ys, n=22), IB, d-.015, dens=.3); X = np.linspace(c-r+.02, c+r-.02, 10); ya = lambda x: ys+math.sqrt(max((r-.02)**2-(x-c)**2, 0.))
    o.curve(P, arch(c, r-.01, y0+.01, ys, n=22), [(-.06, d), (-.06, d+.05), (0, d+.05)], IB, closed=True, uv='box', dens=.4); bar(o, P, (c-r, ys-.02), (c+r, ys-.02), .1, d, d+.05, IB, .4)
    for x in (c-.45, c+.45): bar(o, P, (x, y0), (x, ys), .06, d, d+.045, IB, .4)
    for y in (y0+.24, ys-.3): bar(o, P, (c-r, y), (c+r, y), .028, d, d+.025, IB, .3)
    o.curve(P, [(c+(r-.32)*math.cos(pi-pi*i/16), ys+(r-.32)*math.sin(pi*i/16)) for i in range(17)], [(-.018, d), (-.018, d+.03), (.018, d+.03), (.018, d)], IB, uv='box', dens=.3)
    for a, b in zip(X, X[1:]):
        pane(o, P, rect(a, b, y0+.02, ys-.02), d+.004); m = (a+b)/2; pane(o, P, [(a, ys), (a, max(ya(a), ys+.03)), (b, max(ya(b), ys+.03)), (b, ys)], d+.004)
        if b < X[-1]-.01: bar(o, P, (b, y0), (b, ya(b)), .028, d, d+.028, IB, .3)
    o.curve(P, arch(c, r+.06, ys-.35, ys, n=22), [(0, 0), (0, .035), (.2, .035), (.22, .055), (.27, .055), (.29, 0)], Y, uv='par', ends=True, ang=30)
    for e in (-1, 1): o.slab(P, [(c+e*(r+.05), ys-.75), (c+e*(r+.4), ys-.75), (c+e*(r+.4), ys-.36), (c+e*(r+.05), ys-.36)], -.01, .05, Y, c=.012); o.slab(P, [(c+e*(r+.05), ys-1.0), (c+e*(r+.24), ys-1.0), (c+e*(r+.24), ys-.76), (c+e*(r+.05), ys-.76)], -.01, .035, Y, c=.01)
    o.slab(P, [(c-.24, ys+r-.02), (c+.24, ys+r-.02), (c+.36, YA+.42), (c-.36, YA+.42)], -.02, .15, Y, c=.02); o.slab(P, [(c-.42, YA+.36), (c+.42, YA+.36), (c+.42, YA+.44), (c-.42, YA+.44)], -.02, .19, Y, c=.015)
    o.mould(P, [(c-r-.12, 0), (c+r+.12, 0)], [(-.01, y0-.1), (.05, y0-.09), (.07, y0-.03), (.07, y0), (-.4, y0+.02)], ZN)
    o.curve(P, [(c-1.6, 4.62), (c-.3, 4.62), (c-.2, 4.36), (c, 4.2), (c+.2, 4.36), (c+.3, 4.62), (c+1.6, 4.62)], [(-.02, 0), (-.02, .02), (.02, .02), (.02, 0)], Y, uv='box', dens=.6)
    for e in (-1, 1):
        # blind panel with a roundel
        a, b = sorted((c+e*2.97, c+e*3.98)); recess(o, P, a, b, 3.0, 7.68, 0, .05); o.disc(P, (a+b)/2, 7.08, [(.47, -.05), (.47, -.028), (.44, -.02), (0, -.018)], Y, n=24, dens=.7)
        strip(o, P, c+e*4.47, .95, 2.03, YA+.02, .1); strip(o, P, c+e*2.72, .46, 2.03, YA+.02, .045)
        # giant pilaster with a triglyph-like capital
        s = c+e*2.14; w = .62; o.mould(P, [(s-w/2, -.02), (s-w/2, .15), (s+w/2, .15), (s+w/2, -.02)], [(.03, 2.03), (.03, 2.4), (0, 2.44), (0, 6.95), (.02, 6.96), (.02, 7.02), (0, 7.03), (0, 7.5), (.02, 7.52), (.02, 7.6), (.05, 7.64), (.05, 7.72), (.08, 7.76), (.08, YA+.02)], Y, caps=(False, False))
        for k in range(4): x = s+(k-1.5)*.13; o.lathe(P, x, .15, [(0, 6.87), (.045, 6.88), (.05, 6.92), (.05, 7.42), (.03, 7.46)], Y, n=6, a0=-pi/2, a1=pi/2, dens=.5)
        o.slab(P, rect(s-w/2-.03, s+w/2+.03, 7.4, 7.5), .14, .2, Y, c=.012); o.slab(P, rect(s-.17, s+.17, 6.62, 6.86), .14, .175, Y, c=.012)
    architrave(o, P, x0-.1, x1+.1, [(c-4.47, .95), (c-2.14, .72), (c+2.14, .72), (c+4.47, .95)], dp=.11)
    basement(o, P, x0-.12, x1+.12, [(c, .74)], ys=1.0, plinth=False)
    brackets(o, P, [c-4.35, c-3.1]); brackets(o, P, [c-2.14, c-.7, c+.7, c+2.14], d=.14); brackets(o, P, [c+3.1, c+4.35])
    # sides of the pavilion
    for Q, a, b, s in ((wl(x0), ZW, ZP, ZP-.45), (wr(x1), -ZP, -ZW2+2.9, -ZP+.45)):
        flat(o, Q, a, b, 2.0, YA+.02, 0.); strip(o, Q, s, .95, 2.03, YA+.02, .1); architrave(o, Q, a, b, [(s, .95)], dp=.11); brackets(o, Q, [s-.3 if Q.n[0] < 0 else s+.3, s-1.5 if Q.n[0] < 0 else s+1.5, s-2.7 if Q.n[0] < 0 else s+2.7])
    basement(o, wl(x0), ZA-.2, ZP+.13, [], plinth=False); basement(o, wr(x1), -ZP-.13, -ZA+.2, [], plinth=False)
    # stone attic with roundel piers
    tagged(o, 'attic', .75); y = YT+.1; h = 1.62; zf = ZP+.02; zb = ZW-.08; q = [(32.35, -36.5), (32.35, zb), (x0+.05, zb), (x0+.05, zf), (x1-.05, zf), (x1-.05, zb-.12), (49.75, zb-.12), (49.75, -36.5)]
    pr = [(.05, y-.12), (.05, y+.12), (.02, y+.16), (0, y+.18), (0, y+h-.42), (.02, y+h-.41), (.02, y+h-.36)]+prof(.02, y+h-.36, ('ov', .06, .07), ('v', .02), ('h', .04), ('v', .14), ('l', -.03, .04))[1:]+[(-.3, y+h-.05)]
    o.mould(G0, q, pr, SL, caps=(False, False))
    A = wz(zf)
    for s, w in ((x0+.42, .76), (c-2.2, .58), (c+2.2, .58), (x1-.42, .76)): attic_pier(o, A, s, .1, y-.1, h+.32 if w > .7 else h+.2, w, .7)
    for Q, s in ((wl(x0+.05), zf-.42), (wr(x1-.05), -zf+.42)): attic_pier(o, Q, s, .1, y-.1, h+.32, .76, .7)
    for s, zz in ((32.75, zb), (49.35, zb-.12)): attic_pier(o, wz(zz), s, .1, y-.1, h+.3, .76, .7)
    attic_pier(o, wl(32.35), zb-.42, .1, y-.1, h+.3, .76, .7); attic_pier(o, wr(49.75), -(zb-.12)+.42, .1, y-.1, h+.3, .76, .7)
    # centre piece with a cartouche, panels, small vents
    o.slab(A, [(c-.95, y+h-.2), (c-.75, y+h+.05), (c-.4, y+h+.26), (c+.4, y+h+.26), (c+.75, y+h+.05), (c+.95, y+h-.2)], -.5, .1, SL, c=.03); o.relief(A, c-.72, y+h-.32, 1.44, .55, h_cartouche(26, 16, .12), SL, .1, dens=.8)
    o.slab(A, rect(c-1.7, c+1.7, y+.38, y+h-.6), -.01, .04, SL, c=.02)
    for k in range(5): xx = c+(k-2)*.13; o.box(A, xx-.035, xx+.035, y+.55, y+h-.72, .03, .065, SL, c=0, back=False, cell=(3, 5))
    for e in (-1, 1): a, b = sorted((c+e*2.62, c+e*4.0)); o.slab(A, rect(a, b, y+.38, y+h-.6), -.01, .035, SL, c=.02)
    for zz, a, b in ((zb, 33.3, 35.4), (zb-.12, 46.2, 48.8)):
        B = wz(zz); o.slab(B, rect(a, b, y+.38, y+h-.6), -.01, .035, SL, c=.02); m = (a+b)/2; o.disc(B, m, y+.72, [(.2, .02), (.2, .06), (.16, .07), (0, .065)], SL, n=16, dens=.6)
    for Q, a, b in ((wl(x0+.05), zb+.35, zf-1.0), (wr(x1-.05), -zf+1.0, -zb-.2)): o.slab(Q, rect(a, b, y+.38, y+h-.6), -.01, .035, SL, c=.02); m = (a+b)/2; o.disc(Q, m, y+.72, [(.2, .02), (.2, .06), (.16, .07), (0, .065)], SL, n=16, dens=.6)
    # roofs behind the attic rise to the foot of the dome's drum
    tagged(o, 'roof', .35); yr = y+h-.35
    for a in ([(32.6, zb-.2), (36.0, zb-.2), (36.0, -39.6), (32.6, -39.6)], [(45.4, zb-.3), (49.5, zb-.3), (49.5, -39.6), (45.4, -39.6)], [(36.0, zf-.2), (45.4, zf-.2), (45.4, -29.8), (36.0, -29.8)]): o.poly(G0, a[::-1] if signed(a) < 0 else a, ZN, yr, plane='sd')
    ladder(o, wl(x0+.05), -27.9, .12, YA-1.1, y+h+.5)

def ladder(o, path, s, d, y0, y1, w=.42, mat=IB):
    """roof ladder whose rails bend over at the top like lyre horns"""
    for e in (-1, 1):
        x = s+e*w/2; q = path.frame(x, d)
        P = [(y0, .0), (y1-.7, .0), (y1-.25, .02), (y1-.05, .1), (y1, .24), (y1-.05, .38), (y1-.25, .46), (y1-.55, .47)]
        for (a, da), (b, db) in zip(P, P[1:]): rod2(o, q, (0, a, -da), (0, b, -db), .02, mat)
    n = int((y1-.7-y0)/.33)
    for i in range(n): y = y0+.2+i*.33; q = path.frame(s-w/2, d); rod2(o, q, (0, y, 0), (w, y, 0), .013, mat)

def rod2(o, fr, a, b, r, mat, cell=(3, 7)):
    A = fr.map(np.array([a], float))[0]; B = fr.map(np.array([b], float))[0]; rod(o, A, B, r, mat, cell)

# ------------------------------------------------------------------ the big dome: chamfered square drum, lunettes, ribbed shell, lantern, spire
def dome(o):
    tagged(o, 'dome', .5); cx, cz = 40.75, -34.55; h, cut = 4.85, 1.35; F = Line(cx, cz, 0, 1); y0 = 10.6
    pl = [(-h+cut, h), (h-cut, h), (h, h-cut), (h, -h+cut), (h-cut, -h), (-h+cut, -h), (-h, -h+cut), (-h, h-cut)]
    for a, b, pr in ((0, 0, [(.06, y0), (.06, 11.55), (.0, 11.62), (0, 12.2), (.05, 12.22), (.05, 12.3)]+prof(.05, 12.3, ('ov', .06, .07), ('v', .03), ('l', -.05, .04))[1:]+[(.03, 12.5), (.03, 12.62)]+prof(.03, 12.62, ('ov', .05, .06), ('v', .04), ('l', -.08, .05))[1:]),): o.mould(F, pl, pr, SL, closed=True, ang=30)
    yb, yc = 12.77, 14.5; r = 1.68; ys = 13.0; diag = cut*math.sqrt(2)
    for k in range(4):
        if k == 2: continue
        f = rot(F, k*pi/2).frame(0, h); w = h-cut; Oa = arch(0, r, 12.95, ys, n=20); full = k in (0, 1, 3)
        # face with the lunette under a great segmental arch
        R0 = 3.02; yo = 13.42; out = [(-w, yb), (w, yb), (w, 15.1)]+[(R0*math.sin(a), yo+R0*math.cos(a)) for a in np.linspace(math.acos((15.1-yo)/R0), -math.acos((15.1-yo)/R0), 19)]+[(-w, 15.1)]
        o.poly(f, out, SL, 0., holes=[Oa]); o.curve(f, Oa, [(0, -.42), (0, 0)], SL, closed=True, uv='box', ang=30); d = -.36
        o.curve(f, Oa, [(-.06, d), (-.06, d+.05), (0, d+.05)], IB, closed=True, uv='box', dens=.4); o.poly(f, arch(0, r-.005, 12.95, ys, n=20), IB, d-.015, dens=.3); X = np.linspace(-r+.02, r-.02, 9); yy = lambda x: ys+math.sqrt(max((r-.02)**2-x*x, 0.))
        for yb_ in (ys+.62,): bar(o, f, (-math.sqrt(r*r-.4), yb_), (math.sqrt(r*r-.4), yb_), .07, d, d+.045, IB, .4)
        for a, b in zip(X, X[1:]):
            m0, m1 = yy(a), yy(b); lo = 12.99
            for u0, u1 in ((lo, ys+.62), (ys+.62, 9e9)):
                q = [(a, min(u0, max(m0, lo+.03))), (a, max(min(u1, m0), min(u0, max(m0, lo+.03))+.01)), (b, max(min(u1, m1), min(u0, max(m1, lo+.03))+.01)), (b, min(u0, max(m1, lo+.03)))]
                if max(m0, m1) > u0: pane(o, f, q, d+.004)
            if b < X[-1]-.01: bar(o, f, (b, lo), (b, yy(b)), .04, d, d+.03, IB, .3)
        o.curve(f, arch(0, r+.08, 13.0, ys, n=20), [(0, 0), (0, .06), (.16, .06), (.18, .09), (.26, .09), (.29, 0)], SL, uv='par', ends=True, ang=30)
        A = [(R0*math.sin(a), yo+R0*math.cos(a)) for a in np.linspace(-math.acos((14.75-yo)/R0), math.acos((14.75-yo)/R0), 23)]
        o.curve(f, A, [(-.42, -.02), (-.42, .05), (-.3, .07), (-.27, .12), (-.12, .15), (-.1, .26), (.0, .3), (.06, .38), (.12, .38), (.14, .3), (.16, -.2)], SL, uv='par', ends=True, ang=40)
        o.curve(f, A, [(.13, .36), (.165, .36), (.2, .0), (.26, -1.5)], CU, uv='par', ang=40, dens=.6)
        o.relief(f, -.75, 14.68, 1.5, 1.5, h_cartouche(26, 26, .2), SL, .02, dens=.8)
        for e in (-1, 1): o.relief(f, e*1.55-.65, 14.75, 1.3, .62, h_garland(22, 11, .09), SL, .02, dens=.6)
        # pilaster pieces beside the arch with scroll heads, and the cornice stubs
        for e in (-1, 1):
            a, b = sorted((e*2.25, e*2.75)); o.slab(f, rect(a, b, 12.8, 14.4), -.01, .07, SL, c=.02); o.relief(f, (a+b)/2-.24, 13.85, .48, .5, h_shell(12, 11, .09), SL, .07, dens=.6)
        # scrolled wedge under the string course
            o.relief(f, e*3.0-.45, 11.62, .9, .55, h_shell(16, 10, .09), SL, .01, dens=.6)
        # chamfered corner with rustication, bracket and seated bronze figure
    for k in range(4):
        if k == 2: pass
        g = rot(F, pi/4+k*pi/2).frame(0, (h-cut/2)*math.sqrt(2)); w = diag/2
        if k in (0, 3): banded(o, g, -w, w, yb, yc, .0, SL, pitch=.44, g=.03, d0=-.01)
        else: o.poly(g, rect(-w, w, yb, yc), SL, 0., dens=.4)
        if k in (0, 3):
            o.mould(g, [(-.38, 0), (.38, 0)], [(-.01, 11.75), (.06, 11.8), (.1, 11.86), (.06, 11.92), (.12, 12.0), (.26, 12.15), (.36, 12.35), (.36, 12.66), (.44, 12.72), (.44, 12.84), (-.02, 12.9)], SL)
            o.lathe(g, 0, .2, [(.1, 12.87), (.3, 12.88), (.33, 12.95), (.27, 13.05), (.2, 13.12), (.26, 13.2), (.3, 13.4), (.24, 13.6), (.16, 13.75), (.2, 13.85), (.21, 13.98), (.13, 14.1), (.1, 14.16), (.13, 14.24), (.05, 14.4), (0, 14.44)], CU, n=9, dens=.5, f=lambda a, yy, rr: rr*(1+.16*np.sin(2*a+yy*5)+.12*np.cos(3*a-yy*9)))
    # cornice of the drum, interrupted by the arches: runs round every corner
    cr = [(-.02, 14.44), (.03, 14.46), (.03, 14.58)]+prof(.03, 14.58, ('ov', .08, .08), ('v', .02), ('h', .16), ('v', .09), ('cy', .08, .1))[1:]+[(.36, 14.98), (-.3, 15.06)]
    for k in range(4):
        a = k*pi/2; c_, s_ = math.cos(a), math.sin(a); q = [(-2.62, h), (-h+cut, h), (-h, h-cut), (-h, 2.62)][::-1]; q = [(x*c_-y*s_, x*s_+y*c_) for x, y in q]; o.mould(F, q, cr, SL, caps=(True, True))
        q2 = [(-2.72, h-.12), (-h+cut, h-.12), (-h+.12, h-cut), (-h+.12, 2.72)][::-1]; q2 = [(x*c_-y*s_, x*s_+y*c_) for x, y in q2]; o.mould(F, q2, [(0, 15.0), (0, 15.42), (.03, 15.44), (.03, 15.52), (-.6, 15.56)], SL, caps=(True, True))
        g = rot(F, -pi/4+k*pi/2).frame(0, (h-cut/2)*math.sqrt(2)-.25)
        if k != 2 or True: o.lathe(Line(*g.map(np.array([[0, 0, -.25]]))[0][[0, 2]], *g.n), 0, 0, [(.34, 15.5), (.4, 15.6), (.36, 15.9), (.2, 16.05), (0, 16.1)], CU, n=8, dens=.4, sq=None, ds=1.9 if False else 1., f=lambda a, yy, rr: rr*(1+.1*np.cos(5*a)))
    # copper base and shell: octagon that turns round towards the top
    oct_ = lambda a: 1/np.maximum(np.abs(np.cos((a+pi/8) % (pi/4)-pi/8)), 1e-3)
    def shape(a, yy, rr): m = np.clip((yy-15.4)/4.8, 0, 1); q = oct_(a+0*yy); q = q/1.03; return rr*(q*(1-m)*.55+(1-(1-m)*.55))
    o.lathe(F, 0, 0, [(4.42, 15.4), (4.4, 16.1), (4.3, 16.14), (4.3, 16.3), (4.42, 16.36), (4.42, 16.46), (4.22, 16.52), (4.16, 16.86), (4.26, 16.9), (4.26, 17.0), (4.06, 17.06)], CU, n=48, dens=.6, f=shape, ang=40)
    D = [(4.02, 17.05), (3.98, 17.4), (3.88, 17.8), (3.72, 18.2), (3.5, 18.6), (3.22, 19.0), (2.9, 19.36), (2.55, 19.68), (2.2, 19.92), (1.95, 20.05)]
    rib = lambda a: ((np.abs(((a+pi/8) % (pi/4))-pi/8) > pi/8-.085) & (np.abs(((a+pi/8) % (pi/4))-pi/8) < pi/8-.02))
    o.lathe(F, 0, 0, D, CU, n=128, dens=.7, ang=50, f=lambda a, yy, rr: shape(a, yy, rr)+.05*rib(a+0*yy))
    for t in (17.75, 18.45, 19.1): rr = np.interp(t, [q[1] for q in D], [q[0] for q in D]); o.lathe(F, 0, 0, [(rr+.012, t-.012), (rr+.024, t), (rr+.0, t+.014)], CU, n=48, cell=(48, 2), f=shape)
    o.lathe(F, 0, 0, [(1.7, 20.02), (2.2, 19.98), (2.32, 20.06), (2.32, 20.22), (2.22, 20.27), (2.3, 20.36), (2.42, 20.44), (2.42, 20.58), (2.2, 20.64), (1.5, 20.78), (1.25, 20.85)], CU, n=32, dens=.6, f=lambda a, yy, rr: rr*(oct_(a+0*yy)/1.03)**.8, ang=40)
    for k in range(8):      # little roof lights and hooks under the collar
        a = k*pi/4; f = rot(F, a).frame(0, 2.75); o.box(f, -.13, .13, 19.55, 19.78, -.5, .12, CU, c=.01, bottom=True, cell=(5, 5))
    for k in range(4):      # arched dormers above the lunettes
        if k == 2: continue
        f = rot(F, k*pi/2).frame(0, 4.3); y = 17.1; P = arch(0, .36, y, y+.72, n=10)
        o.slab(f, [(-.62, y-.12)]+[(-.62, y+.78)]+[(.62*math.cos(pi-pi*i/10), y+.78+.55*math.sin(pi*i/10)) for i in range(1, 10)]+[(.62, y+.78), (.62, y-.12)], -.9, .0, CU, c=.03); o.curve(f, P, [(0, -.02), (0, .05), (.1, .06), (.14, .03), (.14, -.02)], CU, closed=False, uv='par', ends=True, dens=.5); o.poly(f, P, IB, .012, dens=.4)
        o.disc(f, 0, y+.6, [(.1, .01), (.1, .04), (.06, .03), (0, .02)], CU, n=10, cell=(4, 4)); o.box(f, -.72, .72, y-.2, y-.08, -.4, .12, CU, c=.02, bottom=True); o.box(f, -.09, .09, y+1.28, y+1.5, -.35, .02, CU, c=.02)
    # lantern
    b = 20.82; o.lathe(F, 0, 0, [(1.22, b), (1.16, b+.14), (1.02, b+.24), (1.0, b+.7), (1.08, b+.74), (1.08, b+.84), (.98, b+.88), (.96, b+1.62), (1.05, b+1.68), (1.05, b+1.76), (1.16, b+1.84), (1.24, b+1.98), (1.24, b+2.12), (1.06, b+2.2)], CU, n=32, dens=.8, f=lambda a, yy, rr: rr*(oct_(a+0*yy)/1.03)**.9, ang=40)
    for k in range(8):
        a = k*pi/4; f = rot(F, a).frame(0, .96)
        o.box(f, -.2, .2, b+.95, b+1.55, -.1, .045, CU, c=.012, back=False, bottom=True, cell=(8, 9)); 
        for j in range(5): o.box(f, -.16, .16, b+1.0+j*.105, b+1.05+j*.105, .03, .075, IB, c=0, back=False, bottom=True, cell=(6, 2))
        g = rot(F, a+pi/8).frame(0, 1.02); o.lathe(g, 0, .02, [(.1, b+.86), (.09, b+.95), (.085, b+1.55), (.12, b+1.68)], CU, n=8, dens=.5)
        o.lathe(g, 0, .14, [(0, b+1.77), (.16, b+1.8), (.25, b+1.95), (.22, b+2.12), (.12, b+2.2), (.18, b+2.32), (.12, b+2.44), (0, b+2.5)], CU, n=8, dens=.5, f=lambda a_, yy, rr: rr*(1+.2*np.sin(3*a_+yy*8)))
    t = b+2.18; o.lathe(F, 0, 0, [(1.04, t), (1.02, t+.25), (.94, t+.6), (.8, t+.95), (.6, t+1.25), (.42, t+1.42), (.44, t+1.46), (.3, t+1.52), (.16, t+1.78), (.12, t+2.02), (.2, t+2.1), (.36, t+2.18), (.4, t+2.28), (.3, t+2.4), (.14, t+2.46), (.15, t+2.56), (.2, t+2.66), (.12, t+2.78), (.1, t+3.0)], CU, n=24, dens=.8, ang=50, f=lambda a, yy, rr: rr*(1+.02*np.cos(8*a)*(yy < t+1.3)))
    u = t+3.0; o.lathe(F, 0, 0, [(.095, u), (.085, u+1.5), (.07, u+3.0), (.055, u+4.15), (.1, u+4.2), (.1, u+4.27), (.06, u+4.32), (.08, u+4.4), (.19, u+4.5), (.21, u+4.62), (.13, u+4.76), (.03, u+4.82), (.02, u+5.0), (0, u+5.12)], CU, n=10, dens=.6)

# ------------------------------------------------------------------ recess right of the pavilion: door block, double window, upper terrace
def recess_bay(o):
    tagged(o, 'recess'); A = wz(ZA); B = wz(ZW2); yc = 6.44; xa, xb, xe = 45.7, 49.3, 53.45; cd = 47.2
    H = [rect(cd-.52, cd+.52, 2.0, 4.26), rect(cd-.45, cd+.45, 4.66, 5.17)]
    q = [(xa, 2.0), (cd-.52, 2.0), (cd-.52, 4.26), (cd+.52, 4.26), (cd+.52, 2.0), (xb, 2.0), (xb, yc-.2), (xa, yc-.2)]; o.poly(A, q, Y, 0., holes=[H[1]])
    o.curve(A, [(cd-.52, 2.0), (cd-.52, 4.26), (cd+.52, 4.26), (cd+.52, 2.0)], [(0, -.45), (0, 0)], Y, uv='box'); o.curve(A, H[1], [(0, -.35), (0, 0)], Y, closed=True, uv='box'); mullions(o, A, cd-.44, cd+.44, 4.67, 5.16, -.3, 4, (.9,))
    o.poly(A, rect(cd-.52, cd+.52, 2.0, 4.26), IB, -1.6, dens=.3); 
    for e in (-1, 1): Q = (wr if e < 0 else wl)(cd+e*.52); s = sorted((-(ZA-.45), -(ZA-1.6)) if e < 0 else (ZA-.45, ZA-1.6)); o.poly(Q, rect(s[0], s[1], 2., 4.26), Y, 0., dens=.4)
    o.poly(A, [(cd-.52, -1.6), (cd+.52, -1.6), (cd+.52, -.45), (cd-.52, -.45)], Y, 4.26, plane='sd', flip=True, dens=.4)
    # half open wooden door leaf with glass
    L = Line(*A.map(np.array([[cd-.5, 0, -.5]]))[0][[0, 2]], math.sin(1.15), math.cos(1.15)); o.box(L, 0, .92, 2.02, 4.2, -.045, 0., WD, c=.008, bottom=False); pane(o, L, rect(.14, .78, 2.95, 4.05), .004)
    hood(o, A, cd, 1.75, 5.56); hood(o, A, cd, 1.7, 4.48, ped=False)
    strip(o, A, xb-.42, .84, 2.03, yc-.27); S = wr(xb); flat(o, S, -ZA, -ZW2, 2.0, yc-.2, 0.)
    for s in np.linspace(xa+.45, xb-.35, 5): o.mould(A, [(s-.13, 0), (s+.13, 0)], [(0, yc-.45), (.02, yc-.44), (.03, yc-.38), (.07, yc-.28), (.07, yc-.2)], Y, dens=.6)
    # double window in a grey stone frame
    c = 51.6; y0, y1 = 4.08, 5.52; hs = [rect(c+a, c+b, y0, y1) for a, b in ((-.85, -.17), (.17, .85))]
    flat(o, B, xb, xe, 2.0, yc-.2, 0., holes=[rect(c-1.16, c+1.16, 3.98, 5.86)]); o.mould(B, [(50.15-.35, -.02), (50.15-.35, .06), (50.15, .06), (50.15, -.02)] if False else [(xb, .05), (xb+.32, .05), (xb+.32, -.02)], [(0, 2.03), (0, yc-.2)], Y, caps=(False, False)); o.mould(B, [(xe-.42, -.02), (xe-.42, .05), (xe, .05)], [(0, 2.03), (0, yc-.2)], Y, caps=(False, False))
    stone_frame(o, B, c, [(-.85, -.17), (.17, .85)], y0, y1, 5.86, 3.98, 1.16)
    for k, (a, b) in enumerate(((-.85, -.17), (.17, .85))): mullions(o, B, c+a+.01, c+b-.01, y0+.01, y1-.01, -.24, 2, (.14, .5, .86), tilt=.13 if k else 0.)
    # cornice, roof terrace and its balustrade
    pl = [(xa, ZA), (xb, ZA), (xb, ZW2), (xe+.02, ZW2)]
    o.mould(G0, pl, [(0, yc-.22), (.03, yc-.21), (.03, yc-.13)]+prof(.03, yc-.13, ('ov', .08, .07), ('v', .02), ('h', .12), ('v', .08), ('cy', .06, .09))[1:]+[(.31, yc+.16), (.0, yc+.2)], Y, caps=(False, True)); o.mould(G0, pl, [(.31, yc+.15), (.33, yc+.15), (.33, yc+.175), (0, yc+.22)], ZN, caps=(False, True), dens=.5)
    t = yc+.2; o.poly(G0, [(xa, ZW-.4), (xe, ZW-.4), (xe, ZW2), (xb, ZW2), (xb, ZA), (xa, ZA)], ZN, t, plane='sd', dens=.5)
    Q = wz(ZA-.26); balus_run(o, Q, xa+.02, xb-.72, t, 0., [], plinth=.26, h=.95); pier_box(o, Q, xb-.37, -.1, t, 1.24, .74, .9); pyramid(o, Q, xb-.37, -.1, t+1.24)
    Q = wz(ZW2-.26); balus_run(o, Q, xb+.0, xe-.3, t, 0., [], plinth=.26, h=.95); o.box(Q, xe-.3, xe, t, t+1.24, -.2, .2, SL, c=.02)
    # wall behind the terrace with its cornice
    R_ = wz(ZW-.12); flat(o, R_, xa, xe, t, YA+.02, 0.); architrave(o, R_, xa, xe, [(49.6, .5)]); strip(o, R_, 49.6, .5, t, YA+.02, foot=False); brackets(o, R_, [46.9, 48.3, 50.5, 51.7, 52.6])
    # ventilation pipe, ladder
    o.lathe(G0, 52.0, -28.2, [(.24, t), (.24, 7.7)], ZN, n=14, dens=.5); arc_pipe(o, 52.0, -28.2, 7.7, .24); ladder(o, wz(ZW-.1), 50.4, .7, t+.2, YT+.75)

def arc_pipe(o, x, z, y, r, R_=.42, n=6, m=12):
    P = np.zeros((m+1, n+1, 3))
    for i in range(m+1):
        a = 2*pi*i/m
        for j in range(n+1): b = pi/2*j/n; q = R_-r*math.cos(a); P[i, j] = (x+r*math.sin(a), y+q*math.sin(b), z-R_+q*math.cos(b))
    o.grid(G0, P[::-1], ZN, closed=True, uv='par', dens=.5, ang=60)

def stone_frame(o, B, c, ops, y0, y1, ytop, ybot, hw, mat=SL):
    """grey stone frame of a mullioned window: pilasters with small caps, lintel, sill with corbels. ops: openings relative to c"""
    o.poly(B, rect(c-hw, c+hw, ybot, ytop), mat, .03, holes=[rect(c+a, c+b, y0, y1) for a, b in ops])
    for a, b in ops: o.curve(B, rect(c+a, c+b, y0, y1), [(0, -.3), (0, .03)], mat, closed=True, uv='box')
    o.curve(B, rect(c-hw, c+hw, ybot, ytop), [(0, .03), (0, -.04)], mat, closed=True, uv='box', dens=.6)
    X = sorted([-hw]+[v for q in ops for v in q]+[hw])
    for a, b in zip(X[::2], X[1::2]):
        o.mould(B, [(c+a+.012, .02), (c+a+.012, .075), (c+b-.012, .075), (c+b-.012, .02)], [(0, y0), (0, y1-.12), (.015, y1-.11), (.015, y1-.07), (.0, y1-.06), (.02, y1-.02), (.03, y1), (.03, y1+.02)], mat, caps=(False, False))
        if b-a > .4: o.slab(B, rect(c+a+.09, c+b-.09, y0+.14, y1-.24), .07, .092, mat, c=.012)
    o.mould(B, [(c-hw-.02, .0), (c+hw+.02, .0)], [(.07, y1+.0), (.07, y1+.1), (.09, y1+.11), (.09, ytop-.12)]+prof(.09, ytop-.12, ('ov', .05, .05), ('v', .015), ('h', .03), ('v', .05))[1:]+[(0, ytop+.012)], mat)
    o.mould(B, [(c-hw-.1, 0), (c+hw+.1, 0)], [(-.01, ybot-.24), (.06, ybot-.23), (.08, ybot-.12), (.14, ybot-.1), (.16, ybot-.03), (.16, ybot+.03), (.02, y0+.01)], mat)
    for e in (-1, 1): o.mould(B, [(c+e*(hw-.12)-.14, 0), (c+e*(hw-.12)+.14, 0)], [(0, ybot-.38), (.04, ybot-.37), (.05, ybot-.3), (.09, ybot-.28), (.09, ybot-.23), (0, ybot-.22)], mat, dens=.7)

# ------------------------------------------------------------------ block with the three big stone-framed windows
def block3(o):
    tagged(o, 'block'); P = wz(ZB); C = (56.36, 60.33, 64.3); x0, x1 = 53.45, 66.95; pil = [(54.35, 1.0), (58.34, 1.02), (62.32, 1.02), (66.35, 1.02)]; r = 1.13; ys = 6.13
    fr = lambda c: [(c-1.44, 3.98), (c-1.44, ys)]+[(c+1.44*math.cos(pi-pi*i/20), ys+1.44*math.sin(pi*i/20)) for i in range(1, 20)]+[(c+1.44, ys), (c+1.44, 3.98)]
    flat(o, P, x0, x1, 2.0, YA+.02, 0., holes=[fr(c) for c in C])
    for i, c in enumerate(C):
        y0, y1 = 4.12, 5.72; stone_frame(o, P, c, [(-1.06, -.27), (.27, 1.06)], y0, y1, ys-.02, 3.98, 1.44)
        for k, (a, b) in enumerate(((-1.06, -.27), (.27, 1.06))): mullions(o, P, c+a+.01, c+b-.01, y0+.01, y1-.01, -.25, 2, (.12, .5, .88), tilt=.15 if (k == 0 or i == 0) else 0.)
        # arch: stone ring, deep moulded reveal, fan light
        Aq = [(c+r*math.cos(pi-pi*j/20), ys+r*math.sin(pi*j/20)) for j in range(21)]
        o.poly(P, [(c-1.44, ys-.01), (c-r, ys-.01)]+Aq[1:-1]+[(c+r, ys-.01), (c+1.44, ys-.01)]+[(c+1.44*math.cos(pi*j/20), ys+1.44*math.sin(pi*j/20)) for j in range(1, 20)], SL, .02)
        o.curve(P, Aq, [(-.05, -.34), (-.05, -.2), (0, -.17), (0, .02)], SL, uv='box', ang=30); o.curve(P, Aq, [(0, .0), (0, .05), (.1, .055), (.11, .085), (.2, .09), (.215, .12), (.27, .125), (.31, .09), (.315, 0)], SL, uv='par', ends=True, ang=30)
        fanlight(o, P, c, ys, r-.04, -.27, spokes=6, rings=(.3, .5, .84)); o.poly(P, [(c-r, -.34), (c+r, -.34), (c+r, .02), (c-r, .02)], SL, ys-.012, plane='sd', dens=.6)
        # key stone: bundled scroll
        o.slab(P, [(c-.13, ys+r-.06), (c+.13, ys+r-.06), (c+.21, ys+r+.55), (c-.21, ys+r+.55)], -.02, .15, SL, c=.015)
        for q in range(4): x = c+(q-1.5)*.095; o.curve(P, [(x*.0+c+(q-1.5)*.066, ys+r-.02), (x, ys+r+.5)], [(-.04, .14), (-.03, .19), (0, .21), (.03, .19), (.04, .14)], SL, uv='par', ends=True, dens=.5)
        o.disc(P, c, ys+r+.45, [(.2, .1), (.2, .2), (.12, .25), (0, .26)], SL, n=12, dens=.5, sy=.6); o.disc(P, c, ys+r+.02, [(.13, .1), (.13, .18), (.07, .21), (0, .215)], SL, n=10, dens=.5, sy=.7)
        # recessed head of the bay
        for e in (-1, 1): pass
    for c, w in pil: strip(o, P, c, w, 2.03, YA+.02, .11)
    architrave(o, P, x0-.0, x1+.0, pil, dp=.12); basement(o, P, x0-.12, x1+.12, [(c, .8) for c in C], stone=False, y0=.6, ys=.82, caps=(False, False))
    for x in (56.36, 64.3): o.poly(P, rect(x-.22, x+.22, 8.3, 8.48), IB, .004, dens=.4); o.curve(P, rect(x-.22, x+.22, 8.3, 8.48), [(-.025, 0), (-.025, .02), (.01, .02), (.01, 0)], IB, closed=True, uv='box', dens=.4)
    brackets(o, P, [54.05+1.315*i for i in range(10)])
    for Q, a, b in ((wl(x0), ZW-.12, ZB), (wr(x1), -ZB, -ZW+.4)):
        s = b-.5 if Q.n[0] < 0 else a+.5; flat(o, Q, a, b, 2.0, YA+.02, 0.); strip(o, Q, s, .95, 2.03 if Q.n[0] > 0 else 6.6, YA+.02, .11, foot=False); architrave(o, Q, a, b, [(s, .95)], dp=.12); brackets(o, Q, [s, s+(-1.3 if Q.n[0] < 0 else 1.3)])
    # stone blocking course with bud finials, twin floodlights, chimney
    tagged(o, 'block roof', .6); y = YT+.02; q = [(x0-.1, ZW-.6), (x0-.1, ZB+.28), (x1+.1, ZB+.28), (x1+.1, ZW-.6)]
    o.mould(G0, q, [(.05, y), (.05, y+.1), (0, y+.12), (0, y+.3), (.04, y+.32), (.04, y+.4), (-.3, y+.42)], SL, caps=(True, True))
    B = wz(ZB+.18)
    lx = [q_['pos'][0] for q_ in LAY['spots'] if q_['id'] == 'wing_r'][0]        # nothing may stand in front of the twin floodlights, wherever the layout puts them
    for s in (54.35, 58.34, 62.32, 66.35):
        o.box(B, s-.62, s+.62, y+.1, y+.42 if abs(s-lx) < 1.2 else y+.52, -.32, .16, SL, c=.02)
        if abs(s-lx) >= 1.2: o.box(B, s-.4, s+.4, y+.1, y+.72, -.36, .2, SL, c=.02); pyramid(o, B, s, -.08, y+.7, k=.8)
    if abs(60.33-lx) >= 1.9: o.poly(B, [(60.33-1.0, y+.38), (60.33+1.0, y+.38), (60.33+.45, y+.66), (60.33-.45, y+.66)], SL, .02)

    lyre(o, wz(ZB-.4), 62.3, 0., y+.5, .85)

def lyre(o, path, s, d, y, h, mat=IB):
    """pair of bent iron hoops where the roof ladder comes over the edge"""
    for e in (-1, 1):
        q = path.frame(s+e*.21, d); P = [(-.0, 0), (-.0, h*.72), (e*.03, h*.9), (e*.1, h), (e*.18, h*.93), (e*.21, h*.74), (e*.21, h*.35)]
        for a, b in zip(P, P[1:]): rod2(o, q, (a[0], y+a[1], 0), (b[0], y+b[1], 0), .018, mat)

# ------------------------------------------------------------------ bowed corner bay
def corner_bay(o):
    tagged(o, 'corner bay'); cx, cz, r = 70.75, -26.7, 3.62; A = Arc(cx, cz, r, -pi/2, True, .45); L = r*pi/2     # s from the block (facing -x) to the end wall (facing +z)
    S = lambda deg: r*math.radians(deg); yc = 6.44; W = [S(16), S(46), S(76)]; pil = [(S(1), .42), (S(31), .5), (S(61), .5), (S(91), .42)]
    H = [rect(c-.37, c+.37, 4.08, 5.62) for c in W]; flat(o, A, 0, L+.15, 2.0, yc-.2, 0., holes=H)
    for i, (c, q) in enumerate(zip(W, H)):
        o.curve(A, q, [(0, -.3), (0, 0)], Y, closed=True, uv='box'); f = A.frame(c); mullions(o, f, -.36, .36, 4.09, 5.61, -.26, 2, (.12, .5, .88), tilt=.14 if i == 1 else 0.); o.mould(A, [(c-.62, 0), (c+.62, 0)], [(0, 3.82), (.02, 3.83), (.02, 3.97), (.05, 4.0), (.05, 4.05), (-.02, 4.085)], Y); o.relief(f, -.15, 3.48, .3, .36, h_shell(10, 11, .1)[:, ::-1], SL, .0, dens=.7)
        o.curve(A, [(c-.6, 4.0), (c-.6, 5.9), (c+.6, 5.9), (c+.6, 4.0)], [(-.02, -.005), (-.02, .02), (.0, .02), (.0, -.005)], Y, uv='box', dens=.5)
    for c, w in pil: strip(o, A, c, w, 2.03, yc-.3, .07)
    o.mould(A, [(0, 0), (L+.2, 0)], [(0, yc-.32), (.02, yc-.31), (.02, yc-.22), (0, yc-.21)], Y, caps=(False, False)); basement(o, A, -.0, L+.2, [(c, .5) for c in W], stone=False, caps=(False, False), ys=1.0)
    pl = [(0, 0), (L+.25, 0)]; o.mould(A, pl, [(0, yc-.22), (.03, yc-.21), (.03, yc-.13)]+prof(.03, yc-.13, ('ov', .08, .07), ('v', .02), ('h', .12), ('v', .08), ('cy', .06, .09))[1:]+[(.31, yc+.16), (.0, yc+.2)], Y, caps=(False, False)); o.mould(A, pl, [(.31, yc+.15), (.33, yc+.15), (.33, yc+.175), (0, yc+.22)], ZN, caps=(False, False), dens=.5)
    t = yc+.2; o.poly(G0, [(cx, cz-3.3), (cx+.25, cz-3.3), (cx+.25, cz+r)]+[(cx-r*math.sin(a), cz+r*math.cos(a)) for a in np.linspace(0, pi/2, 13)]+[(cx-r, cz-3.3)], ZN, t, plane='sd', dens=.4)
    B = Off(A, -.26); o.mould(A, [(0, -.11), (L+.2, -.11)], [(0, t), (0, t+.26), (-.3, t+.26)], SL, caps=(False, False))
    ps = [S(3), S(31), S(61), S(89)]
    for a, b in zip(ps, ps[1:]): balustrade(o, B, a+.26, b-.26, t+.26, 0., .95, .27, w=.3, k=1.2, lod=1)
    for i, s in enumerate(ps): pier_box(o, B.p, s, -.26, t, 1.24, .56, .46)
    for s in ps[1:3]: pyramid(o, A.frame(s, -.26), 0, 0, t+1.24, k=.9)
    # wall and cornice behind the little terrace
    R_ = wz(ZW-.4); flat(o, R_, 66.95, 71.0, t, YA+.02, 0.); architrave(o, R_, 66.95, 71., []); brackets(o, R_, [67.9, 69.2, 70.4])

# ------------------------------------------------------------------ main cornice of the straight parts and the roofs behind
def cornice_roofs(o):
    tagged(o, 'cornice'); c = 40.75
    o.p and None
    p1 = [(12.5, ZW), (35.8-.0, ZW)]; cornice(o, p1, gutter=True)
    cornice(o, [(35.8, ZW-.3), (35.8, ZP), (c-2.6, ZP), (c-2.6, ZP+.14), (c+2.6, ZP+.14), (c+2.6, ZP), (45.7, ZP), (45.7, ZW-.3)])
    cornice(o, [(45.5, ZW-.12), (53.6, ZW-.12)]); cornice(o, [(53.45, ZW-.3), (53.45, ZB), (66.95, ZB), (66.95, ZW-.6)]); cornice(o, [(66.8, ZW-.4), (71.0, ZW-.4)])
    tagged(o, 'roof', .35)
    W = wz(0.); zinc_roof(o, W, 12.4, 32.4, YT+.06, ZW+.72, 10.55, -34.3, .62); zinc_roof(o, W, 12.4, 32.4, 10.55, -34.3, 10.62, -42., 1.2)
    # block and recess roofs: shallow hip that shows its ridge and a flat gable hump
    zinc_roof(o, W, 49.6, 70.8, YT+.1, ZW+.3, 10.32, -34.2, .62); zinc_roof(o, W, 53.6, 66.8, YT+.12, ZB+.1, 10.25, -31.5, .62)
    o.poly(wz(-30.9), [(57.0, 10.0), (63.5, 10.0), (63.4, 10.55), (62.3, 10.45), (60.33, 11.0), (58.4, 10.45), (57.2, 10.55)], ZN, 0., dens=.5)
    for x in (17.8, 26.9): o.box(W, x-.55, x+.55, 10.1, 10.95, -34.4, -33.3, SL, c=.04)

def big_lunette(o, P, c, y):
    """arched gable with a sculpted mask on the end face of the hall"""
    r = 2.75; A = [(c+r*math.cos(pi-pi*i/20), y+r*.86*math.sin(pi*i/20)) for i in range(21)]
    o.curve(P, A, [(-.5, .0), (-.5, .06), (-.32, .09), (-.3, .2), (-.1, .24), (-.08, .42), (.02, .5), (.08, .62), (.16, .62), (.18, .5), (.18, 0)], Y, uv='par', ends=True, ang=40); o.curve(P, A, [(.17, .6), (.2, .6), (.22, .3), (.22, -.05)], ZN, uv='par', ang=40, dens=.5)
    o.relief(P, c-.8, y+.35, 1.6, 1.85, h_cartouche(26, 28, .32), Y, .01, dens=.8)
    for e in (-1, 1): o.relief(P, c+e*1.5-.7, y+.1, 1.4, .8, h_garland(24, 12, .14), Y, .01, dens=.7)

def roof_lantern(o, x, z, y):
    """louvred ventilation lantern with a curved cap and a tall spike"""
    F = Line(x, z, 0, 1); a = .78; o.box(F, -a-.12, a+.12, y-.3, y+.35, -a-.12, a+.12, ZN, c=.02); q = [(-a, a), (a, a), (a, -a), (-a, -a)]
    o.mould(F, q, [(0, y+.3), (0, y+1.35), (.06, y+1.38), (.06, y+1.46), (.16, y+1.5), (.2, y+1.56), (.2, y+1.66), (.1, y+1.7), (.06, y+1.86), (-.1, y+1.9)], ZN, closed=True, dens=.7)
    for k in range(4):
        f = rot(F, k*pi/2).frame(0, a); o.curve(f, rect(-.62, .62, y+.42, y+1.27), [(-.05, 0), (-.05, .03), (0, .03), (0, 0)], ZN, closed=True, uv='box', dens=.4)
        for j in range(6): yy = y+.5+j*.125; o.mould(f, [(-.58, 0), (.58, 0)], [(.0, yy), (.035, yy-.02), (.005, yy+.07)], ZN, caps=(False, False), cell=(16, 2))
        o.slab(f, [(-.42, y+1.86)]+[(.42*math.cos(pi-pi*i/8), y+1.86+.42*math.sin(pi*i/8)) for i in range(1, 8)]+[(.42, y+1.86)], -.3, -.06, ZN, c=.02, dens=.5)
    o.mould(F, [(-.62, .62), (.62, .62), (.62, -.62), (-.62, -.62)], [(0, y+1.85), (-.02, y+2.1), (-.12, y+2.32), (-.3, y+2.5), (-.42, y+2.8), (-.5, y+3.2), (-.55, y+3.45)], ZN, closed=True, top=y+3.45, dens=.6)
    o.lathe(F, 0, 0, [(.08, y+3.4), (.15, y+3.46), (.08, y+3.54), (.06, y+3.75), (.12, y+3.8), (.055, y+3.86), (.04, y+4.8), (.07, y+4.83), (.07, y+4.9), (0, y+4.92)], ZN, n=8, dens=.5)

# ------------------------------------------------------------------ lower terrace in front of the recess
FLOORS = []
def terrace_floors():
    """lower terraces and their stairs, both sides: [height, outline (x,z)]"""
    xa, xb, y, zf = 43.3, 54.5, 2.05, -22.96; F = [[y, [(xa+.36, ZP+.2), (45.95, ZP+.2), (45.95, ZA+.16), (49.45, ZA+.16), (49.45, ZW2+.16), (xb+.02, ZW2+.16), (xb+.02, zf-.36), (xa+.36, zf-.36)]]]
    za, zb = zf-2.1+.05, zf-.36; L = 11*.27+.27; n = 40
    for i in range(n): a = xb+.02+L*i/n; F.append([y*(1-(i+1)/n), [(a, za), (a+L/n, za), (a+L/n, zb), (a, zb)]])
    F.append([0., [(xb+.02+L, za), (58.1, za), (58.1, zb), (xb+.02+L, zb)]]); return F+[[h, [(2*AX-x, z) for x, z in q[::-1]]] for h, q in F]

def terrace_low(o):
    tagged(o, 'lower terrace'); zf = -22.96; P = wz(zf); xa, xb, xs = 43.3, 54.5, 57.55; y = 2.05
    # front: plinth, plain grey ashlar with two niches, slab, balustrade
    N = [(47.3, .56), (51.65, .56)]; hs = [arch(c, r, .62, 1.05, n=12) for c, r in N]
    o.mould(P, [(xa, 0), (xs, 0)], [(-.01, 0), (.1, 0), (.1, .1), (.08, .12), (.08, .74), (.055, .8), (.055, .86), (0, .9)], SL, caps=(True, True)) if False else None
    J = [xa, 44.7, 46.1, 47.3, 48.6, 49.9, 51.65, 53.0, xb]; polys = []; U = unary_union([sg.Polygon(h) for h in hs]+[sg.Polygon([(c-.1, 1.5), (c-.2, 1.94), (c+.2, 1.94), (c+.1, 1.5)]) for c, _ in N])
    for a, b in zip(J, J[1:]):
        for y0, y1, d in ((.86, 1.94, 0),):
            q = sg.box(a, y0, b, y1).difference(U); [polys.append(np.array(g.simplify(1e-4).exterior.coords)[:-1]) for g in (q.geoms if hasattr(q, 'geoms') else [q]) if g.area > 1e-3]
    o.blocks(P, polys, 0., SG, c=.01); low = []
    for a, b in zip(J, J[1:]):
        q = sg.box(a, .1, b, .8).difference(U); [low.append(np.array(g.simplify(1e-4).exterior.coords)[:-1]) for g in (q.geoms if hasattr(q, 'geoms') else [q]) if g.area > 1e-3]
    o.blocks(P, low, .075, SL, c=.012); E = [xa]+[v for c, r in N for v in (c-r, c+r)]+[xb]
    for a, b in zip(E[::2], E[1::2]): o.mould(P, [(a, 0), (b, 0)], [(.075, .8), (.095, .81), (.095, .85), (0, .88)], SL)
    o.mould(P, [(xa, 0), (xb, 0)], [(-.01, 0), (.1, 0), (.1, .09), (.07, .11)], SL)
    o.poly(P, [(-.01, 0), (.09, 0), (.09, .1), (.075, .11), (.075, .8), (.095, .81), (.095, .85), (-.01, .88)], SL, xa, plane='dy', dens=.5)
    for (c, r), h in zip(N, hs):
        o.slab(P, [(c-.1, 1.5), (c-.2, 1.94), (c+.2, 1.94), (c+.1, 1.5)], -.02, .04, SG, c=.012); o.curve(P, h, [(0, -.7), (0, 0)], SG, closed=True, uv='box', ang=30); o.poly(P, arch(c, r+.01, .61, 1.05, n=12), IB, -.55, dens=.3); o.poly(P, [(c-r, -.01), (c+r, -.01), (c+r, .075), (c-r, .075)], SL, .62, plane='sd', dens=.5); [o.poly(P, [(-.01, .62), (.075, .62), (.095, .81), (.095, .85), (-.01, .88)], SL, c+e*r, plane='dy', flip=e < 0, dens=.5) for e in (-1, 1)]
        if c > 50:
            for k in range(1, 8): x = c-r+2*r*k/8; bar(o, P, (x, .62), (x, 1.05+math.sqrt(r*r-(x-c)**2)), .02, -.2, -.18, IB, .3)
            for yy in (.8, 1.05, 1.3): w = r if yy <= 1.05 else math.sqrt(r*r-(yy-1.05)**2); bar(o, P, (c-w, yy), (c+w, yy), .02, -.2, -.18, IB, .3)
    pl = [(xa, -3.2), (xa, .0), (xs-1.4, .0)]
    o.mould(P, [(xa, -2.2), (xa, 0), (xb+.12, 0)], [(0, 1.93), (.05, 1.95), (.08, 1.99), (.08, 2.09), (.05, 2.13), (-.5, 2.14)], SL, caps=(False, True))
    # floor slabs, west end wall
    o.poly(G0, [(xa+.05, -26.0), (xb+.02, -26.0), (xb+.02, zf-.1), (xa+.05, zf-.1)], GR, y, plane='sd'); W_ = wl(xa); flat(o, W_, ZP-.1, zf, 0, 1.95, 0., SG)
    o.poly(G0, [(xa+.05, ZW2-.1), (xb, ZW2-.1), (xb, -25.9), (xa+.05, -25.9)], GR, y, plane='sd')
    r = .16; terrace_rail(o, P, xa, xb-.0, [(xa+.32, .62), (44.51, 1.14), (45.38, .54), (47.55, .3), (49.75, .56), (51.8, .3), (xb-.27, .54)], 2.13, -r, h=.84, w=.32); terrace_rail(o, W_, ZP+.02, zf-.3, [((ZP+zf)/2-.14, zf-ZP-.34)], 2.13, -r, h=.84, w=.32); downpipe(o, W_, zf-.34, .12, .0, 2.9, .055)
    o.relief(P, 44.11, 2.5, .8, .3, h_garland(26, 12, .035), SL, .008, dens=1.2)
    for s in (xa+.27, xb-.27): o.box(P, s-.33, s+.33, 2.95, 3.06, -r-.24, -r+.24, SL, c=.03, bottom=True)
    # stair at the far end: treads, landing rail, side wall with scroll relief stepping down to a pier with a roundel
    n = 12; ry = y/n; tr = .27; za, zb = zf-2.1, zf-.3; x0 = xb+.02
    for i in range(n): a = x0+i*tr; o.poly(G0, [(a, za), (a+tr+.03, za), (a+tr+.03, zb), (a, zb)], GR, y-i*ry-(ry if i else 0)*0-(0 if i == 0 else 0), plane='sd', dens=.8) if False else o.box(G0, a, a+tr+.03, y-(i+1)*ry-.02, y-(i+1)*ry+ry*.0+0.0+ry-ry, za, zb, GR, c=.0) if False else None
    for i in range(n):
        a = x0+i*tr; yt = y-(i+1)*ry; o.poly(G0, [(a, za), (a+tr, za), (a+tr, zb), (a, zb)], GR, yt, plane='sd', dens=.8) if i < n-1 else None
        o.mould(G0, [(a, zb), (a, za)][::-1] if False else [(a, za), (a, zb)][::-1], [(0, yt), (0, yt+ry-.03), (.02, yt+ry-.025), (.025, yt+ry-.01), (.015, yt+ry), (-.02, yt+ry)], GR, caps=(False, False))
    xw = 56.1; Q = [(xb+.0, .86), (xw+.45, .86), (xw+.45, 1.5), (xw+.38, 1.52), (xw+.3, 1.62), (xw+.22, 1.84), (xw+.1, 2.0), (xw-.1, 2.1), (xw-.3, 2.13), (xb+.0, 2.13)]
    o.slab(P, Q, -.36, .0, SL, c=.02); o.box(P, xb, xs, 0, .86, -.4, .08, SL, c=.02); B = rot(P, pi, 0, 0); g = P.frame(0, -.36); h_ = rot(g, pi, 0, 0); o.poly(h_, [(-a, b) for a, b in Q][::-1], SL, 0., dens=.5)
    o.relief(P, xb+.22, .98, 1.75, .98, _stair_relief(40, 22, .06), SL, .0, dens=1.); o.disc(P, xb+1.32, 1.48, [(.36, 0), (.36, .05), (.3, .06), (.27, .03), (.16, .035), (.12, .06), (0, .065)], SL, n=24, dens=.8)
    o.slab(P, [(xw+.5, .86), (xw+.5, 1.5), (xw+.58, 1.68), (xw+.75, 1.78), (xw+1.05, 1.78), (xw+1.22, 1.68), (xw+1.3, 1.5), (xw+1.3, .86)], -.42, .05, SL, c=.03); o.disc(P, xw+.9, 1.42, [(.24, .04), (.24, .09), (.19, .1), (.15, .07), (0, .08)], SL, n=18, dens=.8, sy=1.25)
    o.poly(h_.frame(0, .06), [(-a, b) for a, b in [(xw+.5, .86), (xw+.5, 1.5), (xw+.58, 1.68), (xw+.75, 1.78), (xw+1.05, 1.78), (xw+1.22, 1.68), (xw+1.3, 1.5), (xw+1.3, .86)]][::-1], SL, 0., dens=.4)
    # wall between stair and building, iron rails
    flat(o, wz(za+.12), xb, x0+n*tr, 0., .0+.01, 0., SG); S_ = wz(za); o.poly(S_, [(xb, 0), (x0+n*tr, 0), (x0+n*tr, .12), (x0+.1, y+.1), (xb, y+.1)], SG, 0.); o.poly(wz(za-.12), [(xb, 0), (x0+n*tr, 0), (x0+n*tr, .12), (x0+.1, y+.1), (xb, y+.1)], SG, 0.); o.poly(wr(xb), [(-za+.12, 0), (3.4-za, 0), (3.4-za, y), (-za+.12, y)] if False else [(-za, 0), (-ZB, 0), (-ZB, y), (-za, y)], SG, 0.)
    iron_rail(o, (xb+.05, 2.12, zf-.16), (xb+1.15, 2.12, zf-.16), .95); iron_rail(o, (xb, y, za-.06), (xb, y, ZB+.2), .95); iron_rail(o, (x0+.2, y+.02, za), (x0+n*tr, .15, za), .95)

def _stair_relief(nx, ny, h):
    x, y = np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny), indexing='ij'); H = np.zeros_like(x)
    for cx, cy, r, t in ((-.62, .5, .42, 1), (-.66, -.35, .4, -1), (-.2, .72, .26, -1), (-.3, -.75, .3, 1), (.62, -.72, .24, 1)): H = np.maximum(H, scrollh(x*1.0, y*.56, cx, cy*.56, r*.75, t, .5))
    a = np.abs(np.hypot(x-.3, (y-.02)*.56)-.5); H = np.maximum(H, .7*np.exp(-(a/.045)**2)); a = np.abs((x+.45)-(y*.35)); H = np.maximum(H, .5*np.exp(-(a/.06)**2)*(np.abs(y) < .8))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .16, H*h, -.01)

def iron_rail(o, a, b, h=.95, mat=IG, pitch=.13):
    """simple iron railing between two foot points"""
    a = np.array(a, float); b = np.array(b, float); u = np.array([0, h, 0]); L = np.linalg.norm(b-a); e = np.array([0, .12, 0]); rod(o, a+u, b+u, .022, mat, (3, 16)); rod(o, a+e, b+e, .014, mat, (3, 16)); n = max(1, int(round(L/pitch)))
    for i in range(n+1): p = a+(b-a)*i/n; big = i in (0, n); rod(o, p, p+u, .02 if big else .008, mat, (2, 8))
exec(compile(open(ROOT+'/build/arch/sec_cz2.py').read(), 'sec_cz2.py', 'exec'))
