"""Fast preview of the architecture without Blender: numba z-buffer raster, sky light with ambient occlusion, optional sun shadow.
usage: python3 view.py [--sec sec_cz,sec_ends,...|all|old] [--fresh] --cam NAME[,NAME...] [--w 720] [--ref] [--sun az,el] [--out DIR]
  cameras: v3/cams.json {name: {eye:[x,y,z], yaw, pitch, roll (degrees; yaw 0 = towards -z, + = to the right), f, W, H, ref}}  f in pixels of the W x H picture
  or --eye x,y,z --look x,y,z --fov deg --size WxH
  --ref puts the photo beside the render. Back faces show magenta. Geometry is cached in v3/cache_<sec>.npz until a source file is newer."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, json, math, time, importlib, numpy as np, numba as nb
HERE = ROOT+'/build/arch/'; sys.path.insert(0, HERE); V3 = HERE+'v3/'; os.makedirs(V3, exist_ok=True)
MATS = ['plaster_yellow', 'stone_light', 'stone_grey', 'granite', 'cobble', 'tile_blue', 'iron_black', 'iron_green', 'copper_dark', 'roof_zinc', 'glass_window', 'wood_door', 'flood_body', 'flood_lens', 'brass', 'wood_white', 'tile_dark', 'tile_cream', 'glass_lamp', 'plaster_cream']
RGB = np.array([(.70, .43, .10), (.60, .55, .47), (.36, .33, .29), (.42, .38, .34), (.25, .24, .23), (.25, .5, .62), (.03, .03, .033), (.02, .13, .1), (.075, .06, .055), (.25, .28, .3), (.12, .11, .14), (.14, .08, .04), (.03, .03, .03), (1, .95, .85), (.6, .42, .12), (.75, .78, .8), (.03, .07, .07), (.72, .63, .36), (1, .9, .7), (.74, .66, .47), (1, 0, 1)])

def arrays(objs):
    from geo import loop_normals
    P = []; N = []; M = []
    for o in objs:
        ps = o.p
        if not ps: continue
        nv = np.cumsum([0]+[len(p['V']) for p in ps]); V = np.concatenate([p['V'] for p in ps]); W = np.concatenate([p['W'] for p in ps]); F = np.concatenate([p['F'] for p in ps])
        L = np.concatenate([p['L']+nv[i] for i, p in enumerate(ps)]).astype(np.int64); sz = np.concatenate([p['sz'] for p in ps]).astype(np.int64); fs = np.concatenate([[0], np.cumsum(sz)[:-1]]).astype(np.int64)
        ca = np.concatenate([np.full(len(p['sz']), math.cos(math.radians(p['ang']))) for p in ps]); mi = np.concatenate([np.full(len(p['sz']), MATS.index(p['mat']) if p['mat'] in MATS else len(MATS)) for p in ps])
        n = loop_normals(V, L, fs, sz, ca); f = F[L]; nw = n[:, :1]*f[:, 0:3]+n[:, 1:2]*f[:, 3:6]+n[:, 2:]*f[:, 6:9]
        k = sz-2; a = np.repeat(fs, k); j = np.concatenate([np.arange(1, q+1) for q in k]) if len(k) < 5e6 else None
        T = np.stack([a, a+j, a+j+1], 1); P.append(W[L[T]].astype(np.float32)); N.append(nw[T].astype(np.float32)); M.append(np.repeat(mi, k).astype(np.int16))
    return np.concatenate(P), np.concatenate(N), np.concatenate(M)

def load(sec, fresh=False):
    src = [HERE+f for f in ('common.py', 'geo.py', 'parts.py', sec+'.py', sec+'2.py') if os.path.exists(HERE+f)]; c = V3+'cache_%s.npz' % sec
    if not fresh and os.path.exists(c) and os.path.getmtime(c) > max(os.path.getmtime(s) for s in src): d = np.load(c); return d['P'], d['N'], d['M']
    import common
    for o in common.O.values(): o.p.clear()
    old = dict(old_ends=[common.ends], old_fr=[common.francsek, common.terrace], old_cz=[common.czigler, common.cascade, common.ground])
    if sec in old: [f() for f in old[sec]]
    else: importlib.import_module(sec).build()
    P, N, M = arrays(common.O.values()); np.savez(c, P=P, N=N, M=M)
    for o in common.O.values(): o.p.clear()
    return P, N, M

@nb.njit(cache=True)
def clipnear(P, N, M, zn):
    cnt = 0
    for t in range(len(P)):
        c = (P[t, 0, 2] > zn)+0+(P[t, 1, 2] > zn)+(P[t, 2, 2] > zn)
        if c == 3: cnt += 1
        elif c > 0: cnt += 2
    A = np.zeros((cnt, 3, 3), np.float32); B = np.zeros((cnt, 3, 3), np.float32); C = np.zeros(cnt, np.int32); k = 0
    for t in range(len(P)):
        c = (P[t, 0, 2] > zn)+0+(P[t, 1, 2] > zn)+(P[t, 2, 2] > zn)
        if c == 3: A[k] = P[t]; B[k] = N[t]; C[k] = M[t]; k += 1
        elif c > 0:
            q = np.zeros((4, 3), np.float32); r = np.zeros((4, 3), np.float32); m = 0
            for i in range(3):
                a = P[t, i]; b = P[t, (i+1) % 3]; na = N[t, i]; n2 = N[t, (i+1) % 3]
                if a[2] > zn: q[m] = a; r[m] = na; m += 1
                if (a[2] > zn) != (b[2] > zn): s = (zn-a[2])/(b[2]-a[2]); q[m] = a+(b-a)*s; r[m] = na+(n2-na)*s; m += 1
            for i in range(1, m-1):
                A[k, 0] = q[0]; A[k, 1] = q[i]; A[k, 2] = q[i+1]; B[k, 0] = r[0]; B[k, 1] = r[i]; B[k, 2] = r[i+1]; C[k] = M[t]; k += 1
    return A[:k], B[:k], C[:k]

@nb.njit(cache=True, fastmath=True)
def raster(P, N, M, W, H, f, cx, cy, Z, Nb, Mb):
    """P in camera space (x right, y up, z forward)"""
    for t in range(len(P)):
        z0, z1, z2 = P[t, 0, 2], P[t, 1, 2], P[t, 2, 2]
        x0 = cx+f*P[t, 0, 0]/z0; y0 = cy-f*P[t, 0, 1]/z0; x1 = cx+f*P[t, 1, 0]/z1; y1 = cy-f*P[t, 1, 1]/z1; x2 = cx+f*P[t, 2, 0]/z2; y2 = cy-f*P[t, 2, 1]/z2
        xa = max(int(min(x0, x1, x2)), 0); xb = min(int(max(x0, x1, x2))+1, W-1); ya = max(int(min(y0, y1, y2)), 0); yb = min(int(max(y0, y1, y2))+1, H-1)
        if xa > xb or ya > yb: continue
        A = (x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(A) < 1e-9: continue
        back = A > 0            # y runs down: front faces have negative area
        iA = 1/A; i0 = 1/z0; i1 = 1/z1; i2 = 1/z2
        for y in range(ya, yb+1):
            Y = y+.5
            for x in range(xa, xb+1):
                X = x+.5
                w0 = ((x1-X)*(y2-Y)-(x2-X)*(y1-Y))*iA; w1 = ((x2-X)*(y0-Y)-(x0-X)*(y2-Y))*iA; w2 = 1-w0-w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6: continue
                iz = w0*i0+w1*i1+w2*i2
                if iz > Z[y, x]:
                    Z[y, x] = iz; Mb[y, x] = 20 if back else M[t]; a = w0*i0/iz; b = w1*i1/iz; c = w2*i2/iz
                    for k in range(3): Nb[y, x, k] = a*N[t, 0, k]+b*N[t, 1, k]+c*N[t, 2, k]

@nb.njit(cache=True, fastmath=True)
def shadowmap(P, S, W):
    for t in range(len(P)):
        x0, y0, z0 = P[t, 0]; x1, y1, z1 = P[t, 1]; x2, y2, z2 = P[t, 2]; A = (x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if abs(A) < 1e-9: continue
        for y in range(max(int(min(y0, y1, y2)), 0), min(int(max(y0, y1, y2))+1, W-1)+1):
            for x in range(max(int(min(x0, x1, x2)), 0), min(int(max(x0, x1, x2))+1, W-1)+1):
                w0 = ((x1-x-.5)*(y2-y-.5)-(x2-x-.5)*(y1-y-.5))/A; w1 = ((x2-x-.5)*(y0-y-.5)-(x0-x-.5)*(y2-y-.5))/A; w2 = 1-w0-w1
                if w0 < -1e-6 or w1 < -1e-6 or w2 < -1e-6: continue
                z = w0*z0+w1*z1+w2*z2
                if z > S[y, x]: S[y, x] = z

@nb.njit(cache=True, fastmath=True, parallel=False)
def ao(Z, Nc, W, H, f, cx, cy, rad, seed):
    O = np.ones((H, W), np.float32)
    for y in range(H):
        for x in range(W):
            if Z[y, x] <= 0: continue
            z = 1/Z[y, x]; px = (x+.5-cx)*z/f; py = -(y+.5-cy)*z/f; nx, ny, nz = Nc[y, x]; h = ((x*7+y*13) % 16)/16.; s = 0.
            R = min(f*rad/z, 90.)
            if R < 1.5: R = 1.5
            for k in range(14):
                a = 2.39996*k+h*6.2832; r = R*(k+.5+h*.5)/14.5; X = int(x+r*math.cos(a)); Y = int(y+r*math.sin(a))
                if X < 0 or Y < 0 or X >= W or Y >= H or Z[Y, X] <= 0: continue
                q = 1/Z[Y, X]; vx = (X+.5-cx)*q/f-px; vy = -(Y+.5-cy)*q/f-py; vz = q-z; d2 = vx*vx+vy*vy+vz*vz
                if d2 > 4*rad*rad or d2 < 1e-9: continue
                d = math.sqrt(d2); c = (vx*nx+vy*ny+vz*nz)/d-.08
                if c > 0: s += c*(1-d2/(4*rad*rad))
            O[y, x] = max(0., 1-s/14*2.6)
    return O

def camera(c):
    e = np.array(c['eye'], float); y = math.radians(c['yaw']); p = math.radians(c['pitch']); r = math.radians(c.get('roll', 0))
    F = np.array([math.sin(y)*math.cos(p), math.sin(p), -math.cos(y)*math.cos(p)]); R = np.array([math.cos(y), 0, math.sin(y)]); U = np.cross(R, F)
    R2 = R*math.cos(r)+U*math.sin(r); U2 = U*math.cos(r)-R*math.sin(r); return e, np.stack([R2, U2, F])

def render(geo, c, w=720, ss=2, sun=None, sky=(.80, .83, .88)):
    P, N, M = geo; k = w*ss/c['W']; W = int(round(c['W']*k)); H = int(round(c['H']*k)); f = c['f']*k; cx = c.get('cx', c['W']/2)*k; cy = c.get('cy', c['H']/2)*k
    e, R = camera(c); C = ((P-e.astype(np.float32))@R.T.astype(np.float32)); 
    # frustum cull
    zz = C[:, :, 2]; lim = 1.05*max(W/2, H/2)/f*1.6
    xl = np.maximum(zz.max(1), .05)*(W/f)+2; keep = (zz.max(1) > .05) & (C[:, :, 0].min(1) < xl) & (C[:, :, 0].max(1) > -xl) ; C = C[keep]
    A, B, D = clipnear(C, N[keep], M[keep].astype(np.int32), .05)
    Z = np.zeros((H, W), np.float32); Nb = np.zeros((H, W, 3), np.float32); Mb = np.full((H, W), -1, np.int32); raster(A, B, D, W, H, f, cx, cy, Z, Nb, Mb)
    n = Nb/np.maximum(np.linalg.norm(Nb, axis=2, keepdims=True), 1e-6); nc = n@R.T.astype(np.float32); m = Mb >= 0
    O = np.minimum(ao(Z, nc, W, H, f, cx, cy, .45, 0), .35+.65*ao(Z, nc, W, H, f, cx, cy, 2.2, 0))
    # blur the ao a little
    K = 3; pad = np.pad(O, K, mode='edge'); cs = pad.cumsum(0).cumsum(1); cs = np.pad(cs, ((1, 0), (1, 0))); s = 2*K+1; Ob = (cs[s:, s:]-cs[:-s, s:]-cs[s:, :-s]+cs[:-s, :-s])/s**2; O = .5*O+.5*Ob[:H, :W]
    amb = (.62+.38*n[:, :, 1])*O; L = np.array([.35, .75, .56]); L = L/np.linalg.norm(L)
    if sun is not None:
        az, el = map(math.radians, sun); L = np.array([math.sin(az)*math.cos(el), math.sin(el), -math.cos(az)*math.cos(el)]); t = np.cross([0, 1, 0], L); t /= np.linalg.norm(t); u = np.cross(L, t); S0 = np.stack([t, u, L]); SW = 4096
        q = P.reshape(-1, 3)@S0.T.astype(np.float32); mn = q.min(0); mx = q.max(0); sc = (SW-2)/max(mx[0]-mn[0], mx[1]-mn[1]); q = np.stack([(q[:, 0]-mn[0])*sc, (q[:, 1]-mn[1])*sc, q[:, 2]], 1).reshape(-1, 3, 3).astype(np.float32); S = np.full((SW, SW), -1e9, np.float32); shadowmap(q, S, SW)
        yy, xx = np.mgrid[0:H, 0:W]; z = 1/np.maximum(Z, 1e-6); pc = np.stack([(xx+.5-cx)*z/f, -(yy+.5-cy)*z/f, z], 2); pw = pc@R+e+n*.03; a = pw@S0.T; ix = np.clip((a[:, :, 0]-mn[0])*sc, 0, SW-1).astype(int); iy = np.clip((a[:, :, 1]-mn[1])*sc, 0, SW-1).astype(int); lit = (S[iy, ix] < a[:, :, 2]+.05)
        dif = np.maximum(n@L, 0)*lit*1.5; amb = amb*.75
    else: dif = np.maximum(n@L, 0)*.45*(.4+.6*O)
    col = RGB[np.clip(Mb, 0, 20)]*(amb+dif)[:, :, None]*1.15
    col[Mb == 13] = (1, .95, .8); g = np.array(sky)
    col = np.where(m[:, :, None], col, g*(1-.12*np.linspace(0, 1, H)[:, None, None])); col = col.reshape(H//ss, ss, W//ss, ss, 3).mean((1, 3)) if H % ss == 0 and W % ss == 0 else col[:H//ss*ss, :W//ss*ss].reshape(H//ss, ss, W//ss, ss, 3).mean((1, 3))
    return (np.clip(col, 0, 1)**(1/2.2)*255).astype(np.uint8), Z[::ss, ::ss][:H//ss, :W//ss], Mb[::ss, ::ss][:H//ss, :W//ss]

if __name__ == '__main__':
    from PIL import Image, ImageOps
    a = sys.argv; g = lambda k, d=None: a[a.index(k)+1] if k in a else d
    secs = g('--sec', 'all'); secs = [('sec_cz' if os.path.exists(HERE+'sec_cz.py') else 'old_cz'), ('sec_ends' if os.path.exists(HERE+'sec_ends.py') else 'old_ends'), ('sec_fr' if os.path.exists(HERE+'sec_fr.py') else 'old_fr')] if secs == 'all' else ['old_cz', 'old_ends', 'old_fr'] if secs == 'old' else secs.split(',')
    t = time.time(); G = [load(s, '--fresh' in a) for s in secs]; G = tuple(np.concatenate([q[i] for q in G]) for i in range(3)); print('geometry %d tris %.1fs' % (len(G[0]), time.time()-t))
    out = g('--out', '/tmp/view'); os.makedirs(out, exist_ok=True); w = int(g('--w', 720)); sun = [float(v) for v in g('--sun').split(',')] if '--sun' in a else None
    if '--eye' in a:
        e = [float(v) for v in g('--eye').split(',')]; l = [float(v) for v in g('--look').split(',')]; d = np.array(l)-e; W, H = map(int, g('--size', '960x640').split('x'))
        cams = {g('--name', 'view'): dict(eye=e, yaw=math.degrees(math.atan2(d[0], -d[2])), pitch=math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), roll=0, f=W/2/math.tan(math.radians(float(g('--fov', 70))/2)), W=W, H=H)}
    else: C = json.load(open(V3+'cams.json')); cams = {n: C[n] for n in g('--cam').split(',')}
    for n, c in cams.items():
        t = time.time(); im, _, _ = render(G, c, w, sun=sun); im = Image.fromarray(im)
        if '--ref' in a and c.get('ref'):
            r = ImageOps.exif_transpose(Image.open(ROOT+'/photos/%s.jpg' % c['ref'])).resize(im.size, Image.LANCZOS); s = Image.new('RGB', (im.width*2+6, im.height)); s.paste(r, (0, 0)); s.paste(im, (im.width+6, 0)); im = s
        im.save('%s/%s.jpg' % (out, n), quality=90); print(n, '%s/%s.jpg' % (out, n), im.size, '%.1fs' % (time.time()-t))
