"""Joint angles of a walking figure over one double step beside the textbook curves for natural walking (after D. Winter, The biomechanics and
motor control of human gait, and J. Perry, Gait analysis; read off at a few points)."""
import numpy as np, cv2, motion
REF = dict(hip=[(0, 30), (.07, 28), (.2, 14), (.35, 0), (.5, -10), (.55, -10), (.62, -2), (.72, 17), (.85, 33), (.93, 33), (1, 30)], knee=[(0, 5), (.08, 14), (.15, 18), (.3, 9), (.4, 4), (.5, 9), (.6, 34), (.72, 61), (.85, 34), (.95, 4), (1, 5)], ankle=[(0, 0), (.06, -6), (.15, 1), (.3, 7), (.45, 11), (.52, 7), (.62, -17), (.7, -10), (.8, 0), (.9, 1), (1, 0)])


def angles(S):
    """hip (thigh against the upright pelvis), knee, ankle (+ = toes up) of the left leg, in degrees"""
    ix = motion.IX; o = []
    for s in S:
        p = np.array(s['p']).reshape(-1, 3); q = motion.Ro.from_quat(np.array(s['q']).reshape(-1, 4)); r = np.array(s['rest']).reshape(-1, 3); h, k, a = p[ix['thighL']], p[ix['shinL']], p[ix['footL']]; t, u = k - h, a - k; ang = lambda v: np.degrees(np.arctan2(v[2], -v[1])); t0, u0 = r[ix['shinL']] - r[ix['thighL']], r[ix['footL']] - r[ix['shinL']]; foot = q[ix['footL']].apply([0, 0, 1.]); fp = np.degrees(np.arctan2(foot[1], np.hypot(foot[0], foot[2])))
        cen = (p[ix['thighL']] + p[ix['thighR']]) / 2; o.append([ang(t) - ang(t0) + 9, np.degrees(np.arccos(np.clip(t @ u / np.linalg.norm(t) / np.linalg.norm(u), -1, 1))), fp - (ang(u) - ang(u0)) * -1 * -1, cen[1] * 100, cen[0] * 100, fp, a[1] * 100, (a[2] + s['root'][2]) * 100, (p[0][2] + s['root'][2]) * 100])
    return np.array(o)


def plot(g, speed, path, style=None, n=60):
    S = motion.cycle(g, speed, style, n); A = angles(S); x = np.arange(n) / n; W, H = 420, 300; I = []
    for j, (name, lo, hi, ref) in enumerate([('hip', -25, 45, 'hip'), ('knee', -5, 75, 'knee'), ('ankle', -30, 25, 'ankle'), ('height of hips cm', None, None, None), ('sideways cm', None, None, None), ('foot pitch', -75, 35, None), ('ankle height cm', 0, 30, None), ('ankle forward cm', None, None, None)]):
        im = np.full((H, W, 3), 250, np.uint8); y = A[:, j]; lo = y.min() - 1 if lo is None else lo; hi = y.max() + 1 if hi is None else hi; X = lambda t: 40 + t * (W - 50); Y = lambda v: H - 25 - (v - lo) / (hi - lo) * (H - 55); pts = lambda a, b: np.stack([X(np.asarray(a)), Y(np.asarray(b))], 1).astype(np.int32).reshape(-1, 1, 2)
        for v in np.linspace(lo, hi, 6): cv2.line(im, (40, int(Y(v))), (W - 10, int(Y(v))), (225, 225, 225), 1); cv2.putText(im, '%.0f' % v, (4, int(Y(v)) + 4), 0, .38, (90, 90, 90), 1, cv2.LINE_AA)
        for t in (.62,): cv2.line(im, (int(X(t)), 30), (int(X(t)), H - 25), (200, 220, 200), 1)
        if ref: import scipy.interpolate as si; r = np.array(REF[ref]); f = si.CubicSpline(r[:, 0], np.r_[r[:-1, 1], r[0, 1]], bc_type='periodic'); cv2.polylines(im, [pts(np.linspace(0, 1, 90), f(np.linspace(0, 1, 90)))], False, (60, 160, 60), 1, cv2.LINE_AA)
        cv2.polylines(im, [pts(x, y)], False, (40, 60, 200), 2, cv2.LINE_AA); cv2.putText(im, name, (44, 20), 0, .5, (0, 0, 0), 1, cv2.LINE_AA); I.append(im)
    v, L, T = S[0]['speed'], S[0]['L'], S[0]['T']; print(f'speed {v:.2f} m/s, step {L:.3f} m, double step {2 * L:.2f} m = {2 * L / g.stature:.2f} x height, cadence {120 / T:.0f} /min, hips up and down {np.ptp(A[:, 3]):.1f} cm, sideways {np.ptp(A[:, 4]):.1f} cm, knee max {A[:, 1].max():.0f}'); cv2.imwrite(path, np.vstack([np.hstack(I[:4]), np.hstack(I[4:])]))
