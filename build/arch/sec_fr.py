"""Francsek side (z > 0) of the Szechenyi courtyard, built 1926-27. Interface as described in arch.py: build() fills O['facade_francsek'] and
O['balustrade_terrace'], adds colliders to COL and paving cut-outs to HOLES.
Sources: positions from the aerial plan, heights from the photogrammetry scan (y above the deck), detail from the photographs and night panoramas.
Everything is modelled once for the -x half (s runs to the right for a viewer who looks towards +z, that is towards -x) and mirrored.
FLOORS: walkable levels [(y, [[x,z],...])], highest first. LIGHTS: lamps and lit rooms for the light bake. FOOTPRINT: shapely polygon without paving."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import os, sys
from common import *
import shapely.geometry as sg
from shapely.ops import unary_union

CR, IG, LG = 'plaster_cream', 'iron_green', 'glass_lamp'
LAY4 = json.load(open(ROOT+'/build/layout_v4.json'))
PL, SP = .5, 4.03                     # arcade platform and lower terrace; top of the capitals of the tall order
SLT, SLB = 2.95, 2.66                 # balcony slab
WT, CT, PT = 5.62, 6.02, 7.15         # wall top, cornice top, parapet top of the wings
TF, GF = 3.96, 5.91                   # upper terrace, gallery floor
UC, UX, UE = 7.78, 8.52, 9.25         # upper order: capital top, arch crown, cornice edge
FLOORS, LIGHTS, FOOTPRINT = [], [], None

AX = .5                               # the buildings are symmetric about x = 0.5 (scan), the pools about 0: everything is shifted at the end
WP = Arc(-26.73, -48.8, 76.8, .07206, False, 1.7)                                 # front of the long arcade, s = 0 at the centre block, columns at 6.8 + 3.4 k
_n = np.array([.574, -.819]); _T0 = np.array([-60.26, 19.0])
TP = Arc(*(_T0+_n*20.), 20., -.6112+4.33/20., False, 1.15)                       # front of the tower pavilion (slightly hollow), s = 0..8.66
OA = Arc(-56.53, 5.1, 13.7, -.577, False, .69)                                    # short arcade behind the tower, s = 0 at the tower .. 14.8 at the portal block

class fine:
    """with fine(o): the parts made inside are ornament for close views (goes to *_fine objects, not ray traced)"""
    def __init__(s, o): s.o = o
    def __enter__(s): s.n = len(s.o.p)
    def __exit__(s, *a):
        for p in s.o.p[s.n:]: p['fine'] = True

# ---------------- repeated pieces: one prototype each, placed many times (page: instanced props; bake and previews: real copies)
PROTO, PLACE = {}, []
HERE_ = os.path.dirname(os.path.abspath(__file__))+'/v3_fr/'
# In the assembly (arch.py) repeated pieces are left out of the walls and come as instanced props: v3_fr/fr_props.glb + fr_instances.json, made by v3_fr/fr_props.py, wired by
# pack4.sh through v3_fr/wire.py. Delete the file v3_fr/INSTANCED (or set FR_INST=0) to get everything as real geometry again; previews always show real copies.
INSTANCED = os.environ.get('FR_INST', '1' if os.path.exists(HERE_+'INSTANCED') and os.path.basename(sys.argv[0]) == 'arch.py' else '0') == '1'
class NoGlass(Obj):
    def emit(s, path, V, faces, mat, *a, **k):
        if mat != GW: Obj.emit(s, path, V, faces, mat, *a, **k)
class OnlyGlass:
    """passes on window panes only: they stay with the walls because every pane gets its own picture"""
    def __init__(s, o): s.o = o; s.p = []; s.tag = ''
    def emit(s, path, V, faces, mat, *a, **k):
        if mat == GW: s.o.emit(path, V, faces, mat, *a, **k)
for _k, _v in vars(Obj).items():
    if callable(_v) and not _k.startswith('__') and _k != 'emit': setattr(OnlyGlass, _k, _v)
class Moved:
    """Line, lifted by y and scaled"""
    ds = None
    def __init__(s, l, y=0., sc=1., sx=1.): s.l = l; s.y = y; s.k = np.array([sc*sx, sc, sc]); s.a = (y, sc, sx); s.basis = l.basis; s.frames = l.frames; s.o = l.o; s.n = l.n; s.t = l.t
    def map(s, V): W = s.l.map(np.asarray(V, float)*s.k); W[:, 1] += s.y; return W
    def frame(s, S=0., d=0.): return Moved(s.l.frame(S*s.k[0], d*s.k[2]), *s.a)
def put(o, name, fn, fr, s=0., d=0., y=0., sc=1., sx=1., glass=False):
    """places the piece `name`; fn(obj, frame) models it once around the origin, facing +z"""
    if name not in PROTO: p = NoGlass(name, 'p'); p.tag = name; PROTO[name] = p; fn(p, Line(0, 0, 0, 1))
    f = fr.frame(s, d); PLACE.append([name, f.o[0], y, f.o[1], math.atan2(f.n[0], f.n[1]), sc, sx, o])
    if glass: fn(OnlyGlass(o), Moved(f, y, sc, sx))
def expand(only=None):
    """copies of all placed pieces as real geometry"""
    for name, x, y, z, r, sc, sx, o in PLACE:
        if only and not only(name): continue
        c, k = math.cos(r), math.sin(r); R = np.array([[c, 0, -k], [0, 1, 0], [k, 0, c]])          # rows: images of +x, +y, +z
        for p in PROTO[name].p:
            q = dict(p); q['W'] = (p['W']*[sc*sx, sc, sc])@R+[x, y, z]; q['F'] = (p['F'].reshape(-1, 3, 3)@R).reshape(-1, 9); q['dens'] = p['dens']*.8; o.p.append(q); o.stat[name] = o.stat.get(name, 0)+int((p['sz']-2).sum())
def placements(): 
    D = {}
    for name, x, y, z, r, sc, sx, o in PLACE: D.setdefault(name, []).append([round(float(v), 4) for v in ([x, y, z, r, sc]+([sx] if abs(sx-1) > 1e-6 else []))])
    return D

# ================================================================== small tools
def mirror(o, first):
    """copies all parts from index first on to the other side (x -> -x)"""
    for p in list(o.p[first:]):
        sz = p['sz']; st = np.concatenate([[0], np.cumsum(sz)[:-1]]); idx = np.concatenate([np.arange(a+n-1, a-1, -1) for a, n in zip(st, sz)])
        q = dict(p); q['V'] = p['V']*[-1, 1, 1]; q['W'] = p['W']*[-1, 1, 1]; F = p['F'].reshape(-1, 3, 3).copy(); F[:, :, 0] *= -1; F[:, 0] *= -1; q['F'] = F.reshape(-1, 9)
        q['L'] = p['L'][idx]; q['uv0'] = p['uv0'][idx]*[-1, 1]; q['uv1'] = p['uv1'][idx]; o.p.append(q)
        k = 'mirrored'; o.stat[k] = o.stat.get(k, 0)+int((sz-2).sum())

def earch(c, a, y0, ys, b, n=24, p=2.12):
    """opening with a flattened (three-centred looking) head, clockwise from the lower left"""
    t = np.linspace(0, pi, n+1); X = -a*np.sign(np.cos(t))*np.abs(np.cos(t))**(2/p); Yy = b*np.abs(np.sin(t))**(2/p)
    P = [(c+x, ys+y) for x, y in zip(X, Yy)]
    return ([(c-a, y0)] if ys-y0 > 1e-6 else [])+P+([(c+a, y0)] if ys-y0 > 1e-6 else [])
def ehead(a, b, x, p=2.12): return b*max(0., 1-min(1., abs(x)/a)**p)**(1/p)

def sticks(o, path, S, mat=IG, dens=.5):
    """many upright bars as one part. S: (s, y0, y1, d, width in s, width in d)"""
    V, F, u0, u1 = [], [], [], []
    for i, (s, y0, y1, d, ws, wd) in enumerate(S):
        k0 = len(V); a, b = ws/2, wd/2; ring = [(s-a, d+b), (s+a, d+b), (s+a, d-b), (s-a, d-b)]
        V += [(x, y0, z) for x, z in ring]+[(x, y1, z) for x, z in ring]
        for k in range(4):
            j = (k+1) % 4; F.append([k0+k, k0+j, k0+4+j, k0+4+k]); w = wd if k % 2 else ws; u0 += [(0, y0), (w, y0), (w, y1), (0, y1)]; x = (i*4+k)*.02; u1 += [(x, 0), (x+.016, 0), (x+.016, .4), (x, .4)]
    if F: o.emit(path, np.array(V), F, mat, u0, u1, dens, 40., (min(len(S)*4, 236), 6))

def boxes(o, path, S, mat, dens=.5, cell=None):
    """many small plain boxes as one part. S: (s0,s1,y0,y1,d0,d1)"""
    V, F, u0, u1 = [], [], [], []
    for i, (s0, s1, y0, y1, d0, d1) in enumerate(S):
        k = len(V); V += [(s0, y0, d1), (s1, y0, d1), (s1, y1, d1), (s0, y1, d1), (s0, y0, d0), (s1, y0, d0), (s1, y1, d0), (s0, y1, d0)]
        for q, a, b in (((0, 1, 2, 3), s1-s0, y1-y0), ((1, 5, 6, 2), d1-d0, y1-y0), ((4, 0, 3, 7), d1-d0, y1-y0), ((3, 2, 6, 7), s1-s0, d1-d0), ((4, 5, 1, 0), s1-s0, d1-d0)):
            F.append([k+j for j in q]); u0 += [(s0, y0), (s0+a, y0), (s0+a, y0+b), (s0, y0+b)]; x = (len(F)-1)*.03; u1 += [(x, 0), (x+.024, 0), (x+.024, .1), (x, .1)]
    if F: o.emit(path, np.array(V), F, mat, u0, u1, dens, 30., cell or (min(len(S)*5, 236), 6))

def rrail(w, y0, y1): return [(-w/2, y0), (w/2, y0), (w/2, y1), (-w/2, y1), (-w/2, y0)]
def ribbon(o, f, pts, w, d, h=.012, mat=IG): o.curve(f, pts, [(-w/2, d), (0, d+h), (w/2, d)], mat, uv='box', dens=.4, cell=(max(4, len(pts)), 3))
def bez(a, b, c, e, n=7): t = np.linspace(0, 1, n)[:, None]; a, b, c, e = map(np.array, (a, b, c, e)); return ((1-t)**3*a+3*t*(1-t)**2*b+3*t*t*(1-t)*c+t**3*e).tolist()
def spiral(cx, cy, r, turns, a0, sgn=1, n=16, r1=.12): t = np.linspace(0, 1, n); a = a0+sgn*t*turns*2*pi; R = r*(1-t)+r*r1*t; return [(cx+q*math.cos(u), cy+q*math.sin(u)) for q, u in zip(R, a)]
def quads(o, f, Q, d, mat=GW):
    for q in Q: pane(o, f, q, d, mat)
def light(kind, path, s, y, d, note): LIGHTS.append((kind, path.map(np.array([[s, y, d]], float))[0].round(2).tolist(), note))

# ------------------------------------------------------------------ stone work
def shell(o, f, s, y, w=.42, h=.41, d=.0, mat=SG): put(o, 'fr_shell'+('_y' if mat == Y else ''), lambda p, g: shell_(p, g, 0, 0, .42, .41, 0., mat), f, s, d, y, h/.41)
def shell_(o, f, s, y, w=.42, h=.41, d=.0, mat=SG):
    """scallop keystone: seven ribs that spread upwards and curl out over a small scroll; base at height y"""
    with fine(o):
        for k in range(-3, 4):
            a = k*.36; L = h*(1.-.07*abs(k)); T = np.linspace(0, 1, 6); c, q = math.cos(a), math.sin(a); G = []
            for t in T:
                r = h*.1+L*.9*t; ww = (.02+.064*t)*w/.46*(1.-.25*max(0, (t-.85)/.15)); hh_ = .03+.07*t+.07*t**4; bx, by = s+q*r*w/h*.86, y+c*r
                G.append([(bx-c*ww, by+q*ww, d-.01)]+[(bx+c*ww*u, by-q*ww*u, d+.02+hh_*math.sqrt(max(0, 1-u*u))*.8+hh_*.35) for u in np.linspace(-1, 1, 5)]+[(bx+c*ww, by-q*ww, d-.01)])
            G.append([(p[0], p[1]-.01, d-.02) for p in G[-1]]); G = np.array(G); o.grid(f, G.transpose(1, 0, 2), mat, uv='box', dens=.7, ang=60)
    o.slab(f, [(s-w*.2, y-.02), (s+w*.2, y-.02), (s+w*.42, y+h*.72), (s-w*.42, y+h*.72)], d-.02, d+.05, mat, c=.015, dens=.7)
    o.mould(f, [(s-w*.2, 0), (s+w*.2, 0)], [(d, y-.12), (d+.1, y-.12), (d+.16, y-.06), (d+.16, y+.02), (d+.1, y+.08), (d, y+.1)], mat, dens=.6)

def console(o, f, s, y1, h=.42, d=0.): put(o, 'fr_bracket', lambda p, g: console_(p, g, 0, 0), f, s, d, y1, h/.42)
def console_(o, f, s, y1, h=.42, w=.27, out=.14, mat=SG):
    """small bracket with guttae above a column"""
    o.slab(f, [(s-w/2, y1-h*.72), (s+w/2, y1-h*.72), (s+w/2, y1-.07), (s-w/2, y1-.07)], -.02, out*.6, mat, c=.012, dens=.7)
    o.box(f, s-w*.62, s+w*.62, y1-.07, y1, -.02, out*.85, mat, c=.012, back=False, bottom=True, dens=.7)
    with fine(o):
      o.curve(f, spiral(s, y1-h*.38, w*.36, 1.5, .4), [(-.022, out*.6), (0, out*.6+.035), (.022, out*.6)], mat, uv='box', dens=.6, cell=(14, 3))
      boxes(o, f, [(s+k*w*.34-.025, s+k*w*.34+.025, y1-h, y1-h*.72, -.01, out*.42) for k in (-1, 0, 1)], mat)

def medallion(o, f, s, y, r=.2): put(o, 'fr_medal', lambda p, g: medallion_(p, g, 0, 0), f, s, 0., y, r/.2)
def medallion_(o, f, s, y, r=.2, mat=SG):
    o.disc(f, s, y, [(r, -.01), (r, .05), (r*.86, .07), (r*.76, .045), (0, .045)], mat, n=16, dens=.8)
    p = bez((s+r*.38, y+r*.36), (s+r*.1, y+r*.75), (s-r*.75, y+r*.45), (s, y), 7)+bez((s, y), (s+r*.75, y-r*.45), (s-r*.1, y-r*.75), (s-r*.38, y-r*.36), 7)[1:]
    with fine(o): o.curve(f, p, [(-.02, .045), (0, .075), (.02, .045)], mat, uv='box', dens=.6, cell=(12, 3))

def finial(o, f, s, d, y, k=1.): put(o, 'fr_finial', lambda p, g: finial_(p, g, 0, 0, 0), f, s, d, y, k)
def finial_(o, f, s, d, y, k=1., mat=SG):
    """stepped base with a closed bud, on every post of the roof balustrades"""
    o.lathe(f, s, d, [(r*k, y+h*k) for r, h in ((.165, -.01), (.165, .05), (.12, .08), (.09, .14), (.155, .2), (.165, .27), (.125, .37), (.055, .46), (0, .53))], mat, n=8, a0=pi/8, a1=pi/8+2*pi, dens=.5, ang=40)

DBL = [(.06, 0), (.06, .07), (.034, .11), (.066, .24), (.06, .34), (.034, .44), (.046, .5), (.034, .56), (.06, .66), (.066, .76), (.034, .89), (.06, .93), (.06, 1.)]
def turned(o, f, S, d, y0, h, k=1., n=6, mat=SL, pr=DBL):
    for s in S: put(o, 'fr_baluster', lambda p, g: p.lathe(g, 0, 0, [(r, t*.62) for r, t in DBL], SL, n=8, cell=(5, 8), a0=pi/8, a1=pi/8+2*pi), f.frame(s), 0., d, y0, h/.62, k*.62/h)

def ionic(o, f, s, d, y0, y1, r, sides=(0, 2), mat=SL):
    """capital of the tall order: necking, egg band, two scrolls and a small palmette on every visible face, moulded abacus"""
    h = y1-y0; o.lathe(f, s, d, [(r, y0-.01), (r*1.1, y0), (r*1.12, y0+.02), (r*1.02, y0+.04), (r*1.02, y0+h*.38), (r*1.16, y0+h*.5), (r*1.3, y0+h*.62), (r*1.36, y0+h*.74), (r*1.1, y0+h*.78)], mat, n=24, dens=.6)
    w = r*1.36
    for k in sides:
        g = rot(f, k*pi/2, s, d) if k else f.frame(s, d)
        for e in (-1, 1):
            c = e*w*.86; yv = y0+h*.5; R = h*.36
            o.disc(g, c, yv, [(R*.72, -.01), (R*.76, w*.3), (R*.9, w*.75), (R, w-.01), (R, w+.012), (R*.96, w+.03), (R*.88, w+.034), (R*.82, w+.01), (0, w+.01)], mat, n=20, dens=.6, cell=(20, 8))
            with fine(o): o.curve(g, spiral(c, yv, R*.8, 1.9, pi/2, e, 26, .1), [(-.019, w+.008), (-.008, w+.034), (.008, w+.034), (.019, w+.008)], mat, uv='box', dens=.6, cell=(24, 4), ang=60); o.disc(g, c, yv, [(R*.2, w+.01), (R*.17, w+.045), (0, w+.055)], mat, n=10, cell=(8, 3))
        o.relief(g, -w*.44, y0+h*.34, w*.88, h*.46, h_garland(20, 11, .07), mat, w*.86, dens=.6)
        with fine(o): boxes(o, g, [(t*w*.2-.018, t*w*.2+.018, y0+h*.7, y0+h*.79, w*.8, w+.03) for t in (-2, -1, 0, 1, 2)], mat)
    a = r*1.42; o.mould(f, [(s-a, d+a), (s+a, d+a), (s+a, d-a), (s-a, d-a)], [(-.05, y0+h*.78), (.0, y0+h*.82), (.0, y0+h*.88), (.03, y0+h*.92), (.03, y1), (-.02, y1+.004)], mat, closed=True, top=y1+.004, bottom=y0+h*.78, dens=.7)

def tall_column(o, f, s=0.): put(o, 'fr_column', tall_column_, f, s)
def tall_column_(o, f, s=0., d=-.25, y0=PL, y1=SP, r=.235):
    """free standing round column of the arcade: square plinth, attic base, tapering smooth shaft, ionic capital"""
    a = r*1.42; o.box(f, s-a, s+a, y0-.02, y0+.1, d-a, d+a, SL, c=.012)
    y = y0+.1; pr = [(r*1.36, y)]+prof(r*1.27, y, ('to', .075), n=3)[1:]+[(r*1.2, y+.085), (r*1.1, y+.11), (r*1.14, y+.125)]+prof(r*1.1, y+.13, ('to', .05), n=2)[1:]+[(r*1.05, y+.19), (r, y+.23)]
    yc = y1-.34
    for t in (.4, .75, 1.): pr.append((r*(1-.13*t**1.7), y+.23+(yc-y-.23)*t))
    o.lathe(f, s, d, pr, SL, n=28); ionic(o, f, s, d, yc, y1, r*.87)

# ------------------------------------------------------------------ glazing of the arcades
def lunette(o, f, c, a, b, y0, ys, d, X, mat=WW, gmat=GW):
    """arched window with upright lights; X = positions of the mullions relative to c. White band from y0 to ys below the glass"""
    A, B = a+.05, b+.05; out = earch(c, A, y0, ys, B, 24)
    o.curve(f, out, [(-.12, d), (-.12, d+.05), (-.05, d+.065), (0, d+.065)], mat, closed=True, uv='box', dens=.6)
    if ys-y0 > .05: o.slab(f, rect(c-A+.05, c+A-.05, y0+.02, ys+.03), d-.01, d+.055, mat, c=.01, dens=.6)
    E = [-A+.09]+list(X)+[A-.09]
    for i, x in enumerate(X): bar(o, f, (c+x, ys), (c+x, ys+ehead(A, B, x)-.03), .1 if abs(x) < .02 else .085, d, d+.06, mat)
    for x0, x1 in zip(E, E[1:]):
        h0, h1 = ehead(A, B, x0), ehead(A, B, x1); hm = ehead(A, B, (x0+x1)/2); e = max(0, hm-(h0+h1)/2)
        pane(o, f, [(c+x0, ys+.02), (c+x0, ys+h0+e), (c+x1, ys+h1+e), (c+x1, ys+.02)], d+.012, gmat)
        x0 += .05; x1 -= .05; q = [(c+x0, ys+.06), (c+x0, ys+max(.09, ehead(A, B, x0)-.13)), (c+(x0+x1)/2, ys+ehead(A, B, (x0+x1)/2)-.12), (c+x1, ys+max(.09, ehead(A, B, x1)-.13)), (c+x1, ys+.06)]
        o.curve(f, q, [(-.028, d+.012), (-.028, d+.035), (0, d+.035)], mat, closed=True, uv='box', dens=.4, cell=(10, 3))

def shopfront(o, f, c, hw, y0, y1, d, W, sill=.92, door=None, mat=WW):
    """white timber glazing of the ground floor: solid panels below, upright lights above. W = relative widths of the lights; door = index of door leaves"""
    n = len(W); m = .1; free = 2*hw-m*(n+1); k = free/sum(W); x = c-hw; head = .15; ys = y0+sill
    X = [x]; L = []
    for w in W: x += m; L.append((x, x+w*k)); x += w*k; X.append(x)
    o.box(f, c-hw, c+hw, y1-head, y1, d-.02, d+.06, mat, c=.01, back=False, bottom=True, top=False, dens=.6)
    o.box(f, c-hw, c+hw, y0, y0+.1, d-.02, d+.075, mat, c=.01, back=False, dens=.6)
    for i in range(n+1): xx = X[i]; bar(o, f, (xx+m/2, y0+.1), (xx+m/2, y1-head), m+.004, d, d+.06, mat)
    o.box(f, c-hw, c+hw, ys-.09, ys, d-.02, d+.055, mat, c=.008, back=False, bottom=True, dens=.6)
    for i, (a, b) in enumerate(L):
        o.poly(f, rect(a-.01, b+.01, y0+.09, ys-.08), mat, d+.012, dens=.6)
        o.slab(f, rect(a+.05, b-.05, y0+.17, ys-.16), d, d+.028, mat, c=.012, dens=.5)
        pane(o, f, rect(a, b, ys, y1-head), d+.012)
        o.curve(f, rect(a, b, ys, y1-head), [(-.028, d+.012), (-.028, d+.036), (0, d+.036)], mat, closed=True, uv='box', dens=.4, cell=(10, 3))
        if door is not None and i in np.atleast_1d(door):
            bar(o, f, (a, y1-head-.34), (b, y1-head-.34), .07, d+.01, d+.055, mat); o.box(f, b-.07, b-.045, y0+.98, y0+1.14, d+.05, d+.1, 'brass', c=0, cell=(4, 6))

def slab(o, f, c, hw, bow):
    """moulded slab of a balcony that bows out between two columns"""
    n = 12; T = np.linspace(-1, 1, n+1); A = [(c+hw*t, -.03+bow*(1-t*t)) for t in T]; yb, yt = SLB, SLT; pf = [(-.17, yb), (-.12, yb), (-.11, yb+.025)]+prof(-.11, yb+.025, ('ca', .11, yt-yb-.075), n=4)[1:]+[(.02, yt-.045), (.02, yt-.012), (.008, yt)]
    o.mould(f, [(c-hw-.012, -.03)]+A+[(c+hw+.012, -.03)], pf, Y, caps=(False, False), dens=.9)
    In = [(s, d-.165) for s, d in A]; o.poly(f, [(c-hw, -.5), (c+hw, -.5)]+In[::-1], Y, yb, plane='sd', flip=True, dens=.7); o.poly(f, [(c-hw, -.5), (c+hw, -.5)]+[(s, d+.008) for s, d in A][::-1], SG, yt, plane='sd', dens=.7)
    for q, fl in ((c-hw-.012, False), (c+hw+.012, True)): o.poly(f, [(-.52, yb)]+[(u-.03, v) for u, v in pf]+[(-.52, yt)], Y, q, plane='dy', flip=fl, dens=.4)
    o.poly(f, rect(c-hw-.02, c+hw+.02, yb-.02, yt+.02), WW, -.497, dens=.3)

def balcony(o, f, c, hw, bow=.42, trough=True, seed=0):
    """iron railing of a balcony with a palmette in the middle and a flower box"""
    n = 12; T = np.linspace(-1, 1, n+1); A = [(c+hw*t, -.03+bow*(1-t*t)) for t in T]; yb, yt = SLB, SLT
    R = [(s, d-.05) for s, d in A]
    for w, y0, y1 in ((.035, yt+.03, yt+.05), (.03, yt+.17, yt+.19), (.045, yt+.765, yt+.79)): o.mould(f, R, rrail(w, y0, y1), IG, caps=(False, False), dens=.4, cell=(24, 5))
    cu = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(R), axis=0).T))]); Lg = cu[-1]; m = int(Lg/.105); S = []; ring = []; d0 = -.03+bow-.05
    for i in range(m+1):
        x = Lg*(i+.5)/(m+1); s = float(np.interp(x, cu, [r[0] for r in R])); d = float(np.interp(x, cu, [r[1] for r in R]))
        if abs(s-c) < .3: continue
        S.append((s, yt, yt+.77, d, .014, .014))
        if i % 3 == 1: ring += [(s-.016, s+.016, yt+v, yt+v+.022, d-.016, d+.016) for v in (.3, .46, .62)]
    for x in (-.28, .28): S.append((c+x, yt, yt+.77, d0-bow*(.28/hw)**2, .022, .022))
    S.append((c, yt+.19, yt+.76, d0, .014, .014)); sticks(o, f, S)
    with fine(o): boxes(o, f, ring, IG)
    with fine(o):
     for e in (-1, 1):
        for P in (bez((c, yt+.3), (c+e*.02, yt+.55), (c+e*.1, yt+.68), (c+e*.2, yt+.74)), bez((c, yt+.3), (c+e*.05, yt+.5), (c+e*.16, yt+.58), (c+e*.25, yt+.6)), bez((c, yt+.3), (c+e*.07, yt+.42), (c+e*.17, yt+.5), (c+e*.24, yt+.4), 6),
                  spiral(c+e*.1, yt+.24, .055, 1.1, pi/2, -e, 10, .2), bez((c+e*.03, yt+.19), (c+e*.12, yt+.3), (c+e*.22, yt+.3), (c+e*.25, yt+.2), 6)): ribbon(o, f, P, .016, d0)
    if trough:
        B = [(s, d+.035) for (s, d), t in zip(A, T) if abs(t) < .84]; B = [(B[0][0]-.02, B[0][1])]+B+[(B[-1][0]+.02, B[-1][1])]
        o.mould(f, B, [(-.085, yt+.755), (.075, yt+.755), (.09, yt+.93), (.1, yt+.93), (.1, yt+.95), (-.1, yt+.95), (-.085, yt+.76)], IG, caps=(True, True), dens=.5, cell=(20, 6))
        rg = np.random.default_rng(seed+int(abs(c)*7)); V, F, uv = [], [], []
        for i in range(60):
            t = rg.uniform(-.8, .8); s, d = c+hw*t, -.03+bow*(1-t*t)+.035+rg.uniform(-.07, .09); y = yt+.93; h = rg.uniform(.05, .17); a = rg.uniform(0, 6.28); w = rg.uniform(.02, .05); dx, dz = math.cos(a)*w, math.sin(a)*w; lx, lz = rg.uniform(-.06, .06), rg.uniform(-.04, .08)
            k = len(V); V += [(s-dx, y, d-dz), (s+dx, y, d+dz), (s+lx+dx*.3, y+h, d+lz+dz*.3)]*2; F += [[k, k+1, k+2], [k+4, k+3, k+5]]; uv += [(0, 0), (.05, 0), (.02, h), (.05, 0), (0, 0), (.02, h)]
        with fine(o): o.emit(f, np.array(V), F, IG, uv, uv, .4, 30., (8, 8))

# ------------------------------------------------------------------ one bay
RING = [(0, 0), (0, .022), (.05, .03), (.055, .045), (.13, .05), (.135, .07), (.2, .075), (.215, .055), (.215, 0)]
def bay(o, path, c, a, b, sl, sr, seed=0, wall=Y, top=WT, kind=None, door=False, key=True, ring=RING, kmat=SG):
    """two storeys behind one arch. c = axis, a/b = half width and rise of the arch, sl..sr = wall front that belongs to the bay.
    kind = (name, model half width, mullions, widths of the ground floor lights, bow of the balcony): the joinery is one piece per kind"""
    ys = SP+.08; f = path.frame(c); D = -.5; P = earch(c, a, SP, ys, b); nm, a0, X, W, bow = kind; sx = a/a0
    o.poly(path, [(sl, SP)]+P+[(sr, SP), (sr, top), (sl, top)], wall, 0.)
    o.curve(path, P, [(0, D-.02), (0, 0)], Y, uv='box', ang=30)
    o.curve(path, earch(c, a, ys-.02, ys, b), ring, Y, uv='par', ang=30, ends=True)
    if key: shell(o, f, 0, SP+.08+b+.1, mat=kmat)
    def upper(p, g):
        lunette(p, g, 0, a0, b, SLT+.94, ys+.04, D, X); p.poly(g, rect(-a0-.02, a0+.02, SLT-.05, SLT+.96), WW, D+.005, dens=.6)          # white wall behind the balcony with three sunk fields
        for i in range(3): x0 = -a0+.06+i*(2*a0-.06)/3; p.slab(g, rect(x0, x0+(2*a0-.06)/3-.06, SLT+.1, SLT+.86), D, D+.028, WW, c=.015, dens=.5)
    put(o, 'fr_window_'+nm, upper, f, sx=sx, glass=True)
    put(o, 'fr_front_'+nm+('_door' if door else ''), lambda p, g: shopfront(p, g, 0, a0, PL, SLB+.02, D, W, .92, (1, 2) if door and len(W) == 4 else 1 if len(W) == 3 else None), f, sx=sx, glass=True)
    slab(o, f, 0, a, bow); put(o, 'fr_balcony_'+nm, lambda p, g: balcony(p, g, 0, a0, bow), f, sx=sx)
KA = ('a', 1.45, (-.72, 0, .72), (1., .42, .42, 1.), .42); KB = ('b', .87, (-.44, 0, .44), (.9, 1.1, 1.1, .9), .36); KC = ('c', 1.1, (-.55, 0, .55), (1., .55, .55, 1.), .36); KD = ('d', .87, (-.44, 0, .44), (.62, 1.7, .9), .36)

def strip(o, path, s0, s1, y0, y1, d0=-.5, mat=Y):
    """plaster strip behind a column: between the glazing of two bays"""
    o.poly(path, rect(s0, s1, y0, y1), mat, d0+.07, dens=.5)
    for s, fl in ((s0, False), (s1, True)): o.poly(path, [(d0-.02, y0), (d0+.07, y0), (d0+.07, y1), (d0-.02, y1)], mat, s, plane='dy', flip=fl, dens=.3)
def under(o, path, s0, s1, y=SP, d0=-.52): o.poly(path, [(s0, d0), (s1, d0), (s1, 0), (s0, 0)], Y, y, plane='sd', flip=True, dens=.5)

def pier_wall(o, path, s0, s1, med=True):
    """masonry pier of banded plaster between a normal and a narrow bay"""
    banded(o, path, s0, s1, PL+.34, SP-.12, 0., Y, pitch=.37, d0=-.52); pl = [(s0, -.5), (s0, 0), (s1, 0), (s1, -.5)]
    o.mould(path, pl, [(.05, PL-.02), (.05, PL+.28), (.02, PL+.32), (0, PL+.35)], SG, caps=(False, False), dens=.8)
    o.mould(path, pl, [(0, SP-.13), (.025, SP-.12), (.025, SP-.06), (.045, SP-.04), (.045, SP+.01), (0, SP+.02)], Y, caps=(False, False), dens=.8)
    if med: medallion(o, path.frame((s0+s1)/2), 0, SP+1.02)

def wing_cornice(o, path, s0, s1, caps=(False, False)):
    y = WT; o.mould(path, [(s0, 0), (s1, 0)], [(0, y-.02), (.035, y), (.035, y+.05), (.055, y+.06)]+prof(.055, y+.06, ('ca', .17, .1), n=4)[1:]+[(.3, y+.165), (.3, y+.15), (.33, y+.15), (.33, y+.29), (.35, y+.3)]+prof(.35, y+.3, ('ov', .05, .06), n=2)[1:]+[(.405, y+.365)], Y, caps=caps)
    o.mould(path, [(s0, 0), (s1, 0)], [(.39, y+.355), (.425, y+.36), (.43, y+.395), (.405, y+.4), (.0, y+.44), (-.5, y+.45)], ZN, caps=(False, False), dens=.6)

def parapet(o, path, M, y0=CT+.03, solid=(), clock=None, w=.5, ends=(True, True)):
    """roof balustrade: M = post axes; field i lies between post i and i+1; solid = indices of closed yellow fields"""
    y1, y2, y3 = y0+.33, y0+.95, PT; d = -.25; a, b = M[0], M[-1]
    for q in ([(a, d+.17), (b, d+.17)],):               # the side towards the roof cannot be seen from the court
        o.mould(path, q, [(.02, y0-.03), (.02, y1-.06), (.0, y1-.02), (-.03, y1)], SG, caps=(False, False), dens=.8)
        o.mould(path, q, [(-.04, y2), (.0, y2+.01), (.0, y2+.04), (.03, y2+.06), (.03, y3-.03), (.0, y3)], SG, caps=(False, False), dens=.8)
    for yy, h, fl, dn in ((y3, .17, False, .7), (y1, .14, False, .5), (y2, .13, True, .5)): o.poly(path, [(a, d-h), (b, d-h), (b, d+h), (a, d+h)], SG, yy, plane='sd', flip=fl, dens=dn)
    for i, s in enumerate(M):
        if (i == 0 and not ends[0]) or (i == len(M)-1 and not ends[1]): continue
        f = path.frame(s); o.box(f, -w/2, w/2, y1-.01, y2+.02, d-.19, d+.2, Y, c=.012, top=False); o.box(f, -w/2-.03, w/2+.03, y0-.03, y1, d-.21, d+.22, SG, c=.015)
        o.mould(f, [(-w/2, d+.2), (w/2, d+.2), (w/2, d-.19), (-w/2, d-.19)], [(0, y2-.01), (.03, y2+.03), (.03, y2+.06), (.06, y2+.09), (.06, y3), (.0, y3+.05), (-.08, y3+.1)], SG, closed=True, top=y3+.1, dens=.8); finial(o, f, 0, d, y3+.1, .95)
    for i, (s0, s1) in enumerate(zip(M, M[1:])):
        s0 += w/2; s1 -= w/2
        if i in solid:
            o.poly(path, rect(s0, s1, y1-.01, y2+.01), Y, d+.12); f = path.frame((s0+s1)/2)
            o.curve(path, rect(s0+.12, s1-.12, y1+.08, y2-.08), [(-.03, d+.12), (-.03, d+.135), (0, d+.135), (0, d+.12)], Y, closed=True, uv='box', dens=.6)
            if clock == i: roof_clock(o, f, y0)
        else: m = max(1, int(round((s1-s0)/.32))); turned(o, path, [s0+(j+.5)*(s1-s0)/m for j in range(m)], d, y1, y2-y1)

def roof_clock(o, f, y): put(o, 'fr_clock', lambda p, g: roof_clock_(p, g, 0), f, y=y)
def roof_clock_(o, f, y):
    """square clock in an iron case that hangs in front of the closed parapet"""
    w = .39; yc = y+.52; o.box(f, -w, w, yc-w, yc+w, -.12, .12, IB, c=.02, bottom=True, dens=.8); o.poly(f, rect(-w+.05, w-.05, yc-w+.05, yc+w-.05), WW, .124)
    o.disc(f, 0, yc, [(.31, .124), (.31, .136), (.29, .138), (.285, .128)], IB, n=28, dens=.6)
    for k in range(12): a = pi/6*k; r0, r1 = (.21, .265) if k % 3 else (.19, .265); bar(o, f, (r0*math.sin(a), yc+r0*math.cos(a)), (r1*math.sin(a), yc+r1*math.cos(a)), .018, .12, .132, IB)
    for a, l, w_ in ((-1.18, .15, .022), (2.2, .24, .015)): bar(o, f, (0, yc), (l*math.sin(a), yc+l*math.cos(a)), w_, .12, .143, IB)
    for e in (-.2, .2): o.box(f, e-.012, e+.012, yc+w-.02, yc+w+.33, -.05, -.025, IB, c=0, cell=(3, 5))

def bench_wall(o, f, hw=1.28):
    """stone parapet between the columns: seat on the deck side, row of upright ovals, scrolled ends, gabled caps"""
    ys, y1 = .46, 1.43; d1 = .05; d0 = -.33
    o.box(f, -hw-.14, hw+.14, -.02, ys-.09, d0, d1+.14, SG, c=.02, top=False)
    o.mould(f, [(-hw-.14, d0), (-hw-.14, d1+.17), (hw+.14, d1+.17), (hw+.14, d0)], [(-.02, ys-.1), (.03, ys-.085), (.05, ys-.05), (.05, ys-.02), (.02, ys)], SL, caps=(False, False)); o.poly(f, [(-hw-.16, d0), (hw+.16, d0), (hw+.16, d1+.19), (-hw-.16, d1+.19)], SL, ys, plane='sd')
    H = [[(x+.115*math.cos(t), ys+.5+.21*math.sin(t)) for t in np.linspace(2*pi, 0, 15)[:-1]] for x in (-.63, -.21, .21, .63)]
    o.poly(f, rect(-hw+.12, hw-.12, ys, y1-.13), SL, d1, holes=H)
    for q in H: o.curve(f, q, [(0, d1-.1), (0, d1-.01), (.012, d1+.012), (.03, d1+.012), (.035, d1)], SL, closed=True, uv='box', dens=.6, ang=40); o.poly(f, q, SG, d1-.1, dens=.3)
    g = rot(f, pi); o.poly(g, rect(-hw, hw, PL, y1-.13), SL, -d0-.02, dens=.5)
    for e in (-1, 1):
        s0, s1 = sorted((e*(hw-.14), e*(hw+.02))); o.box(f, s0, s1, ys, y1-.1, d0+.02, d1+.05, SL, c=.015, top=False)
        o.disc(f, e*(hw-.02), ys+.17, [(.15, d1+.02), (.15, d1+.09), (.12, d1+.11), (.1, d1+.08), (0, d1+.09)], SL, n=14, dens=.6); o.curve(f, spiral(e*(hw-.02), ys+.17, .105, 1.4, pi/2, e, 12), [(-.014, d1+.08), (0, d1+.115), (.014, d1+.08)], SL, uv='box', dens=.6, cell=(12, 3))
        x = e*.96; o.slab(f, [(x-.13, y1-.01), (x+.13, y1-.01), (x+.1, y1+.1), (x, y1+.17), (x-.1, y1+.1)], d0+.04, d1+.06, SL, c=.012); o.disc(f, x, y1+.075, [(.05, d1+.05), (.05, d1+.085), (0, d1+.095)], SL, n=8, cell=(6, 4))
    o.mould(f, [(-hw-.02, d0+.02), (-hw-.02, d1), (hw+.02, d1), (hw+.02, d0+.02)], [(0, y1-.15), (.03, y1-.13), (.03, y1-.1), (.08, y1-.07), (.09, y1-.03), (.05, y1)], SL, caps=(False, False)); o.poly(f, [(-hw-.07, d0), (hw+.07, d0), (hw+.07, d1+.05), (-hw-.07, d1+.05)], SL, y1, plane='sd')
    o.mould(f, [(hw+.02, d0+.02), (-hw-.02, d0+.02)], [(0, y1-.15), (.03, y1-.08), (.02, y1)], SL, caps=(False, False), dens=.5)

# ================================================================== WINGS
def wing(o):
    o.tag = 'fr wing'; path = WP; a, b = 1.45, 1.0; C = [6.8+3.4*k for k in range(8)]; P1, P10 = (2.58, 3.65), (33.75, 34.75)
    # bay beside the centre block (its ground floor hides behind the porch), nine bays, narrow bay at the tower
    bays = [(5.1, 1.45, sum(P1)/2, C[0], 'd')]+[(c+1.7, a, c, c+3.4, None) for c in C[:-1]]+[(C[-1]+1.7, a, C[-1], sum(P10)/2, 'd')]+[(35.6, .85, sum(P10)/2, 37.3, 'n')]
    corner_bay(o, path, 1.2, 1.38, b, -.15, sum(P1)/2)
    for i, (c, a_, sl, sr, k) in enumerate(bays):
        nar = k == 'n'; bay(o, path, c, a_, .86 if nar else b, sl, sr, seed=i, kind=KB if nar else KA, door=k == 'd')
        if k is None: put(o, 'fr_bench', bench_wall, path.frame(c))
        light('room', path, c, 1.9, -1.2, 'ground floor, warm white behind the glazing'); light('room', path, c, 4.7, -1.2, 'upper cabins, neutral white, weaker')
    for s in C: tall_column(o, path.frame(s)); strip(o, path, s-.27, s+.27, PL, SP+.1); under(o, path, s-.25, s+.25); console(o, path.frame(s), 0, 5.6)
    pier_wall(o, path, *P10); pier_wall(o, path, *P1); under(o, path, 36.45, 37.3); strip(o, path, 36.45, 37.4, PL, SP+.1)
    o.mould(path, [(6.4, 0), (31.05, 0)], [(.14, -.03), (.14, PL-.07), (.17, PL-.05), (.17, PL-.015), (.15, PL), (-.6, PL)], SG, caps=(True, True))
    o.poly(path, [(3.3, -.56), (6.6, -.56), (6.6, .03), (3.3, .03)], GR, PL, plane='sd')
    wing_cornice(o, path, -.2, 37.5); parapet(o, path, [-.1, 3.12]+C+[34.22, 37.3], solid=(4, 5, 6), clock=5, ends=(False, False))
    putti(o, path.frame(.35, -.25), PT)
    S = np.linspace(-1., 38., 14); o.grid(path, np.array([[(s, CT+.06, -9.2), (s, CT+.06, -.05)] for s in S])[::-1], ZN, dens=.25)      # flat roof, outer parapet, three tall vases
    o.grid(path, np.array([[(s, CT, -8.9), (s, PT, -8.9), (s, PT+.02, -9.2)] for s in S]), Y, dens=.25)
    for s in (3.4, 7.2, 11.): f = path.frame(s, -9.0); o.box(f, -.3, .3, CT, PT+.25, -.3, .3, SG, c=.02, dens=.5); put(o, 'fr_vase', lambda p, g: vase(p, g, 0, 0, 0, 1.35, 12, SG), f, y=PT+.25)

def corner_bay(o, path, c, a, b, sl, sr):
    """first bay beside the centre block: arched window above the flat roof of a small porch with a glazed door in its outer side"""
    ys = SP+.08; f = path.frame(c); D = -.5; P = [(c-a, SLT-.1)]+earch(c, a, SP, ys, b)+[(c+a, SLT-.1)]
    o.poly(path, [(sl, SLT-.1)]+P+[(sr, SLT-.1), (sr, WT), (sl, WT)], Y, 0.); o.curve(path, P, [(0, D-.02), (0, 0)], Y, uv='box', ang=30)
    o.curve(path, earch(c, a, ys-.02, ys, b), RING, Y, uv='par', ang=30, ends=True); shell(o, f, 0, ys+b+.1)
    lunette(o, f, 0, a, b, SLT+.94, ys+.04, D, (-.7, 0, .7)); o.poly(f, rect(-a-.02, a+.02, SLT-.05, SLT+.96), WW, D+.005, dens=.6)
    light('room', path, c, 4.7, -1.2, 'corner room, warm white, bright')
    x1, z0, zw = -24.45, 26.05, 28.3; sd = Line(x1, 0, -1, 0); fr = Line(0, z0, 0, -1); dr = (26.45, 27.75)          # porch x -24.45..-20.9, z 26.05..wall; sd looks to -x with s = z
    o.poly(sd, [(z0, PL), (dr[0], PL), (dr[0], 2.72), (dr[1], 2.72), (dr[1], PL), (zw+.1, PL), (zw+.1, SLT-.18), (z0, SLT-.18)], Y, 0.); o.curve(sd, [(dr[0], PL), (dr[0], 2.72), (dr[1], 2.72), (dr[1], PL)], [(0, -.14), (0, 0)], Y, uv='box')
    banded(o, sd, z0, dr[0]-.06, PL+.3, 2.7, .02, Y, .36, d0=-.02); banded(o, sd, dr[1]+.06, zw, PL+.3, 2.7, .02, Y, .36, d0=-.02)
    shopfront(o, sd, sum(dr)/2, (dr[1]-dr[0])/2, PL, 2.72, -.14, (1., 1.), .8, door=(0, 1))
    o.poly(fr, rect(20.8, -x1, PL, SLT-.18), Y, 0.); banded(o, fr, 23.95, -x1, PL+.3, 2.7, .02, Y, .36, d0=-.02); pl = [(20.7, 0), (-x1, 0), (-x1, z0-zw-.2)]
    o.mould(fr, pl, [(0, PL-.02), (.05, PL-.02), (.05, PL+.26), (.0, PL+.3)], SG, caps=(False, False)); o.mould(fr, pl, [(0, SLT-.2), (.03, SLT-.19), (.03, SLT-.15), (.09, SLT-.08), (.11, SLT-.07), (.11, SLT-.01), (.09, SLT+.02), (-.2, SLT+.03)], SG, caps=(False, False))
    o.poly(fr, [(20.7, z0-zw-.2), (-x1, z0-zw-.2), (-x1, 0), (20.7, 0)], SG, SLT+.03, plane='sd')
    f2 = fr.frame(-x1-.3, -.3); o.box(f2, -.24, .24, SLT+.02, SLT+.86, -.24, .24, Y, c=.015, top=False); o.mould(f2, [(-.24, .24), (.24, .24), (.24, -.24), (-.24, -.24)], [(0, SLT+.84), (.04, SLT+.87), (.04, SLT+.93), (-.02, SLT+.98), (-.12, SLT+1.05)], SG, closed=True, top=SLT+1.05); finial(o, f2, 0, 0, SLT+1.05, .6)
    straight_rail(o, fr, 20.95, -x1-.56, -.18, SLT+.03, .82); straight_rail(o, sd, z0+.56, zw-.05, -.18, SLT+.03, .82)
    LIGHTS.append(('lamp', [-24.75, 2.75, 28.1], 'white bulkhead lamp at the porch door, strong'))
    o.box(sd, 28.02, 28.2, 2.66, 2.82, 0, .16, IB, c=.02, bottom=True, cell=(6, 6)); o.box(sd, 28.03, 28.19, 2.68, 2.8, .155, .175, LG, c=0, cell=(4, 4))

def straight_rail(o, f, s0, s1, d, y, h=.8, orn=True, post=1.15, pitch=.118, mat=IG):
    """plain iron railing: rails, bars, posts, small palmette in the middle"""
    L = s1-s0
    for w, a, b in ((.03, .08, .1), (.045, h-.03, h)): o.mould(f, [(s0, d), (s1, d)], rrail(w, y+a, y+b), mat, caps=(False, False), dens=.4, cell=(max(6, int(L*3)), 5))
    m = max(1, int(round(L/pitch))); S = [(s0+(i+.5)*L/m, y, y+h-.02, d, .013, .013) for i in range(m)]
    if orn and L > 1.: S = [q for q in S if abs(q[0]-(s0+s1)/2) > .2]
    k = max(1, int(round(L/post))); S += [(s0+i*L/k, y-.02, y+h+.03, d, .028, .028) for i in range(k+1)]; sticks(o, f, S, mat)
    if orn and L > 1.:
        c = (s0+s1)/2; sticks(o, f, [(c-.2, y, y+h, d, .018, .018), (c+.2, y, y+h, d, .018, .018), (c, y+.1, y+h, d, .013, .013)], mat)
        with fine(o):
         for e in (-1, 1):
            for P in (bez((c, y+.2), (c+e*.02, y+.45), (c+e*.08, y+.62), (c+e*.16, y+.68)), bez((c, y+.2), (c+e*.05, y+.42), (c+e*.12, y+.5), (c+e*.17, y+.42)), spiral(c+e*.09, y+.2, .05, 1.1, pi/2, -e, 9, .2)): ribbon(o, f, P, .015, d, mat=mat)

# ================================================================== TOWER PAVILION
def tower(o):
    o.tag = 'fr tower'; path = TP; w1 = 8.66; pw = .93; C = [2.03, 4.33, 6.63]; col = [1.1, 3.18, 5.48, 7.56]; a, b = .87, .86
    E = [pw]+[(x+y)/2 for x, y in zip(C, C[1:])]+[w1-pw]; ring = [(0, 0), (0, .03), (.06, .04), (.065, .06), (.25, .065), (.27, .085), (.3, .085), (.31, .06), (.31, 0)]
    for i, c in enumerate(C):
        bay(o, path, c, a, b, E[i], E[i+1], seed=20+i, wall=CR, top=5.6, kind=KB if i != 1 else KD, key=i == 1, ring=ring, kmat=Y)
        light('room', path, c, 1.9, -1.2, 'stair hall, warm white, bright'); light('room', path, c, 4.7, -1.2, 'upper hall, warm white')
    for s in col: tall_column(o, path.frame(s))
    for s0, s1 in ((pw, C[0]-a), (C[0]+a, C[1]-a), (C[1]+a, C[2]-a), (C[2]+a, w1-pw)): under(o, path, s0, s1); strip(o, path, s0-.02, s1+.02, PL, SP+.1)
    yc0, yc1 = 6.42, 7.42           # corner pilasters up to the paired consoles
    for s0, s1 in ((0., pw), (w1-pw, w1)):
        dl, dr = (-1.6, -.6) if s0 == 0. else (-.6, -1.6); pl = [(s0, dl), (s0, .1), (s1, .1), (s1, dr)]; band2(o, path, s0, s1, PL+.3, yc0-.2, .1, dl-.02, dr-.02); o.mould(path, pl, [(.06, PL-.02), (.06, PL+.26), (0, PL+.31)], SG, caps=(False, False))
        o.mould(path, pl, [(0, yc0-.21), (.02, yc0-.2), (.02, yc0-.15), (0, yc0-.14), (0, yc0-.08), (.05, yc0-.04), (.05, yc0), (-.06, yc0+.01)], Y, caps=(False, False)); o.mould(path, [(s0, -.6), (s0, .04), (s1, .04), (s1, -.6)], [(0, yc0), (0, yc1+.02)], Y, caps=(False, False))
        for u in (.24, .69): big_console(o, path.frame(s0+u), yc0+.02, yc1, .3, .2, .04)
    H = [cross(C[0], 6.56), [(C[1]+.4*math.cos(t), 6.72+.4*math.sin(t)) for t in np.linspace(2*pi, 0, 25)[:-1]], cross(C[2], 6.56)]
    o.poly(path, rect(pw-.02, w1-pw+.02, 5.6, yc1), CR, 0., holes=H)
    for i, (c, h) in enumerate(zip(C, H)): put(o, 'fr_oculus' if i == 1 else 'fr_crosswin', lambda p, g: tower_window(p, g, [(x-c, y) for x, y in h], i == 1), path.frame(c), glass=True)
    for s in ((C[0]+C[1])/2, (C[1]+C[2])/2): big_console(o, path.frame(s), 6.5, yc1, .3, .2, 0.)
    p0 = [(0., -4.), (0., .1), (w1, .1), (w1, -4.)]; y = yc1           # architrave, frieze, cornice on modillions, low attic
    o.mould(path, p0, [(-.1, y), (.05, y), (.05, y+.05), (.07, y+.06), (.07, y+.12), (.11, y+.15), (.11, y+.19), (0, y+.2), (0, y+.44), (.03, y+.46), (.03, y+.5)]+prof(.03, y+.5, ('ov', .06, .05), n=2)[1:]+[(.1, y+.56), (.1, y+.84), (.72, y+.86), (.72, y+.83), (.75, y+.83), (.75, y+1.0), (.77, y+1.01)]+prof(.77, y+1.02, ('cy', .1, .12), n=2)[1:]+[(.885, y+1.16)], CR, caps=(False, False))
    o.mould(path, p0, [(.86, y+1.14), (.91, y+1.15), (.91, y+1.19), (.0, y+1.27), (-.4, y+1.28)], ZN, caps=(False, False), dens=.6)
    boxes(o, path, [(s-.022, s+.022, y+.12, y+.155, .1, .215) for s in np.arange(.05, w1, .085)], CR, dens=.6)
    for s in np.linspace(.12, w1-.12, 18): modillion(o, path.frame(s, .1), y+.58, y+.83, .19, .56)
    for s, k in ((0., -1), (w1, 1)):
        g = rot(path.frame(s, 0), k*pi/2); q0, q1 = sorted((k*.6, k*4.))
        for q in np.arange(.25, 3.6, .5): modillion(o, g.frame(k*q, 0.), y+.58, y+.83, .19, .56)
        o.poly(g, rect(q0, q1, yc0-.2, yc1+.02), Y, 0., dens=.6)
    t = y+1.24; o.mould(path, [(.25, -3.6), (.25, -.1), (w1-.25, -.1), (w1-.25, -3.6)], [(.03, t), (.03, t+.1), (0, t+.13), (0, t+.34), (.04, t+.37), (.04, t+.44), (-.2, t+.47)], Y, caps=(False, False)); o.poly(path, [(.3, -3.6), (w1-.3, -3.6), (w1-.3, -.2), (.3, -.2)], ZN, t+.3, plane='sd', dens=.3)
    for s in (.62, w1-.62): o.box(path.frame(s), -.36, .36, t, t+.58, -.5, -.06, Y, c=.02)
    f = path.frame(4.33, -.12); o.slab(f, [(-1.35, t), (-1.35, t+.45)]+[(x, t+.47+.62*math.exp(-(x/.62)**2)) for x in np.linspace(-1.2, 1.2, 17)]+[(1.35, t+.45), (1.35, t)], -.35, .1, SG, c=.02); o.relief(f, -1.05, t+.3, 2.1, .62, h_cartouche(28, 13, .12), SG, .1, dens=.8)
    for x in (-1.5, 1.5): o.box(f, x-.2, x+.2, t, t+.62, -.35, .12, SG, c=.02); finial(o, f, x, -.1, t+.62, .95)
    f = path.frame(4.0, -4.2); W_, D_ = 3.2, 7.2                        # stair house behind
    for g, L_ in ((f, W_), (rot(f, pi/2, W_, -D_/2), D_/2), (rot(f, -pi/2, -W_, -D_/2), D_/2)):
        o.poly(g, rect(-L_, L_, 8.6, 10.0), Y, 0., dens=.4); banded(o, g, -L_, -L_+.5, 8.6, 9.7, .05, Y, .35, dens=.4); banded(o, g, L_-.5, L_, 8.6, 9.7, .05, Y, .35, dens=.4)
    o.mould(f, [(-W_, 0), (W_, 0), (W_, -D_), (-W_, -D_)], [(0, 9.7), (.05, 9.72), (.05, 9.8), (.12, 9.86), (.5, 9.88), (.5, 10.0), (.55, 10.05), (.55, 10.09), (-.9, 10.25)], Y, closed=True, dens=.5)
    o.mould(f, [(-W_+.9, -.9), (W_-.9, -.9), (W_-.9, -D_+.9), (-W_+.9, -D_+.9)], [(0, 10.2), (0, 10.62), (.1, 10.66), (.1, 10.74), (-1.1, 11.1)], ZN, closed=True, top=11.1, dens=.4)

def band2(o, path, s0, s1, y0, y1, d1, dl, dr, mat=Y, pitch=.37, g=.03):
    """banded corner pier whose left and right sides run back to different depths"""
    m = max(1, int(round((y1-y0)/pitch))); p = (y1-y0)/m; pr = [(0, y0)]
    for i in range(1, m): y = y0+i*p; pr += [(0, y-g*.55), (-g, y), (0, y+g*.55)]
    pr = np.array(pr+[(0, y1)]); P = np.zeros((4, len(pr), 3)); P[:, :, 1] = pr[:, 1]; P[0, :, 0] = P[1, :, 0] = s0-pr[:, 0]; P[2, :, 0] = P[3, :, 0] = s1+pr[:, 0]; P[0, :, 2] = dl; P[3, :, 2] = dr; P[1:3, :, 2] = d1+pr[:, 0]; o.grid(path, P, mat, ang=25)

def tower_window(o, f, q, rnd):
    """window of the mezzanine: reveal, flat eared frame with a raised edge, white grille, keystone scroll and garland"""
    o.curve(f, q, [(0, -.26), (0, .045)], Y, closed=True, uv='box', ang=30); g0 = sg.Polygon(q); cw = lambda g: (lambda a: a if signed(a) < 0 else a[::-1])(np.array(g.exterior.coords)[:-1]); b1, b2 = cw(g0.buffer(.13, join_style=2, resolution=12)), cw(g0.buffer(.175, join_style=2, resolution=12))
    o.poly(f, b1, Y, .045, holes=[q]); o.curve(f, b1, [(0, .045), (0, .068)], Y, closed=True, uv='box'); o.poly(f, b2, Y, .068, holes=[b1]); o.curve(f, b2, [(0, .068), (0, 0)], Y, closed=True, uv='box', ang=30)
    if rnd:
        for r in (.37, .27): o.disc(f, 0, 6.72, [(r+.02, -.2), (r+.02, -.17), (r-.02, -.17), (r-.02, -.2)], WW, n=20, dens=.5, sx=1. if r > .3 else .72)
        for x in (-.12, .12): bar(o, f, (x, 6.4), (x, 7.04), .025, -.2, -.17, WW)
        for y in (6.55, 6.72, 6.9): bar(o, f, (-.36, y), (.36, y), .025 if y != 6.72 else .04, -.2, -.165, WW)
        quads(o, f, [rect(-.4, 0, 6.32, 7.12), rect(0, .4, 6.32, 7.12)], -.21); key_scroll(o, f, 7.1, 7.44); garland(o, f, 0, 6.17, .5, .26, 1)
    else:
        for y in (6.28, 6.42, 6.56, 6.7, 6.84): bar(o, f, (-.42, y), (.42, y), .028, -.18, -.15, WW)
        for x in (-.22, .22): bar(o, f, (x, 6.1), (x, 7.02), .05, -.2, -.165, WW)
        o.curve(f, [(.22*math.cos(t), 6.95+.2*math.sin(t)) for t in np.linspace(pi, 0, 9)], [(-.025, -.2), (-.025, -.165), (.025, -.165), (.025, -.2)], WW, uv='box', dens=.4)
        quads(o, f, [rect(-.5, 0, 5.92, 7.2), rect(0, .5, 5.92, 7.2)], -.21); key_scroll(o, f, 7.2, 7.45); garland(o, f, 0, 5.82, 1.5, .4, 3)

def cross(c, y, w=.24, h=.62, W_=.44, H_=.34):
    """outline of the window: upright oval laid over a wider rectangle, clockwise"""
    n = 7; top = [(c+w*math.cos(t), y+h-w+w*math.sin(t)) for t in np.linspace(pi, 0, n)]; bot = [(c+w*math.cos(t), y-h+w+w*math.sin(t)) for t in np.linspace(0, -pi, n)]
    return [(c-W_, y-H_), (c-W_, y+H_), (c-w, y+H_)]+top+[(c+w, y+H_), (c+W_, y+H_), (c+W_, y-H_), (c+w, y-H_)]+bot+[(c-w, y-H_)]
def key_scroll(o, f, y0, y1, w=.2, mat=Y): o.mould(f, [(-w/2, 0), (w/2, 0)], [(.05, y0), (.1, y0+.01), (.12, y0+.06), (.09, y0+.11), (.1, y1-.08), (.15, y1-.03), (.15, y1), (.0, y1)], mat, dens=.7)

def big_console(o, f, y0, y1, w, out, d=0.): put(o, 'fr_console', lambda p, g: big_console_(p, g, 0, .98, w, out), f, 0., d, y0, (y1-y0)/.98)
def big_console_(o, f, y0, y1, w, out, d=0., mat=SG):
    """grey scroll console with a hanging leaf"""
    h = y1-y0; T = np.linspace(0, 1, 13); p = [(d+out*(.42+.58*t**1.6)+.045*math.exp(-((t-.1)/.09)**2)-.03*math.exp(-((t-.72)/.14)**2), y0+h*t) for t in T]
    o.mould(f, [(-w/2, 0), (w/2, 0)], [(d-.02, y0)]+p+[(d-.02, y1)], mat, dens=.8)
    for e in (-1, 0, 1): o.mould(f, [(e*w*.3-.018, 0), (e*w*.3+.018, 0)], [(d-.01, p[2][1])]+[(a+.018, b) for a, b in p[2:-1]]+[(d-.01, p[-2][1])], mat, dens=.5)
    o.relief(f, -w*.42, y0+h*.18, w*.84, h*.5, h_acanth(9, 12, .1), mat, d+out*.56, dens=.7)
    g = rot(f, pi/2, w/2, 0)                    # rolls through the whole width, seen as scrolls from the side
    for u, v, r in ((d+out*.5, y0+h*.12, h*.11), (d+out*.72, y1-h*.13, h*.12)): o.disc(g, -u, v, [(0, -w-.025), (r*.55, -w-.025), (r, -w-.015), (r, .015), (r*.55, .025), (0, .025)], mat, n=16, cell=(14, 8))
    o.box(f, -w/2-.03, w/2+.03, y1-.05, y1, d-.02, d+out+.03, mat, c=.01, back=False, bottom=True, dens=.6)

def modillion(o, f, y0, y1, w, out): put(o, 'fr_modillion', lambda p, g: modillion_(p, g, 0, y1-y0, w, out), f, y=y0)
def modillion_(o, f, y0, y1, w, out, mat=CR):
    h = y1-y0; p = [(0, y0+h*.35), (out*.28, y0+h*.02), (out*.45, y0+h*.1), (out*.6, y0+h*.38), (out*.82, y0+h*.36), (out*.98, y0+h*.52), (out, y0+h*.78), (out, y1)]
    o.mould(f, [(-w/2, 0), (w/2, 0)], p+[(0, y1)], mat, dens=.6, cell=(8, 8)); o.mould(f, [(-w*.2, 0), (w*.2, 0)], [(a+.012, b-.02) for a, b in p[1:-1]], mat, dens=.5, cell=(5, 8))

def garland(o, f, c, y, w, drop, n, mat=Y):
    """plaster festoon: n swags with hanging ends"""
    W_ = [w] if n == 1 else [w*.24, w*.52, w*.24]; x = c-w/2
    for i, q in enumerate(W_):
        dr = drop*(.42 if n == 1 else (.32, .72, .32)[i]); T = np.linspace(0, 1, 11); P = np.array([(x+q*t, y-dr*4*t*(1-t)) for t in T]); r = .035+.03*np.sin(pi*T); M, _ = mitre(P, False)
        G = np.array([[(P[k, 0]+M[k, 0]*u*r[k], P[k, 1]+M[k, 1]*u*r[k], .004+r[k]*1.1*math.sqrt(max(0, 1-u*u))*(1+.25*math.sin(k*2.6+u*3))) for u in np.linspace(-1, 1, 5)] for k in range(len(P))])
        o.grid(f, G, mat, uv='box', dens=.8, ang=70); x += q
        if i < len(W_)-1: o.disc(f, x, y+.02, [(.05, 0), (.05, .05), (.03, .07), (0, .07)], mat, n=8, cell=(6, 4))
    for e in (-1, 1): s = c+e*w/2; o.disc(f, s, y+.01, [(.045, 0), (.045, .05), (.0, .06)], mat, n=8, cell=(6, 4)); o.lathe(f, s, .012, [(.012, y-drop*.8), (.045, y-drop*.72), (.035, y-drop*.3), (.018, y)], mat, n=6, a0=-pi/2, a1=pi/2, cell=(6, 6))

# ================================================================== SHORT ARCADE BEHIND THE TOWER
def outer(o):
    o.tag = 'fr outer'; path = OA; cols = [5.05, 7.75, 10.45]; P = (2.12, 3.2); ed = [P[1]]+cols+[13.05]; bays = [(1.22, .9, -.4, sum(P)/2, True)]
    for i in range(4): s0, s1 = ed[i], ed[i+1]; l = s0+(.52 if i == 0 else .25); r = s1-(.25 if i < 3 else 0.); bays.append(((l+r)/2, (r-l)/2, sum(P)/2 if i == 0 else s0, s1 if i < 3 else 14.85, False))
    for i, (c, a, sl, sr, nar) in enumerate(bays):
        bay(o, path, c, a, .86 if nar or a < .8 else .95, sl, sr, seed=40+i, kind=KB if nar or a < .8 else KC, door=i in (2, 4))
        light('room', path, c, 1.9, -1.2, 'buffet, warm white'); light('room', path, c, 4.7, -1.2, 'upper cabins, weak')
    for s in cols: tall_column(o, path.frame(s)); strip(o, path, s-.27, s+.27, PL, SP+.1); under(o, path, s-.25, s+.25); console(o, path.frame(s), 0, 5.6)
    strip(o, path, -.6, .34, PL, SP+.1); under(o, path, -.5, .32); pier_wall(o, path, *P); tall_column(o, path.frame(P[1]+.26)); under(o, path, P[1], P[1]+.52); strip(o, path, P[1]-.02, P[1]+.54, PL, SP+.1); pier_wall(o, path, 13.05, 14.85, med=False)
    wing_cornice(o, path, -.6, 14.85); parapet(o, path, [-.3, 2.75, 5.05, 7.75, 10.45, 13.5, 14.8], ends=(False, False))
    S = np.linspace(-1.5, 14.85, 9); o.grid(path, np.array([[(s, CT+.06, -9.), (s, CT+.06, -.05)] for s in S])[::-1], ZN, dens=.25)

# ================================================================== CENTRE BLOCK
XB, XI, ZF, ZP, ZG, ZW = 20.9, 12.5, 20.85, 22.1, 26.34, 28.4      # half width, inner side of the pavilions, ground floor front, pavilion columns, gallery columns, gallery wall
F0 = Line(0, ZF, 0, -1)                                             # ground floor front: s = -x, d towards the pool
def dc(s):
    s = abs(s); R = 16.9
    return 1.05-(R-math.sqrt(R*R-s*s)) if s <= 4.2 else .52*(1-math.sin(pi/2*(s-4.2)/.8)) if s < 5. else 0.
def front(off=0., half=True):
    """outline of the terrace edge in (s,d): bows in front of the pavilions and in the middle"""
    P = [(s, dc(s)) for s in list(np.linspace(0, 4.2, 12))+[4.36, 4.52, 4.68, 4.84, 5.]]; c = 16.7; R = (1.7**2+.45**2)/.9
    P += [(c+x, .45-(R-math.sqrt(R*R-x*x))) for x in np.linspace(-1.7, 1.7, 9)]+[(XB, 0.)]
    return P if half else [(-a, b) for a, b in P[::-1]][:-1]+P

def thin(o, f, sup, y, crown, top, th=.24, mat=Y, rel=True, back=True):
    """thin wall on arches over the supports [(s, half width)]"""
    a0, b0 = sup[0][0]-sup[0][1], sup[-1][0]+sup[-1][1]; pts = [(a0, y)]; A = []
    for (s0, g0), (s1, g1) in zip(sup, sup[1:]):
        l, r = s0+g0, s1-g1; q = earch((l+r)/2, (r-l)/2, y, y+.1, crown-y-.1, 14); A.append(((l+r)/2, (r-l)/2, q)); pts += q
    pts += [(b0, y), (b0, top), (a0, top)]; g = rot(f, pi); o.poly(f, pts, mat, th)
    if back: o.poly(g, [(-s, v) for s, v in pts][::-1], mat, th, dens=.6)
    for c, h, q in A:
        o.curve(f, q, [(0, -th), (0, th)], mat, uv='box', ang=30); pr = [(0, th), (0, th+.02), (.09, th+.03), (.1, th+.05), (.17, th+.055), (.19, th+.035), (.19, th)]
        if rel: o.curve(f, q[1:-1], pr, mat, uv='par', ang=30, ends=True)
        if back: o.curve(g, [(-s, v) for s, v in q[1:-1]][::-1], pr, mat, uv='par', ang=30, dens=.5, ends=True)
    for s, w in sup: o.poly(f, [(s-w, -th), (s+w, -th), (s+w, th), (s-w, th)], mat, y, plane='sd', flip=True, dens=.5)
    for s, fl in ((a0, False), (b0, True)): o.poly(f, [(-th, y), (th, y), (th, top), (-th, top)], mat, s, plane='dy', flip=fl, dens=.4)

def upper_column(o, s, z, y0, r=.2, ped=None, n=20):
    """slender column of the upper order (leafy capital); ped = foot level of a square pedestal below y0"""
    def fn(p, f):
        if ped is not None: p.mould(f, [(-.29, .29), (.29, .29), (.29, -.29), (-.29, -.29)], [(.03, ped-.05), (.03, ped+.08), (0, ped+.11), (0, y0-.08), (.025, y0-.06), (.025, y0)], SL, closed=True, top=y0)
        column(p, f, 0, 0, y0, UC+.03, r, n=n, caph=.43, nc=28, tap=.88)
    put(o, 'fr_col_%d' % round(y0*100), fn, Line(s, z, 0, -1))

def centre_half(o):
    """everything of the centre block that exists twice; -x side, s = -x"""
    o.tag = 'fr pavilion'; G = Line(0, ZG, 0, -1); PV = Line(0, ZP, 0, -1); c = 16.7
    # --- ground floor of the pavilion: banded front with a bowed door bay and two lunettes
    y0, y1 = PL, 3.22; F = F0
    for sgn in (-1, 1):
        l, r = sorted((c+sgn*1.7, XI if sgn < 0 else XB)); w = c+sgn*2.83; P = earch(w, .6, 2.05, 2.1, .58, 12)
        o.poly(F, [(l, y0), (r, y0), (r, y1), (l, y1)], Y, 0., holes=[P]); o.curve(F, P, [(0, -.35), (0, 0)], Y, closed=True, uv='box', ang=30); lunette(o, F, w, .56, .54, 2.05, 2.08, -.35, (-.2, .2), IB)
        o.curve(F, earch(w, .6, 2.05, 2.1, .58, 12)[1:-1], RING, Y, uv='par', ang=30, ends=True); shell(o, F, w, 2.82, .42, .34, .02)
        o.mould(F, [(w-.86, 0), (w+.86, 0)], [(-.01, 1.9), (.05, 1.92), (.07, 1.98), (.07, 2.04), (-.01, 2.06)], Y)
        for a, b in ((l, l+.42), (r-.42 if sgn < 0 else r-.62, r)): banded(o, F, a, b, y0+.3, y1, .03, Y, .36, d0=-.02)
        for v in (1.25, 1.62, 2.35, 2.72): o.mould(F, [(l+.42, 0), (w-.84, 0)], [(.001, v-.012), (.012, v), (.001, v+.012)], Y, caps=(False, False), dens=.5) if w-.84 > l+.5 else None
        light('lamp', F, XB-.55 if sgn > 0 else XI+.35, 2.75, .33, 'opal globe on a scrolled wall bracket')
        wall_globe(o, F, XB-.55 if sgn > 0 else XI+.35, 2.75)
    R = (1.7**2+.45**2)/.9; B = Arc(-c, ZF-.45+R, R, pi, True, .43); th = math.asin(1.7/R)*R; dw = .78                    # bowed door bay
    B = Arc(-c, ZF-.45+R, R, pi-th/R, True, th/4); m = th
    o.poly(B, [(0, y0), (m-dw, y0), (m-dw, 2.8), (m+dw, 2.8), (m+dw, y0), (2*m, y0), (2*m, y1), (0, y1)], Y, 0.); fd = B.frame(m); xw = dw-.01
    o.curve(fd, [(-xw, y0), (-xw, 2.8), (xw, 2.8), (xw, y0)], [(0, -.5), (0, .0)], Y, uv='box'); o.poly(fd, rect(-xw-.02, xw+.02, y0, 2.82), IB, -.49, dens=.3)
    for e in (-1, 1): o.box(fd, *sorted((e*(dw+.02), e*(dw+.24))), y0, 2.86, -.05, .07, Y, c=.012, back=False)
    o.box(fd, -dw-.3, dw+.3, 2.84, 2.98, -.05, .1, Y, c=.015, back=False, bottom=True); put(o, 'fr_door', lambda p, g: ogee_door(p, g, 0, .73, y0, 2.66, 0.), fd, d=-.42, glass=True)
    # --- portico beside the middle bow: four columns, recess with three iron gates
    o.tag = 'fr portico'; z = ZF; col = (6.3, 8., 9.7, 11.4); D = -1.5; yb = 3.02
    for s in col: put(o, 'fr_col_low', lambda p, g: column(p, g, 0, 0, y0, yb+.012, .19, n=20, caph=.38, nc=28, tap=.9), F, s, -.27)
    o.mould(F, [(5.42, 0), (12.08, 0)], [(-.5, yb), (0, yb), (0, yb+.09), (.02, yb+.1), (.02, y1)], Y, caps=(False, False)); o.poly(F, [(5.3, D), (12.2, D), (12.2, -.5), (5.3, -.5)], Y, yb+.12, plane='sd', flip=True); o.poly(rot(F, pi), rect(-12.2, -5.3, yb, yb+.12), Y, .5, dens=.3)
    H = [earch(s, .44, y0+.02, 2.2, .44, 12, 2.) for s in (7.15, 8.85, 10.55)]; bk = F.frame(0, D); o.poly(bk, rect(5.3, 12.2, y0, yb+.14), Y, 0., holes=H)
    for s, q in zip((7.15, 8.85, 10.55), H): o.curve(bk, q, [(0, -.2), (0, 0)], Y, closed=True, uv='box', ang=30); put(o, 'fr_gate', lambda p, g: iron_gate(p, g, 0, .44, y0+.02, 2.2, 0.), bk, s, -.19); o.curve(bk, q[1:-1], [(0, 0), (0, .03), (.1, .045), (.12, 0)], Y, uv='par', ends=True, dens=.7)
    for s, k in ((5.3, 1), (12.2, -1)): o.poly(F, [(D, y0), (0, y0), (0, y1), (D, y1)], Y, s, plane='dy', flip=k > 0, dens=.6)
    for a, b in ((5., 5.42), (12.08, 12.5)): banded(o, F, a, b, y0+.3, y1, .03, Y, .36, d0=-.3)
    o.mould(F, [(5., 0), (5.42, 0)], [(.03, y0-.02), (.07, y0-.02), (.07, y0+.26), (.02, y0+.3)], SG); o.mould(F, [(12.08, 0), (c-1.7, 0)], [(.03, y0-.02), (.07, y0-.02), (.07, y0+.26), (.02, y0+.3)], SG); o.mould(F, [(c+1.7, 0), (XB, 0)], [(.03, y0-.02), (.07, y0-.02), (.07, y0+.26), (.02, y0+.3)], SG)
    # --- side wall of the block with stepped coping, lunette and oval niche. S looks to -x, s = z
    o.tag = 'fr side'; S = Line(-XB, 0, -1, 0); zk = [25.5-.78*k for k in range(6)]; st = [(ZF, TF-.02), (zk[5]-.02, TF-.02)]
    for k in range(5, -1, -1): y = GF-.325*k+.1; st += [(zk[k]-.02, y), ((zk[k-1] if k else 28.7)-.02, y)]
    w1, w2 = earch(24.75, .58, 3.32, 3.36, .56, 12), [(27.25+.27*math.cos(t), 3.75+.5*math.sin(t)) for t in np.linspace(2*pi, 0, 19)[:-1]]
    o.poly(S, [(ZF, y0), (28.68, y0), (28.68, st[-1][1])]+st[::-1][1:]+[], Y, 0., holes=[w1, w2])
    o.curve(S, w1, [(0, -.3), (0, 0)], Y, closed=True, uv='box', ang=30); lunette(o, S, 24.75, .54, .52, 3.32, 3.35, -.3, (-.2, .2)); o.curve(S, w1[1:-1], RING, Y, uv='par', ends=True, ang=30); shell(o, S, 24.75, 4.12, .4, .32, .02); o.mould(S, [(24., 0), (25.5, 0)], [(-.01, 3.18), (.05, 3.2), (.07, 3.3), (-.01, 3.33)], Y)
    o.curve(S, w2, [(0, -.25), (0, .0), (.03, .03), (.12, .035), (.14, 0)], Y, closed=True, uv='par', ang=30); o.poly(S, w2, SG, -.25, dens=.5); o.curve(S, earch(27.25, .52, 3.05, 3.9, .52, 12, 2.), RING, Y, uv='par', ends=True, ang=30)
    banded(o, S, ZF, ZF+.6, y0+.3, y1, .03, Y, .36, d0=-.02); o.mould(S, [(ZF, 0), (26., 0)], [(0, y0-.02), (.05, y0-.02), (.05, y0+.26), (0, y0+.3)], SG)
    for (z0, h0), (z1, h1) in zip(st, st[1:]):
        if h1-h0 > .05: o.poly(S, [(-.4, h0), (0, h0), (0, h1), (-.4, h1)], Y, z1, plane='dy', dens=.5)
        if abs(h0-h1) < 1e-6 and z1-z0 > .3 and z0 > ZF+.5: o.box(S, z0-.03, z1+.0, h0-.02, h0+.09, -.42, .06, SG, c=.015, bottom=True); 
    for z0, z1, y in ((22.5, 23.7, 4.9), (24.3, 25.0, 5.6), (25.1, 26.0, 5.95)): straight_rail(o, S, z0, z1, -.18, y, .72, orn=False)
    o.poly(rot(S, pi), [(-28.68, TF-.4), (-28.68, st[-1][1])]+[(-z, y) for z, y in st[::-1][1:]]+[(-ZF, TF-.4)], Y, .4, dens=.5)
    # --- upper storey: open pavilion on slender columns
    o.tag = 'fr pavilion up'; sx = (12.77, 15.38, 17.99, 20.6); th = .24; TW = 8.95
    for s in sx: upper_column(o, -s, ZP, 4.66, ped=TF)
    for s in (12.77, 20.6): upper_column(o, -s, 24.0, 5.32, ped=GF-.325*3-.01); upper_column(o, -s, ZG, GF)
    thin(o, PV, [(s, .26) for s in sx], UC+.02, UX, TW, back=False); 
    for s in sx[1:3]: console(o, PV, s, 8.84, .4, .24)
    for i in range(4): pass
    zz = [(ZP+.24, .02), (24.0, .25), (ZG, .25)]
    SO = Line(-20.6, 0, -1, 0); SI = Line(-12.77, 0, 1, 0)
    thin(o, SO, [(ZP, .26), (24.0, .25), (ZG, .3)], UC+.02, UX, TW); thin(o, SI, [(-ZG, .3), (-24.0, .25), (-ZP, .26)], UC+.02, UX, TW)
    for z_ in (24.0,): console(o, SO, z_, 8.84, .4, .24); console(o, SI, -z_, 8.84, .4, .24)
    # solid side behind the third column: arched door with a railing; back wall with a glazed door between banded strips
    q = earch(27.5, .7, GF, UC-.1, .7, 12, 2.); o.poly(SO, [(ZG+.3, GF-.1), (27.5-.7, GF-.1)]+q+[(27.5+.7, GF-.1), (36.5, GF-.1), (36.5, TW), (ZG+.3, TW)], Y, th)
    o.curve(SO, q, [(0, th-.48), (0, th)], Y, uv='box', ang=30); o.curve(SO, q[1:-1], [(a, d+th) for a, d in RING], Y, uv='par', ends=True, ang=30); put(o, 'fr_fandoor', lambda p, g: fan_door(p, g, 0, .68, GF, 7.7, 0.), SO, 27.5, th-.4, glass=True); straight_rail(o, SO, 26.85, 28.15, th+.05, GF, .8, orn=False); o.poly(rot(SO, pi), [(-a, b) for a, b in q[::-1]], WW, .2, dens=.4)
    o.poly(SO, [(-.24, GF-.1), (.24, GF-.1), (.24, UC+.02), (-.24, UC+.02)], Y, ZG+.3, plane='dy')
    for z_ in (30.6, 33.8): o.curve(SO, earch(z_, .8, 7.0, 7.7, .8, 12, 2.), [(a, d+th) for a, d in RING], Y, uv='par', ends=True, ang=30); o.poly(SO, earch(z_, .8, 7.0, 7.7, .8, 12, 2.), Y, th+.004, dens=.5)
    ZB = 29.9; BW = Line(0, ZB, 0, -1); dq = earch(c, .7, GF, 7.7, .7, 12, 2.)
    o.poly(BW, [(XI, GF), (c-.7, GF)]+dq+[(c+.7, GF), (XB, GF), (XB, TW), (XI, TW)], Y, 0.); o.curve(BW, dq, [(0, -.3), (0, 0)], Y, uv='box', ang=30); put(o, 'fr_fandoor', lambda p, g: fan_door(p, g, 0, .68, GF, 7.7, 0.), BW, c, -.28, glass=True); o.curve(BW, dq[1:-1], RING, Y, uv='par', ends=True, ang=30)
    for s in (13.2, 15.2, 18.2, 20.2): banded(o, BW, s-.28, s+.28, GF+.2, TW-.2, .05, Y, .38)
    o.poly(SI, rect(-ZB, -ZW, GF, TW), Y, .0); o.poly(rot(SI, pi), rect(ZW, ZB, GF, TW), Y, .25, dens=.4); o.poly(Line(0, ZW, 0, -1), rect(12.76, 13.02, GF, TW), Y, .0)
    o.poly(rot(SO, pi), [(-36.5, GF-.1), (-27.5-.7, GF-.1)]+[(-a, b) for a, b in q[::-1]]+[(-27.5+.7, GF-.1), (-ZG-.3, GF-.1), (-ZG-.3, TW), (-36.5, TW)], Y, .24, dens=.4)
    o.poly(G, [(XI-.0, ZG-ZB), (XB, ZG-ZB), (XB, ZG-ZP), (XI, ZG-ZP)], Y, 8.8, plane='sd', flip=True)                 # ceiling with beams
    for s in sx[1:3]: o.mould(G, [(s, ZG-ZB), (s, ZG-ZP-.24)], [(-.13, 8.8), (-.13, 8.66), (.13, 8.66), (.13, 8.8)], Y, caps=(False, False), dens=.5)
    for z_ in (24.0, ZG): o.mould(Line(0, z_, 0, -1), [(13.01, 0), (20.36, 0)], [(-.13, 8.8), (-.13, 8.66), (.13, 8.66), (.13, 8.8)], Y, caps=(False, False), dens=.5)
    light('lamp', G, c, 8.4, -1.6, 'globe lamp under the pavilion ceiling, off or very weak')
    # --- half of the gallery: single and paired columns
    o.tag = 'fr gallery'
    for s in (1.063, 3.175): upper_column(o, -s, ZG, GF)
    for s in (5.59, 7.93, 10.28):
        for e in (-.254, .254): upper_column(o, -s-e, ZG, GF)
        medallion(o, G.frame(s, .24), 0, 8.55, .17)
    for s in (1.063, 3.175): console(o, G, s, 8.84, .4, .24)
    # roof balustrade posts and the round tower
    o.tag = 'fr roof'; T = Line(-12.6, 38.6, 0, -1); put(o, 'fr_turret', turret_, T)
    for ex in (-1, 1): put(o, 'fr_vase', lambda p, g: vase(p, g, 0, 0, 0, 1.35, 12, SG), T, ex*1.95, 1.95, 10.9, 1.1/1.35)

def turret_(o, T):
    """round tower on the roof: pilasters, shell niches, cornice and a crown of iron railing with stone palmettes"""
    r = 1.95
    o.lathe(T, 0, 0, [(2.15, 9.6), (2.15, 10.55), (2.1, 10.65), (r, 10.7), (r, 13.55), (r+.05, 13.57), (r+.05, 13.68), (r+.12, 13.75), (r+.38, 13.95), (r+.4, 14.12), (r+.42, 14.2), (r+.1, 14.3), (0, 14.6)], Y, n=40, dens=.5)
    for k in range(8):
        g = rot(T, k*pi/4+pi/8).frame(0, r); o.box(g, -.2, .2, 10.7, 13.2, -.1, .07, Y, c=.012, back=False); o.relief(g, -.22, 13.05, .44, .42, h_acanth(9, 10, .1), SG, .05, dens=.5)
        g = rot(T, k*pi/4).frame(0, r); q = earch(0, .3, 11.5, 12.35, .3, 8, 2.); o.poly(g, q, SG, .012, dens=.4); o.curve(g, q, [(0, 0), (0, .05), (.09, .06), (.1, 0)], Y, closed=True, uv='par', dens=.5); o.relief(g, -.28, 12.3, .56, .36, h_shell(10, 7, .1), SG, .02, dens=.5)
        a = k*pi/4+pi/8; g = rot(T, a).frame(0, r+.25); pm = [(-.24, 14.18), (-.2, 14.42), (-.27, 14.6), (-.2, 14.78), (-.1, 14.82), (0, 15.0), (.1, 14.82), (.2, 14.78), (.27, 14.6), (.2, 14.42), (.24, 14.18)]; o.slab(g, pm, -.0, .09, SG, c=.03, dens=.5); o.slab(rot(g, pi), pm, -.0, .09, SG, c=.03, dens=.4)
    for w, a, b in ((.03, 14.7, 14.73), (.03, 14.35, 14.38)): o.lathe(T, 0, 0, [(r+.23, a), (r+.26, a), (r+.26, b), (r+.23, b), (r+.23, a)], IG, n=24, dens=.4, cell=(24, 5))
    sticks(o, T, [((r+.245)*math.sin(t), 14.2, 14.72, (r+.245)*math.cos(t), .02, .02) for t in np.linspace(0, 2*pi, 41)[:-1]]); o.lathe(T, 0, 0, [(.02, 14.5), (.012, 16.8), (0, 16.9)], IB, n=5, cell=(4, 8))
    for ex in (-1, 1): o.box(T, ex*1.95-.25, ex*1.95+.25, 9.6, 10.9, 1.7, 2.2, SG, c=.02, dens=.5)

def wall_globe(o, f, s, y, d=0.): put(o, 'fr_wall_globe', lambda p, g: wall_globe_(p, g, 0, 0), f, s, d, y)
def wall_globe_(o, f, s, y, d=0.):
    """opal globe on a curled iron arm"""
    o.disc(f, s-.02, y-.16, [(.07, d), (.07, d+.02), (.03, d+.03), (0, d+.03)], IG, n=10, cell=(8, 4)); g = rot(f, pi/2, s, 0)
    o.curve(g, [(-u, v) for u, v in bez((d+.0, y-.16), (d+.2, y-.36), (d+.42, y-.3), (d+.33, y-.14), 9)][::-1], [(-.012, -.012), (-.012, .012), (.012, .012), (.012, -.012), (-.012, -.012)], IG, uv='box', dens=.4, cell=(10, 5))
    o.lathe(f, s, d+.33, [(.05, y-.15), (.055, y-.11), (.03, y-.1)], IG, n=10, cell=(8, 4)); o.lathe(f, s, d+.33, [(.03, y-.12)]+[(.115*math.cos(t), y+.115*math.sin(t)) for t in np.linspace(-1.2, pi/2*.98, 8)]+[(0, y+.115)], LG, n=12, cell=(12, 8))

def ogee_door(o, f, c, hw, y0, y1, d):
    """white double door of the ground floor: curved head with shoulders, slatted lights"""
    h = y1-y0; sh = y1-.42; O_ = [(c-hw, y0), (c-hw, sh)]+[(c-hw+.2*t, sh+.2*math.sin(t*pi/2)) for t in (.33, .66, 1.)]+[(c+x, y1-.1-.1*(x/.42)**2*1.2+.0) for x in np.linspace(-.42, .42, 7)]+[(c+hw-.2*t, sh+.2*math.sin(t*pi/2)) for t in (1., .66, .33)]+[(c+hw, sh), (c+hw, y0)]
    o.slab(f, O_, d-.04, d+.03, WW, c=.012)
    for e in (-1, 1):
        a, b = sorted((c+e*.05, c+e*(hw-.09))); o.curve(f, rect(a, b, y0+.2, sh-.02), [(-.03, d+.03), (-.03, d+.055), (0, d+.055), (0, d+.03)], WW, closed=True, uv='box', dens=.5)
        for v in np.linspace(y0+.75, sh-.2, 4): bar(o, f, (a, v), (b, v), .03, d+.028, d+.05, WW)
        for q in ((y0+.8, sh-.06),): quads(o, f, [rect(a+.03, b-.03, *q)], d+.034)
        o.disc(f, c+e*.035, y0+1.05, [(.025, d+.03), (.025, d+.08), (0, d+.09)], 'brass', n=8, cell=(3, 3))

def iron_gate(o, f, c, a, y0, ys, d):
    """dark arched iron gate: backing plane and bars"""
    q = earch(c, a+.02, y0-.01, ys, a+.02, 12, 2.); o.poly(f, q, IB, d+.002, dens=.3); S = []
    for x in np.linspace(-a+.06, a-.06, 8): S.append((c+x, y0, ys+ehead(a, a, x, 2.), d+.07, .022, .022))
    sticks(o, f, S, ZN); boxes(o, f, [(c-a, c+a, y, y+.035, d+.05, d+.09) for y in (y0+.05, y0+.95, ys-.34, ys-.02)], ZN)
    with fine(o):
        for x in np.linspace(-a+.09, a-.09, 5):
            for e in (-1, 1): ribbon(o, f, spiral(c+x, ys-.18+e*.07, .06, 1.1, e*pi/2, 1, 9), .014, d+.085, mat=ZN)

def fan_door(o, f, c, a, y0, ys, d, mat=WW):
    """glazed double door with a half round fan light"""
    q = earch(c, a+.02, y0, ys, a+.02, 14, 2.); glaze(o, f, q, d, list(np.linspace(c-a+.05, c+a-.05, 5)), [y0+.62, y0+1.05, ys-.35, ys], top=(c, ys, a-.03), fan=6, mat=mat, frame=.07); o.slab(f, rect(c-a+.03, c+a-.03, y0+.02, y0+.62), d-.03, d+.03, mat, c=.012)
    for e in (-1, 1): o.slab(f, rect(*sorted((c+e*.07, c+e*(a-.1))), y0+.12, y0+.52), d+.02, d+.05, mat, c=.015, dens=.6)
    bar(o, f, (c, y0), (c, ys), .12, d, d+.055, mat)

def arch_win(o, f, c, a, y0, ys, d, mat=WW):
    q = earch(c, a+.02, y0, ys, a+.02, 14, 2.); glaze(o, f, q, d, list(np.linspace(c-a+.05, c+a-.05, 4)), [y0+.05, y0+.6, ys-.3, ys], top=(c, ys, a-.03), fan=5, mat=mat, frame=.07)

def centre_whole(o):
    """parts across the axis: middle bow, terrace, stone tiers, gallery wall, cornice, roof"""
    o.tag = 'fr middle'; F = F0; y0, y1 = PL, 3.22
    # bowed middle with three wide arched French windows, built on flat facets
    pts = front(half=False); mid = [p for p in pts if abs(p[0]) <= 5.001]; A = Arc(0, ZF-1.05+16.9, 16.9, pi-math.asin(4.2/16.9), True, 1.0); L_ = 2*16.9*math.asin(4.2/16.9); C = [L_/2-2.5, L_/2, L_/2+2.5]; H = [earch(c, .95, y0, 1.98, .93, 16) for c in C]
    P = [(0, y0)]
    for q in H: P += q
    o.poly(A, P+[(L_, y0), (L_, y1), (0, y1)], Y, 0.)
    for c, q in zip(C, H):
        o.curve(A, q, [(0, -.34), (0, 0)], Y, uv='box', ang=30); o.curve(A, q[1:-1], [(a*1.2, b) for a, b in RING], Y, uv='par', ends=True, ang=30); put(o, 'fr_french', lambda p, g: french(p, g, 0, .95, y0, 1.98, .93, 0.), A.frame(c), d=-.32, glass=True); light('room', A, c, 1.9, -1.3, 'restaurant behind the arched French windows, warm')
    for k in (-1, 1): e = [p for p in mid if p[0]*k >= 4.19]; e = sorted(e); o.mould(F, e, [(0, y0), (0, y1)], Y, caps=(False, False))
    # moulding and stone edge of the terrace all round
    fr = front(half=False); full = [(-XB, ZF-28.7)]+fr+[(XB, ZF-28.7)]
    o.mould(F, full, [(0, y1-.03), (.04, y1-.02), (.04, y1+.08), (.02, y1+.1), (.02, y1+.26)]+prof(.02, y1+.26, ('ca', .16, .12), n=3)[1:]+[(.2, y1+.4), (.2, y1+.46)], Y, caps=(False, False))
    ed = [(-XB, ZF-22.)]+fr+[(XB, ZF-22.)]; o.mould(F, ed, [(.05, y1+.45), (.32, y1+.45), (.34, y1+.48), (.34, TF-.06), (.31, TF-.01), (-.4, TF)], SG, caps=(True, True))
    o.tag = 'fr terrace'; zk = [25.5-.78*k for k in range(6)]; T = Line(0, 0, 0, -1)
    o.poly(F, [(-XB+.0, ZF-zk[5]-.1), (XB, ZF-zk[5]-.1)]+[(s, d-.3) for s, d in fr[::-1]], SL, TF, plane='sd')
    pr = [(0, TF-.02)]
    for k in range(5, -1, -1): y = GF-.325*k; d = -zk[k]; pr += [(d, y-.325), (d, y-.045), (d+.02, y-.04), (d+.02, y-.008), (d+.01, y)]
    o.mould(T, [(-XB+.02, 0), (XB-.02, 0)], pr[1:]+[(-ZB_, GF)], SL, caps=(False, False), dens=.9)
    boxes(o, T, [(x-.55, x+.55, GF-.325*(k+1), GF-.325*(k+1)+.1625, -zk[k]-.01, -zk[k]+.36) for x in (-16.7, -5.6, 5.6, 16.7) for k in range(6)], SL, dens=.8)
    o.tag = 'fr terrace rail'; R = [(s, d+.14) for s, d in fr]; R = [(s, d) for s, d in R if abs(s) < XB-.2]; R = [(-XB+.12, R[0][1])]+R+[(XB-.12, R[-1][1])]
    cu = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(R), axis=0).T))]); m = int(round(cu[-1]/1.2)); at = lambda x: np.array([np.interp(x, cu, [r[0] for r in R]), np.interp(x, cu, [r[1] for r in R])])
    for i in range(m):
        a_, b_ = at(cu[-1]*i/m), at(cu[-1]*(i+1)/m); v_ = b_-a_; L_ = np.linalg.norm(v_); mid_ = (a_+b_)/2; q = F.map(np.array([[mid_[0], 0, mid_[1]]]))[0]; nn = np.array([-v_[1], v_[0]])/L_; wn = F.map(np.array([[mid_[0]+nn[0], 0, mid_[1]+nn[1]]]))[0]-q
        put(o, 'fr_railing', rail_unit, Line(q[0], q[2], wn[0], wn[2]), sx=L_/1.2)
    # gallery: colonnade wall, back wall, ceiling
    o.tag = 'fr gallery'; G = Line(0, ZG, 0, -1); sup = [(12.77, .26)]+[(s, .5) for s in (10.28, 7.93, 5.59)]+[(3.175, .25), (1.063, .25)]; sup = [(-s, w) for s, w in sup]+[(s, w) for s, w in sup[::-1]]; thin(o, G, sup, UC+.02, UX, 8.95, back=False)
    BW = Line(0, ZW, 0, -1); D_ = {0: 'd', 2.12: 'w', 9.1: 'd'}; ops = [(0., 'd')]+[(k*s, t) for s, t in ((2.12, 'w'), (9.1, 'd')) for k in (-1, 1)]; ops = sorted(ops); P = [(-XI-.27, GF)]; H = []
    for s, t in ops:
        q = earch(s, .7, GF+(0 if t == 'd' else .75), 7.7, .7, 12, 2.)
        if t == 'd': P += q
        else: H.append(q)
        o.curve(BW, q, [(0, -.28), (0, 0)], Y, closed=t == 'w', uv='box', ang=30); o.curve(BW, q[1:-1], RING, Y, uv='par', ends=True, ang=30); put(o, 'fr_fandoor' if t == 'd' else 'fr_archwin', (lambda p, g: fan_door(p, g, 0, .68, GF, 7.7, 0.)) if t == 'd' else (lambda p, g: arch_win(p, g, 0, .68, GF+.75, 7.7, 0.)), BW, s, -.26, glass=True); light('room', BW, s, 7.2, -.8, 'gallery door or window, weak')
    o.poly(BW, P+[(XI+.27, GF), (XI+.27, 8.95), (-XI-.27, 8.95)], Y, 0., holes=H)
    for s in (1.06, 3.2, 4.35, 5.6, 6.76, 7.93, 10.28, 12.2):
        for k in (-1, 1): banded(o, BW, k*s-.24, k*s+.24, GF+.2, 8.75, .05, Y, .38)
    o.poly(G, [(-XI-.27, ZG-ZW), (XI+.27, ZG-ZW), (XI+.27, 0), (-XI-.27, 0)], Y, 8.8, plane='sd', flip=True)
    # main cornice round both pavilions and the gallery, zinc edge, roof
    o.tag = 'fr cornice'; oz = ZG-.24; g2 = ZG-(ZP-.24); O2 = [(-XB, ZG-36.5), (-XB, g2), (-XI, g2), (-XI, .24), (XI, .24), (XI, g2), (XB, g2), (XB, ZG-36.5)]
    O2 = [(-XB+.06, ZG-36.5), (-XB+.06, g2), (-XI-.03, g2), (-XI-.03, .24), (XI+.03, .24), (XI+.03, g2), (XB-.06, g2), (XB-.06, ZG-36.5)]
    o.mould(G, O2, [(0, 8.86), (.03, 8.87), (.03, 8.93)]+prof(.03, 8.93, ('ca', .12, .08), n=3)[1:]+[(.62, 9.02), (.62, 8.99), (.65, 8.99), (.65, 9.12), (.67, 9.13)]+prof(.67, 9.13, ('ov', .06, .07), n=2)[1:]+[(.74, 9.21)], Y, caps=(False, False)); o.mould(G, O2, [(.72, 9.2), (.77, 9.21), (.775, 9.26), (.74, 9.27), (.1, 9.36), (-.5, 9.38)], ZN, caps=(False, False), dens=.7)
    o.poly(G, [(-XB+.5, ZG-36.4), (XB-.5, ZG-36.4), (XB-.5, g2-.45), (XI+.4, g2-.45), (XI+.4, -.2), (-XI-.4, -.2), (-XI-.4, g2-.45), (-XB+.5, g2-.45)], ZN, 9.4, plane='sd', dens=.3)
    zinc_hip(o)
    # balustrade above: posts over the columns
    o.tag = 'fr roof'; off = .12; W_ = .26; yb, yk = 9.34, 10.42
    seg = [((-XB+.06, ZG-31.), (-XB+.06, g2), [ZG-28.8, ZG-26.3, ZG-24.0]), ((-XB+.06, g2), (-XI-.03, g2), [-17.99, -15.38]), ((-XI-.03, g2), (-XI-.03, .24), [2.34]), ((-XI-.03, .24), (XI+.03, .24), [-10.28, -7.93, -5.59, -3.175, -1.15, 1.15, 3.175, 5.59, 7.93, 10.28])]
    seg += [((XI+.03, .24), (XI+.03, g2), [2.34]), ((XI+.03, g2), (XB-.06, g2), [15.38, 17.99]), ((XB-.06, g2), (XB-.06, ZG-31.), [ZG-24.0, ZG-26.3, ZG-28.8])]
    BP = O2[:]; BP[0] = (BP[0][0], ZG-31.); BP[-1] = (BP[-1][0], ZG-31.)
    dd = off-.06
    for sgn in (1, -1):
        pl = BP if sgn > 0 else BP[::-1]; e = (dd if sgn > 0 else -dd)+.13
        o.mould(G, pl, [(e+u, v) for u, v in ((.03, yb), (.03, yb+.24), (0, yb+.28), (-.03, yb+.3))], SG, caps=(False, False), dens=.8)
        o.mould(G, pl, [(e+u, v) for u, v in ((-.04, yk-.17), (0, yk-.16), (0, yk-.13), (.03, yk-.11), (.03, yk-.03), (0, yk))], SG, caps=(False, False), dens=.8)
    for (a, b, ps) in seg:
        a, b = np.array(a), np.array(b); L = np.linalg.norm(b-a); t = (b-a)/L; hz = abs(t[0]) > .5; f = G.frame(a[0], a[1]) if hz else rot(G, (-1 if t[1] > 0 else 1)*pi/2, a[0], a[1]) if False else None
        nrm = np.array([-t[1], t[0]]); wn = np.array([-nrm[0], -nrm[1]]); o3 = np.array([-a[0], ZG-a[1]]); f = Line(o3[0], o3[1], wn[0], wn[1]); sg_ = 1.   # local frame of the segment: s along travel, d outward
        q = [abs((p-(a[0] if hz else a[1]))) for p in ps]; M = [0.]+sorted(q)+[L]
        for i, s in enumerate(M):
            if i == 0 or (i == len(M)-1): 
                if i == 0 and seg[0][0] is a: continue
            cr = i in (0, len(M)-1); dd = off-.06; w = W_ if not cr else .3
            if cr and i == 0: continue
            o.box(f, s-w, s+w, yb, yk+.02, dd-.2 if not cr else dd-.3, dd+.2 if not cr else dd+.12, SG, c=.02, top=False); o.mould(f, [(s-w, dd+.2), (s+w, dd+.2), (s+w, dd-.2), (s-w, dd-.2)], [(0, yk-.02), (.05, yk+.02), (.05, yk+.08), (0, yk+.12), (-.05, yk+.16)], SG, closed=True, top=yk+.16, dens=.8); finial(o, f, s, dd, yk+.16, 1.)
        for s0, s1 in zip(M, M[1:]):
            s0 += .3; s1 -= .3; m = max(1, int(round((s1-s0)/.27))); wide = hz and abs(a[0]+t[0]*(s0+s1)/2) < .5
            if wide: o.box(f, s0-.1, s1+.1, yb+.02, yk+.12, dd-.2, dd+.24, SG, c=.02); o.relief(f, (s0+s1)/2-.75, yb+.3, 1.5, .62, h_cartouche(24, 12, .1), SG, dd+.24, dens=.8)
            else: turned(o, f, [s0+(j+.5)*(s1-s0)/m for j in range(m)], dd, yb+.29, yk-.16-yb-.29, 1.12, mat=SL)
        o.poly(f, [(0, dd-.13), (L, dd-.13), (L, dd+.13), (0, dd+.13)], SG, yk, plane='sd', dens=.7); o.poly(f, [(0, dd-.1), (L, dd-.1), (L, dd+.1), (0, dd+.1)], SG, yb+.3, plane='sd', dens=.5); o.poly(f, [(0, dd-.09), (L, dd-.09), (L, dd+.09), (0, dd+.09)], SG, yk-.17, plane='sd', flip=True, dens=.5)
    figure_group(o, G.frame(0, off-.06), yk+.12)
    o.tag = 'floods'
    for sp in LAY4['spots']:
        if sp['id'][:4] == 'roof':
            k = 1 if sp['pos'][0] > 0 else -1; p = [k*13.35, 10.98, 21.72]; flood(o, p, sp['tgt'], 10.42)
            for u in (.85, 1.7): flood(o, [p[0]+k*u, p[1]-.02, p[2]], [sp['tgt'][0]+k*6, 0, -20], 10.42)
ZB_ = 29.9
def rail_unit(o, f):
    """1.2 m of the terrace railing: round hand rail, second rail with blocks, flat bars, one post"""
    h = .603; o.mould(f, [(-h, 0), (h, 0)], [(.03*math.cos(t), TF+.93+.03*math.sin(t)) for t in np.linspace(-pi/2, 1.5*pi, 9)], IG, caps=(False, False), dens=.5, ang=60, cell=(12, 8))
    for w, a, b in ((.04, .08, .095), (.04, .82, .835)): o.mould(f, [(-h, 0), (h, 0)], rrail(w, TF+a, TF+b), IG, caps=(False, False), dens=.4, cell=(12, 5))
    S = [(-.6+.12*i, TF-.01, TF+(.92 if i == 0 else .825), 0., .035 if i == 0 else .028, .035 if i == 0 else .01) for i in range(10)]; sticks(o, f, S)
    with fine(o): boxes(o, f, [(q[0]-.018, q[0]+.018, TF+.835, TF+.9, -.012, .012) for q in S[1:]], IG)

def french(o, f, c, a, y0, ys, b, d):
    """wide arched French window: double door with a curved head between side lights, radial bars above"""
    q = earch(c, a+.02, y0, ys, b+.02, 16); o.curve(f, q, [(-.1, d), (-.1, d+.06), (0, d+.06)], WW, closed=True, uv='box', dens=.6)
    o.slab(f, rect(c-a+.04, c+a-.04, y0+.02, y0+.55), d-.02, d+.035, WW, c=.012); X = (-.82, -.42, 0., .42, .82)
    hd = lambda x: ys-.12+.34*math.cos(min(1., abs(x)/.46)*pi/2) if abs(x) <= .46 else ys-.12
    for x in X[1:4]: bar(o, f, (c+x, y0+.05), (c+x, hd(x)), .1 if x == 0 else .075, d, d+.06, WW)
    top = [(c+x, hd(x)) for x in np.linspace(-.44, .44, 11)]; o.curve(f, [(c-a+.05, ys-.12)]+top+[(c+a-.05, ys-.12)], [(-.05, d), (-.05, d+.065), (.05, d+.065), (.05, d)], WW, uv='box', dens=.5)
    for x0, x1 in zip(X, X[1:]):
        x0, x1 = max(x0, -a+.06), min(x1, a-.06); hh = min(hd(x0*.98), hd(x1*.98)) if abs(x0+x1)/2 > .45 else max(hd(x0), hd(x1))-.02; quads(o, f, [rect(c+x0, c+x1, y0+.55, min(hh, ys+.2))], d+.012)
        for v in (y0+.95, y0+1.3): bar(o, f, (c+x0, v), (c+x1, v), .03, d+.005, d+.04, WW)
    n = 8; r0 = .5; E = [pi-pi*k/n for k in range(n+1)]; R = lambda t: 1/((abs(math.cos(t))/(a+.02))**2.12+(abs(math.sin(t))/(b+.02))**2.12)**(1/2.12); hb = lambda t: (r0*.95*math.cos(t), max(-.12, .24*math.sin(t)-.02))
    for t0, t1 in zip(E, E[1:]):
        p0, p1 = hb(t0), hb(t1); r_0, r_1 = R(t0)*1.02, R(t1)*1.02; quads(o, f, [[(c+p0[0], ys+p0[1]), (c+r_0*math.cos(t0), ys+r_0*math.sin(t0)), (c+r_1*math.cos(t1), ys+r_1*math.sin(t1)), (c+p1[0], ys+p1[1])]], d+.012)
    for t in E[1:-1]: p = hb(t); bar(o, f, (c+p[0], ys+p[1]), (c+(R(t)-.05)*math.cos(t), ys+(R(t)-.05)*math.sin(t)), .035, d+.005, d+.05, WW)

def zinc_hip(o):
    """low hipped sheet roofs behind the balustrade"""
    y = 9.45
    def hip(x0, x1, z0, z1, h, ins):
        f = Line(0, 0, 0, -1); o.mould(f, [(-x1, -z0), (-x0, -z0), (-x0, -z1), (-x1, -z1)], [(0, y), (0, y+.12), (-ins, y+h)], ZN, closed=True, top=y+h, dens=.3)
    hip(-19.9, 19.9, 27.6, 36.4, 1.5, 3.9)
    for k in (-1, 1): a, b = sorted((k*13.4, k*19.9)); hip(a, b, 22.9, 34., 1.35, 3.0)

def sculpt(o, f, prims, k=.05, res=.03, mat=SG, noise=.012, seed=1):
    """small figures in stone: smooth union of ellipsoids ('e', centre, radii, tilt) and tapered capsules ('c', a, b, ra, rb), polygonised by marching cubes"""
    from skimage.measure import marching_cubes
    lo = np.min([np.array(p[1])-max(p[2]) if p[0] == 'e' else np.minimum(p[1], p[2])-max(p[3:5]) for p in prims], 0)-.06; hi = np.max([np.array(p[1])+max(p[2]) if p[0] == 'e' else np.maximum(p[1], p[2])+max(p[3:5]) for p in prims], 0)+.06
    n = np.ceil((hi-lo)/res).astype(int)+1; X = np.stack(np.meshgrid(*[lo[i]+res*np.arange(n[i]) for i in range(3)], indexing='ij'), -1).astype(np.float32); D = None
    for p in prims:
        if p[0] == 'e':
            q = X-np.array(p[1], np.float32); t = p[3] if len(p) > 3 else 0.; c, s_ = math.cos(t), math.sin(t); q = np.stack([q[..., 0]*c+q[..., 1]*s_, -q[..., 0]*s_+q[..., 1]*c, q[..., 2]], -1); r = np.array(p[2], np.float32); l = np.linalg.norm(q/r, axis=-1); d = (l-1)*l/np.maximum(np.linalg.norm(q/r**2, axis=-1), 1e-4)
        else:
            a, b = np.array(p[1], np.float32), np.array(p[2], np.float32); u = b-a; t = np.clip(((X-a)@u)/(u@u), 0, 1); d = np.linalg.norm(X-a-t[..., None]*u, axis=-1)-(p[3]+(p[4]-p[3])*t)
        if D is None: D = d
        else: h = np.clip(.5+.5*(D-d)/k, 0, 1); D = D*(1-h)+d*h-k*h*(1-h)
    x, y, z = X[..., 0], X[..., 1], X[..., 2]; D = D+noise*(np.sin(x*31+seed)*np.sin(y*27+1.7)*np.sin(z*35+.6)+.5*np.sin(x*61+y*53+seed)*np.sin(z*57+y*11))
    v, t, nn, _ = marching_cubes(D, 0., spacing=(res,)*3); v = v+lo; e1 = v[t[:, 1]]-v[t[:, 0]]; N = np.cross(e1, v[t[:, 2]]-v[t[:, 0]]); g = nn[t].mean(1)
    fl = (N*g).sum(1) > 0; t[fl] = t[fl][:, ::-1]; N[fl] *= -1; ar = np.linalg.norm(N, axis=1); t, N = t[ar > 1e-9], N[ar > 1e-9]
    with fine(o):
        for m, sg_ in ((N[:, 2] >= 0, 1), (N[:, 2] < 0, -1)):          # front and back get one lightmap chart each
            tt = t[m]; us, inv = np.unique(tt, return_inverse=True); w = v[us]; tt = inv.reshape(-1, 3); Q = w[tt]; o.emit(f, w, tt.tolist(), mat, boxuv(Q, N[m]).reshape(-1, 2), (Q[:, :, :2]*[sg_, 1]).reshape(-1, 2), .7, 80.)

def figure_group(o, f, y): put(o, 'fr_group', lambda p, g: figure_group_(p, g, 0), f, y=y)
def figure_group_(o, f, y):
    """stone group on the middle of the balustrade: two seated figures leaning on a crowned shield"""
    P = [('e', (0, .4, .02), (.27, .42, .1)), ('e', (0, .84, .0), (.17, .1, .1)), ('c', (-1.3, .07, .02), (1.3, .07, .02), .11, .11), ('e', (0, .98, 0), (.07, .1, .07))]
    for e in (-1, 1):
        q = lambda x, y_, z: (e*x, y_, z)
        P += [('e', q(.45, .5, .0), (.17, .27, .15), -e*.3), ('e', q(.4, .7, .02), (.19, .12, .14), -e*.2), ('c', q(.39, .8, .02), q(.37, .88, .03), .055, .05), ('e', q(.36, .98, .05), (.085, .11, .095)), ('e', q(.37, 1.03, .0), (.1, .085, .1)),
              ('c', q(.5, .27, .06), q(.86, .4, .14), .13, .095), ('c', q(.86, .4, .14), q(1.02, .1, .16), .09, .06), ('c', q(.5, .22, .0), q(.95, .2, .02), .13, .09), ('c', q(.95, .2, .02), q(1.24, .12, .06), .085, .055), ('c', q(1.02, .1, .16), q(1.12, .09, .22), .055, .045),
              ('c', q(.56, .74, .04), q(.72, .52, .1), .062, .05), ('c', q(.72, .52, .1), q(.8, .44, .16), .05, .042), ('c', q(.27, .72, .08), q(.12, .82, .1), .058, .045), ('e', q(.66, .16, -.02), (.34, .14, .17)), ('c', q(.6, .6, -.08), q(.9, .14, -.1), .07, .09), ('c', q(.24, .2, .12), q(.42, .1, .16), .06, .07)]
    sculpt(o, f, [(p[0], (p[1][0], p[1][1]+y, p[1][2]))+((p[2],) if p[0] == 'e' else ((p[2][0], p[2][1]+y, p[2][2]),))+tuple(p[3:]) for p in P], .05, .042)

def putti(o, f, y): put(o, 'fr_putti', lambda p, g: putti_(p, g, 0), f, y=y)
def putti_(o, f, y):
    """pair of children on the parapet where the wing meets the block"""
    o.box(f, -.6, .6, y-.02, y+.14, -.25, .25, SG, c=.02, bottom=True); y += .12; P = [('e', (0, .2, -.02), (.42, .2, .15)), ('e', (0, .5, -.04), (.16, .2, .11))]
    for e in (-1, 1):
        q = lambda x, y_, z: (e*x, y_, z)
        P += [('e', q(.24, .62, .02), (.12, .2, .11), e*.12), ('e', q(.24, .46, .05), (.12, .11, .12)), ('c', q(.23, .8, .02), q(.22, .86, .03), .05, .05), ('e', q(.21, .98, .04), (.1, .115, .105)), ('e', q(.22, 1.02, .0), (.115, .1, .11)), ('c', q(.27, .4, .08), q(.38, .3, .2), .085, .07), ('c', q(.38, .3, .2), q(.4, .04, .17), .065, .05),
              ('c', q(.18, .38, .08), q(.14, .22, .2), .08, .065), ('c', q(.14, .22, .2), q(.16, .02, .18), .062, .05), ('c', q(.34, .74, .03), q(.44, .52, .08), .05, .042), ('c', q(.13, .74, .05), q(.0, .62, .12), .05, .042)]
    sculpt(o, f, [(p[0], (p[1][0], p[1][1]+y, p[1][2]))+((p[2],) if p[0] == 'e' else ((p[2][0], p[2][1]+y, p[2][2]),))+tuple(p[3:]) for p in P], .035, .034, seed=3)

# ================================================================== LOWER TERRACE, STEPS
VB = [(.075, 0), (.075, .1), (.045, .14), (.06, .2), (.092, .34), (.086, .46), (.052, .64), (.038, .78), (.052, .82), (.052, .87), (.075, .9), (.075, 1.)]
def heavy_balustrade(o, f, s0, s1, d=0., y=PL, h=.78, p0=True, p1=True, low=.44):
    """stone balustrade of the lower terrace: panelled piers, flat dies between groups of three stout balusters"""
    w = .3; yb = y+.13; yk = y+h; dn = y-low
    for q in ([(s0, d+w/2), (s1, d+w/2)], [(s1, d-w/2), (s0, d-w/2)]):
        o.mould(f, q, [(.05, y-.03), (.05, y+.06), (.02, y+.1), (-.03, yb)], SL, caps=(False, False)); o.mould(f, q, [(-.04, yk-.17), (.0, yk-.16), (.0, yk-.12), (.035, yk-.1), (.045, yk-.07), (.045, yk-.02), (.02, yk)], SL, caps=(False, False))
    for yy, hh_, fl in ((yk, .17, False), (yb, .12, False), (yk-.17, .11, True)): o.poly(f, [(s0, d-hh_), (s1, d-hh_), (s1, d+hh_), (s0, d+hh_)], SL, yy, plane='sd', flip=fl, dens=.8)
    L = s1-s0; pr = .21; a, b = s0+(pr*2 if p0 else 0), s1-(pr*2 if p1 else 0); n = max(1, int(round((b-a)/1.02))); g = (b-a)/n
    for i in range(n):
        q0 = a+i*g+(.09 if i or not p0 else .0); q1 = a+(i+1)*g-(.09 if i < n-1 or not p1 else .0); m = 3 if q1-q0 > .55 else 2 if q1-q0 > .3 else 1
        for j in range(m): put(o, 'fr_baluster_t', lambda p, g: p.lathe(g, 0, 0, [(r, t*.48) for r, t in VB], SL, n=12, cell=(6, 9)), f, q0+(j+.5)*(q1-q0)/m, d, yb, (yk-.17-yb)/.48)
        if i < n-1: o.box(f, a+(i+1)*g-.085, a+(i+1)*g+.085, yb-.01, yk-.15, d-.11, d+.11, SL, c=.01, top=False)
    for ok, s in ((p0, s0+pr), (p1, s1-pr)):
        if not ok: continue
        o.box(f, s-pr, s+pr, y-.03, yk-.1, d-.2, d+.2, SL, c=.012, top=False); o.mould(f, [(s-pr, d+.2), (s+pr, d+.2), (s+pr, d-.2), (s-pr, d-.2)], [(0, yk-.12), (.03, yk-.1), (.04, yk-.07), (.04, yk-.01), (.01, yk+.03)], SL, closed=True, top=yk+.03)
        o.curve(f, rect(s-pr+.08, s+pr-.08, yb+.1, yk-.2), [(-.03, d+.2), (-.03, d+.215), (0, d+.215), (0, d+.2)], SL, closed=True, uv='box', dens=.6)
    # ledge and plinth wall on the outside
    o.mould(f, [(s0, d+.15), (s1, d+.15)], [(.16, dn-.08), (.16, y-.16), (.19, y-.15), (.19, y-.07), (.16, y-.04), (-.02, y-.03)], SG, caps=(True, True))

def terrace_half(o):
    """lower terrace x 0..-25.1, z 15.1..20.8; balustrades with gaps for the three flights"""
    o.tag = 'fr lower terrace'; zb = 15.62; T = Line(0, zb, 0, -1)
    seg_bal(o, (-5.41, zb+.03), (-7.9, zb+.42), p0=False); seg_bal(o, (-10.1, zb+.42), (-12.7, zb), p1=False); seg_bal(o, (-12.7, zb), (-16.9, zb), p0=True, p1=True); seg_bal(o, (-16.9, zb), (-20.6, zb), p0=False, p1=True); seg_bal(o, (-20.6, zb), (-21.9, zb+.38), p0=False, p1=False); seg_bal(o, (-21.9, zb+.38), (-22.75, zb+1.0), p0=False)
    seg_bal(o, (-24.75, 17.9), (-24.75, 21.4)); seg_bal(o, (-24.75, 21.4), (-24.75, 24.9), p0=False)
    kiosk(o)

def terrace_middle(o):
    """balustrade of the bowed middle, across the axis"""
    o.tag = 'fr lower terrace'; R = 26.87; a = math.asin(5.2/R); B = Arc(0, 15.112+R, R, pi-a, True, 1.3); heavy_balustrade(o, B, 0., 2*a*R)
    for s in np.linspace(0, 2*a*R, 17): p = B.map(np.array([[s, 0, 0]]))[0]; COL['circles'].append([p[0], p[2], .3])

def seg_bal(o, a, b, **k):
    a, b = np.array(a, float), np.array(b, float); t = (b-a)/np.linalg.norm(b-a); n = np.array([-t[1], t[0]])        # travel with the pool on the left: s to the right for a viewer outside
    n = -n if np.dot(n, (a+b)/2-np.array([-12., 24.])) < 0 else n; f = Line(a[0], a[1], n[0], n[1]); L = float(np.linalg.norm(b-a)); q = f.map(np.array([[L, 0, 0]]))[0]
    if np.hypot(q[0]-b[0], q[2]-b[1]) > .01: f = Line(b[0], b[1], n[0], n[1]); k = dict(p0=k.get('p1', True), p1=k.get('p0', True))
    heavy_balustrade(o, f, 0., L, **k); m = max(2, int(L/.7))
    for i in range(m+1): p = a+(b-a)*i/m; COL['circles'] += [[p[0], p[1], .3], [-p[0], p[1], .3]]

def kiosk(o):
    """dark cafe kiosk on the side strip of the terrace"""
    o.tag = 'fr kiosk'; S = Line(-24.25, 0, -1, 0); z0, z1 = 20.9, 25.2; w = 2.9
    o.box(S, z0, z1, PL, 2.75, -w, 0, WD, c=.02, top=True); boxes(o, S, [(z0-.045, z1+.045, y, y+.07, -.01, .045) for y in np.arange(2.3, 2.85, .11)], WD); boxes(o, Line(0, z0, 0, -1), [(24.25-w-.02, 24.295, y, y+.07, -.01, .045) for y in np.arange(2.3, 2.85, .11)], WD); boxes(o, Line(0, z1, 0, 1), [(-24.295, -24.25+w, y, y+.07, -.01, .045) for y in np.arange(2.3, 2.85, .11)], WD); o.box(S, z0-.1, z1+.1, 2.86, 2.93, -w-.1, .1, IB, c=.01, bottom=True)
    quads(o, S, [rect(z0+.25+k*1.27, z0+1.45+k*1.27, 1.45, 2.22) for k in range(3)], .012); o.box(S, z0+.1, z1-.1, 1.3, 1.38, 0, .28, WD, c=.01, back=False, bottom=True)
    o.box(S, 22.1, 22.95, 2.95, 3.6, -1.6, -1.25, WW, c=.02, dens=.6); o.disc(S, 22.42, 3.28, [(.25, -1.25), (.25, -1.235), (.22, -1.235), (.22, -1.262), (0, -1.262)], IB, n=16, cell=(12, 5)); boxes(o, S, [(22.2+k*.55, 22.25+k*.55, 2.92, 2.96, -1.6, -1.2) for k in (0, 1)], IB)
    F = Line(0, z0, 0, -1); quads(o, F, [rect(21.55+k*1.3, 22.75+k*1.3, 1.2, 2.22) for k in range(2)], .012); light('lamp', S, (z0+z1)/2, 2.2, -.6, 'kiosk interior, warm, weak')

def platform():
    """raised levels in plan: lower terrace, porch corner, narrow platform in front of the tower and the short arcade"""
    poly = lambda path, S, d: [tuple(path.map(np.array([[s, 0, d]]))[0][[0, 2]]) for s in S]
    zb = 15.62-.33; mid = [(-s, zb-(d-0.)) for s, d in [(s, max(0., (1.05-(16.9-math.sqrt(16.9**2-min(s, 5.2)**2)))*.62-.137)) for s in np.linspace(0, 5.2, 7)]]
    T = sg.Polygon([(0, 21.5)]+mid+[(-5.2, zb), (-8., zb+.4), (-10., zb+.4), (-12.7, zb), (-20.7, zb), (-22.3, zb+.5), (-23.9, 16.9), (-25.05, 18.), (-25.05, 25.3), (-25.05, 27.0), (-26.5, 28.9), (-26.5, 29.5), (-20., 29.5), (-20., 21.5), (-12.3, 21.5), (-12.3, 22.45), (-5.2, 22.45), (-5.2, 21.5)])
    A = sg.Polygon(poly(WP, np.linspace(3.4, 6.45, 4), .45)+poly(WP, np.linspace(6.45, 3.4, 4), -.6)).buffer(.02)
    B = sg.Polygon(poly(WP, np.linspace(30.9, 36.9, 6), 1.15)+poly(TP, np.linspace(.6, 8.3, 7), 1.35)+poly(OA, np.linspace(1.2, 14.6, 9), 2.0)+poly(OA, np.linspace(14.85, 0., 9), -.6)+poly(TP, np.linspace(8.66, 0, 5), -.6)+poly(WP, np.linspace(37., 30.7, 5), -.6)).buffer(0)
    A = A.union(sg.Polygon([(-25.0, 26.4), (-27.0, 27.3), (-27.4, 28.9), (-24.9, 28.9)])).buffer(0)
    return T.union(A).buffer(0), B

def grounds(o):
    global FOOTPRINT
    o.tag = 'fr steps'; T, B = platform(); W = Line(0, 0, 0, 1); poly = lambda path, S, d: [tuple(path.map(np.array([[s, 0, d]]))[0][[0, 2]]) for s in S]
    back = sg.Polygon(poly(WP, np.linspace(-1., 37.2, 24), .02)+poly(TP, np.linspace(0, 8.66, 6), .08)+poly(OA, np.linspace(0., 14.9, 12), .02)+[(-75, 5), (-75, 45), (-15, 45), (-15, 28.6)]).buffer(0)
    # terrace floor and its three flights: only next to the gaps of the balustrade
    fl = T.difference(back); paving(o, W, fl); FLOORS.append((PL, fl))
    un = [fl]
    for c, r in ((( -9.0, 16.05), 1.25), ((-23.55, 17.35), 1.05), ((-25.9, 27.6), 1.3)):
        core = sg.Point(c).buffer(r, resolution=12); 
        if c[0] == -9.0: core = sg.box(-10.05, 15.4, -7.95, 17.).buffer(.2)
        prev = fl
        for i in range(1, 4):
            yy = PL-PL/4*i*1.; reg = core.buffer(.34*i, resolution=12).difference(back).union(fl); ring = reg.difference(prev.buffer(-.02)); h = PL/4
            for g in (ring.geoms if hasattr(ring, 'geoms') else [ring]):
                if g.area > .03: o.poly(W, np.array(g.exterior.coords)[:-1], SL, yy, plane='sd', dens=.8); FLOORS.append((yy, g))
            riser(o, W, prev, reg, yy, yy+h, back); prev = prev.union(reg)
        riser(o, W, prev, None, 0., PL/4, back, near=core.buffer(1.3)); un.append(prev)
    riser(o, W, fl, None, 0., PL, back, avoid=unary_union([sg.box(-10.6, 14, -7.4, 17), sg.Point(-23.55, 17.35).buffer(1.5), sg.Point(-25.9, 27.6).buffer(2.1)]))
    # platform of the tower and the short arcade
    fb = B.difference(back.buffer(-.55)); o.poly(W, np.array(fb.exterior.coords)[:-1], GR, PL, plane='sd'); FLOORS.append((PL, fb)); prev = fb
    for i in range(1, 3):
        yy = PL-PL/3*i; reg = B.buffer(.38*i, resolution=8).difference(back); ring = reg.difference(prev.buffer(-.02))
        for g in (ring.geoms if hasattr(ring, 'geoms') else [ring]):
            if g.area > .03: o.poly(W, np.array(g.exterior.coords)[:-1], SL, yy, plane='sd', dens=.8); FLOORS.append((yy, g))
        riser(o, W, prev, reg, yy, yy+PL/3, back); prev = prev.union(reg)
    riser(o, W, prev, None, 0., PL/3, back); un.append(prev)
    FOOTPRINT = unary_union(un).union(back.intersection(sg.box(-75, 5, 0, 30))).buffer(.01); HOLES.append(FOOTPRINT); from shapely.affinity import scale as sc_; HOLES.append(sc_(FOOTPRINT, -1, 1, origin=(0, 0)))
    # urn on a high pedestal beside the round steps
    p = WP.map(np.array([[30.35, 0, .62]]))[0]; f = Line(p[0], p[2], *WP.frame(30.35).n); o.box(f, -.34, .34, -.02, .16, -.34, .34, SL, c=.02); o.box(f, -.27, .27, .16, 1.32, -.27, .27, SL, c=.015, top=False); o.mould(f, [(-.27, .27), (.27, .27), (.27, -.27), (-.27, -.27)], [(0, 1.3), (.04, 1.33), (.06, 1.38), (.06, 1.44), (0, 1.47)], SL, closed=True, top=1.47); put(o, 'fr_urn', lambda p, g: vase(p, g, 0, 0, 0, .95, 20, SL, 1.), f, y=1.47); COL['circles'] += [[p[0], p[2], .4], [-p[0], p[2], .4]]

def paving(o, W, fl, p=.42, w=.125, x0=-24.2, z0=15.95, nz=11):
    """light square tiles in a grid of dark bands; stone border where the outline is not rectangular"""
    nx = int(-x0/p); V, F, uv, used = [], [], [], []; h = .004
    for i in range(nx):
        for j in range(nz):
            a, c = x0+i*p+w, z0+j*p+w; b, d = a+p-w, c+p-w
            if not fl.contains(sg.box(a-w, c-w, b+w, d+w)): continue
            k = len(V); V += [(a, PL+h, d), (b, PL+h, d), (b, PL+h, c), (a, PL+h, c)]; F.append([k, k+1, k+2, k+3]); uv += [(a, -d), (b, -d), (b, -c), (a, -c)]; used.append(sg.box(a-w, c-w, b+w, d+w))
    U = unary_union(used).buffer(-.001, join_style=2); o.emit(W, np.array(V), F, SL, uv, uv, 1., 30.)
    for g, mat in ((U, 'tile_dark'), (fl.difference(U), GR)):
        for q in (g.geoms if hasattr(g, 'geoms') else [g]):
            if q.area > .01: o.poly(W, np.array(q.exterior.coords)[:-1], mat, PL, holes=[np.array(r.coords)[:-1] for r in q.interiors], plane='sd')

def riser(o, W, reg, below, y0, y1, back, avoid=None, near=None):
    """vertical faces with a small nosing along the free edge of a level"""
    from shapely.ops import linemerge
    b = reg.boundary.difference(back.buffer(.04)).difference(sg.box(-.02, 0, .5, 40))
    if avoid is not None: b = b.difference(avoid)
    if near is not None: b = b.intersection(near)
    if below is not None: b = b.intersection(below.buffer(-.03))
    if b.is_empty: return
    b = linemerge(b) if b.geom_type == 'MultiLineString' else b
    for l in (b.geoms if hasattr(b, 'geoms') else [b]):
        if l.geom_type != 'LineString' or l.length < .08: continue
        c = np.array(l.simplify(.006).coords); m = l.interpolate(l.length*.5); m2 = l.interpolate(l.length*.5+.01); t = np.array([m2.x-m.x, m2.y-m.y]); t /= max(1e-9, np.linalg.norm(t))
        if reg.contains(sg.Point(m.x-t[1]*.04, m.y+t[0]*.04)): c = c[::-1]
        o.mould(W, [tuple(p) for p in c], [(-.02, y0-.03), (-.02, y1-.05), (0, y1-.045), (0, y1-.012), (-.012, y1+.001)], SL, caps=(False, False), dens=.8)

# ================================================================== BUILD
def build():
    global FOOTPRINT
    LIGHTS.clear(); FLOORS.clear(); PLACE.clear(); o = O['facade_francsek']; t = O['balustrade_terrace']; n, m = len(o.p), len(t.p); C, B = COL['circles'], COL['boxes']; nc, nb_, nh = len(C), len(B), len(HOLES)
    wing(o); tower(o); outer(o); centre_half(o); terrace_half(t); grounds(t); mirror(o, n); mirror(t, m); PLACE.extend([[q[0], -q[1], q[2], q[3], -q[4]]+q[5:] for q in PLACE]); centre_whole(o); terrace_middle(t)
    for path, a, b, st, r in ((WP, 4.4, 37., .8, .62), (TP, .3, 8.5, .8, .6), (OA, .2, 14.8, .8, .6)):
        for s in np.arange(a, b, st): p = path.map(np.array([[s, 0., -.45]]))[0]; C += [[p[0], p[2], r], [-p[0], p[2], r]]
    for s in np.arange(8.5, 31., 3.4):
        for q in (-1.2, -.4, .4, 1.2): p = WP.map(np.array([[s+q, 0, -.12]]))[0]; C += [[p[0], p[2], .42], [-p[0], p[2], .42]]
    for k in (-1, 1):
        def bx(x0, z0, x1, z1): a, b = sorted((k*x0, k*x1)); B.append([a, z0, b, z1])
        bx(12.2, 20.4, 21.05, 30); bx(5., 22.2, 12.3, 30); bx(20.9, 26., 24.6, 30); bx(21.3, 20.85, 24.35, 25.3)
        for s in (6.3, 8., 9.7, 11.4): C.append([k*s, ZF+.25, .28])
    B.append([-4.6, 20.35, 4.6, 30]); C.append([0, 21.6, 1.95]); C += [[-24.95, 25.75, .5], [24.95, 25.75, .5], [-5.0, 21.7, .35], [5.0, 21.7, .35]]
    # shift to the axis of the buildings
    for p in o.p[n:]+t.p[m:]: p['W'] = p['W']+np.array([AX, 0., 0.])
    for q in PLACE: q[1] += AX
    if not INSTANCED: expand()
    for c in C[nc:]: c[0] += AX
    for b in B[nb_:]: b[0] += AX; b[2] += AX
    from shapely.affinity import translate
    for i in range(nh, len(HOLES)): HOLES[i] = translate(HOLES[i], AX, 0)
    FOOTPRINT = unary_union(HOLES[nh:]); L = LIGHTS[:]; LIGHTS.clear(); F = FLOORS[:]; FLOORS.clear()
    for k, q, note in L: LIGHTS.append((k, [round(AX+q[0], 2)]+q[1:], note)); LIGHTS.append((k, [round(AX-q[0], 2)]+q[1:], note)) if abs(q[0]) > .05 else None
    for y, g in sorted(F, key=lambda t: -t[0]):
        for q in (g.geoms if hasattr(g, 'geoms') else [g]):
            if q.geom_type != 'Polygon' or q.area < .02: continue
            c = [(round(a, 3), round(b, 3)) for a, b in q.simplify(.015).exterior.coords[:-1]]
            FLOORS.append([round(float(y), 3), [[round(AX+a, 3), b] for a, b in c]]); FLOORS.append([round(float(y), 3), [[round(AX-a, 3), b] for a, b in c[::-1]]])
    json.dump(dict(floors=FLOORS, lights=LIGHTS, note='both sides; floors [y, outline x,z], first hit from the top wins'), open(os.path.dirname(os.path.abspath(__file__))+'/v3_fr/lights_floors.json', 'w')); json.dump(placements(), open(os.path.dirname(os.path.abspath(__file__))+'/v3_fr/fr_instances.json', 'w'), separators=(',', ':'))
