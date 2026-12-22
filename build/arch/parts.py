"""Building parts: windows, columns, balusters, cornices, reliefs. All in wall space (s, y, d)."""
import math, numpy as np
import shapely.geometry as sg
from shapely.ops import unary_union
from geo import *

Y, SL, SG, GR, CO, TI = 'plaster_yellow', 'stone_light', 'stone_grey', 'granite', 'cobble', 'tile_blue'
IB, CU, ZN, GW, WD, FB, FL = 'iron_black', 'copper_dark', 'roof_zinc', 'glass_window', 'wood_door', 'flood_body', 'flood_lens'
WW, TD = 'wood_white', 'tile_dark'
rng = np.random.default_rng(7)

def arch(c, hw, y0, ys, rise=None, n=14):
    """opening outline, clockwise from the lower left; rise: segmental arch instead of a half circle"""
    P = [(c-hw, y0)]
    if rise is None or rise >= hw-1e-6:
        P += [(c-hw*math.cos(pi*i/n), ys+hw*math.sin(pi*i/n)) for i in range(n+1)]
    elif rise <= 1e-6: P += [(c-hw, ys), (c+hw, ys)]
    else:
        R = (hw*hw+rise*rise)/(2*rise); a = math.asin(hw/R)
        P += [(c+R*math.sin(-a+2*a*i/n), ys+rise-R+R*math.cos(-a+2*a*i/n)) for i in range(n+1)]
    P.append((c+hw, y0))
    if abs(y0-ys) < 1e-9: P = P[1:-1]
    return P

def rect(s0, s1, y0, y1): return [(s0, y0), (s0, y1), (s1, y1), (s1, y0)]

# ------------------------------------------------------------------ windows
def bar(o, path, a, b, w, d0, d1, mat, dens=.45):
    o.curve(path, [a, b], [(-w/2, d0), (-w/2, d1), (w/2, d1), (w/2, d0)], mat, uv='box', dens=dens)

def pane(o, path, q, d, mat=GW):
    q = np.asarray(q, float)
    if signed(q) < 0: q = q[::-1]
    V = np.concatenate([q, np.full((4, 1), d)], 1)
    o.emit(path, V, [[0, 1, 2, 3]], mat, q, q, 1., 38., (3, 3))

def glaze(o, path, out, d, cols, rows, frame=.07, mat=SL, bw=.035, top=None, fan=0, gmat=GW, bars=True):
    """out: closed clockwise opening outline. cols/rows: muntin positions for the rectangular part.
    top=(c, ys, hw): half round top with fan spokes"""
    o.curve(path, out, [(-frame, d), (-frame, d+.05), (-.0, d+.05)], mat, closed=True, dens=.6, uv='box')
    s0, s1 = min(cols), max(cols); y0, y1 = rows[0], rows[-1]
    wide = {}
    for x in cols[1:-1]: bar(o, path, (x, y0), (x, y1), bw*(1.6 if abs(x-(s0+s1)/2) < .02 else 1), d, d+.035, mat)
    for y in rows[1:-1]: bar(o, path, (s0, y), (s1, y), bw, d, d+.03, mat)
    for i in range(len(cols)-1):
        for j in range(len(rows)-1): pane(o, path, rect(cols[i], cols[i+1], rows[j], rows[j+1]), d+.004, gmat)
    if top:
        c, ys, hw = top; ri = hw*.36; m = fan
        bar(o, path, (c-hw, ys), (c+hw, ys), .08, d, d+.05, mat)
        A = [pi-pi*i/12 for i in range(13)]
        o.curve(path, [(c+ri*math.cos(a), ys+ri*math.sin(a)) for a in A], [(-.03, d), (-.03, d+.035), (.03, d+.035), (.03, d)], mat, uv='box', dens=.45)
        for k in range(m):
            a0 = pi-pi*k/m; a1 = pi-pi*(k+1)/m; am = (a0+a1)/2
            f = lambda r, a: (c+r*math.cos(a), ys+r*math.sin(a))
            e = 1/math.cos((a0-a1)/2)*.985
            pane(o, path, [f(ri, a0), f(hw*e, a0), f(hw*e, a1), f(ri, a1)], d+.004, gmat)
            if k: bar(o, path, f(ri, a0), f(hw, a0), bw, d, d+.032, mat)
        for k in range(2):
            a0 = pi-pi*k/2; a1 = a0-pi/2; am = (a0+a1)/2
            pane(o, path, [(c, ys), f(ri, a0), f(ri*1.06, am), f(ri, a1)], d+.003, gmat)
        bar(o, path, (c, ys), (c, ys+ri), bw, d, d+.032, mat)

def arch_window(o, path, c, hw, y0, ys, d0, depth, rev=Y, fan=8, ncol=4, nrow=2, n=14, gmat=GW, mat=SL):
    """glazing of a half round opening: reveal from d0 back by depth, frame and panes at the back"""
    P = arch(c, hw, y0, ys, n=n)
    o.curve(path, P, [(0, d0-depth), (0, d0)], rev, closed=True, uv='box', ang=30)
    d = d0-depth
    f = .06
    cols = list(np.linspace(c-hw+f, c+hw-f, ncol+1)); rows = list(np.linspace(y0+f, ys, nrow+1))
    glaze(o, path, P, d, cols, rows, top=(c, ys, hw-f*.5), fan=fan, gmat=gmat, mat=mat)

def rect_window(o, path, s0, s1, y0, y1, d0, depth, ncol=2, nrow=2, rev=Y, gmat=GW, frame=.06, mat=SL):
    P = rect(s0, s1, y0, y1)
    o.curve(path, P, [(0, d0-depth), (0, d0)], rev, closed=True, uv='box')
    glaze(o, path, P, d0-depth, list(np.linspace(s0+frame*.8, s1-frame*.8, ncol+1)), list(np.linspace(y0+frame*.8, y1-frame*.8, nrow+1)), frame=frame, gmat=gmat, mat=mat)

def cellar_window(o, path, c, hw, y0, ys, d0, depth=.32):
    P = arch(c, hw, y0, ys, n=10)
    o.curve(path, P, [(0, d0-depth), (0, d0-.015)], SG, closed=True, uv='box', ang=30)
    o.poly(path, arch(c, hw+.01, y0-.01, ys, n=10), IB, d0-depth+.002, dens=.2)
    for k in range(5):
        x = c-hw+2*hw*(k+.5)/5; h = ys+math.sqrt(max(hw*hw-(x-c)**2, 0))
        bar(o, path, (x, y0), (x, h), .024, d0-.16, d0-.135, IB, .4)
    for y in (y0+.22, ys): bar(o, path, (c-hw, y), (c+hw, y), .03, d0-.165, d0-.145, IB, .4)

ARCHI = [(0, 0), (0, .05), (.09, .05), (.09, .075), (.17, .075), (.18, .1), (.21, .12), (.245, .125), (.26, .105), (.26, 0)]
def archi(w=.26, d=.12, base=0.):
    return [(a/.26*w, b/.125*d+base) for a, b in ARCHI]

def keystone(o, path, c, y0, y1, w0, w1, d, mat=SL, scroll=True):
    o.slab(path, [(c-w0/2, y0), (c+w0/2, y0), (c+w1/2, y1), (c-w1/2, y1)], -.02, d, mat, c=.012)
    if scroll:
        h = y1-y0; w = w1*.72
        # S-scroll running down the face
        T = np.linspace(0, 1, 9); prf = [(d+.012+.055*math.sin(pi*t)**.8+(.05*math.exp(-((t-.86)/.09)**2)), y0+.04+t*(h-.08)) for t in T]
        o.mould(path, [(c-w*.36, 0), (c+w*.36, 0)], [(d-.01, y0+.03)]+prf+[(d-.01, y1-.03)], mat, dens=.6)

# ------------------------------------------------------------------ turned things
BAL = [(.066, 0), (.066, .085), (.04, .12), (.052, .19), (.078, .32), (.07, .44), (.042, .62), (.034, .78), (.054, .82), (.054, .87), (.066, .9), (.066, 1.)]
def baluster(o, path, s, d, y0, h, n=8, k=1., mat=SL, lod=0):
    pr = BAL if not lod else [BAL[i] for i in ((0, 1, 2, 4, 6, 7, 9, 11) if lod == 1 else (0, 2, 4, 6, 7, 9, 11))]
    n = (n, 6, 6)[lod]
    o.lathe(path, s, d, [(r*k, y0+t*h) for r, t in pr], mat, n=n, cell=(6, 9) if lod < 2 else (4, 6), a0=pi/n, a1=pi/n+2*pi)

RAIL = [(-.03, 0), (0, .0), (0, .03), (.025, .045), (.03, .07), (.03, .12), (.012, .145), (-.03, .155)]
def balustrade(o, path, s0, s1, y0, d, h=1., pitch=.25, n=8, w=.24, mat=SL, lod=0, k=1., under=True):
    a = w/2; pb = .13*h; ph = .17*h
    pl = [(s0, d+a), (s1, d+a)]; pk = [(s1, d-a), (s0, d-a)]
    base = [(.03, y0), (.03, y0+pb*.55), (0, y0+pb), (-.05, y0+pb)]
    rail = [(-.05, y0+h-ph)]+[(u, y0+h-ph+v/.155*ph) for u, v in RAIL]
    for q in (pl, pk):
        o.mould(path, q, base, mat, caps=(False, False)); o.mould(path, q, rail, mat, caps=(False, False))
    i = a-.05; sb = [s0]+sbreaks(path, s0, s1)+[s1]
    for yy, fl in ((y0+pb, False), (y0+h-ph, True)):
        o.poly(path, [(s0, d-i), (s1, d-i), (s1, d+i), (s0, d+i)], mat, yy, plane='sd', flip=fl, dens=.6)
    o.poly(path, [(s0, d-a+.03), (s1, d-a+.03), (s1, d+a-.03), (s0, d+a-.03)], mat, y0+h, plane='sd', dens=.8)
    L = s1-s0; m = max(1, int(round(L/pitch))); p = L/m
    for j in range(m): baluster(o, path, s0+(j+.5)*p, d, y0+pb, h-pb-ph, n=n, k=k, mat=mat, lod=lod)

def pier(o, path, s, d, y0, h, w=.4, mat=SL, wd=None, cap=True, panel=True):
    """square stone pier with moulded base and cap; h to the top"""
    a = w/2; b = (wd or w)/2
    pr = prof(.05, y0, ('v', .09), ('l', -.012, .012), ('ca', -.0, .0), n=2)[:3]+[(.0, y0+.14), (.0, y0+h-.17)]
    if cap: pr += [(.012, y0+h-.165), (.02, y0+h-.13), (.05, y0+h-.105), (.055, y0+h-.03), (.03, y0+h)]
    else: pr += [(0, y0+h)]
    o.mould(path, [(s-a, d+b), (s+a, d+b), (s+a, d-b), (s-a, d-b)], pr, mat, closed=True, top=y0+h)
    if panel and h > .7:
        q = rect(s-a+.07, s+a-.07, y0+.22, y0+h-.25)
        o.slab(path, q, d+b-.01, d+b+.018, mat, c=.012)

VASE = [(.30, 0), (.30, .06), (.22, .09), (.11, .15), (.15, .235), (.12, .27), (.36, .42), (.46, .55), (.47, .66), (.4, .74),
        (.52, .82), (.53, .86), (.42, .875), (.1, .945), (.12, .97), (0, 1.)]
def vase(o, path, s, d, y, h=.75, n=12, mat=SL, dens=.5):
    H = h; k = h*.62
    fl = lambda a, yy, r: r*(1+.045*np.cos(8*a)*np.exp(-(((yy-y)/H-.47)/.13)**2))
    o.lathe(path, s, d, [(r*k, y+t*H) for r, t in VASE], mat, n=n, dens=dens, f=fl if n >= 16 else None)

def ball(o, path, s, d, y, r=.16, mat=SL, n=10):
    P = [(.75*r, y), (.75*r, y+.06), (.4*r, y+.1), (.45*r, y+.13)]
    c = y+.12+r*.95
    P += [(r*math.cos(t), c+r*math.sin(t)) for t in np.linspace(-1.05, pi/2, 8)]
    P[-1] = (0, c+r); o.lathe(path, s, d, P, mat, n=n, dens=.5)

def capital(o, path, s, d, y0, h, r, mat=SL, n=24, a0=0., a1=2*pi, sq=1.55):
    """Corinthian-like capital: two rows of leaves, corner volutes, moulded abacus"""
    T = [0, .1, .22, .33, .39, .42, .54, .66, .73, .77, .88, 1.]
    def bell(t): return 1.0+.1*t+.35*max(0, t-.5)**1.5
    pr = [(r*.97, y0), (r*1.12, y0+.008*h), (r*1.13, y0+.035*h), (r*1.02, y0+.06*h)]+[(r*bell(t), y0+h*(.08+t*.9)) for t in T]
    tt = np.array([-1, -1, -1, -1]+T)
    def f(a, yy, R):
        t = tt[None, :]
        l1 = np.maximum(0, np.cos(4*a))**.6; l2 = np.maximum(0, np.cos(4*a+pi))**.6
        A1 = np.where((t >= 0) & (t <= .42), .10+.34*np.clip(t/.38, 0, 1)**2.2, 0); A1 = np.where(t > .4, .16*(t < .45), A1)
        A2 = np.where((t > .3) & (t <= .74), .08+.42*np.clip((t-.3)/.38, 0, 1)**2.2, 0); A2 = np.where((t > .7) & (t < .76), .2, A2)
        V = np.maximum(0, np.cos(2*a+pi))**3 * np.where(t > .6, np.clip((t-.6)/.2, 0, 1)*.62, 0)
        ve = 1-.1*np.cos(16*a)*(t >= 0)*(t < .74)
        return R*(1+(l1*A1+l2*A2)*ve+V)
    o.lathe(path, s, d, pr, mat, n=n, f=f, ang=62, dens=.6, a0=a0, a1=a1)
    w = r*sq; ya = y0+h*.925
    ab = [(-.06*r-.02, ya-.01), (0, ya), (0, ya+.03*h+.02), (.025, ya+.05*h+.03), (.025, y0+h+.02)]
    if abs(a1-a0-2*pi) < 1e-6: o.mould(path, [(s-w, d+w), (s+w, d+w), (s+w, d-w), (s-w, d-w)], ab, mat, closed=True, top=y0+h+.02, bottom=ya-.01, dens=.6)
    else:
        o.mould(path, [(s-w, d-.05), (s-w, d+w), (s+w, d+w), (s+w, d-.05)], ab, mat, caps=(False, False), dens=.6)
        o.poly(path, [(s-w, d-.05), (s+w, d-.05), (s+w, d+w), (s-w, d+w)], mat, ya-.01, plane='sd', flip=True, dens=.4)

def column(o, path, s, d, y0, y1, r, mat=SL, n=18, a0=0., a1=2*pi, caph=None, plinth=True, tap=.86, nc=20):
    """attic base, shaft with entasis, capital; y1 = top of the abacus"""
    ch = caph or r*2.5; full = abs(a1-a0-2*pi) < 1e-6
    b = r*1.42; p = r*.42
    if full: o.mould(path, [(s-b, d+b), (s+b, d+b), (s+b, d-b), (s-b, d-b)], [(0, y0), (0, y0+p-.008), (-.008, y0+p)], mat, closed=True, top=y0+p, dens=.8)
    else: o.box(path, s-b, s+b, y0, y0+p, d-.03, d+b, mat, back=False, c=.008)
    y = y0+p
    pr = [(r*1.36, y)]+prof(r*1.28, y, ('to', r*.34), n=2)[1:]+[(r*1.2, y+r*.36), (r*1.12, y+r*.44), (r*1.16, y+r*.52)]+prof(r*1.12, y+r*.54, ('to', r*.2), n=2)[1:]+[(r*1.06, y+r*.76), (r*1.0, y+r*.88)]
    yt = y1-ch; ys = pr[-1][1]
    for t in (.33, .66, .9, 1.): pr.append((r*(1-(1-tap)*t**1.8), ys+(yt-ys)*t))
    o.lathe(path, s, d, pr, mat, n=n, a0=a0, a1=a1)
    capital(o, path, s, d, yt, ch-.02, r*tap, mat, a0=a0, a1=a1, n=nc if full else nc//2)

# ------------------------------------------------------------------ walls
def banded(o, path, s0, s1, y0, y1, d1, mat=Y, pitch=.41, g=.03, d0=-.03, dens=1.):
    """pilaster strip with horizontal V joints"""
    m = max(1, int(round((y1-y0)/pitch))); p = (y1-y0)/m; pr = [(0, y0)]
    for i in range(1, m): y = y0+i*p; pr += [(0, y-g*.55), (-g, y), (0, y+g*.55)]
    pr.append((0, y1)); pr = np.array(pr); S = [s0]+sbreaks(path, s0, s1)+[s1]
    P = np.zeros((len(S)+2, len(pr), 3)); P[:, :, 1] = pr[:, 1]
    P[0, :, 0] = s0; P[0, :, 2] = d0; P[-1, :, 0] = s1; P[-1, :, 2] = d0
    for i, s in enumerate(S): P[i+1, :, 0] = s; P[i+1, :, 2] = d1+pr[:, 0]
    # side joints: keep the notch in s as well
    P[1, :, 0] = s0-pr[:, 0]*(1 if d1-d0 > .06 else 0); P[-2, :, 0] = s1+pr[:, 0]*(1 if d1-d0 > .06 else 0)
    o.grid(path, P, mat, dens=dens, ang=25)

def recess(o, path, s0, s1, y0, y1, d, depth, mat=Y, m=.035):
    """sunk panel: moulded edge and back plane (the wall must have a hole there)"""
    P = rect(s0, s1, y0, y1)
    o.curve(path, P, [(-m, d-depth), (-m*.55, d-depth*.5), (-m*.3, d-depth*.45), (0, d)], mat, closed=True, uv='box')
    o.poly(path, rect(s0+m, s1-m, y0+m, y1-m), mat, d-depth)

def base_run(o, path, s0, s1, wins, H=2.15, d=.14, hw=.5, y0=.36, ys=.88, first=0, eared=True):
    """rusticated stone base: plinth, coursed ashlar, voussoired cellar arches, coping that lifts over them"""
    o.mould(path, [(s0, 0), (s1, 0)], [(d-.02, 0), (d+.09, 0), (d+.09, .27), (d+.07, .3), (d, .33), (d-.02, .33)], SG, caps=(True, True))
    ct = H-.17; rows = 4 if H > 1.7 else 3; ch = (ct-.33)/rows; polys = []; ring = []
    outs = []
    for c in wins:
        w = .27; O = sg.Polygon(arch(c, hw+w, .33, ys, n=9)); outs.append(O)
        n = 9
        for i in range(n):
            a0 = pi-pi*i/n; a1 = pi-pi*(i+1)/n; f = lambda r, a: (c+r*math.cos(a), ys+r*math.sin(a))
            if i == n//2: continue
            polys.append([f(hw, a0), f(hw+w, a0), f(hw+w, a1), f(hw, a1)])
        a0 = pi-pi*(n//2)/n; a1 = pi-a0
        k = [f(hw, a0), (c-.2, ct), (c+.2, ct), f(hw, a1)]; outs.append(sg.Polygon(k))
        o.slab(path, k, d-.02, d+.07, SG, c=.015)
        for sd in (-1, 1): polys.append([(c+sd*hw, .33), (c+sd*(hw+w), .33), (c+sd*(hw+w), ys), (c+sd*hw, ys)])
        cellar_window(o, path, c, hw, y0, ys, d)
        o.poly(path, rect(c-hw, c+hw, .325, y0), SG, d) if y0 > .33 else None
    U = unary_union(outs) if outs else None
    for r in range(rows):
        x = s0; L = 1.12; k = 0
        n = max(1, int(round((s1-s0)/L))); p = (s1-s0)/n; J = [s0]+[s0+(i+(.5 if (r+first) % 2 else 0))*p for i in range(n+1)]+[s1]
        J = sorted({round(min(max(j, s0), s1), 4) for j in J})
        for a, b in zip(J, J[1:]):
            q = sg.box(a, .33+r*ch, b, .33+(r+1)*ch)
            if U is not None: q = q.difference(U)
            for g in (q.geoms if hasattr(q, 'geoms') else [q]):
                g = g.simplify(1e-4)
                if g.area > 2e-3: polys.append(np.array(g.exterior.coords)[:-1])
    o.blocks(path, polys, d, SG)
    # coping, lifting like an eyebrow over every window
    P = [(s0, ct)]
    if eared:
        for c in wins:
            P += [(c-1.02, ct)]+[(c-1.02+.42*t, ct+.27*(3*t*t-2*t**3)) for t in (.25, .5, .75, 1.)]
            P += [(c+.6+.42*t, ct+.27*(1-(3*t*t-2*t**3))) for t in (0, .25, .5, .75, 1.)]
            o.poly(path, [(c-1.02, ct)]+[(c-1.02+.42*t, ct+.27*(3*t*t-2*t**3)) for t in (.25, .5, .75, 1.)]+[(c+.6+.42*t, ct+.27*(1-(3*t*t-2*t**3))) for t in (0, .25, .5, .75, 1.)], SG, d)
    P.append((s1, ct))
    Q = []
    for i in range(len(P)-1):
        Q.append(P[i]); 
        if P[i+1][0]-P[i][0] > 1.: Q += [(x, P[i][1]+(x-P[i][0])/(P[i+1][0]-P[i][0])*(P[i+1][1]-P[i][1])) for x in sbreaks(path, P[i][0], P[i+1][0])]
    Q.append(P[-1])
    o.curve(path, Q, [(0, d-.02), (0, d+.02), (.02, d+.05), (.05, d+.065), (.11, d+.065), (.13, d+.045), (.17, -.02)], SG, ends=True)

def dentils(o, path, s0, s1, y0, y1, d0, d1, pitch=.2, w=.11, mat=Y):
    """tooth band as one folded strip (front, sides) plus undersides"""
    n = int((s1-s0)/pitch); p = (s1-s0)/n; P = []
    for i in range(n):
        a = s0+(i+.5)*p-w/2; P += [(a, d0), (a, d1), (a+w, d1), (a+w, d0)]
    P = np.array(P); V = np.concatenate([np.stack([P[:, 0], np.full(len(P), y0), P[:, 1]], 1), np.stack([P[:, 0], np.full(len(P), y1), P[:, 1]], 1)])
    m = len(P); F = []; uv = []; uvl = []
    X = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    for i in range(n):
        for k in range(3):
            a = 4*i+k; F.append([a, a+1, a+1+m, a+m]); uv += [(X[a], y0), (X[a+1], y0), (X[a+1], y1), (X[a], y1)]; uvl += [(X[a], 0), (X[a+1], 0), (X[a+1], y1-y0), (X[a], y1-y0)]
        a = 4*i; F.append([a, a+3, a+2, a+1]); t = d1-d0
        uv += [(P[a, 0], d0), (P[a+3, 0], d0), (P[a+2, 0], d1), (P[a+1, 0], d1)]; uvl += [(X[a+1], -.02-t), (X[a+2], -.02-t), (X[a+2], -.02), (X[a+1], -.02)]
    o.emit(path, V, F, mat, uv, uvl, .8, 30.)

def downpipe(o, path, s, d, y0, y1, r=.055):
    o.lathe(path, s, d, [(r*1.5, y0), (r*1.5, y0+.12), (r, y0+.14), (r, y1)], CU, n=8, dens=.6)
    y = y0+1.2
    while y < y1-.3: o.lathe(path, s, d, [(r*1.02, y-.03), (r*1.3, y-.025), (r*1.3, y+.025), (r*1.02, y+.03)], CU, n=8, cell=(6, 3)); y += 2.1

# ------------------------------------------------------------------ height field ornaments (x, y in -1..1)
def _g(nx, ny):
    nx = max(9, round(nx*.8)); ny = max(8, round(ny*.8))
    return np.meshgrid(np.linspace(-1, 1, nx), np.linspace(-1, 1, ny), indexing='ij')
def _sm(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def scrollh(x, y, cx, cy, r, turn=1, ph=0.):
    dx = x-cx; dy = y-cy; q = np.hypot(dx, dy)/r; a = np.arctan2(dy, dx)*turn+ph
    s = .5+.5*np.cos(2*pi*(q*1.7)-a)
    return np.where(q < 1, (.45+.55*s)*(1-_sm(.8, 1., q)), 0)
def h_cartouche(nx=22, ny=24, h=.11):
    x, y = _g(nx, ny); e = np.hypot(x/.5, (y+.02)/.56)
    H = np.where(e < 1, .38+.35*np.sqrt(np.clip(1-e*e, 0, 1)), 0)+.75*np.exp(-((e-1.08)/.13)**2)
    for sx in (-1, 1):
        H = np.maximum(H, scrollh(x*sx, y, .62, .66, .34, 1, .6)); H = np.maximum(H, .85*scrollh(x*sx, y, .56, -.7, .3, -1, .4))
        lf = np.exp(-((np.abs(x*sx-.78)/.17)**2+((y-.02)/.42)**2)*1.2)*(.7+.3*np.cos(y*18)); H = np.maximum(H, .8*lf)
    fl = np.exp(-((x/.3)**2+((y-.86)/.2)**2))*(.75+.35*np.cos(x*16)); dr = np.exp(-((x/.2)**2+((y+.86)/.2)**2))*(.8+.2*np.cos(y*20))
    H = np.maximum(H, np.maximum(fl, dr)); H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .16, H*h, -.02)
def h_garland(nx=34, ny=12, h=.1):
    x, y = _g(nx, ny); c = .55-1.05*(1-x*x)
    t = np.abs(y-c)/(.34+.18*(1-np.abs(x))); b = .8+.25*np.sin(x*34)*np.cos(y*9+x*6)
    H = np.sqrt(np.clip(1-t*t, 0, 1))*b
    for sx in (-1, 1): H = np.maximum(H, 1.0*np.sqrt(np.clip(1-((x*sx-.9)/.1)**2-((y-.55)/.4)**2, 0, 1))); H = np.maximum(H, .5*np.exp(-((x*sx-.9)/.06)**2)*(y < .5))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .15, H*h, -.02)
def h_shell(nx=28, ny=20, h=.16):
    x, y = _g(nx, ny); yy = (y+1)/2; r = np.hypot(x, yy); a = np.arctan2(yy, x)
    H = (.35+.65*np.abs(np.cos(a*7.5)))*(.35+.65*_sm(.05, .75, r))*(1-_sm(.93, 1., r))
    H = np.maximum(H, np.sqrt(np.clip(1-(x/.22)**2-(yy/.2)**2, 0, 1)))
    return np.where(H > .1, H*h, -.02)
def h_lyre(nx=16, ny=26, h=.07):
    x, y = _g(nx, ny); H = np.zeros_like(x)
    for k in (-.44, 0, .44): H = np.maximum(H, np.clip(1.25*np.cos((x-k)*pi/.42), 0, 1)*(np.abs(x-k) < .21)*(_sm(-.75-.1, -.62, y+.25*np.abs(k)))*(1-_sm(.55, .62, y)))
    H = np.maximum(H, (np.abs(y-.76) < .16)*(.6+.4*np.cos((y-.76)*12))*(np.abs(x) < .93))
    H = np.maximum(H, .8*np.exp(-((x/.3)**2+((y+.8)/.14)**2)))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .14, H*h, -.02)
def h_rosette(n=14, h=.05, p=8):
    x, y = _g(n, n); r = np.hypot(x, y); a = np.arctan2(y, x)
    H = (.55+.45*np.cos(a*p))*np.sin(np.clip(r/.95, 0, 1)*pi)**.7+.2*(r < .9)
    H = np.maximum(H, np.sqrt(np.clip(1-(r/.26)**2, 0, 1))); H = np.where(r > .97, 0, H)
    return np.where(H > .12, H*h, -.01)
def h_acanth(nx=20, ny=22, h=.12):
    x, y = _g(nx, ny); w = .28+.6*np.sin(np.clip((y+1)/1.9, 0, 1)*pi*.62)**.8*(1-.35*_sm(.4, 1, y)); t = np.abs(x)/w
    ve = .75+.25*np.cos((np.abs(x)*1.6-y)*15); H = np.sqrt(np.clip(1-t**2, 0, 1))*ve*(.45+.55*_sm(-1, .7, y))+.3*np.exp(-(x/.07)**2)*(t < 1)
    H *= 1-_sm(.86, 1., y); H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .12, H*h, -.02)
