"""Simplification through simp.mjs, clipping along a contour, and a small GLB writer."""
import numpy as np, json, os, struct, subprocess, tempfile


def simplify(jobs):
    """jobs: dicts with P (n,3), F (m,3), target (triangles), optional A (n,k), w (k), lock (n), flags. Returns list of index arrays"""
    d = tempfile.mkdtemp(prefix='simp'); J = []
    for i, j in enumerate(jobs):
        p = f'{d}/{i}'; np.asarray(j['P'], '<f4').tofile(p + '.p'); np.asarray(j['F'], '<u4').tofile(p + '.i'); o = dict(pos=p + '.p', idx=p + '.i', out=p + '.o', target=int(j['target']), error=j.get('error', 1), flags=j.get('flags', []))
        if j.get('A') is not None: np.asarray(j['A'], '<f4').tofile(p + '.a'); o.update(attr=p + '.a', na=j['A'].shape[1], w=[float(x) for x in j['w']])
        if j.get('lock') is not None: np.asarray(j['lock'], 'u1').tofile(p + '.l'); o['lock'] = p + '.l'
        J.append(o)
    json.dump(J, open(d + '/job.json', 'w')); r = subprocess.run(['node', os.path.dirname(os.path.abspath(__file__)) + '/simp.mjs', d + '/job.json'], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-1500:])
    out = [np.fromfile(o['out'], '<u4').reshape(-1, 3).astype(np.int64) for o in J]; subprocess.run(['rm', '-rf', d]); return out


def compact(F, *arrays):
    u, i = np.unique(F, return_inverse=True); return (i.reshape(-1, 3),) + tuple(None if a is None else a[u] for a in arrays)


def clip(F, s, arrays):
    """keep the part of the triangles where s > 0 (linear along edges). arrays: per-vertex data, interpolated. Returns F, arrays, border edges"""
    s = np.where(np.abs(s) < 1e-5, 1e-5, s); k = s[F] > 0; n = k.sum(1); full = F[n == 3]; nv = len(s); E = {}; I, J, T = [], [], []; new = []; edge = []
    def cut(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in E: E[key] = nv + len(I); I.append(a); J.append(b); T.append(s[a] / (s[a] - s[b]))
        return E[key]
    for t, q in zip(F[(n == 1) | (n == 2)].tolist(), k[(n == 1) | (n == 2)].tolist()):
        if sum(q) == 1: o = q.index(True); a, b, c = t[o], t[(o + 1) % 3], t[(o + 2) % 3]; p, r = cut(a, b), cut(a, c); new.append((a, p, r)); edge.append((p, r))
        else: o = q.index(False); a, b, c = t[o], t[(o + 1) % 3], t[(o + 2) % 3]; p, r = cut(b, a), cut(c, a); new += [(p, b, c), (p, c, r)]; edge.append((r, p))
    if not new: return full, arrays, np.zeros((0, 2), int)
    I, J, T = np.array(I), np.array(J), np.array(T); mix = lambda a: np.concatenate([a, a[I] * (1 - T).reshape((-1,) + (1,) * (a.ndim - 1)) + a[J] * T.reshape((-1,) + (1,) * (a.ndim - 1))]); return np.concatenate([full, np.array(new)]), [mix(a) for a in arrays], np.array(edge)


def write_glb(path, nodes, materials):
    """nodes: {name: [dict(P, N, UV, F, C (0..1, linear), UV2, mat)]}"""
    bin_ = bytearray(); V, A, M, N = [], [], [], []
    def view(a, target):
        while len(bin_) % 4: bin_.append(0)
        o = len(bin_); b = a.tobytes(); bin_.extend(b); V.append(dict(buffer=0, byteOffset=o, byteLength=len(b), target=target)); return len(V) - 1
    def acc(a, typ, comp, norm=False, mm=False, target=34962):
        d = dict(bufferView=view(a, target), componentType=comp, count=len(a) if typ != 'SCALAR' else a.size, type=typ)
        if norm: d['normalized'] = True
        if mm: d.update(min=a.min(0).tolist(), max=a.max(0).tolist())
        A.append(d); return len(A) - 1
    names = list(materials)
    for n, parts in nodes.items():
        pr = []
        for p in parts:
            at = dict(POSITION=acc(np.asarray(p['P'], '<f4'), 'VEC3', 5126, mm=True), NORMAL=acc(np.asarray(p['N'], '<f4'), 'VEC3', 5126), TEXCOORD_0=acc(np.asarray(p['UV'], '<f4'), 'VEC2', 5126))
            if p.get('UV2') is not None: at['TEXCOORD_1'] = acc(np.asarray(p['UV2'], '<f4'), 'VEC2', 5126)
            if p.get('J') is not None: at['JOINTS_0'] = acc(np.asarray(p['J'], 'u1'), 'VEC4', 5121); at['WEIGHTS_0'] = acc(np.asarray(p['WT'], '<f4'), 'VEC4', 5126)      # bones of the walking guests (motion_pack.py)
            if p.get('C') is not None: c = p['C']; c = np.concatenate([c, np.ones((len(c), 1))], 1) if c.shape[1] == 3 else c; at['COLOR_0'] = acc((np.clip(c, 0, 1) * 255 + .5).astype('u1'), 'VEC4', 5121, norm=True)
            F = np.asarray(p['F']); ix = acc(F.astype('<u2' if len(p['P']) < 65535 else '<u4').ravel(), 'SCALAR', 5123 if len(p['P']) < 65535 else 5125, target=34963); pr.append(dict(attributes=at, indices=ix, material=names.index(p['mat'])))
        M.append(dict(name=n, primitives=pr)); N.append(dict(name=n, mesh=len(M) - 1))
    while len(bin_) % 4: bin_.append(0)
    js = dict(asset=dict(version='2.0', generator='build/people'), scene=0, scenes=[dict(nodes=list(range(len(N))))], nodes=N, meshes=M, accessors=A, bufferViews=V, buffers=[dict(byteLength=len(bin_))], materials=[dict(name=k, **v) for k, v in materials.items()])
    j = json.dumps(js, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4); open(path, 'wb').write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(bin_)) + struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_))
