"""Second statue of the courtyard, node statue_leisure: calm standing woman, long straight hair parted in the middle and falling on the back,
bare to the hips, a cloth round hips and legs down to the ankles, right arm hanging, left hand at the shoulder, a rough stump behind the legs.
Modelled after a description of the pose, not after a photograph. python3 bather2.py H [box]   |   python3 bather2.py final H"""
import venus
from venus import *
S, Y0, HS = 1.172, .12, .31                                     # scale of the figure, height of the plinth, half width of the plinth
def pose(P, b):
    g = b.to; r = P.J('root'); af = Y0+S*P.J('foot.R')[1]-.010; P.glob['root'] = E_(2, -5, -4.5); P.shift = g([-.012, Y0+S*r[1]-.016, .0])-r
    P.spine(bend=-3, side=9, turn=9); P.shoulders(up=(7, -5), fwd=(6, -4)); aim(P, -13, -11, 4, .45)
    P.arm('R', g([-.305, 1.025, .060]), pole=(-.55, .1, -1), fingers=(.10, -1, .22), palm=(1, 0, -.35)); P.fingers('R', curl=20, thumb=8)
    P.arm('L', g([.226, 1.622, .172]), pole=(.62, -1, .10), fingers=(-.42, .72, -.52), palm=(-.35, -.25, -.90)); P.fingers('L', curl=30, thumb=20)
    P.leg('R', g([-.098, af, -.015]), pole=(-.05, 0, 1), foot=E_(0, -14, 0)); P.leg('L', g([.110, af+.004, .090]), pole=(.12, 0, 1), foot=E_(3, 16, 0))
venus.CAST['bather2'] = (FEM(weight=.44, muscle=.42, cup=.52, more={**{'armslegs/%s-%s-fat-incr' % (s, l): w for s in 'rl' for l, w in (('lowerarm', .55), ('upperarm', .35), ('lowerleg', .3))}, 'neck/neck-scale-horiz-decr': .5, 'neck/neck-scale-depth-decr': .5}), pose, S, (0, Y0, 0), .006)
RNG = np.random.default_rng(12)
def cylinder(a, y, r=.24, c=(0, .0)): a = np.radians(a); return np.stack([c[0]+r*np.sin(a), y, c[1]+r*np.cos(a)], -1)
def build(h=.006):
    from scipy.ndimage import gaussian_filter
    b = body('bather2'); J = b.J; g = b.g; Sh = 1.055; R = b.R('head'); eye = np.mean([c for c, _ in b.eyes], 0); hc = eye-R@A3(0, .004, .072)*Sh; head = Head(hc, R, Sh)
    nude = part_of(b, ('head', 'neck')); trunk = part_of(b, ('head', 'neck', 'arms')); far = .06
    hull = Grid(gaussian_filter(trunk.D, (.022/g.h, .060/g.h, .022/g.h)), g.o, g.h); soft_ = blurred(trunk, .012)
    hip = {s: J('upperleg01.'+s) for s in 'RL'}; kn = {s: J('lowerleg01.'+s) for s in 'RL'}; an = {s: J('foot.'+s) for s in 'RL'}
    TOP = A3(0, 1.135, .02); tn = unit([.10, 1, -.16])          # upper edge of the cloth: higher over the right hip and at the back
    KN = A3(.158, 1.110, .110)                                  # where the cloth is tucked in
    def cloth0(P):
        """the cloth without its folds: clings to hip and thigh, bridges the space between the legs, hangs straight below the knees"""
        q = lambda G, o: (lambda e: np.where(e > .055, .3, e-o))(sample(G, P, far)); d = np.minimum(q(soft_, .010), q(hull, .017))
        for s, r1 in (('R', .080), ('L', .078)): d = smin(d, smin(cone(P, hip[s]+[0, -.05, .012], kn[s]+[0, 0, .004], .098, .070), cone(P, kn[s]+[0, -.03, 0], an[s]+[0, .02, .012], .066, r1), .06), .055)
        d = smin(d, cone(P, [.005, .98, .020], [.008, .24, .040], .098, .104), .08)
        return smin(d, cone(P, [.158, 1.08, .072], [.206, .25, .072], .035, .054), .05)                       # the end that falls from the hip
    fo = Folds(); lay = lambda a, y, n=7: cylinder(np.asarray(a, float), np.asarray(y, float))
    # lines that fan out from the tucked end across belly, thigh and shin
    for i, (a1, y1, am, ym, g_) in enumerate(((-92, 1.125, -20, 1.085, 1.), (-70, 1.060, -10, 1.035, .55), (-98, .930, -22, .965, 1.05), (-58, .860, -6, .890, .6), (-86, .690, -14, .795, 1.), (-44, .600, 2, .690, .55), (-40, .430, 2, .560, .9), (-6, .360, 14, .470, .7))):
        yk = KN[1]-.006-.011*i; a, y = [50, 28, am, .5*(am+a1)+3, a1], [yk, .52*yk+.48*ym+.014, ym, .5*(ym+y1)-.018, y1]; w = .018+.0020*i
        fo.add(lay(a, y), (w*.7, w, w*1.2, w*1.1), np.array([.010, .017, .015, .008])*g_, cloth0, (.18, .38))
        fo.add(lay(np.array(a)-[0, 5, 7, 6, 3], np.array(y)-[.012, .030, .040, .044, .040]), (w*.6, w*.9, w), np.array([-.006, -.013, -.011, -.004])*g_, cloth0, (.2, .4))
    # the falling end: deep pleats
    for a0, a1, w, h_ in ((52, 60, .018, .030), (62, 70, .016, -.034), (70, 80, .020, .032), (82, 91, .016, -.030), (90, 101, .019, .026), (43, 49, .014, -.024)): fo.add(lay(np.linspace(a0, a1, 5)+[0, 1.5, -1, 1, 0], np.linspace(1.085, .20, 5)), (w*.7, w, w*1.35), h_*np.array([.5, 1, 1.15]), cloth0, (.12, .01))
    # hanging pleats below the knees, unequal, the wider ones run up to the thigh
    for a0, y0, a1, w, h_ in ((22, .60, 15, .017, .020), (33, .62, 30, .020, .024), (27, .52, 23, .013, -.022), (6, .74, 3, .020, .028), (-3, .70, -4, .015, -.030), (-12, .66, -13, .019, .024), (12, .58, 9, .013, -.022), (-24, .50, -25, .016, -.018), (-33, .56, -36, .021, .020), (-46, .62, -48, .016, -.020), (-58, .72, -60, .023, .024), (-71, .60, -73, .017, -.022), (-84, .82, -88, .025, .026), (-99, .70, -103, .018, -.024), (-116, .92, -121, .027, .028), (-133, .80, -137, .019, -.024), (-150, .96, -154, .026, .026), (-168, .84, -171, .018, -.022), (172, .94, 175, .027, .028), (155, .82, 157, .018, -.024), (138, .95, 140, .026, .026), (121, .86, 123, .018, -.022), (108, .92, 111, .022, .022)):
        t = np.linspace(0, 1, 5); y0 = y0+RNG.normal(0, .055); fo.add(lay(a0+(a1-a0)*t+RNG.normal(0, 2.0, 5)*[0, 1, 1, 1, .5], y0+(.19-y0)*t), (w*.6, w, w*1.3), h_*np.array([.4, .9, 1.15]), cloth0, (.42, .01))
    fo.done(); kf = kn['L']+[.0, .03, .075]
    # rolled upper edge and the tucked knot
    a = np.linspace(-180, 180, 49)[:-1]; ring = lay(a, np.full(48, TOP[1])); ring[:, 1] = TOP[1]-((ring[:, 0])*tn[0]+(ring[:, 2]-.02)*tn[2])/tn[1]
    for _ in range(6):
        e = 4e-3; G = np.stack([cloth0(ring+e*np.eye(3)[i])-cloth0(ring-e*np.eye(3)[i]) for i in range(3)], 1); G[:, 1] = 0; G /= np.maximum(np.linalg.norm(G, axis=1), 1e-9)[:, None]; ring = ring-G*np.clip(cloth0(ring)-.004, -.05, .05)[:, None]; ring[:, 1] = TOP[1]-((ring[:, 0])*tn[0]+(ring[:, 2]-.02)*tn[2])/tn[1]
    ring = np.concatenate([ring, ring[:1]]); rr = .019+.005*np.sin(np.radians(np.append(a, 180))*3+1)+.003*np.sin(np.radians(np.append(a, 180))*7)
    ends = [curve([KN+[0, .004, .012], KN+[.020, -.045, .026], KN+[.018, -.110, .022], KN+[.030, -.170, .020]], 14), curve([KN+[-.010, .0, .012], KN+[-.030, -.040, .022], KN+[-.034, -.095, .014]], 12)]
    def cloth(P):
        d = cloth0(P); m = np.abs(d) < .055
        if m.any(): q = P[m]; d[m] = d[m]-fo(q)*(1-.8*np.exp(-((q-kf)**2).sum(1)/.085**2))-.0035*fbm(q*[1, .35, 1], 9, 2, 6)
        d = smax(d, (P-TOP)@tn, .008); an_ = np.arctan2(P[:, 0], P[:, 2]); d = smax(d, Y0+.082+.014*np.sin(an_*3+.8)+.008*np.sin(an_*7)-P[:, 1], .008)
        r = tubes(P, ring, rr, 0); m = np.abs(r) < .03
        if m.any(): q = P[m]; r[m] = r[m]-.0055*np.sin(np.arctan2(q[:, 0], q[:, 2])*13+(q[:, 1]-TOP[1])*95)-.003*fbm(q, 16, 2, 8)
        d = smin(d, r, .010); kd = smin(ellipsoid(P, KN+[0, .004, .008], (.040, .030, .028)), ellipsoid(P, KN+[-.020, -.010, .012], (.026, .024, .022)), .008)
        for q, r0 in ((ends[0], .021), (ends[1], .015)): kd = smin(kd, tubes(P*[1, 1, 1], q, np.linspace(r0, r0*.72, len(q)), 0), .010)
        return smin(d, kd, .008)
    # ---- hair: parted in the middle, combed behind the ears, loose on the back
    def backz(x, y):
        z = np.linspace(-.16, .24, 160); v = sample(trunk, np.stack([np.full(160, x), np.full(160, y), z], 1), far); k = v < .006; return z[int(np.argmax(k))] if k.any() else backz(x*.85, y)
    par = [(.074, .078), (.092, .052), (.101, .020), (.103, -.010), (.099, -.040), (.088, -.066), (.070, -.086), (.045, -.100), (.018, -.108)]; strands = []
    for s in (-1, 1):
        for i, (y0, z0) in enumerate(par):
            p = i/8.; e = lambda x, y, z, i=i: head.out(A3(s*x, y, z)*(1-.055*(i < 2)-.02*(i == 2))); xb = s*(.104-.088*p)+.004*math.sin(i*2.3+s); yb = [1.575, 1.49, 1.41, 1.33+.02*math.sin(i*1.9+s)-.03*(1-abs(2*p-.7))]
            side = [e(.004, y0, z0), e(.045, y0-.012-.010*p, z0-.006), e(.079-.018*p*p, .030-.004*p, .040-.105*p), e(.086-.030*p*p, -.020, .012-.100*p), e(.074-.040*p, -.068, -.026-.072*p)]
            nape = e(.078-.060*p, -.106, -.050-.036*p); bk = [A3(xb*(1-.10*k)+.010*math.sin(k*1.7+i), y, backz(xb*(1-.10*k), y)-.013-.006*math.sin(i*2.1+k)) for k, y in enumerate(yb)]
            q = curve(side+[nape]+bk, 46); t = np.linspace(0, 1, 46); strands.append((q, np.interp(t, [0, .12, .45, .75, .93, 1], np.array([.0105, .0150, .0165, .0170, .0135, .006])*(.74 if i == 0 else .88 if i == 1 else 1))*(1+.10*math.sin(i*3.1+s))*Sh))
    fill = [(curve([head.out([x*.35, -.075, -.062])]+[A3(x, y, backz(x, y)-.006) for y in (1.59, 1.51, 1.43, 1.37)], 20), np.linspace(.030, .018, 20)) for x in (-.085, -.045, 0, .045, .085)]
    def hair(P):
        hq = head.loc(P); x, y, z = hq.T; line = np.interp(z, [-.13, -.07, -.03, .0, .035, .062, .088], [-.105, -.095, -.070, -.030, .020, .060, .076])
        d = smin(head.face(hq), head.skull(hq), .01)-.006-.013*sst(-z, .035, .085); d = smax(d, line-y, .008)*head.S
        for q, r in fill: d = smin(d, tubes(P, q, r, 0), .016)
        for q, r in strands: d = smin(d, tubes(P, q, r, 0), .0035)
        d = d+.0085*np.exp(-(x/.0055)**2)*(y > .05)*(z > -.09); m = np.abs(d) < .02
        if m.any(): q = P[m]; u = hq[m]; k = np.where(q[:, 1] > hc[1]-.09, u[:, 2]*1.0+.35*np.abs(u[:, 0]), q[:, 0]); d[m] = d[m]-.0016*np.sin(k*330+4*noise(q*[1, .3, 1], 9, 2))
        ear = np.minimum(ellipsoid(hq, (.079, -.012, .004), (.012, .026, .016)), ellipsoid(hq, (-.079, -.012, .004), (.012, .026, .016)))*head.S; return smin(d, ear, .003)
    n0, n1 = J('neck01'), head.out([0, -.058, -.012]); lo_h = np.min([q.min(0) for q, _ in strands]+[hc-.14*Sh], 0)-.03; hi_h = np.max([q.max(0) for q, _ in strands]+[hc+.14*Sh], 0)+.03
    cg = polygonise(cloth, [-.38, .13, -.32], [.38, 1.26, .38], max(.005, min(h, .008)), chunk=300_000)[2]; cg = Grid(gaussian_filter(cg.D, .0048/cg.h, mode='nearest'), cg.o, cg.h)
    hands = [.5*(J('wrist.'+s)+b.T('finger3-3.'+s)) for s in 'RL']
    def figure(P):
        d = np.where((e := sample(nude, P, far)) > .055, .3, e)
        for c in hands: d = d-.0042*np.clip(1.6-np.linalg.norm(P-c, axis=1)/.075, 0, 1)
        d = smin(d, cone(P, n0+[0, -.030, .012], n1, .056*S, .048*S), .035); d = smin(d, head(P), .010)
        return add(smin(d, sample(cg, P, .3), .003), P, hair, lo_h, hi_h, .006)
    def stump(P):
        """rough trunk behind the legs"""
        q = P-A3(.012, 0, -.150); d = cone(q, [0, .10, 0], [.018, .92, .026], .122, .106)
        for x, z, r in ((-.125, .02, .052), (.128, -.015, .056), (.035, -.105, .060), (-.075, -.090, .046)): d = smin(d, cone(q, [x, .105, z], [x*.50, .36, z*.50+.008], r, .022), .06)
        for a_, b_, r in (([-.060, .47, -.030], [-.150, .525, -.062], .036), ([.055, .345, -.060], [.118, .385, -.118], .032)): e = cone(q, a_, b_, r*1.15, r*.92); w = unit(A3(*b_)-A3(*a_)); d = smin(d, smax(e, (q-A3(*b_))@w-.004, .006), .035)
        m = np.abs(d) < .06
        if m.any(): u = P[m]; an_ = np.arctan2(q[m][:, 0], q[m][:, 2]); d[m] = d[m]-.013*(1-2*np.abs(noise(np.stack([an_*1.6, u[:, 1]*2.0, 0*an_], 1), 2.4, 5)))-.012*facet(u*[1, .55, 1], 9, 7)[0]-.008*fbm(u, 13, 3, 4)
        return smax(d, (P-A3(0, .772, -.150))@unit([.16, 1, .20])-.010*noise(P, 14, 2), .007)
    def f(P): return smin(figure(P), stump(P), .004)
    def foot(P): return smax(figure(P), Y0-.004-P[:, 1], .001)
    I = dict(lo=[-.45, Y0-.01, -.42], hi=[.45, 2.14, .42], head=head, b=b, figure=foot, stump=lambda P: smax(stump(P), Y0-.01-P[:, 1], .001), lens=[(hc, .13, .30, .65), (J('wrist.L')+[-.03, .05, -.03], .08, .18, .35), (J('wrist.R')+[0, -.06, .01], .08, .18, .35)])
    return f, I
def plinth(hs=HS, h=Y0, c=.010):
    """square plinth with a small worn chamfer -> V, F"""
    k = np.linspace(-1, 1, 7)*(hs-c); p = np.concatenate([np.stack([k[:-1], np.full(6, -hs)], 1), np.stack([np.full(6, hs), k[:-1]], 1), np.stack([-k[:-1], np.full(6, hs)], 1), np.stack([np.full(6, -hs), -k[:-1]], 1)]); q = np.concatenate([[[-(hs-c), -hs], [hs-c, -hs]], [[hs, -(hs-c)], [hs, hs-c]], [[hs-c, hs], [-(hs-c), hs]], [[-hs, hs-c], [-hs, -(hs-c)]]])
    P = []
    for i in range(4): a, b_ = q[2*i], q[2*i+1]; P += [a+(b_-a)*t for t in np.linspace(0, 1, 5)]
    P = np.array(P); n = len(P); N = P/np.linalg.norm(P, axis=1)[:, None]; w = .5+.5*noise(np.column_stack([P[:, 0]*3, P[:, 0]*0, P[:, 1]*3]), 4, 3); r = .006+.010*w**2; T = P-N*r[:, None]
    V = np.concatenate([np.column_stack([P[:, 0], np.zeros(n), P[:, 1]]), np.column_stack([P[:, 0], h-r*.8, P[:, 1]]), np.column_stack([T[:, 0], np.full(n, h), T[:, 1]]), [[0, h, 0]]]); i = np.arange(n); j = (i+1) % n
    F = np.concatenate([np.stack([i, j+n, j], 1), np.stack([i, i+n, j+n], 1), np.stack([i+n, j+2*n, j+n], 1), np.stack([i+n, i+2*n, j+2*n], 1), np.stack([i+2*n, np.full(n, 3*n), j+2*n], 1)]); t = V[F]; nn = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]); s = np.einsum('ij,ij->i', nn, t.mean(1)-[0, h/2, 0]); F[s < 0] = F[s < 0][:, ::-1]; return V, F
def final(h=.0055, tris=19700, log=print):
    import finish2
    f, I = build(h); hd = plinth(); r = 1500; hc = I['head'].c
    return finish2.finish('statue_leisure', 'marble_bather2', I['figure'], I['lo'], I['hi'], h, tris-r-len(hd[1]), I['lens'], [(hc, .13, .20, .70)], maps='bather2', rock=(I['stump'], [-.24, Y0-.02, -.36], [.24, .88, .06], .009, r), hard=hd, log=log)
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'final': final(*[float(x) for x in sys.argv[2:3]]); sys.exit()
    t = time.time(); h = float(sys.argv[1]) if len(sys.argv) > 1 else .009; f, I = build(h); lo, hi = np.array(I['lo']), np.array(I['hi'])
    if len(sys.argv) > 2: q = [float(x) for x in sys.argv[2].split(',')]; lo, hi = np.array(q[0::2]), np.array(q[1::2])
    V, F, g = soft(polygonise(f, lo, hi, h)); HV, HF = plinth(); print(len(F), V.min(0).round(3), V.max(0).round(3), '%.1f s' % (time.time()-t)); np.savez('/tmp/venus/prev2.npz', V=np.concatenate([V, HV]), F=np.concatenate([F, HF+len(V)]))
