"""Census of reversed faces: which parts show their back to somebody on the deck, in the pools or on the terraces.
   python3 backs.py sec_cz[,sec_ends,sec_fr] [n]      rasters cube faces from many viewpoints, water plane included, prints the worst parts"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, importlib, math, time, numpy as np, numba as nb
sys.path.insert(0, ROOT+'/build/arch'); import common; from view import clipnear
@nb.njit(cache=True, fastmath=True)
def rid(P, M, S, Z, I):
    c = S/2
    for t in range(len(P)):
        z0, z1, z2 = P[t, 0, 2], P[t, 1, 2], P[t, 2, 2]; x0 = c+c*P[t, 0, 0]/z0; y0 = c-c*P[t, 0, 1]/z0; x1 = c+c*P[t, 1, 0]/z1; y1 = c-c*P[t, 1, 1]/z1; x2 = c+c*P[t, 2, 0]/z2; y2 = c-c*P[t, 2, 1]/z2
        xa = max(int(min(x0, x1, x2)), 0); xb = min(int(max(x0, x1, x2))+1, S-1); ya = max(int(min(y0, y1, y2)), 0); yb = min(int(max(y0, y1, y2))+1, S-1)
        if xa > xb or ya > yb: continue
        A = (x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(A) < 1e-9: continue
        for y in range(ya, yb+1):
            for x in range(xa, xb+1):
                X = x+.5; Y = y+.5; w0 = ((x1-X)*(y2-Y)-(x2-X)*(y1-Y))/A; w1 = ((x2-X)*(y0-Y)-(x0-X)*(y2-Y))/A; w2 = 1-w0-w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6: continue
                iz = w0/z0+w1/z1+w2/z2
                if iz > Z[y, x]: Z[y, x] = iz; I[y, x] = -(M[t]+2) if A > 0 else M[t]
def main():
    secs = sys.argv[1].split(','); top = int(sys.argv[2]) if len(sys.argv) > 2 else 40; t0 = time.time()
    for s in secs: importlib.import_module(s).build()
    P, I, info = [], [], []
    for on, o in common.O.items():
        for p in o.p:
            k = p['sz']-2; fs = np.concatenate([[0], np.cumsum(p['sz'])[:-1]]); a = np.repeat(fs, k); j = np.concatenate([np.arange(1, q+1) for q in k]); T = np.stack([a, a+j, a+j+1], 1)
            P.append(p['W'][p['L'][T]].astype(np.float32)); I.append(np.full(len(T), len(info))); info.append((on, p.get('tag', ''), p['mat'], p['W'].min(0), p['W'].max(0)))
    y = -.15; B = 90.; P.append(np.array([[[-B, y, B], [B, y, B], [B, y, -B]], [[-B, y, B], [B, y, -B], [-B, y, -B]]], np.float32)); I.append(np.full(2, len(info))); info.append(('water', '', 'water', np.zeros(3), np.zeros(3)))
    P = np.concatenate(P); I = np.concatenate(I).astype(np.int32); cnt = {}; S = 900
    eyes = [(x, 1.65, z) for x, z in ((27, 5), (27, -6), (38, -21), (50, -20.5), (62, -23), (66, 0), (45, 21), (16, -11), (3, 12.5), (16, -23), (34.8, -20), (31.2, 1.9), (60, 14))]+[(x, .15, z) for x, z in ((40, 5), (40, -8), (36, 2.2), (10, 0), (-4, -5), (47, -2), (20, 5))]+[(50, 3.7, -24), (46, 3.7, -24.5), (13, 5.6, 22), (45, 1.6, -10)]
    eyes += [(-x+.8, h, z) for x, h, z in eyes[::3]]
    for e in eyes:
        C = P-np.array(e, np.float32)
        for R in (np.array([[1, 0, 0], [0, 1, 0], [0, 0, -1]]), np.array([[-1, 0, 0], [0, 1, 0], [0, 0, 1]]), np.array([[0, 0, 1], [0, 1, 0], [1, 0, 0]]), np.array([[0, 0, -1], [0, 1, 0], [-1, 0, 0]])):
            q = C@R.T.astype(np.float32); zm = np.maximum(q[:, :, 2].max(1), .1)*1.02; m = (q[:, :, 2].max(1) > .06) & (q[:, :, 0].min(1) < zm) & (q[:, :, 0].max(1) > -zm); A, _, M = clipnear(q[m], np.zeros_like(q[m]), I[m], .06)
            Z = np.zeros((S, S), np.float32); D = np.full((S, S), -1, np.int32); rid(A, M, S, Z, D); b = D[D < -1]; u, n = np.unique(-(b+2), return_counts=True)
            for i, k in zip(u, n): c = cnt.setdefault(int(i), [0, 0, None]); c[0] += int(k); (c.__setitem__(1, int(k)), c.__setitem__(2, e)) if k > c[1] else None
    print('%d views, %.0f s, %d parts show their back, %d pixels' % (len(eyes)*4, time.time()-t0, len(cnt), sum(c[0] for c in cnt.values())))
    for i, c in sorted(cnt.items(), key=lambda q: -q[1][0])[:top]: on, tg, m, a, b = info[i]; print('%6d  max %5d from %-18s %-16s %-14s %-14s x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f' % (c[0], c[1], tuple(round(v, 1) for v in c[2]), on, tg, m, a[0], b[0], a[1], b[1], a[2], b[2]))
if __name__ == '__main__': main()
