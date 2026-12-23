"""Checks on the assembled model, straight from the GLB (no Blender, about 20 s):
   python3 verify.py [file.glb] [--colliders FILE]
   1. spots: anything within 1.5 m inside the beam of a light, and what the axis meets first
   2. UV1: range, overlap per atlas (ground / everything else)
   3. colliders: walkable deck area that can be reached from the start position, spots standing in the way"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import json, struct, sys, math, numpy as np, numba as nb, time
W = ROOT+'/'; A = [x for x in sys.argv[1:] if not x.startswith('--')]
GLB = A[0] if A and A[0].endswith('.glb') else W+'build/bake/arch_raw.glb'
COLF = sys.argv[sys.argv.index('--colliders')+1] if '--colliders' in sys.argv else W+'build/arch/colliders.json'
L = json.load(open(W+'build/layout_v4.json'))
def load(fn):
    b = open(fn, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20+n]); o = 20+n+8; out = []
    T = {5120: 'i1', 5121: 'u1', 5122: 'i2', 5123: 'u2', 5125: 'u4', 5126: 'f4'}; C = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; c = C[a['type']]
        return np.frombuffer(b, T[a['componentType']], a['count']*c, o+v.get('byteOffset', 0)+a.get('byteOffset', 0)).reshape(-1, c)
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        assert not any(k in nd for k in ('matrix', 'rotation', 'scale', 'translation')), nd['name']
        for p in j['meshes'][nd['mesh']]['primitives']:
            ix = acc(p['indices'])[:, 0].reshape(-1, 3); q = p['attributes']
            out.append((nd['name'], j['materials'][p['material']]['name'], acc(q['POSITION'])[ix], acc(q['TEXCOORD_1'])[ix]))
    return out
@nb.njit(fastmath=True, parallel=True)
def cast(P, D, V, tmax):
    n = len(D); best = np.full(n, tmax); who = np.full(n, -1, np.int64); side = np.zeros(n)
    for i in nb.prange(n):
        ox, oy, oz = P[i]; dx, dy, dz = D[i]; b = tmax; w = -1; sd = 0.
        for t in range(len(V)):
            ax = V[t, 0, 0]; ay = V[t, 0, 1]; az = V[t, 0, 2]; e1x = V[t, 1, 0]-ax; e1y = V[t, 1, 1]-ay; e1z = V[t, 1, 2]-az; e2x = V[t, 2, 0]-ax; e2y = V[t, 2, 1]-ay; e2z = V[t, 2, 2]-az
            px = dy*e2z-dz*e2y; py = dz*e2x-dx*e2z; pz = dx*e2y-dy*e2x; det = e1x*px+e1y*py+e1z*pz
            if abs(det) < 1e-12: continue
            tx = ox-ax; ty = oy-ay; tz = oz-az; u = (tx*px+ty*py+tz*pz)/det
            if u < 0 or u > 1: continue
            qx = ty*e1z-tz*e1y; qy = tz*e1x-tx*e1z; qz = tx*e1y-ty*e1x; v = (dx*qx+dy*qy+dz*qz)/det
            if v < 0 or u+v > 1: continue
            r = (e2x*qx+e2y*qy+e2z*qz)/det
            if r > 1e-4 and r < b: b = r; w = t; sd = 1. if det > 0 else -1.
        best[i] = b; who[i] = w; side[i] = sd
    return best, who, side
@nb.njit
def raster(T, cov):
    N = cov.shape[0]; ov = 0; tot = 0
    for t in range(len(T)):
        a, b, c = T[t, 0]*N, T[t, 1]*N, T[t, 2]*N; S = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(S) < 1e-9: continue
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(N-1, int(max(a[1], b[1], c[1])))+1):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(N-1, int(max(a[0], b[0], c[0])))+1):
                X = x+.5; Y = y+.5
                w0 = ((b[0]-X)*(c[1]-Y)-(c[0]-X)*(b[1]-Y))/S; w1 = ((c[0]-X)*(a[1]-Y)-(a[0]-X)*(c[1]-Y))/S
                if w0 > 1e-3 and w1 > 1e-3 and 1-w0-w1 > 1e-3:
                    tot += 1; ov += cov[y, x]; cov[y, x] = 1
    return ov, tot
if __name__ == '__main__':
    t0 = time.time(); G = load(GLB); V = np.concatenate([g[2] for g in G]).astype(np.float64); lab = np.concatenate([np.full(len(g[2]), i) for i, g in enumerate(G)]); print(GLB, len(V), 'triangles')
    bad = 0
    for s in L['spots']:
        p = np.array(s['pos'], float); d = np.array(s['tgt'], float)-p; d /= np.linalg.norm(d); a = np.cross(d, [0, 1, 0]); a /= np.linalg.norm(a); b = np.cross(d, a); R = [d]; rr = [0]
        for r in np.linspace(.14, .98, 7):
            for t in np.linspace(0, 2*math.pi, 24, endpoint=False):
                g = math.radians(s['half'])*r; R.append(d*math.cos(g)+(a*math.cos(t)+b*math.sin(t))*math.sin(g)); rr.append(r)
        R = np.array(R); rr = np.array(rr); D, w, sd = cast(np.repeat(p[None], len(R), 0), R, V, 200.); near = (D < 1.5) & (w >= 0); hit = {}
        for i in np.nonzero(near)[0]:
            k = G[lab[w[i]]]
            if k[0] != 'ground': hit.setdefault(k[0]+'/'+k[1], []).append((round(D[i], 2), round(rr[i], 2)))
        k = G[lab[w[0]]] if w[0] >= 0 else ('sky', ''); bad += bool(hit)
        print('spot %-7s %s  within 1.5 m: %s | axis meets %s/%s at %.1f m, target is %.1f m away' % (s['id'], s['pos'], {k_: (len(x), min(x)) for k_, x in hit.items()} or 'free', k[0], k[1], D[0], np.linalg.norm(np.array(s['tgt'])-p)))
    for nm, f in (('ground', lambda n: n == 'ground'), ('building', lambda n: n != 'ground')):
        cov = np.zeros((4096, 4096), np.uint8); o = t = 0
        for g in G:
            if f(g[0]): u = g[3].astype(np.float64); assert u.min() >= -1e-4 and u.max() <= 1.0001, (g[:2], u.min(), u.max()); q = raster(u, cov); o += q[0]; t += q[1]
        print('UV1 %-8s covered %.3f, overlap %.5f of the texels' % (nm, cov.mean(), o/max(t, 1)))
    C = json.load(open(COLF)); from shapely.geometry import Polygon, box, Point, LineString; from shapely.ops import unary_union
    ro = .28; w = Polygon(L['walk']).buffer(0)
    for f in C.get('floors', []):
        try: w = w.union(Polygon(f[1]).buffer(.02))
        except Exception as e: print('floor?', e, str(f)[:80])
    pool = unary_union([Polygon([(x, z) for x, z, *_ in P['pts']]).buffer(0) for P in L['pools'].values() if P.get('type') == 'poly']) if isinstance(L['pools'], dict) else unary_union([Polygon([(x, z) for x, z, *_ in P['pts']]).buffer(0) for P in L['pools']])
    ob = [box(min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3])).buffer(ro) for b in C['boxes']]+[Point(c[0], c[1]).buffer(c[2]+ro) for c in C['circles']]+[LineString([s[:2], s[2:4]]).buffer(s[4]+ro) for s in C.get('segments', [])]
    free = w.difference(unary_union(ob)).difference(pool.buffer(.1)); P = sorted(getattr(free, 'geoms', [free]), key=lambda q: -q.area)
    print('walk: deck %.0f m2, free %.0f m2, pieces %s' % (w.area, free.area, [(round(q.area, 1), [round(v, 1) for v in q.representative_point().coords[0]]) for q in P[:10]]))
    print('%d spots blocked, %.0f s' % (bad, time.time()-t0))
