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

# ================================================================== RUN
def stage(f):
    t = time.time(); f(); print('%-10s %.1fs' % (f.__name__, time.time()-t), flush=True)
ONLY = [a for a in sys.argv[1:] if not a.startswith('-')]
for f in (ground, czigler, francsek, ends, cascade, terrace):
    if not ONLY or f.__name__ in ONLY: stage(f)
used = [o for o in O.values() if o.p]
for o in used: print(o.name, sum(o.stat.values()), o.stat)
g = [o for o in used if o.atlas == 'g']; b = [o for o in used if o.atlas == 'b']; atlas = {}
for nm, L in (('ground', g), ('building', b)):
    if L: k, fill, n = pack(L); atlas[nm] = dict(texel_per_m=round(k, 2), fill=round(fill, 3), charts=n); print('atlas', nm, atlas[nm])
COLOR = dict(plaster_yellow=(.72, .42, .11), stone_light=(.66, .62, .54), stone_grey=(.36, .34, .31), granite=(.4, .36, .33), cobble=(.27, .25, .23), tile_blue=(.25, .55, .72),
             iron_black=(.02, .02, .022), copper_dark=(.05, .055, .05), roof_zinc=(.22, .24, .26), glass_window=(.1, .13, .18), wood_door=(.16, .08, .035), flood_body=(.03, .03, .03), flood_lens=(1, .95, .85), brass=(.6, .42, .15), wood_white=(.85, .84, .8), tile_dark=(.03, .06, .055))
tot = 0; rep = {}
for o in used:
    ob, n, mats = build(o, bpy); tot += n; rep[o.name] = (n, mats)
for m in bpy.data.materials:
    c = COLOR[m.name]; m.diffuse_color = (*c, 1); m.use_nodes = True; b_ = m.node_tree.nodes.get('Principled BSDF')
    b_.inputs['Base Color'].default_value = (*c, 1); b_.inputs['Roughness'].default_value = .15 if m.name == 'glass_window' else .75
    m.use_backface_culling = True
print('TOTAL', tot)
# colliders ------------------------------------------------------------------
def colliders():
    B, C = COL['boxes'], COL['circles']
    for s in (1, -1):
        def bx(x0, z0, x1, z1): a, b = sorted((s*x0, s*x1)); B.append([round(a, 2), round(z0, 2), round(b, 2), round(z1, 2)])
        bx(23.4, -29, 30.2, -27.65); bx(25.2, -29, 28.4, -26.6)           # pavilions on the straight Czigler front
        bx(11., 25.95, 15.15, 30)                                         # flank wings of the loggia
        for z0, z1 in ((-4.6, -1.35), (2.35, 5.6)): bx(56.75, z0, 60, z1)  # portal column pedestals
        bx(61., -3, 63, 4)
        def ring(t, d, r): 
            p = (ER.map(np.array([[t, 0., d]]))[0]); C.append([round(s*p[0], 2), round(p[2], 2), r])
        for t in np.arange(14.6, 20., .9): ring(t, .1, .62)
        for t in (15.9, 16.7, 17.5, 18.3): ring(t, 1.05, .8)
        for t in np.arange(LH/2+5.3+4*4.025, LH/2+5.3+7*4.025+.1, .8): ring(t, .3, .7)
    C.append([0, -30, 15.85])
    json.dump(dict(boxes=B, circles=C, ring=dict(cx=30, cz=.5, r=28.62, z_min=-28.12, z_max=29.1),
        note="boxes [x0,z0,x1,z1], circles [x,z,r] in three.js metres, add the walker radius yourself. ring: the walker must stay inside the union of rect x[-cx,cx] z[z_min,z_max] and the two discs of radius r around (+-cx,cz); at the portals (|z-0.5|<1.8) the disc limit may be pushed out to |x|=60.9."),
        open(ROOT+'/build/arch/colliders.json', 'w'))
colliders()
json.dump(dict(total=tot, objects={k: dict(tris=v[0], materials=v[1]) for k, v in rep.items()}, atlas=atlas), open(ROOT+'/build/arch/stats.json', 'w'), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=ROOT+'/build/arch/arch.blend')
if not ONLY and '--noexport' not in sys.argv:
    bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', export_yup=True, export_vertex_color='NONE', export_attributes=False, export_apply=False, export_normals=True, export_tangents=False, export_texcoords=True, export_materials='EXPORT', export_animations=False, export_skins=False, export_morph=False, export_cameras=False, export_lights=False)
    import os, shutil; shutil.copy(OUT, ROOT+'/build/bake/arch_raw.glb'); shutil.copy(ROOT+'/build/arch/colliders.json', ROOT+'/site/assets/colliders.json'); print('GLB %.2f MB' % (os.path.getsize(OUT)/1e6))
print('done %.0fs' % (time.time()-T0))
