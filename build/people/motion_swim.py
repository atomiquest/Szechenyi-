"""Pictures of the swimmers with the page's textures and a flat surface: python3 motion_swim.py NAME [cams] [phases] [times,of,a,stop]
cams: side, front, half, top, back, under"""
import sys, cv2, numpy as np, motion, motion_build, motion_cast, view
CAM = dict(side=(3.4, .35, .05), front=(0, .45, 3.6), half=(2.0, .75, 2.6), top=(.01, 3.6, -.02), back=(1.7, 1.0, -2.8), other=(-3.4, .35, .05), low=(1.6, .12, 2.2))
def water(a=.25):
    n = 24; gx, gz = np.meshgrid(np.linspace(-3, 3, n + 1), np.linspace(-3, 3, n + 1)); i = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel(); return dict(V=np.stack([gx, 0 * gx, gz], -1).reshape(-1, 3), F=np.concatenate([np.stack([i, i + n + 1, i + 1], 1), np.stack([i + 1, i + n + 1, i + n + 2], 1)]), albedo=(.20, .34, .36), rough=.2, kind='water')
def draw(M, p, cam, w, h, wet=True, fov=22):
    q = []
    for m in M: V, N = motion.bend(m['P'], m['W'], p['rest'], p['q'], p['p'], m['N']); q.append({**m, 'V': V, 'N': N})
    if wet: q.append(water())
    return view.render(q, CAM[cam], (0, -.02, -.02), fov, w, h, key=(.5, .75, .5), ao=4)
def sheet(name, cams, n=8, times=None, wet=True, w=380, h=280, lod=0, fov=float(__import__("os").environ.get("FOV", 16))):
    o = motion_build.make(motion_cast.WALK[name]); sp = dict(swim1=.62, swim2=.92, swim3=.55)[name]; job = dict(rig=o['rig'], style=o['style'], speed=sp, seed=3); job.update(dict(times=times, stop=times[-1] * .3) if times else dict(phases=n)); S = motion.poses([job])[0]; M = motion_build.meshes(o, lod); rows = []
    for c in cams:
        I = [motion.label(draw(M, p, c, w, h, wet, fov), ('%d %%' % round(p['phase'] * 100)) if 'phase' in p else '%.1f %s' % (p['t'], p['kind'])) for p in S]
        while len(I) % 4: I.append(np.zeros_like(I[0]))
        rows += [np.hstack(I[i:i + 4]) for i in range(0, len(I), 4)]
    f = motion.OUT + f'{name}_{"_".join(cams)}{"" if wet else "_dry"}{"_t" if times else ""}.png'; cv2.imwrite(f, np.vstack(rows)); print(f)
if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if x != 'dry']; sheet(a[0], a[1].split(',') if len(a) > 1 else ['side', 'half'], int(a[2]) if len(a) > 2 else 8, [float(x) for x in a[3].split(',')] if len(a) > 3 else None, 'dry' not in sys.argv)
