"""tl.py - python side of the texture toolkit: bindings to libtex.so, spectral noise, saving of PBR sets.
Conventions: arrays are [row, col], row 0 = TOP of the tile (v = 1). Heights in metres. Albedo linear RGB."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import ctypes as C, numpy as np, cv2, os, subprocess
import scipy.fft as sf
HERE=os.path.dirname(os.path.abspath(__file__)); OUT=ROOT+'/site/tex'
so=os.path.join(HERE,'libtex.so'); src=os.path.join(HERE,'texlib.c')
if not os.path.exists(so) or os.path.getmtime(so)<os.path.getmtime(src):
    subprocess.check_call(['gcc','-O3','-march=native','-ffast-math','-fopenmp','-shared','-fPIC',src,'-o',so,'-lm'])
L=C.CDLL(so)
fp=C.POINTER(C.c_float); ip=C.POINTER(C.c_int)
def P(a): return None if a is None else a.ctypes.data_as(fp)
def F(a): return np.ascontiguousarray(a,dtype=np.float32)
f_=C.c_float
def fbm(N,fx,fy=None,oct=5,gain=.5,seed=0,mode=0,wx=None,wy=None):
    """tileable gradient-noise fBm, wx/wy = warp in tile fractions"""
    o=np.empty((N,N),np.float32); fy=fy or fx
    if wx is not None: wx,wy=F(wx),F(wy)
    L.fbm(P(o),N,N,int(fx),int(fy),oct,f_(gain),seed,mode,P(wx),P(wy)); return o
def voronoi(N,nx,ny=None,jit=1.,seed=0,wx=None,wy=None):
    """returns F1,F2,edge(px),id"""
    a=[np.empty((N,N),np.float32) for _ in range(4)]; ny=ny or nx
    if wx is not None: wx,wy=F(wx),F(wy)
    L.voronoi(P(a[0]),P(a[1]),P(a[2]),P(a[3]),N,N,int(nx),int(ny),f_(jit),seed,P(wx),P(wy)); return a
def quads(N,q,rad,wx=None,wy=None,margin=20):
    q=F(q).reshape(-1,8); rad=F(np.broadcast_to(rad,(len(q),)))
    s,u,v=[np.zeros((N,N),np.float32) for _ in range(3)]; i=np.empty((N,N),np.int32)
    if wx is not None: wx,wy=F(wx),F(wy)
    L.quads(P(s),i.ctypes.data_as(ip),P(u),P(v),N,N,len(q),P(q),P(rad),P(wx),P(wy),f_(margin)); return s,i,u,v
def capsules(out,x0,y0,x1,y1,r0,r1,a0,a1,mode=1,pw=2.):
    n=len(x0); A=[F(np.broadcast_to(z,(n,))) for z in (x0,y0,x1,y1,r0,r1,a0,a1)]
    L.capsules(P(out),out.shape[1],out.shape[0],n,*[P(a) for a in A],mode,f_(pw)); return out
def ellipses(out,x,y,a,b,th,amp,mode=1,pw=1.,rough=0.,seed=1):
    n=len(x); A=[F(np.broadcast_to(z,(n,))) for z in (x,y,a,b,th,amp)]
    L.ellipses(P(out),out.shape[1],out.shape[0],n,*[P(z) for z in A],mode,f_(pw),f_(rough),seed); return out
def strokes(h,cx,cy,R,a0,da,w,alpha,lines=30,seed=1):
    n=len(cx); A=[F(np.broadcast_to(z,(n,))) for z in (cx,cy,R,a0,da,w,alpha)]
    L.strokes(P(h),h.shape[1],h.shape[0],n,*[P(a) for a in A],f_(lines),seed); return h
def hbao(hpx,radius,dirs=10,steps=8,bias=0.02):
    h=F(hpx); o=np.empty_like(h); L.hbao(P(o),P(h),h.shape[1],h.shape[0],dirs,steps,f_(radius),f_(bias)); return o
def blur(a,sx,sy=None):
    """gaussian blur with wrap-around (sigma px)"""
    sy=sx if sy is None else sy
    H,W=a.shape[:2]; ky=np.fft.fftfreq(H)[:,None]; kx=np.fft.rfftfreq(W)[None]
    G=np.exp(-2*np.pi**2*((kx*sx)**2+(ky*sy)**2)).astype(np.float32)
    if a.ndim==3: return np.stack([blur(a[...,c],sx,sy) for c in range(a.shape[2])],-1)
    return sf.irfft2(sf.rfft2(a.astype(np.float32),workers=2)*G,s=(H,W),workers=2).astype(np.float32)
def spec(N,beta=2.,lo=1,hi=1e9,ax=1.,ay=1.,seed=0):
    """random-phase noise with amplitude ~ k^-beta/2.. power k^-beta, between lo and hi cycles per tile; ax,ay stretch. unit std"""
    r=np.random.default_rng(seed); ky=np.fft.fftfreq(N,1/N)[:,None]; kx=np.fft.rfftfreq(N,1/N)[None]
    k=np.sqrt((kx*ax)**2+(ky*ay)**2); k[0,0]=1
    A=k**(-beta/2)*(1/(1+(lo/k)**6))*np.exp(-(k/hi)**2); A[0,0]=0
    S=(r.standard_normal(A.shape)+1j*r.standard_normal(A.shape))*A
    o=sf.irfft2(S,s=(N,N),workers=2); return ((o-o.mean())/o.std()).astype(np.float32)
def ss(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def mix(a,b,t):
    if getattr(a,'ndim',0)==3 or getattr(b,'ndim',0)==3 or (np.ndim(a)==1): t=t[...,None]
    return a*(1-t)+b*t
def norm(a,p=.5):
    lo,hi=np.percentile(a[::4,::4],[p,100-p]); return np.clip((a-lo)/(hi-lo),0,1)
def rgb(*c): return np.array(c,np.float32)
def s2l(c): c=np.asarray(c,np.float32)/255; return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4).astype(np.float32)
def l2s(c): c=np.clip(c,0,1); return np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055)
def dither(a,seed=0):  # +-0.5 LSB noise against banding
    return a+(np.random.default_rng(seed).random(a.shape,dtype=np.float32)-.5)
def jpg(path,im,q=88,sub=False):
    p=[cv2.IMWRITE_JPEG_QUALITY,q,cv2.IMWRITE_JPEG_OPTIMIZE,1,cv2.IMWRITE_JPEG_PROGRESSIVE,1,
       cv2.IMWRITE_JPEG_SAMPLING_FACTOR,cv2.IMWRITE_JPEG_SAMPLING_FACTOR_420 if sub else cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]
    ok,buf=cv2.imencode('.jpg',np.clip(np.rint(im),0,255).astype(np.uint8),p); d,b=os.path.split(path); t=f'{d}/.{b}.tmp'
    with open(t,'wb') as f: f.write(buf.tobytes())
    os.replace(t,path)          # atomic: the page may be loading while we work
def normal(h,tile,strength=1.):
    """OpenGL (Y+) tangent space normal from height in metres"""
    d=tile/h.shape[1]
    dx=(np.roll(h,-1,1)-np.roll(h,1,1))/(2*d); dr=(np.roll(h,-1,0)-np.roll(h,1,0))/(2*d)
    n=np.stack([-dx*strength,dr*strength,np.ones_like(dx)],-1); return n/np.linalg.norm(n,axis=-1,keepdims=True)
def save_set(name,h,alb,rough,metal,tile,ao_r=.03,ao_s=1.,ns=1.,q=(88,88,85),ormsize=None,extra_ao=None):
    """write <name>_a/_n/_orm.jpg plus the 16-bit height PNG. ao_r = AO radius in metres"""
    N=h.shape[0]; h=h.astype(np.float32); d=tile/N
    ao=hbao(h/d,ao_r/d); ao=np.clip(1-(1-ao)*ao_s,0,1)
    if extra_ao is not None: ao=ao*extra_ao
    lo,hi=float(h.min()),float(h.max())
    cv2.imwrite(f'{HERE}/{name}_h.png',np.rint((h-lo)/(hi-lo+1e-12)*65535).astype(np.uint16))
    open(f'{HERE}/{name}_h.txt','w').write(f'min_m {lo:.6f} max_m {hi:.6f} tile_m {tile}\n')
    jpg(f'{OUT}/{name}_a.jpg',dither(l2s(alb)[...,::-1]*255),q[0],True)
    n=normal(h,tile,ns); jpg(f'{OUT}/{name}_n.jpg',dither((n[...,::-1]*.5+.5)*255,1),q[1],N>=2048 and name!='cobble')
    orm=np.stack([np.broadcast_to(np.asarray(z,np.float32),h.shape) for z in (metal,rough,ao)],-1)
    if ormsize: orm=cv2.resize(orm,(ormsize,ormsize),interpolation=cv2.INTER_AREA)
    jpg(f'{OUT}/{name}_orm.jpg',dither(orm*255,2),q[2])
    sz=[os.path.getsize(f'{OUT}/{name}_{k}.jpg')//1024 for k in ('a','n','orm')]
    m=alb.reshape(-1,3); print(f'{name}: KB a/n/orm {sz} albedo mean {m.mean(0).round(3)} p1 {np.percentile(m[::7],1):.3f} p99 {np.percentile(m[::7],99):.3f} rough {np.mean(rough):.2f} ao {ao.mean():.2f} slope {np.degrees(np.arccos(n[...,2])).mean():.1f}deg')
