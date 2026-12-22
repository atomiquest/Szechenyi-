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

exec(open(ROOT+'/build/arch/arch3.py').read())
