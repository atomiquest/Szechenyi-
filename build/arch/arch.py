"""Szechenyi courtyard: architecture. python3 arch.py -> arch.blend, colliders.json, ../../site/assets/arch.glb"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, json, math, time, numpy as np, bpy
sys.path.insert(0, ROOT+'/build/arch')
from geo import *
from parts import *
T0 = time.time()
LAY = json.load(open(ROOT+'/build/layout.json'))
OUT = ROOT+'/site/assets/arch.glb'
bpy.ops.wm.read_factory_settings(use_empty=True)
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

exec(open(ROOT+'/build/arch/arch2.py').read())
