"""Contact sheets of finished walking figures with the page's textures: python3 motion_view.py NAME [side,front,half,rear] [speed] [phases] [lod]"""
import sys, cv2, numpy as np, motion, motion_build, motion_cast, view
def sheet(name, cams=('side', 'front'), speed=None, n=8, lod=0, w=300, h=620):
    o = motion_build.make(motion_cast.WALK[name]); S = motion.poses([dict(rig=o['rig'], style=o['style'], speed=speed or 1.2, seed=3, phases=n)])[0]; M = motion_build.meshes(o, lod); out = []
    for c in cams: out.append(np.hstack([motion.label(motion.draw(None, M, p, c, w, h), '%d %%' % round(p['phase'] * 100)) for p in S]))
    f = motion.OUT + f'{name}_{"_".join(cams)}.png'; cv2.imwrite(f, np.vstack(out)); print(f); return S
if __name__ == '__main__':
    a = sys.argv[1:]; sheet(a[0], tuple(a[1].split(',')) if len(a) > 1 else ('side', 'front'), float(a[2]) if len(a) > 2 else None, int(a[3]) if len(a) > 3 else 8, int(a[4]) if len(a) > 4 else 0)
