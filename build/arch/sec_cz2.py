# second half of sec_cz.py (executed inside it): apse, drum, turrets, hall gable, cascade, statue platforms, pool rims, paving
AR = 12.5; AZ = -26.1; APX = Arc(AX, AZ, AR, 0., True, .85); SD = lambda deg, r=AR: r*math.radians(deg)
def white_window(o, path, c, r, y0, ys, d0, depth, rev=Y, mat=WW):
    """apse window: three casements with fine bars, fan light with an inner half round, all in white wood"""
    P = arch(c, r, y0, ys, n=20); o.curve(path, P, [(0, d0-depth), (0, d0)], rev, closed=True, uv='box', ang=30); d = d0-depth+.03; f = lambda q, a: (c+q*math.cos(a), ys+q*math.sin(a))
    o.curve(path, P, [(-.09, d), (-.09, d+.06), (-.02, d+.07), (0, d+.05)], mat, closed=True, uv='box', dens=.6)
    bar(o, path, (c-r, ys), (c+r, ys), .13, d, d+.075, mat, .5); m = r*.36
    for e in (-1, 1): bar(o, path, (c+e*m, y0), (c+e*m, ys), .12, d, d+.075, mat, .5)
    for a, b in ((-r+.09, -m-.06), (-m+.06, m-.06), (m+.06, r-.09)):       # casements
        o.curve(path, rect(c+a, c+b, y0+.09, ys-.065), [(-.045, d), (-.045, d+.05), (0, d+.05)], mat, closed=True, uv='box', dens=.4); X = np.linspace(c+a+.04, c+b-.04, 4); k = ys-y0-.24; H = [y0+.13, y0+.13+k*.22, y0+.13+k*.74, ys-.1]
        for x in X[1:-1]: bar(o, path, (x, H[0]), (x, H[-1]), .018, d, d+.02, mat, .3)
        for y in H[1:-1]: bar(o, path, (X[0], y), (X[-1], y), .018, d, d+.018, mat, .3)
        for i in range(3):
            for j in range(3): pane(o, path, rect(X[i], X[i+1], H[j], H[j+1]), d+.004)
    q0 = r*.36; o.curve(path, [f(q0, pi-pi*i/12) for i in range(13)], [(-.055, d), (-.055, d+.07), (.055, d+.07), (.055, d)], mat, uv='box', dens=.4)
    o.curve(path, [f(r*.72, pi-pi*i/16) for i in range(17)], [(-.009, d), (-.009, d+.018), (.009, d+.018), (.009, d)], mat, uv='box', dens=.3); N = 8
    for k in range(1, N): a = pi*k/N; bar(o, path, f(q0, a), f(r-.04, a), .06, d, d+.055, mat, .4)
    for k in range(N):
        a0, a1 = pi-pi*k/N, pi-pi*(k+1)/N
        for u, v in ((q0, r*.72), (r*.72, r*.985)): pane(o, path, [f(u, a0), f(v, a0), f(v, a1), f(u, a1)], d+.004)
    for a0, a1 in ((pi, pi/2), (pi/2, 0)): pane(o, path, [(c, ys), f(q0, a0), f(q0*1.05, (a0+a1)/2), f(q0, a1)], d+.004)
    for x in (c-q0*.33, c+q0*.33): bar(o, path, (x, ys), (x, ys+q0*.9), .018, d, d+.018, mat, .3)

GUT = [(.70, YT), (.79, YT), (.84, YT+.05), (.84, YT+.13), (.81, YT+.13), (.8, YT+.06), (.6, YT+.05)]
def apse(o):
    tagged(o, 'apse'); P = APX; e = SD(90); r, y0, ys = 1.3, 5.12, 6.36; ya = 7.96; W = [SD(24.3*k) for k in range(-3, 4)]; pil = [SD(24.3*k+12.15) for k in range(-4, 4)]; pw = 1.6
    for i, c in enumerate(W):
        a, b = c-SD(12.15)+pw/2, c+SD(12.15)-pw/2; flat(o, P, a, b, 2.0, ya+.05, 0., holes=[arch(c, r, y0, ys, n=20)]); white_window(o, P, c, r, y0, ys, 0, .58)
        # raised surround: ring, wide outer band with ears at the impost and curved cheeks below, thin fillets
        R1 = 1.98; band_ = [(c+R1*math.cos(pi*j/18), ys+.02+R1*.93*math.sin(pi*j/18)) for j in range(19)]
        cheek = [(R1, ys), (R1, ys-.12), (R1-.12, ys-.12), (R1-.12, ys-.3), (R1-.03, ys-.42), (R1-.14, ys-.62), (R1-.3, ys-.8), (R1-.32, y0+.1), (R1-.32, y0)]
        ring = [(c+r*math.cos(pi-pi*j/20), ys+r*math.sin(pi*j/20)) for j in range(21)]
        o.poly(P, [(c-r, y0)]+ring+[(c+r, y0)]+[(c+x, y) for x, y in cheek[::-1]]+band_[1:-1]+[(c-x, y) for x, y in cheek], Y, .05)
        o.curve(P, [(c-x, y) for x, y in cheek[::-1]]+band_[::-1][1:-1]+[(c+x, y) for x, y in cheek], [(-.02, .05), (0, .035), (0, -.01)], Y, uv='box', ang=30, dens=.7); o.curve(P, [(c-r, y0)]+ring+[(c+r, y0)], [(0, 0), (0, .05), (.03, .075), (.2, .075), (.22, .1), (.27, .1), (.3, .05)], Y, uv='par', ang=30)
        for k in (-1, 1):       # stepped impost blocks
            q = lambda u0, u1: tuple(sorted((c+k*u0, c+k*u1))); o.slab(P, rect(*q(r+.0, r+.46), ys-.34, ys-.02), .04, .12, Y, c=.015); o.slab(P, rect(*q(r+.0, r+.3), ys-.6, ys-.36), .04, .1, Y, c=.012); o.slab(P, rect(*q(r+.08, r+.22), ys-.76, ys-.62), .04, .09, Y, c=.01)
        kb, kt = ys+r-.04, 8.46; o.slab(P, [(c-.2, kb), (c+.2, kb), (c+.34, kt), (c-.34, kt)], -.02, .16, Y, c=.02); o.slab(P, [(c-.4, kt-.12), (c+.4, kt-.12), (c+.4, kt+.02), (c-.4, kt+.02)], -.02, .22, Y, c=.02)
        for q in (-1, 0, 1): o.curve(P, [(c+q*.1, kb+.05), (c+q*.17, kt-.18)], [(-.045, .15), (-.03, .185), (.03, .185), (.045, .15)], Y, uv='par', ends=True, dens=.5)
        o.mould(P, [(a, 0), (b, 0)], [(0, 4.82), (.025, 4.83), (.025, 5.08), (.0, 5.1)], Y, dens=.7); o.mould(P, [(a, 0), (b, 0)], [(0, 2.92), (.02, 2.93), (.02, 3.12), (0, 3.13)], Y, dens=.7)
        o.mould(P, [(c-r-.06, 0), (c+r+.06, 0)], [(-.01, y0-.05), (.05, y0-.045), (.055, y0-.005), (-.55, y0+.02)], ZN, dens=.6)
        u = 1.02; o.poly(P, rect(c+u-.17, c+u+.17, 8.24, 8.52), IB, .004, dens=.4); o.curve(P, rect(c+u-.17, c+u+.17, 8.24, 8.52), [(-.02, 0), (-.02, .02), (.015, .02), (.015, 0)], Y, closed=True, uv='box', dens=.4)      # ventilation opening in the frieze
    for s in pil:
        banded(o, P, s-pw/2, s+pw/2, 2.03, 5.98, .1, Y, pitch=.42, g=.032); banded(o, P, s-pw/2, s-pw/2+.3, 5.98, 7.62, .06, Y, pitch=.42); banded(o, P, s+pw/2-.3, s+pw/2, 5.98, 7.62, .06, Y, pitch=.42); o.poly(P, rect(s-pw/2+.3, s+pw/2-.3, 5.98, 7.64), Y, .03)
        o.slab(P, rect(s-pw/2, s+pw/2, 7.62, ya+.03), -.02, .1, Y, c=.012)
        # lyre-like cartouche: shield, half disc cut by a disc, five hanging flutes, round foot
        q = [(s-.5, 6.36), (s-.5, 7.66), (s+.5, 7.66), (s+.5, 6.36), (s+.4, 6.36), (s+.4, 6.28)]+[(s+.4*math.cos(t), 6.28-.36*math.sin(t)) for t in np.linspace(.25, pi-.25, 9)]+[(s-.4, 6.28), (s-.4, 6.36)]; o.slab(P, q, .02, .13, Y, c=.02)
        o.slab(P, rect(s-.56, s+.56, 7.62, 7.74), .05, .17, Y, c=.018); o.disc(P, s, 7.34, [(.235, .12), (.235, .16), (.2, .175), (.17, .15), (0, .158)], Y, n=20, dens=.8)
        o.curve(P, [(s+.42*math.cos(t), 7.42+.42*math.sin(t)) for t in np.linspace(-pi+.12, -.12, 11)], [(-.02, .125), (-.02, .15), (.02, .15), (.02, .125)], Y, uv='box', dens=.5)
        for u in (-.3, -.15, 0, .15, .3): o.curve(P, [(s+u, 6.42), (s+u, 7.42-math.sqrt(max(.165-u*u, .02)))], [(-.052, .125), (-.04, .165), (0, .18), (.04, .165), (.052, .125)], Y, uv='par', ends=True, dens=.7)
    for a_, b_ in ((-e-.02, pil[0]-pw/2+.01), (pil[-1]+pw/2-.01, e+.02)): flat(o, P, a_, b_, 2.0, ya+.05, 0.)
    architrave(o, P, -e, e, [(s, pw) for s in pil], y=ya, dp=.1); basement(o, P, -e, e, [(c, .6) for c in W], caps=(False, False))
    br = list(W)+[s+u for s in pil for u in (-.5, .5)]; tagged(o, 'apse eave'); brackets(o, P, br, w=.52, h=.19, out=.48)
    for pr in (CORN, CORN2): o.mould(P, [(-e, 0), (e, 0)], pr, Y, caps=(False, False))
    dentils(o, P, -e, e, YB+.06, YB+.15, .1, .13, .11, .06); o.mould(P, [(-e, 0), (e, 0)], GUT, CU, caps=(False, False), dens=.6)
    for k in (-1, 1): s = SD(24.3*2.5)*k; downpipe(o, P, s, .24, .2, YT-.4, .065); o.lathe(P, s, .5, [(.065, YT-.5), (.065, YT+.02)], CU, n=8, cell=(5, 6))
    # straight flanks between the half round and the wing
    tagged(o, 'apse flanks')
    for Q, a, b in ((wr(AX+AR), -AZ, -ZW), (wl(AX-AR), ZW, AZ)):
        m = (a+b)/2; near = a if Q.n[0] > 0 else b; f = 1 if Q.n[0] > 0 else -1
        flat(o, Q, a, b, 2.0, ya+.05, 0.); strip(o, Q, near+f*.55, 1.0, 2.03, ya+.02, .1); architrave(o, Q, a, b, [(near+f*.55, 1.0)], y=ya, dp=.1); basement(o, Q, a, b, [(m+f*.25, .5)], caps=(False, False)); brackets(o, Q, [near+f*.3, near+f*.95, near+f*2.2], w=.52, h=.19, out=.48)
        for pr in (CORN, CORN2): o.mould(Q, [(a, 0), (b, 0)], pr, Y, caps=(False, False))
        o.mould(Q, [(a, 0), (b, 0)], GUT, CU, caps=(False, False), dens=.6)
    # lower roof up to the drum, thin iron rail along its edge
    tagged(o, 'apse roof', .4); zinc_roof(o, P, -e, e, YT+.08, .72, 10.95, -5.2, .62)
    for k in (-1, 1): q = [(AX+k*7.2, -30.), (AX+k*13.2, -30.), (AX+k*13.2, AZ), (AX+k*7.2, AZ)]; o.poly(G0, q, ZN, YT+.1, plane='sd')
    B = Off(P, -1.35); N = 26
    for yy in (10.41, 10.81):
        pts = [B.map(np.array([[SD(-88+176*i/N), yy, 0.]]))[0] for i in range(N+1)]
        for a, b in zip(pts, pts[1:]): rod(o, a, b, .016, IB, (3, 5))
    for i in range(0, N+1, 2): p = B.map(np.array([[SD(-88+176*i/N), 9.78, 0.]]))[0]; rod(o, p, p+np.array([0, 1.05, 0]), .018, IB, (3, 4))

def drum(o):
    tagged(o, 'drum', .75); r = 7.05; zc = -25.65; D = Arc(AX, zc, r, 0., True, .5); S = lambda d: SD(d, r); pw = .84; hw = 1.0; y0 = 10.5; pt = 26.5
    for i in range(-3, 4):
        c = S(pt*i); s1 = c+S(pt/2); ws, wt = 11.05, 12.28; rise = .4; w = s1-c-pw/2+.02
        crest = arch(c, w, 13.12, 13.12, rise=.52, n=12); out = [(c-w, y0)]+crest+[(c+w, y0)]; op = arch(c, hw, ws, wt, rise=rise, n=10); o.poly(D, out, SL, 0., holes=[op]); o.curve(D, op, [(0, -.3), (0, 0)], SL, closed=True, uv='box', ang=30)
        d = -.27; o.curve(D, op, [(-.07, d), (-.07, d+.06), (0, d+.06)], WW, closed=True, uv='box', dens=.5); RR = (hw*hw+rise*rise)/(2*rise); hy = lambda x: wt+rise-RR+math.sqrt(max(RR*RR-(x-c)**2, 0)); X = np.linspace(c-hw+.05, c+hw-.05, 7)
        for x in (c-.34, c+.34): bar(o, D, (x, ws), (x, hy(x)-.03), .09, d, d+.065, WW, .4)
        bar(o, D, (c-hw, ws+.5), (c+hw, ws+.5), .08, d, d+.06, WW, .4)
        for a, b in zip(X, X[1:]):
            pane(o, D, rect(a, b, ws+.04, ws+.5), d+.004); pane(o, D, rect(a, b, ws+.5, wt), d+.004); pane(o, D, [(a, wt), (a, hy(a)-.02), (b, hy(b)-.02), (b, wt)], d+.004)
            if b < X[-1]-.01: bar(o, D, (b, ws), (b, hy(b)-.03), .02, d, d+.02, WW, .3)
        bar(o, D, (c-hw, wt), (c+hw, wt), .02, d, d+.018, WW, .3)
        A2 = arch(c, hw+.02, wt-.3, wt, rise=rise, n=10); o.curve(D, A2, [(0, 0), (0, .05), (.12, .055), (.14, .085), (.22, .085), (.24, 0)], SL, uv='par', ends=True); o.slab(D, [(c-.1, wt+rise-.02), (c+.1, wt+rise-.02), (c+.17, wt+rise+.42), (c-.17, wt+rise+.42)], -.02, .14, SL, c=.015)
        o.mould(D, [(c-hw-.22, 0), (c+hw+.22, 0)], [(-.01, ws-.2), (.05, ws-.18), (.07, ws-.08), (.12, ws-.07), (.12, ws-.01), (-.01, ws+.01)], SL)
        for q in (.18, .34): o.curve(D, arch(c, w-.02, 13.12-q, 13.12-q, rise=.5, n=12), [(-.02, 0), (-.02, .02), (.02, .02), (.02, 0)], SL, uv='box', dens=.4)
        o.curve(D, crest, [(-.12, -.02), (-.12, .05), (-.05, .08), (-.03, .16), (.03, .2), (.07, .3), (.12, .3), (.15, .22)], SL, uv='par', ang=40); o.curve(D, crest, [(.14, .28), (.17, .28), (.19, .1), (.2, -.35), (.23, -1.3)], CU, uv='par', ang=40, dens=.5)
    for i in range(-4, 4):
        s = S(pt*(i+.5)); f = D.frame(s)
        o.box(f, -pw/2, pw/2, y0, 11.2, -.3, .3, SL, c=.02); banded(o, f, -pw/2+.03, pw/2-.03, 11.2, 12.3, .2, SL, pitch=.36, g=.025, d0=-.2)
        for k in range(5): x = (k-2)*.11; o.curve(f, [(x, 12.0), (x, 12.55)], [(-.04, .19), (-.03, .225), (.03, .225), (.04, .19)], SL, uv='par', ends=True, cell=(4, 9))
        o.box(f, -.3, .3, 12.5, 12.6, -.2, .28, SL, c=.012, bottom=True); o.box(f, -pw/2+.05, pw/2-.05, 12.6, 13.3, -.3, .16, SL, c=.02); o.relief(f, -.32, 12.62, .64, .78, h_cartouche(18, 18, .22), SL, .14, dens=.8)
        A = [(.36*math.cos(pi-pi*j/12), 13.42+.36*math.sin(pi*j/12)) for j in range(13)]; o.slab(f, [(-.36, 13.2)]+A+[(.36, 13.2)], -.5, .26, SL, c=.02); o.disc(f, 0, 13.44, [(.24, .25), (.24, .3), (.19, .31), (.16, .28), (0, .29)], SL, n=14, dens=.6)
        o.curve(f, A, [(-.0, .28), (.035, .28), (.04, .1), (.04, -1.2)], CU, uv='par', dens=.5)
    # roof ring, clerestory with paired openings, top roof
    tagged(o, 'drum roof', .5); A2 = Arc(AX, zc, 4.7, 0., True, .5); e = SD(108, 4.7); o.mould(A2, [(-e, 0), (e, 0)], [(2.6, 13.3), (1.2, 14.05), (0., 14.72)], ZN, caps=(False, False)); Wn = []
    for a in range(-96, 97, 24):
        for u in (-.24, .24): s = SD(a, 4.7); Wn.append(rect(s+u-.14, s+u+.14, 15.08, 15.5))
    o.poly(A2, rect(-e, e, 14.68, 15.9), SL, 0., holes=Wn)
    for q in Wn: o.curve(A2, q, [(0, -.16), (0, 0)], SL, closed=True, uv='box', dens=.5); o.poly(A2, q[::-1], IB, -.15, dens=.3)
    for a in range(-108, 109, 24): s = SD(a, 4.7); o.slab(A2, rect(s-.3, s+.3, 14.72, 15.8), -.01, .05, SL, c=.015)
    o.mould(A2, [(-e, 0), (e, 0)], [(0, 14.68), (.07, 14.7), (.07, 14.82), (.0, 14.86)], SL, caps=(False, False)); o.mould(A2, [(-e, 0), (e, 0)], [(0, 15.78), (.04, 15.8)]+prof(.04, 15.8, ('ov', .08, .07), ('v', .02), ('h', .2), ('v', .07), ('cy', .07, .08))[1:]+[(.41, 16.06), (.3, 16.1)], SL, caps=(False, False))
    o.mould(A2, [(-e, 0), (e, 0)], [(.41, 16.05), (.46, 16.05), (.46, 16.1), (.3, 16.14), (-1.6, 16.85), (-3.3, 17.4), (-4.68, 17.75)], CU, caps=(False, False))

def turret(o):
    """domed yellow turret beside the apse drum (right one; mirrored)"""
    tagged(o, 'turret', .7); cx, cz = 9.95, -28.05; b = 2.02; F0 = Line(cx, cz, 0, 1); y0, y1 = 9.3, 12.95; bz = 2.25
    faces = [(F0.frame(0, bz), b), (rot(F0, pi/2).frame(0, b), bz), (rot(F0, -pi/2).frame(0, b), bz)]
    for i, (f, w) in enumerate(faces):
        flat(o, f, -w+.5, w-.5, y0, y1, -.05)
        for s in (-w+.28, w-.28): banded(o, f, s-.28, s+.28, y0, y1, 0., Y, pitch=.42, d0=-.06)
        if i == 0:
            o.curve(f, rect(-1.2, 1.2, 10.55, 12.75), [(-.1, -.06), (-.1, -.01), (-.05, .01), (0, .01), (0, -.06)], Y, closed=True, uv='par'); o.disc(f, 0, 11.68, [(1.02, -.06), (1.02, .02), (.96, .05), (.86, .05), (.82, .02), (.74, .03), (.7, .06), (.62, .06), (.56, .0), (0, .02)], SL, n=28, dens=.8)
            for k in range(8): a = k*pi/4+pi/8; o.slab(f, [(.9*math.cos(a)+u*math.cos(a)-v*math.sin(a), 11.68+.9*math.sin(a)+u*math.sin(a)+v*math.cos(a)) for u, v in ((-.12, -.14), (.24, -.16), (.24, .16), (-.12, .14))], .0, .1, SL, c=.03)
            o.relief(f, -.42, 11.26, .84, .84, h_rosette(20, .12), SL, .01, dens=.8)
    pl = [(-b, -bz), (-b, bz), (b, bz), (b, -bz)]
    o.mould(F0, pl, [(-.02, y1-.02), (.04, y1), (.04, y1+.1)]+prof(.04, y1+.1, ('ov', .08, .07), ('v', .02), ('h', .16), ('v', .08), ('cy', .07, .09))[1:]+[(.36, y1+.38), (-.9, y1+.62)], Y, caps=(False, False))
    f = faces[0][0]; arc = arch(0, 1.15, y1+.32, y1+.32, rise=.52, n=14); o.poly(f, arc, Y, .06); o.curve(f, arc, [(-.12, .05), (-.12, .1), (-.05, .12), (-.03, .22), (.05, .26), (.1, .32), (.14, .32), (.14, -.8)], Y, uv='par', ang=40); o.relief(f, -.55, y1+.36, 1.1, .42, h_shell(18, 11, .12), Y, .06, dens=.7)
    o.box(f, -.42, .42, y1+.72, y1+1.75, -.62, .16, SL, c=.04); o.relief(f, -.32, y1+.85, .64, .7, h_acanth(13, 13, .09), SL, .16, dens=.6); o.box(f, -.5, .5, y1+1.72, y1+1.84, -.7, .22, SL, c=.03, bottom=True)
    # flank towards the wing with a small stone obelisk
    X = cx+b; o.box(G0, X-.05, AX+AR, 9.3, 12.85, cz-bz+.1, cz+bz, Y, c=.0); banded(o, wz(cz+bz), X+.05, AX+AR-.05, 9.3, 12.8, .05, Y, pitch=.42); o.box(G0, X, AX+AR+.12, 12.8, 13.08, cz-bz, cz+bz+.14, SL, c=.04, bottom=True); vase(o, G0, 12.55, cz+bz-.45, 13.08, 1.25, 12)
    # dome: low drum, ribbed shell, tall finial
    q = 13.35; o.lathe(F0, 0, 0, [(1.98, q), (1.98, q+.42), (2.06, q+.46), (2.06, q+.6), (1.94, q+.66), (1.9, q+1.05), (1.98, q+1.1), (1.98, q+1.18), (1.86, q+1.24)], CU, n=40, dens=.6)
    D = [(1.86*math.cos(t)**.9, q+1.24+2.0*math.sin(t)) for t in np.linspace(0, pi/2*.92, 12)]; o.lathe(F0, 0, 0, D, CU, n=64, dens=.7, ang=50, f=lambda a, y, r: r+.05*(np.cos(12*a) > .94)*(r > .5))
    t = D[-1][1]; o.lathe(F0, 0, 0, [(.36, t-.05), (.4, t+.02), (.26, t+.1), (.16, t+.3), (.14, t+.45), (.24, t+.52), (.42, t+.66), (.47, t+.82), (.4, t+.98), (.24, t+1.1), (.12, t+1.2), (.1, t+1.32)], CU, n=14, dens=.6)
    u = t+1.32; o.lathe(F0, 0, 0, [(.095, u), (.085, u+1.1), (.17, u+1.16), (.17, u+1.24), (.1, u+1.3), (.2, u+1.46), (.24, u+1.6), (.2, u+1.74), (.08, u+1.88), (0, u+1.95)], CU, n=10, dens=.5)

def quad(o, mat, P, up=None, dens=.5):
    """one flat face through the points P; turned so that its normal points along up"""
    P = np.array(P, float); n = np.cross(P[1]-P[0], P[2]-P[0]); up = np.array(up if up is not None else [0, 1, 0], float)
    if n@up < 0: P = P[::-1]; n = -n
    a = P[1]-P[0]; a = a/np.linalg.norm(a); b = np.cross(n/np.linalg.norm(n), a); uv = [((p-P[0])@a, (p-P[0])@b) for p in P]; o.emit(G0, P, [list(range(len(P)))], mat, uv, uv, dens)

def hall_gable(o):
    """stone gable of the great hall behind the drum, its roof and the lower side roofs"""
    tagged(o, 'hall gable', .5); f = Line(AX, -29.75, 0, 1); a = 5.1; o.poly(f, [(-a, 13.0), (a, 13.0), (a, 16.3), (0, 18.3), (-a, 16.3)], SL, 0.)
    o.curve(f, [(-a-.1, 16.2), (0, 18.24), (a+.1, 16.2)], [(-.32, -.0), (-.32, .06), (-.2, .1), (-.18, .22), (0, .3), (.06, .36), (.12, .36), (.14, .2), (.14, -.6)], SL, uv='par', ang=40)
    for e in (-1, 1): m = e*(a-.05); o.box(f, m-.42, m+.42, 13.0, 16.85, -.5, .3, SL, c=.03); o.box(f, m-.5, m+.5, 16.85, 17.0, -.56, .38, SL, c=.03, bottom=True); ball(o, f, m, -.1, 17.0, .24)
    o.disc(f, 0, 17.55, [(.55, .1), (.55, .34), (.45, .4), (.38, .3), (.3, .3), (0, .36)], SL, n=22, dens=.7); o.box(f, -.5, .5, 18.25, 18.75, -.4, .3, SL, c=.04)
    tagged(o, 'hall roof', .3); zb = -52.
    for e in (-1, 1):
        quad(o, CU, [(AX, 18.2, -30.0), (AX+e*5.2, 16.15, -30.0), (AX+e*5.2, 16.15, zb), (AX, 18.2, zb)]); quad(o, CU, [(AX+e*5.0, 14.75, -30.0), (AX+e*9.4, 13.3, -30.0), (AX+e*9.4, 13.3, zb), (AX+e*5.0, 14.75, zb)])
        s = (30., -zb) if e > 0 else (zb, -30.); flat(o, (wr if e > 0 else wl)(AX+e*5.05), s[0], s[1], 14.6, 16.2, 0., SL); flat(o, (wr if e > 0 else wl)(AX+e*9.2), s[0], s[1], 10.3, 13.35, 0., Y)
    o.poly(f, [(-9.2, 10.4), (9.2, 10.4), (9.2, 13.3), (5.0, 14.7), (-5.0, 14.7), (-9.2, 13.3)], Y, -.05)

# ================================================================== CASCADE
CF = [(12.2, -8.85), (11.4, -8.93), (10.6, -9.2), (9.95, -9.6), (9.47, -9.98), (9.42, -9.86), (9.0, -9.94), (8.3, -10.0), (7.6, -9.96), (6.95, -9.86), (6.9, -9.7), (6.5, -9.52), (6.1, -9.55), (5.72, -9.75), (5.55, -9.92), (5.52, -10.12), (5.1, -10.28), (4.7, -10.48), (4.35, -10.62), (3.4, -10.52), (2.45, -10.38), (2.42, -10.16), (1.95, -10.02), (1.6, -9.75), (1.1, -9.47), (.55, -9.3), (0, -9.25)]
def smooth_line(P, n=3):
    """Catmull-Rom through the points"""
    P = np.array(P, float); out = [tuple(P[0])]
    for i in range(len(P)-1):
        a, b, c, d = P[max(i-1, 0)], P[i], P[i+1], P[min(i+2, len(P)-1)]
        for k in range(1, n+1): t = k/n; out.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)))
    return out
def off_line(q, off):
    A = np.array(q, float); M, _ = mitre(A, False); return [tuple(p) for p in A+M*off]
def inset(q, d):
    g = sg.Polygon(q).buffer(-d, join_style=2); g = max(g.geoms, key=lambda a: a.area) if hasattr(g, 'geoms') else g; p = np.array(g.exterior.coords)[:-1]; p = p if signed(p) < 0 else p[::-1]; return [tuple(v) for v in p]
def tri_count(o, k0): return sum(int((p['sz']-2).sum()) for p in o.p[k0:])

CASC = []
def ext(pl, a=.3, b=.3):
    """polyline lengthened at both ends, so that it runs into the neighbouring body"""
    A = [np.array(p, float) for p in pl]; u = A[0]-A[1]; v = A[-1]-A[-2]; return [tuple(A[0]+u/np.linalg.norm(u)*a)]+[tuple(p) for p in A]+[tuple(A[-1]+v/np.linalg.norm(v)*b)]

def cascade_cz():
    CASC.clear()
    o = O['cascade']; WT = -.02; k0 = len(o.p); BASE = [(.0, WT-.01), (.0, .2), (-.015, .215)]
    L = {k: smooth_line(v)[::-1] for k, v in dict(end=CF[0:5], tri=CF[5:10], nose=CF[10:15], arm=CF[15:19], wall=CF[18:21], ven=CF[21:]).items()}      # each travels from the middle outwards (+x), pool on the left
    def run(pl, pr, mat=SL, L_=1.2): stones(o, G0, pl, pr, mat, L=L_, joint=.007, sharp=True)
    def foot(pl): o.mould(G0, pl, [(.0, -1.45), (.0, -.62), (.012, -.6), (.012, WT-.006), (.0, WT), (-.03, WT)], TD, caps=(False, False), ang=30)
    tagged(o, 'cascade wall')
    for key, xa_, xb_ in (('wall', .45, .05), ('arm', .05, .45), ('end', .5, .3)):       # how far the rails run into the neighbouring plinth at each end
        q = L[key]; foot(q); run(q, BASE); run(q, [(-.015, .215), (-.015, .47), (.015, .49), (.03, .53), (.03, .57), (0, .6), (-.3, .605)], L_=1.35)
        CASC.append(sg.Polygon(list(q)+off_line(q, -.5)[::-1]).buffer(0)); run(ext(off_line(q, -.5), xa_*1.4, xb_*1.4)[::-1], [(.02, -.02), (.02, .2), (0, .22), (0, .5), (.03, .53), (.03, .57), (0, .6), (-.26, .605)], L_=1.35)
        RP = np.array(off_line(q, -.24)); cu = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(RP, axis=0), axis=1))]); n = max(1, int(round(cu[-1]/.33)))
        for i in range(n): s = cu[-1]*(i+.5)/n; baluster(o, G0, np.interp(s, cu, RP[:, 0]), np.interp(s, cu, RP[:, 1]), .6, .37, n=8, k=1.22)
        for sd in (1, -1):
            pl = ext(off_line(q, -.22), xa_, xb_) if sd > 0 else ext(off_line(q, -.26), xa_, xb_)[::-1]; o.mould(G0, pl, [(-.02, .965), (.12, .965), (.12, .99), (.15, 1.0), (.17, 1.04), (.17, 1.09), (.15, 1.12), (-.03, 1.125)], SL, caps=(False, False))
            o.mould(G0, pl, [(-.02, .6), (.1, .6), (.1, .635), (.07, .65), (-.03, .65)], SL, caps=(False, False))
    def plinth(front, back, h):       # moulded body of a statue group, its back swelling out to the deck
        front = [(front[0][0], front[0][1]-.5)]+front+[(front[-1][0], front[-1][1]-.5)]; foot(front); CAP = [(-.01, .94), (.0, .955), (.04, .97), (.06, 1.02), (.06, 1.03), (.1, 1.05), (.12, 1.09), (.12, 1.13), (.1, 1.15), (-.06, 1.155)]; ring_ = front+back; CASC.append(sg.Polygon(ring_).buffer(0))
        run(front, BASE, L_=1.0); run(front, [(-.015, .215), (-.015, .42), (.01, .44), (.04, .47), (.05, .52), (.03, .57), (0, .6), (-.03, .62), (-.03, .93), (-.01, .94)], L_=1.05); run(front, CAP, L_=1.3)
        run([front[-1]]+back+[front[0]], [(.05, -.01), (.05, .2), (.02, .24), (-.01, .26), (-.01, .93)]+CAP[1:], L_=1.2)
        o.poly(G0, inset(ring_, .03), SL, 1.155, plane='sd'); up = inset(ring_, .16); o.mould(G0, up, [(0, 1.15), (0, h-.03), (-.03, h)], SL, closed=True); o.poly(G0, inset(up, .03), SL, h, plane='sd')
    tagged(o, 'plinths'); plinth(L['nose']+L['tri'], [(7.5+1.95*math.cos(t), -11.7-.62*math.sin(t)) for t in np.linspace(0, pi, 11)], 1.25)
    tagged(o, 'pedestals'); pedestal(o, 12.12, -9.02, 1.12, .66); mirror(o, k0, 0.)
    tagged(o, 'plinths'); plinth([(-x, z) for x, z in L['ven'][::-1]]+L['ven'][1:], [(2.42*math.cos(t), -11.55-.55*math.sin(t)) for t in np.linspace(0, pi, 11)], 1.3)
    COL['boxes'] += [[-12.5, -9.6, 12.5, -8.7], [-9.6, -12.35, -5.4, -9.4], [5.4, -12.35, 9.6, -9.4], [-2.55, -12.15, 2.55, -9.2], [-5.6, -11.2, 5.6, -9.8]]
    json.dump([[round(-x, 3), round(z, 3)] for x, z in CF]+[[round(x, 3), round(z, 3)] for x, z in CF[::-1][1:]], open(ROOT+'/build/plan/cascade_front.json', 'w'))

def pedestal(o, x, z, h, w, y0=0., yaw=0., mat=SL):
    """square stone pedestal: plinth, panelled die, cap"""
    F = Line(x, z, math.sin(yaw), math.cos(yaw)); a = w/2; top = y0+h
    o.mould(F, [(-a, a), (a, a), (a, -a), (-a, -a)], [(.07, y0-.02), (.07, y0+.16), (.05, y0+.2), (.02, y0+.23), (0, y0+.27), (0, top-.2), (.015, top-.19), (.03, top-.15), (.07, top-.12), (.08, top-.08), (.08, top-.02), (.06, top)], mat, closed=True, top=top)
    if h > .7:
        for k in range(4): g = rot(F, k*pi/2, 0, 0).frame(0, a); o.slab(g, rect(-a+.1, a-.1, y0+.36, top-.29), -.01, .02, mat, c=.012)

# ================================================================== STATUE PLATFORMS, RIMS, PAVING
GP = lambda o0, o1, y, yi, c=.03: [(o1, -.03), (o1, y-c), (o1-c*.35, y-c*.35), (o1-c, y), (o0+c, y), (o0+c*.35, y-c*.35), (o0, y-c), (o0, yi)]
def idx(name, x, z): p = LAY['pools'][name]['pts']; return int(np.argmin([math.hypot(q[0]-x, q[1]-z) for q in p]))
def chain(name, a, b):
    """outline points of a pool from the one next to a to the one next to b, in the order of the layout (deck on the left)"""
    p = LAY['pools'][name]['pts']; n = len(p); i, j = idx(name, *a), idx(name, *b); out = []
    while True:
        out.append((p[i][0], p[i][1]))
        if i == j: return out
        i = (i+1) % n
def ring_poly(q, w): return sg.Polygon(list(q)+off_line(q, w-.03)[::-1]).buffer(0)

def arc2(cx, cd, r, a0, a1, n):
    """plan points on a circle, angle from the +d axis towards +s, clockwise seen in (s,d) = 'out' away from the middle"""
    return [(cx+r*math.sin(t), cd+r*math.cos(t)) for t in np.linspace(a0, a1, n)]
def meet(R, r, D): return math.acos((R*R+D*D-r*r)/(2*R*D))          # angle on the circle R where it meets the circle r at distance D
def union_plan(R, r, D, n=52, m=26):
    """outline of a disc with a smaller lobe in front of it, sharp inner corners"""
    a = meet(R, r, D); p = np.array([R*math.sin(a), R*math.cos(a)]); g = math.atan2(p[0], p[1]-D); return arc2(0, 0, R, a, 2*pi-a, n)[:-1]+arc2(0, D, r, -g, g, m)[:-1]
def noise2(nu, nv, sig, seed):
    from scipy.ndimage import gaussian_filter; q = gaussian_filter(np.random.default_rng(seed).standard_normal((nu, nv)), sig, mode='nearest'); return q/q.std()

def statue_drum(o, dx, R, RC, top, lobe):
    """drum under the pool statues with its spout, measured in a reference photo (heights over the deck, d = metres from the axis to the water):
    wall r .72; cornice disc r .87 with a round lobe r .45, .70 m in front; dark slot at y 1.15-1.19 where the water shoots out; rough half column under it"""
    F = Line(dx, 0, 1, 0); D, rl = lobe[0], .45; h = top-1.5; RC = min(RC, .87); lat = lambda s, d, pr, a0=0., a1=2*pi, n=36, mat=SL, **k: o.lathe(F, s, d, pr, mat, n=n, a0=a0, a1=a1, **k)
    b0 = union_plan(.90, .44, D, 44, 22); o.mould(F, b0, [(.02, -1.45), (.02, -.12)], TC, closed=True, ang=40)          # tiled wall and stone foot over the water
    o.mould(F, b0, [(.05, -.14), (.055, -.11), (.055, .02), (.04, .055), (.0, .075)], SL, closed=True, top=.075, ang=40)
    o.mould(F, arc2(0, 0, R, .42, 2*pi-.42, 44), [(.16, .06), (.165, .1), (.165, .185), (.155, .215), (.13, .238), (.085, .252), (.03, .262), (-.01, .266)], SL, caps=(False, False), ang=60)     # round foot of the drum
    n = 7; jt = [1.004+k*(2*pi-2.008)/n for k in range(n+1)]          # big curved stones with open joints between the two cheeks
    for i in range(n):
        e = .008/R; q = arc2(0, 0, R, jt[i]+e, jt[i+1]-e, 9); y0, y1 = .272, 1.196+h
        o.mould(F, q, [(-.036, y0), (-.003, y0+.003), (0, y0+.012), (0, y1-.01), (-.004, y1), (-.036, y1+.002)], SL, caps=(False, False), ang=30)
        for k, (p, sg_) in enumerate(((q[0], 1), (q[-1], -1))): p = np.array(p); u = p/np.linalg.norm(p); o.grid(F, np.array([[[u[0]*r_, y, u[1]*r_] for y in (y0, y1)] for r_ in ((R-.05, R) if sg_ > 0 else (R, R-.05))]), SL, dens=.4)
    o.lathe(F, 0, 0, [(R-.035, .25), (R-.035, 1.2+h)], IB, n=40, dens=.3)
    for w, d1, y1 in ((.60, .545, 1.2), (.505, .655, 1.2)): o.mould(F, [(-w, d1), (w, d1), (w, .30), (-w, .30)], [(-.012, .262), (0, .275), (0, y1+h-.012), (-.01, y1+h)], SL, closed=True, top=y1+h, ang=30)      # stepped cheeks beside the spout
    # cornice of the disc: shadow groove, worn cavetto, fillets, small roll, flat band
    o.mould(F, arc2(0, 0, R, .43, 2*pi-.43, 60), [(-.01, 1.2+h), (.022, 1.2+h), (.024, 1.204+h), (.024, 1.222+h), (.034, 1.225+h), (.046, 1.231+h), (.05, 1.238+h), (.046, 1.245+h), (.046, 1.249+h), (.062, 1.251+h), (.064, 1.258+h), (.074, 1.264+h), (.092, 1.275+h), (.108, 1.29+h), (.117, 1.301+h), (.117, 1.3135+h), (RC-R-.004, 1.3135+h)], SL, caps=(False, False), ang=36)
    o.mould(F, arc2(0, D, .37, -1.95, 1.95, 30), [(-.075, 1.19+h), (-.012, 1.187+h), (0, 1.193+h), (.018, 1.206+h), (.034, 1.226+h), (.042, 1.245+h), (.044, 1.252+h), (.036, 1.254+h), (.037, 1.262+h), (.048, 1.272+h), (.058, 1.287+h), (.062, 1.302+h), (.062, 1.3125+h), (.076, 1.3125+h)], SL, caps=(False, False), ang=36)      # the same, shorter, under the lobe
    o.mould(F, union_plan(RC, rl, D, 64, 30), [(-.012, 1.308+h), (-.003, 1.309+h), (0, 1.313+h), (0, 1.482+h), (-.003, 1.492+h), (-.01, 1.4985+h), (-.02, top)], SL, closed=True, top=top, ang=40)
    o.mould(F, arc2(0, D, .305, -1.95, 1.95, 20), [(0, 1.14+h), (0, 1.192+h)], IB, caps=(False, False), dens=.6)          # slot
    # rough, pitted half column with lime on it, rounded at the top, on a round foot
    nu, nv = 84, 58; a = np.linspace(-1.85, 1.85, nu); y = np.concatenate([np.linspace(.23, 1.115+h, nv-5), 1.15+h-.035*(1-np.sin(np.linspace(0, pi/2, 6)[1:]))]); inn = np.concatenate([np.zeros(nv-5), .035*(1-np.cos(np.linspace(0, pi/2, 6)[1:]))])
    H = .0045*noise2(nu, nv, 3.4, 5)-.0105*np.clip(noise2(nu, nv, .62, 6)-.25, 0, 1.5)-.007*np.clip(noise2(nu, nv, 1.4, 7)-.6, 0, 2); r = .36-inn[None]+H*np.linspace(1, .5, nv)[None]
    P = np.stack([r*np.sin(a)[:, None], np.repeat(y[None], nu, 0), D+r*np.cos(a)[:, None]], 2); o.grid(F, P, SL, uv='par', ang=70, dens=1.2); o.poly(F, [(0+(.325)*math.sin(t), D+.325*math.cos(t)) for t in np.linspace(-1.85, 1.85, 30)], SL, 1.15+h, plane='sd', dens=.6)
    lat(0, D, [(.44, .06), (.462, .085), (.47, .125), (.462, .165), (.435, .195), (.4, .207), (.385, .212), (.38, .226), (.355, .24)], n=40)

def endcaps(o, plan, pr, mat, dens=.6):
    """closes both ends of a chain laid in G0"""
    A = np.array([plan[0], plan[1], plan[-2], plan[-1]], float)
    for p, u, k in ((A[0], A[0]-A[1], 1), (A[3], A[3]-A[2], -1)): u = u/np.linalg.norm(u); o.poly(Line(p[0], p[1], u[0], u[1]), [(k*a, y) for a, y in pr], mat, 0., dens=dens)
def chainstones(o, plan, pr, mat, L=1.45): stones(o, G0, plan, pr, mat, L=L); endcaps(o, plan, pr, mat)

def rims():
    o = O['ground']; tagged(o, 'rims'); k0 = len(o.p); RINGS = []; T = 'thermal'
    q = chain(T, (29.4, 11.8), (29.4, -11.8)); cw, gw, kw = .68, .85, .2         # curved side with its corners: coping, blue gutter, kerb
    chainstones(o, q, [(cw, .02), (cw, .095), (cw-.012, .118), (cw-.04, .125), (.06, .125), (.02, .115), (.0, .085), (0, -.5)], GR, L=1.45)
    o.mould(G0, q, [(cw+gw, .06), (cw+gw-.05, .045), (cw+gw*.5, .03), (cw+.05, .045), (cw, .06)], TI, caps=(False, False)); chainstones(o, q, GP(cw+gw, cw+gw+kw, .1, .03), GR, L=1.45); RINGS.append(ring_poly(q, cw+gw+kw))
    A = np.array(q); ln = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(A, axis=0), axis=1))]); M, _ = mitre(A, False)
    for s in np.arange(3., ln[-1]-2, 5.2):     # gully covers
        i = int(np.searchsorted(ln, s)); p = A[i]+M[i]*(cw+gw/2); f = Line(p[0], p[1], M[i][0], M[i][1]); o.box(f, -.13, .13, .02, .052, -.13, .13, GR, c=.006, dens=.8)
        for u in range(5): o.box(f, -.1+u*.045, -.085+u*.045, .046, .055, -.09, .09, IB, c=0, cell=(3, 5))
    for s in (1, -1):       # ends of the gutter, cheek wall of the corner stairs, lamp pedestals
        z0, z1 = sorted((s*11.52, s*11.9)); o.box(G0, 27.62, 29.42, -.02, .135, z0, z1, GR, c=.02); z0, z1 = sorted((s*11.1, s*11.8))
        o.box(G0, 29.3, 31.36, -1.45, .0, z0+.04, z1-.04, TC, c=0, top=False); o.box(G0, 29.2, 31.44, -.02, .1, z0-.03, z1+.03, GR, c=.03, bottom=True); pedestal(o, 28.75, s*11.5, 1.05, .6); pedestal(o, 28.75, s*15.3, 1.05, .6)
    for a, b in (((30.92, 3.0), (29.42, 11.1)), ((29.42, -11.1), (30.92, -3.0))):       # flat side: coping with pale yellow tiles below; small round recess
        q = chain(T, a, b); chainstones(o, q, GP(0, .5, .105, -.12), GR, L=1.5); o.mould(G0, q, [(.012, -.1), (.012, -1.45)], TC, caps=(False, False)); RINGS.append(ring_poly(q, .5))
    # platform with the statue's drum at its tip
    tagged(o, 'platform'); PF = LAY['platform']; dx, dz, dr = PF['drum']; lip = PF['lip_r']; q = chain(T, (30.92, -3.0), (30.92, 3.0)); o.mould(G0, q, [(.012, -.12), (.012, -1.45)], TC, caps=(False, False))
    sm = [p for p in q if math.hypot(p[0]-dx, p[1]) >= 1.0]; lo = [(30.4, -3.0)]+[p for p in sm if p[1] < 0][1:]+[(34.077, -.85)]; hi = [(34.077, .85)]+[p for p in sm if p[1] > 0][:-1]+[(30.4, 3.0)]
    for c in (lo, hi): chainstones(o, c, GP(-.02, .36, .12, -.14), GR, L=1.1); RINGS.append(ring_poly(c, .34))
    statue_drum(o, dx, dr, lip, LAY['statues'][0]['pedestal_h'], tuple(PF.get('lip', (.70, .37, 1.16))[:2])); COL['circles'] += [[dx, 0, .92], [-dx, 0, .92], [dx+.7, 0, .48], [-dx-.7, 0, .48]]
    # swimming pool, right half
    tagged(o, 'rims'); T = 'swim'; full = chain(T, (24.78, 5.9), (24.78, -5.9)); q = [p for p in full if abs(p[1]) < 5.0]
    chainstones(o, full, [(.75, .02), (.75, .075), (.735, .095), (.7, .1), (.05, .1), (.015, .09), (0, .065), (0, -.5)], GR, L=1.45); o.mould(G0, q, [(1.8, .05), (1.7, .035), (1.28, .02), (.85, .035), (.75, .05)], TI, caps=(False, False)); chainstones(o, q, GP(1.8, 1.95, .08, .02), GR, L=1.45); RINGS += [ring_poly(q, 1.95), ring_poly(full, .75)]
    for z in (4.9, -4.9): a, b = sorted((z, z+math.copysign(.18, z))); o.box(G0, 25.7, 26.98, -.02, .105, a, b, GR, c=.015)
    q = [(0., 9.15)]+chain(T, (1.8, 9.25), (11.65, 9.25)); chainstones(o, q, GP(0, .15, .07, -.5, .02), GR, L=1.45); o.mould(G0, q, [(1.18, .04), (1.08, .025), (.66, .01), (.25, .025), (.15, .04)], TI, caps=(False, False)); chainstones(o, q, GP(1.18, 1.32, .06, .0, .02), GR, L=1.45); RINGS.append(ring_poly(q, 1.32)); o.box(G0, 11.62, 11.86, -.02, .1, 9.2, 10.6, GR, c=.02)
    for a, b in (((11.65, 8.75), (24.78, 5.9)), ((24.78, -5.9), (12.2, -8.85))): q = chain(T, a, b); chainstones(o, q, GP(0, .5, .105, -.5), GR, L=1.6); RINGS.append(ring_poly(q, .5))
    for x, z in ((12.0, 9.05), (21.4, 9.0), (21.4, -9.12)): pedestal(o, x, z, 1.05, .6)
    o.lathe(Line(24.4, -8.8, 0, 1), 0, 0, [(1.62, -.02), (1.62, .1), (1.58, .13), (.0, .135)], GR, n=48, dens=.8); RINGS += [sg.Point(24.4, -8.8).buffer(1.6), sg.box(27.62, 11.5, 31.4, 11.92), sg.box(27.62, -11.92, 31.4, -11.5)]      # foot ring of the kiosk
    mirror(o, k0, 0.); COL['boxes'] += [[x-.36, z-.36, x+.36, z+.36] for x, z, r in LAY['lamps']]
    return RINGS

def ground_cz():
    RG = rims(); o = O['ground']; tagged(o, 'paving'); court = sg.Polygon(LAY['walk']).buffer(1.35, join_style=2); M = lambda b: affinity.translate(affinity.scale(b, -1, 1, origin=(0, 0)), 2*AX, 0)
    mine = [sg.box(12., -30., 36., -24.5), sg.box(31., -26.6, 71.2, -22.5), sg.box(66., -27.5, 71.6, -3.)]; area = unary_union([court]+mine+[M(b) for b in mine]); cut_ = [sg.Polygon([p[:2] for p in LAY['pools'][k]['pts']]).buffer(.05) for k in LAY['pools']]
    for r in RG: cut_ += [r, affinity.scale(r, -1, 1, origin=(0, 0))]
    bld = [sg.box(12.7, -32., 35.5, ZW), sg.box(32.4, -32., 36.2, ZA), sg.box(35.9, -32., 45.6, ZP), sg.box(45., -32., 53.6, ZA), sg.box(53.4, -32., 67., ZB), sg.Point(70.75, -26.7).buffer(3.5, quad_segs=24).intersection(sg.box(60, -40, 70.75, 0))]; cut_ += bld+[M(b) for b in bld]
    cut_ += [sg.Point(AX, AZ).buffer(AR-.05, quad_segs=48), sg.box(AX-AR+.05, -32., AX+AR-.05, AZ)]
    cs = unary_union(CASC); cs = unary_union([cs, affinity.scale(cs, -1, 1, origin=(0, 0))]); cut_ += [cs.buffer(-.04), sg.box(11.85, -9.29, 12.4, -8.75), sg.box(-12.4, -9.29, -11.85, -8.75)]
    cut_ += [h.buffer(0).buffer(-.05) for h in HOLES]; g = area.difference(unary_union([q.buffer(0) for q in cut_])); g = g.buffer(-.004).buffer(.004); parts = [q for q in (g.geoms if hasattr(g, 'geoms') else [g]) if q.area > .5]; n = 0
    for q in parts:                  # tiles of moderate size keep the lightmap charts square
        x0, z0, x1, z1 = q.bounds
        for a in np.arange(math.floor(x0/36)*36, x1, 36.):
            for b in (-40., 0.):
                t = q.intersection(sg.box(a, b, a+36., b+40.))
                for u in (t.geoms if hasattr(t, 'geoms') else [t]):
                    if u.geom_type == 'Polygon' and u.area > .02: spoly(o, G0, u.simplify(.004), CO, 0.); n += 1
    print('  paving %.0f m2 in %d pieces' % (g.area, n)); tagged(o, 'drains')
    for x, z in ((25.9, 12.6), (-25.9, 12.6), (27.2, -14.6), (-27.2, -14.6), (53.5, 8.5), (-53.5, 8.5), (16.5, -17.5), (-16.5, -17.5)): o.box(G0, x-.3, x+.3, -.01, .008, z-.3, z+.3, IB, c=.004)

def colliders_cz():
    FLOORS[:] = terrace_floors()
    B = COL['boxes']; C = COL['circles']
    for b in ((12.6, -31, 32.3, ZW+.12), (32.1, -31, 36., ZA+.15), (35.7, -31, 45.8, ZP+.15), (45.5, -31, 53.6, ZA-.8), (53.3, -31, 67.1, ZB+.15), (45.5, -31, 49.4, ZA+.12)): B.append(list(b)); B.append([2*AX-b[2], b[1], 2*AX-b[0], b[3]])
    for a in (8, 26, 45, 64, 82): t = math.radians(a); x = 70.75-3.0*math.cos(t); z = -26.7+3.0*math.sin(t); C.append([x, z, .75]); C.append([2*AX-x, z, .75])
    C.append([AX, AZ, AR+.2]); B.append([AX-AR-.15, -31, AX+AR+.15, AZ])

def twin(o, pos, tgt, ground, gap=.47):
    """two flood lights side by side on one post; pos is the middle of the light, nothing stands in front of it"""
    p = np.array(pos, float); a = np.array(tgt, float)-p; a /= np.linalg.norm(a); e = np.cross([0, 1, 0], a); e /= np.linalg.norm(e); b = p-a*.24
    for k in (-1, 1): flood(o, p+e*k*gap/2-a*.05, None, None, aim=a)
    y = p[1]-.42; rod(o, (*(b-e*(gap/2+.2))[[0]], y, (b-e*(gap/2+.2))[2]), (*(b+e*(gap/2+.2))[[0]], y, (b+e*(gap/2+.2))[2]), .025, FB); rod(o, (b[0], ground, b[2]), (b[0], y, b[2]), .03, FB); o.box(Line(b[0], b[2], 0, 1), -.14, .14, ground-.01, ground+.015, -.14, .14, FB, c=0, cell=(5, 5))
def floods(o):
    tagged(o, 'floods', .6)
    for s in LAY['spots']:
        if s['id'] in ('wing_r', 'wing_l'): k = 1 if s['pos'][0] > 0 else -1; twin(o, s['pos'], s['tgt'], YT+.43 if s['pos'][2] > -26.5 else YT+.14)
    for x, y, k in ((37.9, 11.5, 1), (-37.6, 11.7, -1)): twin(o, (x, y, -25.45), (k*33.5, -.2, 0.), YT+.1+1.62-.06)

def seams(o):
    """closes what stays open between the sections: flanks of the tower pavilions, dark boards behind the glazing of the Francsek side"""
    try: import sec_fr as FR
    except Exception as e: print('  seams: no sec_fr', e); return
    tagged(o, 'seams', .5); k0 = len(o.p)
    for s, k in ((0., -1), (8.66, 1)): q = sorted((k*.56, k*2.6)); o.poly(rot(FR.TP.frame(s, 0), k*pi/2), rect(q[0], q[1], .47, FR.WT+.32), Y, 0., dens=.8)
    for P, a, b in ((FR.WP, -.5, 37.4), (FR.TP, .1, 8.56), (FR.OA, .2, 14.8)): o.poly(Off(P, -.85), rect(a, b, .45, 5.7), IB, 0., dens=.2)
    o.poly(Line(0, 20.95, 0, -1), rect(-.5, 4.9, .45, 3.8), IB, 0., dens=.2)
    for p in o.p[k0:]: p['W'][:, 0] += FR.AX
    mirror(o, k0, FR.AX)

def build():
    o = O['facade_czigler']; k0 = len(o.p)
    for f in (wing, corner_block, pavilion, dome, recess_bay, block3, corner_bay, cornice_roofs, terrace_low, turret): k = len(o.p); f(o); print('  %-14s %6d' % (f.__name__, tri_count(o, k)), flush=True)
    mirror(o, k0)
    for f in (apse, drum, hall_gable): k = len(o.p); f(o); print('  %-14s %6d' % (f.__name__, tri_count(o, k)), flush=True)
    k = len(o.p); floods(o); seams(o); print('  %-14s %6d' % ('floods, seams', tri_count(o, k))); cascade_cz(); colliders_cz(); ground_cz(); COL['walk'] = LAY['walk']; print('  cascade %d ground %d facade %d' % tuple(tri_count(O[n], 0) for n in ('cascade', 'ground', 'facade_czigler')))
