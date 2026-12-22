"""shared weathering helpers"""
import os, glob; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
PHOTOS = os.environ.get('PHOTOS', ROOT + '/photos')      # private, not in the repository: see build/README.md
def photo_file(name):
    f = glob.glob(f'{PHOTOS}/{name}.*')
    if not f: raise SystemExit(f'{name}: this step needs a photograph that is not in the repository, see build/README.md')
    return f[0]
from tl import *
def walks(r,N,n,length,step,wander,r0,a0,dir0=None,taper=.7,persist=.9,bias=0.):
    """random-walk polylines as capsule arrays. dir0=None: any direction, bias pulls back to the start direction"""
    X0=[];Y0=[];X1=[];Y1=[];R0=[];R1=[];A0=[];A1=[]
    for i in range(n):
        x,y=r.random()*N,r.random()*N; l=length(r); m=max(2,int(l/step)); th=r.random()*6.283 if dir0 is None else dir0+r.normal(0,.03); t0=th; w=0
        rr=r0(r); aa=a0(r)
        for k in range(m):
            w=persist*w+r.normal(0,wander); th=th+w; th=th+(t0-th)*bias
            nx,ny=x+np.cos(th)*step,y+np.sin(th)*step; f0=k/m; f1=(k+1)/m
            X0.append(x);Y0.append(y);X1.append(nx);Y1.append(ny)
            e=lambda f:(1-taper*f)*min(1,f*6+.35)*min(1,(1-f)*4+.1)
            R0.append(rr*(1-.5*taper*f0));R1.append(rr*(1-.5*taper*f1));A0.append(aa*e(f0));A1.append(aa*e(f1)); x,y=nx,ny
    return [np.array(z,np.float32) for z in (X0,Y0,X1,Y1,R0,R1,A0,A1)]
def drips(N,r,n,lmin,lmax,wmin,wmax,amin=.2,amax=1.,wander=.02):
    """vertical run-off streaks (downwards = +row): quick onset, long fade"""
    out=np.zeros((N,N),np.float32)
    A=[[] for _ in range(8)]
    for i in range(n):
        x,y=r.random()*N,r.random()*N; l=r.uniform(lmin,lmax); w=np.exp(r.uniform(np.log(wmin),np.log(wmax))); a=r.uniform(amin,amax); m=max(4,int(l/14)); st=l/m; dx=0
        for k in range(m):
            dx=.85*dx+r.normal(0,wander*st); f0,f1=k/m,(k+1)/m; e=lambda f:min(1,f*7)*(1-f)**1.2
            g=lambda f:w*(.75+.35*np.sin(f*5+i))
            for q,z in zip(A,(x,y,x+dx,y+st,g(f0),g(f1),a*e(f0),a*e(f1))): q.append(z)
            x+=dx;y+=st
    return capsules(out,*A,mode=1,pw=2.4)
# --- detail taken from the visitor's daylight photos (overcast, shadowless). Only clean wall patches, no people.
import glob
def photo(k): return s2l(cv2.imread(photo_file(k))[...,::-1])
def photo_detail(N,patches,scale,cells,seed,flat=26):
    """by-example noise: random windows of flattened photo patches blended with variance-preserving weights on a wrapped grid.
    patches = [(key,x0,y0,x1,y1)], scale = texture px per photo px. Returns the log-RGB residual (N,N,3), exp() of it multiplies an albedo."""
    r=np.random.default_rng(seed); P_=[]
    for k,x0,y0,x1,y1 in patches:
        a=np.log(np.clip(photo(k)[y0:y1,x0:x1],.003,1)); a=a-cv2.GaussianBlur(a,(0,0),flat,borderType=cv2.BORDER_REFLECT)
        P_.append(cv2.resize(a,None,fx=scale,fy=scale,interpolation=cv2.INTER_CUBIC))
    c=N//cells; w=2*c; t=np.sin((np.arange(w)+.5)/w*np.pi)**2; W=(t[:,None]*t[None]).astype(np.float32); o=np.zeros((N,N,3),np.float32); q=np.zeros((N,N),np.float32)
    for j in range(cells):
        for i in range(cells):
            p=P_[r.integers(len(P_))]; y=r.integers(p.shape[0]-w); x=r.integers(p.shape[1]-w); s=p[y:y+w,x:x+w]
            if r.random()<.5: s=s[:,::-1]
            ys=(np.arange(w)+j*c)%N; xs=(np.arange(w)+i*c)%N; o[np.ix_(ys,xs)]+=s*W[...,None]; q[np.ix_(ys,xs)]+=W*W
    return o/np.sqrt(q)[...,None]
