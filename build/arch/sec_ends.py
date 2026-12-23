"""End walls of the court with the two portals.
Measured from a reference picture, two tripod panoramas and one hand panorama (bundle adjusted), checked with
the photogrammetry scan. One end is modelled, the other is its mirror image.
Wall space of the model end (leisure pool, x = -XL): s = -z (to the right for a viewer at the pool, towards the Czigler side),
d = distance out of the wall towards the pool, y = height. Parts along s:
  -4.2 .. 4.2 portal block | 4.35 .. 10.6 cream bays (A) | 10.6 .. 19.2 projecting banded part with the fan light (B) | 19.2 .. 23.4 two tall arched windows (C)"""
import math, numpy as np
import shapely.geometry as sg
from shapely.ops import unary_union, split
from common import *

PC, IG, GL = 'plaster_cream', 'iron_green', 'glass_lamp'
BRK = 'plaster_yellow'
DARK = []             # index ranges of the parts that are dark, weathered stone at the thermal end (seen today), light limestone at the leisure end
XL, XT = 70.07, 70.91 # |x| of the pilaster faces of the wings A and C at the leisure and at the thermal end (scan)
ZL, ZT = .1, -.2      # shift of the two ends along z (scan)
DB = .47              # part B stands forward by this much
LIFT = .15            # the real deck climbs by 0.25 m along the wing, ours is flat: everything above the plinth is raised by the mean
S1 = 23.4             # end of the wall behind the bowed corner bay of sec_cz
TOP = 8.09            # cornice top of the wings (before the lift)

# ------------------------------------------------------------------ helpers
def seg(c, r, y, a0, a1, n): return [(c+r*math.cos(a), y+r*math.sin(a)) for a in np.linspace(a0, a1, n+1)]

def _sm(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)

def quad(o, f, q, d, mat=GW): pane(o, f, q, d, mat)

def field(o, f, s0, s1, y0, y1, holes=(), mat=Y, sm=None, ds=-.05, df=-.1, w=.13, r=.13, joints=True):
    """sunk wall field between two pilasters: a jointed side strip, then the plain field with rounded upper corners"""
    sm = sm or mat; a, b = s0+w, s1-w; h = y1-.17
    for u, v in ((s0-.035, a), (b, s1+.035)):       # a little behind the pilasters, whose joints are open at the side
        if joints: banded(o, f, u, v, y0, h, ds, sm, .39, .022, d0=ds-.03)
        else: o.poly(f, rect(u, v, y0, h), sm, ds)
    L = [(a+r-r*math.cos(t), y1-r+r*math.sin(t)) for t in (0, pi/8, pi/4, 3*pi/8, pi/2)]; R = [(a+b-x, y) for x, y in L]
    o.poly(f, [(s0, h), (s0, y1)]+L[::-1]+[(a, h)], sm, ds); o.poly(f, [(b, h)]+R+[(s1, y1), (s1, h)], sm, ds)
    out = [(a, y0)]+L+R[::-1]+[(b, y0)]
    o.curve(f, out, [(0, df), (0, ds)], sm, uv='box', ang=30)
    o.poly(f, out, mat, df, holes=holes)

def jointed(o, f, plan, y0, y1, mat=Y, pitch=.39, g=.03, dens=1.):
    """plaster with cut joints along a plan [(s,d)]; the joints are mitred round every corner"""
    m = max(1, int(round((y1-y0)/pitch))); p = (y1-y0)/m; pr = [(0, y0)]
    for i in range(1, m): y = y0+i*p; pr += [(0, y-g*.55), (-g, y), (0, y+g*.55)]
    o.mould(f, plan, pr+[(0, y1)], mat, caps=(False, False), dens=dens, ang=25)

def strip(o, f, a, b, y0, y1, d1=0., d0=-.09, mat=Y): jointed(o, f, [(a, d0), (a, d1), (b, d1), (b, d0)], y0, y1, mat)

def reveal(o, f, P, d0, d1, mat, closed=True): o.curve(f, P, [(0, d0), (0, d1)], mat, closed=closed, uv='box', ang=30)

def ring(o, f, c, hw, ys, d, w, mat=Y, ear=.1, n=16, t=.03):
    """flat archivolt with a raised outer fillet that turns out horizontally at the springing"""
    A = seg(c, hw, ys, pi, 0, n)
    o.curve(f, A, [(0, d-.02), (0, d+t), (w*.72, d+t), (w*.76, d+t+.022), (w*.94, d+t+.022), (w, d)], mat, uv='par', ang=30, ends=True)
    if ear:
        for k in (-1, 1): a, b = sorted((c+k*(hw+w*.74), c+k*(hw+w+ear))); o.box(f, a, b, ys-.045, ys, d-.01, d+t+.022, mat, c=.006, back=False, bottom=True, dens=.5)

def sill(o, f, a, b, y, d, h=.13, mat=Y, out=.09):
    """moulded sill with a zinc sheet on top"""
    o.mould(f, [(a, d), (b, d)], [(-.01, y-h), (.02, y-h), (.025, y-h*.72), (.05, y-h*.6), (out, y-h*.42), (out, y-.012), (-.01, y-.01)], mat, dens=.7)
    o.mould(f, [(a-.015, d), (b+.015, d)], [(out-.01, y-.022), (out+.018, y-.022), (out+.018, y-.008), (-.2, y+.012)], ZN, dens=.5)

def h_mask(n=15, m=17, h=.09):
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); ax = np.abs(x); wd = .86-.38*np.clip(-y-.1, 0, 1)
    H = .62*np.sqrt(np.clip(1-(x/wd)**2-(np.clip(np.abs(y)-.25, 0, 1)/.74)**2, 0, 1)); m0 = H > .02
    H = H+m0*(.22*np.exp(-((y-.36)/.13)**2-(x/.62)**2)+.5*np.exp(-(x/.15)**2-((y-.02)/.3)**2)-.3*np.exp(-((ax-.34)/.15)**2-((y-.17)/.11)**2)-.36*np.exp(-(x/.32)**2-((y+.42)/.09)**2)+.12*np.cos(x*13)*(y < -.52)+.14*np.cos(x*11)*(y > .6))
    H = np.maximum(H, .5*np.exp(-((ax-.86)/.12)**2-((y-.62)/.24)**2)); H[[0, -1]] = 0; H[:, [0, -1]] = 0
    return np.where(H > .07, H*h, -.02)

def dark(fn):
    """the part is sooty stone at the thermal end"""
    def g(o, *a, **k): n = len(o.p); fn(o, *a, **k); DARK.append((n, len(o.p)))
    return g

@dark
def mask(o, f, c, y, d, w=.25, h=.28): o.relief(f, c-w/2, y-h, w, h, h_mask(), SL, d, dens=.6); o.mould(f, [(c-w*.5, d), (c+w*.5, d)], [(-.01, y-.045), (.05, y-.035), (.055, y), (-.01, y+.004)], SL, dens=.5)

@dark
def shellkey(o, f, c, y0, y1, w, d, big=False):
    """grey keystone: tapering fluted block, the big one with a round shell head"""
    if big:
        ym = y0+(y1-y0)*.42; o.slab(f, [(c-w*.3, y0), (c+w*.3, y0), (c+w*.4, ym+.05), (c-w*.4, ym+.05)], d-.02, d+.16, SL, c=.015)
        o.disc(f, c, ym+w*.42, [(w*.52, d-.01), (w*.52, d+.12), (w*.44, d+.19), (w*.28, d+.235), (0, d+.25)], SL, n=20, dens=.7)
        for k in range(7): a = pi*(.08+.84*k/6); o.curve(f, [(c+w*.1*math.cos(a), ym+w*.34+w*.1*math.sin(a)), (c+w*.49*math.cos(a), ym+w*.42+w*.49*math.sin(a))], [(-.022, d+.17), (-.01, d+.23), (.01, d+.23), (.022, d+.17)], SL, dens=.5, ends=True)
        o.mould(f, [(c-w*.42, d), (c+w*.42, d)], [(.1, ym-.02), (.2, ym-.01), (.22, ym+.03), (.2, ym+.065), (.1, ym+.075)], SL, dens=.5)
    else:
        o.slab(f, [(c-w*.33, y0), (c+w*.33, y0), (c+w*.5, y1), (c-w*.5, y1)], d-.02, d+.1, SL, c=.012)
        for k in (-1, 0, 1): o.curve(f, [(c+k*w*.2, y0+.02), (c+k*w*.31, y1-.07)], [(-w*.085, d+.095), (-w*.05, d+.125), (w*.05, d+.125), (w*.085, d+.095)], SL, dens=.5, ends=True)
        o.mould(f, [(c-w*.54, d), (c+w*.54, d)], [(.08, y1-.075), (.13, y1-.065), (.15, y1-.03), (.13, y1), (-.01, y1+.012)], SL, dens=.5)

def corbel(o, f, s, d, y0, y1, w, L, mat=SL):
    """console block under the corona: S-shaped underside, plain front"""
    pr = [(d, y0), (d+L*.18, y0-.004), (d+L*.45, y0+(y1-y0)*.12), (d+L*.72, y0+(y1-y0)*.36), (d+L*.95, y0+(y1-y0)*.42), (d+L, y0+(y1-y0)*.55), (d+L, y1-.05), (d+L+.025, y1-.045), (d+L+.025, y1), (d, y1)]
    o.mould(f, [(s-w/2, 0), (s+w/2, 0)], pr, mat, dens=.6); ym = y0+(y1-y0)*.55; dentils(o, f, s-w/2+.004, s+w/2-.004, ym-.028, ym+.012, d+L-.03, d+L+.018, w/4, w/7, mat)

def acro(o, f, s, d, y, k=1.):
    """stepped base with a pointed bud"""
    for w, h0, h1 in ((.76, 0, .17), (.56, .17, .28), (.42, .28, .345)): w *= k/2; v = w*.4+.04; o.mould(f, [(s-w, d+v), (s+w, d+v), (s+w, d-v), (s-w, d-v)], [(0, y+h0*k-.02), (0, y+h1*k-.015), (-.015, y+h1*k)], SL, closed=True, top=y+h1*k, dens=.6)
    o.lathe(f, s, d, [(r*k, y+(.345+h)*k) for r, h in ((.19, 0), (.2, .03), (.165, .11), (.12, .2), (.085, .27), (.095, .3), (.07, .36), (.03, .42), (0, .45))], SL, n=8, dens=.5, ang=50, dd=.72)

# ------------------------------------------------------------------ windows (panes are single quads)
def fanhead(o, f, c, ys, r, hw, A, d):
    """quads between the inner ring r and the arch hw for the ray angles A, plus the two of the inner half disc"""
    g = lambda q, a: (c+q*math.cos(a), ys+q*math.sin(a))
    for a0, a1 in zip(A, A[1:]): e = 1/math.cos((a0-a1)/2); quad(o, f, [g(r, a0), g(hw*e, a0), g(hw*e, a1), g(r, a1)], d+.004)
    for a0, a1 in ((pi, pi/2), (pi/2, 0)): quad(o, f, [(c, ys), g(r, a0), g(r*1.07, (a0+a1)/2), g(r, a1)], d+.003)
    return g

def lunette(o, f, c, hw, ys, d, m, mat=WW, bw=.03, ri=.38, fr=.05):
    r = hw*ri; A = seg(c, hw, ys, pi, 0, 16)
    o.curve(f, A, [(-fr, d), (-fr, d+.04), (0, d+.04)], mat, uv='box', dens=.5); bar(o, f, (c-hw, ys+fr/2), (c+hw, ys+fr/2), fr, d, d+.042, mat)
    o.curve(f, seg(c, r, ys, pi, 0, 10), [(-bw/2, d), (-bw/2, d+.03), (bw/2, d+.03), (bw/2, d)], mat, uv='box', dens=.45)
    T = [pi-pi*i/m for i in range(m+1)]; g = fanhead(o, f, c, ys, r, hw-.01, T, d)
    for a in T[1:-1]: bar(o, f, g(r, a), g(hw-.02, a), bw, d, d+.03, mat)

def casement(o, f, s0, s1, y0, y1, d, cols, rows, mat=WW, fr=.05, bw=.026, div=()):
    """rectangular glazed frame; cols, rows = numbers of panes; div = positions of thick posts"""
    P = rect(s0, s1, y0, y1); o.curve(f, P, [(-fr, d), (-fr, d+.045), (0, d+.045)], mat, closed=True, uv='box', dens=.6)
    X = list(np.linspace(s0+fr*.8, s1-fr*.8, cols+1)) if isinstance(cols, int) else cols; Z = list(np.linspace(y0+fr*.8, y1-fr*.8, rows+1)) if isinstance(rows, int) else rows
    for x in X[1:-1]: t = any(abs(x-q) < .02 for q in div); bar(o, f, (x, y0), (x, y1), .085 if t else bw, d, d+(.05 if t else .03), mat)
    for y in Z[1:-1]: bar(o, f, (s0, y), (s1, y), bw, d, d+.027, mat)
    for a, b in zip(X, X[1:]):
        for u, v in zip(Z, Z[1:]): quad(o, f, rect(a, b, u, v), d+.004)

def tall_window(o, f, c, hw, y0, ys, d, mat=IB):
    """dark metal window of part C: four lights, thick transoms, small half ring in the head"""
    P = arch(c, hw, y0, ys, n=16); o.curve(f, P, [(-.05, d), (-.05, d+.05), (0, d+.05)], mat, closed=True, uv='box', dens=.6); r = .235
    X = [c-hw+.03, c-r, c, c+r, c+hw-.03]; Z = [y0+.03, y0+.24, 4.62, 5.52, ys]
    for x in X[1:-1]: bar(o, f, (x, y0), (x, ys), .032, d, d+.035, mat)
    for y, w in ((Z[1], .03), (Z[2], .095), (Z[3], .03), (ys, .085)): bar(o, f, (c-hw, y), (c+hw, y), w, d, d+(.05 if w > .05 else .033), mat)
    for a, b in zip(X, X[1:]):
        for u, v in zip(Z, Z[1:]): quad(o, f, rect(a, b, u, v), d+.004)
    o.curve(f, seg(c, r, ys, pi, 0, 10), [(-.015, d), (-.015, d+.033), (.015, d+.033), (.015, d)], mat, uv='box', dens=.45)
    A = [pi, 3*pi/4, pi/2, pi/4, 0]; g = fanhead(o, f, c, ys, r, hw-.01, A, d); bar(o, f, (c, ys), (c, ys+hw), .03, d, d+.034, mat)
    for a in (A[1], A[3]): bar(o, f, g(r, a), g(hw, a), .03, d, d+.033, mat)

def cream_window(o, f, c, hw, y0, ys, d):
    """white casement window of part A: thick middle post, muntins that meet in an inner arch"""
    P = arch(c, hw, y0, ys, n=16); o.curve(f, P, [(-.055, d), (-.055, d+.045), (0, d+.045)], WW, closed=True, uv='box', dens=.6)
    r = hw*.5; X = [c-hw+.03, c-r, c, c+r, c+hw-.03]; Z = [y0+.03, y0+.5, ys]
    for x in (c-r, c+r): bar(o, f, (x, y0), (x, ys), .028, d, d+.03, WW)
    bar(o, f, (c, y0), (c, ys+hw-.02), .12, d, d+.055, WW)
    for y in (Z[1], ys): bar(o, f, (c-hw, y), (c+hw, y), .028, d, d+.028, WW)
    for a, b in zip(X, X[1:]):
        for u, v in zip(Z, Z[1:]): quad(o, f, rect(a, b, u, v), d+.004)
    o.curve(f, seg(c, r, ys, pi, 0, 10), [(-.014, d), (-.014, d+.03), (.014, d+.03), (.014, d)], WW, uv='box', dens=.45)
    fanhead(o, f, c, ys, r, hw-.01, [pi, 3*pi/4, pi/2, pi/4, 0], d)

def scroll(o, f, c, y, r, d, turn=1, a0=0., mat=IB, w=.012, n=15, t=.014, turns=1.4):
    """flat iron volute"""
    P = [(c+r*(1-.78*q)*math.cos(a0+turn*2*pi*turns*q), y+r*(1-.78*q)*math.sin(a0+turn*2*pi*turns*q)) for q in np.linspace(0, 1, n)]
    o.curve(f, P, [(-w/2, d-t), (-w/2, d+t), (w/2, d+t), (w/2, d-t)], mat, uv='box', dens=.3, cell=(12, 4))

def grille(o, f, s0, s1, y0, y1, d, n=8, mat=IB):
    """window bars with two rows of scrolls"""
    for y in (y0+.09, y0+.42, y1-.38, y1-.07): bar(o, f, (s0, y), (s1, y), .03, d-.008, d+.008, mat, .3)
    X = [s0+(s1-s0)*(i+.5)/n for i in range(n)]
    for x in X: o.box(f, x-.009, x+.009, y0+.02, y1-.02, d-.009, d+.009, mat, c=0, cell=(3, 12), top=False)
    for i in range(0, n-1, 2): m = (X[i]+X[i+1])/2; r = (X[1]-X[0])*.42; scroll(o, f, m, y0+.255, r, d, 1, pi/2, mat, .012, 11); scroll(o, f, m, y1-.225, r, d, -1, -pi/2, mat, .012, 11)

def cellar(o, f, c, hw, top, d, depth=.24, mat=Y):
    """arched cellar window in the base: round step, dark fan-shaped frame; it cuts the plinth down to .12"""
    y0 = .12; ys = top-hw; P = arch(c, hw, y0, ys, n=14); q = arch(c, hw-.05, y0, ys, n=14)
    o.curve(f, P, [(-.05, d-.1), (-.045, d-.05), (-.02, d-.02), (0, d-.012)], mat, uv='par', ang=40); reveal(o, f, q, d-depth, d-.1, mat, False)
    o.poly(f, [(c-hw, d-depth-.02), (c+hw, d-depth-.02), (c+hw, d+.0), (c-hw, d+.0)], SG, y0, plane='sd', dens=.5)
    e = d-depth; w = hw-.05; r = w*.52; o.curve(f, q, [(-.045, e), (-.045, e+.045), (0, e+.045)], IB, closed=True, uv='box', dens=.4)
    A = [pi-pi*i/5 for i in range(6)]; g = fanhead(o, f, c, ys, r, w, A, e)
    o.curve(f, [(c-r, y0)]+seg(c, r, ys, pi, 0, 8)+[(c+r, y0)], [(-.018, e), (-.018, e+.04), (.018, e+.04), (.018, e)], IB, uv='box', dens=.4)
    for a in A[1:-1]: bar(o, f, g(r, a), g(w, a), .03, e, e+.04, IB)
    m = y0+.42 if ys-y0 > .5 else ys; bar(o, f, (c-w, m), (c+w, m), .04, e, e+.04, IB)
    for a, b in ((c-w, c-r), (c-r, c), (c, c+r), (c+r, c+w)):
        for u, v in ((y0, m), (m, ys)):
            if v-u > .02: quad(o, f, rect(a, b, u, v), e+.004)
    bar(o, f, (c, y0), (c, ys), .022, e, e+.035, IB)

# ------------------------------------------------------------------ base of the parts B and C
def base(o, f, s0, s1, wins, d, H=1.8, mat=Y, ends_=(True, True)):
    """plastered base with cut joints, arched cellar windows and a zinc coping that lifts over each window; wins = [(c, hw, top, half width of the lift)]"""
    st = [(s0, H)]
    for c, hw, top, w in wins:
        S = [(c-w-.3*(1-t), H+.26*(3*t*t-2*t**3)) for t in (0, .2, .4, .6, .8, 1.)]; st += S+[(2*c-x, y) for x, y in S[::-1]]
    st.append((s1, H)); body = sg.Polygon([(s0, .5)]+st+[(s1, .5)]); Q = [[(s0-.1, 1.45)]]
    for c, hw, top, w in wins:
        body = body.difference(sg.Polygon(arch(c, hw, -.1, top-hw, n=14))); ys = top-hw
        Q[-1] += [(c-hw-.3, 1.45), (c-hw*.7, ys+hw*.6)]; Q.append([(c+hw*.7, ys+hw*.6), (c+hw+.3, 1.45)])
    Q[-1].append((s1+.1, 1.45)); L = [sg.LineString(q) for q in Q]
    for c, hw, top, w in wins:
        for k in (-1, 1): L.append(sg.LineString([(c+k*w*.98, H+.4), (c+k*hw*.24, top-hw+hw*.9)]))
    P = [body] if body.geom_type == 'Polygon' else list(body.geoms)
    for l in L: P = [g for p in P for g in split(p, l).geoms if g.area > 1e-3]
    o.blocks(f, [np.array(p.exterior.coords)[:-1] for p in P], d, mat, c=.012)
    o.curve(f, st, [(-.03, d-.02), (-.03, d+.035), (-.006, d+.05), (.012, d+.045), (.05, .0), (.05, -.12)], ZN, ends=True, dens=.7, ang=40)
    for c, hw, top, w in wins: o.box(f, c-w-.02, c+w+.02, H+.235, H+.3, -.1, d+.075, ZN, c=.012, back=False, bottom=True, dens=.6)
    e = [s0]+[q for c, hw, top, w in wins for q in (c-hw-.02, c+hw+.02)]+[s1]      # stone plinth, interrupted by the windows
    for a, b in zip(e[::2], e[1::2]): o.mould(f, [(a, 0), (b, 0)], [(d-.12, 0), (d+.07, 0), (d+.07, .4), (d+.055, .44), (d+.03, .47), (d+.025, .515), (d-.01, .53), (d-.12, .53)], SG, dens=.9)
    for c, hw, top, w in wins: o.mould(f, [(c-hw-.02, 0), (c+hw+.02, 0)], [(d+.07, 0), (d+.07, .1), (d+.05, .12), (d-.05, .12)], SG, caps=(False, False), dens=.7); cellar(o, f, c, hw, top, d, mat=mat)
    for s, fl, k in ((s0, False, 0), (s1, True, 1)):
        if ends_[k]: o.poly(f, [(-.6, 0), (d+.07, 0), (d+.07, .5), (-.6, .5)], SG, s, plane='dy', flip=fl); o.poly(f, [(-.6, .5), (d-.0125, .5), (d-.0125, H), (-.6, H)], mat, s, plane='dy', flip=fl)

# ------------------------------------------------------------------ entablature of the wings
def vent(o, f, c, y0, y1, mat, w=.24):
    o.curve(f, rect(c-w, c+w, y0, y1), [(-.012, .0), (-.008, .03), (.018, .03), (.024, 0)], mat, closed=True, uv='box', dens=.5); o.poly(f, rect(c-w, c+w, y0, y1), IB, .01, dens=.3)
    for i in range(4): y = y0+(y1-y0)*(i+.5)/4; o.mould(f, [(c-w+.01, 0), (c+w-.01, 0)], [(.012, y-.012), (.024, y-.012), (.012, y+.014)], ZN, caps=(False, False), dens=.3)

def entablature(o, f):
    B0, B1 = 10.6, 19.2; plan = [(4.2, 0), (B0, 0), (B0, DB), (B1, DB), (B1, 0), (S1, 0)]
    ar = [(-.06, 6.83), (.02, 6.83), (.02, 6.99), (.035, 7.0), (.035, 7.03), (.05, 7.04), (.05, 7.065), (.075, 7.085), (.075, 7.11), (0, 7.12)]
    o.mould(f, plan, ar, Y, caps=(False, False))
    o.mould(f, plan[:2], [(0, 7.12), (0, 7.44)], PC, caps=(False, False)); o.mould(f, plan[1:], [(0, 7.12), (0, 7.44)], Y, caps=(False, False))
    co = [(0, 7.44), (.02, 7.45)]+prof(.02, 7.45, ('ov', .06, .07), ('v', .02), ('h', .02), ('v', .22))[1:]
    co += [(.44, 7.76), (.44, 7.742), (.47, 7.742), (.47, 7.88), (.485, 7.89)]+prof(.485, 7.895, ('cy', .085, .14))[1:]+[(.58, 8.045), (.58, TOP-.01)]
    o.mould(f, plan, co, Y, caps=(False, False)); o.mould(f, plan, [(.575, TOP-.03), (.6, TOP-.03), (.6, TOP), (-.05, TOP+.045)], ZN, caps=(False, False), dens=.6)
    g = f.frame(0, DB)
    for k in range(15): corbel(o, g, 14.9+(k-7)*.575, .09, 7.55, 7.76, .19, .33)
    vent(o, f, 7.38, 7.2, 7.38, PC); vent(o, g, 14.95, 7.2, 7.38, Y); vent(o, f, 21.25, 7.2, 7.38, Y)
    # low stone parapet with stepped finials over the pilasters
    n0 = len(o.p); pp = [(-.02, TOP), (.18, TOP+.02), (.18, TOP+.2), (.21, TOP+.215), (.215, TOP+.27), (.17, TOP+.3), (-.14, TOP+.31), (-.14, TOP)]
    o.mould(f, plan, pp, SL, caps=(False, False), dens=.8)
    for fr, S in ((f, (6.28, 8.54)), (g, (11.05, 13.28, 16.52, 18.75)), (f, (21.24, 22.95))):
        for s in S: acro(o, fr, s, .0, TOP+.3)
    DARK.append((n0, len(o.p)))

# ------------------------------------------------------------------ the three parts of the wing
def pendant(o, f, c, y, d):
    o.slab(f, [(c-.1, y-.02), (c+.1, y-.02), (c+.11, y-.09), (c+.05, y-.2), (c, y-.27), (c-.05, y-.2), (c-.11, y-.09)], d-.01, d+.075, SG, c=.018); o.box(f, c-.2, c+.2, y-.055, y-.015, d-.01, d+.05, SG, c=.01, back=False, bottom=True, dens=.5)

def part_a(o, f):
    y1 = 6.83; F = [(4.36, 5.92), (6.64, 8.18), (8.9, 10.43)]; C = [5.17, 7.41, 9.67]
    for (a, b), c in zip(F, C):
        up = arch(c, .52, 4.76, 5.76, n=16); lo = rect(c-.54, c+.54, 1.4, 3.1); df = -.08
        field(o, f, a, b, 1.36, y1, [up, lo], PC, PC, -.04, df, .05, .1, joints=False)
        reveal(o, f, up, df-.24, df, PC); cream_window(o, f, c, .52, 4.76, 5.76, df-.24)
        ring(o, f, c, .52, 5.76, df, .2, PC, .06); shellkey(o, f, c, 6.27, 6.67, .26, df+.02)
        sill(o, f, c-.63, c+.63, 4.76, df, .17); pendant(o, f, c, 4.56, df)
        o.curve(f, rect(c-.5, c+.5, 3.36, 4.24), [(-.014, df), (-.007, df+.011), (.007, df+.011), (.014, df)], PC, closed=True, uv='par', dens=.5)
        reveal(o, f, lo, df-.26, df, PC); casement(o, f, c-.54, c+.54, 1.4, 3.1, df-.26, 4, 3, WW, .06, .03, (c,)); grille(o, f, c-.54, c+.54, 1.4, 3.1, df-.06)
        o.curve(f, [(c-.54, 1.4), (c-.54, 3.1), (c+.54, 3.1), (c+.54, 1.4)], [(0, df-.01), (0, df+.02), (.07, df+.02), (.085, df)], PC, uv='box', dens=.6)
    for a, b in ((5.92, 6.64), (8.18, 8.9)): strip(o, f, a, b, 1.82, y1); o.box(f, a-.04, b+.04, 1.36, 1.82, -.05, .03, PC, c=.015, back=False); o.mould(f, [(a-.05, 0), (b+.05, 0)], [(-.02, 1.79), (.045, 1.79), (.045, 1.815), (-.02, 1.83)], ZN, dens=.5)
    jointed(o, f, [(10.43, -.09), (10.43, 0), (10.645, 0)], 1.36, y1)       # runs a little behind part B: the joints there are open
    o.poly(f, rect(4.15, 4.36, 1.36, y1), PC, -.04)
    b = .1; H = [rect(c-.5, c+.5, .3, .62) for c in C]      # cream base with a stone ledge and small barred openings
    o.poly(f, [(4.2, .0), (4.2, 1.33), (10.62, 1.33), (10.62, .0)], PC, b, holes=H)
    o.mould(f, [(4.2, 0), (10.62, 0)], [(b-.01, 1.29), (b+.03, 1.295), (b+.045, 1.31), (b+.045, 1.35), (-.12, 1.375)], SG, dens=.7)
    e = [4.2]+[q for c in C for q in (c-.52, c+.52)]+[10.6]
    for u, v in zip(e[::2], e[1::2]): o.mould(f, [(u, 0), (v, 0)], [(b-.02, 0), (b+.07, 0), (b+.07, .6), (b+.05, .64), (b+.0, .66), (b-.02, .66)], SG, dens=.8)
    for c, h in zip(C, H):
        o.mould(f, [(c-.52, 0), (c+.52, 0)], [(b+.07, 0), (b+.07, .27), (b+.05, .29), (b-.1, .3)], SG, caps=(False, False), dens=.7); o.box(f, c-.54, c+.54, .62, .7, b-.02, b+.08, SG, c=.01, back=False, bottom=True, dens=.6)
        reveal(o, f, h, b-.3, b, SG); o.poly(f, h, IB, b-.29, dens=.2)
        for i in range(7): x = c-.5+(i+.5)/7; o.box(f, x-.01, x+.01, .3, .62, b-.1, b-.08, IB, c=0, cell=(3, 5), top=False)

def part_b(o, f0):
    f = f0.frame(0, DB); y0, y1 = 1.8, 6.83; C = [12.165, 14.9, 17.635]
    for a, b in ((12.91, 13.65), (16.15, 16.89)): strip(o, f, a, b, y0, y1)
    jointed(o, f, [(10.6, -DB), (10.6, -.07), (10.78, -.07), (10.78, 0), (11.42, 0), (11.42, -.1)], y0, y1); jointed(o, f, [(18.38, -.1), (18.38, 0), (19.02, 0), (19.02, -.07), (19.2, -.07), (19.2, -DB)], y0, y1)     # corners with a step
    for i, (a, b) in enumerate(((11.42, 12.91), (13.65, 16.15), (16.89, 18.38))):
        c = C[i]; big = i == 1; hw = .84 if big else .36; df = -.12; ys = 4.72
        lu = seg(c, hw, ys, pi, 0, 16 if big else 12); lo = rect(c-hw-.01, c+hw+.01, 2.71, 4.33)
        field(o, f, a, b, y0, y1, [lu, lo], Y, Y, -.06, df)
        reveal(o, f, lu, df-.24, df, Y); lunette(o, f, c, hw, ys, df-.24, 9 if big else 5, WW, .028 if big else .024, .4 if big else .36)
        ring(o, f, c, hw, ys, df, .2 if big else .16, Y, 0)
        r = hw+(.36 if big else .27); t0 = .62                                                     # hood line above the arch with flat ends
        P = [(c-r*1.02, ys+r*math.sin(t0))]+[(c+r*math.cos(t), ys+r*math.sin(t)) for t in np.linspace(pi-t0-.12, t0+.12, 13)]+[(c+r*1.02, ys+r*math.sin(t0))]
        o.curve(f, P, [(-.03, df-.005), (-.022, df+.02), (.012, df+.028), (.03, df-.005)], Y, uv='par', ends=True, dens=.6)
        if big: shellkey(o, f, c, ys+hw-.02, ys+hw+.62, .46, df, True)
        else: shellkey(o, f, c, ys+hw-.02, ys+hw+.36, .25, df+.01)
        o.mould(f, [(a+.13, 0), (b-.13, 0)], [(df-.01, ys-.13), (df+.03, ys-.12), (df+.05, ys-.07), (df+.075, ys-.06), (df+.075, ys-.03), (df-.005, ys-.03)], Y, dens=.7)
        o.mould(f, [(a+.13, 0), (b-.13, 0)], [(df+.07, ys-.034), (df+.092, ys-.034), (df+.092, ys-.02), (df-.25, ys+.006)], ZN, dens=.5)
        reveal(o, f, lo, df-.26, df, Y); g = df-.26
        if big:
            X = [c-hw+.03, c-.6, c-.375, c-.125, c+.125, c+.375, c+.6, c+hw-.03]; casement(o, f, c-hw-.01, c+hw+.01, 2.71, 4.33, g, X, 3, WW, .05, .026, (c-.375, c+.375))
        else: casement(o, f, c-hw-.01, c+hw+.01, 2.71, 4.33, g, 3, 3)
        sill(o, f, c-hw-.12, c+hw+.12, 2.71, df, .15); mask(o, f, c, 2.54, df, .3 if big else .24, .33 if big else .27)
    base(o, f, 10.6, 19.2, [(12.165, .5, 1.27, .23), (14.9, .84, 1.27, .29), (17.635, .5, 1.27, .23)], .1, y0)

def part_c(o, f):
    y0, y1 = 1.8, 6.83; C = [20.265, 22.225]
    jointed(o, f, [(19.155, 0), (19.55, 0), (19.55, -.09)], y0, y1); strip(o, f, 20.98, 21.5, y0, y1); jointed(o, f, [(22.95, -.09), (22.95, 0), (S1, 0)], y0, y1)
    for (a, b), c in zip(((19.55, 20.98), (21.5, 22.95)), C):
        hw = .485; ys = 5.82; op = arch(c, hw, 3.5, ys, n=16); df = -.1
        field(o, f, a, b, y0, y1, [op], Y, Y, -.05, df, .1); reveal(o, f, op, df-.26, df, Y); tall_window(o, f, c, hw, 3.5, ys, df-.26)
        ring(o, f, c, hw, ys, df, .19, Y, .1); shellkey(o, f, c, ys+hw+.08, 6.77, .29, df+.02)
        o.mould(f, [(c-hw-.06, 0), (c+hw+.06, 0)], [(df-.01, 3.455), (df+.055, 3.455), (df+.055, 3.472), (df-.26, 3.51)], ZN, dens=.5)
        o.curve(f, [(a+.1, 3.25), (b-.1, 3.25)], [(-.03, df), (-.022, df+.012), (.018, df+.012), (.03, df)], Y, uv='par', dens=.6); mask(o, f, c, 3.24, df)
    base(o, f, 19.2, S1, [(20.265, .52, 1.27, .23), (22.225, .52, 1.27, .23)], .1, y0, ends_=(False, False))

def roofs(o, f):
    """zinc roofs behind the parapet, chimneys; seen only from far away"""
    b = rot(f, pi, 0, -9.); o.poly(b, rect(-23.6, -4.2, 0, TOP+.2), Y, .35, dens=.2); o.poly(f, [(-9.35, 0), (0, 0), (0, TOP+.2), (-.14, TOP+.2), (-9., 9.75), (-9.35, 9.75)], Y, 23.55, plane='dy', flip=True, dens=.2)
    o.tag = 'ends roof'; y = TOP+.2
    def slope(P, mat=ZN): o.grid(f, np.array(P, float), mat, dens=.25)
    slope([[(4.2, y, -.14), (4.2, 8.95, -4.9)], [(14.6, y, -.14), (14.6, 8.95, -4.9)]]); slope([[(4.2, 8.95, -4.9), (4.2, y, -9.4)], [(14.6, 8.95, -4.9), (14.6, y, -9.4)]])
    slope([[(14.6, y, -.14), (14.6, 8.95, -4.9)], [(19., y, -.14), (19., 9.75, -9.)]]); slope([[(19., y, -.14), (19., 9.75, -9.)], [(23.6, y, -.14), (23.6, 9.75, -9.)]])
    for i in range(30): s = 4.5+i*.63; k = np.clip((s-14.6)/4.4, 0, 1); a = np.array([s, y, -.14]); b = np.array([s, 8.95+.8*k, -4.9-4.1*k]); e = np.array([.018, 0, 0]); u = np.array([0, .04, 0]); o.grid(f, [[a-e, b-e], [a-e*.6+u, b-e*.6+u], [a+e*.6+u, b+e*.6+u], [a+e, b+e]], ZN, dens=.2, cell=(4, 14))
    for s, d in ((11.1, -4.2), (23.25, -8.4)): h = 9.75 if s < 20 else 10.7; o.box(f, s-.27, s+.27, 8.6, h, d-.35, d+.35, Y, c=.02, dens=.4); o.box(f, s-.32, s+.32, h, h+.1, d-.4, d+.4, SL, c=.02, dens=.4, bottom=True)

# ================================================================== PORTAL
WD_ = .40; AX = 1.0; PF = 1.62; EF = 1.30; AF = 1.42; HW = 4.2; PD = -9.      # wall, column axis, pedestal front, entablature front, attic front, half width, back
CS = (1.9, 3.6)

def fcolumn(o, f, s, d, y0, yr, y1, r=.33, rt=.285):
    """column: attic base, fluted lower part with a ring, smooth tapering shaft"""
    b = .45; o.mould(f, [(s-b, d+b), (s+b, d+b), (s+b, d-b), (s-b, d-b)], [(0, 1.83), (0, y0-.012), (-.012, y0)], SL, closed=True, top=y0)
    pr = [(.43, y0)]+prof(.40, y0, ('to', .105), n=3)[1:]+[(.37, y0+.115), (.352, y0+.14), (.365, y0+.165)]+prof(.355, y0+.17, ('to', .06), n=2)[1:]+[(.345, y0+.24), (r, y0+.27)]
    o.lathe(f, s, d, pr, SL, n=28, dens=.8)
    N = 20; fl = lambda a, y, R: R*(1-.075*np.clip(np.cos(N*a), 0, 1)**.45*((y > y0+.30) & (y < yr-.03)))
    o.lathe(f, s, d, [(r, y0+.27), (r, y0+.305), (r, y0+.335), (r*.995, yr-.06), (r*.995, yr-.028), (r*.995, yr)], SL, n=N*5, dens=.8, f=fl, ang=38)
    o.lathe(f, s, d, [(r*.99, yr-.005)]+prof(r+.006, yr, ('to', .055), n=2)[1:]+[(r*.985, yr+.06)]+[(r*.985+(rt-r*.985)*t**1.5, yr+.06+(y1-yr-.06)*t) for t in (.35, .7, 1.)], SL, n=28, dens=1.)

def h_fan(n=17, m=15, h=.09, lobes=7):
    """palmette: a fan of rounded lobes over a small knot"""
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, m), indexing='ij'); r = np.hypot(x, y); a = np.arctan2(y, x)
    c = np.abs(np.cos(a*lobes/2+(pi/2 if lobes % 2 == 0 else 0))); H = (.3+.7*c**.7)*(.45+.55*_sm(.1, .7, r))*(r < .86+.12*c)
    H = np.maximum(H, 1.05*np.sqrt(np.clip(1-(x/.24)**2-((y-.05)/.2)**2, 0, 1))); H[[0, -1]] = 0; H[:, -1] = 0
    return np.where(H > .1, H*h, -.02)

def leaf(o, F0, a, r, y0, h, k=1., w=.17, n=9):
    """acanthus leaf that follows the bell at angle a and curls over; two sided"""
    C = [(1.0, .0), (1.03, .2), (1.06, .42), (1.13, .64), (1.28, .84), (1.47, .95), (1.6, .9), (1.6, .8)]; W = (.7, 1., .93, 1.04, .9, .76, .48, .12); ca, sa = math.cos(a), math.sin(a); P = []
    for u in np.linspace(-1, 1, n):
        L = []; e = abs(u)
        for j, ((rr, yy), ww) in enumerate(zip(C, W)):
            x = u*ww*w; q = math.sqrt(max((r*rr*k)**2-(x*.9)**2, 1e-4))+(.026*math.exp(-(u/.2)**2)+.012*(1-math.cos(e*3*pi))*(1-e*.4))*(1 if j else .3); y = y0+h*(yy-.09*e*e*(1.4 if yy > .5 else .3)); L.append((q*sa+x*ca, y, q*ca-x*sa))
        P.append(L)
    P = np.array(P); o.grid(F0, P, SL, uv='par', dens=.35, cell=(9, 9), ang=65); B = P[::-1, 3:].copy(); B[:, :, 1] -= .008; B[:, :, 0] *= .985; B[:, :, 2] *= .985; o.grid(F0, B, SL, uv='par', dens=.25, cell=(9, 6), ang=65)

def capital2(o, f, s, d, y0, y1, r=.285, back=False):
    """composite capital: scallop between acanthus leaves, above them corner volutes with a palmette, concave abacus"""
    h = y1-y0; F0 = f.frame(s, d); ya = y0+.89*h
    o.lathe(f, s, d, prof(r+.014, y0, ('to', .05), n=2)+[(r, y0+.055), (r*1.03, y0+.3*h), (r*1.08, y0+.5*h), (r*1.2, y0+.7*h), (r*1.36, ya)], SL, n=20, dens=.5)
    o.lathe(f, s, d, [(r*1.07, y0+.475*h)]+prof(r*1.1, y0+.48*h, ('to', .05), n=2)[1:]+[(r*1.1, y0+.545*h)], SL, n=20, dens=.4)
    for q in (1, 3, 5, 7): leaf(o, F0, q*pi/4, r, y0+.055, .47*h)
    for k in (0, 1, 3):
        g = rot(F0, k*pi/2); e = r*1.2
        o.relief(g, -.155, y0+.085, .31, .33, h_shell(18, 15, .1), SL, r*.93, dens=.7)
        for q in (-1, 1):
            leaf(o, F0, k*pi/2+q*.43, r, y0+.055, .27*h, 1., .062, 5)
            R = .155; c = q*.285; yv = y0+.745*h; ev = .4
            o.disc(g, c, yv, [(R, ev-.13), (R, ev+.02), (R*.93, ev+.042), (R*.8, ev+.04), (R*.74, ev+.005), (R*.6, ev+.008), (R*.55, ev+.04), (R*.4, ev+.04), (R*.34, ev+.01), (R*.24, ev+.022), (R*.18, ev+.055), (0, ev+.06)], SL, n=16, dens=.7)
            o.curve(g, [(q*.27, y0+.905*h), (q*.13, y0+.86*h), (q*.075, y0+.74*h), (q*.05, y0+.6*h), (q*.1, y0+.535*h)][::q], [(-.03, e-.09), (-.022, e+.01), (0, e+.028), (.022, e+.01), (.03, e-.09)], SL, uv='par', dens=.4)
        o.relief(g, -.15, y0+.58*h, .3, .31*h, h_fan(), SL, e-.035, dens=.6)
    Q = []; w = .44; m = .34; c = .055
    for k in range(4):
        ca, sa = math.cos(k*pi/2), math.sin(k*pi/2)
        for x, z in ((-w+c, w), (-.24, m+.045), (-.1, m+.008), (.1, m+.008), (.24, m+.045), (w-c, w)): Q.append((s+x*ca+z*sa, d-x*sa+z*ca))
    o.mould(f, Q, [(-.05, ya-.012), (-.018, ya), (-.018, ya+.03), (.0, ya+.036), (.014, ya+.055), (.014, y1)], SL, closed=True, top=y1, bottom=ya-.012, dens=.6)
    for k in (0, 1, 3): o.relief(rot(F0, k*pi/2), -.085, ya-.05, .17, .15, h_rosette(10, .06, 6), SL, m+.006, dens=.5)

def h_swag(n=34, m=26, h=.085):
    """smooth garland from the cartouche (left edge) up to a bow with a hanging tassel (right edge)"""
    x, y = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m), indexing='ij'); u = np.clip(x/.87, 0, 1); e = np.sin(u*pi); c = .80+.08*u-.20*e; t = np.abs(y-c)/(.05+.05*e)
    H = np.sqrt(np.clip(1-t*t, 0, 1))*(.85+.15*np.cos((x*30+y*14)))*(x < .885)
    tw = .032+.05*np.clip((.75-y)/.6, 0, 1); H = np.maximum(H, np.sqrt(np.clip(1-((x-.885)/tw)**2, 0, 1))*(y > .1)*(y < .86)); H = np.maximum(H, np.sqrt(np.clip(1-((x-.885)/.075)**2-((y-.9)/.07)**2, 0, 1)))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0; return np.where(H > .15, H*h, -.02)

def h_carto(n=27, m=31, h=.2):
    """dark head piece over the arch: broad palmette, a knob, a ribbed tongue below"""
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); ax = np.abs(x); r = np.hypot(x, y+.12); a = np.arctan2(y+.12, x); c = np.abs(np.cos(a*4.5))
    H = np.where((a > -.15) & (a < pi+.15) | (a < -pi+.15), (.42+.4*c**.6)*(.7+.3*_sm(.2, .8, r))*(r < .86+.13*c), 0)
    w = .6-.22*np.clip(-(y+.1)/.8, 0, 1); H = np.maximum(H, np.where((y < .1) & (y > -.95), np.sqrt(np.clip(1-(x/w)**2, 0, 1))*(.72+.14*np.cos(x*22))*(1-.25*np.clip(-y-.5, 0, 1)), 0))
    H = np.maximum(H, (.62+.38*np.sqrt(np.clip(1-(x/.42)**2-((y-.12)/.34)**2, 0, 1)))*((x/.42)**2+((y-.12)/.34)**2 < 1)); H = np.maximum(H, .8*np.sqrt(np.clip(1-((ax-.62)/.2)**2-((y+.12)/.18)**2, 0, 1)))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0; return np.where(H > .12, H*h, -.02)

def portal(o, f):
    o.tag = 'portal'; w = f.frame(0, WD_); hw = 1.26; ys = 4.9; top = 7.72; A = arch(0, hw, 0, ys, n=24)
    side = {k: (arch(k*2.75, .25, 4.75, 6.12, n=10), rect(k*2.75-.26, k*2.75+.26, 2.0, 2.47)) for k in (-1, 1)}
    o.poly(w, [(-HW, 0), (-hw, 0)]+A[1:-1]+[(hw, 0), (HW, 0), (HW, top+.1), (-HW, top+.1)], PC, 0., holes=[q for k in side for q in side[k]])
    for k in (-1, 1):
        c = k*2.75; up, sq = side[k]
        reveal(o, w, up, -.3, 0, PC); o.curve(w, up, [(-.04, -.3), (-.04, -.26), (0, -.26)], IB, closed=True, uv='box', dens=.5)
        X = (c-.22, c, c+.22); Z = (4.78, 5.2, 5.66, 6.12)
        for u, v in zip(X, X[1:]):
            for a, b in zip(Z, Z[1:]): quad(o, w, rect(u, v, a, b), -.296)
        for a0, a1 in ((pi, pi/2), (pi/2, 0)): m = (a0+a1)/2; quad(o, w, [(c, 6.12), (c+.25*math.cos(a0), 6.12+.25*math.sin(a0)), (c+.27*math.cos(m), 6.12+.27*math.sin(m)), (c+.25*math.cos(a1), 6.12+.25*math.sin(a1))], -.297)
        bar(o, w, (c, 4.75), (c, 6.36), .03, -.3, -.265, IB)
        for y in Z[1:]: bar(o, w, (c-.25, y), (c+.25, y), .025, -.3, -.268, IB)
        ring(o, w, c, .25, 6.12, 0, .2, Y, .06, 12, .035); sill(o, w, c-.34, c+.34, 4.74, 0, .18); pendant(o, w, c, 4.54, 0)
        o.curve(w, rect(c-.4, c+.4, 2.62, 4.2), [(-.05, .0), (-.035, .02), (-.01, .02), (0, .0)], PC, closed=True, uv='par', dens=.6)
        reveal(o, w, sq, -.45, 0, SL); o.poly(w, sq, IB, -.44, dens=.2); o.curve(w, sq, [(0, -.005), (0, .02), (.05, .02), (.06, 0)], PC, closed=True, uv='box', dens=.5)
        for i in range(4): x = c-.26+.52*(i+.5)/4; o.box(w, x-.009, x+.009, 2., 2.47, -.12, -.1, IB, c=0, cell=(3, 5), top=False)
        for s in CS:            # pilasters behind the columns
            s *= k; a, b = s-.42, s+.42; pl = [(a, -.01), (a, .1), (b, .1), (b, -.01)]
            o.mould(w, pl, [(.05, 1.83), (.05, 2.1), (.03, 2.13), (.045, 2.17), (.02, 2.22), (0, 2.26), (0, 3.44), (.025, 3.45), (.03, 3.475), (.025, 3.5), (0, 3.51), (0, 6.86)], Y, caps=(False, False))
            o.mould(w, pl, [(.0, 6.86), (.02, 6.87), (.02, 6.91), (0, 6.93), (0, 7.55), (.06, 7.6), (.06, 7.72)], SL, caps=(False, False)); o.relief(w, s-.4, 6.95, .8, .62, h_acanth(16, 14, .1), SL, .1, dens=.5)
        C = [(4.02, 0), (4.02, .12), (HW+.05, .12), (HW+.05, -1.3)]; jointed(o, w, C if k > 0 else [(-x, d) for x, d in C[::-1]], 0, top, Y)
        a, b = sorted((k*hw, k*1.56)); banded(o, w, a, b, 0, 4.64, .1, Y, .39, .03, d0=-.01)          # jamb pier of the arch: jointed, turns into the reveal
        sd = rot(w, -k*pi/2, k*hw, 0); x = (-.1, .75) if k < 0 else (-.75, .1); banded(o, sd, x[0], x[1], 0, 4.64, 0., Y, .39, .03, d0=-.01)
        im = [(0, 4.62), (.015, 4.63), (.015, 4.7), (.03, 4.71)]+prof(.03, 4.71, ('ov', .05, .06), ('v', .03), ('h', .015), ('v', .06))[1:]+[(.0, 4.9)]
        o.mould(w, [(-1.56, 0), (-1.56, .1), (-hw, .1), (-hw, -.75)] if k < 0 else [(hw, -.75), (hw, .1), (1.56, .1), (1.56, 0)], im, Y, caps=(False, False))
        o.relief(w, .2 if k > 0 else -1.24, 5.98, 1.04, .76, h_swag() if k > 0 else h_swag()[::-1], SG, .0, dens=.8)
    for y in (6.84, 7.42):      # thin string courses on the wall
        for a, b in ((-1.48, 1.48), (2.32, 3.18), (-3.18, -2.32)): o.mould(w, [(a, 0), (b, 0)], [(-.005, y-.03), (.02, y-.025), (.03, y), (.02, y+.025), (-.005, y+.03)], PC, caps=(False, False), dens=.6)
    pr = [(0, -.02), (0, .06), (.09, .06), (.095, .085), (.19, .085), (.2, .115), (.24, .13), (.285, .13), (.3, .1), (.3, 0)]        # archivolt and cartouche
    o.curve(w, seg(0, hw, ys, pi, 0, 26), pr, Y, uv='par', ang=30, ends=True)
    o.relief(w, -.33, 6.18, .66, .74, h_carto(), SG, .1, dens=.9); o.slab(w, [(-.17, 6.2), (.17, 6.2), (.24, 6.55), (.24, 6.8), (-.24, 6.8), (-.24, 6.55)], -.01, .12, SG, c=.02)
    for k in (-1, 1):           # pedestals with the columns
        a, b = sorted((k*1.3, k*4.08)); pl = [(a, WD_-.05), (a, PF), (b, PF), (b, WD_-.05)]
        o.mould(f, pl, [(.05, 0), (.05, .5), (.035, .54), (.0, .565), (0, 1.42)]+prof(0, 1.42, ('l', .02, .015), ('v', .03), ('ov', .05, .05), ('v', .14), ('l', -.02, .02))[1:]+[(-.03, 1.83)], SL, caps=(False, False)); o.poly(f, [(a+.03, WD_-.05), (b-.03, WD_-.05), (b-.03, PF-.03), (a+.03, PF-.03)], SL, 1.83, plane='sd')
        for s in CS: fcolumn(o, f, k*s, AX, 2.04, 3.42, 6.86); capital2(o, f, k*s, AX, 6.86, top)
    # entablature: beam in front of the wall, frieze, consoles, corona
    q = HW; U = [(-q, PD), (-q, EF), (q, EF), (q, PD)]
    o.mould(f, U, [(0, top), (0, 7.9), (.022, 7.91), (.022, 8.0), (.045, 8.01), (.06, 8.045), (.06, 8.075), (.0, 8.09)], Y, caps=(False, False)); o.mould(f, U, [(0, 8.09), (0, 8.36)], PC, caps=(False, False))
    co = prof(0, 8.36, ('ov', .07, .07), ('v', .02), ('h', .02), ('v', .2))+[(.46, 8.65), (.46, 8.632), (.49, 8.632), (.49, 8.73), (.505, 8.74)]+prof(.505, 8.74, ('cy', .075, .08))[1:]+[(.58, 8.83)]
    o.mould(f, U, co, Y, caps=(False, False)); o.mould(f, U, [(.575, 8.81), (.605, 8.81), (.605, 8.845), (-.1, 8.89)], ZN, caps=(False, False), dens=.6)
    cof = [(-1.35, .55), (1.35, .55), (1.35, 1.12), (-1.35, 1.12)]; o.poly(f, [(-q, WD_), (q, WD_), (q, EF), (-q, EF)], Y, top, plane='sd', flip=True, holes=[cof])
    o.mould(f, cof, [(0, top), (.03, top+.03), (.03, top+.09)], PC, closed=True, dens=.5); o.poly(f, [(-1.33, .57), (1.33, .57), (1.33, 1.1), (-1.33, 1.1)], PC, top+.09, plane='sd', flip=True, dens=.5)
    g = f.frame(0, EF)
    for i in range(-6, 7): corbel(o, g, i*.595, .085, 8.38, 8.65, .33, .36)
    for k in (-1, 1):
        sd = rot(f, k*pi/2, k*q, EF)
        for i in range(9): corbel(o, sd, k*(.42+i*.595), .085, 8.38, 8.65, .33, .36)
        o.poly(f, [(PD, 0), (WD_, 0), (WD_, top+.1), (PD, top+.1)], Y, k*q, plane='dy', flip=k > 0)       # flanks of the block
    vent(o, g, 0, 8.13, 8.3, PC, .25)
    attic(o, f); passage(o, f)

def h_panel(n=32, m=36, h=.085):
    """two upright ovals, between them a bow with cords and a small mask"""
    x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); ax = np.abs(x); e = np.hypot((ax-.6)/.33, (y-.06)/.7); H = np.where(e < 1, .3, 0)+.22*np.exp(-((e-.93)/.09)**2)*(e < 1.02)
    H = np.maximum(H, .95*np.sqrt(np.clip(1-(ax/.26)**2-((y-.76)/.2)**2, 0, 1))); H = np.maximum(H, .75*np.sqrt(np.clip(1-((ax-.3)/.22)**2-((y-.84)/.12)**2, 0, 1))); H = np.maximum(H, .6*np.sqrt(np.clip(1-((ax-.09)/.07)**2, 0, 1))*(y > -.5)*(y < .7))
    q = np.hypot(x/.27, (y+.62)/.27); H = np.maximum(H, np.where(q < 1, np.sqrt(np.clip(1-q*q, 0, 1))+.3*np.exp(-(x/.07)**2-((y+.6)/.12)**2)-.3*np.exp(-((ax-.11)/.05)**2-((y+.55)/.05)**2), 0)); H = np.maximum(H, .55*np.exp(-((q-1.12)/.16)**2)*(y < -.5))
    H[[0, -1]] = 0; H[:, [0, -1]] = 0; return np.where(H > .1, H*h, -.02)

def attic(o, f):
    """stone attic: corner and inner piers, carved panels between, low middle part with a crest"""
    o.tag = 'attic'; y0, yp, yc = 8.86, 10.22, 10.5; a = f.frame(0, AF); n0 = len(o.p)
    def pier_(fr, s, d=0., w=.72, t=.55):
        h = w/2; o.mould(fr, [(s-h, d), (s+h, d), (s+h, d-t), (s-h, d-t)], [(.04, y0), (.04, y0+.13), (.015, y0+.17), (0, y0+.2), (0, yp-.04), (.02, yp-.03), (.02, yp), (.06, yp+.05), (.06, yp+.17), (.035, yp+.19), (-.02, yp+.2), (-.02, yc), (-.05, yc+.02)], SL, closed=True, top=yc+.02)
        o.curve(fr, rect(s-h+.09, s+h-.09, y0+.3, yp-.12), [(-.03, d), (-.022, d+.014), (-.008, d+.014), (0, d)], SL, closed=True, uv='par', dens=.5)
    def wall_(fr, s0, s1, d, y1, orn=True):
        o.mould(fr, [(s0, d), (s1, d)], [(.03, y0), (.03, y0+.13), (0, y0+.18), (0, y1-.08), (.03, y1-.07), (.04, y1), (-.3, y1+.02), (-.3, y0)], SL, caps=(False, False))
        if orn: c = (s0+s1)/2; w = min((s1-s0)*.42, .46); o.relief(fr, c-w, y0+.24, 2*w, y1-y0-.38, h_panel(), SL, d, dens=.8)
    for k in (-1, 1):
        for s in (1.98, 3.735): pier_(a, k*s)
        u = sorted((k*2.34, k*3.375)); wall_(a, u[0], u[1], -.13, 10.27)
        sd = rot(f, k*pi/2, k*(3.735+.36), AF)                     # flanks
        for s in (1.03, 8.2): pier_(sd, k*s)
        u = sorted((k*1.36, k*7.86)); wall_(sd, u[0], u[1], -.13, 9.62, False); o.box(sd, *sorted((k*.3, k*.7)), y0, 10.27, -.5, -.13, SL, c=.012, back=False)
        P = [(k*(1.62-.42*math.sin(t)), 9.98-.36*(1-math.cos(t))) for t in np.linspace(0, pi/2, 7)]      # ramp from the pier down to the low part
        o.slab(a, [(k*1.64, y0+.5), (k*1.64, 9.98)]+P[1:]+[(k*1.19, y0+.5)], -.38, -.12, SL, c=.015)
        o.disc(a, k*.6, 9.67, [(.09, -.38), (.09, -.08), (.075, -.06), (.055, -.08), (.03, -.05), (0, -.04)], SL, n=12, dens=.5); lamp_flood(o, f, k*.82, AF-.5, 10.0)
    wall_(a, -1.62, 1.62, -.13, 9.6, False)
    o.slab(a, [(-.62, 9.5), (-.56, 9.66), (-.42, 9.7), (-.32, 9.78), (.32, 9.78), (.42, 9.7), (.56, 9.66), (.62, 9.5)], -.4, -.09, SL, c=.02)
    o.disc(a, 0, 9.86, [(.35, -.38), (.35, -.07), (.325, -.045), (.29, -.045), (.27, -.075), (.225, -.08), (.2, -.05), (.16, -.045), (0, -.04)], SL, n=28, dens=.7); o.relief(a, -.17, 9.73, .34, .32, h_shell(16, 14, .1), SL, -.045, dens=.7); o.relief(a, -.3, 9.46, .6, .26, h_fan(17, 11, .09, 5)[:, ::-1], SL, -.095, dens=.7)
    DARK.append((n0, len(o.p))); P = [(-3.6, AF-.6), (3.6, AF-.6), (3.6, PD+.5), (-3.6, PD+.5)]; R_ = [(-0.01, -2.2), (.01, -2.2), (.01, -5.4), (-.01, -5.4)]     # sheet roof inside
    for i in range(4): p, q, r, s = P[i], P[(i+1) % 4], R_[(i+1) % 4], R_[i]; o.grid(f, [[(p[0], 9.05, p[1]), (s[0], 9.75, s[1])], [(q[0], 9.05, q[1]), (r[0], 9.75, r[1])]], ZN, dens=.2)

def lamp_flood(o, f, s, d, y, tilt=-.42):
    """small square LED flood on a stirrup"""
    p = f.map(np.array([[s, y, d]]))[0]; n = f.map(np.array([[s, y, d+1.]]))[0]-p; g = Tilt(p, n*math.cos(tilt)+np.array([0, math.sin(tilt), 0])); w, h = .16, .13
    o.mould(g, [(-w, .03), (w, .03), (w, -.07), (-w, -.07)], [(-.02, -h), (0, -h+.015), (0, h-.015), (-.02, h)], FB, closed=True, top=h, bottom=-h, dens=.4); o.poly(g, rect(-w+.02, w-.02, -h+.02, h-.02), FL, .034, dens=.4)
    q = f.frame(s, d)
    for e in (-w-.02, w+.02): o.box(q, e-.008, e+.008, y-.28, y+.02, -.02, .02, FB, c=0, bottom=True, cell=(3, 5))
    o.box(q, -w-.03, w+.03, y-.3, y-.28, -.02, .02, FB, c=0, bottom=True, cell=(6, 3)); o.lathe(q, 0, 0, [(.02, 9.55), (.02, y-.29)], FB, n=6, cell=(4, 5))

def passage(o, f):
    """barrel vaulted passage with transverse arches, iron gate, lantern and a closed gate at the park side"""
    o.tag = 'passage'; hw = 1.26; ys = 4.9; w = WD_; d1 = w-.75; d2 = -7.6; h2 = 1.42
    o.curve(f, seg(0, hw, ys, pi, 0, 24), [(0, d1), (0, w)], Y, uv='box', ang=30)
    V = seg(0, h2, ys, pi, 0, 24); o.curve(f, V, [(0, d2), (0, d1)], PC, uv='box', ang=30)
    for i in range(6): d = d1-.16-(d1-d2-.32)*i/5; o.curve(f, V, [(0, d-.17), (-.07, d-.17), (-.085, d-.155), (-.085, d+.155), (-.07, d+.17), (0, d+.17)], Y, uv='par', ang=30, dens=.7)
    o.box(f, -hw-.1, hw+.1, 4.7, 4.725, w-.62, w-.595, IB, c=0, bottom=True, cell=(12, 3))
    for k in (-1, 1):
        sd = rot(f, -k*pi/2, k*h2, 0); x = (-d1, -d2) if k < 0 else (d2, d1)
        o.poly(sd, rect(x[0], x[1], 0, ys), Y, 0., dens=.6); o.mould(sd, [(x[0], 0), (x[1], 0)], [(0, ys-.24), (.02, ys-.23), (.02, ys-.12), (.05, ys-.08), (.05, ys-.02), (0, ys)], Y, caps=(False, False), dens=.6)
        o.mould(sd, [(x[0], 0), (x[1], 0)], [(.05, 0), (.05, .5), (0, .54)], SG, caps=(False, False), dens=.6)
        L = x[1]-x[0]
        for i in range(6): c = x[0]+.16+(L-.32)*i/5; o.box(sd, c-.17, c+.17, .54, ys-.24, -.01, .085, Y, c=.015, back=False, top=False, dens=.6)
    b = f.frame(0, d2); q = arch(0, h2, 0, ys, n=24); glaze(o, b, q, 0, [-h2+.05, h2-.05], [3.3, 3.36, ys], top=(0, ys, h2-.03), fan=10, frame=.09, mat=IG); o.slab(b, rect(-h2+.02, h2-.02, .02, 3.3), -.03, .05, IG, c=.01)
    for k in (-1, 1):
        for y0, y1 in ((.2, 1.0), (1.15, 3.1)):
            for u in (.38, 1.02): o.slab(b, rect(k*u-.27, k*u+.27, y0, y1), .04, .08, IG, c=.025)
    gate(o, f.frame(0, WD_-.3)); lantern(o, f, 0, WD_-.25)

def gate(o, g):
    """two iron leaves: sheet backed bars below, wave shaped scroll work above"""
    hw = 1.24; yr = 2.05
    for x in (-hw, hw): o.box(g, x-.035, x+.035, 0, 2.5, -.035, .035, IG, c=.008)
    for k in (-1, 1):
        a, b = sorted((k*.02, k*(hw-.05)))
        for x in (a, b-.05): o.box(g, x, x+.05, .06, yr, -.025, .025, IG, c=.006)
        for y, h in ((.06, .06), (.36, .05), (1.92, .05), (yr-.05, .07)): o.box(g, a, b, y, y+h, -.022, .022, IG, c=.006, bottom=True)
        o.poly(g, rect(a, b, .1, .38), IG, .008); o.poly(rot(g, pi), rect(-b, -a, .1, .38), IG, .008, dens=.4)
        n = 10; X = [a+.05+(b-a-.1)*(i+.5)/n for i in range(n)]
        for x in X: o.lathe(g, x, 0, [(.013, .4), (.013, 1.0), (.022, 1.02), (.022, 1.06), (.013, 1.08), (.013, 1.93)], IG, n=6, cell=(6, 14))
        for x, x2 in zip(X, X[1:]): o.poly(g, rect(x+.02, x2-.02, .46, 1.88), ZN, -.018, dens=.4); o.poly(rot(g, pi), rect(-x2+.02, -x-.02, .46, 1.88), ZN, .022, dens=.3)
        T = np.linspace(0, 1, 13); top = lambda t: 2.33+.58*(3*t*t-2*t**3); C = [(k*(hw-.03-(hw-.05)*t), top(t)) for t in T]      # double curved top rail, volutes and stems below it
        o.curve(g, C if k < 0 else C[::-1], [(-.022, -.022), (-.022, .022), (.022, .022), (.022, -.022), (-.022, -.022)], IG, uv='box', dens=.5)
        for x, y, r, q, a0 in ((1.08, 2.19, .085, 1, 0), (.89, 2.21, .1, -1, pi), (.67, 2.27, .14, 1, 0), (.4, 2.33, .19, -1, pi), (.14, 2.24, .12, 1, -pi/2), (.15, 2.55, .15, -1, pi/2), (.36, 2.62, .085, 1, 0), (.6, 2.5, .07, -1, 0), (.8, 2.38, .055, 1, pi), (.53, 2.12, .05, -1, 0), (.25, 2.42, .05, 1, pi)):
            scroll(o, g, k*x, y, r, 0, q*k, a0 if k > 0 else pi-a0, IG, .024, 17, .013, 1.6); o.disc(g, k*x, y, [(r*.2, -.016), (r*.2, .016), (0, .026)], IG, n=8, cell=(5, 3))
        for i in range(9):
            t = (i+.5)/9; x = k*(hw-.03-(hw-.05)*t); y = top(t); o.box(g, x-.007, x+.007, yr+.02 if i % 2 else y, y+.02, -.007, .007, IG, c=0, cell=(3, 6), top=False); o.lathe(g, x, 0, [(.008, y+.02), (.018, y+.05), (.012, y+.09), (0, y+.2)], IG, n=5, cell=(5, 5))
    o.disc(g, 0, 2.66, [(.12, -.03), (.12, .03), (.09, .045), (.05, .04), (0, .06)], IG, n=14, dens=.4); o.box(g, -.06, .06, 1.05, 1.25, .02, .06, IG, c=.01)

def lantern(o, f, s, d):
    """hanging lamp under the arch"""
    q = f.frame(s, d); o.lathe(q, 0, 0, [(.012, 4.86), (.012, 6.12)], IB, n=5, cell=(4, 8)); o.lathe(q, 0, 0, [(0, 4.66), (.19, 4.63), (.2, 4.62), (.21, 4.63), (.12, 4.74), (.05, 4.8), (.04, 4.86), (0, 4.87)], IG, n=16, dens=.4)
    o.lathe(q, 0, 0, [(max(.0, .115*math.cos(a)), 4.56+.1*math.sin(a)) for a in np.linspace(-pi/2, .5, 7)], GL, n=12, cell=(8, 6))

def brickwork(o, f):
    """thermal end only: the pedestal on the Czigler side has lost its plaster and shows the brick"""
    P = []; rg = np.random.default_rng(3); y = .6; r = 0
    hole = sg.Polygon([(1.55, .98), (1.75, 1.34), (2.3, 1.44), (3.4, 1.44), (3.98, 1.4), (4.02, .75), (3.6, .62), (2.95, .66), (2.6, .82), (2.1, .74)]); pl = sg.box(1.32, .575, 4.07, 1.415).difference(hole)
    for g in (pl.geoms if hasattr(pl, 'geoms') else [pl]): o.slab(f, np.array(g.exterior.coords)[:-1], PF-.01, PF+.03, SL, c=.012)
    while y < 1.4:
        x = 1.32-(.13 if r % 2 else 0)
        while x < 4.05:
            L = .25 if rg.random() > .12 else .12; q = sg.box(x+.006, y+.006, x+L-.006, y+.07).intersection(hole)
            if q.area > .002 and q.geom_type == 'Polygon': P.append(np.array(q.exterior.coords)[:-1])
            x += L
        y += .076; r += 1
    o.blocks(f, P, PF+.014, BRK, c=.006)

# ================================================================== the higher block behind the corner of the court
BK = dict(s0=26.8, s1=41.8, dw=.3, de=-9.1, top=11.9)        # front (pool) face at d = .3, faces the light shaft at s0

def ventilator(o, f, s, d, y):
    """louvred roof ventilator with a pagoda roof and a tall spire"""
    F = f.frame(s, d); b = .68
    for k in range(4):
        g = rot(F, k*pi/2).frame(0, b)
        for x in (-b+.07, b-.07): o.box(g, x-.07, x+.07, y-.5, y+.98, -.14, .0, ZN, c=.012, back=False, dens=.4)
        o.box(g, -b+.1, b-.1, y+.84, y+.98, -.1, -.01, ZN, c=.01, back=False, bottom=True, dens=.4); o.box(g, -b+.1, b-.1, y-.5, y+.06, -.1, -.01, ZN, c=.01, back=False, dens=.4); o.poly(g, rect(-b+.1, b-.1, y+.05, y+.85), IB, -.12, dens=.2)
        for i in range(7): q = y+.1+i*.107; o.mould(g, [(-b+.13, 0), (b-.13, 0)], [(-.03, q-.018), (-.02, q-.02), (-.09, q+.06), (-.1, q+.058)], ZN, caps=(False, False), dens=.3)
        o.disc(g, 0, y+1.42, [(.3, -.62), (.3, -.18), (.26, -.15), (.2, -.16), (.17, -.2), (0, -.2)], ZN, n=12, dens=.4, a0=0, a1=pi)          # small round gables round the bulb
    q = .5; pl = [(-q, q), (q, q), (q, -q), (-q, -q)]
    o.mould(F, pl, [(.12, y+.95), (.2, y+.97), (.2, y+1.03), (.36, y+1.06), (.36, y+1.13), (.3, y+1.15), (.3, y+1.2), (.12, y+1.28), (.03, y+1.38), (.02, y+1.44), (-.12, y+1.5)], ZN, closed=True, top=y+1.5, bottom=y+.95, dens=.5)
    o.lathe(F, 0, 0, [(.42, y+1.48), (.42, y+1.55), (.34, y+1.66), (.22, y+1.88), (.12, y+2.12), (.075, y+2.26), (.11, y+2.3), (.11, y+2.36), (.06, y+2.4), (.055, y+2.62), (.085, y+2.65), (.085, y+2.7), (.05, y+2.73), (.035, y+3.5), (.06, y+3.52), (.06, y+3.58), (0, y+3.62)], ZN, n=12, dens=.4)

def corner_block(o, f):
    o.tag = 'ends block'; s0, s1, dw, de, top = (BK[k] for k in ('s0', 's1', 'dw', 'de', 'top')); y0 = 5.; fw = f.frame(0, dw); L = dw-de
    # pool face: jointed corners, strips with rain pipes
    jointed(o, f, [(s0, dw-1.5), (s0, dw), (s0+1.5, dw), (s0+1.5, dw-.07)], y0, top); jointed(o, f, [(s1-1.5, dw-.07), (s1-1.5, dw), (s1, dw), (s1, dw-1.5)], y0, top)
    for a in (s0+4.9, s1-5.5): strip(o, fw, a, a+.6, y0, top)
    for a, b in ((s0+1.5, s0+4.9), (s0+5.5, s1-5.5), (s1-4.9, s1-1.5)): o.poly(fw, rect(a, b, y0, top), Y, -.07); o.curve(fw, rect(a+.35, b-.35, y0+.4, top-.3), [(-.03, -.07), (-.02, -.05), (0, -.05), (.012, -.07)], Y, closed=True, uv='par', dens=.4)
    for a in (s0+4.65, s1-4.65): o.lathe(fw, a, .06, [(.05, y0), (.05, top+.05)], CU, n=8, dens=.4); o.lathe(fw, a, .06, [(.05, top+.05), (.09, top+.12), (.16, top+.3), (.16, top+.42)], CU, n=8, dens=.4)
    # face to the light shaft with the arched gable, plain far faces
    g = rot(f, -pi/2, s0, dw); jointed(o, f, [(s0, de), (s0, de+1.5), (s0+.07, de+1.5)][::1], y0, top); o.poly(g, rect(-L+1.5, -1.5, y0, top), Y, -.07)
    o.poly(f, [(de, y0), (dw-1.5, y0), (dw-1.5, top), (de, top)], Y, s1, plane='dy', flip=True, dens=.4); o.poly(rot(f, pi, 0, de), rect(-s1, -s0, y0, top), Y, 0., dens=.3)
    c = -4.62; hw = 3.45; yb = 9.1; rise = 2.05; R = (hw*hw+rise*rise)/(2*rise); yc = yb+rise-R; t0 = math.asin(hw/R)
    A = lambda r, n=22, t=t0: [(c+r*math.sin(q), yc+r*math.cos(q)) for q in np.linspace(-t, t, n+1)]
    o.curve(g, A(R), [(-.52, .28), (-.52, .66), (-.36, .68), (-.34, .74), (-.18, .76), (-.12, .84), (-.03, .9), (0, .9)], Y, uv='par', ang=30, ends=True); o.curve(g, A(R), [(-.01, .88), (-.01, .94), (.03, .94), (.03, -.08)], ZN, uv='par', ang=40, dens=.5)
    I = A(R-.5, 20, math.acos((yb-yc)/(R-.5))); o.poly(g, I, Y, .3); o.poly(g, [(c-hw, y0), (c+hw, y0), (c+hw, yb+.02), (c-hw, yb+.02)], Y, .3, dens=.5)
    for k in (-1, 1): a, b = sorted((c+k*(hw-.6), c+k*(hw+.1))); o.box(g, a, b, y0, yb+.05, -.08, .92, Y, c=.02, back=False, dens=.5)
    o.relief(g, c-.62, yb+.1, 1.24, 1.32, h_cartouche(24, 26, .28), Y, .3, dens=.7)
    for k in (-1, 1): H = h_garland(34, 14, .2); o.relief(g, c+k*1.35-.85, yb+.12, 1.7, .72, H if k > 0 else H[::-1], Y, .3, dens=.6)
    # cornice with flat blocks, box gutter
    pl = [(s0, dw), (s1, dw), (s1, de), (s0, de)]; t = top
    o.mould(f, pl, [(-.07, t-.28), (.03, t-.28), (.03, t-.2), (.05, t-.19), (.05, t-.12), (.09, t-.08), (.1, t), (.4, t+.02), (.4, t+.13), (.43, t+.14), (.5, t+.24), (.5, t+.27)], Y, closed=True, dens=.7)
    o.mould(f, pl, [(.44, t+.25), (.53, t+.25), (.55, t+.3), (.55, t+.5), (.52, t+.53), (.1, t+.56)], ZN, closed=True, dens=.6)
    for i in range(12): o.box(fw, s0+.75+i*1.227-.27, s0+.75+i*1.227+.27, t-.1, t+.03, .02, .36, Y, c=.012, back=False, bottom=True, top=False, dens=.5)
    for i in range(7): x = -.75-i*1.317; o.box(g, x-.27, x+.27, t-.1, t+.03, .02, .36, Y, c=.012, back=False, bottom=True, top=False, dens=.5)
    # hipped sheet roof with seams, chimneys, ventilators
    e = .12; E = [(s0-e, dw+e), (s1+e, dw+e), (s1+e, de-e), (s0-e, de-e)]; dr = (dw+de)/2; ra, rb = s0+4.2, s1-4.2; yr = 13.85; ye = t+.55; RR = [(ra, dr), (rb, dr), (rb, dr), (ra, dr)]
    for i in range(4): p, q, r, u = E[i], E[(i+1) % 4], RR[(i+1) % 4], RR[i]; o.grid(f, [[(p[0], ye, p[1]), (u[0], yr, u[1])], [(q[0], ye, q[1]), (r[0], yr, r[1])]], ZN, dens=.3)
    up = np.array([0, .045, 0])
    for i in range(24):
        x = s0+.3+i*(s1-s0-.6)/23; m = min(1., (x-s0+e)/(ra-s0+e), (s1+e-x)/(s1+e-rb)); a = np.array([x, ye, dw+e]); b = a+(np.array([x, yr, dr])-a)*m; w = np.array([.018, 0, 0]); o.grid(f, [[a-w, b-w], [a-w*.6+up, b-w*.6+up], [a+w*.6+up, b+w*.6+up], [a+w, b+w]], ZN, dens=.2, cell=(4, 14))
    for x in (s0+.95, s1-.95):
        for d in (dw-.95, de+.95):
            o.box(f, x-.52, x+.52, t+.3, 13.2, d-.5, d+.5, Y, c=.015, dens=.5); h = 13.2
            o.mould(f, [(x-.52, d+.5), (x+.52, d+.5), (x+.52, d-.5), (x-.52, d-.5)], [(0, h-.02), (.05, h), (.05, h+.06), (.09, h+.09), (.09, h+.16), (-.05, h+.2)], Y, closed=True, top=h+.2, dens=.5)
            for k in range(4): q = rot(f.frame(x, d), k*pi/2).frame(0, .5 if k % 2 == 0 else .52); o.curve(q, rect(-.36, .36, t+.72, h-.12), [(-.03, 0), (-.022, .018), (-.006, .018), (0, 0)], Y, closed=True, uv='par', dens=.4)
    for x in (s0+5., s1-4.1): ventilator(o, f, x, dr, 13.95)

# ================================================================== assembly
LIGHTS = []           # filled by build(): positions and aims of the lamps of this section (three.js metres)
def lights():
    L = []
    for sx, X, Z in ((-1, XL, ZL), (1, XT, ZT)):
        L.append(dict(kind='lantern', pos=[round(sx*(X-WD_+.25), 2), 4.7, round(Z, 2)], color=[1., .86, .66], note='hanging lamp under the portal arch, warm white, lit'))
        for k in (-1, 1): L.append(dict(kind='flood', pos=[round(sx*(X-AF+.5-.05), 2), 10.15, round(Z-k*.82, 2)], tgt=[round(sx*(X-26), 2), -1.3, round(Z-k*3., 2)], color=[1., .82, .55], half=55, note='LED flood on the portal attic, main light of the deck in front of the end wall'))
    return L

def leisure_only(o, f):
    g = f.frame(0, PF)
    for k in (-1, 1):
        c = k*2.69; q = rect(c-.27, c+.27, .24, .62); o.curve(g, q, [(0, .045), (0, .062), (.05, .062), (.06, .05)], SL, closed=True, uv='box', dens=.5); o.poly(g, q, IB, .056, dens=.3)
        for i in range(4): x = c-.27+.54*(i+.5)/4; o.box(g, x-.009, x+.009, .24, .62, .05, .075, IB, c=0, cell=(3, 5), top=False)

def h_flake(n=30, m=40, h=.013):
    r = np.random.default_rng(11); x, y = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, m), indexing='ij'); H = np.zeros_like(x)
    for i in range(16): a, b = r.uniform(-.7, .7), r.uniform(-.85, .85); H += np.exp(-((x-a)/r.uniform(.12, .34))**2-((y-b)/r.uniform(.1, .3))**2)*r.choice([1., 1., -.7])
    H = np.where(H+.25*np.sin(x*23+y*9)*np.sin(y*31-x*7) > .5, 1., 0.); H[[0, -1]] = 0; H[:, [0, -1]] = 0; return np.where(H > 0, h, -.004)

def lifted(y): return y+LIFT*np.clip(y/.5, 0, 1)

def mirrored(p, dark=False):
    """copy of a primitive for the thermal end: mirrored in x, texture coordinates not mirrored"""
    n = np.concatenate([[0], np.cumsum(p['sz'])]); idx = np.concatenate([np.arange(b-1, a-1, -1) for a, b in zip(n[:-1], n[1:])])
    q = dict(p); V = p['V'].copy(); V[:, 0] *= -1; W = p['W'].copy(); W[:, 0] = XT-XL-W[:, 0]; W[:, 2] += ZT-ZL; F = p['F'].copy(); F[:, 3:] *= np.array([-1, 1, 1, -1, 1, 1.]); F[:, :3] *= np.array([1., -1, -1])
    u = p['uv0'][idx].copy(); u[:, 0] *= -1; v = p['uv1'][idx].copy(); v[:, 0] *= -1
    q.update(V=V, W=W, F=F, L=p['L'][idx], uv0=u, uv1=v)
    if dark and p['mat'] == SL: q['mat'] = SG
    return q

def floor():
    """paving in front of the portals and through the passages, continuing the paving of the court (same texture coordinates)"""
    g = O['ground']; g.tag = 'portal floor'; W = Line(0, 0, 0, 1)
    for sx, X, Z in ((-1, XL, ZL), (1, XT, ZT)):
        q = lambda s, d: (sx*(X-d), Z-s); R4 = lambda s0, s1, d0, d1: [q(s0, d0), q(s1, d0), q(s1, d1), q(s0, d1)]; dg = WD_-.3
        HOLES.append(sg.Polygon(R4(-4.22, 4.22, -8., 2.8)))
        for P, m, y in ((R4(-4.22, 4.22, PF+.02, 2.8), 'cobble', 0.), (R4(-1.36, 1.36, dg+.22, PF+.02), 'cobble', 0.), (R4(-1.45, 1.45, -7.7, dg-.22), 'cobble', 0.)): g.poly(W, P, m, y, plane='sd')
        a = np.array(R4(-1.4, 1.4, dg-.22, dg+.22)); g.box(W, a[:, 0].min(), a[:, 0].max(), -.05, .018, a[:, 1].min(), a[:, 1].max(), 'granite', c=.006)

def build():
    DARK.clear(); LIGHTS.clear(); o = O['facade_ends']; n0 = len(o.p); L0 = Line(-XL, 0, 1, 0); o.tag = 'ends wing'
    part_a(o, L0); part_b(o, L0); part_c(o, L0); entablature(o, L0); roofs(o, L0); corner_block(o, L0); portal(o, L0)
    n1 = len(o.p); o.tag = 'ends brick'; brickwork(o, L0); o.relief(L0, 11.78, 5.58, .78, 1.12, h_flake(), PC, DB-.12, dens=.6); n2 = len(o.p); leisure_only(o, L0); new, extra, own = o.p[n0:n1], o.p[n1:n2], o.p[n2:]
    for p in new+extra+own: p['W'] = np.array(p['W'], float); p['W'][:, 1] = lifted(p['W'][:, 1]); p['W'][:, 2] += ZL
    dk = {i for a, b in DARK for i in range(a, b)}; o.p[n0:] = new+own+[mirrored(p, n0+i in dk) for i, p in enumerate(new)]+[mirrored(p) for p in extra]
    LIGHTS.extend(lights()); floor()
    for k in ('ends wing', 'ends roof', 'ends block', 'portal', 'attic', 'passage'): o.stat[k] = 2*o.stat.get(k, 0)
    for sx, X, Z in ((-1, XL, ZL), (1, XT, ZT)):          # colliders [x0,z0,x1,z1] of both ends
        for s0, s1, d0, d1 in ((4.2, S1, -2, .2), (10.55, 19.25, -2, DB+.2), (1.25, 4.13, -2, PF+.05), (-4.13, -1.25, -2, PF+.05), (-1.3, 1.3, -.5, WD_-.2), (-4.9, -4.1, -2, WD_+.15)):
            x = sorted((sx*(X-d0), sx*(X-d1))); COL['boxes'].append([round(x[0], 2), round(Z-s1, 2), round(x[1], 2), round(Z-s0, 2)])
