"""Builds the figures of crowd_cast.py: cache/crowd_NAME.pkl, two levels of detail, texture coordinates into the atlas that exists.
    python3 crowd_build.py pose NAME [NAME ...]      quick look at poses in clay, with rail, balustrade, partner   -> /tmp/crowd/pose_NAME.png
    python3 crowd_build.py [-f] [NAME ...]           builds (about 20 s each) and writes cache/crowd_raw.glb for crowd_pack.sh
    python3 crowd_build.py look NAME [NAME ...]      the finished figure with the pictures of the page             -> /tmp/crowd/look_NAME.png"""
import numpy as np, sys, os, pickle, time, copy, json, view, meshio, hair, topo, cloth, cast, finish, pack, figure, crowd_cast
from figure import MOUTH, TEETH
from rigpose import N_
H = os.path.dirname(os.path.abspath(__file__)); CA = H + '/cache/'; OUT = '/tmp/crowd/'; os.makedirs(OUT, exist_ok=True); S = topo.SW; AW, AH = pack.AW, pack.AH
TRIS = dict(bath=(3900, 980), deck=(3600, 900)); NEAR = dict(bath=3200, deck=2300)              # NEAR: what slim() leaves of the skin near by
MATS = ('person_skin', 'person_cloth', 'person_eye', 'person_glow', 'person_hair')
SLOT = {}; _n = dict(bath=0, deck=0)
for c in cast.CAST:                                    # the same order as in pack.py
    k = c.get('kind', 'bath'); i = _n[k]; _n[k] += 1; SLOT[c['name']] = (i * S, pack.ROWS * S) if k == 'deck' else ((i % pack.COLS) * S, (i // pack.COLS) * S)


def phone_mesh(p, k=crowd_cast.PHONE):
    """a dark slab with rounded corners and the picture on it: sky, golden wall, water. at: centre of the screen, n: where the screen's back points, up"""
    n = N_(p['n']); u = N_(np.asarray(p['up'], float) - n * np.dot(p['up'], n)); r = np.cross(u, n); o = np.asarray(p['at'], float); w, h, d = k['w'] / 2, k['h'] / 2, k['d']; R = .011; a = np.linspace(0, np.pi / 2, 4)
    C = np.concatenate([np.stack([sx * (w - R) + R * np.cos(a + q), sy * (h - R) + R * np.sin(a + q)], 1) for sx, sy, q in ((1, 1, 0), (-1, 1, np.pi / 2), (-1, -1, np.pi), (1, -1, 1.5 * np.pi))]); m = len(C); i = np.arange(m); j = (i + 1) % m
    at = lambda C, z: o + C[:, :1] * r + C[:, 1:2] * u + n * z; V = np.concatenate([at(C, 0), at(C, -d), at(C, 0), at(C, -d)]); F = np.concatenate([np.stack([i, i + m, j + m], 1), np.stack([i, j + m, j], 1), np.stack([np.full(m - 2, 2 * m), 2 * m + i[1:-1], 2 * m + j[1:-1]], 1), np.stack([np.full(m - 2, 3 * m), 3 * m + j[1:-1], 3 * m + i[1:-1]], 1)]); side = C / np.linalg.norm(C, axis=1, keepdims=True); N = np.concatenate([side[:, :1] * r + side[:, 1:] * u] * 2 + [np.repeat(n[None], m, 0), np.repeat(-n[None], m, 0)])
    for s in range(2): f = F[s * 0:]; g = np.cross(V[f[:, 1]] - V[f[:, 0]], V[f[:, 2]] - V[f[:, 0]]); bad = (g * N[f[:, 0]]).sum(1) < 0; F[bad] = F[bad][:, ::-1]
    y = np.array([-1, -.42, -.36, -.05, 0, 1]) * (h - .006); col = np.array([(.10, .42, .46), (.14, .50, .52), (.62, .42, .12), (.80, .56, .17), (.16, .24, .55), (.10, .17, .46)]); Q = np.concatenate([at(np.stack([np.full(6, s * (w - .004)), y], 1), .0006) for s in (-1, 1)]); G = np.concatenate([np.stack([np.arange(5), np.arange(5) + 6, np.arange(5) + 7], 1), np.stack([np.arange(5), np.arange(5) + 7, np.arange(5) + 1], 1)])
    if np.cross(Q[G[0, 1]] - Q[G[0, 0]], Q[G[0, 2]] - Q[G[0, 0]]) @ n < 0: G = G[:, ::-1]
    return (V, N, F), (Q, np.repeat(n[None], 12, 0), G, np.concatenate([col, col]))


class Extra(figure.Figure):
    def tagged(s, tag, f):
        a = len(s.parts); f()
        for p in s.parts[a:]: p['tag'] = tag

    def build(s):
        s.morph(); s.pose(); s.paint(); s.cover(); s.tagged('head', s.hat); s.tagged('head', s.locks); s.suit()
        if s.kind == 'deck': cloth.dress(s)
        s.tagged('head', s.face)
        if s.c.get('glasses'): s.tagged('head', s.glasses)
        s.tagged('head', s.hold); return s

    def held(s):
        p = getattr(s, 'phone', None); return dict(p, at=np.asarray(p['at']) - s.o) if p else None

    def hold(s):
        p = s.held()
        if not p: return
        (V, N, F), (Q, M, G, col) = phone_mesh(p); x, y, w, h = MOUTH; uv = lambda n: np.repeat([[x + w * .5, y + h * .5]], n, 0)      # the darkest place of the picture
        s.parts.append(dict(P=V, N=N, UV=uv(len(V)), F=F, mat='person_eye', C=np.ones((len(V), 3)), hw=0., low=True, cap=120)); s.parts.append(dict(P=Q, N=M, UV=uv(12), F=G, mat='person_glow', C=col, hw=0., low=True, cap=40))

    def shift(s):
        """everything counts from the body's slot of the atlas; what belongs to the head moves over to the head's slot. torso: skin above the
        waistband and hands come from the slot of a bather (whose layout is another one), because the chests on the deck were painted under towels"""
        k = s.c['slots']; rel = lambda n: np.subtract(SLOT[n], SLOT[k['body']]).astype(float); T = copy.copy(s.T); U = T.UV.copy(); U[T.fname == 'head'] += rel(k['head'])
        if k.get('torso'): up = np.isin(T.fname, ('handL', 'handR')) | (T.fname == 'body') & (s.cv.Vt[T.F][:, :, 1].mean(1) > .925); U[up] = topo.Topo('bath').UV[up] + rel(k['torso'])
        q = np.concatenate([T.F.reshape(-1, 1), np.round(U.reshape(-1, 2) * 64)], 1).astype(np.int64); _, first, inv = np.unique(np.ascontiguousarray(q).view([('', np.int64)] * 3).ravel(), return_index=True, return_inverse=True); T.vi = T.F.ravel()[first]; T.wuv = U.reshape(-1, 2)[first]; T.WF = inv.reshape(-1, 3); s.T = T
        for p in s.parts:
            if p.get('tag') == 'head': p['UV'] = p['UV'] + rel(k['head'])


def make(cfg, force=False):
    p = CA + f"crowd_{cfg['name']}.pkl"
    if os.path.exists(p) and not force: return pickle.load(open(p, 'rb'))
    t = time.time(); g = Extra(cfg).build(); g.shift(); finish.finish(g, cfg.get('tris', TRIS[g.kind])); o = np.array(SLOT[cfg['slots']['body']], float)
    for l in g.lod:
        for q in l: q['UV'] = finish.lockuv(q['UV'], S) / S if q.get('locks') else (q['UV'] + o) / [AW, AH]; q['UV2'] = np.round(np.asarray(q['UV2']) * 256) / 256; q['C'] = np.round(np.asarray(q['C']) * 64) / 64
    A = g.Y[g.Y[:, 1] > -.05]; r = dict(name=g.name, kind=g.kind, lod=g.lod, look=g.Hr.apply([0, 0, 1.]).round(3).tolist(), head=g.tohead([[0, g.V[:13380, 1].max() - .115, .05]])[0].round(3).tolist(), hi=round(float(A[:, 1].max()), 3), x=[round(float(A[:, 0].min()), 2), round(float(A[:, 0].max()), 2)], z=[round(float(A[:, 2].min()), 2), round(float(A[:, 2].max()), 2)], hand=(g.P.p[g.P.ix['finger3-1.R']] - g.o).round(3).tolist(), edge=round(float(getattr(g, 'edge', 0) - (g.o[2] if hasattr(g, 'edge') else 0)), 3))
    pickle.dump(r, open(p, 'wb')); print(cfg['name'], f'{time.time() - t:.0f} s', [sum(len(q['F']) for q in l) for l in g.lod], [sum(len(q['P']) for q in l) for l in g.lod], flush=True); return r


SHARE = dict(person_hair=.26, person_eye=.5, person_cloth=.40, person_glow=1.)
def slim(o, body):
    """the near level for slow lines, like pack.slim(): skin keeps `body` triangles, the face counts more than the rest; locks, eyes and garments a share"""
    parts = o['lod'][0]; fc = np.array(o['head']); jobs, who = [], []; big = max(range(len(parts)), key=lambda i: len(parts[i]['F']) if parts[i]['mat'] == 'person_skin' else 0)
    def warp(P): d = P - fc; r = np.linalg.norm(d, axis=1); a = np.linspace(0, 3, 3000); m = 1 + 2.4 * (1 - finish.ss(a, .085, .20)); G = np.concatenate([[0], np.cumsum((m[1:] + m[:-1]) / 2 * np.diff(a))]); return fc + d * (np.interp(r, a, G) / np.maximum(r, 1e-9))[:, None]
    for i, p in enumerate(parts):
        n = len(p['F']); t = body if i == big else n if n < 80 else min(950, max(60, int(n * (1. if p.get('locks') and n < 90 else SHARE.get(p['mat'], .42)))))
        if t < n: jobs.append(dict(P=warp(p['P']), F=p['F'], target=t, A=np.concatenate([p['N'], p['UV'] * (1 if p.get('locks') else 5)], 1), w=[.035] * 3 + [.35, .35], flags=[])); who.append(i)
    new = list(parts)
    for i, F in zip(who, meshio.simplify(jobs)):
        p = parts[i]; F, P, N, U, C, V = meshio.compact(F, p['P'], p['N'], p['UV'], np.asarray(p['C']), np.asarray(p['UV2'])); new[i] = dict(p, F=F, P=P, N=N, UV=U, C=C, UV2=V)
    return dict(o, lod=[new, o['lod'][1]])


def merged(parts):
    """one piece per material, as in pack.py"""
    P = []
    for mat in MATS:
        q = [p for p in parts if p['mat'] == mat]
        if not q: continue
        s = np.cumsum([0] + [len(p['P']) for p in q]); J = lambda k: np.concatenate([np.asarray(p[k], float) for p in q]); P.append(dict(P=J('P'), N=J('N'), UV=J('UV'), UV2=J('UV2'), C=J('C'), F=np.concatenate([p['F'] + k for p, k in zip(q, s)]), mat=mat))
    return P


# ------------------------------------------------------------------ pictures
CLAY = dict(albedo=(.62, .45, .36), rough=.5, kind='skin'); BRASS = dict(albedo=(.55, .38, .12), rough=.35); STONE = dict(albedo=(.55, .50, .42), rough=.8)
def box(x0, x1, y0, y1, z0, z1): V = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float); return dict(V=V, F=np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]]))
def bare(cfg): g = Extra(cfg); g.morph(); g.pose(); k = np.isin(g.T.fname, ('head', 'body', 'handL', 'handR', 'footL', 'footR')); return g, dict(V=g.Y0, F=g.T.F[k])
def turned(m, a, t): c, s = np.cos(a), np.sin(a); R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]); o = dict(m, V=m['V'] @ R.T + t); o.update(N=m['N'] @ R.T) if m.get('N') is not None else None; return o
def scenery(name, g, water=True):
    M = []
    if g.kind == 'bath': q = box(-2, 2, -.012, 0, -2, 2); M.append(dict(q, albedo=(.20, .34, .36), rough=.2, kind='water'))
    else: M.append(dict(box(-2, 2, -.02, 0, -2, 2), **STONE))
    if name == 'd6': e = g.edge - g.o[2]; M.append(dict(box(-1.2, 1.2, 0, crowd_cast.TOP, e, e + .32), **STONE))
    if name == 'w11':
        h = g.P.p[g.P.ix['finger3-1.R']] - g.o; d = np.array([.879, -.477, 0]); a, b, _ = [hair.tube(np.array([h - d * .9, h + d * .9]) - [0, .035, 0], .0275, 12, [0, 0, 1])[i] for i in (0, 3, 1)]; M.append(dict(V=a, F=b, **BRASS))
    p = g.held()
    if p: (V, N, F), (Q, _, G, c) = phone_mesh(p); M += [dict(V=V, F=F, albedo=(.02, .02, .025), rough=.2), dict(V=Q, F=G, C=c, rough=.3)]
    return M


def pose_sheet(name):
    import cv2; cfg = crowd_cast.CROWD[name]; g, m = bare(cfg); M = [dict(m, **CLAY)] + scenery(name, g); deck = g.kind == 'deck'; c = (0, .95, .1) if deck else (0, .12, .12); d = 6.0 if deck else 3.2; fov = 21 if deck else 20
    if name == 'w12': g2, m2 = bare({**{c['name']: c for c in cast.CAST}['m10']}); M.append(dict(turned(m2, np.pi, np.array([0, 0, .33])), albedo=(.45, .30, .22), rough=.5, kind='skin'))
    E = [(0, .10, 1), (.8, .15, .6), (1, .12, 0), (-.8, .2, .6), (-.6, .25, -.8), (.1, .95, .35)]; I = [view.render(M, np.array(c) + np.array(e) / np.linalg.norm(e) * d, c, fov, 340, 440 if deck else 340, ao=4) for e in E]
    if not deck: h = g.tohead([[0, g.V[:13380, 1].max() - .115, .05]])[0]; I += [view.render(M, h + np.array(e) * 1.1, h - [0, .03, 0], 24, 340, 340, ao=4) for e in ((.2, .1, 1), (.9, .1, .5), (-.9, .1, .5))]
    cv2.imwrite(OUT + f'pose_{name}.png', view.sheet(I, 3)); print(OUT + f'pose_{name}.png')


_tex = None
def textures():
    global _tex
    if _tex is None:
        import cv2; T = H + '/../../site/tex/people_'; a = cv2.imread(T + 'a.webp', -1); n = cv2.imread(T + 'n.jpg')[..., ::-1].astype(np.float32) / 255; o = cv2.imread(T + 'orm.jpg')[..., ::-1].astype(np.float32) / 255; l = cv2.imread(T + 'locks.webp', -1); _tex = dict(a=view.lin(a[..., 2::-1]), n=n, o=o, l=np.dstack([view.lin(l[..., 2::-1]), l[..., 3].astype(np.float32) / 255]))
    return _tex
def dressed(o, lod=0):
    t = textures(); M = []
    for p in o['lod'][lod]:
        k = dict(V=p['P'], F=p['F'], N=p['N'], UV=p['UV'], C=np.asarray(p['C'])[:, :3])
        M.append(dict(k, tex=t['l'], kind='hair', rough=.34, double=True, cut=.42, ghost=True) if p.get('locks') else dict(V=p['P'], F=p['F'], C=np.asarray(p['C'])[:, :3] * 2.2, rough=.3) if p['mat'] == 'person_glow' else dict(k, tex=t['a'], nrm=t['n'], orm=t['o'], kind='skin' if p['mat'] == 'person_skin' else 'cloth'))
    return M
def look_sheet(name):
    import cv2; cfg = crowd_cast.CROWD[name]; o = slim(make(cfg), cfg.get('near', NEAR[cfg.get('kind', 'bath')])); g = Extra(cfg); g.morph(); g.pose(); sc = [m for m in scenery(name, g) if m.get('rough') != .2 or m.get('kind') == 'water']; sc = [m for m in sc if m.get('C') is None]; deck = o['kind'] == 'deck'; h = np.array(o['head']); I = []; c = np.array((0, .95, .1) if deck else (0, .12, .12))
    for l in (0, 1):
        M = dressed(o, l) + sc
        for e in ((.15, .10, 1), (.9, .15, .45), (-.55, .2, -.8)): e = np.array(e) / np.linalg.norm(e); I.append(view.render(M, c + e * (6. if deck else 3.2), c, 21 if deck else 20, 340, 440, ao=4))
        for e in ((.15, .08, 1), (.9, .08, .45)): e = np.array(e) / np.linalg.norm(e); I.append(view.render(M, h + e * 1.3, h - [0, .04, 0], 20, 340, 440, ao=4))
    cv2.imwrite(OUT + f'look_{name}.png', view.sheet(I, 5)); print(OUT + f'look_{name}.png')


def main():
    a = sys.argv[1:]
    if a and a[0] in ('pose', 'look'): return [dict(pose=pose_sheet, look=look_sheet)[a[0]](n) for n in a[1:]]
    names = [x for x in a if x[0] != '-']; force = '-f' in a; nodes = {}; info = {}
    for c in crowd_cast.NEW:
        o = slim(make(c, force and (not names or c['name'] in names)), c.get('near', NEAR[c.get('kind', 'bath')])); nodes[c['name']] = merged(o['lod'][0]); nodes[c['name'] + '_lod1'] = merged(o['lod'][1]); info[c['name']] = {k: o[k] for k in ('kind', 'look', 'head', 'hi', 'x', 'z', 'hand', 'edge')} | dict(tris=[sum(len(q['F']) for q in l) for l in o['lod']])
    meshio.write_glb(CA + 'crowd_raw.glb', nodes, {k: dict(pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=.5)) for k in MATS}); json.dump(info, open(CA + 'crowd.json', 'w'), indent=1); print(json.dumps({k: v['tris'] for k, v in info.items()}), os.path.getsize(CA + 'crowd_raw.glb') // 1000, 'kB')


if __name__ == '__main__': main()
