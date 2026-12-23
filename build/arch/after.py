"""Last step on the finished model: moves vertices of a few parts, so that the light maps (tied to UV1) stay valid. Topology, UV0 and UV1 are kept,
normals are worked out again where something moved. Always starts from the untouched copy, so it can be run as often as you like:

  python3 build/arch/after.py [OUT.glb]        build/bake/arch_raw_before4.glb -> build/bake/arch_raw.glb (or OUT.glb), and
                                               build/arch/colliders_before4.json -> build/arch/colliders.json (or OUT_colliders.json)
arch.py knows only the old pedestals: after a new run of arch.py (with platform.drum r .72, lip_r .88 and pedestal_h 1.5 in the layout) copy its two files to *_before4 first.

What it does, and where the numbers come from:
  pedestals   both pool statues: lid 1.45 m wide, its top 1.22 m over the deck. Joint fit of four of photographs (cameras and pedestal solved
              together, residuals 1 to 3 px), width tied to the scan and the aerial picture
  domes       the two big shells are squares with cut corners, not octagons; measured in the scan (cuts at y 16 to 21)
  cascade     the balustrade runs into the lamps' piers at both ends (his photograph)
  lamps       their sixteen stone pedestals get the profile of the real ones (his photograph)
  cascade     flat mouldings with sharp arrises instead of round ones, balusters with the belly above; terrace: its balusters are square pillars
  leisure     no stone piers beside the corner stairs of the leisure pool (scan, aerial picture)
  one plane   two faces of two materials in one plane flicker (the page shifts the picture by a part of a pixel every frame): the hidden one is cut away (oneplane.py),
              the rims of the hidden step slabs no longer stand before the terrace wall, the gutter grates lie 8 mm over their granite, the pier at the end of the
              cascade stands 11 mm over the handrail. New corners get their light map place from the face they lie in. PLAIN=1 leaves this step out (to compare:
              holes.py BEFORE AFTER looks for holes from the eye places, coplanar.py --raw FILE lists what is left)"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import json, os, struct, sys, math, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W_ = ROOT+'/'; SRC = W_+'build/bake/arch_raw_before4.glb'; OUT = W_+'build/bake/arch_raw.glb'
T_ = {5126: np.float32, 5125: np.uint32, 5123: np.uint16}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}

class Glb:
    """a GLB written by slim.write_glb: every primitive with arrays of its own (P, N, UV0, UV1, triangles)"""
    def __init__(s, path):
        b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; s.g = json.loads(b[20:20+n]); B = b[20+n+8:]; s.p = []
        def arr(i): a = s.g['accessors'][i]; v = s.g['bufferViews'][a['bufferView']]; c = NC[a['type']]; return np.frombuffer(B, T_[a['componentType']], count=a['count']*c, offset=v.get('byteOffset', 0)+a.get('byteOffset', 0)).reshape(-1, c).copy()
        for nd in s.g['nodes']:
            for p in s.g['meshes'][nd['mesh']]['primitives']: s.p.append(Prim(nd['name'], s.g['materials'][p['material']]['name'], p, *[arr(p['attributes'][k]) for k in ('POSITION', 'NORMAL', 'TEXCOORD_0', 'TEXCOORD_1')], arr(p['indices']).reshape(-1, 3)))
    def prims(s): return s.p
    def save(s, path):
        B = bytearray(); V = []; A = []
        def acc(a, typ, comp, tgt, mm=False):
            while len(B) % 4: B.append(0)
            V.append(dict(buffer=0, byteOffset=len(B), byteLength=a.nbytes, target=tgt)); B.extend(a.tobytes()); q = dict(bufferView=len(V)-1, componentType=comp, count=len(a) if typ != 'SCALAR' else a.size, type=typ)
            if mm: q['min'] = [float(v) for v in a.min(0)]; q['max'] = [float(v) for v in a.max(0)]
            A.append(q); return len(A)-1
        for p in s.p: p.g['attributes'] = dict(POSITION=acc(p.P.astype('<f4'), 'VEC3', 5126, 34962, True), NORMAL=acc(p.N.astype('<f4'), 'VEC3', 5126, 34962), TEXCOORD_0=acc(p.U.astype('<f4'), 'VEC2', 5126, 34962), TEXCOORD_1=acc(p.L.astype('<f4'), 'VEC2', 5126, 34962)); p.g['indices'] = acc(p.I.ravel().astype('<u4'), 'SCALAR', 5125, 34963)
        J = {**s.g, 'accessors': A, 'bufferViews': V, 'buffers': [dict(byteLength=len(B)+(-len(B) % 4))]}; q = json.dumps(J, separators=(',', ':')).encode(); q += b' '*(-len(q) % 4); B += b'\0'*(-len(B) % 4)
        open(path+'.tmp', 'wb').write(b'glTF'+struct.pack('<II', 2, 28+len(q)+len(B))+struct.pack('<I', len(q))+b'JSON'+q+struct.pack('<I', len(B))+b'BIN\0'+bytes(B)); os.replace(path+'.tmp', path)

class Prim:
    def __init__(s, node, mat, g, P, N, U, L, I): s.node, s.mat, s.g, s.P, s.N, s.U, s.L, s.I = node, mat, g, P, N, U, L, I
    def add(s, P, N, U, L, I): s.P = np.concatenate([s.P, np.asarray(P, 'f4')]); s.N = np.concatenate([s.N, np.asarray(N, 'f4')]); s.U = np.concatenate([s.U, np.asarray(U, 'f4')]); s.L = np.concatenate([s.L, np.asarray(L, 'f4')]); s.I = np.concatenate([s.I, np.asarray(I, 'u4')])
    def parts(s, tol=2e-4):
        """label of every vertex: pieces that touch at corner points"""
        _, inv = np.unique(np.round(s.P/tol).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); T = inv[s.I]; n = inv.max()+1
        return connected_components(coo_matrix((np.ones(2*len(T)), (np.r_[T[:, 0], T[:, 1]], np.r_[T[:, 1], T[:, 2]])), shape=(n, n)), directed=False)[1][inv]

def face_normals(P, I): n = np.cross(P[I[:, 1]]-P[I[:, 0]], P[I[:, 2]]-P[I[:, 0]]); return n
def renormal(p, moved, P0, N0):
    """new normals for vertices whose surroundings moved. Edges stay as hard or as soft as they were: every vertex takes the mean of those faces at its place
    whose old normal lay within the angle that the old vertex normal shows"""
    hit = moved[p.I].any(1); I = p.I[hit]
    if not len(I): return
    F0 = face_normals(P0, I); a0 = np.linalg.norm(F0, axis=1, keepdims=True); F0 = F0/np.maximum(a0, 1e-15); F1 = face_normals(p.P.astype('f8'), I); a1 = np.linalg.norm(F1, axis=1, keepdims=True); f1 = F1/np.maximum(a1, 1e-15)
    v = np.unique(I); _, inv = np.unique(np.round(P0[v]/2e-4).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); place = np.full(len(P0), -1); place[v] = inv
    # corners: angle weights
    C = p.P[I].astype('f8'); w = np.zeros((len(I), 3))
    for k in range(3): e, f = C[:, (k+1) % 3]-C[:, k], C[:, (k+2) % 3]-C[:, k]; w[:, k] = np.arccos(np.clip((e*f).sum(1)/np.maximum(np.linalg.norm(e, axis=1)*np.linalg.norm(f, axis=1), 1e-15), -1, 1))
    cp = place[I].ravel(); cf = np.repeat(np.arange(len(I)), 3); cw = w.ravel(); o = np.argsort(cp, kind='stable'); cp, cf, cw = cp[o], cf[o], cw[o]; st = np.searchsorted(cp, np.arange(inv.max()+2))
    own = {}
    for t, tri in enumerate(I):
        for q in tri: own.setdefault(int(q), []).append(t)
    for q in v:
        k = place[q]; f = cf[st[k]:st[k+1]]; ww = cw[st[k]:st[k+1]]; n0 = N0[q]; mine = own[int(q)]; lim = min(min(float(F0[t]@n0) for t in mine)-.02, .985); s = (F0[f]@n0 >= lim) & (a1[f, 0] > 1e-12)
        if not s.any(): s = np.isin(f, mine)
        n = (f1[f[s]]*ww[s][:, None]).sum(0); l = np.linalg.norm(n)
        if l > 1e-9: p.N[q] = n/l

# ================================================================== pedestals of the two pool statues
LID, TOP, WALL = .725, 1.22, .654                      # radius of the lid, its height over the deck, radius of the drum
FLANK, FRONT = .41, .59                                # the part of the lid over the spout: half width (= radius of its round front), middle of that round
J1 = math.acos(.29/LID)                                # angle where the disc of the lid ends beside it
def smooth(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
Y = lambda y: np.interp(y, [-1.45, -.14, .06, .266, .272, 1.196, 1.198, 1.2, 1.3135, 1.5], [-1.45, -.14, -.012, .2015, .204, .921, .9225, .922, 1.027, TOP])     # heights of the wall and the lid
def tuck(a, w): return np.sign(a)*(np.abs(a)-w*smooth(.62, .5, np.abs(a)))      # the ends of a ring reach on under the round front
def lid_outline(n0=63, n1=29, m=8):
    """new places of the outline points of union_plan(): m points of the disc beside each old corner become the straight flanks"""
    d1 = LID*math.cos(J1); f = [(FRONT+(d1-FRONT)*i/(m-1), FLANK) for i in range(m)]; k = n0+1-2*m; disc = [(LID*math.cos(a), LID*math.sin(a)) for a in np.linspace(J1, 2*math.pi-J1, k)]
    front = [(FRONT+FLANK*math.cos(t), FLANK*math.sin(t)) for t in np.linspace(-math.pi/2, math.pi/2, n1+1)]; return np.array(f+disc+[(x, -z) for x, z in f[::-1]][:-1]+front[:-1])

def pedestal(prims, side):
    """d: from the axis of the drum towards the pool, s: across; the same for both sides, the left one is the mirror image"""
    n = 0
    for p in prims:
        if p.node != 'ground' or p.mat not in ('stone_light', 'tile_cream', 'iron_black', 'granite'): continue
        P0 = p.P.astype('f8').copy(); N0 = p.N.astype('f8').copy(); d, s, y = side*P0[:, 0]-34.1, P0[:, 2].copy(), P0[:, 1].copy(); near = np.hypot(d, s) < 1.6
        if not near.any(): continue
        p.side = side; lab = p.parts(); D, S_, H = d.copy(), s.copy(), y.copy(); r, a = np.hypot(d, s), np.arctan2(s, d)
        polar = lambda q, R, A: (D.__setitem__(q, R*np.cos(A)), S_.__setitem__(q, R*np.sin(A)))
        for k in np.unique(lab[near]):
            q = lab == k; b = (d[q].min(), d[q].max(), s[q].min(), s[q].max(), y[q].min(), y[q].max(), r[q].min(), r[q].max()); lobe = b[0] > .5
            if p.mat == 'granite' or (p.mat == 'tile_cream' and b[7] > 2):       # rim and tiles of the platform run on to the smaller drum
                if p.mat == 'granite': e = q & near & (np.abs(s)*.95-d*.313 < .9); S_[e] = np.sign(s[e])*(np.abs(s[e])-.195); D[e] = d[e]+.064
                else: e = q & (r < 1.0); polar(e, np.full(e.sum(), .712), a[e]); H[e] = np.where(y[e] > -.5, -.004, y[e])
                continue
            if b[7] > 2: continue
            if p.mat == 'tile_cream':                                            # tiles under the drum
                if not lobe: polar(q, np.full(q.sum(), .700), a[q])
                else: al = np.arctan2(s[q], d[q]-.70)*1.32; D[q] = FRONT+.352*np.cos(al); S_[q] = .352*np.sin(al)      # reaches into the wall of the drum
                H[q] = np.where(y[q] > -.5, -.004, y[q])
            elif p.mat == 'iron_black':
                if lobe: al = np.arctan2(s[q], d[q]-.70); D[q] = FRONT+.268*np.cos(al); S_[q] = .268*np.sin(al); H[q] = np.interp(y[q], [1.14, 1.192], [.893, .95])      # the slot
                else: polar(q, np.full(q.sum(), .612), a[q]); H[q] = np.interp(y[q], [.25, 1.2], [.19, .922])
            elif b[4] < -.1:                                                      # stone foot over the water: only a thin edge between the tiles and the foot is left of it
                u = np.where(np.abs(np.hypot(d[q]-.70, s[q])-.44) < np.abs(r[q]-.90), 1, 0); al = np.arctan2(s[q], d[q]-.70); f = np.clip(np.hypot(d[q]-.70, s[q])-.44, 0, .055); e_ = np.clip(r[q]-.90, 0, .055)
                D[q] = np.where(u == 1, FRONT+(.345+f*.2)*np.cos(al), (.700+e_*.2)*np.cos(a[q])); S_[q] = np.where(u == 1, (.345+f*.2)*np.sin(al), (.700+e_*.2)*np.sin(a[q])); H[q] = np.interp(y[q], [-.14, -.11, .02, .055, .075], [-.03, -.028, -.012, -.008, -.006])
            elif not lobe and b[5] < .3:                                          # round foot of the drum
                o = r[q]-.72; X, Q_ = [-.01, .03, .085, .13, .155, .165], [-.012, .022, .050, .064, .070, .0725]; B = 180-np.abs(np.degrees(a[q])); polar(q, np.where((o > .02) & (o < .04) & (B > 132), .50, np.where(o < 0, np.where(B > 132, .48, WALL-.045-.029*smooth(100, 135, B)), WALL+np.interp(o, X, Q_))), tuck(a[q], .2)); H[q] = np.interp(y[q], [.06, .1, .185, .215, .238, .252, .262, .266], [-.012, .035, .138, .150, .170, .188, .1985, .2015])
            elif not lobe and b[4] > 1.3: lid(q, d, s, y, D, S_, H, p)            # the lid
            elif not lobe and b[4] > 1.19 and b[7] > .8:                          # mouldings under it
                o = r[q]-.72; g = np.abs(a[q]); R = WALL+np.interp(o, [-.01, 0, .024, .05, .064, .092, .117, .146], [-.01, 0, .010, .022, .030, .038, .044, .067]); top = (o > .13) & (g < J1-.02); R = np.where(o < 0, WALL-.045-.029*smooth(100, 135, 180-np.degrees(g)), R); R = np.where(top, np.minimum((FLANK-.012)/np.maximum(np.sin(g), .1), .66), R)      # beside the spout they show their upper side
                polar(q, np.where((o < .0235) & (y[q] < 1.201) & (g < .85), .44, R), tuck(a[q], .16)); H[q] = Y(y[q])+np.where(top, .001, 0)
            elif lobe and b[4] > 1.18:                                            # the same under the round front
                al, R = np.arctan2(s[q], d[q]-.70), np.hypot(d[q]-.70, s[q]); R = np.interp(R, [.295, .358, .37, .432, .446], [.262, .322, .334, .392, .404]); D[q] = FRONT+R*np.cos(al); S_[q] = R*np.sin(al); H[q] = np.interp(y[q], [1.187, 1.193, 1.252, 1.3125], [.940, .945, .988, 1.0262])
            elif lobe and b[5]-b[4] < .01 and b[4] > 1.1: al, R = np.arctan2(s[q], d[q]-.70), np.hypot(d[q]-.70, s[q]); D[q] = FRONT+R*.297/.325*np.cos(al); S_[q] = R*.297/.325*np.sin(al); H[q] = .902       # top of the half column
            elif lobe and b[5] > 1.1 and b[4] < .3:                               # rough half column
                al, R = np.arctan2(s[q], d[q]-.70), np.hypot(d[q]-.70, s[q]); D[q] = FRONT+(R-.03)*np.cos(al); S_[q] = (R-.03)*np.sin(al); H[q] = np.interp(y[q], [.23, 1.115, 1.15], [.165, .870, .902])
            elif lobe and b[5] < .3 and b[7] > 1:                                 # its foot
                al, R = np.arctan2(s[q], d[q]-.70), np.hypot(d[q]-.70, s[q]); al = al*(1+.45*smooth(1.0, 1.5, np.abs(al))); D[q] = FRONT+(R-.03-.05*smooth(.36, .47, R))*np.cos(al); S_[q] = (R-.03-.05*smooth(.36, .47, R))*np.sin(al); H[q] = np.interp(y[q], [.06, .085, .125, .165, .195, .212, .24], [-.012, .05, .095, .135, .160, .172, .19])
            elif b[5] < .1: D[q] = d[q]-.12; S_[q] = s[q]*.85; H[q] = -.02        # crumbs of the foot ring: out of sight
            elif b[5] > 1.25: D[q] = d[q]-.12; S_[q] = s[q]*.85; H[q] = y[q]-.27
            elif b[2] < -.45 and b[3] > .45: D[q] = np.where(d[q] > .5, np.where(np.abs(s[q]) > .55, .430, .445)+(d[q]-np.where(np.abs(s[q]) > .55, .545, .655)), d[q]); S_[q] = np.sign(s[q])*np.where(np.abs(s[q]) > .55, .440, .398)+(s[q]-np.sign(s[q])*np.where(np.abs(s[q]) > .55, .60, .505)); H[q] = np.minimum(Y(y[q]), .914)      # wall behind the half column
            else:                                                                # the stones of the wall: seven pieces show as three between open joints and one on each side of the spout
                e = .012; A = np.abs(np.degrees(np.where(a[q] < 0, a[q]+2*np.pi, a[q])-np.pi)); i = np.degrees(1.004); step = (180-i)*2/7        # degrees from the back of the drum
                OLD = [0, step/2, step/2*3, step/2*5, step/2*7]; NEW = [0, 32.35, 64.7, 97.0, 135.0]; half = np.degrees(.008/.72)
                X = [0]+[v for t in OLD[1:4] for v in (t-half, t+half)]+[OLD[4]-half]; g = math.degrees(.007/WALL); Z = [0, NEW[1]-g, NEW[1]+g, NEW[2]-.0, NEW[2]-.0, NEW[3]-g, NEW[3]+g, NEW[4]]
                B = np.interp(A, X, Z); sg = np.where(a[q] >= 0, 1, -1); al = np.radians(180-B)*sg; R = r[q]-.72+WALL-.029*smooth(100, 135, B); D[q] = R*np.cos(al); S_[q] = R*np.sin(al); H[q] = Y(y[q])
                if q.sum() > 40:                                                 # the grain of the stone keeps its size: the only change of UV0
                    for c, w_ in ((0, np.ptp(B)*WALL/(np.ptp(A)*.72)), (1, .7667)): u = p.U[q, c].astype('f8'); m_ = (u.min()+u.max())/2; p.U[q, c] = m_+(u-m_)*w_
        moved = (np.abs(np.stack([D-d, S_-s, H-y])) > 1e-6).any(0)
        if not moved.any(): continue
        p.P[moved, 0] = side*(D[moved]+34.1); p.P[moved, 1] = H[moved]; p.P[moved, 2] = S_[moved]; n += int(moved.sum()); renormal(p, moved, P0, N0)
    return n

def lid(q, d, s, y, D, S_, H, p):
    """every ring of the lid's outline (and the polygon on top) goes to the new outline, with the same distance to its edge"""
    R, r_, C = .87, .45, .70; a = math.acos((R*R+C*C-r_*r_)/(2*R*C)); g = math.atan2(R*math.sin(a), R*math.cos(a)-C)
    old = np.array([(R*math.cos(t), R*math.sin(t)) for t in np.linspace(a, 2*math.pi-a, 64)][:-1]+[(C+r_*math.cos(t), r_*math.sin(t)) for t in np.linspace(-g, g, 30)][:-1]); new = lid_outline(); m = len(old)
    def inward(Q): t = np.roll(Q, -1, 0)-np.roll(Q, 1, 0); t /= np.linalg.norm(t, axis=1, keepdims=True); return np.stack([-t[:, 1], t[:, 0]], 1)
    ni = inward(new); ix = np.nonzero(q)[0]; P = np.stack([d[ix], s[ix]], 1); k = np.argmin(np.linalg.norm(P[:, None]-old[None], axis=2), axis=1); e = np.interp(y[ix], [1.308, 1.309, 1.313, 1.482, 1.492, 1.4985, 1.5], [.012, .003, 0, 0, .003, .010, .020])
    N = new[k]+ni[k]*e[:, None]; D[ix] = N[:, 0]; S_[ix] = N[:, 1]; H[ix] = np.interp(y[ix], [1.308, 1.313, 1.482, 1.492, 1.4985, 1.5], [1.0225, 1.0270, 1.2005, 1.2115, 1.2185, TOP])
    # the flat top: the same corner points, triangles for the new outline
    flat = (np.abs(y[p.I]-1.5) < 1e-3).all(1) & q[p.I[:, 0]]; at = dict(zip(ix.tolist(), k.tolist())); v = np.unique(p.I[flat]); of = {}
    for u in v: of.setdefault(at[int(u)], int(u))
    ring = [of[i] for i in sorted(of)]; T = ears([(D[u], S_[u]) for u in ring]); f = np.nonzero(flat)[0]; assert len(T) == len(f), (len(T), len(f)); up = p.side
    for j, (a_, b_, c_) in zip(f, T): p.I[j] = (ring[a_], ring[b_], ring[c_]) if up < 0 else (ring[a_], ring[c_], ring[b_])

def ears(Q):
    """triangles of a simple polygon, counter-clockwise, well shaped ones first"""
    Q = np.array(Q, float); ix = list(range(len(Q))); cr = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]); T = []
    if sum(Q[i][0]*Q[(i+1) % len(Q)][1]-Q[(i+1) % len(Q)][0]*Q[i][1] for i in ix) < 0: ix = ix[::-1]
    while len(ix) > 3:
        best = None
        for j in range(len(ix)):
            a, b, c = ix[j-1], ix[j], ix[(j+1) % len(ix)]; A = cr(Q[a], Q[b], Q[c])
            if A <= 1e-9: continue
            if any(cr(Q[a], Q[b], Q[o]) >= 0 and cr(Q[b], Q[c], Q[o]) >= 0 and cr(Q[c], Q[a], Q[o]) >= 0 for o in ix if o not in (a, b, c)): continue
            L = np.linalg.norm(Q[a]-Q[c]); w = A/(L*L+1e-9)/(1+4*L)
            if best is None or w > best[0]: best = (w, j)
        j = best[1]; T.append((ix[j-1], ix[j], ix[(j+1) % len(ix)])); del ix[j]
    T.append(tuple(ix)); return T

# ================================================================== the two big domes
# Plan: a square with cut corners (faces at 1, corners at RHO of the distance from the axis), as in the scan at every height from 16 to 20 m; the old shell was an octagon.
RHO, RHO_L = 1.21, 1.12                                # shell; lantern
AXIS = {1: ((40.75, -34.55), (.0, .16)), -1: ((-39.95, -34.55), (-.06, .36))}          # old axis; how far the whole dome moves (scan: 40.75 -34.39 and -40.01 -34.19)
SHELL = [(17.05, 3.85, 17.05), (17.4, 3.77, 17.4), (17.8, 3.70, 17.8), (18.2, 3.57, 18.2), (18.6, 3.40, 18.6), (19.0, 3.16, 19.0), (19.36, 2.88, 19.36), (19.68, 2.59, 19.68), (19.92, 2.36, 19.90), (20.05, 2.20, 20.02)]      # old height, distance of the faces, height
COLLAR = [((1.7, 20.02), 1.90, 19.96), ((2.2, 19.98), 2.14, 19.96), ((2.32, 20.06), 2.17, 20.01), ((2.32, 20.22), 2.17, 20.09), ((2.22, 20.27), 2.08, 20.12), ((2.3, 20.36), 2.11, 20.16), ((2.42, 20.44), 2.13, 20.20), ((2.42, 20.58), 2.13, 20.31), ((2.2, 20.64), 2.00, 20.35), ((1.5, 20.78), 1.50, 20.52), ((1.25, 20.85), 1.25, 20.63)]
T = 23.0
CUPOLA = [((1.04, T), 1.00, 22.82), ((1.02, T+.25), 1.00, 23.08), ((.94, T+.6), .94, 23.36), ((.8, T+.95), .83, 23.64), ((.6, T+1.25), .70, 23.91), ((.42, T+1.42), .54, 24.18), ((.44, T+1.46), .57, 24.22), ((.3, T+1.52), .42, 24.28), ((.16, T+1.78), .20, 24.56), ((.12, T+2.02), .11, 24.86),
          ((.2, T+2.1), .17, 24.96), ((.36, T+2.18), .31, 25.06), ((.4, T+2.28), .34, 25.13), ((.3, T+2.4), .25, 25.22), ((.14, T+2.46), .12, 25.28), ((.15, T+2.56), .145, 25.36), ((.2, T+2.66), .17, 25.44), ((.12, T+2.78), .125, 25.54), ((.1, T+3.0), .12, 25.65)]
SPIRE = [((.095, 26.0), .115, 25.65), ((.085, 27.5), .105, 26.95), ((.07, 29.0), .09, 28.3), ((.055, 30.15), .075, 29.42), ((.1, 30.2), .11, 29.46), ((.1, 30.27), .11, 29.52), ((.06, 30.32), .075, 29.58), ((.08, 30.4), .08, 29.66), ((.19, 30.5), .15, 29.76), ((.21, 30.62), .18, 29.88), ((.13, 30.76), .12, 30.02), ((.03, 30.82), .04, 30.07), ((.02, 31.0), .012, 30.15), ((0, 31.12), 0., 30.42)]

def plan(a):
    """which of the eight sides (0 = towards +z, odd = corners) and the angle within it, -22.5 .. 22.5 degrees"""
    k = np.round(a/(np.pi/4)); return k.astype(int) % 8, a-k*np.pi/4
def cut_square(k, u, A, rho):
    """point on the cut square: side k, u = -1 .. 1 along it, A = distance of the main faces. -> x, z"""
    t = rho*math.sqrt(2)-1; odd = k % 2 == 1; d = np.where(odd, rho*A, A); s = np.where(odd, rho*A*math.tan(math.pi/4-math.atan(t)), A*t)*u; n = k*np.pi/4; return d*np.sin(n)+s*np.cos(n), d*np.cos(n)-s*np.sin(n)
def by_profile(r, y, tab, f=1.):
    """r, y -> new radius and height by the nearest point of an old profile"""
    q = np.array([o for o, _, _ in tab]); R = np.array([b for _, b, _ in tab]); H = np.array([c for _, _, c in tab]); i = np.argmin(np.hypot((r/f)[:, None]-q[None, :, 0], (y[:, None]-q[None, :, 1])*4), axis=1); return R[i], H[i]
def shove(q, x, z, X, Z, k, dr, w=1., g=1., dt=0., to=None):
    """moves a part that belongs to side k: outwards by dr, w times as wide, g times as deep, dt along the side, perhaps over to side `to`"""
    b = k*math.pi/4; c, s = math.cos(b), math.sin(b); o = x[q]*s+z[q]*c; t = x[q]*c-z[q]*s; m = (o.min()+o.max())/2; o = m+(o-m)*g+dr; t = t*w+dt; b = (k if to is None else to)*math.pi/4; c, s = math.cos(b), math.sin(b); X[q] = o*s+t*c; Z[q] = o*c-t*s

def lathe_fill(p, side):
    """The first model left out the faces that nobody could see. The new shape shows some of them (the far halves of the side faces, places beside the dormers): they are put back, columns n,
    rows of the profile as in sec_cz.py. A new corner takes the light of the nearest old one (same UV1), so the light maps need no room for it."""
    cx, cz = AXIS[side][0]; n = 0; o1 = lambda a: 1/np.maximum(np.abs(np.cos((a+math.pi/8) % (math.pi/4)-math.pi/8)), 1e-3)/1.03
    def shape(a, y, rr): m = np.clip((y-15.4)/4.8, 0, 1); return rr*(o1(a)*(1-m)*.55+(1-(1-m)*.55))
    ribs = lambda a, y, rr: shape(a, y, rr)+.05*((q8(a) > math.pi/8-.085) & (q8(a) < math.pi/8-.02)); q8 = lambda a: np.abs((a+math.pi/8) % (math.pi/4)-math.pi/8)
    for nc, f, prof in ((128, ribs, [(4.02, 17.05), (3.98, 17.4), (3.88, 17.8), (3.72, 18.2), (3.5, 18.6), (3.22, 19.0), (2.9, 19.36), (2.55, 19.68), (2.2, 19.92), (1.95, 20.05)]),
                        (48, shape, [(4.42, 15.4), (4.4, 16.1), (4.3, 16.14), (4.3, 16.3), (4.42, 16.36), (4.42, 16.46), (4.22, 16.52), (4.16, 16.86), (4.26, 16.9), (4.26, 17.0), (4.06, 17.06)]),
                        (32, lambda a, y, rr: rr*o1(a)**.8, [o for o, _, _ in COLLAR]), (32, lambda a, y, rr: rr*o1(a)**.9, [(1.22, 20.82), (1.16, 20.96), (1.02, 21.06), (1.0, 21.52), (1.08, 21.56), (1.08, 21.66), (.98, 21.7), (.96, 22.44), (1.05, 22.5), (1.05, 22.58), (1.16, 22.66), (1.24, 22.8), (1.24, 22.94), (1.06, 23.02)]),
                        (24, lambda a, y, rr: rr*(1+.02*np.cos(8*a)*(y < 24.3)), [o for o, _, _ in CUPOLA])):
        R = np.array([q[0] for q in prof]); H = np.array([q[1] for q in prof]); C = 2*math.pi*np.arange(nc)/nc; G = f(C[:, None], H[None], R[None]); m = len(prof)
        x, z, y = p.P[:, 0].astype('f8')-cx, p.P[:, 2].astype('f8')-cz, p.P[:, 1].astype('f8'); r = np.hypot(x, z)
        near = np.nonzero((np.abs(x) < 6) & (np.abs(z) < 6) & (y > H.min()-.02) & (y < H.max()+.02))[0]; c = np.arctan2(x[near], z[near])/(2*math.pi)*nc; ci = np.round(c).astype(int) % nc; ri = np.argmin(np.abs(y[near][:, None]-H[None])*3+np.abs(r[near][:, None]-G[ci]), axis=1)
        ok = (np.abs(c-np.round(c)) < .02) & (np.abs(y[near]-H[ri]) < .004) & (np.abs(r[near]-G[ci, ri]) < .003); near, ci, ri = near[ok], ci[ok], ri[ok]; key = np.full(len(x), -1); key[near] = ci*m+ri; at = {}
        for v, kk in zip(near, ci*m+ri): at.setdefault(int(kk), int(v))
        T = key[p.I]; T = T[(T >= 0).all(1)]; have = set()
        for tri in T: cs = sorted({int(q)//m for q in tri}); rs = sorted({int(q) % m for q in tri}); have.update([(cs[0] if cs[-1]-cs[0] == 1 else cs[-1], rs[0])] if len(cs) == 2 and len(rs) == 2 and rs[1]-rs[0] == 1 else [])
        gx, gz = G*np.sin(C)[:, None], G*np.cos(C)[:, None]; K = np.array(list(at)); Kc, Kr = K//m, K % m; V = {}; P, N, U, L, I = [], [], [], [], []; base = len(p.P)
        def corner(i, j):
            k = i*m+j; a = 2*math.pi*i/nc; i %= nc                               # the last column lies where the first one is, its texture one turn further
            if k not in V:
                d = np.abs(Kc-i); d = np.minimum(d, nc-d); w = at[int(K[np.argmin(d*128/nc*.6+np.abs(Kr-j)*.8)])]; V[k] = base+len(P); P.append((cx+gx[i, j], H[j], cz+gz[i, j])); N.append((math.sin(a), .3, math.cos(a))); U.append((a*R.max(), 1-(H[0]+np.hypot(np.diff(R[:j+1]), np.diff(H[:j+1])).sum()))); L.append(p.L[w])
            return V[k]
        front = np.cos(C+math.pi/nc) > -.76                    # nothing on the far side
        for i in range(nc):
            for j in range(m-1):
                if (i, j) in have or not front[i]: continue
                a, b, c_, d = corner(i, j), corner(i+1, j), corner(i+1, j+1), corner(i, j+1); I += [(a, b, c_), (a, c_, d)]
        if I: p.add(P, N, U, L, I); n += len(I)
    return n

def dome(prims, side):
    (cx, cz), (sx, sz) = AXIS[side]; n = 0; tan = math.tan(math.pi/8); oct_ = lambda al: 1/np.cos(al)/1.03; E = RHO*math.sqrt(2)-1; pi4 = math.pi/4
    OLD = [(4.02, 17.05), (3.98, 17.4), (3.88, 17.8), (3.72, 18.2), (3.5, 18.6), (3.22, 19.0), (2.9, 19.36), (2.55, 19.68), (2.2, 19.92), (1.95, 20.05)]
    whole = next(p for p in prims if p.node == 'facade_czigler' and p.mat == 'copper_dark'); print('  faces put back:', lathe_fill(whole, side))
    for p in prims:
        if not p.node.startswith('facade_czigler'): continue
        P0 = p.P.astype('f8').copy(); N0 = p.N.astype('f8').copy(); x, y, z = P0[:, 0]-cx, P0[:, 1], P0[:, 2]-cz; near = (np.abs(x) < 6.4) & (np.abs(z) < 6.4) & (y > 10.4)
        if not near.any(): continue
        lab = p.parts(); X, Y_, Z = x.copy(), y.copy(), z.copy(); hit = np.zeros(len(x), bool); cu = p.mat == 'copper_dark'
        for c in np.unique(lab[near]):
            q = lab == c; r = np.hypot(x[q], z[q]); y0, y1, R1, N = y[q].min(), y[q].max(), r.max(), int(q.sum())
            if y0 < 10.55 or R1 > 8: continue
            hit |= q; a = np.arctan2(x[q], z[q]); k, al = plan(a); u = np.tan(al)/tan; m = np.clip((y[q]-15.4)/4.8, 0, 1); f = oct_(al)*(1-m)*.55+(1-(1-m)*.55); mid = int(round(math.atan2(x[q].mean(), z[q].mean())/pi4)) % 8
            def put(A, H, rho, uu=u): X[q], Z[q] = cut_square(k, uu, A, rho); Y_[q] = H
            turn = lambda *o: shove(q, x, z, X, Z, mid, *o)
            if cu and y0 > 17.0 and y1 < 20.06 and (y1-y0 < .03 or N > 300 or (N < 6 and R1 < 4.05)):          # shell, its seams, and splinters of it
                A, Hn = (np.interp(y[q], [o for o, _, _ in SHELL], [w[i_] for w in SHELL]) for i_ in (1, 2))
                if y1-y0 >= .03:                                                 # columns of the shell: a round rib on both sides of every edge, the rest shared out over the flat sheets
                    odd = k % 2 == 1; H = np.where(odd, RHO*A*math.tan(pi4-math.atan(E)), A*E); i = (math.pi/8-np.abs(al))/(math.pi/64); e = np.interp(i, [0, 1, 2, 3, 4], [0, .075, .115, .195, .235]); e = np.where(i > 4, .235+(H-.235)*(i-4)/4, e)
                    uu = np.sign(al)*(1-e/H); rib = np.interp(i, [0, 1, 2, 3, 4, 5], [0, 0, .065, .065, 0, 0]); put(A+np.where(odd, rib/RHO, rib), Hn, RHO, uu); p.U[q, 0] = k*6.1+uu*np.where(odd, .79, 2.74)      # sheets of copper keep their size
                else: put(A+np.maximum(r-np.interp(y[q], [b for _, b in OLD], [b for b, _ in OLD])*f, .004)*.8, y[q], RHO)
            elif cu and y0 > 15.35 and y1 < 17.08 and R1 < 4.6 and y1-y0 > .15 and N not in (20, 28): put(r/f*np.interp(y[q], [15.4, 16.5, 17.06], [.970, .972, .954]), y[q], RHO)       # copper foot of the shell
            elif cu and y0 > 19.9 and y1 < 20.9: A, H = by_profile(r, y[q], COLLAR, oct_(al)**.8); put(A, H, RHO)
            elif cu and y0 > 20.8 and y1 < 23.05 and N > 150: put(r/oct_(al)**.9*1.03, y[q]-.20, RHO_L)                                      # lantern
            elif cu and y0 > 22.98 and y1 < 26.01: A, H = by_profile(r, y[q], CUPOLA); w = A/np.maximum(r, 1e-6); X[q], Z[q], Y_[q] = x[q]*w, z[q]*w, H
            elif cu and y0 > 25.9: A, H = by_profile(r, y[q], SPIRE); w = np.where(r > 1e-6, A/np.maximum(r, 1e-6), 1); X[q], Z[q], Y_[q] = x[q]*w, z[q]*w, H
            elif y0 > 21.7 and y1 < 22.4 and R1 < 1.06: turn(.15 if mid % 2 else .035); Y_[q] = y[q]-.20                                                       # louvres
            elif y0 > 21.6 and y1 < 23.4 and R1 > .95:                                                                                       # corner posts of the lantern with their masks
                j = math.floor(math.atan2(x[q].mean(), z[q].mean())/pi4); b = (j+.5)*pi4; te = math.atan(RHO_L*math.sqrt(2)-1); b1 = (j//2*2)*pi4+(te if j % 2 == 0 else math.pi/2-te); g = 1.0/math.cos(te)-1.02; Y_[q] = np.where(y[q] > 22.55, 22.55+(y[q]-22.59)*1.35, y[q]-.20); g = g-.42*np.maximum(Y_[q]-22.85, 0); c_, s_ = math.cos(b1-b), math.sin(b1-b)
                X[q] = x[q]*c_+z[q]*s_+g*math.sin(b1); Z[q] = -x[q]*s_+z[q]*c_+g*math.cos(b1)
            elif cu and y0 > 19.5 and y1 < 19.8:                                                                                              # small roof lights below the collar: three towards the pool and three towards the apse
                if mid % 2 == 0: turn(-.10)
                else: ap = 6 if side > 0 else 2; to, dt = {1: (0, .82), 7: (0, -.82), 5: (ap, .82), 3: (ap, -.82)}[mid]; turn(-.16, .85, 1., dt, to); Y_[q] = 19.55+(y[q]-19.55)*.75
            elif y0 > 16.85 and y1 < 18.65 and R1 < 4.55: turn(-.24)                                                                          # dormers
            elif cu and y0 > 15.4 and y1 < 16.2 and R1 > 5: turn(-.06, 2.1, .72)                                                              # scrolls on the corners of the drum
        if not hit.any(): continue
        same = np.hypot(np.hypot(X-x, Z-z), Y_-y) < 1e-6; p.P[hit, 0] = X[hit]+cx+sx; p.P[hit, 1] = Y_[hit]; p.P[hit, 2] = Z[hit]+cz+sz; n += int(hit.sum()); renormal(p, hit & ~same, P0, N0)
    return n

# ================================================================== cascade: flat mouldings with sharp arrises, slim balusters
# reference pictures at 237 pixels a metre: the waist of the plinths is a plain band between two thin fillets, cornice and handrail are level steps, the balusters have their
# belly in the upper half. Ours had round tori and balusters that stood on their heads. Rows of the profile: old height, old distance from the plan line -> new ones.
CASC_LINE = [(12.2, -8.85), (11.4, -8.93), (10.6, -9.2), (9.95, -9.6), (9.47, -9.98), (9.42, -9.86), (9.0, -9.94), (8.3, -10.0), (7.6, -9.96), (6.95, -9.86), (6.9, -9.7), (6.5, -9.52), (6.1, -9.55), (5.72, -9.75), (5.55, -9.92), (5.52, -10.12), (5.1, -10.28), (4.7, -10.48), (4.35, -10.62), (3.4, -10.52), (2.45, -10.38), (2.42, -10.16), (1.95, -10.02), (1.6, -9.75), (1.1, -9.47), (.55, -9.3), (0, -9.25)]      # as in sec_cz2.py
PLINTH = [(.420, -.015, .420, -.015), (.440, .010, .425, .012), (.470, .040, .447, .012), (.520, .050, .452, .032), (.570, .030, .580, .032), (.600, .000, .585, .000), (.620, -.030, .605, -.028), (.930, -.030, .930, -.030), (.940, -.010, .940, .000),
          (.955, .000, .945, .000), (.970, .040, .950, .040), (1.020, .060, 1.018, .040), (1.030, .060, 1.022, .066), (1.050, .100, 1.045, .066), (1.090, .120, 1.050, .112), (1.130, .120, 1.130, .112)]      # arrises at y .425, .605, .945, 1.045: there surfaces.js draws its fine dark lines
SILL = [(.470, -.015, .494, -.015), (.490, .015, .498, .012), (.530, .030, .516, .012), (.570, .030, .520, .030), (.600, .000, .600, .030)]
RAILS = [(.990, .14, 1.006, .140), (1.000, .17, 1.010, .168), (1.040, .19, 1.061, .168), (1.090, .19, 1.066, .192), (1.120, .17, 1.122, .192)]                    # height, distance from the middle of the rail (.24 behind the plan line)
VASE = [(.644, .049, .640, .062), (.670, .063, .667, .062), (.718, .095, .676, .045), (.763, .085, .702, .034), (.829, .051, .782, .053), (.889, .041, .842, .061), (.903, .066, .892, .046), (.922, .066, .910, .034), (.933, .081, .928, .058), (.970, .081, .970, .064)]

def harden(p, tri, angle=35.):
    """normals of these triangles from their own shape: soft where neighbours meet at less than the angle, a sharp edge elsewhere. A corner that needs two normals is doubled, with the same UV1"""
    P = p.P.astype('f8'); F = face_normals(P, p.I); a = np.linalg.norm(F, axis=1, keepdims=True); f = F/np.maximum(a, 1e-15); C = P[p.I]; w = np.zeros((len(p.I), 3))
    for k in range(3): e, g = C[:, (k+1) % 3]-C[:, k], C[:, (k+2) % 3]-C[:, k]; w[:, k] = np.arccos(np.clip((e*g).sum(1)/np.maximum(np.linalg.norm(e, axis=1)*np.linalg.norm(g, axis=1), 1e-15), -1, 1))
    _, inv = np.unique(np.round(P/2e-4).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1); cp = inv[p.I].ravel(); o = np.argsort(cp, kind='stable'); st = np.searchsorted(cp[o], np.arange(inv.max()+2)); cf = np.repeat(np.arange(len(p.I)), 3)[o]; cw = w.ravel()[o]; cos = math.cos(math.radians(angle))
    seen = {}; new = []; at = {}
    for t in tri:
        for k in range(3):
            v = int(p.I[t, k]); g = inv[v]; j = cf[st[g]:st[g+1]]; s = (f[j]@f[t] >= cos) & (a[j, 0] > 1e-12)
            n = (f[j[s]]*cw[st[g]:st[g+1]][s][:, None]).sum(0) if s.any() else f[t]; l = np.linalg.norm(n); n = n/l if l > 1e-9 else p.N[v]/max(np.linalg.norm(p.N[v]), 1e-9); key = (v, *np.round(n*200).astype(int))
            if key in seen: q = seen[key]
            elif v not in at: q = v; at[v] = 1; p.N[v] = n
            else: q = len(p.P)+len(new); new.append((v, n))
            seen[key] = q; at.setdefault(v, 1); p.I[t, k] = q
    if new: v = np.array([q for q, _ in new]); p.add(p.P[v], np.array([n for _, n in new]), p.U[v], p.L[v], np.zeros((0, 3), 'u4'))
    return len(new)

def cascade_profiles(prims):
    def smooth_line(Q, n=3):
        Q = np.array(Q, float); out = [tuple(Q[0])]
        for i in range(len(Q)-1):
            a, b, c, d = Q[max(i-1, 0)], Q[i], Q[i+1], Q[min(i+2, len(Q)-1)]
            for k in range(1, n+1): t = k/n; out.append(tuple(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3)))
        return np.array(out)[::-1]
    CF = CASC_LINE; L = {k: smooth_line(v) for k, v in dict(end=CF[0:5], tri=CF[5:10], nose=CF[10:15], arm=CF[15:19], wall=CF[18:21], ven=CF[21:]).items()}; names = list(L); plinth = np.array([k in ('tri', 'nose', 'ven') for k in names])
    p = next(q for q in prims if q.node == 'cascade' and q.mat == 'stone_light'); P0 = p.P.astype('f8').copy(); X = np.abs(P0[:, 0]); y = P0[:, 1]; Q = np.stack([X, P0[:, 2]], 1); D = np.zeros((len(Q), len(L))); NX = np.zeros((len(Q), len(L), 2))
    for i, q in enumerate(L.values()):
        a, b = q[:-1], q[1:]; ab = b-a; l2 = (ab**2).sum(1); t = np.clip(((Q[:, None]-a)*ab).sum(2)/l2, 0, 1); c = a+t[..., None]*ab; d = np.linalg.norm(Q[:, None]-c, axis=2); j = d.argmin(1); k = np.arange(len(Q)); l = np.sqrt(l2[j])[:, None]; nn = np.stack([-ab[j, 1], ab[j, 0]], 1)/l; s = np.sign(((Q-c[k, j])*nn).sum(1)); D[:, i] = d[k, j]*s; out = (Q-c[k, j])/np.maximum(d[k, j], 1e-9)[:, None]*s[:, None]; NX[:, i] = np.where((np.abs(D[:, i:i+1]) > .004), out, nn)
    lab = p.parts(); n = lab.max()+1; lo, hi = np.full((n, 3), 1e9), np.full((n, 3), -1e9); np.minimum.at(lo, lab, P0); np.maximum.at(hi, lab, P0); w = hi-lo; vase = (w[:, 0] < .3) & (w[:, 2] < .3) & (w[:, 1] > .3) & (lo[:, 1] > .6) & (lo[:, 1] < .7)
    moved = np.zeros(len(P0), bool)
    for k in np.nonzero(vase)[0]:
        q = lab == k; c = (lo[k]+hi[k])/2; dx, dz = P0[q, 0]-c[0], P0[q, 2]-c[2]; r = np.hypot(dx, dz); T = np.array(VASE); i = np.abs(y[q][:, None]-T[None, :, 0]).argmin(1); f = np.where(r > 1e-4, T[i, 3]/np.maximum(r, 1e-6), 1); p.P[q, 0] = c[0]+dx*f; p.P[q, 2] = c[2]+dz*f; p.P[q, 1] = T[i, 2]; moved |= q
    pier = (np.minimum(np.abs(lo[:, 0]), np.abs(hi[:, 0])) > 11.68) & (np.abs(np.abs(lo[:, 0]+hi[:, 0])/2-12.12) < .4) & ~vase; free = ~vase[lab] & ~pier[lab]; near = np.abs(D).argmin(1)
    def rows(sel, tab, d, col, ref=0.):
        """vertices of one kind of profile: the nearest row, small steps at the joints of the stones are kept"""
        T = np.array(tab); i = np.abs(y[sel][:, None]-T[None, :, 0]).argmin(1); f = np.where(np.abs(T[i, 1]) > .005, d/np.where(np.abs(T[i, 1]) > .005, T[i, 1], 1), 0); corner = (f > 1.2) & (f < 1.75) & (np.abs(d-T[i, 1]) > .003)      # at a corner the edge lies farther out: 1/cos of half the turn
        ok = (np.abs(y[sel]-T[i, 0]) < .0065) & ((np.abs(d-T[i, 1]) < .017) | corner); s = np.nonzero(sel)[0][ok]; i = i[ok]; dn = np.where(corner[ok], T[i, 3]*f[ok], T[i, 3]+(d[ok]-T[i, 1])); m = NX[s, col[ok]]*(dn-d[ok])[:, None]
        p.P[s, 0] = np.sign(P0[s, 0])*(X[s]+m[:, 0]); p.P[s, 2] = P0[s, 2]+m[:, 1]; p.P[s, 1] = T[i, 2]+(y[s]-T[i, 0]); moved[s] = True
    k = np.arange(len(P0)); d = D[k, near]
    s = free & plinth[near] & (np.abs(d) < .20) & (y > .41) & (y < 1.14); rows(s, PLINTH, d[s], near[s])
    s = free & ~plinth[near] & (np.abs(d) < .05) & (y > .46) & (y < .603); rows(s, SILL, d[s], near[s])
    # handrail: both sides of its middle line
    wall = np.nonzero(~plinth)[0]; e = D[:, wall]+.24; j = np.abs(e).argmin(1); e = e[k, j]; s = free & (np.abs(e) > .12) & (np.abs(e) < .21) & (y > .985) & (y < 1.1235)
    T = np.array(RAILS); i = (np.abs(y[s][:, None]-T[None, :, 0])+np.abs(np.abs(e[s])[:, None]-T[None, :, 1])*.6).argmin(1); ok = (np.abs(y[s]-T[i, 0]) < .0045) & (np.abs(np.abs(e[s])-T[i, 1]) < .012); v = np.nonzero(s)[0][ok]; i = i[ok]; m = NX[v, wall[j[v]]]*(np.sign(e[v])*(T[i, 3]-np.abs(e[v])+(np.abs(e[v])-T[i, 1])))[:, None]
    p.P[v, 0] = np.sign(P0[v, 0])*(X[v]+m[:, 0]); p.P[v, 2] = P0[v, 2]+m[:, 1]; p.P[v, 1] = T[i, 2]+(y[v]-T[i, 0]); moved[v] = True
    tri = np.nonzero(moved[p.I].any(1))[0]; print('  corners doubled:', harden(p, tri)); return int(moved.sum())

# ================================================================== ends of the cascade
# In reference pictures the balustrade runs into the lamp's pier at the same height, and the pier is hardly wider than the balustrade. Ours was a pedestal of 0.66 m that stood in front of it.
PIER = (11.94, -9.13, .265)                            # middle (mirrored at -x) and half width; its front lies in line with the wall below the balusters, its steps meet those of handrail and sill
def cascade_ends(prims):
    OLD = np.array([(.07, -.02), (.07, .16), (.05, .20), (.02, .23), (0, .27), (0, .92), (.015, .93), (.03, .97), (.07, 1.0), (.08, 1.04), (.08, 1.10), (.06, 1.12)]); NEW = np.array([(0, -.03), (.002, .493), (.036, .497), (.036, .602), (-.035, .608), (-.035, .962), (.004, .966), (.004, 1.008), (.022, 1.012), (.022, 1.061), (.040, 1.066), (.040, 1.136)]); n = 0; px, pz, a1 = PIER      # top: 11 mm above the ridge of the handrail that ends inside (it lay in one plane with it)
    for p in prims:
        if p.node != 'cascade': continue
        P0 = p.P.astype('f8').copy(); N0 = p.N.astype('f8').copy(); sg = np.sign(P0[:, 0]); x, y, z = np.abs(P0[:, 0]), P0[:, 1], P0[:, 2]; X, Y_, Z = x.copy(), y.copy(), z.copy(); lab = p.parts()
        for c in np.unique(lab[x > 11.4]):
            q = lab == c
            slab = p.mat == 'stone_light' and x[q].min() > 11.7 and x[q].max()-x[q].min() < .5 and y[q].min() > .3 and y[q].max() < .9 and y[q].max()-y[q].min() > .3
            if x[q].max() < 12.16 and not slab: continue
            if slab or x[q].min() > 11.68 and abs((x[q].min()+x[q].max())/2-12.12) < .4 and p.mat == 'stone_light' and not (x[q].min() > 12.2 and y[q].max()-y[q].min() < .06):       # the pedestal and its panels
                u, w = x[q]-12.12, z[q]+9.02; m = np.maximum(np.abs(u), np.abs(w))
                if y[q].min() < 0:                                              # body: the nearest point of the old profile, corner stays corner
                    i = np.argmin(np.hypot((m-.33)[:, None]-OLD[None, :, 0], y[q][:, None]-OLD[None, :, 1]), axis=1); inside = m < .32; f = np.where(inside, a1/.33, (a1+NEW[i, 0])/np.maximum(m, 1e-6)); X[q], Z[q], Y_[q] = px+u*f, pz+w*f, np.where(inside, 1.137, NEW[i, 1])
                else:                                                           # panels: they sit on the narrower die
                    side = np.abs(u).mean() > np.abs(w).mean(); o, s = (u, w) if side else (w, u); so = np.sign(o.mean()); o1 = so*(np.abs(o)-.33+a1-.035); s1 = s*(a1-.12)/.23; Y_[q] = .665+(y[q]-.36)*(.915-.665)/.47; X[q], Z[q] = (px+o1, pz+s1) if side else (px+s1, pz+o1)
            else: X[q] = np.minimum(x[q], 12.2 if p.mat == 'tile_dark' else px+.23)                                # rails and wall end inside the pier
        moved = (np.abs(np.stack([X-x, Y_-y, Z-z])) > 1e-6).any(0)
        if moved.any(): p.P[moved, 0] = sg[moved]*X[moved]; p.P[moved, 1] = Y_[moved]; p.P[moved, 2] = Z[moved]; n += int(moved.sum()); (harden(p, np.nonzero(moved[p.I].any(1))[0]) if p.mat == 'stone_light' else renormal(p, moved, P0, N0))
    return n

# ================================================================== balusters of the stone terrace (y 2.27 to 2.80, z -23.1)
# In reference pictures they are square pillars: a block on top, a shaft that is hardly narrower, a block below. Ours had a thin waist.
def terrace_balusters(prims):
    OLD, NEW = np.array([(2.270, 1), (2.390, 1), (2.420, .82), (2.600, .50), (2.630, .80), (2.670, 1), (2.800, 1)]), np.array([(2.270, 1), (2.362, 1), (2.376, .955), (2.648, .80), (2.655, .93), (2.664, 1), (2.800, 1)]); n = 0
    for p in prims:
        if not p.node.startswith('facade_czigler') or p.mat != 'stone_light': continue
        P0 = p.P.astype('f8').copy(); lab = p.parts(); k = lab.max()+1; lo, hi = np.full((k, 3), 1e9), np.full((k, 3), -1e9); np.minimum.at(lo, lab, P0); np.maximum.at(hi, lab, P0); w = hi-lo; moved = np.zeros(len(P0), bool)
        for b in np.nonzero((np.abs(w[:, 0]-.20) < .012) & (np.abs(w[:, 2]-.17) < .012) & (np.abs(lo[:, 1]-2.27) < .012) & (np.abs(hi[:, 1]-2.80) < .012))[0]:
            q = lab == b; c = (lo[b]+hi[b])/2; i = np.abs(P0[q, 1][:, None]-OLD[None, :, 0]).argmin(1); hx = np.array([.100, .100, .082, .050, .080, .100, .100])[i]; hz = np.array([.085, .085, .067, .035, .065, .085, .085])[i]
            p.P[q, 0] = c[0]+(P0[q, 0]-c[0])/hx*.100*NEW[i, 1]; p.P[q, 2] = c[2]+(P0[q, 2]-c[2])/hz*.085*NEW[i, 1]; p.P[q, 1] = NEW[i, 0]; moved |= q
        if moved.any(): n += int(moved.sum()); harden(p, np.nonzero(moved[p.I].any(1))[0])
    return n

# ================================================================== leisure pool: no stone piers beside the corner stairs
def leisure_piers(prims):
    """The pool was built as the mirror image of the thermal one, which has a pier of 2.0 x 0.75 m in each corner beside the swimming pool. Scan and aerial picture show open water there.
    Each pier is drawn back to a piece of coping and wall that closes the rim between its neighbours, 0.23 m in front of the old root of the pier; the layout's outline (gen_layout_v4.py, LE) runs along it."""
    n = 0; X0, K = -29.2, .1042
    for p in prims:
        if p.node != 'ground': continue
        P0 = p.P.astype('f8').copy(); N0 = p.N.astype('f8').copy(); lab = p.parts(); k = lab.max()+1; lo, hi = np.full((k, 3), 1e9), np.full((k, 3), -1e9); np.minimum.at(lo, lab, P0); np.maximum.at(hi, lab, P0)
        hit = (lo[:, 0] > -31.5) & (hi[:, 0] < -29.15) & (hi[:, 0]-lo[:, 0] > 1.9) & (np.minimum(np.abs(lo[:, 2]), np.abs(hi[:, 2])) > 11.0) & (np.maximum(np.abs(lo[:, 2]), np.abs(hi[:, 2])) < 11.9) & (p.mat in ('granite', 'tile_cream'))
        moved = hit[lab] | ((P0[:, 0] > -31.5) & (P0[:, 0] < -29.46) & (np.abs(np.abs(P0[:, 2])-11.45) < .45) & (P0[:, 1] > -1.5))      # and corners of the paving that lay hidden under the slab
        if not moved.any(): continue
        print('  %s: %d pieces' % (p.mat, int(hit.sum()))); X1, k1 = (-29.12, .1397) if p.mat == 'granite' else (X0, K); p.P[moved, 0] = X1+(P0[moved, 0]-X0)*k1; n += int(moved.sum()); renormal(p, moved, P0, N0)      # the slab of the coping reaches the lamp's pedestal and covers the slot that the paving left there
    return n

# ================================================================== pedestals of the lamps
# reference pictures shows the one at (-21.4, -9) at 77 pixels a metre: low broad plinth, sloping shoulder, short panelled die, cornice, hipped cap. Ours had a high slim die on a flat base.
# Same height as before (1.05: the iron lamp stands on it), and the lowest ring stays, because the paving ends there.
LAMP_OLD = np.array([(.37, -.02), (.37, .16), (.35, .20), (.32, .23), (.30, .27), (.30, .85), (.315, .86), (.33, .90), (.37, .93), (.38, .97), (.38, 1.03), (.36, 1.05)])
LAMP_NEW = np.array([(.37, -.02), (.37, .025), (.335, .04), (.333, .305), (.247, .415), (.247, .775), (.262, .785), (.280, .797), (.302, .806), (.306, .815), (.306, .935), (.21, 1.048)])
def lamp_pedestals(prims):
    p = next(q for q in prims if q.node == 'ground' and q.mat == 'stone_light'); P0 = p.P.astype('f8').copy(); N0 = p.N.astype('f8').copy(); lab = p.parts(); n = lab.max()+1
    lo, hi = np.full((n, 3), 1e9), np.full((n, 3), -1e9); np.minimum.at(lo, lab, P0); np.maximum.at(hi, lab, P0); w = hi-lo; mid = (lo+hi)/2; body = np.nonzero((np.abs(w[:, 0]-.76) < .01) & (np.abs(w[:, 2]-.76) < .01) & (np.abs(lo[:, 1]+.02) < .003) & (np.abs(hi[:, 1]-1.05) < .003))[0]; moved = np.zeros(len(P0), bool); at = []
    for b in body:
        q = lab == b; c = mid[b]; d = P0[q]-c; m = np.maximum(np.abs(d[:, 0]), np.abs(d[:, 2])); i = np.argmin(np.hypot(m[:, None]-LAMP_OLD[None, :, 0], P0[q][:, 1][:, None]-LAMP_OLD[None, :, 1]), axis=1); f = np.where(m < .3, 1, LAMP_NEW[i, 0]/np.maximum(m, 1e-6)); at.append((round(float(c[0]), 3), round(float(c[2]), 3)))
        p.P[q, 0] = c[0]+d[:, 0]*f; p.P[q, 2] = c[2]+d[:, 2]*f; p.P[q, 1] = LAMP_NEW[i, 1]; moved |= q
        for k in np.nonzero((np.hypot(mid[:, 0]-c[0], mid[:, 2]-c[2]) < .34) & (np.abs(lo[:, 1]-.36) < .003) & (np.abs(hi[:, 1]-.76) < .003))[0]:                     # raised panels
            q = lab == k; u, v = P0[q, 0]-c[0], P0[q, 2]-c[2]; side = np.abs(u).mean() > np.abs(v).mean(); o, t = (u, v) if side else (v, u); o1 = np.sign(o.mean())*(LAMP_NEW[4, 0]+(np.abs(o)-.30)*.75); t1 = t*.77; p.P[q, 0], p.P[q, 2] = (c[0]+o1, c[2]+t1) if side else (c[0]+t1, c[2]+o1); p.P[q, 1] = .46+(P0[q, 1]-.36)*.675; moved |= q
    renormal(p, moved, P0, N0); print('  lamps stand on', at); return int(moved.sum())

# ================================================================== two faces in one plane; rims of hidden slabs
# The picture is shifted by a part of a pixel in every frame, so two faces in one plane take turns pixel by pixel: the visitor saw the base of the deck terrace flicker
# between grey blocks and pale stone (sec_fr.py builds the wall of the terrace and the plinth of its balustrade in one plane). oneplane.py cuts the hidden one away,
# everywhere in the building; build/arch/coplanar.py lists such pairs. Two things it cannot do come first.
def grates(prims):
    """The bars of the gutter grates lie 3 mm over their granite plates; the pack rounds to 2.2 mm. Their tops go up to 8 mm (the bars are boxes, their sides grow)."""
    p = next(q for q in prims if q.node == 'ground' and q.mat == 'iron_black'); k = np.abs(p.P[:, 1]-.055) < .0006; p.P[k, 1] = .060; return int(k.sum())

def terrace_rims(prims):
    """sec_fr.py lays every step of the flights at the deck terrace as a slab under the whole terrace (it fills the ring that a step is). The slabs are hidden by the floor,
    but along the terrace wall their rims reach 2 cm out of the wall's face: two thin bright lines along its base, at y 0.125 and 0.25. Where an upright face stands right
    behind a slab's edge and looks outward (a ray from 6 cm outside, 5 cm above the slab, meets its front within 10.5 cm), the slab is cut back to 5 cm behind its edge:
    nothing that is hidden stands before the face that hides it. Only the large slabs (above 20 m2) at the three step heights are touched, and a wall that a tread
    runs against (it looks towards the tread) does not count. Everywhere else the slabs stay as they are: at the side flights (x 25.55 and -24.55, z 25.3 to 26.4)
    the top riser is missing, and the slab below the floor is what one sees in the slot."""
    import oneplane, shapely, shapely.geometry as sg
    from shapely.ops import unary_union
    from embreex import rtcore_scene as rtcs; from embreex.mesh_construction import TriangleMesh
    a = next(p for p in prims if p.node == 'balustrade_terrace' and p.mat == 'stone_light'); F = {}; mine = {}
    T = a.P[a.I].astype('f8'); n = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); k = np.nonzero((n[:, 1] > 1e-9) & (np.ptp(T[:, :, 1], axis=1) < 2e-4) & (T[:, 0, 1] > .05) & (T[:, 0, 1] < .48) & (np.abs(n[:, 1]) > .999*np.linalg.norm(n, axis=1)))[0]
    for t in k:
        y = round(float(T[t, 0, 1])*200)/200
        if y in (.125, .25, .375): F.setdefault(y, []).append(sg.Polygon(T[t][:, [0, 2]]).buffer(2e-4)); mine.setdefault(y, []).append(int(t))
    S = rtcs.EmbreeScene(); mesh = TriangleMesh(S, np.ascontiguousarray(np.concatenate([p.P[p.I] for p in prims]), np.float32)); plan = {}; shut = 0; length = 0.      # the only scene of this process (a second one gives wrong answers)
    for y in sorted(mine):
        U = unary_union(F[y]); B = []
        for g in getattr(U, 'geoms', [U]):
            if g.area < 20.: continue
            g = sg.polygon.orient(g)
            for ring in [g.exterior]+list(g.interiors):                      # the outside lies to the right of the way round
                c = np.array(ring.coords); d = np.linalg.norm(np.diff(c, axis=0), axis=1); m = np.maximum(np.ceil(d/.1), 1).astype(int)
                for i in range(len(d)):
                    if d[i] < 1e-6: continue
                    e = (c[i+1]-c[i])/d[i]; o = np.array([e[1], -e[0]]); q = c[i]+np.outer((np.arange(m[i])+.5)/m[i], c[i+1]-c[i]); B += [(x, z, o[0], o[1]) for x, z in q]
        if not B: continue
        B = np.array(B); org = np.stack([B[:, 0]+B[:, 2]*.06, np.full(len(B), y+.05), B[:, 1]+B[:, 3]*.06], 1).astype(np.float32); dr = np.stack([-B[:, 2], np.zeros(len(B)), -B[:, 3]], 1).astype(np.float32)
        r = S.run(org, dr, dists=np.full(len(B), .105, np.float32), query='INTERSECT', output=1); Ng = np.asarray(r['Ng']).astype('f8'); hit = (np.asarray(r['primID']) >= 0) & (Ng[:, 0]*B[:, 2]+Ng[:, 2]*B[:, 3] > .7*np.linalg.norm(Ng, axis=1))       # an upright face that looks outward
        if not hit.any(): continue
        shut += int(hit.sum()); length += hit.sum()*.1; trim = unary_union(shapely.buffer(shapely.points(B[hit, :2]), .08)).intersection(U.boundary.buffer(.05)); keep = U.difference(trim)
        for t in mine[y]: plan[t] = keep
    A_, I, n, m, area = oneplane.remove(dict(P=a.P, N=a.N, U=a.U, L=a.L), a.I, plan, .001); a.P, a.N, a.U, a.L, a.I = A_['P'], A_['N'], A_['U'], A_['L'], I; a.cut = getattr(a, 'cut', 0)+n
    print('  rims of the hidden slabs under the terrace: about %.0f m of edge with a wall behind it, %d faces cut, %d new ones, %.2f m2 taken away' % (length, n, m, area)); return area

WIDE = float(os.environ.get('WIDE', .04))      # and how far beside a block the pale wall turns grey too: the strips of pale wall in the gaps between the blocks of the slanted pieces
DEEP = float(os.environ.get('DEEP', .02))      # how far behind the pale wall a grey block may lie and still count as the face that should be seen there
def terrace_base(prims):
    """The base of the deck terrace: grey blocks (stone_grey) stand before the pale riser wall (stone_light). On the slanted pieces at the ends of the straight walls
    sec_fr.py turned the blocks by one degree: there the pale wall comes out before them by up to 15 mm, a pale panel among grey blocks (and where the first version of
    this step took the pale wall away, one looked past the block's side into the terrace: the light sliver at (21.19, 15.31)). The part of the pale wall that lies
    before a block, by 0.3 to 20 mm, becomes grey stone itself: the same faces with the same light, moved to the grey part. Nothing opens, nothing is pushed."""
    import oneplane as O
    a = next(p for p in prims if p.node == 'balustrade_terrace' and p.mat == 'stone_light'); b = next(p for p in prims if p.node == 'balustrade_terrace' and p.mat == 'stone_grey'); na = len(a.I)
    T = np.concatenate([a.P[a.I], b.P[b.I]]).astype('f8'); i, j, ar, h, N, area = O.pairs(T, DEEP); plan = {}
    for q in range(len(i)):
        x, y = int(i[q]), int(j[q])
        if (x < na) == (y < na): continue
        pale, grey = (x, y) if x < na else (y, x)
        if abs(N[pale, 1]) < .3: plan.setdefault(pale, [[], 0.])[0].append(T[grey])            # which part of the block lies behind the wall: the band in remove() says
    ext = np.ptp(np.concatenate([p.P for p in prims if p.node == 'balustrade_terrace']), axis=0).max()/65535; taken = dict(P=[], N=[], U=[], L=[])
    A_, I, n, m, ar2 = O.remove(dict(P=a.P, N=a.N, U=a.U, L=a.L), a.I, plan, 1.1*ext, gap=DEEP, band=(-DEEP, -3e-4), taken=taken, grow=WIDE); a.P, a.N, a.U, a.L, a.I = A_['P'], A_['N'], A_['U'], A_['L'], I; a.cut = getattr(a, 'cut', 0)+n
    if taken['P']:
        k = len(b.P); nn = np.array(taken['N']); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        b.P = np.concatenate([b.P, np.array(taken['P'], 'f4')]); b.N = np.concatenate([b.N, nn.astype('f4')]); b.U = np.concatenate([b.U, np.array(taken['U'], 'f4')]); b.L = np.concatenate([b.L, np.array(taken['L'], 'f4')])
        b.I = np.concatenate([b.I, (k+np.arange(len(taken['P']))).reshape(-1, 3).astype(b.I.dtype)])
    print('  base of the terrace: %d pale faces lay before a grey block, %.2f m2 of them are grey stone now (%d faces)' % (n, ar2, len(taken['P'])//3)); return ar2

def one_plane(prims):
    import oneplane
    import coplanar; W = os.path.dirname(os.path.abspath(__file__))+'/'; E = coplanar.eyes(json.load(open(W+'../layout_v4.json')), json.load(open(W+'colliders_before4.json')))     # where the visitor's eye can be
    print('  grates: %d corners raised' % grates(prims)); area = oneplane.building([p for p in prims if not p.node.startswith('balustrade_terrace')], eyes=E)
    # The deck terrace (both objects) is taken as it is in build/bake/arch_raw_r5.glb: the model the visitor has seen and found clean (base of grey blocks, rims of the hidden
    # slabs cut back). The general cut left a 1 mm rest of the pale wall under the top of the blocks there, which the page shows as a thin line, and terrace_base() made a
    # lighter patch; both functions stay here for a later, careful pass. KEEP arch_raw_r5.glb: the first version of this step, which made it, is not in this file any more.
    for p, q in zip(prims, Glb(W+'../bake/arch_raw_r5.glb').prims()):
        if p.node.startswith('balustrade_terrace'): assert (p.node, p.mat) == (q.node, q.mat); p.P, p.N, p.U, p.L, p.I = q.P, q.N, q.U, q.L, q.I; p.cut = 10**9
    return area

# ================================================================== what the walker bumps into
LAMPS4 = [(x, z) for x in (24.9, -24.9) for z in (-5.35, 5.35)]        # the four twin lamps on the inner banks of the half pools; their stone feet are props ('lamp_base')
def colliders(src, out):
    c = json.load(open(src)); D = [v for v in c['circles'] if abs(abs(v[0])-34.45) < .5 and v[1] == 0]; assert len(D) == 4
    for v in D: v[0], v[2] = math.copysign(34.1 if v[2] > .6 else 34.1+FRONT, v[0]), LID+.05 if v[2] > .6 else FLANK+.03          # lid of the statues' pedestals
    B = [b for b in c['boxes'] if abs(abs(b[0]+b[2])/2-12) < .01 and abs((b[1]+b[3])/2+9) < .01]; assert len(B) == 2
    for b in B: x = math.copysign(PIER[0], b[0]); b[:] = [round(x-.3, 3), PIER[1]-.3, round(x+.3, 3), PIER[1]+.3]                 # piers at the ends of the cascade
    c['boxes'] += [[round(x-.36, 3), round(z-.36, 3), round(x+.36, 3), round(z+.36, 3)] for x, z in LAMPS4]; json.dump(c, open(out+'.tmp', 'w')); os.replace(out+'.tmp', out); print('->', out)

def check(P, Q):
    """P: finished, Q: the untouched model. The light maps hang on UV1, so every old vertex must have kept it"""
    bad = []; t = 0
    for p, q in zip(P, Q):
        n = len(q.P); w = '%s/%s' % (p.node, p.mat); t += len(p.I)
        if (p.node, p.mat) != (q.node, q.mat) or len(p.P) < n: bad.append(w+' order'); continue
        if not all(np.isfinite(a).all() for a in (p.P, p.N, p.U, p.L)): bad.append(w+' not finite')
        if not np.array_equal(p.L[:n], q.L): bad.append(w+' UV1 changed')
        if len(p.L) and (p.L.min() < 0 or p.L.max() > 1): bad.append(w+' UV1 outside')
        if p.I.max() >= len(p.P): bad.append(w+' index')
        l = np.linalg.norm(p.N, axis=1)
        if np.abs(l-1).max() > .02 and np.abs(l-1).max() > np.abs(np.linalg.norm(q.N, axis=1)-1).max()+1e-3: bad.append('%s normals %d' % (w, (np.abs(l-1) > .02).sum()))
        if len(p.I) < len(q.I)-getattr(p, 'cut', 0): bad.append(w+' triangles lost')
    print('check: %d triangles,' % t, 'all good' if not bad else bad); return not bad

if __name__ == '__main__':
    out = next((a for a in sys.argv[1:] if a.endswith('.glb')), OUT); g = Glb(SRC); PR = g.prims()
    for side in (1, -1): print('pedestal %+d: %d vertices moved' % (side, pedestal(PR, side)))
    for side in (1, -1): print('dome %+d: %d vertices moved' % (side, dome(PR, side)))
    print('cascade, mouldings and balusters: %d vertices moved' % cascade_profiles(PR)); print('ends of the cascade: %d vertices moved' % cascade_ends(PR)); print('lamp pedestals: %d vertices moved' % lamp_pedestals(PR)); print('terrace balusters: %d vertices moved' % terrace_balusters(PR)); print('piers of the leisure pool: %d vertices moved' % leisure_piers(PR)); print('faces in one plane: %.1f m2 taken away' % (0 if os.environ.get('PLAIN') else one_plane(PR)))       # PLAIN=1: without that step, to compare (build/arch/holes.py)
    if not check(PR, Glb(SRC).prims()): sys.exit('nothing written')
    g.save(out); print('->', out); HERE = os.path.dirname(os.path.abspath(__file__))+'/'
    colliders(HERE+'colliders_before4.json', HERE+'colliders.json' if out == OUT else out[:-4]+'_colliders.json')
