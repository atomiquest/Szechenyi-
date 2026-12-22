"""Posing: joint rotations are given about the world axes of the rest pose (x: figure's left, y: up, z: forward).
Arms and legs can be placed with two-bone IK. Skinning blends dual quaternions with a share of plain linear blending."""
import numpy as np
from scipy.spatial.transform import Rotation as Ro
N_ = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-12)
E_ = lambda x=0, y=0, z=0: Ro.from_euler('yxz', [y, x, z], degrees=True)       # turn (y), nod (x), tilt (z)


def frame(d, h):
    """right-handed frame with first axis d and third axis close to h"""
    d = N_(d); h = np.asarray(h, float) - d * np.dot(h, d); h = N_(h); return np.stack([d, np.cross(h, d), h], 1)


def twist(R, axis):
    """part of the rotation R about axis (R = swing * twist)"""
    q = R.as_quat(); a = N_(axis); p = np.dot(q[:3], a); t = np.array([*(a * p), q[3]]); n = np.linalg.norm(t); return Ro.from_quat(t / n) if n > 1e-9 else Ro.identity()


def part(R, f): return Ro.from_rotvec(R.as_rotvec() * f)


class Pose:
    def __init__(s, rig, V):
        s.rig = rig; s.h, s.t = rig.rest(V); s.loc = {}; s.glob = {}; s.shift = np.zeros(3); s.ix = rig.ix

    def J(s, n): return s.h[s.ix[n]]

    def solve(s):
        n = len(s.rig.names); s.R = [None] * n; s.p = np.zeros((n, 3))
        for i, name in enumerate(s.rig.names):
            q = s.rig.par[i]
            if q < 0: s.R[i] = s.glob.get(name, Ro.identity()) * s.loc.get(name, Ro.identity()); s.p[i] = s.h[i] + s.shift; continue
            s.p[i] = s.R[q].apply(s.h[i] - s.h[q]) + s.p[q]; s.R[i] = s.glob[name] if name in s.glob else s.R[q] * s.loc.get(name, Ro.identity())
        return s

    # ---- helpers
    def spine(s, bend=0, side=0, turn=0):
        for b, w in (('spine05', .10), ('spine04', .22), ('spine03', .26), ('spine02', .22), ('spine01', .20)): s.loc[b] = E_(bend * w, turn * w, side * w)
        return s

    def head(s, turn=0, nod=0, tilt=0, neck=.5):
        for b, w in (('neck01', neck * .34), ('neck02', neck * .33), ('neck03', neck * .33), ('head', 1 - neck)): s.loc[b] = E_(nod * w, turn * w, tilt * w)
        return s

    def shoulders(s, up=(0, 0), fwd=(0, 0)):
        for i, sd in enumerate('LR'): k = 1 if sd == 'L' else -1; s.loc['clavicle.' + sd] = E_(0, -fwd[i] * k, up[i] * k)
        return s

    def arm(s, sd, W, pole, fingers=None, palm=None, roll=.45):
        """wrist to W (posed space), elbow towards pole; fingers: pointing direction of the hand, palm: direction the palm faces"""
        s.solve(); n = lambda b: b + '.' + sd; S, E, Wr = s.J(n('upperarm01')), s.J(n('lowerarm01')), s.J(n('wrist')); a, b = E - S, Wr - E; la, lb = np.linalg.norm(a), np.linalg.norm(b)
        P = s.p[s.ix[n('upperarm01')]]; d = np.asarray(W, float) - P; L = np.linalg.norm(d); L2 = np.clip(L, abs(la - lb) * 1.05 + .01, (la + lb) * .992); u = d / L; W = P + u * L2
        x = (la * la - lb * lb + L2 * L2) / (2 * L2); r = np.sqrt(max(la * la - x * x, 0)); q = np.asarray(pole, float); q = N_(q - u * np.dot(q, u)); El = P + u * x + q * r
        hr = np.cross(a, b); hr = N_(hr) if np.linalg.norm(hr) > .02 * la * lb else N_(np.cross(a, [0, 0, 1.])); hp = np.cross(El - P, W - El); hp = N_(hp) if np.linalg.norm(hp) > 1e-5 else N_(np.cross(q, u))
        Ru = Ro.from_matrix(frame(El - P, hp) @ frame(a, hr).T); Rl = Ro.from_matrix(frame(W - El, hp) @ frame(b, hr).T)
        par = s.R[s.ix[n('shoulder01')]]; rel = par.inv() * Ru; tw = twist(rel, a); s.glob[n('upperarm01')] = par * (rel * tw.inv()) * part(tw, roll); s.glob[n('upperarm02')] = Ru; s.glob[n('lowerarm01')] = Rl
        K = s.J(n('finger3-1')) - Wr; pn = np.cross(s.J(n('finger2-1')) - Wr, s.J(n('finger5-1')) - Wr) * (-1 if sd == 'L' else 1)      # rest pose: out of the palm
        if fingers is not None:
            Rh = Ro.from_matrix(frame(fingers, palm) @ frame(K, pn).T); rel = Rl.inv() * Rh; tw = twist(rel, b); s.glob[n('lowerarm02')] = Rl * part(tw, .62); s.glob[n('wrist')] = Rh
        s.palm = pn; s.solve(); return s

    def fingers(s, sd, curl=20, spread=0, thumb=10, each=None):
        """curl in degrees per joint; each: four factors index..little"""
        n = lambda b: b + '.' + sd; Wr = s.J(n('wrist')); pn = N_(np.cross(s.J(n('finger2-1')) - Wr, s.J(n('finger5-1')) - Wr) * (-1 if sd == 'L' else 1)); each = each or (1, 1.05, 1.1, 1.2)
        for f in range(2, 6):
            d = N_(s.J(n(f'finger{f}-2')) - s.J(n(f'finger{f}-1'))); ax = N_(np.cross(d, pn))
            for j, w in ((1, .8), (2, 1.1), (3, .7)): s.loc[n(f'finger{f}-{j}')] = Ro.from_rotvec(ax * np.radians(curl * each[f - 2] * w)) * (Ro.from_rotvec(pn * np.radians(spread * (f - 3.4) * (1 if sd == 'R' else -1))) if j == 1 else Ro.identity())
        d = N_(s.J(n('finger1-2')) - s.J(n('finger1-1'))); ax = N_(np.cross(d, N_(s.J(n('finger3-1')) - Wr) * .0 + pn))
        for j, w in ((1, .5), (2, .8), (3, 1.)): s.loc[n(f'finger1-{j}')] = Ro.from_rotvec(ax * np.radians(thumb * w))
        return s

    def leg(s, sd, A, pole, foot=None):
        s.solve(); n = lambda b: b + '.' + sd; H, K, An = s.J(n('upperleg01')), s.J(n('lowerleg01')), s.J(n('foot')); a, b = K - H, An - K; la, lb = np.linalg.norm(a), np.linalg.norm(b); P = s.p[s.ix[n('upperleg01')]]
        d = np.asarray(A, float) - P; L = np.linalg.norm(d); L2 = min(L, (la + lb) * .996); u = d / L; A = P + u * L2; x = (la * la - lb * lb + L2 * L2) / (2 * L2); r = np.sqrt(max(la * la - x * x, 0)); q = np.asarray(pole, float); q = N_(q - u * np.dot(q, u)); Kn = P + u * x + q * r
        side = np.array([1., 0, 0]); hp = np.cross(Kn - P, A - Kn); hp = N_(hp) if np.linalg.norm(hp) > 1e-4 else side; hp = hp if np.dot(hp, np.cross(q, u) * -1) > -2 else -hp; hr = side; hp = hp * np.sign(np.dot(hp, np.cross(u, q)) or 1); hr = N_(np.cross(N_(An - H), [0, 0, 1.]))
        Ru = Ro.from_matrix(frame(Kn - P, hp) @ frame(a, hr).T); Rl = Ro.from_matrix(frame(A - Kn, hp) @ frame(b, hr).T); par = s.R[s.ix[n('pelvis')]]; rel = par.inv() * Ru; tw = twist(rel, a); s.glob[n('upperleg01')] = par * (rel * tw.inv()) * part(tw, .5); s.glob[n('upperleg02')] = Ru; s.glob[n('lowerleg01')] = Rl; s.glob[n('foot')] = foot if foot is not None else s.R[0]
        s.solve(); return s

    # ---- skinning
    def skin(s, V, W, dq=.65):
        """V (n,3) in the rest pose with bone weights W (n,bones)"""
        s.solve(); R = np.stack([r.as_matrix() for r in s.R]); T = s.p - np.einsum('bij,bj->bi', R, s.h)
        lb = np.einsum('nb,bij->nij', W, R); L = np.einsum('nij,nj->ni', lb, V) + W @ T
        q = np.stack([r.as_quat() for r in s.R])[:, [3, 0, 1, 2]]; t = np.concatenate([np.zeros((len(T), 1)), T], 1); d = .5 * qm(t, q); sg = np.sign(q @ q.T); sg[sg == 0] = 1; dom = W.argmax(1); w = W * sg[dom]; r_, d_ = w @ q, w @ d; n = np.linalg.norm(r_, axis=1, keepdims=True); r_ /= n; d_ /= n
        D = qrot(r_, V) + 2 * qm(d_, r_ * [1, -1, -1, -1])[:, 1:]; return L * (1 - dq) + D * dq


def qm(a, b): return np.stack([a[:, 0] * b[:, 0] - (a[:, 1:] * b[:, 1:]).sum(1), *(a[:, :1] * b[:, 1:] + b[:, :1] * a[:, 1:] + np.cross(a[:, 1:], b[:, 1:])).T], 1)
def qrot(q, v): u = q[:, 1:]; t = 2 * np.cross(u, v); return v + q[:, :1] * t + np.cross(u, t)
