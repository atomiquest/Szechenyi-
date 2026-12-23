"""Checks the routes of site/js/routes.js: how much room is there on both sides? python3 motion_routes.py [map.png]  (numbers per route, narrowest places first)"""
import json, os, sys, math, pickle, subprocess, numpy as np, cv2
W = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..')) + '/'; K = 20; X0, Z0, X1, Z1 = -72, -30, 72, 30
JS = f"""import * as S from '{W}site/js/scene_data_v4.js'; import L from '{W}site/js/layout_v4.js'; import {{ ROUTES }} from '{W}site/js/routes.js'; import {{ Path }} from '{W}site/js/gait.js';
const R = {{}}; for (const k in ROUTES) {{ const p = new Path(ROUTES[k].way), o = []; for (let s = 0; s < p.length; s += 0.1) o.push(p.at(s, [0, 0, 0]).slice()); R[k] = {{ ...ROUTES[k], pts: o, length: p.length, mark: p.mark }}; }} console.log(JSON.stringify({{ extra: S.EXTRA, folk: S.BATHERS, layout: L, routes: R }}));"""
px = lambda x, z: (int(round((x - X0) * K)), int(round((z - Z0) * K)))


def scene(): return json.loads(subprocess.run(['node', '--input-type=module', '-e', JS], capture_output=True, text=True, check=True).stdout)


def maps(D, gone=()):
    """free deck, free water (255 = free) and a picture"""
    L = D['layout']; col = json.load(open(W + 'site/assets/colliders_v4.json')); sys.path.insert(0, W + 'build/props/v3'); free = np.zeros(((Z1 - Z0) * K, (X1 - X0) * K), np.uint8); wet = free.copy(); P = lambda q: np.array([px(*p[:2]) for p in q], np.int32)
    cv2.fillPoly(free, [P(L['walk'])], 255); im = np.zeros(free.shape + (3,), np.uint8); im[free > 0] = (150, 160, 160)
    for p in L['pools'].values(): cv2.fillPoly(free, [P(p['pts'])], 0); cv2.fillPoly(wet, [P(p['pts'])], 255); cv2.fillPoly(im, [P(p['pts'])], (170, 130, 60))
    for n, l in D['extra'].items():
        try: q = pickle.load(open(W + f'build/props/v3/parts/{n}.pkl', 'rb')); e = (q.lo[0], q.hi[0], q.lo[2], q.hi[2], q.hi[1])
        except Exception: e = (-.8, .8, -.38, .25, .86) if 'bench' in n else (-.35, .35, -.35, .35, 1.)
        if n.startswith('tree'): e = (-.35, .35, -.35, .35, 3)
        if n in ('stair_rail', 'swim_rail', 'deck_mat', 'slippers'): continue
        for x, y, z, t, k, *_ in l:
            if y > .5 or e[4] < .05: continue
            c, s = math.cos(t), math.sin(t); q = P([(x + (u * c + v * s) * k, z + (-u * s + v * c) * k) for u, v in ((e[0], e[2]), (e[1], e[2]), (e[1], e[3]), (e[0], e[3]))]); cv2.fillPoly(free, [q], 0); cv2.fillPoly(im, [q], (40, 60, 140))
    for b in col['boxes']: cv2.rectangle(free, px(b[0], b[1]), px(b[2], b[3]), 0, -1); cv2.rectangle(im, px(b[0], b[1]), px(b[2], b[3]), (60, 60, 60), -1)
    for c in col['circles']: cv2.circle(free, px(*c[:2]), int(c[2] * K), 0, -1); cv2.circle(im, px(*c[:2]), int(c[2] * K), (60, 60, 60), -1)
    for a in L['lamps'] + L['urns']: cv2.circle(free, px(*a[:2]), int(.36 * K), 0, -1); cv2.circle(im, px(*a[:2]), int(.36 * K), (0, 150, 255), -1)
    for s in L['spots']:
        if s['pos'][1] < 5: cv2.circle(free, px(s['pos'][0], s['pos'][2]), int(.22 * K), 0, -1); cv2.circle(im, px(s['pos'][0], s['pos'][2]), 6, (0, 255, 255), -1)
    for f in L['fence']: cv2.line(free, px(*f[:2]), px(*f[2:4]), 0, 2); cv2.line(im, px(*f[:2]), px(*f[2:4]), (0, 80, 0), 3)
    for r in L['rails']: cv2.line(wet, px(*r[:2]), px(*r[2:4]), 0, 2); cv2.line(im, px(*r[:2]), px(*r[2:4]), (0, 220, 255), 2)
    for x, z, r in [L['fountains'][0]]: cv2.circle(free, px(x, z), int(r * K), 0, -1)
    for n, l in D['folk'].items():
        for q in l:
            if n in gone: continue
            deck = n[0] == 'd'; cv2.circle(free if deck else wet, px(*q[:2]), int((.25 if deck else .30) * K), 0, -1); cv2.circle(im, px(*q[:2]), 5, (255, 60, 60) if deck else (200, 60, 200), -1); cv2.putText(im, n, (px(*q[:2])[0] + 5, px(*q[:2])[1]), 0, .35, (255, 255, 255), 1)
    return free, wet, im


def rooms(D=None):
    """for every metre of a route: how far to the left and to the right a guest may step aside, in decimetres (at most 15)"""
    D = D or scene(); free, wet, _ = maps(D, ('d2', 'd5', 'w8')); a, b = (cv2.distanceTransform(m, cv2.DIST_L2, 5) / K for m in (free, wet)); o = {}
    for n, r in D['routes'].items():
        P = np.array(r['pts']); l = []                     # a point every 0.1 m; entry i of the table: the least room between metre i and metre i + 1
        for x, z, t in P:
            i, j = int((x - X0) * K), int((z - Z0) * K); m = b if b[j, i] > a[j, i] else a; q = []
            for side in (1, -1):
                k = 0
                while k < 15:
                    u = (k + 1) * .1 * side; i, j = int((x + math.cos(t) * u - X0) * K), int((z - math.sin(t) * u - Z0) * K)
                    if not (0 <= i < m.shape[1] and 0 <= j < m.shape[0]) or m[j, i] < .30: break
                    k += 1
                q.append(k)
            l.append(q)
        l = np.array(l); edge = np.array([max(a[int((z - Z0) * K), int((x - X0) * K)], b[int((z - Z0) * K), int((x - X0) * K)]) < .30 for x, z, t in P])
        if edge.any() and not edge.all():                  # where a route crosses the rim of a pool neither map has room: there he has what he has before and after it
            ok = np.where(~edge)[0]
            for i in np.where(edge)[0]: before = ok[ok < i]; after = ok[ok > i]; l[i] = np.minimum(l[before[-1] if len(before) else after[0]], l[after[0] if len(after) else before[-1]])
        o[n] = [l[i:i + 11].min(0).tolist() for i in range(0, len(l), 10)]
    return o


def main():
    D = scene(); free, wet, im = maps(D, ('d2', 'd5', 'w8') if '--all' not in sys.argv else ()); a, b = (cv2.distanceTransform(m, cv2.DIST_L2, 5) / K for m in (free, wet)); C = dict(robe=(90, 90, 255), towel=(0, 200, 255), couple=(120, 255, 120), wader=(255, 220, 0), old=(255, 120, 255))
    from_edge = cv2.distanceTransform(255 - wet, cv2.DIST_L2, 5) / K
    for n, r in D['routes'].items():
        P = np.array(r['pts']); i, j = ((P[:, 0] - X0) * K).astype(int), ((P[:, 1] - Z0) * K).astype(int); da, db = a[j, i], b[j, i]; d = np.maximum(da, db); swim = n in ('wader',); d = np.where((from_edge[j, i] < 1.0) & (db < .5) | (wet[j, i] > 0) & (from_edge[j, i] == 0) & (db < .4) & False, 9, d) if swim else d; o = np.argsort(d); seen = []; txt = []
        for k in o:
            if d[k] > r['wide'] or len(txt) > 7: break
            if all(np.hypot(*(P[k, :2] - P[q, :2])) > 1.2 for q in seen): seen.append(k); txt.append(f'{d[k]:.2f} at ({P[k, 0]:.1f}, {P[k, 1]:.1f})')
        dt = r['length'] / r['speed'] + sum(s[1] for s in r.get('stops', [])); print(f"{n:7s} {r['length']:.0f} m, about {dt:.0f} s, narrowest {d.min():.2f} (needs {r['wide']})", '; '.join(txt))
        cv2.polylines(im, [np.array([px(*p[:2]) for p in P], np.int32)], True, C.get(n, (255, 255, 255)), 2, cv2.LINE_AA)
        for s in r.get('stops', []): m = r['way'][s[0]]; cv2.circle(im, px(*m), 7, C.get(n, (255, 255, 255)), -1)
        for t in range(0, len(P), 60): u = np.array([math.sin(P[t, 2]), math.cos(P[t, 2])]); cv2.arrowedLine(im, px(*P[t, :2]), px(*(P[t, :2] + u * .8)), C.get(n, (255, 255, 255)), 2, tipLength=.6)
    if len(sys.argv) > 1 and sys.argv[1].endswith('.png'): f = sys.argv[1]; cv2.imwrite(f, im); cv2.imwrite(f[:-4] + '_r.png', cv2.resize(im[:, (12 + 72) * K:(68 + 72) * K], None, fx=1.45, fy=1.45)); cv2.imwrite(f[:-4] + '_l.png', im[:, (-60 + 72) * K:(-20 + 72) * K]); cv2.imwrite(f[:-4] + '_s.png', im[(-14 + 30) * K:(15 + 30) * K, (-28 + 72) * K:(30 + 72) * K])


if __name__ == '__main__': main()
