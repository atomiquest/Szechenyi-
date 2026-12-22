import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import json, numpy as np, sys
# spot clearance (cone to 1 m) and UV1 overlap test on the saved blend
import bpy, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
bpy.ops.wm.open_mainfile(filepath=ROOT+'/build/arch/arch.blend')
L = json.load(open(ROOT+'/build/layout.json')); obs = [o for o in bpy.data.objects if o.type == 'MESH']
bv = [(o.name, BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())) for o in obs]
B = lambda p: Vector((p[0], -p[2], p[1]))
for s in L['spots']:
    p = B(s['pos']); d = (B(s['tgt'])-p).normalized(); a = d.orthogonal().normalized(); b = d.cross(a); hits = {}
    for r in np.linspace(0, .98, 7):
        for t in np.linspace(0, 2*math.pi, 24, endpoint=False):
            ang = math.radians(s['half'])*r; v = d*math.cos(ang)+(a*math.cos(t)+b*math.sin(t))*math.sin(ang)
            for n, q in bv:
                h = q.ray_cast(p, v, 1.5)
                if h[0]: hits.setdefault(n, []).append((round(h[3], 2), round(float(r), 2), h[0][2]))
    c = [(n, q.ray_cast(p, d, 60)[3]) for n, q in bv]; print(s['id'], 'within 1.5 m:', {n: (len(x), min(x)) for n, x in hits.items()}, 'axis hits', [(n, round(x, 1)) for n, x in c if x])
for grp in (['ground'], [o.name for o in obs if o.name != 'ground']):
    N = 4096; cov = np.zeros((N, N), np.uint8); over = 0; ar = 0
    import numba as nb
    @nb.njit
    def ras(T, cov):
        N = cov.shape[0]; ov = 0; tot = 0
        for t in range(len(T)):
            a, b, c = T[t, 0]*N, T[t, 1]*N, T[t, 2]*N; A = (b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
            if abs(A) < 1e-9: continue
            for y in range(int(min(a[1], b[1], c[1])), int(max(a[1], b[1], c[1]))+1):
                for x in range(int(min(a[0], b[0], c[0])), int(max(a[0], b[0], c[0]))+1):
                    X = x+.5; Y = y+.5
                    w0 = ((b[0]-X)*(c[1]-Y)-(c[0]-X)*(b[1]-Y))/A; w1 = ((c[0]-X)*(a[1]-Y)-(a[0]-X)*(c[1]-Y))/A; w2 = 1-w0-w1
                    if w0 > 1e-4 and w1 > 1e-4 and w2 > 1e-4 and 0 <= x < N and 0 <= y < N:
                        tot += 1
                        if cov[y, x]: ov += 1
                        cov[y, x] = 1
        return ov, tot
    for n in grp:
        m = bpy.data.objects[n].data; m.calc_loop_triangles(); lt = np.zeros(len(m.loop_triangles)*3, np.int32); m.loop_triangles.foreach_get('loops', lt)
        u = np.zeros(len(m.loops)*2, np.float32); m.uv_layers['Lightmap'].data.foreach_get('uv', u); u = u.reshape(-1, 2).astype(float)
        assert u.min() >= 0 and u.max() <= 1, (n, u.min(), u.max()); o_, t_ = ras(u[lt].reshape(-1, 3, 2), cov); over += o_; ar += t_
    print(grp[0], 'uv1 covered %.3f overlap %.5f' % (cov.mean(), over/max(ar, 1)))
