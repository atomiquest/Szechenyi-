"""python3 pack.py [-f] [names]  Builds the figures (cached per person; -f: anew, all or the named ones), lays their slots out in one atlas and writes
build/people/cache/people_raw.glb and site/tex/people_{a.webp,n.jpg,orm.jpg}. pack.sh compresses the model."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, cv2, sys, os, pickle, time, hashlib, json
import cast, figure, finish, meshio, view, topo
W = ROOT+'/'; CA = W + 'build/people/cache/'
TRIS = (8000, 1100)
S = topo.SW; COLS = 5; ROWS = 3; AW, AH = COLS * S, ROWS * S + topo.SH['deck']


def build(c, force=False):
    src = b''.join(open(W + 'build/people/' + f, 'rb').read() for f in ('figure.py', 'finish.py', 'hair.py', 'skin.py', 'eyes.py', 'topo.py', 'texel.py', 'rigpose.py', 'mh.py')); key = hashlib.md5(src + c['name'].encode() + open(W + 'build/people/cast.py', 'rb').read()).hexdigest() if force == 'strict' else None; p = CA + f"fig_{c['name']}.pkl"
    if os.path.exists(p) and not force: return pickle.load(open(p, 'rb'))
    t = time.time(); g = figure.Figure(c); g.morph(); g.pose(); g.paint(); g.cover(); g.hat(); g.locks(); g.suit(); g.face(); finish.finish(g, c.get('tris', TRIS))
    o = dict(name=g.name, kind=g.kind, maps=[m.astype(np.float16) for m in g.maps], lod=g.lod, neck=g.neck, Hp=g.Hp, fwd=g.Hr.apply([0, 0, 1.]), head=g.tohead(np.array([[0, g.V[:13380, 1].max() - .11, .05]]))[0]); pickle.dump(o, open(p, 'wb')); print(c['name'], f'{time.time() - t:.1f} s', [sum(len(q['F']) for q in l) for l in g.lod], flush=True); return o


def main(names=None, force=False):
    C = cast.CAST; A = np.zeros((AH, AW, 4), np.float32); N = np.zeros((AH, AW, 3), np.float32); N[..., 2] = 1; R = np.zeros((AH, AW, 3), np.float32); R[:] = (1, .5, 0); ib = idk = 0; nodes = {}; info = {}
    for c in C:
        o = build(c, force and (not names or c['name'] in names)); h, w = o['maps'][0].shape[:2]
        if o['kind'] == 'bath': x, y = (ib % COLS) * S, (ib // COLS) * S; ib += 1
        else: x, y = idk * S, ROWS * S; idk += 1
        for D, m in zip((A, N, R), o['maps']): D[y:y + h, x:x + w] = m
        for l, parts in enumerate(o['lod']):
            P = []
            for mat in ('person_skin', 'person_cloth', 'person_eye', 'person_hair'):
                q = [p for p in parts if p['mat'] == mat]
                if not q: continue
                n = np.cumsum([0] + [len(p['P']) for p in q]); uv = np.concatenate([(finish.lockuv(p['UV'], S) + [(COLS - 1) * S, (ROWS - 1) * S] if p.get('locks') else p['UV'] + [x, y]) for p in q]) / [AW, AH]; C4 = np.concatenate([p['C'] for p in q]); P.append(dict(P=np.concatenate([p['P'] for p in q]), N=np.concatenate([p['N'] for p in q]), UV=uv, UV2=np.concatenate([p['UV2'] for p in q]), C=C4, F=np.concatenate([p['F'] + k for p, k in zip(q, n)]), mat=mat))
            nodes[o['name'] + ('' if l == 0 else '_lod1')] = P
        info[o['name']] = dict(kind=o['kind'], tris=[sum(len(p['F']) for p in l) for l in o['lod']], head=o['head'].round(3).tolist(), look=o['fwd'].round(3).tolist())
    L = finish.locktex(S); x, y = (COLS - 1) * S, (ROWS - 1) * S; A[y:y + S, x:x + S] = L; R[y:y + S, x:x + S] = (1, .32, 0)
    a = A[y:y + S, x:x + S]; n = finish.flat(L[..., 0] * .0011 * (L[..., 3] > .3), 0, S, 0, S, .00045 * 768 / S); N[y:y + S, x:x + S] = n
    os.makedirs(CA, exist_ok=True); meshio.write_glb(CA + 'people_raw.glb', nodes, {k: dict(pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=.5)) for k in ('person_skin', 'person_cloth', 'person_eye', 'person_hair')}); json.dump(info, open(CA + 'info.json', 'w'), indent=1)
    from PIL import Image
    im = np.dstack([view.srgb(A[..., :3]), np.clip(A[..., 3], 0, 1)]); Image.fromarray((im * 255 + .5).astype(np.uint8), 'RGBA').save(W + 'site/tex/people_a.webp', quality=int(os.environ.get('QA', 84)), alpha_quality=90, method=5, exact=True)
    k = float(os.environ.get('KN', .5)); f = lambda M: cv2.resize(M, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else M
    n = f(N); n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-6); J = [cv2.IMWRITE_JPEG_QUALITY, int(os.environ.get('QN', 88)), cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]; cv2.imwrite(W + 'site/tex/people_n.jpg', ((n[..., ::-1] * .5 + .5) * 255 + .5).astype(np.uint8), J)
    J[1] = int(os.environ.get('QR', 84)); cv2.imwrite(W + 'site/tex/people_orm.jpg', (np.clip(f(R)[..., ::-1], 0, 1) * 255 + .5).astype(np.uint8), J)
    for q in ('a.webp', 'n.jpg', 'orm.jpg'): print('people_' + q, os.path.getsize(W + 'site/tex/people_' + q) // 1000, 'kB')
    print(json.dumps({k: v['tris'] for k, v in info.items()}), 'total', sum(v['tris'][0] for v in info.values()), sum(v['tris'][1] for v in info.values()))


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('-')]; main(a[0].split(',') if a else None, '-f' in sys.argv)
