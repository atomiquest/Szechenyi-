"""Finds holes in the assembled model (all sections): rays from many places on the deck, in the pools and on the terraces that reach the sky although
they run below the height of the building at some point, and rays that find no ground. Clustered by the place where they slip through.
   python3 holes.py [file.glb] [lines]"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, math, time, numpy as np, numba as nb
sys.path.insert(0, ROOT+'/build/arch'); from verify import load, L, W
from embreex import rtcore_scene as rtcs; from embreex.mesh_construction import TriangleMesh
from scipy import ndimage as ndi
EYES = [(x, 1.68, z) for x, z in ((27, 5), (27, -6), (24, 13), (15, -12), (3, 13), (16, -24), (34.8, -20), (31.2, 1.9), (51.8, 5.), (52, -8), (58, 14), (64, -14), (66, 8.5), (45, 22.5), (38, 20), (62, -23), (50, -20.5), (28, 25), (57, 0), (40, -23.5), (-20, 14), (-10, -12), (66.5, 2.5), (66.5, -3), (30, 21), (54, 19), (61, -1))]
EYES += [(40, .2, 5), (40, .2, -8), (10, .2, 0), (-6, .2, -5), (47, .2, 2), (20, .2, 7), (50, 3.73, -24), (45, 3.73, -24.3), (10, 2.18, 18), (22, 2.18, 25)]
EYES += [(1-x, y, z) for x, y, z in EYES[::2] if abs(x) > 26]
KEEP = []; HX, HZ, HS = 84., 48., .1
def water():
    from geo import tri; T = []; P = L['pools'].values() if isinstance(L['pools'], dict) else L['pools']
    for p in P: q, t = tri(np.array([v[:2] for v in p['pts']], float)); T.append(np.stack([q[:, 0], np.full(len(q), -.15), q[:, 1]], 1)[t])
    return np.concatenate(T)
def scene(T): s = rtcs.EmbreeScene(); KEEP.append(TriangleMesh(s, T.astype(np.float32))); return s
@nb.njit(cache=True)
def heights(T, H):
    for t in range(len(T)):
        x0, y0, z0 = T[t, 0]; x1, y1, z1 = T[t, 1]; x2, y2, z2 = T[t, 2]; a0 = (x0+HX)/HS; b0 = (z0+HZ)/HS; a1 = (x1+HX)/HS; b1 = (z1+HZ)/HS; a2 = (x2+HX)/HS; b2 = (z2+HZ)/HS; A = (a1-a0)*(b2-b0)-(a2-a0)*(b1-b0)
        for i in range(max(int(min(a0, a1, a2)), 0), min(int(max(a0, a1, a2)), H.shape[0]-1)+1):
            for j in range(max(int(min(b0, b1, b2)), 0), min(int(max(b0, b1, b2)), H.shape[1]-1)+1):
                if abs(A) < 1e-9: y = max(y0, y1, y2)
                else:
                    X = i+.5; Y = j+.5; w0 = ((a1-X)*(b2-Y)-(a2-X)*(b1-Y))/A; w1 = ((a2-X)*(b0-Y)-(a0-X)*(b2-Y))/A; w2 = 1-w0-w1
                    if w0 < -.02 or w1 < -.02 or w2 < -.02: continue
                    y = w0*y0+w1*y1+w2*y2
                if y > H[i, j]: H[i, j] = y
@nb.njit(cache=True, parallel=True, fastmath=True)
def march(e, D, H, out):
    for k in nb.prange(len(D)):
        dx, dy, dz = D[k]; h = math.hypot(dx, dz); out[k, 3] = 0.
        if h < 1e-3: continue
        s = .1/h; n = 0
        for q in range(8, 1400):
            t = q*s; x = e[0]+dx*t; y = e[1]+dy*t; z = e[2]+dz*t
            if y > 34 or abs(x) > HX-.2 or abs(z) > HZ-.2: break
            if y < H[int((x+HX)/HS), int((z+HZ)/HS)]-.25:
                n += 1
                if n == 2: out[k, 0] = x; out[k, 1] = y; out[k, 2] = z; out[k, 3] = 1.
            if n >= 4: out[k, 3] = 2.; break
def main():
    A = [a for a in sys.argv[1:] if not a.startswith('--')]; GLB = A[0] if A and A[0].endswith('.glb') else W+'build/arch/v3/arch_raw.glb'; TOP = int(A[-1]) if A and A[-1].isdigit() else 40
    t0 = time.time(); G = load(GLB); w = water(); T = np.concatenate([g[2] for g in G]+[w]); s = scene(T); H = np.full((int(2*HX/HS), int(2*HZ/HS)), -9., np.float32); heights(T.astype(np.float64), H); H = ndi.grey_closing(H, (7, 7))
    da = .2; az = np.radians(np.arange(0, 360, da)); el = np.radians(np.arange(52, -72, -da)); D = np.stack([np.cos(el)[:, None]*np.sin(az)[None], np.repeat(np.sin(el)[:, None], len(az), 1), -np.cos(el)[:, None]*np.cos(az)[None]], 2).astype(np.float32).reshape(-1, 3); sa = np.repeat(np.cos(el), len(az))*da*da; Q = []
    for i, e in enumerate(EYES):
        hit = s.run(np.repeat(np.array(e, np.float32)[None], len(D), 0), D); k = np.nonzero(hit < 0)[0]; d = D[k].astype(np.float64); o = np.zeros((len(k), 4)); march(np.array(e, float), d, H, o); m = o[:, 3] > 1
        g = d[:, 1] < -.005; t = -e[1]/np.minimum(d[:, 1], -1e-6); p = np.array(e)+d*t[:, None]; g &= (np.abs(p[:, 0]) < 72) & (np.abs(p[:, 2]) < 32) & ~m
        for sel, P, kind in ((m, o[:, :3], 0), (g, p, 1)):
            if sel.any(): Q.append(np.column_stack([P[sel], sa[k][sel], np.full(sel.sum(), i), np.full(sel.sum(), kind)]))
    Q = np.concatenate(Q); print('%d places, %.1f square degrees of sky through the building, %.1f of missing ground, %.0f s' % (len(EYES), Q[Q[:, 5] == 0, 3].sum(), Q[Q[:, 5] == 1, 3].sum(), time.time()-t0))
    for kind, nm in ((1, 'NO GROUND'), (0, 'HOLE')):
        q = Q[Q[:, 5] == kind]
        if not len(q): continue
        g = np.zeros((int(2*HX/.5)+1, int(2*HZ/.5)+1)); a = ((q[:, 0]+HX)/.5).astype(int); b = ((q[:, 2]+HZ)/.5).astype(int); np.add.at(g, (a, b), q[:, 3]); lb, n = ndi.label(g > 0, np.ones((3, 3))); c = lb[a, b]; tot = ndi.sum(q[:, 3], c, np.arange(1, n+1))
        for i in np.argsort(-tot)[:TOP]:
            r = q[c == i+1]; u, cnt = np.unique(r[:, 4], return_counts=True); e = EYES[int(u[np.argmax(cnt)])]; top = H[((r[:, 0]+HX)/HS).astype(int), ((r[:, 2]+HZ)/HS).astype(int)]-r[:, 1]
            print('%-9s %7.2f sq.deg from %2d places, x %7.2f..%7.2f  y %5.2f..%5.2f  z %7.2f..%7.2f  below top %.1f..%.1f  best seen from (%.1f %.1f %.1f)' % (nm, tot[i], len(u), r[:, 0].min(), r[:, 0].max(), r[:, 1].min(), r[:, 1].max(), r[:, 2].min(), r[:, 2].max(), top.min(), top.max(), *e))
            if tot[i] < .02: break
if __name__ == '__main__': main()
