"""coarse versions (300-800 triangles) for the ray tracer: NAME_rt, same origin, materials and colours. Solids are simplified, leaf and twig soups are thinned and the rest enlarged so that the covered area stays."""
import sys, pickle, numpy as np; from kit import *; from cloth import simplify
SOUP = ('foliage', 'bark', 'fairy')
TARGET = dict(bench_iron=520, chair_iron=420, table_iron=360, bench_towels_a=760, bench_towels_b=700, bench_towels_c=720, bench_towels_d=700, chair_towels_a=600, chair_towels_b=520, chair_towels_c=600, chair_towels_d=620, table_towels=620, urn=640, oleander=520, conifer=560, xmas_tree=600, pot_shrub=360, tub_shrub=380, tree_bare=800, tree_bare_wide=800, towel_rack_a=780, towel_rack_b=780, towel_rack_c=780, lamp=560, shower_post=520, fountain_tiered=760, planter_tiered=780, lounger_stack=700, guard_podium=420, chess_board=60, life_buoy=160, life_buoy_post=190, pavilion=800)
def part_area(d): a = d['P'][d['I'].reshape(-1, 3)]; return .5 * np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1)
def soup(d, n, rng):
    """keep n triangles, chosen by area, scaled about their middle"""
    I = d['I'].reshape(-1, 3); a = part_area(d); n = min(n, len(I)); k = np.sort(rng.choice(len(I), n, False, p=a / a.sum())) if n < len(I) else np.arange(len(I)); f = min(2.4, math.sqrt(a.sum() / max(a[k].sum(), 1e-12))); T = I[k].ravel(); P = d['P'][T].reshape(-1, 3, 3); c = P.mean(1, keepdims=True); g = np.where(a[k] > 6 * np.median(a), 1., f)[:, None, None]; P = c + (P - c) * g; return dict(P=P.reshape(-1, 3).astype('<f4'), N=d['N'][T], U=d['U'][T], C=d['C'][T], I=np.arange(len(T)).astype('<u4'))
def solid(d, n):
    P = d['P'].astype(float); I = d['I'].reshape(-1, 3).astype(np.int64)
    if len(I) <= n: return d
    q, ix, inv = np.unique(np.round(P, 4), axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); N = np.zeros((len(q), 3)); C = np.zeros((len(q), 3)); ct = np.zeros(len(q)); np.add.at(N, inv, d['N']); np.add.at(C, inv, d['C']); np.add.at(ct, inv, 1); C /= ct[:, None]; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; F = inv[I]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]; G = simplify(q, N, F, max(n, 4))
    if len(G) == 0: return None
    k, j = np.unique(G, return_inverse=True); return dict(P=q[k].astype('<f4'), N=N[k].astype('<f4'), U=d['U'][ix][k].astype('<f4'), C=C[k], I=j.ravel().astype('<u4'))
def coarse(p):
    t = TARGET.get(p.name)
    if t is None or p.tris <= t * 1.15: return None
    rng = np.random.default_rng(1); A = {m: part_area(d).sum() for m, d in p.prims.items()}; w = {m: math.sqrt(A[m]) * math.sqrt(len(d['I'])) for m, d in p.prims.items()}; s = sum(w.values()); o = Part(p.name + '_rt')
    for m, d in p.prims.items():
        n = max(12, int(t * w[m] / s)); r = soup(d, n, rng) if m in SOUP and not (m == 'bark' and False) else solid(d, n)
        if r is not None and len(r['I']): o.prims[m] = r
    o.tris = sum(len(d['I']) // 3 for d in o.prims.values()); o.lo = np.min([d['P'].min(0) for d in o.prims.values()], 0); o.hi = np.max([d['P'].max(0) for d in o.prims.values()], 0); return o
