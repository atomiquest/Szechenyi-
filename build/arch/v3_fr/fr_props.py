"""Repeated pieces of the Francsek side as instanced props. Run after every change of sec_fr.py:
  python3 v3_fr/fr_props.py [module]   -> v3_fr/fr_props.glb (one node per piece, COLOR_0 = occlusion at its first place), v3_fr/fr_instances.json (name: [[x,y,z,rotY,scale(,stretch x)],...], as place() of world.js
  wants it)
  python3 v3_fr/fr_props.py join A.glb OUT.glb   -> the pieces added to another props file of the same writer"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))
import os, sys, json, math, time; H = os.path.dirname(os.path.abspath(__file__))+'/'; A = os.path.dirname(H[:-1])+'/'; W = ROOT+'/'
sys.path[:0] = [A, W+'build/props/v3', W+'build/props']; os.environ['FR_INST'] = '1'
import numpy as np, numba as nb
nb.set_num_threads(2)

def join(a, out):
    import kit
    parts = []
    for f in (a, H+'fr_props.glb'):
        for name, d in kit.read_glb(f).items(): p = kit.Part(name); p.prims = {m: dict(P=v['P'], N=v['N'], U=v['U'], C=v['C'], I=v['I'].astype('u4')) for m, v in d.items()}; parts.append(p)
    print('joined', len(parts), 'props', kit.write_glb(out, parts)/1e6, 'MB')

def tri_arrays(ps):
    """world positions, normals, uv0 per corner, material and part index per triangle"""
    from geo import loop_normals
    nv = np.cumsum([0]+[len(p['V']) for p in ps]); V = np.concatenate([p['V'] for p in ps]); Wd = np.concatenate([p['W'] for p in ps]); F = np.concatenate([p['F'] for p in ps]); L = np.concatenate([p['L']+nv[i] for i, p in enumerate(ps)]).astype(np.int64); sz = np.concatenate([p['sz'] for p in ps]).astype(np.int64)
    fs = np.concatenate([[0], np.cumsum(sz)[:-1]]).astype(np.int64); ca = np.concatenate([np.full(len(p['sz']), math.cos(math.radians(p['ang']))) for p in ps]); uv = np.concatenate([p['uv0'] for p in ps]); n = loop_normals(V, L, fs, sz, ca); f = F[L]; nw = n[:, :1]*f[:, 0:3]+n[:, 1:2]*f[:, 3:6]+n[:, 2:]*f[:, 6:9]
    k = sz-2; a = np.repeat(fs, k); j = np.concatenate([np.arange(1, q+1) for q in k]); T = np.stack([a, a+j, a+j+1], 1); face = np.repeat(np.arange(len(sz)), k); part = np.repeat(np.arange(len(ps)), [len(p['sz']) for p in ps])
    return Wd[L[T]], nw[T], uv[T], face, part

def main(mod):
    import importlib, kit; from vol import _bvh; t0 = time.time()
    m = importlib.import_module(mod); import common; from common import O; m.build(); obj = [O['facade_francsek'], O['balustrade_terrace']]; ps = [p for o in obj for p in o.p]
    P, N, U, face, part = tri_arrays(ps); nuni = len(P); print('unique', nuni, 'triangles')
    names = sorted(m.PROTO); proto = {n: tri_arrays(m.PROTO[n].p) for n in names}; T = [P]
    for name, x, y, z, r, sc, sx, o in m.PLACE: c, k = math.cos(r), math.sin(r); R = np.array([[c, 0, -k], [0, 1, 0], [k, 0, c]]); T.append((proto[name][0]*[sc*sx, sc, sc])@R+[x, y, z])
    # neighbours that hide things: the end blocks and the ground, from the preview cache
    for sec in ('sec_ends', 'sec_cz'):
        f = A+'v3/cache_%s.npz' % sec
        if os.path.exists(f): q = np.load(f)['P']; c = q.mean(1); T.append(q[(c[:, 2] > 2.5) & (np.abs(c[:, 0]) > 24) | (c[:, 1] < .3) & (c[:, 2] > 8)].astype(float))
    S = np.ascontiguousarray(np.concatenate(T)); bv = _bvh(S.mean(1), S.min(1), S.max(1)); print('scene', len(S), 'triangles, tree %.0fs' % (time.time()-t0), flush=True)
    # prototypes with occlusion at their first place
    first = {}; [first.setdefault(q[0], q) for q in m.PLACE]; parts = []; tot = 0; Sv = S.reshape(-1, 3); Sf = np.arange(len(Sv)).reshape(-1, 3); two = np.zeros(len(Sf), bool)
    for name in names:
        p, nn, uv, fc, pt = proto[name]; _, x, y, z, r, sc, sx, o = first[name]; c, k = math.cos(r), math.sin(r); R = np.array([[c, 0, -k], [0, 1, 0], [k, 0, c]]); f = p.reshape(-1, 3); fn = nn.reshape(-1, 3); wp = (f*[sc*sx, sc, sc])@R+[x, y, z]; wn = (fn/[sx, 1, 1])@R; wn /= np.maximum(np.linalg.norm(wn, axis=1), 1e-9)[:, None]
        q = np.concatenate([np.round(f*2e4), np.round(fn*60)], 1).astype(np.int64); _, i1, inv = np.unique(q, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
        a, ins = kit._ao2(np.ascontiguousarray(wp[i1]), np.ascontiguousarray(wn[i1]), Sv, Sf, two, *bv, 48, .7); ins = ins > .42; A_ = np.clip(kit.fill(a[inv], ins[inv], f, np.arange(len(f)).reshape(-1, 3))*1.06, .08, 1.); part_ = kit.Part(name); mt = np.repeat(np.array([q['mat'] for q in m.PROTO[name].p])[pt[fc]], 3); u = uv.reshape(-1, 2)*[1, -1]
        for mm in sorted(set(mt)):
            s = mt == mm; q = np.concatenate([np.round(f[s]*1e5), np.round(fn[s]*500), np.round(u[s]*1e4), np.round(A_[s, None]*200)], 1).astype(np.int64); _, j1, jn = np.unique(q, axis=0, return_index=True, return_inverse=True); tri = jn.ravel().reshape(-1, 3); tri = tri[(tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 2] != tri[:, 0])]
            part_.prims[str(mm)] = dict(P=f[s][j1].astype('f4'), N=fn[s][j1].astype('f4'), U=u[s][j1].astype('f4'), C=np.repeat(A_[s][j1, None], 3, 1).astype('f4'), I=tri.astype('u4').ravel()); tot += len(tri)
        parts.append(part_)
    print(len(parts), 'pieces', tot, 'triangles', round(kit.write_glb(H+'fr_props.glb', parts)/1e6, 2), 'MB raw'); D = m.placements(); json.dump(D, open(H+'fr_instances.json', 'w'), separators=(',', ':')); print(sum(map(len, D.values())), 'placements', '%.0fs' % (time.time()-t0))
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'join': join(sys.argv[2], sys.argv[3])
    else: main(sys.argv[1] if len(sys.argv) > 1 else 'sec_fr')
