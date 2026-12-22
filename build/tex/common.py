"""shared weathering helpers"""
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
# --- grain of weathered limestone: noise with the spectrum, the spread and the colour that were measured on a wall by daylight
def stone_grain(N,seed,fine=False):
    """log-RGB residual (N,N,3), tileable; exp() of it multiplies an albedo. fine: without the slow changes in brightness"""
    k=[1,5,7,10,13,19,27,38,54,76,108,152,215,304,431,609,861,1500]                                   # cycles per tile, and their power in dB
    p=[-14,-8.8,-8.3,-6.4,-3.5,-2.4,-1.6,-1,-.3,0,0,-.2,-1.3,-5.1,-15,-26,-40,-60] if fine else [-6,-.7,-1.9,-1.6,0,-3.3,-5.6,-7.5,-7.2,-7.5,-7.7,-7.8,-9.6,-14.8,-26.3,-37.3,-50.4,-70]
    r=np.random.default_rng(seed); ky=np.fft.fftfreq(N,1/N)[:,None]; kx=np.fft.rfftfreq(N,1/N)[None]; K=np.maximum(np.hypot(kx*1.07,ky*.93),1)
    A=10**(np.interp(np.log(K),np.log(k),p)/20); A[0,0]=0
    def noise(): o=sf.irfft2((r.standard_normal(A.shape)+1j*r.standard_normal(A.shape))*A,s=(N,N),workers=2); return (o/o.std()).astype(np.float32)
    o=np.sinh(.42*noise()); o/=o.std(); return np.stack([(o+.075*noise())*s for s in (.175,.194,.222)],-1)
