"""Packs the moving guests: cache/walk_*.pkl -> site/assets/walkers.json { format: glb, data: base64 (meshopt), rigs: { name: bones, feet, style ... } }
python3 motion_pack.py        (needs motion_build.py before)
python3 motion_pack.py --room only the table "room" anew (2 s): how far a guest may step aside, per metre of his route. Run it whenever furniture, standing
                              guests (BATHERS, EXTRA in scene_data_v4.js), colliders or routes.js have changed; the meshes stay byte for byte."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, json, base64, os, sys, subprocess, motion, motion_build, motion_cast, motion_routes, meshio
R = motion.ROOT; CA = motion_build.CA; OUT = R + 'site/assets/walkers.json'


def four(w):
    """the four strongest bones of every vertex, sums exactly 255"""
    j = np.argsort(-w, 1)[:, :4]; q = np.take_along_axis(w, j, 1); q[q < .012] = 0; q /= q.sum(1, keepdims=True); b = np.floor(q * 255).astype(int); r = 255 - b.sum(1); o = np.argsort(-(q * 255 - b), 1)
    for k in range(4): b[np.arange(len(b)), o[:, k]] += (r > k)
    return np.where(b > 0, j, 0), b / 255.


def room():
    r = motion_routes.rooms(); return {k: ''.join('%x%x' % tuple(q) for q in v) for k, v in r.items()}


def main():
    if '--room' in sys.argv:
        s = open(OUT).read(); a = s.index('"room":{'); b = s.index('}', a) + 1; new = '"room":' + json.dumps(room(), separators=(',', ':')); t = OUT + '.tmp'; open(t, 'w').write(s[:a] + new + s[b:]); json.load(open(t)); os.replace(t, OUT)
        print('room table anew:', 'unchanged' if s[a:b] == new else 'changed', '|', os.path.getsize(OUT) // 1000, 'kB'); return
    nodes, rigs = {}, {}; names = list(motion_cast.WALK)
    for n in names:
        o = motion_build.make(motion_cast.WALK[n])
        for l, parts in enumerate(o['lod']):
            P = []
            for mat in ('person_skin', 'person_cloth', 'person_eye', 'person_hair'):
                q = [p for p in parts if p['mat'] == mat]
                if not q: continue
                s = np.cumsum([0] + [len(p['P']) for p in q]); J = lambda k: np.concatenate([p[k] for p in q]); W = np.zeros((s[-1], max(p['W'].shape[1] for p in q)), np.float32)
                for p, a in zip(q, s): W[a:a + len(p['P']), :p['W'].shape[1]] = p['W']
                j, w = four(W); P.append(dict(P=J('P'), N=J('N'), UV=J('UV'), C=np.round(J('C') * 64) / 64, J=j, WT=w, F=np.concatenate([p['F'] + a for p, a in zip(q, s)]), mat=mat))
            nodes[n + ('' if l == 0 else '_lod1')] = P
        r = dict(o['rig']); c = motion_cast.WALK[n]; r['rest'] = np.round(r['rest'], 4).tolist(); r['foot'] = {k: np.round(v, 4).tolist() for k, v in r['foot'].items()}; r['elbow'] = {k: np.round(v, 4).tolist() for k, v in r['elbow'].items()}; r.update(style=c.get('style', {}), tint=c.get('tint', (1, 1, 1)), look=c.get('look', (.2, .5, .1, .5))); rigs[n] = r
    raw = CA + 'walkers_raw.glb'; meshio.write_glb(raw, nodes, {k: dict(pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0, roughnessFactor=.5)) for k in ('person_skin', 'person_cloth', 'person_eye', 'person_hair')})
    small = CA + 'walkers.glb'; r = subprocess.run(['npx', 'gltf-transform', 'meshopt', raw, small, '--level', 'high', '--quantize-position', '13', '--quantize-normal', '8', '--quantize-texcoord', '14', '--quantize-color', '8', '--quantize-weight', '8'], cwd=R, capture_output=True, text=True); print(r.stdout[-300:], r.stderr[-600:])
    b = open(small, 'rb').read(); t = OUT + '.tmp'; json.dump(dict(format='glb', encoding='base64', rigs=rigs, room=room(), data=base64.b64encode(b).decode()), open(t, 'w'), separators=(',', ':')); os.replace(t, OUT); print('raw', os.path.getsize(raw) // 1000, 'kB, glb', len(b) // 1000, 'kB, walkers.json', os.path.getsize(OUT) // 1000, 'kB'); 
    for n in nodes: print(n, [len(p['F']) for p in nodes[n]], [len(p['P']) for p in nodes[n]])


if __name__ == '__main__': main()
