"""The small, checked change of round 5 on top of the model that is installed (build/bake/arch_raw.glb as of 11:06, md5 e49436cf, in release10/11):
the rims of the hidden step slabs no longer stand 2 cm before the terrace wall (after.terrace_rims), and the gutter grates lie 8 mm over their granite
(after.grates). Nothing else changes: every old corner keeps its place, normal and both texture coordinates.

  python3 build/arch/rims.py IN.glb OUT.glb        (12 s)"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import after as A
if __name__ == '__main__':
    g = A.Glb(sys.argv[1]); P = g.prims(); Q = A.Glb(sys.argv[1]).prims(); print('grates: %d corners raised' % A.grates(P)); A.terrace_rims(P); bad = []
    for p, q in zip(P, Q):
        n = len(q.P); iron = p.node == 'ground' and p.mat == 'iron_black'
        if not (np.array_equal(p.L[:n], q.L) and np.array_equal(p.U[:n], q.U) and np.array_equal(p.N[:n], q.N) and (iron or np.array_equal(p.P[:n], q.P))): bad.append(p.node+'|'+p.mat+' old corners changed')
        if not all(np.isfinite(a).all() for a in (p.P, p.N, p.U, p.L)) or p.I.max() >= len(p.P) or (len(p.L) and (p.L.min() < 0 or p.L.max() > 1)): bad.append(p.node+'|'+p.mat+' broken')
    print('check: %d triangles (%d before),' % (sum(len(p.I) for p in P), sum(len(q.I) for q in Q)), 'all good' if not bad else bad)
    if bad: sys.exit('nothing written')
    g.save(sys.argv[2]); print('->', sys.argv[2])
