"""Did a cut (oneplane.py) open a hole? Looks from where the visitor's eye can be, before and after.

  python3 build/arch/holes.py BEFORE.glb AFTER.glb [--spray 3000] [--top 25]
  (BEFORE: PLAIN=1 python3 build/arch/after.py /tmp/x/before.glb   AFTER: python3 build/arch/after.py /tmp/x/after.glb)

Rays go from the eyes (the same places as in coplanar.py: deck 1.68 m, pools 0.25 m, the terraces one can walk on) to places on every face that is in BEFORE and not
in AFTER, and a spray of rays in all directions from every ninth eye. A ray counts when the surface it meets in AFTER lies further away, or nearer, than in BEFORE
by more than 10 mm along the surface's normal (ornaments come forward by up to 8 mm, the gutter grates go up by 5 mm). The list gives the places, what was seen
before and what is seen now."""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)) + '/'; W = os.path.abspath(HERE + '../..') + '/'; sys.path.insert(0, HERE)
import coplanar as C, after as A

def load(f):
    T = []; lab = []; names = []
    for p in A.Glb(f).prims(): names.append('%s|%s' % (p.node, p.mat)); T.append(p.P[p.I]); lab.append(np.full(len(p.I), len(names)-1, np.int32))
    return np.concatenate(T), np.concatenate(lab), names

first = C.first_hits

if __name__ == '__main__':
    a_ = sys.argv[1:]; opt = lambda k, d=None: a_[a_.index(k)+1] if k in a_ else d; t0 = time.time(); rng = np.random.default_rng(5)
    T0, lab0, names = load(a_[0]); T1, lab1, _ = load(a_[1]); L = json.load(open(W + 'build/layout_v4.json')); col = json.load(open(HERE + 'colliders.json')); E = C.eyes(L, col).astype(np.float32)
    key = lambda T: {t.tobytes() for t in np.ascontiguousarray(T, np.float32)}; k1 = key(T1); ch = np.array([t.tobytes() not in k1 for t in np.ascontiguousarray(T0, np.float32)]); F = T0[ch].astype('f8')
    n = np.cross(F[:, 1]-F[:, 0], F[:, 2]-F[:, 0]); ar = np.linalg.norm(n, axis=1)/2; n /= np.maximum(2*ar, 1e-30)[:, None]; m = np.clip(np.ceil(ar/.02), 1, 60).astype(int); f = np.repeat(np.arange(len(F)), m)
    u = rng.random((len(f), 2)); k = u.sum(1) > 1; u[k] = 1-u[k]; w = np.stack([1-u.sum(1), u[:, 0], u[:, 1]], 1); w[np.cumsum(m)-m] = 1/3; P = (F[f]*w[:, :, None]).sum(1); Nn = n[f]
    print('%d faces of %d are not in %s any more (%.0f m2); %d places on them, %d eyes' % (ch.sum(), len(T0), os.path.basename(a_[1]), ar.sum(), len(P), len(E)), flush=True)
    o, d, l, _ = C.rays_to(P, Nn, E, rng); O = [o]; D = [d]; far = [l+3.]          # eyes for every place: the four nearest in front of it, and eight more
    O.append(np.repeat(E[::9], int(opt('--spray', 3000)), 0)); v = rng.normal(size=(len(O[-1]), 3)); v[:, 1] *= .6; D.append(v/np.linalg.norm(v, axis=1, keepdims=True)); far.append(np.full(len(O[-1]), 150.)); aimed = sum(len(x) for x in O[:-1])
    O, D, far = np.concatenate(O).astype(np.float32), np.concatenate(D).astype(np.float32), np.concatenate(far).astype(np.float32)
    ta, pa = first(T0, O, D, far); tb, pb = first(T1, O, D, far)
    n0 = np.cross(T0[:, 1]-T0[:, 0], T0[:, 2]-T0[:, 0]).astype('f8'); n0 /= np.maximum(np.linalg.norm(n0, axis=1, keepdims=True), 1e-30); cs = np.abs((n0[np.maximum(pa, 0)]*D).sum(1)); tol = .010/np.maximum(cs, .02)+.002
    hit = pa >= 0; deeper = hit & (tb > ta+tol); nearer = hit & (tb < ta-tol); other = hit & (pb >= 0) & ~deeper & ~nearer & (lab0[np.maximum(pa, 0)] != lab1[np.maximum(pb, 0)])
    print('%d rays (%d aimed at those places, %d sprayed), %d met something before (%.0f s)' % (len(O), aimed, len(O)-aimed, hit.sum(), time.time()-t0))
    for word, sel in (('sees FURTHER than before (a hole, or a face that went although it was in front)', deeper), ('sees something NEARER than before', nearer)):
        print('%s: %d rays (%d of the aimed, %d of the sprayed)' % (word, sel.sum(), sel[:aimed].sum(), sel[aimed:].sum())); G = {}
        for q in np.nonzero(sel)[0]:
            x = O[q]+D[q]*ta[q]; g = G.setdefault((names[lab0[pa[q]]], names[lab1[pb[q]]] if pb[q] >= 0 else 'nothing', tuple(np.round(x/1.).astype(int))), [0, x, 0., 1e9]); g[0] += 1; d = float(min(tb[q], 200.)-ta[q]); g[2] = max(g[2], abs(d)); g[3] = min(g[3], float(ta[q]))
        for (b, a, _), (c, x, d, e) in sorted(G.items(), key=lambda kv: -kv[1][0])[:int(opt('--top', 25))]: print('   %5d rays at (%.2f, %.2f, %.2f), eye from %.1f m: %-36s -> %-36s up to %.3f m %s' % (c, *x, e, b, a, d, 'further' if sel is deeper else 'nearer'))
    G = {}
    for q in np.nonzero(other)[0]: k = (names[lab0[pa[q]]], names[lab1[pb[q]]]); G[k] = G.get(k, 0)+1
    print('the same depth, another part: %d rays (of two faces in one plane, one is left). Most often: %s' % (other.sum(), '; '.join('%s -> %s %d' % (*k, v) for k, v in sorted(G.items(), key=lambda kv: -kv[1])[:10])))
