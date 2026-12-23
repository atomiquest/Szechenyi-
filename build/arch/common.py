"""Szechenyi courtyard: shared names and helper parts for the section modules (sec_cz, sec_ends, sec_fr).
The functions below up to ground() are the first version of the whole court; arch.py only calls those that no section replaces."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, json, math, time, numpy as np, bpy
sys.path.insert(0, ROOT+'/build/arch')
from geo import *
from parts import *
from shapely import affinity
T0 = time.time()
LAY = json.load(open(ROOT+'/build/layout_v4.json'))
HOLES = []        # shapely polygons (x,z): paving is left out there; sections add to it before the ground is built
OUT = ROOT+'/site/assets/arch.glb'
O = {n: Obj(n, 'g' if n == 'ground' else 'b') for n in ('ground', 'facade_czigler', 'facade_francsek', 'facade_ends', 'cascade', 'balustrade_terrace')}
COL = dict(boxes=[], circles=[])

# the court ring --------------------------------------------------------------
R = 29.; LQ = R*pi/2; LH = R*pi
CZ = Line(0, -28.5, 0, 1)            # s = x
FR = Line(0, 29.5, 0, -1)            # s = -x
ER = Arc(30, .5, R, pi, False, 1.0); ER.sg = -1     # s: 0 Czigler corner -> LH Francsek corner
EL = Arc(-30, .5, R, 2*pi, False, 1.0)              # s: 0 Francsek corner -> LH Czigler corner
AP = Arc(0, -30, 15.5, 0., True, .9); AT = math.acos(1.5/15.5)
DR = Arc(0, -30, 11.5, 0., True, .8)

# ------------------------------------------------------------------ runs of mouldings
def entab_cz(o, path, plan, y, top, big=False, den=True, cut_=None):
    """architrave, frieze, dentil band, cornice and gutter. plan: [(s,d)] with breaks"""
    k = (top-y)/1.0
    ar = [(0, y), (.03, y), (.03, y+.1*k), (.05, y+.11*k), (.05, y+.2*k), (.075, y+.22*k), (.09, y+.255*k), (.09, y+.28*k), (0, y+.29*k)]
    fr_ = [(.0, y+.29*k), (.0, y+.58*k)]
    b = y+.58*k; h = top-b
    co = [(0, b), (.03, b+.02*h)]+prof(.03, b+.02*h, ('ov', .06, .14*h))[1:]+[(.1, b+.17*h), (.1, b+.42*h), (.13, b+.43*h)]
    co += prof(.13, b+.43*h, ('ov', .07, .1*h))[1:]+[(.42, b+.545*h), (.42, b+.52*h), (.45, b+.52*h), (.45, b+.7*h), (.475, b+.71*h)]
    co += prof(.475, b+.72*h, ('cy', .12, .22*h))[1:]+[(.61, b+.95*h), (.61, top), (.0, top+.03)]
    o.mould(path, plan, ar, Y, caps=(False, False)); o.mould(path, plan, fr_, Y, caps=(False, False)); o.mould(path, plan, co, Y, caps=(True, True))
    if den:
        for (a, d0), (c, d1) in zip(plan, plan[1:]):
            if abs(d0-d1) < 1e-6 and c-a > .6: dentils(o, path, a+.06, c-.06, b+.2*h, b+.4*h, d0+.09, d0+.2, .235, .13)
    # gutter lip
    o.mould(path, plan, [(.58, top-.015), (.655, top+.0), (.68, top+.05), (.66, top+.095), (.63, top+.095), (.62, top+.05), (.5, top+.035)], CU, caps=(False, False), dens=.6)

def mutules(o, path, S, d, y, w=.3, mat=SL, gap=.24, out=.26):
    for s in S:
        for e in (-gap, gap): o.box(path, s+e-w*.42, s+e+w*.42, y-.1, y+(.12 if out > .3 else 0), d-.02, d+out, mat, c=.012, back=False, bottom=True, top=False, dens=.6)

def field(o, path, s0, s1, y0, y1, holes=(), panel=None, d=0., mat=Y):
    """plaster wall between pilasters; holes = opening outlines, panel=(s0,s1,y0,y1) sunk panel"""
    H = [list(h) for h in holes]
    if panel: H.append(rect(*panel)); recess(o, path, *panel, d, .05, mat)
    o.poly(path, [(s0, y0), (s1, y0), (s1, y1), (s0, y1)], mat, d, holes=H)

def pil(o, path, s, w, y0, y1, d=.075, cap=True, base=True, mat=Y, dd=0.):
    a, b = s-w/2, s+w/2
    yb = y0+(.2 if base else 0); yt = y1-(.26 if cap else 0)
    banded(o, path, a, b, yb, yt, dd+d, mat)
    pl = [(a, dd-.02), (a, dd+d), (b, dd+d), (b, dd-.02)]
    if base: o.mould(path, pl, [(.05, y0), (.05, y0+.11)]+prof(.05, y0+.11, ('l', -.03, .02), ('v', .03), ('l', -.02, .04))[1:], mat, caps=(False, False))
    if cap: o.mould(path, pl, [(0, yt), (.022, yt+.01), (.022, yt+.045), (0, yt+.055), (0, yt+.13)]+prof(0, yt+.13, ('ov', .05, .05), ('v', .015), ('h', .015), ('v', .05), ('h', -.065))[1:], mat, caps=(False, False))

# ================================================================== CZIGLER SIDE
def cz_pair_bay(o, path, a, b, win=True):
    """bay with a pair of small high windows (a,b: pilaster faces)"""
    c = (a+b)/2; w = .86; m = .12; y0, y1 = 5.95, 7.02
    holes = [rect(c-m-w, c-m, y0, y1), rect(c+m, c+m+w, y0, y1)]
    field(o, path, a, b, 2.1, 7.6, holes, (a+.24, b-.24, 2.45, 5.45))
    for q in holes:
        rect_window(o, path, q[0][0], q[2][0], y0, y1, 0, .2, 2, 2)
    o.slab(path, rect(c-m+.0, c+m-.0, y0, y1), -.02, .035, SL)
    o.mould(path, [(c-w-m-.1, 0), (c+w+m+.1, 0)], [(-.01, y0-.14), (.03, y0-.13), (.05, y0-.07), (.09, y0-.06), (.09, y0-.02), (.07, y0), (-.02, y0+.012)], SL)
    o.curve(path, [(c-w-m, y0), (c-w-m, y1), (c+w+m, y1), (c+w+m, y0)], archi(.16, .06), Y, uv='box')

def aedicule(o, path, c, w=3.0, d=1.35, top=6.0, light=True):
    """one storey porch-like block with a hooded window, crowned by a stone balustrade"""
    a, b = c-w/2, c+w/2; f = Off(path, d) if path.ds else path.frame(0, d); 
    base_run(o, f, a-.0, b+.0, [c], 2.15, .12, .46)
    # base sides
    pl = [(a, 0), (a, d), (b, d), (b, 0)]
    for s, fl in ((a, False), (b, True)): 
        o.poly(path, [(0, 0), (d+.104, 0), (d+.104, 2.1), (0, 2.1)], SG, s, plane='dy', flip=fl)
    ww = .56; y0, y1 = 2.95, 4.75
    P = rect(c-ww, c+ww, y0, y1)
    q = .52
    o.poly(f, rect(a+q, b-q, 2.1, 5.35), Y, 0., holes=[P])
    rect_window(o, f, c-ww, c+ww, y0, y1, 0, .2, 2, 3)
    o.curve(f, [(c-ww, y0), (c-ww, y1), (c+ww, y1), (c+ww, y0)], archi(.18, .07), Y, uv='box', ends=True)
    o.mould(f, [(c-ww-.25, 0), (c+ww+.25, 0)], [(-.01, y0-.18), (.04, y0-.16), (.06, y0-.08), (.1, y0-.07), (.1, y0-.02), (-.01, y0+.01)], SL)
    hd = [(0, y1+.3), (.04, y1+.32)]+prof(.04, y1+.32, ('ov', .08, .07), ('v', .02), ('h', .09), ('v', .06), ('cy', .05, .06))[1:]+[(0, y1+.6)]
    o.mould(f, [(c-ww-.3, 0), (c+ww+.3, 0)], hd, SL)
    for e in (-1, 1): o.slab(f, [(c+e*(ww+.2)-.07, y1-.02), (c+e*(ww+.2)+.07, y1-.02), (c+e*(ww+.2)+.09, y1+.3), (c+e*(ww+.2)-.09, y1+.3)], -.01, .11, SL)
    # rusticated corners wrap round the sides
    H = 5.35
    banded(o, f, a-.0, a+q, 2.1, H, .06, d0=-.01); banded(o, f, b-q, b, 2.1, H, .06, d0=-.01)
    for s, sg_ in ((a, -1), (b, 1)):
        fr = path.frame(s, 0.); sd = rot(fr, sg_*pi/2)
        L = (-d, .0) if sg_ < 0 else (0., d)
        x0, x1 = (0, d) if sg_ < 0 else (-d, 0)
        banded(o, sd, x0, x1, 2.1, H, .0, d0=-.01)
    co = [(0, H), (.03, H+.0), (.03, H+.1), (.05, H+.11), (.05, H+.17)]+prof(.05, H+.17, ('ov', .1, .1), ('v', .03), ('h', .1), ('v', .11), ('cy', .07, .09))[1:]+[(.33, H+.52), (.33, H+.56), (-.0, H+.6)]
    pp = [(a, 0), (a, d+.03), (b, d+.03), (b, 0)]
    o.mould(path, pp, co, Y, caps=(False, False))
    o.poly(path, [(a, 0), (b, 0), (b, d+.03), (a, d+.03)], SL, H+.6, plane='sd')
    t = H+.6; e = .1
    for s in (a+.26, b-.26): pier(o, path, s, d-.22, t, 1.12, .42); 
    balustrade(o, path, a+.47, b-.47, t, d-.22, .98, .27, lod=1)
    for s, k in ((a+.26, 1), (b-.26, -1)):
        fr = path.frame(s, 0); sd = rot(fr, -k*pi/2)
        x0, x1 = (0., d-.43) if k > 0 else (-(d-.43), 0.)
        balustrade(o, sd, x0, x1, t, 0., .98, .27, lod=1)
    for s in (a+.26, b-.26): ball(o, path, s, d-.22, t+1.12, .17)

def attic(o, path, a, b, d, y, h, mat=SL, urn=True):
    """tall stone attic: panels between scrolled piers"""
    pl = [(a, -.6), (a, d), (b, d), (b, -.6)]
    pr = [(.06, y), (.06, y+.16), (.03, y+.2), (0, y+.22), (0, y+h-.3)]+prof(0, y+h-.3, ('ov', .06, .07), ('v', .03), ('h', .07), ('v', .08), ('l', -.03, .03))[1:]+[(-.4, y+h)]
    o.mould(path, pl, pr, mat, caps=(False, False))
    n = max(1, int(round((b-a)/2.4))); p = (b-a)/n
    for i in range(n):
        s0, s1 = a+i*p+.42, a+(i+1)*p-.42
        o.slab(path, rect(s0, s1, y+.38, y+h-.45), d-.01, d+.035, mat, c=.02)
        o.relief(path, (s0+s1)/2-min(.75, (s1-s0)/2-.1), y+.42, 2*min(.75, (s1-s0)/2-.1), h-.95, h_garland(26, 11, .1), mat, d+.035, dens=.7)
    for i in range(n+1):
        s = min(max(a+i*p, a+.3), b-.3)
        o.box(path, s-.27, s+.27, y+.02, y+h+.12, d-.5, d+.1, mat, c=.02, bottom=False)
        o.disc(path, s, y+h*.62, [(.23, d+.1), (.23, d+.14), (.17, d+.15), (.15, d+.12), (.09, d+.13), (.05, d+.17), (0, d+.18)], mat, n=14, dens=.6)
        if urn: vase(o, path, s, d-.18, y+h+.12, .8, 12)

def cz_pavilion(o, path, a, b, dp=.45, top=8.6, dormer=True):
    """corner pavilion: rusticated giant pilasters, lower aedicule with balcony, stone attic"""
    c = (a+b)/2; f = Off(path, dp) if path.ds else path.frame(0, dp); w = 1.05
    base_run(o, f, a, b, [], 2.15, .14)
    for s, fl in ((a, False), (b, True)): 
        o.poly(path, [(-.0, 0), (dp+.124, 0), (dp+.124, 2.12), (0, 2.12)], SG, s, plane='dy', flip=fl)
        o.poly(path, [(-.0, 2.1), (dp, 2.1), (dp, 7.65), (0, 7.65)], Y, s, plane='dy', flip=fl)
    y0, y1 = 6.15, 7.2
    holes = [rect(c-.95, c-.08, y0, y1), rect(c+.08, c+.95, y0, y1)]
    field(o, f, a+w, b-w, 2.1, 7.6, holes)
    for q in holes: rect_window(o, f, q[0][0], q[2][0], y0, y1, 0, .2, 2, 2)
    o.curve(f, [(c-.95, y0), (c-.95, y1), (c+.95, y1), (c+.95, y0)], archi(.16, .06), Y, uv='box')
    for s in (a+w/2, b-w/2): pil(o, f, s, w-.02, 2.1, 7.6, .09)
    plan = [(a, -.05), (a, dp+.09), (a+w, dp+.09), (a+w, dp), (b-w, dp), (b-w, dp+.09), (b, dp+.09), (b, -.05)]
    entab_cz(o, path, plan, 7.6, top)
    mutules(o, f, [a+w/2, c-1., c+1., b-w/2], .03, 7.6+.58*(top-7.6))
    aedicule(o, path, c, 3.0, dp+1.15)
    attic(o, path, a+.12, b-.12, dp+.12, top+.02, 1.75)

def cz_run(o, path, marks, y1=7.6, top=8.6, kinds=None, pw=1.1, roof=True, first=True, last=True, dp=.075):
    """a row of bays between pilasters at marks"""
    for i, s in enumerate(marks):
        if (i == 0 and not first) or (i == len(marks)-1 and not last): continue
        pil(o, path, s, pw, 2.1, y1, dp)
    wins = []
    for i, (a, b) in enumerate(zip(marks, marks[1:])):
        c = (a+b)/2; wins.append(c); k = kinds[i] if kinds else 'pair'; a, b = a+pw/2, b-pw/2
        if k == 'pair': cz_pair_bay(o, path, a, b)
        elif k == 'arch':
            hw = min(1.0, (b-a)/2-.42); y0, ys = 2.95, 5.6
            field(o, path, a, b, 2.1, y1, [arch(c, hw, y0, ys)])
            arch_window(o, path, c, hw, y0, ys, 0, .24, fan=6, ncol=4, nrow=4)
            o.curve(path, arch(c, hw, y0, ys), archi(.27, .11), SL, uv='par', ends=True)
            keystone(o, path, c, ys+hw-.02, ys+hw+.52, .24, .4, .17)
            o.mould(path, [(c-hw-.32, 0), (c+hw+.32, 0)], [(-.01, y0-.2), (.05, y0-.18), (.07, y0-.09), (.12, y0-.08), (.12, y0-.02), (-.01, y0+.012)], SL)
            for e in (-1, 1): o.slab(path, [(c+e*hw*.9-.08, y0-.55), (c+e*hw*.9+.08, y0-.55), (c+e*hw*.9+.1, y0-.19), (c+e*hw*.9-.1, y0-.19)], -.01, .09, SL)
            o.relief(path, c-hw*.62, 2.28, hw*1.24, .42, h_garland(24, 9, .07), SL, 0, dens=.6)
        elif k == 'hood':
            ww = .62; y0, yt = 3.0, 5.0
            P = rect(c-ww, c+ww, y0, yt); lun = arch(c, .5, 5.95, 6.35, n=10)
            field(o, path, a, b, 2.1, y1, [P, lun])
            rect_window(o, path, c-ww, c+ww, y0, yt, 0, .22, 2, 3)
            o.curve(path, [(c-ww, y0), (c-ww, yt), (c+ww, yt), (c+ww, y0)], archi(.2, .08), SL, uv='par', ends=True)
            o.mould(path, [(c-ww-.27, 0), (c+ww+.27, 0)], [(-.01, y0-.2), (.05, y0-.18), (.07, y0-.09), (.12, y0-.08), (.12, y0-.02), (-.01, y0+.012)], SL)
            # segmental pediment
            pw_ = ww+.36; yb = yt+.3
            o.mould(path, [(c-pw_, 0), (c+pw_, 0)], [(0, yb-.02), (.05, yb), (.05, yb+.04), (.16, yb+.05), (.16, yb+.11), (.0, yb+.12)], SL)
            arc = arch(c, pw_, yb+.12, yb+.12, rise=.36, n=12)
            o.curve(path, arc, [(-.09, 0), (-.09, .05), (-.05, .06), (-.05, .15), (0, .17), (.02, .2), (.045, .2), (.045, 0)], SL, uv='par', ends=True)
            o.poly(path, arc, SL, .02); o.relief(path, c-.3, yb+.12, .6, .32, h_shell(16, 11, .1), SL, .02, dens=.7)
            for e in (-1, 1): o.slab(path, [(c+e*(ww+.21)-.08, yt-.1), (c+e*(ww+.21)+.08, yt-.1), (c+e*(ww+.21)+.1, yb), (c+e*(ww+.21)-.1, yb)], -.01, .12, SL)
            arch_window(o, path, c, .5, 5.95, 6.35, 0, .2, fan=4, ncol=2, nrow=1, n=10)
            o.curve(path, arch(c, .5, 5.95, 6.35, n=10), archi(.17, .06), Y, uv='par', ends=True)
        elif k == 'therm':
            hw = min(1.45, (b-a)/2-.3); y0, ys = 4.6, 5.15
            field(o, path, a, b, 2.1, y1, [arch(c, hw, y0, ys)], (c-hw, c+hw, 2.5, 4.1))
            arch_window(o, path, c, hw, y0, ys, 0, .24, fan=8, ncol=4, nrow=1)
            o.curve(path, arch(c, hw, y0, ys), archi(.3, .11), SL, uv='par', ends=True)
            keystone(o, path, c, ys+hw-.02, y1-.12, .26, .46, .19)
            o.mould(path, [(c-hw-.33, 0), (c+hw+.33, 0)], [(-.01, y0-.2), (.05, y0-.18), (.07, y0-.09), (.12, y0-.08), (.12, y0-.02), (-.01, y0+.012)], SL)
            o.relief(path, c-.62, 2.68, 1.24, 1.24, h_cartouche(22, 24, .1), SL, -.05, dens=.7)
    base_run(o, path, marks[0]-pw/2, marks[-1]+pw/2, wins)
    plan = [(marks[0]-pw/2, 0)]
    for i, s in enumerate(marks): plan += [(s-pw/2, 0), (s-pw/2, dp), (s+pw/2, dp), (s+pw/2, 0)]
    plan = [q for i, q in enumerate(plan) if i == 0 or q != plan[i-1]]
    if plan[1][1] == 0: plan = plan[1:]
    # architrave follows the pilasters, the cornice runs straight
    k = top-y1
    o.mould(path, plan, [(0, y1), (.03, y1), (.03, y1+.1*k), (.05, y1+.11*k), (.05, y1+.2*k), (.075, y1+.22*k), (.09, y1+.255*k), (.09, y1+.28*k), (-.08, y1+.3*k)], Y, caps=(False, False))
    a, b = marks[0]-pw/2, marks[-1]+pw/2
    corn_only(o, path, a, b, y1, top)
    mutules(o, path, [s for s in marks]+wins, .03, y1+.58*k+.0)

def corn_only(o, path, a, b, y1, top, den=True, caps=(False, False)):
    k = top-y1; bb = y1+.58*k; h = top-bb
    co = [(0, y1+.29*k), (0, bb), (.03, bb+.02*h)]+prof(.03, bb+.02*h, ('ov', .06, .14*h))[1:]+[(.1, bb+.17*h), (.1, bb+.42*h), (.13, bb+.43*h)]
    co += prof(.13, bb+.43*h, ('ov', .07, .1*h))[1:]+[(.42, bb+.545*h), (.42, bb+.52*h), (.45, bb+.52*h), (.45, bb+.7*h), (.475, bb+.71*h)]
    co += prof(.475, bb+.72*h, ('cy', .12, .22*h))[1:]+[(.61, bb+.95*h), (.61, top), (0, top+.03)]
    o.mould(path, [(a, 0), (b, 0)], co, Y, caps=caps)
    if den: dentils(o, path, a+.02, b-.02, bb+.2*h, bb+.4*h, .09, .2, .235, .13)
    o.mould(path, [(a, 0), (b, 0)], [(.58, top-.015), (.655, top), (.68, top+.05), (.66, top+.095), (.63, top+.095), (.62, top+.05), (.5, top+.035)], CU, caps=(False, False), dens=.6)

def zinc_roof(o, path, a, b, y, d0, y2, d2, pitch=.62):
    """sloping sheet roof behind an eave with standing seams"""
    S = [a]+sbreaks(path, a, b)+[b]
    P = np.array([[(s, y, d0), (s, y2, d2)] for s in S]); o.grid(path, P, ZN, dens=.35)
    n = int((b-a)/pitch); L = np.array([0, y2-y, d2-d0]); up = np.array([0, d0-d2, y2-y]); up = up/np.linalg.norm(up)*.045
    for i in range(n):
        s = a+(i+.5)*(b-a)/n; w = .018
        A = np.array([s, y, d0]); B = np.array([s, y2, d2]); e = np.array([w, 0, 0])
        o.grid(path, [[A-e, B-e], [A-e*.6+up, B-e*.6+up], [A+e*.6+up, B+e*.6+up], [A+e, B+e]], ZN, dens=.3, cell=(6, 24))

def czigler():
    o = O['facade_czigler']; o.tag = 'wings'
    for sg_ in (1, -1):
        def m(L): return sorted(sg_*x for x in L)
        ex = 15.5*math.sin(AT)
        # two bays, pavilion up to the ring
        marks = m([ex+.55, 19.3, 23.0]); cz_run(o, CZ, marks, first=True, last=True)
        a, b = m([23.55, 30.]); cz_pavilion(o, CZ, a, b)
        x0, x1 = m([ex-1., 23.7]); zinc_roof(o, CZ, x0, x1, 8.66, .5, 10.7, -7.)
        downpipe(o, CZ, sg_*(ex+.2), .2, .2, 8.5)
        downpipe(o, CZ, sg_*23.28, .2, .2, 8.5)
    apse(o); drum(o); 
    for sg_ in (1, -1): turret(o, 13.*sg_, -31.); big_dome(o, 36.*sg_, -41.)
    back_block(o)

def apse(o):
    o.tag = 'apse'
    S = lambda deg: 15.5*math.radians(deg); e = 15.5*AT
    H0, y1, top = 2.2, 8.35, 9.5; pw = 1.55
    pils = [S(a) for a in (-75, -45, -15, 15, 45, 75)]; wins = [S(a) for a in (-60, -30, 0, 30, 60)]
    base_run(o, AP, -e, e, wins, 2.2, .16, hw=.62, y0=.36, ys=.92)
    hw, y0, ys = 1.42, 4.55, 6.12
    for c in wins:
        a, b = c-S(15)+pw/2, c+S(15)-pw/2
        # layered field: outer strips, inner sunk field with the window
        op = arch(c, hw+.42, y0-.0, ys, n=18)
        field(o, AP, a, b, 2.15, y1, [arch(c, hw, y0, ys, n=18)])
        arch_window(o, AP, c, hw, y0, ys, 0, .32, fan=9, ncol=4, nrow=3, n=18, mat=WW)
        o.curve(AP, arch(c, hw, y0, ys, n=18), archi(.36, .13), Y, uv='par', ends=True, ang=30)
        keystone(o, AP, c, ys+hw-.03, y1-.02, .3, .52, .22, Y)
        o.mould(AP, [(c-hw-.42, 0), (c+hw+.42, 0)], [(-.01, y0-.24), (.05, y0-.22), (.08, y0-.1), (.14, y0-.09), (.14, y0-.02), (-.01, y0+.012)], SL)
        # soft scroll frames either side of the arch
        for k in (-1, 1): o.slab(AP, [(c+k*(hw+.3+u), ys+v) for u, v in ((0, -.95), (.12, -.95), (.2, -.5), (.32, -.42), (.32, .2), (0, .2))], -.01, .1, Y, c=.018)
    for s in pils:
        pil(o, AP, s, pw, 2.15, y1, .09)
        # fluted cartouche: shield with a round foot, a disc and five pendent flutes
        o.slab(AP, [(s-.5, 5.55), (s-.5, 7.45), (s+.5, 7.45), (s+.5, 5.55)]+[(s+.5*math.cos(q), 5.55-.52*math.sin(q)) for q in np.linspace(.32, pi-.32, 9)], .06, .13, Y, c=.022)
        o.curve(AP, rect(s-.5, s+.5, 7.45, 7.62), [(-.03, .06), (-.03, .15), (.03, .17), (.05, .15), (.05, .06)], Y, closed=True, uv='par', dens=.6)
        o.disc(AP, s, 7.05, [(.24, .125), (.24, .165), (.2, .18), (.17, .15), (0, .16)], Y, n=16, dens=.8)
        for u in (-.32, -.16, 0, .16, .32):
            r = .058; q = [(s+u, 5.42+.9*u*u), (s+u, 7.05-math.sqrt(.115-u*u if abs(u) < .3 else .02))]
            o.curve(AP, q, [(-r, .125), (-r*.75, .165), (0, .185), (r*.75, .165), (r, .125)], Y, uv='par', ends=True, dens=.7)
    for k in (-1, 1):  # leftovers next to the wings
        a, b = sorted((k*(S(75)+pw/2), k*e)); o.poly(AP, rect(a, b, 2.15, y1), Y, 0.)
    marks = pils; k = top-y1
    plan = [(-e, 0)]
    for s in marks: plan += [(s-pw/2, 0), (s-pw/2, .09), (s+pw/2, .09), (s+pw/2, 0)]
    plan.append((e, 0))
    o.mould(AP, plan, [(0, y1), (.03, y1), (.03, y1+.1*k), (.05, y1+.11*k), (.05, y1+.2*k), (.075, y1+.22*k), (.09, y1+.255*k), (.09, y1+.28*k), (-.09, y1+.3*k)], Y, caps=(False, False))
    corn_only(o, AP, -e-2.4, e+2.4, y1, top)
    mutules(o, AP, [S(a) for a in range(-75, 76, 10)], .03, y1+.58*k, .52, gap=.31, out=.4)
    for c in wins:   # frieze ventilation slots
        for u in (-.75, .75):
            yv = y1+.33*k; o.curve(AP, rect(c+u-.48, c+u+.48, yv, yv+.24), [(-.03, .0), (-.03, .025), (0, .025), (.0, 0)], Y, closed=True, uv='box', dens=.5)
            for q in range(3): o.mould(AP, [(c+u-.45, 0), (c+u+.45, 0)], [(.002, yv+.03+q*.065), (.018, yv+.03+q*.065), (.004, yv+.085+q*.065)], IB, caps=(False, False), dens=.4)
    for a in (-52, 52): downpipe(o, AP, S(a)-.0, .22, .2, 9.35)
    # glazed and sheet roof up to the drum
    zinc_roof(o, AP, -e-2.4, e+2.4, top+.05, .5, 10.35, -4.05, .8)

def drum(o):
    o.tag = 'drum'; r = 11.5; S = lambda deg: r*math.radians(deg); y0, yp = 10.1, 13.35
    pw = 1.0; hw = 1.45
    for i, a in enumerate((-60, -30, 0, 30, 60)):
        c = S(a); s0, s1 = c-S(15), c+S(15); ws, wt = 10.95, 12.25; rise = .62
        crest = arch(c, s1-c-pw/2+.02, yp-.55, yp-.55, rise=.62, n=14)       # curved head of the bay
        out = [(s0+pw/2-.02, y0-.2)]+crest+[(s1-pw/2+.02, y0-.2)]
        op = arch(c, hw, ws, wt, rise=rise, n=12)
        o.poly(DR, out, SL, 0., holes=[op], ang=30)
        o.curve(DR, op, [(0, -.26), (0, 0)], SL, closed=True, uv='box')
        f = .06; glaze(o, DR, op, -.26, list(np.linspace(c-hw+f, c+hw-f, 6)), [ws+f, ws+.62, wt], mat=WW)
        # upper panes of the segmental head
        X = np.linspace(c-hw+f, c+hw-f, 6); RR = (hw*hw+rise*rise)/(2*rise); hy = lambda x: wt+rise-RR+math.sqrt(RR*RR-(x-c)**2)-.02
        bar(o, DR, (c-hw, wt), (c+hw, wt), .05, -.26, -.215, WW)
        for q in range(5):
            pane(o, DR, [(X[q], wt), (X[q], hy(X[q])), (X[q+1], hy(X[q+1])), (X[q+1], wt)], -.255)
            if q: bar(o, DR, (X[q], wt), (X[q], hy(X[q])), .035, -.26, -.225, WW)
        o.curve(DR, op, archi(.24, .1), SL, uv='par', ends=True)
        keystone(o, DR, c, wt+rise-.02, yp-.2+.12, .3, .46, .17)
        o.mould(DR, [(c-hw-.3, 0), (c+hw+.3, 0)], [(-.01, ws-.22), (.05, ws-.2), (.07, ws-.1), (.13, ws-.09), (.13, ws-.02), (-.01, ws+.01)], SL)
        o.slab(DR, rect(c-hw+.1, c+hw-.1, 10.12, 10.65), -.01, .04, SL, c=.02)
        # hood moulding along the curved head
        o.curve(DR, crest, [(-.1, -.02), (-.1, .06), (-.04, .08), (-.02, .16), (.04, .2), (.08, .28), (.13, .28), (.16, .22), (.16, -.35)], SL, uv='par', ends=True, ang=40)
    for a in (-75, -45, -15, 15, 45, 75):
        s = S(a); fr = DR.frame(s)
        # buttress with a volute and an urn
        o.box(fr, -pw/2, pw/2, 9.7, 10.3, -.3, .62, SL, c=.03)
        o.box(fr, -pw/2+.06, pw/2-.06, 10.3, yp-.05, -.3, .34, SL, c=.02)
        o.slab(fr, rect(-pw/2+.2, pw/2-.2, 10.5, yp-.75), .33, .375, SL, c=.02)
        th = np.linspace(0, 1, 13)
        sc = [(.34+.26*math.sin(pi*t*.98)**1.5*(1.1-t)+.13*math.exp(-((t-.93)/.06)**2), 10.32+t*1.25) for t in th]
        o.mould(fr, [(-.24, 0), (.24, 0)], [(.3, 10.31)]+sc+[(.3, 11.6)], SL, dens=.7, ang=50)
        o.mould(fr, [(-pw/2, -.3), (-pw/2, .4), (pw/2, .4), (pw/2, -.3)], [(-.12, yp-.05), (.02, yp-.03), (.02, yp+.03)]+prof(.02, yp+.03, ('ov', .07, .07), ('v', .02), ('h', .06), ('v', .08), ('l', -.03, .03))[1:]+[(-.5, yp+.27)], SL, caps=(False, False))
        o.relief(fr, -.36, yp-.72, .72, .68, h_acanth(14, 14, .16), SL, .34, dens=.7)
        o.box(fr, -.24, .24, yp+.22, yp+.55, -.18, .3, SL, c=.02); vase(o, fr, 0, .06, yp+.55, .95, 14)
    # small zinc roof between the bays and the attic ring
    A2 = Arc(0, -30, 10.35, 0., True, .8); e = 10.35*math.radians(112); k = 10.35
    pr = [(1.0, 12.95), (1.0, 13.45), (0., 13.95)]; o.mould(A2, [(-e, 0), (e, 0)], pr, ZN, caps=(False, False), dens=.4)
    o.mould(A2, [(-e, 0), (e, 0)], [(.1, 13.85), (.1, 14.02), (.05, 14.06), (0, 14.08)], SL, caps=(False, False))
    W = []; 
    for a in range(-100, 101, 20):
        s = k*math.radians(a)
        for u in (-.34, .34): W.append(rect(s+u-.2, s+u+.2, 14.28, 14.85))
    o.poly(A2, rect(-e, e, 14.05, 15.02), SL, 0., holes=W)
    for q in W:
        o.curve(A2, q, [(0, -.16), (0, 0)], SL, closed=True, uv='box', dens=.6); pane(o, A2, q, -.155)
        bar(o, A2, ((q[0][0]+q[2][0])/2, q[0][1]), ((q[0][0]+q[2][0])/2, q[1][1]), .03, -.155, -.12, IB)
    for a in range(-110, 111, 20):
        s = k*math.radians(a); o.slab(A2, rect(s-.3, s+.3, 14.1, 15.0), -.01, .06, SL, c=.015)
    o.mould(A2, [(-e, 0), (e, 0)], [(0, 14.98), (.04, 15.0)]+prof(.04, 15., ('ov', .08, .07), ('v', .02), ('h', .22), ('v', .07), ('cy', .08, .09))[1:]+[(.44, 15.27), (.44, 15.31)], SL, caps=(False, False))
    o.lathe(Line(0, -30, 0, 1), 0, 0, [(10.8, 15.3), (10.75, 15.36), (7.5, 16.0), (4., 16.45), (0, 16.6)], ZN, n=72, a0=-math.radians(115), a1=math.radians(115), dens=.35)
    # shell acroterion on the axis
    f = Line(0, -30, 0, 1).frame(0, 9.6); y = 15.35
    o.box(f, -1.0, 1.0, y, y+.5, -.6, .45, SL, c=.03); o.box(f, -.75, .75, y+.5, y+.8, -.5, .35, SL, c=.03)
    o.disc(f, 0, y+1.75, [(1.0, -.4), (1.02, .1), (.98, .2), (.86, .24), (.8, .16), (.74, .17), (.7, .26), (.55, .34), (.3, .4), (0, .42)], SL, n=30, dens=.7)
    o.relief(f, -.5, y+1.2, 1.0, 1.05, h_shell(18, 16, .16), SL, .36, dens=.7)
    for q in (-1, 1): o.disc(f, q*1.05, y+1.05, [(.42, -.3), (.42, .16), (.34, .22), (.28, .14), (.2, .15), (.14, .24), (0, .27)], SL, n=16, dens=.6)

def turret(o, x, z):
    o.tag = 'turret'; b = 2.25; F0 = Line(x, z, 0, 1); y0, y1 = 9.0, 13.0
    for k in range(4):
        f = rot(F0, k*pi/2, 0, 0).frame(0, b) if k else F0.frame(0, b)
        if k == 2: 
            o.poly(f, rect(-b, b, 11.2, y1+.4), Y, 0., dens=.3); continue
        o.poly(f, rect(-b+.6, b-.6, y0, y1), Y, -.05, holes=[]); 
        for s in (-b+.3, b-.3): banded(o, f, s-.3-(.0), s+.3, y0, y1-.0, .0, d0=-.06, pitch=.42)
        # oval cartouche in a stone frame
        o.relief(f, -.95, 10.35, 1.9, 2.1, h_cartouche(24, 26, .2), SL, -.05, dens=.8)
        o.curve(f, rect(-1.25, 1.25, 10.05, 12.75), [(-.1, -.06), (-.1, -.01), (-.05, .01), (0, .01), (0, -.06)], Y, closed=True, uv='par')
        # curved gable
        arc = arch(0, b-.1, y1+.35, y1+.35, rise=.78, n=16)
        o.poly(f, arc, Y, 0.); o.curve(f, arc, [(-.12, -.01), (-.12, .06), (-.05, .08), (-.03, .2), (.05, .24), (.1, .3), (.14, .3), (.14, -.7)], Y, uv='par', ends=True, ang=40)
        o.relief(f, -.7, y1+.4, 1.4, .62, h_shell(18, 12, .12), Y, 0, dens=.7)
        o.mould(f, [(-.32, -.35), (-.32, .22), (.32, .22), (.32, -.35)], [(0, y1+1.0), (0, y1+1.75), (.05, y1+1.78), (.07, y1+1.86), (.07, y1+1.95), (-.3, y1+2.0)], SL, caps=(False, False))
        o.relief(f, -.28, y1+1.08, .56, .6, h_acanth(12, 12, .08), SL, .22, dens=.6)
    pl = [(-b, b), (b, b), (b, -b), (-b, -b)]
    co = [(-.02, y1-.02), (.04, y1), (.04, y1+.08)]+prof(.04, y1+.08, ('ov', .08, .07), ('v', .02), ('h', .16), ('v', .08), ('cy', .07, .09))[1:]+[(.36, y1+.36), (-.8, y1+.55)]
    o.mould(F0, pl, co, Y, closed=True)
    for sx in (-1, 1):
        for sz in (-1, 1): o.box(F0, sx*b*.86-.24, sx*b*.86+.24, y1+.3, y1+.85, sz*b*.86-.24, sz*b*.86+.24, SL, c=.03); 
        vase(o, F0, sx*b*.86, b*.86, y1+.85, .7, 10)
    # copper dome with ribs, and the tall finial
    n = 48; q = 13.55
    o.lathe(F0, 0, 0, [(2.05, y1+.4), (2.05, q+.15), (2.12, q+.2), (2.12, q+.32), (2.0, q+.36)], CU, n=32, dens=.5)
    D = [(1.95*math.cos(t), q+.36+1.75*math.sin(t)) for t in np.linspace(0, pi/2*.9, 11)]
    o.lathe(F0, 0, 0, D, CU, n=n, dens=.7, ang=50, f=lambda a, y, r: r+.045*(np.cos(8*a) > .97)+.012*(np.cos(24*a) > .9))
    t = q+.36+1.72
    o.lathe(F0, 0, 0, [(.42, t-.05), (.46, t+.02), (.3, t+.1), (.26, t+.25), (.44, t+.45), (.5, t+.6), (.4, t+.72), (.2, t+.78), (.15, t+.9), (.13, t+2.1), (.2, t+2.14), (.2, t+2.2), (.1, t+2.26), (.24, t+2.42), (.27, t+2.55), (.2, t+2.68), (.06, t+2.78), (.03, t+3.0), (0, t+3.02)], CU, n=14, dens=.5)

def dome_pier(o, fr, pw):
    o.box(fr, -pw/2, pw/2, 9.6, 10.2, -.3, .4, SL, c=.03)
    for u in (-.33, .33): o.lathe(fr, u, .12, [(.21, 10.2), (.21, 10.3), (.17, 10.36), (.165, 12.9), (.15, 13.2), (.2, 13.24), (.17, 13.3), (.22, 13.5), (.27, 13.62)], SL, n=10, dens=.5)
    o.box(fr, -pw/2+.02, pw/2-.02, 10.2, 13.62, -.3, .1, SL, c=.02)
    o.mould(fr, [(-pw/2, -.3), (-pw/2, .36), (pw/2, .36), (pw/2, -.3)], [(-.0, 13.6), (.03, 13.62), (.03, 13.8), (.05, 13.95)]+prof(.05, 13.95, ('ov', .1, .1), ('v', .03), ('h', .08), ('v', .1), ('l', -.02, .04))[1:]+[(-.5, 14.3)], SL, caps=(False, False), bottom=None)
    o.poly(fr, [(-pw/2, -.3), (pw/2, -.3), (pw/2, .36), (-pw/2, .36)], SL, 13.6, plane='sd', flip=True, dens=.4)
    o.box(fr, -.3, .3, 14.25, 14.75, -.25, .28, SL, c=.03); vase(o, fr, 0, .02, 14.75, 1.15, 12)

def big_dome(o, x, z):
    o.tag = 'dome'; F = Line(x, z, 0, 1); A = Arc(x, z, 5.2, 0., True, .7); r = 5.2; S = lambda deg: r*math.radians(deg)
    y0, yt = 8.6, 14.5; pw = 1.15
    o.lathe(F, 0, 0, [(5.75, 8.), (5.75, 9.3), (5.7, 9.4), (5.35, 9.45), (5.35, 9.9), (5.2, 10.)], SL, n=48, dens=.4)
    for k in range(8):
        a = k*45; c = S(a)
        if k in (3, 4, 5): continue
        s0, s1 = c-S(22.5)+pw/2-.02, c+S(22.5)-pw/2+.02
        hw = 1.3; ws, wy = 11.55, 12.3
        crest = arch(c, s1-c, yt-.8, yt-.8, rise=.75, n=12); op = arch(c, hw, ws, wy, n=12)
        o.poly(A, [(s0, 9.9)]+crest+[(s1, 9.9)], SL, 0., holes=[op], ang=30)
        o.curve(A, op, [(0, -.3), (0, 0)], SL, closed=True, uv='box')
        if k in (0, 1, 2, 6, 7): glaze(o, A, op, -.3, list(np.linspace(c-hw+.05, c+hw-.05, 6)), [ws+.05, wy], top=(c, wy, hw-.03), fan=6)
        o.curve(A, op, archi(.24, .1), SL, uv='par', ends=True)
        keystone(o, A, c, wy+hw-.03, yt-.28, .28, .5, .2, scroll=False)
        o.mould(A, [(c-hw-.3, 0), (c+hw+.3, 0)], [(-.01, ws-.2), (.06, ws-.18), (.08, ws-.09), (.13, ws-.08), (.13, ws-.02), (-.01, ws+.01)], SL)
        o.curve(A, crest, [(-.12, -.02), (-.12, .06), (-.04, .08), (-.02, .2), (.05, .24), (.1, .32), (.15, .32), (.17, .25), (.17, -.5)], SL, uv='par', ang=40)
        for q_ in ((22.5, -22.5) if k == 6 else (22.5,)): dome_pier(o, A.frame(S(a+q_)), pw)
    o.lathe(F, 0, 0, [(5.45, 14.2), (5.0, 14.75), (4.95, 15.1), (5.05, 15.14), (5.08, 15.3), (4.95, 15.36)], CU, n=48, dens=.5)
    # ribbed dome shell
    q = 15.36; D = [(4.85*math.cos(t)**.92, q+5.35*math.sin(t)) for t in np.linspace(0, pi/2*.86, 15)]
    o.lathe(F, 0, 0, D, CU, n=96, dens=.8, ang=50, f=lambda a, y, r_: r_+.06*(np.cos(16*a) > .9)*(.4+.6*r_/4.85))
    for t in (.52, .98): 
        rr = 4.85*math.cos(t)**.92; yy = q+5.35*math.sin(t); o.lathe(F, 0, 0, [(rr+.02, yy-.1), (rr+.16, yy-.06), (rr+.15, yy+.06), (rr-.06, yy+.1)], CU, n=48, dens=.4)
    for k in range(8):    # round dormers
        th = .27; rr = 4.85*math.cos(th)**.92; f = rot(F, math.radians(45*k)).frame(0, rr-.25); y = q+5.35*math.sin(th)
        if k in (3, 4, 5): continue
        o.disc(f, 0, y+.25, [(.62, -.7), (.62, .3), (.56, .4), (.48, .42), (.42, .34), (.4, .2)], CU, n=18, dens=.5); o.disc(f, 0, y+.25, [(.41, .2), (0, .2)], GW, n=8, cell=(4, 4))
        o.box(f, -.72, .72, y-.55, y-.3, -.3, .38, CU, c=.03); o.relief(f, -.45, y+.72, .9, .6, h_shell(14, 9, .2), CU, .15, dens=.5)
    t = q+5.35*math.sin(pi/2*.86); rt = 4.85*math.cos(pi/2*.86)**.92
    o.lathe(F, 0, 0, [(rt+.1, t-.12), (rt+.22, t), (rt+.2, t+.15), (rt-.05, t+.22), (rt-.12, t+.6), (rt+.02, t+.68), (rt+.02, t+.78), (.7, t+.82)], CU, n=24, dens=.5)
    yl = t+.8; o.lathe(F, 0, 0, [(.62, yl), (.62, yl+1.75)], IB, n=12, dens=.4)
    for k in range(8):
        a = 2*pi*k/8; o.lathe(F, .86*math.sin(a), .86*math.cos(a), [(.13, yl), (.13, yl+.12), (.09, yl+.16), (.08, yl+1.4), (.14, yl+1.52), (.15, yl+1.62)], CU, n=8, dens=.4)
        o.lathe(F, 1.12*math.sin(a), 1.12*math.cos(a), [(.09, yl-.1), (.12, yl+.1), (.05, yl+.35), (.02, yl+.62), (0, yl+.63)], CU, n=6, cell=(6, 8))
    u = yl+1.6; o.lathe(F, 0, 0, [(.6, u), (.95, u), (1.08, u+.04), (1.12, u+.16), (1.0, u+.22), (1.0, u+.36), (1.02, u+.5), (.92, u+.85), (.66, u+1.15), (.42, u+1.35), (.3, u+1.5), (.36, u+1.58), (.3, u+1.68), (.2, u+1.75), (.24, u+1.95), (.18, u+2.1), (.09, u+2.2), (.06, u+2.6), (.12, u+2.66), (.12, u+2.74), (.045, u+2.8), (.03, u+3.7), (.1, u+3.78), (.1, u+3.88), (.02, u+3.96), (0, u+4.35)], CU, n=16, dens=.6)
    return u+4.35

def back_block(o):
    """upper storey of the main building between drum and domes"""
    o.tag = 'back'
    f = Line(0, -36.5, 0, 1); y0, y1 = 9.5, 12.6
    for sg_ in (1, -1):
        a, b = sorted((sg_*9., sg_*30.6)); W = []
        for x in np.arange(12.6, 29.5, 2.8): 
            c = sg_*x; W.append(rect(c-.45, c+.45, 10.55, 12.0))
        o.poly(f, rect(a, b, y0, y1), Y, 0., holes=W, dens=.7)
        for q in W:
            rect_window(o, f, q[0][0], q[2][0], 10.55, 12., 0, .2, 2, 3)
            o.curve(f, q[:], archi(.14, .06), Y, closed=True, uv='box', dens=.6)
        for x in np.arange(11.2, 30.8, 2.8): banded(o, f, sg_*x-.3, sg_*x+.3, y0, y1, .06, dens=.6)
        corn_only(o, f, a, b, 12.35, 13.2, den=False); zinc_roof(o, f, a, b, 13.25, .5, 15.6, -5., .8)
        # end wall
        e = rot(f.frame(sg_*30.6, 0), sg_*pi/2)
        o.poly(e, rect(0., 6., y0, 13.2) if sg_ > 0 else rect(-6., 0., y0, 13.2), Y, 0., dens=.3)
        # chimneys
        for x in (17.5, 25.): o.box(f, sg_*x-.5, sg_*x+.5, 13., 16.1, -3.4, -2.6, Y, c=.02, dens=.4); o.box(f, sg_*x-.6, sg_*x+.6, 16.1, 16.3, -3.5, -2.5, SL, c=.03, dens=.4, bottom=True)

# ================================================================== FRANCSEK SIDE
FY = dict(spring=5.25, wall=7.35, top=8.2)
def fr_pier(o, path, s, col=True, hw=.55, dp=.95):
    """pier between two arcade bays: stone foot, engaged column, impost, bracket strip"""
    o.mould(path, [(s-hw, -dp), (s-hw, 0), (s+hw, 0), (s+hw, -dp)], [(.05, 0), (.05, .42)]+prof(.05, .42, ('ov', .0, .0), n=1)[:1]+[(.04, .46), (0, .5), (-.02, .5)], SG, caps=(False, False))
    y = FY['spring']
    imp = [(0, y-.27), (.02, y-.26), (.02, y-.21), (.035, y-.2)]+prof(.035, y-.2, ('ov', .055, .07), ('v', .02), ('h', .02), ('v', .07), ('l', -.02, .02))[1:]+[(-.0, y)]
    o.mould(path, [(s-hw, -dp), (s-hw, 0), (s+hw, 0), (s+hw, -dp)], imp, SL, caps=(False, False), dens=.8)
    o.mould(path, [(s-hw, -dp), (s-hw, 0), (s+hw, 0), (s+hw, -dp)], [(0, 3.22), (.03, 3.24), (.03, 3.34)]+prof(.03, 3.34, ('ov', .04, .05), ('v', .05))[1:]+[(.0, 3.5)], SL, caps=(False, False), dens=.8)
    if col:
        o.box(path, s-.36, s+.36, 0, .62, -.02, .42, SG, c=.02, back=False)
        column(o, path, s, .04, .62, y-.26, .215, a0=-pi/2, a1=pi/2, n=8, caph=.5, nc=20)
        o.box(path, s-.37, s+.37, y-.27, y+.02, -.02, .4, SL, c=.02, bottom=True, back=False)
        # strip above with a bracket and a roundel
        o.mould(path, [(s-.27, -.02), (s-.27, .09), (s+.27, .09), (s+.27, -.02)], [(0, y+.02), (0, FY['wall'])], Y, caps=(False, False))
        o.slab(path, rect(s-.17, s+.17, y+.25, y+1.15), .08, .115, Y, c=.015)
        o.relief(path, s-.2, y+1.3, .4, .5, h_acanth(11, 13, .12), SL, .09, dens=.7)

def fr_bay(o, path, a, b, wallmat=Y, top=None, lod=0):
    """two storey arcade bay in a deep arched recess: glazed doors, balcony with stone balusters, fanlight window"""
    c = (a+b)/2; hw = (b-a)/2-.55; y = FY['spring']; W = top or FY['wall']; dp = .95
    P = arch(c, hw, 0, y, n=16)
    o.poly(path, [(a, 0)]+P+[(b, 0), (b, W), (a, W)], wallmat, 0.)
    o.curve(path, P, [(0, -dp), (0, 0)], Y, uv='box', ang=30)
    o.curve(path, arch(c, hw, y, y, n=16), archi(.3, .11), SL, uv='par', ends=False, ang=30)
    keystone(o, path, c, y+hw-.03, y+hw+.52, .24, .42, .19)
    # back wall
    g = hw-.16; q = Off(path, -dp) if path.ds else path.frame(0, -dp)
    door = rect(c-g, c+g, .06, 2.9); win = arch(c, g, 3.72, y, n=16)
    back = [(c-hw, 0), (c+hw, 0), (c+hw, y)]+[p for p in arch(c, hw, y, y, n=16)][::-1][1:-1]+[(c-hw, y)]
    o.poly(q, back, Y, 0., holes=[door, win])
    o.curve(q, door, [(0, -.14), (0, 0)], SL, closed=True, uv='box', dens=.8)
    x = list(np.linspace(c-g+.05, c+g-.05, 5))
    glaze(o, q, door, -.14, x, [.86, 1.5, 2.14, 2.84], frame=.07)
    for i in range(4):          # solid lower door panels and stiles
        o.slab(q, rect(x[i]+.0, x[i+1]-.0, .1, .86), -.14, -.1, SL, c=.01, dens=.6); o.slab(q, rect(x[i]+.1, x[i+1]-.1, .22, .74), -.11, -.085, SL, c=.012, dens=.6)
        if i: bar(o, q, (x[i], .1), (x[i], 2.84), .085, -.14, -.085, SL)
    arch_window(o, q, c, g, 3.72, y, 0, .16, rev=SL, fan=8, ncol=4, nrow=2, n=16)
    # balcony slab with moulded nosing and balusters
    o.mould(path, [(c-hw, -.0), (c+hw, -.0)], [(-.95, 3.2), (-.1, 3.2), (-.1, 3.26)]+prof(-.1, 3.26, ('ov', .07, .07), ('v', .02), ('h', .03), ('v', .1), ('l', -.02, .02))[1:]+[(-.95, 3.49)], SL, caps=(False, False))
    balustrade(o, path, c-hw, c+hw, 3.462, -.16, .84, .3, w=.22, n=8, k=.95, lod=1)

def fr_entab(o, path, a, b, plan=None, y1=None, top=None, extra=0):
    y1 = y1 or FY['wall']; top = top or FY['top']; k = top-y1
    pl = plan or [(a, 0), (b, 0)]
    o.mould(path, pl, [(0, y1-.02), (.1, y1), (.1, y1+.1), (.12, y1+.11), (.12, y1+.17)]+prof(.12, y1+.17, ('cr', .05, .06), n=2)[1:]+[(.17, y1+.25), (.0, y1+.26)], SL, caps=(False, False))
    c = y1+.4*k+.0; h = top-c
    co = [(0, y1+.26), (0, c), (.03, c+.01)]+prof(.03, c+.01, ('ov', .06, .16*h))[1:]+[(.1, c+.19*h), (.1, c+.4*h), (.13, c+.41*h)]+prof(.13, c+.41*h, ('ov', .06, .1*h))[1:]
    co += [(.4, c+.53*h), (.4, c+.5*h), (.43, c+.5*h), (.43, c+.7*h), (.45, c+.71*h)]+prof(.45, c+.72*h, ('cy', .1, .2*h))[1:]+[(.56, c+.94*h), (.56, top), (-.35, top+.03)]
    o.mould(path, pl, co, Y, caps=(True, True))
    for (s0, d0), (s1, d1) in zip(pl, pl[1:]):
        if abs(d0-d1) < 1e-6 and s1-s0 > .6: dentils(o, path, s0+.03, s1-.03, c+.2*h, c+.39*h, d0+.09, d0+.19, .22, .12)

def fr_parapet(o, path, marks, y, h=1.05, d=-.02, start=0, vases=True, lod=1):
    """parapet: piers with small vases, alternating baluster and solid stone fields"""
    for i, s in enumerate(marks):
        pier(o, path, s, d, y, h+.06, .46, panel=False)
        if vases and i % 1 == 0: vase(o, path, s, d, y+h+.06, .62, 9, dens=.35)
    for i, (a, b) in enumerate(zip(marks, marks[1:])):
        a += .23; b -= .23
        if (i+start) % 2 == 0: balustrade(o, path, a, b, y, d, h, .33, w=.24, lod=2, k=1.12)
        else:
            c = (a+b)/2; w = .24/2
            for s0, s1, kind in ((a, c-1.0, 's'), (c-1.0, c+1.0, 'b'), (c+1.0, b, 's')):
                if kind == 'b': balustrade(o, path, s0, s1, y, d, h, .33, w=.24, lod=2, k=1.12)
                else:
                    o.box(path, s0, s1, y, y+h, d-w-.02, d+w+.02, SL, c=.02); 
                    if s1-s0 > .4: o.slab(path, rect(s0+.09, s1-.09, y+.22, y+h-.24), d+w+.01, d+w+.05, SL, c=.015)

def fr_tower(o, path, marks, y1=7.35, dp=.5, start=0):
    """projecting pavilion of three bays with a tall sculpted attic"""
    f = Off(path, dp); a, b = marks[0], marks[-1]
    for i, (s0, s1) in enumerate(zip(marks, marks[1:])): fr_bay(o, f, s0, s1)
    for s in marks[1:-1]: fr_pier(o, f, s)
    for s, k in ((a, -1), (b, 1)):
        e = s-.5*k   # corner pier in rusticated plaster
        s0, s1 = sorted((s+.12*k, s-.62*k))
        banded(o, f, s0, s1, .62, y1, .1, d0=-dp-.6 , pitch=.42)
        o.box(path, s0-.05, s1+.05, 0, .62, -.6, dp+.17, SG, c=.02, back=False)
    s0, s1 = a-.12, b+.12
    plan = [(s0, -.05), (s0, dp+.1), (s1, dp+.1), (s1, -.05)]
    fr_entab(o, path, 0, 0, plan, y1, 8.2)
    # attic
    y = 8.22; H = 2.35; q = Off(path, dp+.02)
    W = []
    n = 3; 
    for i in range(3):
        c = (marks[i]+marks[i+1])/2
        for u in (-1.05, 0, 1.05): W.append(rect(c+u-.27, c+u+.27, y+1.05, y+1.62))
    o.poly(q, rect(s0, s1, y, y+H-.5), Y, 0., holes=W)
    for w in W:
        o.curve(q, w, [(0, -.2), (0, 0)], SL, closed=True, uv='box', dens=.6); pane(o, q, w, -.195); o.curve(q, w, archi(.12, .05), SL, closed=True, uv='box', dens=.6)
        bar(o, q, ((w[0][0]+w[2][0])/2, w[0][1]), ((w[0][0]+w[2][0])/2, w[1][1]), .035, -.195, -.16, SL)
    for sd, fl in ((s0, False), (s1, True)): o.poly(path, [(-2., y), (dp+.02, y), (dp+.02, y+H-.5), (-2., y+H-.5)], Y, sd, plane='dy', flip=fl)
    o.mould(path, [(s0, -1.), (s0, dp+.02), (s1, dp+.02), (s1, -1.)], [(.05, y), (.05, y+.2), (.03, y+.24), (0, y+.26)], SL, caps=(False, False))
    for s in marks: 
        s = min(max(s, s0+.42), s1-.42); banded(o, q, s-.4, s+.4, y+.26, y+H-.5, .08, pitch=.4)
        o.relief(q, s-.3, y+1.05, .6, .72, h_acanth(14, 16, .14), SL, .08, dens=.7)
    for i in range(3):
        c = (marks[i]+marks[i+1])/2; o.relief(q, c-1.15, y+.3, 2.3, .72, h_garland(34, 12, .12), SL, 0., dens=.8)
    fr_entab(o, path, 0, 0, [(s0, -1.), (s0, dp+.04), (s1, dp+.04), (s1, -1.)], y+H-.62, y+H+.1)
    L = [s0+.35]+[min(max(m, s0+.35), s1-.35) for m in marks[1:-1]]+[s1-.35]
    t = y+H+.12; pl = [(s0+.1, -.8), (s0+.1, dp-.1), (s1-.1, dp-.1), (s1-.1, -.8)]
    o.mould(path, pl, [(.04, t), (.04, t+.1), (0, t+.13), (0, t+.42), (.05, t+.45), (.05, t+.55), (-.35, t+.58)], SL, caps=(False, False))
    for s in L: o.box(path, s-.28, s+.28, t, t+.7, dp-.55, dp+.0, SL, c=.02); 
    for s in (L[0], L[-1]): vase(o, path, s, dp-.27, t+.7, .95, 12)

def francsek():
    o = O['facade_francsek']; o.tag = 'arcade'
    for sg_ in (1, -1):
        M = sorted(sg_*x for x in (15., 18.75, 22.5, 26.25, 30.))
        for a, b in zip(M, M[1:]): fr_bay(o, FR, a, b)
        for s in M: 
            if abs(s) < 29.9: fr_pier(o, FR, s, col=abs(s) > 15.1)
        a, b = sorted((sg_*11.03, sg_*30.)); fr_entab(o, FR, a, b)
        fr_parapet(o, FR, sorted(sg_*x for x in (11.25, 15., 18.75, 22.5, 26.25))+[], 8.23, start=0)
        xs = sorted((sg_*26.25, sg_*30.)); fr_parapet_open(o, FR, xs, 8.23, skip=sg_*30.)
        flank(o, sg_)
    loggia(o)

def fr_parapet_open(o, path, xs, y, skip):
    """last field towards the ring; its far pier belongs to the ring"""
    a, b = xs; h = 1.05; balustrade(o, path, a+.23, b-.23, y, -.02, h, .33, w=.24, lod=2, k=1.12)

def flank(o, sg_):
    """single storey wing beside the loggia carrying a terrace"""
    o.tag = 'flank'
    a, b = sorted((sg_*11.03, sg_*15.)); D = 3.4; f = FR.frame(0, D); y1 = 3.95
    # upper wall of the ring behind the terrace
    c = (a+b)/2; hw = 1.0
    o.poly(FR, rect(a, b, 4.4, 7.35), Y, 0., holes=[arch(c, hw, 5.05, 5.75)])
    arch_window(o, FR, c, hw, 5.05, 5.75, 0, .22, fan=6, ncol=4, nrow=1); o.curve(FR, arch(c, hw, 5.05, 5.75), archi(.26, .1), SL, uv='par', ends=True)
    keystone(o, FR, c, 6.73, 7.25, .24, .4, .17); o.mould(FR, [(c-1.3, 0), (c+1.3, 0)], [(-.01, 4.88), (.05, 4.9), (.12, 4.97), (.12, 5.04), (-.01, 5.06)], SL)
    pil(o, FR, sg_*14.6, .8, 4.4, 7.35, .07)
    # front
    e = .55; xd = c+sg_*-.75; xw = c+sg_*1.05
    door = arch(xd, .62, .06, 2.45, n=12); win = arch(xw, .42, 1.55, 2.35, n=10)
    o.poly(f, [(a+e, .5), (b-e, .5), (b-e, y1), (a+e, y1)], Y, 0., holes=[[(max(x, a+e), max(y, .5)) for x, y in door], win]) if False else None
    big = [(a+e, .0), (xd-.62, .0)]+arch(xd, .62, .0, 2.45, n=12)+[(xd+.62, 0.), (b-e, 0.), (b-e, y1), (a+e, y1)]
    big = [p for i, p in enumerate(big) if i == 0 or np.hypot(p[0]-big[i-1][0], p[1]-big[i-1][1]) > 1e-6]
    o.poly(f, big, Y, 0., holes=[win])
    o.curve(f, door, [(0, -.2), (0, 0)], Y, closed=True, uv='box'); glaze(o, f, door, -.2, list(np.linspace(xd-.56, xd+.56, 3)), [.9, 1.45, 1.95, 2.45], top=(xd, 2.45, .59), fan=4)
    for u in (-.29, .29): o.slab(f, rect(xd+u-.27, xd+u+.27, .1, .9), -.2, -.15, SL, c=.012, dens=.6)
    arch_window(o, f, xw, .42, 1.55, 2.35, 0, .2, fan=4, ncol=2, nrow=2, n=10)
    o.curve(f, arch(xw, .42, 1.55, 2.35, n=10), archi(.2, .08), SL, uv='par', ends=True); o.curve(f, arch(xd, .62, .5, 2.45, n=12), archi(.22, .09), SL, uv='par', ends=True)
    keystone(o, f, xd, 3.05, 3.5, .2, .34, .15); o.mould(f, [(xw-.7, 0), (xw+.7, 0)], [(-.01, 1.38), (.05, 1.4), (.1, 1.47), (.1, 1.54), (-.01, 1.56)], SL)
    lo = [(a, .0), (xd-.85, .0)], [(xd+.85, 0.), (b, 0.)]
    for (p, q) in lo: 
        if q[0]-p[0] > .1: o.mould(f, [p, q], [(0, 0), (.12, 0), (.12, .3), (.1, .34), (.05, .36), (.05, .52), (0, .56)], SG)
    banded(o, f, a, a+e, .5, y1, .06, d0=-.02); banded(o, f, b-e, b, .5, y1, .06, d0=-.02)
    s = sg_*15.; sd = rot(FR.frame(s, 0), sg_*pi/2)
    x = (0., D) if sg_ < 0 else (-D, 0.)
    banded(o, sd, x[0], x[1], .5, y1, 0., d0=-.02); o.mould(sd, [(x[0]-.1, 0), (x[1]+.1, 0)], [(0, 0), (.12, 0), (.12, .3), (.1, .34), (.05, .36), (.05, .52), (0, .56)], SG, caps=(True, True))
    q = sg_*11.03; o.poly(FR, [(0., 0.), (D, 0.), (D, 4.46), (0., 4.46)], Y, q, plane='dy', flip=sg_ < 0)
    sd3 = rot(FR.frame(q, 0), -sg_*pi/2); x = (-D, 0.) if sg_ < 0 else (0., D); o.mould(sd3, [(x[0], 0), (x[1], 0)], [(0, 0), (.12, 0), (.12, .3), (.1, .34), (.05, .36), (.05, .52), (0, .56)], SG)
    pl = [(s, 0), (s, D), (sg_*11.0, D)] if sg_ < 0 else [(sg_*11.0, D), (s, D), (s, 0)]
    co = [(0, y1-.02), (.09, y1), (.09, y1+.1)]+prof(.09, y1+.1, ('ov', .08, .08), ('v', .02), ('h', .1), ('v', .11), ('cy', .06, .08))[1:]+[(.35, y1+.41), (.35, y1+.46), (-.4, y1+.5)]
    o.mould(FR, pl, co, SL, caps=(False, False))
    t = y1+.5; o.poly(FR, [(a, 0), (b, 0), (b, D), (a, D)], SL, t, plane='sd', dens=.6)
    pp = sg_*14.72; pier(o, FR, pp, D-.24, t, 1.12, .44); ball(o, FR, pp, D-.24, t+1.12, .18)
    s0, s1 = sorted((sg_*11.03, pp-sg_*.22)); balustrade(o, FR, s0, s1, t, D-.24, 1.0, .27, lod=1)
    sd2 = rot(FR.frame(pp, 0), sg_*pi/2); x = (0., D-.46) if sg_ < 0 else (-(D-.46), 0.); balustrade(o, sd2, x[0], x[1], t, 0., 1.0, .27, lod=1)

def arcade_wall(o, f, sup, gap, y, top, th=.21, half=None, mat=Y, extra=(0., 0.)):
    """thin wall carried by arches; sup = support centres, gap = half width of a support block"""
    a, b = sup[0]-gap-extra[0], sup[-1]+gap+extra[1]; pts = [(a, y)]; arcs = []
    for s0, s1 in zip(sup, sup[1:]):
        c = (s0+s1)/2; r = (s1-s0)/2-gap; A = arch(c, r, y, y, n=16); pts += A; arcs.append((c, r, A))
    pts += [(b, y), (b, top), (a, top)]
    o.poly(f, pts, mat, th); g = rot(f, pi); o.poly(g, [(-s, v) for s, v in pts][::-1], mat, th)
    for c, r, A in arcs:
        o.curve(f, A, [(0, -th), (0, th)], mat, uv='box', ang=30)
        o.curve(f, A, archi(.24, .09, th), SL, uv='par', ang=30); o.curve(g, [(-s, v) for s, v in A][::-1], archi(.24, .09, th), SL, uv='par', ang=30, dens=.7)
        keystone(o, f, c, y+r-.02, min(y+r+.42, top), .2, .34, th+.13)
    for v, fl_ in ((a, False), (b, True)): o.poly(f, [(-th, y), (th, y), (th, top), (-th, top)], mat, v, plane='dy', flip=fl_, dens=.5)
    for i, s in enumerate(sup):   # undersides over the supports
        o.poly(f, [(s-gap, -th), (s+gap, -th), (s+gap, th), (s-gap, th)], mat, y, plane='sd', flip=True, dens=.6)
        if 0 < i < len(sup)-1: o.disc(f, s, y+.95, [(.24, th-.01), (.24, th+.05), (.19, th+.06), (.17, th+.03), (.1, th+.04), (.05, th+.08), (0, th+.09)], SL, n=14, dens=.6)

def coffers(o, f, s0, s1, d0, d1, y, ns, nd, mat=Y, dep=.13):
    ps = (s1-s0)/ns; pd = (d1-d0)/nd; H = []; m = .16
    for i in range(ns):
        for j in range(nd):
            a, b, c, e = s0+i*ps+m, s0+(i+1)*ps-m, d0+j*pd+m, d0+(j+1)*pd-m; H.append([(a, c), (b, c), (b, e), (a, e)])
            # sweep in plan, going up: profile offset inwards
            pr = [(0, y), (-.02, y+.04), (-.05, y+.05), (-.05, y+dep*.7), (-.12, y+dep*.75), (-.12, y+dep*1.5)]
            # inward facing: travel anticlockwise seen from below
            pl = [(a, c), (b, c), (b, e), (a, e)]
            o.mould(f, pl, [(-u, v) for u, v in pr], mat, closed=True, dens=.6)
            t = y+dep*1.5; q = .12; o.poly(f, [(a+q, c+q), (b-q, c+q), (b-q, e-q), (a+q, e-q)], mat, t, plane='sd', flip=True, dens=.6)
            r = min(.24, (b-a)*.22); o.lathe(f, (a+b)/2, (c+e)/2, [(0, t-.1), (r*.3, t-.09), (r*.45, t-.05), (r*.6, t-.07), (r*.9, t-.05), (r, t-.0)], SL, n=8, dens=.4)
    o.poly(f, [(s0, d0), (s1, d0), (s1, d1), (s0, d1)], mat, y, plane='sd', flip=True, holes=H, dens=.9)

def loggia(o):
    o.tag = 'loggia'
    L = FR; dF = 7.2; sup = [-10.15, -6.1, -2.05, 2.05, 6.1, 10.15]; dsup = [.25, 3.72, 7.2]; e = 10.98
    # ----- ground storey: single stout columns carrying beams
    yb = 3.35; r = .26
    def gcol(s, d): 
        o.mould(L, [(s-.45, d+.45), (s+.45, d+.45), (s+.45, d-.45), (s-.45, d-.45)], [(.03, 0), (.03, .3), (0, .33), (0, .62), (.02, .64), (.02, .7), (-.02, .72)], SG, closed=True, top=.72)
        column(o, L, s, d, .72, yb, r, n=18, caph=.56, tap=.92, nc=20); COL['circles'].append([round(-s, 3), round(29.5-d, 3), .56])
    for s in sup: gcol(s, dF)
    for s in (sup[0], sup[-1]): gcol(s, dsup[1])
    for s in sup[1:-1]: gcol(s, dsup[1])
    bw = .3   # beams, front and along the depth
    def beam(f, a, b, w=bw, y0=yb, y1=4.05):
        pr = [(-.0, y0), (.0, y0+.16), (.025, y0+.17), (.025, y0+.36), (.05, y0+.38), (.05, y0+.44), (.0, y0+.46), (.0, y1)]
        for pl in ([(a, w), (b, w)], [(b, -w), (a, -w)]): o.mould(f, pl, pr, Y, caps=(True, True))
        o.poly(f, [(a, -w), (b, -w), (b, w), (a, w)], Y, y0, plane='sd', flip=True)
        for v, fl_ in ((a, False), (b, True)): o.poly(f, [(-w, y0), (w, y0), (w, y1), (-w, y1)], Y, v, plane='dy', flip=fl_, dens=.5)
    beam(L.frame(0, dF), -e+.4, e-.4); beam(L.frame(0, dsup[1]), -e+.4, e-.4)
    for s in sup:
        f = rot(L.frame(s, 0), pi/2); 
        for d0, d1 in ((.0, dsup[1]-bw), (dsup[1]+bw, dF-bw)): beam(f, -d1, -d0, .26)
    for i in range(5):
        for d0, d1 in ((.0, dsup[1]-bw), (dsup[1]+bw, dF-bw)): coffers(o, L, sup[i]+.26, sup[i+1]-.26, d0, d1, 3.98, 2, 2)
    # floor slab edge
    P = [(-e, 0), (-e, 7.72), (e, 7.72), (e, 0)]
    co = [(-.45, 4.0), (-.22, 4.0), (-.22, 4.06)]+prof(-.22, 4.06, ('ov', .08, .07), ('v', .02), ('h', .11), ('v', .12), ('cy', .06, .08))[1:]+[(.05, 4.36), (.05, 4.42), (-.5, 4.46)]
    o.mould(L, P, co, SL, caps=(False, False)); fl = 4.46
    o.poly(L, [(-e+.5, 0), (e-.5, 0), (e-.5, 7.22), (-e+.5, 7.22)], SL, fl, plane='sd', dens=.6)
    # ----- upper storey: pairs of slender columns on low plinths, arches
    ys = 7.38; rc = .165; q = .37; gap = q+.24
    def up(s, d): column(o, L, s, d, fl+.42, ys-.12, rc, n=12, caph=.46, nc=16)
    def plinth(s, d, a, b): 
        o.mould(L, [(s-a, d+b), (s+a, d+b), (s+a, d-b), (s-a, d-b)], [(.03, fl-.045), (.03, fl+.1), (0, fl+.13), (0, fl+.34), (.03, fl+.36), (.03, fl+.41), (.0, fl+.42)], SL, closed=True, top=fl+.42)
        o.mould(L, [(s-a+.02, d+b-.02), (s+a-.02, d+b-.02), (s+a-.02, d-b+.02), (s-a+.02, d-b+.02)], [(0, ys-.12), (0, ys-.06), (.03, ys-.04), (.03, ys)], SL, closed=True, top=ys, bottom=ys-.12)
    for i, s in enumerate(sup):
        plinth(s, dF, gap, .25); up(s-q, dF); up(s+q, dF)
    for s in (sup[0], sup[-1]):
        k = -1 if s < 0 else 1
        plinth(s+k*q, dF-.62, .25, .37); up(s+k*q, dF-.76)
        plinth(s+k*q, dsup[1], .25, gap); up(s+k*q, dsup[1]-q); up(s+k*q, dsup[1]+q)
        plinth(s+k*q, .3, .25, .3); up(s+k*q, .36)
    top = 9.3; f = L.frame(0, dF); arcade_wall(o, f, sup, gap, ys, top, extra=(.0, .0))
    for k in (-1, 1):
        sd = rot(L.frame(k*(sup[-1]+q), 0), k*pi/2)       # +s of the side frame runs to -d on the right side
        D = [.18, dsup[1], dF-.21-.12]; S = sorted(-k*d for d in D); arcade_wall(o, sd, S, gap if False else .58, ys, top)
        # balustrade between the side columns
        for a, b in ((.5, dsup[1]-gap+.1), (dsup[1]+gap-.1, dF-.9)):
            u = sorted((-k*a, -k*b)); balustrade(o, sd, u[0], u[1], fl-.035, 0., .955, .27, lod=1)
    for i in range(5): balustrade(o, L, sup[i]+gap-.1, sup[i+1]-gap+.1, fl-.035, dF, .955, .27, lod=1)
    coffers(o, L, -10.3, 10.3, .0, dF-.21, 9.22, 10, 4, dep=.12)
    # ----- back walls
    o.tag = 'loggia back'
    for i in range(5):
        a, b = sup[i], sup[i+1]; c = (a+b)/2; hw = 1.25
        # ground: wide arched doorway in wood with a fanlight
        dr = arch(c, hw, 0., 1.95, n=16); 
        o.poly(L, [(a, 0)]+dr+[(b, 0), (b, 4.0), (a, 4.0)], Y, 0.); o.curve(L, dr, [(0, -.35), (0, 0)], Y, uv='box', ang=30)
        o.curve(L, dr, archi(.24, .09), SL, uv='par', ends=True); keystone(o, L, c, 3.18, 3.62, .2, .34, .15)
        gd = arch(c, hw, .02, 1.95, n=16)
        if i % 2 == 0:
            glaze(o, L, gd, -.35, list(np.linspace(c-hw+.06, c+hw-.06, 5)), [.8, 1.4, 1.95], top=(c, 1.95, hw-.03), fan=8, frame=.08)
            o.slab(L, rect(c-hw+.05, c+hw-.05, .03, .8), -.35, -.3, WD, c=.01)
        else:
            glaze(o, L, gd, -.35, [c-hw+.06, c+hw-.06], [1.93, 1.95], top=(c, 1.95, hw-.03), fan=8, frame=.08, mat=WD); o.slab(L, rect(c-hw+.05, c+hw-.05, .03, 1.95), -.36, -.31, WD, c=.01)
            for u in (-.62, .62):
                for v0, v1 in ((.18, .85), (.98, 1.8)): o.slab(L, rect(c+u-.48, c+u+.48, v0, v1), -.32, -.28, WD, c=.03)
            for u in (-.06, .06): o.disc(L, c+u, 1.02, [(.035, -.31), (.035, -.25), (0, -.235)], 'brass', n=8, cell=(3, 3))
        # upper: vaulted niche with a tall arched window at the back
        nh = 1.5; nd_ = 1.1; na = arch(c, nh, fl, ys, n=16)
        o.poly(L, [(a, fl)]+na+[(b, fl), (b, 9.3), (a, 9.3)], Y, 0.); o.curve(L, na, [(0, -nd_), (0, 0)], Y, uv='box', ang=30)
        for dd in (-.95, -.6, -.25):   # transverse ribs of the vault
            o.curve(L, na, [(.0, dd-.09), (-.05, dd-.07), (-.05, dd+.07), (0, dd+.09)], SL, uv='par', ang=30, dens=.6)
        w = arch(c, 1.05, fl+.35, ys-.1, n=14); bk = L.frame(0, -nd_); o.poly(bk, [(c-nh, fl)]+[(c+nh, fl)]+arch(c, nh, ys, ys, n=16)[::-1], Y, 0., holes=[w])
        arch_window(o, bk, c, 1.05, fl+.35, ys-.1, 0, .2, fan=7, ncol=4, nrow=3); o.curve(bk, w, archi(.2, .07), SL, uv='par', ends=True, dens=.7)
        o.poly(L, [(c-nh, -nd_), (c+nh, -nd_), (c+nh, 0), (c-nh, 0)], SL, fl, plane='sd', dens=.5)
        o.curve(L, na, archi(.26, .1), SL, uv='par', ends=False); keystone(o, L, c, ys+nh-.03, 9.2, .22, .36, .16)
    for k in (-1, 1): u = sorted((k*10.15, k*11.06)); o.poly(L, rect(u[0], u[1], 0, 9.3), Y, 0.)
    for s in sup:
        s = min(max(s, -10.4), 10.4)
        banded(o, L, s-.3, s+.3, .5, yb-.0, .1); o.box(L, s-.34, s+.34, 0, .5, -.02, .16, SG, c=.02, back=False)
        o.mould(L, [(s-.28, -.02), (s-.28, .1), (s+.28, .1), (s+.28, -.02)], [(.04, fl), (.04, fl+.3), (0, fl+.36), (0, ys-.35), (.03, ys-.33), (.03, ys-.25), (0, ys-.24), (0, ys-.14), (.05, ys-.08), (.05, ys), (0, ys+.01), (0, 9.2)], Y, caps=(False, False))
        o.relief(L, s-.26, ys-.6, .52, .5, h_acanth(12, 12, .1), SL, .1, dens=.6)
    # ----- cornice with a wide coffered eave
    o.tag = 'loggia top'
    w = sup[-1]+q+.21; g = dF+.21; P = [(-w, -.4), (-w, g), (w, g), (w, -.4)]
    co = [(0, 9.02), (.02, 9.03), (.02, 9.12), (.04, 9.13), (.04, 9.22)]+prof(.04, 9.22, ('ov', .1, .1), ('v', .03))[1:]+[(.16, 9.36), (.16, 9.5)]+[(.68, 9.5), (.68, 9.46), (.71, 9.46), (.71, 9.68), (.73, 9.69)]+prof(.73, 9.7, ('cy', .15, .17))[1:]+[(.9, 9.88), (.9, 9.93), (.2, 10.12), (-.6, 10.12)]
    o.mould(L, P, co, Y, caps=(False, False))
    def mut(f, a, b, d):
        n = int(round((b-a)/.62)); 
        for i in range(n+1): x = a+(b-a)*i/n; o.box(f, x-.09, x+.09, 9.37, 9.5, d+.14, d+.6, SL, c=.012, back=False, bottom=True, top=False, dens=.5)
    mut(L, -w+.1, w-.1, g)
    for k in (-1, 1): sd = rot(L.frame(k*w, 0), k*pi/2); u = sorted((-k*.3, -k*(g-.1))); mut(sd, u[0], u[1], 0)
    o.poly(L, [(-w, -.4), (w, -.4), (w, g), (-w, g)], ZN, 10.13, plane='sd', dens=.4)
    o.mould(L, P, [(.66, 9.88), (.66, 10.12), (.64, 10.14), (-.8, 10.15)], SL, caps=(False, False))
    # terrace balustrade: top edge at 10.92 so that the flood lights at 11.6 m look over it
    t = 10.13; h = .79; db = dF+.45; sb = w+.4; M = [-sb, -6.1, -2.05, 2.05, 6.1, sb]
    for i, s in enumerate(M):
        pier(o, L, s, db, t, h+.02, .46)
        if 0 < i < 5: vase(o, L, s, db, t+h+.02, .62, 12)
    for a, b in zip(M, M[1:]): balustrade(o, L, a+.23, b-.23, t, db, h, .27, lod=1)
    for k in (-1, 1):
        sd = rot(L.frame(k*sb, 0), k*pi/2)
        for a, b in ((-.2, 3.4), (3.86, db-.23)): u = sorted((-k*a, -k*b)); balustrade(o, sd, u[0], u[1], t, 0., h, .27, lod=1)
        pier(o, L, k*sb, 3.63, t, h+.02, .46); vase(o, L, k*sb, 3.63, t+h+.02, .62, 12)
    # flood lights on the roof
    o.tag = 'floods'
    for sp in LAY['spots']:
        if sp['id'][:4] == 'roof': flood(o, sp['pos'], sp['tgt'], t)

def flood(o, pos, tgt, ground=None, aim=None):
    p = np.array(pos, float); a = np.array(tgt)-p if aim is None else np.array(aim, float); a = a/np.linalg.norm(a); f = Tilt(p-a*.05, a)
    w, h = .27, .21
    o.mould(f, [(-w, 0)]*0+[(-w, -.0), (w, -.0), (w, -.26), (-w, -.26)], [(-.05, -h), (0, -h+.03), (0, h-.03), (-.05, h)], FB, closed=True, top=h, bottom=-h)
    o.curve(f, rect(-w, w, -h, h), [(-.035, .0), (-.03, .035), (0, .03), (.012, .0), (0, -.03)], FB, closed=True, uv='box')
    o.poly(f, rect(-w+.03, w-.03, -h+.03, h-.03), FL, .004)
    for k in range(7): o.box(f, -w+.03+k*.08, -w+.045+k*.08, -h+.03, h-.03, -.31, -.25, FB, c=0, cell=(4, 4))
    # yoke and post
    g = Line(p[0]-a[0]*.18, p[2]-a[2]*.18, a[0], a[2]); y = p[1]-a[1]*.18
    for s in (-w-.03, w+.03): o.box(g, s-.012, s+.012, y-.36, y+.05, -.03, .03, FB, c=0, bottom=True, cell=(4, 6))
    o.box(g, -w-.04, w+.04, y-.375, y-.35, -.03, .03, FB, c=0, bottom=True, cell=(8, 4))
    if ground is not None: o.lathe(g, 0, 0, [(.16, ground), (.16, ground+.02), (.035, ground+.04), (.035, y-.36)], FB, n=10, cell=(6, 8))

def rod(o, a, b, r, mat=FB, cell=(4, 12)):
    a = np.array(a, float); b = np.array(b, float); L = np.linalg.norm(b-a); o.box(Tilt(a, b-a), -r, r, -r, r, 0., L, mat, c=0, bottom=True, cell=cell)

def wing_floods(o, path, k):
    """twin flood lights on steel arms that reach out from a stone block on the parapet of the quarter wing"""
    sp = [x for x in LAY['spots'] if x['id'] == ('wing_r' if k > 0 else 'wing_l')][0]; p = np.array(sp['pos'], float)
    a = np.array(sp['tgt'])-p; a /= np.linalg.norm(a); e = np.cross([0, 1, 0], a); e /= np.linalg.norm(e)
    t = R*math.atan2(abs(p[0])-30, .5-p[2]); t = t if k > 0 else LH-t; g = path.frame(t)
    # low parapet with three piers on the cornice
    o.box(g, -1.5, 1.5, 8.6, 9.25, -.2, .12, SL, c=.02); o.box(g, -1.56, 1.56, 9.25, 9.36, -.26, .18, SL, c=.03, bottom=True)
    for s in (-1.35, 0, 1.35): o.box(g, s-.26, s+.26, 8.6, 9.5, -.3, .22, SL, c=.02); o.box(g, s-.31, s+.31, 9.5, 9.6, -.35, .27, SL, c=.03, bottom=True)
    for s in (-1.35, 1.35): ball(o, g, s, -.04, 9.6, .16)
    for s in (-.31, .31): flood(o, p+e*s, None, None, aim=a)
    f = p-a*.23-np.array([0, .37, 0])                       # cross bar under both boxes
    rod(o, f-e*.62, f+e*.62, .028)
    for s in (-.2, .2):
        q = g.map(np.array([[s, 9.45, .2]]))[0]; q2 = g.map(np.array([[s, 9.0, .2]]))[0]; m = f+e*s*(1 if np.dot(e, g.map(np.array([[1., 0, 0]]))[0]-g.map(np.array([[0., 0, 0]]))[0]) > 0 else -1)
        rod(o, q, m, .025); rod(o, q2, q+(m-q)*.62, .018)
        o.box(g, s-.06, s+.06, 8.95, 9.5, .2, .235, FB, c=0, bottom=True, cell=(4, 6))

# ================================================================== RING ENDS
def ends():
    o = O['facade_ends']
    for path, k in ((ER, 1), (EL, -1)):
        T = (lambda t: t) if k > 0 else (lambda t: LH-t)
        o.tag = 'cz quarter'
        m1 = sorted(T(.55+4.35*i) for i in range(4)); cz_run(o, path, m1, kinds=['arch']*3)
        a, b = sorted((T(14.15), T(20.05))); cz_pavilion(o, path, a, b, .4)
        st = 3.79; kd = ['hood', 'hood', 'therm', 'hood', 'hood']; m2 = sorted(T(20.6+st*i) for i in range(6)); cz_run(o, path, m2, kinds=kd)
        for t in (13.4, 21.4, 32.4): downpipe(o, path, T(t), .19, .2, 8.5)
        a, b = sorted((T(-.5), T(40.6))); zinc_roof(o, path, a, b, 8.66, .5, 10.4, -6., .7)
        o.tag = 'fr quarter'
        t0 = LH/2+5.3; w = (LH-t0)/10; m = [T(t0+w*i) for i in range(11)]
        i0, i1 = 4, 7
        for i in range(10):
            if i0 <= i < i1: continue
            a, b = sorted((m[i], m[i+1])); fr_bay(o, path, a, b)
        for i in range(1, 11):
            if not i0 <= i <= i1: fr_pier(o, path, m[i])
        for q0, q1 in ((0, i0), (i1, 10)):
            a, b = sorted((m[q0], m[q1])); fr_entab(o, path, a, b)
            fr_parapet(o, path, sorted(m[q0:q1+1])[(1 if (k < 0) == (q1 == 10) and q1 == 10 else 0):] if False else sorted(m[q0:q1+1]), 8.23, start=1)
        o.tag = 'fr tower'; fr_tower(o, path, sorted(m[i0:i1+1]))
        o.tag = 'portal'; portal(o, path.frame(LH/2)); o.tag = 'floods'; wing_floods(o, path, k)

def portal(o, P):
    D = 1.3; f = P.frame(0, D); hw = 1.85; ys = 4.05; E = 5.35; cx = (2.8, 3.8)
    # walls either side of the arch
    A = arch(0, hw, 0, ys, n=22)
    o.poly(f, [(-E, 0), (-hw, 0)]+A[1:-1]+[(hw, 0), (E, 0), (E, 6.75), (-E, 6.75)], Y, 0.)
    for s, fl in ((-E, False), (E, True)): o.poly(P, [(.2, 0), (D, 0), (D, 6.75), (.2, 6.75)], Y, s, plane='dy', flip=fl)
    # deep barrel vaulted passage
    o.curve(f, A, [(0, -3.4), (0, 0)], Y, uv='box', ang=30)
    for d in (-3.2, -2.35, -1.5, -.65): o.curve(f, A, [(0, d-.17), (-.07, d-.14), (-.07, d+.14), (0, d+.17)], SL, uv='par', ang=30)
    for i in range(3):
        for j in range(5):
            a = pi*(j+.5)/5; d = -2.78+.85*i; r = hw-.012
            o.disc(Tilt(P.map(np.array([[r*math.cos(a), ys+r*math.sin(a), D+d]]))[0], (P.map(np.array([[0, ys, D+d]]))[0]-P.map(np.array([[math.cos(a), ys+math.sin(a), D+d]]))[0])+np.array([1e-4, 0, 2e-4])), 0, 0, [(.24, .0), (.24, .04), (.19, .05), (.16, .02), (.08, .04), (0, .07)], SL, n=12, dens=.5)
    gt = arch(0, hw, .02, ys, n=22); b = f.frame(0, -3.4)
    glaze(o, b, gt, 0, [-hw+.05, hw-.05], [3.3, 3.35, ys-.0], top=(0, ys, hw-.03), fan=10, frame=.1, mat=WD)
    o.slab(b, rect(-hw+.02, hw-.02, .02, 3.3), -.02, .06, WD, c=.01); o.mould(b, [(-hw, .06), (hw, .06)], [(0, 3.2), (.06, 3.24), (.09, 3.32), (.09, 3.4), (0, 3.44)], WD, caps=(False, False))
    for sd in (-1, 1):
        for y0, y1 in ((.25, .95), (1.1, 2.1), (2.25, 3.05)): 
            for u in (.5, 1.32): o.slab(b, rect(sd*u-.34, sd*u+.34, y0, y1), .05, .1, WD, c=.03)
    # arch trim
    o.curve(f, arch(0, hw, ys, ys, n=22), archi(.44, .16), SL, uv='par', ang=30); keystone(o, f, 0, ys+hw-.05, 6.75, .42, .74, .34); o.relief(f, -.34, ys+hw+.02, .68, .82, h_acanth(18, 20, .22), SL, .3, dens=.9)
    for sd in (-1, 1):
        a, c = sorted((sd*hw, sd*2.32))
        o.mould(f, [(a, 0), (c, 0)] if sd > 0 else [(a, 0), (c, 0)], [(0, ys-.3), (.04, ys-.28), (.04, ys-.16)]+prof(.04, ys-.16, ('ov', .06, .07), ('v', .07))[1:]+[(0, ys)], SL)
        o.mould(f, [(a, 0), (c, 0)], [(0, 0), (.06, 0), (.06, .5), (.03, .55), (0, .56)], SG)
        # spandrels
        o.relief(f, sd*1.62-.55, 5.35, 1.1, 1.15, h_cartouche(20, 22, .1), SL, 0, dens=.7)
        # pedestal and pair of columns
        s0, s1 = sorted((sd*2.25, sd*4.35)); x = [(s0, -.02), (s0, .78), (s1, .78), (s1, -.02)]
        o.mould(f, x, [(.08, 0), (.08, .2), (.04, .26), (0, .3), (0, 1.08), (.04, 1.12)]+prof(.04, 1.12, ('ov', .05, .05), ('v', .02), ('h', .02), ('v', .08))[1:]+[(-.02, 1.36)], SL, caps=(False, False)); o.poly(f, [(s0+.02, 0), (s1-.02, 0), (s1-.02, .76), (s0+.02, .76)], SL, 1.36, plane='sd')
        for u in cx: o.slab(f, rect(sd*u-.32, sd*u+.32, .42, .98), .77, .81, SL, c=.02)
        for u in cx: column(o, f, sd*u, .36, 1.36, 6.75, .27, n=22, caph=.72, nc=32)
        # wall behind the columns: niche panel and medallion
        c = sd*3.3; recess_panel = rect(c-.32, c+.32, 1.9, 5.2)
        o.slab(f, rect(c-.3, c+.3, 1.7, 4.6), -.01, .05, Y, c=.03); o.relief(f, c-.3, 4.75, .6, 1.2, h_lyre(14, 22, .1), SL, 0, dens=.7)
        s0, s1 = sorted((sd*4.42, sd*E)); banded(o, f, s0, s1, 1.2, 6.75, .1); base_run(o, f, s0, s1, [], 1.2, .16)
        q0, q1 = sorted((sd*2.3, sd*4.4))
    pl = [(-E-.1, -1.1), (-E-.1, .1), (-4.35, .1), (-4.35, .78), (-2.25, .78), (-2.25, .1), (2.25, .1), (2.25, .78), (4.35, .78), (4.35, .1), (E+.1, .1), (E+.1, -1.1)]
    entab_cz(o, f, pl, 6.75, 8.35)
    o.poly(f, [(-E-.1, -1.1), (-E+.01, -1.1), (-E+.01, -.01), (E-.01, -.01), (E-.01, -1.1), (E+.1, -1.1), (E+.1, .1), (-E-.1, .1)], Y, 6.752, plane='sd', flip=True, dens=.6)
    for sd in (-1, 1): 
        s0, s1 = sorted((sd*2.25, sd*4.35)); o.poly(f, [(s0, .0), (s1, .0), (s1, .78), (s0, .78)], Y, 6.75, plane='sd', flip=True)
        o.relief(f, sd*3.3-.8, 7.2, 1.6, .5, h_garland(30, 11, .08), SL, .78, dens=.7)
    o.relief(f, -1.7, 7.2, 1.1, .5, h_garland(24, 11, .07), SL, .1, dens=.7); o.relief(f, .6, 7.2, 1.1, .5, h_garland(24, 11, .07), SL, .1, dens=.7)
    # attic
    t = 8.38; H = 2.15; q = [(-4.45, -1.6), (-4.45, .2), (4.45, .2), (4.45, -1.6)]
    pr = [(.08, t), (.08, t+.24), (.04, t+.3), (0, t+.33), (0, t+H-.4), (.03, t+H-.38)]+prof(.03, t+H-.36, ('ov', .08, .08), ('v', .03), ('h', .09), ('v', .1), ('l', -.04, .04))[1:]+[(-.5, t+H)]
    o.mould(f, q, pr, SL, caps=(False, False))
    for sd in (-1, 1):
        c = sd*3.0; o.slab(f, rect(c-1.0, c+1.0, t+.5, t+H-.55), .19, .24, SL, c=.03); o.relief(f, c-.95, t+.55, 1.9, 1.05, h_garland(36, 16, .17), SL, .24, dens=.9)
        o.box(f, sd*4.1-.36, sd*4.1+.36, t+.05, t+H+.2, -.6, .32, SL, c=.02); vase(o, f, sd*4.1, -.14, t+H+.2, 1.35, 16)
        o.relief(f, sd*4.1-.32, t+.55, .64, 1.2, h_acanth(14, 18, .14), SL, .32, dens=.7)
        # great volute leaning on the centre piece
        N = 14; xs = np.linspace(0, 1, N); yy = t+H+.05+1.15*(1-xs)**2.2+.12
        poly = [(sd*(1.55+1.75*x), y) for x, y in zip(xs, yy)]+[(sd*3.3, t+H), (sd*1.55, t+H)]
        o.slab(f, poly, -.35, .1, SL, c=.03)
        o.disc(f, sd*3.05, t+H+.3, [(.34, -.36), (.34, .16), (.28, .2), (.23, .13), (.16, .14), (.1, .22), (0, .24)], SL, n=18, dens=.7); o.disc(f, sd*1.75, t+H+1.1, [(.26, -.36), (.26, .15), (.2, .19), (.15, .13), (.08, .16), (0, .22)], SL, n=16, dens=.7)
    # centre piece with the clock medallion
    c0 = [(-1.5, t-.02), (-1.5, t+H+1.05)]+[(1.5*math.sin(a), t+H+1.05-1.72+math.sqrt(2.28**2-(1.5*math.sin(a))**2)) for a in np.linspace(-pi/2*.98, pi/2*.98, 15)]+[(1.5, t+H+1.05), (1.5, t-.02)]
    o.slab(f, c0, -.7, .42, SL, c=.03)
    o.curve(f, c0[1:-1], [(-.18, .4), (-.18, .46), (-.08, .5), (-.05, .58), (.04, .64), (.12, .64), (.14, .56), (.14, -.75)], SL, uv='par', ends=True, ang=40)
    y = t+1.62
    o.disc(f, 0, y, [(1.12, .4), (1.12, .5), (1.05, .56), (.97, .58), (.9, .52), (.87, .5), (.85, .53), (.8, .53), (.78, .47), (.1, .47), (.08, .5), (0, .51)], SL, n=40)
    for k in range(12):
        a = pi*k/6; ca, sa = math.cos(a), math.sin(a); u = .69; w, h = (.035, .085) if k % 3 else (.05, .11)
        o.slab(f, [(u*ca-sa*x+ca*z, y+u*sa+ca*x+sa*z) for x, z in ((-w, -h), (w, -h), (w, h), (-w, h))], .465, .495, CU, c=.004, dens=.5)
    for a, l, w in ((math.radians(52), .56, .03), (math.radians(-38), .4, .04)):
        ca, sa = math.cos(a), math.sin(a); o.slab(f, [(ca*z-sa*x, y+sa*z+ca*x) for x, z in ((-w, -.12), (w, -.12), (w*.4, l), (-w*.4, l))], .49, .515, CU, c=.003, dens=.5)
    o.relief(f, -.62, t+H+.72, 1.24, .82, h_shell(24, 16, .2), SL, .42, dens=.9)
    for sd in (-1, 1): o.relief(f, sd*1.2-.24, t+.35, .48, 1.0, h_acanth(12, 16, .1), SL, .42, dens=.7)
    y = t+H+1.55; o.box(f, -.5, .5, y, y+.45, -.45, .4, SL, c=.03); o.box(f, -.4, .4, y+.45, y+.6, -.36, .32, SL, c=.03); vase(o, f, 0, -.02, y+.6, 1.6, 20)

# ================================================================== CASCADE AND PEDESTALS
def cascade():
    """Venus parapet: ashlar wall rising from the water, balustrade on top, three plinths that swell forward"""
    o = O['cascade']; o.tag = 'plinths'; C = Line(0, -11.6, 0, 1); BT = .15; W0 = 2.63      # W0: wall front (z=-8.97)
    def band(pl): o.mould(C, pl, [(.0, -.5), (.012, -.5), (.012, BT-.008), (.004, BT), (-.02, BT)], TD, caps=(False, False), ang=30)
    def body(c, w, h, side, fr, flat):
        N = 12; X = np.linspace(-1, 1, N+1)
        g = lambda x: side+(fr-side)*(1-max(0, (abs(x)-flat)/(1-flat))**2)**.5
        front = [(c-w, 2.0)]+[(c+w*x, g(x)) for x in X]+[(c+w, 2.0)]; band(front)
        loop = [(c, .1), (c-w, .1)]+front+[(c+w, .1), (c, .1)]
        low = [(.0, BT-.03), (.0, .34), (-.02, .36)]; mid = [(-.02, .36), (-.055, .39), (-.055, h-.33), (-.04, h-.32), (-.04, h-.28)]
        cap = [(-.04, h-.28)]+prof(-.04, h-.28, ('ov', .06, .07), ('v', .02), ('h', .03))[1:]+[(.05, h-.05), (.035, h-.02), (.0, h)]
        for pr, L in ((low, 1.15), (mid, .95), (cap, 1.3)): stones(o, C, loop, pr, SL, L=L, joint=.007, sharp=True)
        o.poly(C, loop[1:-1], SL, h, plane='sd')
    body(0, 1.98, 1.3, 2.74, 3.02, .45)
    for s in (-7.6, 7.6): body(s, 1.75, 1.25, 2.74, 2.92, .3)
    o.tag = 'cascade wall'; dw = W0-.25
    runs = [(-13.98, -9.26), (-5.94, -1.89), (1.89, 5.94), (9.26, 13.98)]
    for a, b in runs:
        band([(a, W0), (b, W0)]); wp = [(0, BT-.03), (0, .4), (.03, .42), (.045, .45), (.045, .5), (.02, .52)]
        stones(o, C, [(a, W0), (b, W0)], wp, SL, L=1.15, joint=.007); stones(o, C, [(b, W0-.5), (a, W0-.5)], [(0, -.01)]+wp[1:], SL, L=1.15, joint=.007)
        o.poly(C, [(a, W0-.5-.02), (b, W0-.5-.02), (b, W0+.02), (a, W0+.02)], SL, .52, plane='sd', dens=.7)
        e0 = a+.55 if a < -13 else a; e1 = b-.55 if b > 13 else b; m = (e0+e1)/2
        balustrade(o, C, e0, m-.2, .515, dw, .72, .27, w=.28, k=1.15); balustrade(o, C, m+.2, e1, .515, dw, .72, .27, w=.28, k=1.15); pier(o, C, m, dw, .51, .76, .42)
    for s in (-13.7, 13.7):
        k = 1 if s > 0 else -1; o.poly(C, [(W0-.5, 0), (W0, 0), (W0, .5), (W0-.5, .5)], SL, k*13.98, plane='dy', flip=k > 0)
        pier(o, C, s, dw, .5, .96, .6); vase(o, C, s, dw, 1.46, .62, 14)
    o.tag = 'pedestals'
    for st in LAY['statues'][:2]:
        x, z, h = st['x'], st['z'], st['pedestal_h']; k = 1 if x > 0 else -1; f = Line(x, z, k, 0); r = 1.35
        # drum with a lobe towards the water; the vertical joints are notches in the plan
        def plan(r_, notch):
            D = sg.Point(0, 0).buffer(r_, quad_segs=16); lobe = sg.Point(0, 1.22).buffer(.6, quad_segs=10)
            U = D.union(lobe)
            if notch:
                for i in range(9):
                    t = math.radians(20+40*i+90); c = np.array([math.cos(t), math.sin(t)]); n = np.array([-c[1], c[0]])
                    if c[1] > .8: continue
                    U = U.difference(sg.Polygon([c*(r_+.05)+n*.03, c*(r_-.018), c*(r_+.05)-n*.03]))
            q = np.array(U.exterior.coords)[:-1]; q = q if signed(q) < 0 else q[::-1]
            keep = [i for i in range(len(q)) if np.linalg.norm(q[i]-q[i-1]) > 4e-3]; return [tuple(v) for v in q[keep]]
        o.mould(f, plan(r, True), [(0, .17), (0, h-.49)], SL, closed=True, ang=30); o.mould(f, plan(r, False), [(.05, -.02), (.05, .16), (.035, .185), (-.03, .2)], SL, closed=True, ang=30)
        P = plan(r, False); c = h-.5
        pr = [(-.03, c), (.03, c), (.03, c+.05), (.045, c+.055)]+prof(.045, c+.055, ('ov', .045, .05), ('v', .02))[1:]+[(.115, c+.13)]
        pr += [(.15, c+.14), (.17, c+.165), (.178, c+.2), (.178, h-.1), (.168, h-.055), (.14, h-.02), (.1, h-.004), (.04, h)]
        o.mould(f, P, pr, SL, closed=True, top=h)
        COL['circles'].append([x, z, 1.45]); COL['circles'].append([round(x+k*1.3, 2), z, .72])
    COL['boxes'].append([-14.0, -9.6, 14.0, -8.9]); COL['boxes'].append([-2.05, -11.65, 2.05, -8.55])
    for s in (-7.6, 7.6): COL['boxes'].append([s-1.8, -11.65, s+1.8, -8.65])

def terrace():
    o = O['balustrade_terrace']; o.tag = 'terrace'; T = Line(0, 20., 0, -1)      # seen from the pool, s = -x
    for a, b in ((12., 15.5), (18.5, 24.5), (27.5, 29.2)):
        for k in (-1, 1):
            s0, s1 = sorted((k*a, k*b)); COL['boxes'].append([min(-s0, -s1), 19.72, max(-s0, -s1), 20.28])
            for s in (s0+.28, s1-.28):
                pier(o, T, s, 0., 0., 1.16, .56); ball(o, T, s, 0., 1.16, .2, n=14)
            L = s1-s0-1.12; n = 2 if L > 4 else 1; w = L/n
            for i in range(n):
                p0 = s0+.56+i*w; p1 = p0+w
                if i: pier(o, T, p0, 0, 0, 1.1, .4); p0 += .2
                if i < n-1: p1 -= .2
                balustrade(o, T, p0, p1, 0., 0., 1.04, .245, w=.28, k=1.12)

# ================================================================== GROUND
def stones(o, path, plan, pr, mat, L=1.5, joint=.009, snap=None, dens=1., start=0., caps=False, sharp=False):
    """a profile laid along plan in separate stones with V joints; long polylines keep their mitred corners"""
    A = np.array(plan, float); M, cu = mitre(A, False); pr = np.asarray(pr, float); Mp, _ = mitre(pr, False); dip = pr+Mp*joint
    tot = cu[-1]; n = max(1, int(round(tot/L))); B = [tot*i/n for i in range(n+1)]
    if snap: B = [cu[i] for i in range(0, len(cu), snap)]; B = B if abs(B[-1]-tot) < 1e-6 else B+[tot]
    # joints must not fall right next to a corner of the plan
    if not snap:
        D_ = np.diff(A, axis=0); D_ /= np.linalg.norm(D_, axis=1)[:, None]; crn = [cu[i+1] for i in range(len(D_)-1) if D_[i]@D_[i+1] < .9]
        for i in range(1, len(B)-1):
            for c in crn:
                if abs(B[i]-c) < .35: B[i] = c+(.55 if B[i] >= c else -.55)
    def at(x):
        i = int(np.clip(np.searchsorted(cu, x-1e-6)-1, 0, len(A)-2)); 
        for j in (i, i+1):
            if abs(cu[j]-x) < 1e-6 and (snap or j in (0, len(A)-1)): return A[j], M[j]
        t = (x-cu[i])/(cu[i+1]-cu[i]); d = A[i+1]-A[i]; d = d/np.linalg.norm(d); return A[i]+(A[i+1]-A[i])*t, np.array([-d[1], d[0]])
    V0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))])
    for b0, b1 in zip(B, B[1:]):
        st = [(b0, dip), (b0+joint*1.3, pr)]+[(c, pr) for c in cu if b0+.013 < c < b1-.013]+[(b1-joint*1.3, pr), (b1, dip)]
        P = []
        for x, q in st:
            p, m = at(x) if not any(abs(x-c) < 1e-9 for c in cu[1:-1]) else (A[int(np.argmin(np.abs(cu-x)))], M[int(np.argmin(np.abs(cu-x)))])
            P.append(np.stack([p[0]+m[0]*q[:, 0], q[:, 1], p[1]+m[1]*q[:, 0]], 1))
        o.grid(path, P, mat, uv='par', dens=dens, U0=np.array([x for x, _ in st]), V0=V0)

def spoly(o, path, g, mat, y, dens=1., uvrot=False):
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.area < 1e-3: continue
        o.poly(path, np.array(q.exterior.coords)[:-1], mat, y, holes=[np.array(h.coords)[:-1] for h in q.interiors], plane='sd', dens=dens)

def ground():
    o = O['ground']; o.tag = 'rims'; W = Line(0, 0, 0, 1); K = 1.85
    ch = .028
    def up(o0, o1, y0, y1, yi, c=ch):   # outer foot, top, inner foot with eased arrises
        return [(o1, y0), (o1, y1-c), (o1-c*.35, y1-c*.35), (o1-c, y1), (o0+c, y1), (o0+c*.35, y1-c*.35), (o0, y1-c), (o0, yi)]
    cut_n, cut_s = [], []
    for k, pool in ((1, LAY['pools']['thermal']), (-1, LAY['pools']['leisure'])):
        R0 = pool['r']; x0 = pool['cx']; n = 44; N = n*2
        th = [pi/2-pi*i/N for i in range(N+1)]
        pts = [(x0+k*R0*math.cos(t), k*R0*math.sin(t)) for t in th]
        stones(o, W, pts, [(.37, .02), (.05, .02), (.02, .012), (0, -.012), (0, -.45)], GR, snap=2)
        stones(o, W, pts, up(.35, .9, .03, .16, .015), GR, snap=2)
        stones(o, W, pts, up(1.45, K, -.02, .13, .03), GR, snap=2)
        o.mould(W, pts, [(1.455, .062), (1.40, .05), (1.18, .044), (.95, .05), (.895, .062)], TI, caps=(False, False))
        # little gully covers in the gutter
        for a in np.arange(-80, 81, 20):
            t = math.radians(a+4); f = Line(x0+k*(R0+1.18)*math.cos(t), (R0+1.18)*math.sin(t), k*math.cos(t), math.sin(t))
            o.box(f, -.13, .13, .03, .062, -.13, .13, GR, c=.006, dens=.8)
            for q in range(5): o.box(f, -.1+q*.045, -.085+q*.045, .055, .064, -.09, .09, IB, c=0, cell=(3, 5))
        # terminal stones where the ring meets the straight side
        for s in (-1, 1):
            a, b = sorted((29.45*k, 30.*k)); z0, z1 = sorted((s*(R0-.0), s*(R0+K+.03)))
            o.box(W, a, b, -.02, .175, z0, z1, GR, c=.02)
        z = [(-R0, R0), (R0, -R0)][0 if k > 0 else 1]
        stones(o, W, [(30*k, z[0]), (30*k, z[1])], up(0, .55, -.02, .10, -.45), GR, L=1.6)
        # paving of the round end, laid along the curve
        o.tag = 'paving'; NN = 44; band = 28.33
        for h in range(2):
            r = range(h*NN//2, (h+1)*NN//2+1); P = []; uu = []
            for i in r:
                t = pi/2-pi*i/NN; c, s = math.cos(t), k*math.sin(t)
                b_ = .5*s; ro = b_+math.sqrt(band**2-(.5*c)**2)      # ring centre is at z=0.5
                P.append([(x0+k*ro*c, 0, ro*s), (x0+k*(R0+K-.01)*c, 0, (R0+K-.01)*s)]); uu.append((pi/2-t)*25.6)
            o.grid(W, P, CO, uv='par', U0=np.array(uu)+100*(k > 0), V0=np.array([0., 1.])*(band-R0-K)+.0)
        o.tag = 'rims'
        P = [(x0+k*band*math.cos(t), .5+k*band*math.sin(t)) for t in [pi/2-pi*i/76 for i in range(77)]]
        stones(o, W, P, [(1.8, .02), (.03, .02), (.01, .012), (0, 0.), (0, -.03)], GR, snap=1)
    # swimming pool
    pr = up(0, .55, -.02, .10, -.45)
    stones(o, W, [(22.2, 9.), (25., 9.), (25., -9.), (-25., -9.), (-25., 9.), (-22.2, 9.)], pr, GR, L=1.6)
    stones(o, W, [(-22.2, 9.), (22.2, 9.)], up(.58, 1.15, -.02, .10, -.03), GR, L=1.7)
    stones(o, W, [(-22.2, 9.), (22.2, 9.)], [(.62, -.02), (.04, -.02), (.014, -.03), (0, -.055), (0, -.45)], GR, L=1.7)
    for s in (-1, 1): a, b = sorted((22.2*s, 22.55*s)); o.box(W, a, b, -.45, .125, 9.0-.01, 10.18, GR, c=.02)
    # paving between
    o.tag = 'paving'
    zb = 28.86; zc = -27.86
    rc = lambda k: LAY['pools']['thermal' if k > 0 else 'leisure']['r']
    solids = [sg.box(-25.55, -9.55, 25.55, 9.55), sg.box(-22.5, 9., 22.5, 10.15)]
    for k in (-1, 1): a, b = sorted((29.45*k, 31*k)); solids.append(sg.box(a, -rc(k)-K, b, rc(k)+K))
    drains = [(-23., 23., 14.6), (9.6, 23.6, -17.2), (-23.6, -9.6, -17.2)]
    for x0, x1, z in drains: solids.append(sg.box(x0, z-.17, x1, z+.17))
    loggia_f = sg.box(-11.25, 21.45, 11.25, 30.); solids.append(loggia_f)
    ap = sg.Polygon([(15.5*1.0*0+16.1*math.sin(a), -30+16.1*math.cos(a)) for a in np.linspace(-pi/2, pi/2, 49)]); solids.append(ap)
    U = unary_union(solids)
    tiles = [(-30, 9.55, 0, zb), (0, 9.55, 30, zb), (-30, zc, 0, -9.55), (0, zc, 30, -9.55), (-30, -9.55, -25.5, 9.55), (25.5, -9.55, 30, 9.55)]
    for t in tiles: spoly(o, W, sg.box(*t).difference(U), CO, 0.)
    # granite band along the straight fronts and the apse
    o.tag = 'rims'
    bp = [(.95, .02), (.03, .02), (.01, .012), (0, 0.), (0, -.03)]
    for a, b in ((-30., -11.25), (11.25, 30.)): stones(o, W, [(a, zb), (b, zb)], [(1.8, .02)]+bp[1:], GR, L=1.2)
    for a, b in ((-30., -16.), (16., 30.)): stones(o, W, [(a, zc), (b, zc)], [(-o_, y) for o_, y in bp][::-1] if False else bp, GR, L=1.2) if False else stones(o, W, [(a, zc), (b, zc)], [(-.95, .02), (-.03, .02), (-.01, .012), (0, 0.), (0, -.03)][::-1], GR, L=1.2)
    stones(o, W, [(16.1*math.sin(a), -30+16.1*math.cos(a)) for a in np.linspace(-1.43, 1.43, 41)], [(-.95, .02), (-.03, .02), (-.01, .012), (0, 0.), (0, -.03)][::-1], GR, snap=1)
    for k in (-1, 1): o.box(W, *sorted((k*59.6, k*61.6)), -.05, .024, .5-1.95, .5+1.95, GR, c=.004)   # portal passage
    # flagged floor of the loggia with a front step
    F = Floor(); Q = []; nx, nz = 24, 8; X = np.linspace(-11.0, 11.0, nx+1); Z = np.linspace(21.75, 29.95, nz+1)
    for j in range(nz):
        for i in range(nx): Q.append([(X[i], -Z[j]), (X[i], -Z[j+1]), (X[i+1], -Z[j+1]), (X[i+1], -Z[j])])
    o.blocks(F, Q, .05, GR, c=.008)
    stones(o, W, [(-11.25, 29.6), (-11.25, 21.45), (11.25, 21.45), (11.25, 29.6)][::-1], [(.0, -.02), (.0, .03), (-.008, .043), (-.02, .05), (-.252, .05), (-.262, .035)], GR, L=1.4)
    # drains: granite edging and a cast iron grate
    o.tag = 'drains'
    for x0, x1, z in drains:
        for s in (-1, 1): 
            pl = [(x0, z+.17*s), (x1, z+.17*s)][::1 if s > 0 else -1]
            stones(o, W, pl, [(0, -.01), (0, .0), (-.055, .004), (-.06, -.004), (-.06, -.06)], GR, L=1.2, dens=.8)
        o.poly(W, [(x0, z-.12), (x1, z-.12), (x1, z+.12), (x0, z+.12)], IB, -.055, plane='sd', dens=.5)
        P = []; n = int((x1-x0)/.055)
        G = Line(0, z, 0, 1); V = []; Fc = []; uv = []; ul = []
        for i in range(n):
            a = x0+(i+.5)*(x1-x0)/n-.014; b = a+.028; oo = len(V)
            V += [(a, -.05, .108), (a, 0., .108), (b, 0., .108), (b, -.05, .108), (a, -.05, -.108), (a, 0., -.108), (b, 0., -.108), (b, -.05, -.108)]
            for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)):
                Fc.append([oo+f[k] for k in (0, 1, 2, 3)]); 
            c = [(a-.013, 0), (a, 0), (b, 0), (b+.013, 0)]
            for q in range(3): 
                qq = [(c[q][0], .108), (c[q+1][0], .108), (c[q+1][0], -.108), (c[q][0], -.108)]; uv += qq; ul += qq
        o.emit(G, np.array(V), Fc, IB, uv, ul, .6)
        for s in (-1, 1): o.mould(G, [(x0, .1*s+.012), (x1, .1*s+.012)], [(0, -.05), (0, 0.001), (-.024, .001), (-.024, -.05)], IB, caps=(False, False), dens=.6)
    for k in (-1, 1):    # square covers
        o.box(W, k*24.4-.3, k*24.4+.3, -.01, .012, 17.3, 17.9, IB, c=.004); o.box(W, k*24.4-.36, k*24.4+.36, -.01, .006, 17.24, 17.96, GR, c=.004)

