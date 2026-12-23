"""360 degree pictures of the assembled model with a magenta sky and cyan reversed faces, to look for holes.
   python3 pano.py OUT.jpg [--glb file] x,y,z[,az0,az1,el0,el1] ...      each view is one strip, 0 = north (-z), 90 = east (+x)"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, math, numpy as np
sys.path.insert(0, ROOT+'/build/arch'); from verify import load, W; from holes import water, scene; from view import RGB, MATS
from PIL import Image, ImageDraw
def main():
    a = sys.argv[1:]; glb = a[a.index('--glb')+1] if '--glb' in a else W+'build/arch/v3/arch_raw.glb'; vs = [v for v in a[1:] if v[0] in '-0123456789' and ',' in v]
    G = load(glb); w = water(); T = np.concatenate([g[2] for g in G]+[w]); m = np.concatenate([np.full(len(g[2]), MATS.index(g[1]) if g[1] in MATS else 20) for g in G]+[np.full(len(w), 5)]); s = scene(T); C = np.array(RGB)[:20]; C = np.concatenate([C, [(1, 0, 0)]]) if len(C) < 21 else C; ims = []
    N = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); WW = 1800
    for v in vs:
        q = [float(x) for x in v.split(',')]; e = q[:3]; a0, a1, e0, e1 = q[3:7] if len(q) > 6 else (0, 360, -35, 40); da = (a1-a0)/WW; HH = int((e1-e0)/da); az = np.radians(a0+(np.arange(WW)+.5)*da); el = np.radians(e1-(np.arange(HH)+.5)*da)
        D = np.stack([np.cos(el)[:, None]*np.sin(az)[None], np.repeat(np.sin(el)[:, None], WW, 1), -np.cos(el)[:, None]*np.cos(az)[None]], 2).astype(np.float32).reshape(-1, 3)
        h = s.run(np.repeat(np.array(e, np.float32)[None], len(D), 0), D); k = h >= 0; c = np.empty((len(D), 3)); c[:] = (1, 0, 1); n = N[h[k]]; f = (n*D[k]).sum(1); lit = .55+.3*n[:, 1]*np.sign(-f)+.35*np.abs(f); c[k] = np.where((f > 1e-4)[:, None], (0, 1, 1), np.clip(C[m[h[k]]]*lit[:, None]*1.5, 0, 1)); im = Image.fromarray((c.reshape(HH, WW, 3)**(1/2.2)*255).astype(np.uint8)); d = ImageDraw.Draw(im)
        for g in range(int(a0//10+1)*10, int(a1), 10 if a1-a0 <= 120 else 30): d.text(((g-a0)/da, 2), str(g), fill=(0, 0, 0))
        d.text((4, HH-14), v, fill=(255, 255, 255)); ims.append(im)
    S = Image.new('RGB', (WW, sum(i.height+4 for i in ims))); y = 0
    for i in ims: S.paste(i, (0, y)); y += i.height+4
    S.save(a[0], quality=88); print(a[0], S.size)
if __name__ == '__main__': main()
