"""python3 pack.py [-f] [names]  Builds the figures (cached per person; -f: anew, all or the named ones), lays their slots out in one atlas and writes
build/people/cache/people_raw.glb and site/tex/people_{a.webp,n.jpg,orm.jpg}. Alpha of people_a: 1 = body, 0.5 = cloth. pack.sh compresses the model."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, cv2, sys, os, pickle, time, hashlib, json
import cast, figure, finish, meshio, view, topo
W = ROOT+'/'; CA = W + 'build/people/cache/'
TRIS = (8500, 1500)
S = topo.SW; COLS = 5; ROWS = 4; AW, AH = COLS * S, ROWS * S + topo.SH['deck']


def build(c, force=False):
    src = b''.join(open(W + 'build/people/' + f, 'rb').read() for f in ('figure.py', 'finish.py', 'hair.py', 'skin.py', 'eyes.py', 'topo.py', 'texel.py', 'rigpose.py', 'mh.py')); key = hashlib.md5(src + c['name'].encode() + open(W + 'build/people/cast.py', 'rb').read()).hexdigest() if force == 'strict' else None; p = CA + f"fig_{c['name']}.pkl"
    if os.path.exists(p) and not force: return pickle.load(open(p, 'rb'))
    t = time.time(); g = figure.Figure(c).build(); finish.finish(g, c.get('tris', TRIS))
    o = dict(name=g.name, kind=g.kind, maps=[m.astype(np.float16) for m in g.maps], lod=g.lod, neck=g.neck, Hp=g.Hp, fwd=g.Hr.apply([0, 0, 1.]), head=g.tohead(np.array([[0, g.V[:13380, 1].max() - .11, .05]]))[0]); pickle.dump(o, open(p, 'wb')); print(c['name'], f'{time.time() - t:.1f} s', [sum(len(q['F']) for q in l) for l in g.lod], flush=True); return o


def small(M, k): return cv2.resize(M, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else M
def nenc(n): n = n / np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6); return ((n * .5 + .5) * 255 + .5).astype(np.uint8)


SLIM = bool(int(os.environ.get('SLIM', 0)))          # the first release for slow lines: about 60 % of the triangles near by, all pictures at most 2048 pixels


def slim(o, body=3700):
    """fewer triangles for the near level; the face counts more than the rest, as in finish.py"""
    parts = o['lod'][0]; fc = o['head']; jobs, who = [], []
    def warp(P):
        d = P - fc; r = np.linalg.norm(d, axis=1); a = np.linspace(0, 3, 3000); m = 1 + 2.4 * (1 - finish.ss(a, .085, .20)); G = np.concatenate([[0], np.cumsum((m[1:] + m[:-1]) / 2 * np.diff(a))]); return fc + d * (np.interp(r, a, G) / np.maximum(r, 1e-9))[:, None]
    for i, p in enumerate(parts):
        n = len(p['F'])
        if n < 80: continue
        jobs.append(dict(P=warp(p['P']), F=p['F'], target=body if n > 5000 else max(60, int(n * {'person_hair': .33, 'person_eye': .5}.get(p['mat'], .42))), A=np.concatenate([p['N'], p['UV'] / S], 1), w=[.035] * 3 + [.35, .35], flags=[])); who.append(i)
    for i, F in zip(who, meshio.simplify(jobs)):
        if len(F): p = parts[i]; k = np.unique(F); inv = np.zeros(len(p['P']), np.int64); inv[k] = np.arange(len(k)); parts[i] = {**p, **{q: p[q][k] for q in ('P', 'N', 'UV', 'C', 'UV2')}, 'F': inv[F]}
    for l in o['lod']:                                                                  # smooth helper channels: coarse steps compress far better
        for p in l: p['UV2'] = np.round(np.asarray(p['UV2']) * 256) / 256; p['C'] = np.round(np.asarray(p['C']) * 64) / 64


def clothmask(b):
    """Share of cloth in every texel. finish.py gives cloth a translucency of exactly 0.10 and skin at least 0.25; the soft edge of cloth
    lies in between. Edges of hair and beard pass through 0.10 as well, so only patches of the exact value count, with their rims."""
    core = cv2.morphologyEx((np.abs(b - .10) < 4e-4).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)); rim = cv2.dilate(core, np.ones((5, 5), np.uint8)); return np.maximum(core, rim * np.clip((.25 - b) / .15, 0, 1)).astype(np.float32)


def main(names=None, force=False):
    C = cast.CAST; kn, kr = float(os.environ.get('KN', .75)), .5; z = lambda k, v: np.tile(np.array(v, np.uint8), (int(AH * k), int(AW * k), 1)); A, N, R = z(1, (150, 110, 90, 255)), z(kn, (128, 128, 255)), z(kr, (255, 128, 0)); ib = idk = 0; nodes = {}; info = {}      # 8 bits per channel: memory is short
    for c in C:
        o = build(c, force and (not names or c['name'] in names))
        if SLIM: slim(o)
        a, n, r = (m.astype(np.float32) for m in o['maps']); h, w = a.shape[:2]
        if o['kind'] == 'bath': x, y = (ib % COLS) * S, (ib // COLS) * S; ib += 1
        else: x, y = idk * S, ROWS * S; idk += 1
        put = lambda D, k, m: D.__setitem__((slice(int(y * k), int(y * k) + m.shape[0]), slice(int(x * k), int(x * k) + m.shape[1])), m); put(A, 1, (np.dstack([view.srgb(a[..., :3]), 1 - .5 * clothmask(r[..., 2])]) * 255 + .5).astype(np.uint8)); put(N, kn, nenc(small(n, kn))); put(R, kr, (np.clip(small(r, kr), 0, 1) * 255 + .5).astype(np.uint8))
        for l, parts in enumerate(o['lod']):
            P = []
            for mat in ('person_skin', 'person_cloth', 'person_eye', 'person_hair'):
                q = [p for p in parts if p['mat'] == mat]
                if not q: continue
                s = np.cumsum([0] + [len(p['P']) for p in q]); uv = np.concatenate([(finish.lockuv(p['UV'], S) / S if p.get('locks') else (p['UV'] + [x, y]) / [AW, AH]) for p in q]); J = lambda key: np.concatenate([p[key] for p in q]); P.append(dict(P=J('P'), N=J('N'), UV=uv, UV2=J('UV2'), C=J('C'), F=np.concatenate([p['F'] + k for p, k in zip(q, s)]), mat=mat))
            nodes[o['name'] + ('' if l == 0 else '_lod1')] = P
        info[o['name']] = dict(kind=o['kind'], tris=[sum(len(p['F']) for p in l) for l in o['lod']], head=o['head'].round(3).tolist(), look=o['fwd'].round(3).tolist()); del o, a, n, r
    meshio.write_glb(CA + 'people_raw.glb', nodes, {k: dict(pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=.5)) for k in ('person_skin', 'person_cloth', 'person_eye', 'person_hair')}); json.dump(info, open(CA + 'info.json', 'w'), indent=1)
    from PIL import Image
    if SLIM: k = 2048 / max(AW, AH); A, N, R = small(A, k), nenc(small(N.astype(np.float32) / 127.5 - 1, k / kn)), small(R, k * .7 / kr)
    T = W + 'site/tex/people_'; jpg = lambda n, M, q: cv2.imwrite(T + n, M[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, int(os.environ.get('Q' + n[0].upper(), q)), cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    Image.fromarray(A, 'RGBA').save(T + 'a.webp', quality=int(os.environ.get('QA', 86)), alpha_quality=80, method=5); jpg('n.jpg', N, 86); jpg('orm.jpg', R, 82)
    L = finish.locktex(S) if not SLIM else small(finish.locktex(S), .75); Image.fromarray((np.dstack([view.srgb(L[..., :3]), np.clip(L[..., 3], 0, 1)]) * 255 + .5).astype(np.uint8), 'RGBA').save(T + 'locks.webp', quality=86, alpha_quality=90, method=5, exact=True); jpg('locks_n.jpg', nenc(small(finish.flat(L[..., 0] * .0011 * (L[..., 3] > .3), 0, S, 0, S, .00034), .5)), 86)
    for q in ('a.webp', 'n.jpg', 'orm.jpg', 'locks.webp', 'locks_n.jpg'): print('people_' + q, os.path.getsize(T + q) // 1000, 'kB')
    print(json.dumps({k: v['tris'] for k, v in info.items()}), 'total', sum(v['tris'][0] for v in info.values()), sum(v['tris'][1] for v in info.values()))


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('-')]; main(a[0].split(',') if a else None, '-f' in sys.argv)
