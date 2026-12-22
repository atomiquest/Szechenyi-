"""water_n.jpg / water_n2.jpg (4 m tile): Gerstner waves on the periodic wave-vector lattice, k^-3 spectrum; caustics.jpg (3 m); droplets_n.jpg (0.15 m)."""
from tl import *
C_=C
def surface(N,T,lpeak,lmin,slope,chop,seed,pw=3.,spread=0.,rip=None):
    """every lattice wave vector carries one Gerstner wave: 1D height spectrum ~ k^-pw above the peak. Returns eulerian height (m)."""
    r=np.random.default_rng(seed); k1=np.fft.fftfreq(N,1/N)*2*np.pi/T; kx,ky=np.meshgrid(k1,k1); k=np.hypot(kx,ky); k[0,0]=1
    kp=2*np.pi/lpeak; S=k**(-(pw+1))*np.exp(-1.25*(kp/k)**4)*np.exp(-(k*lmin/2/np.pi)**2)          # 2D density = 1D / k
    th=np.arctan2(ky,kx); S=S*(1+spread*np.cos(2*(th-.6)))
    if rip: S=S+rip[2]*S[np.unravel_index(np.argmax(S),S.shape)]*(kp/k)**4*np.exp(-((np.log(k*rip[0]/2/np.pi))/rip[1])**2)
    S[0,0]=0; Z=np.sqrt(S)*(r.standard_normal((N,N))+1j*r.standard_normal((N,N)))
    H=sf.ifft2(Z,workers=2)*N*N; h=H.real; h_k=sf.fft2(h,workers=2)
    sl=np.sqrt(np.mean(sf.ifft2(1j*kx*h_k).real**2+sf.ifft2(1j*ky*h_k).real**2)); h_k*=slope/sl; h=h*slope/sl
    dx=sf.ifft2(-1j*-kx/k*h_k).real*chop; dy=sf.ifft2(-1j*-ky/k*h_k).real*chop             # horizontal Gerstner displacement towards the crests
    px=N/T; jj,ii=np.mgrid[0:N,0:N].astype(np.float32); wr=lambda a:np.pad(a.astype(np.float32),16,mode='wrap'); Dx,Dy,Hh=wr(dx*px),wr(dy*px),wr(h)
    ax,ay=ii.copy(),jj.copy(); rm=lambda a,x,y:cv2.remap(a,(np.mod(x,N)+16).astype(np.float32),(np.mod(y,N)+16).astype(np.float32),cv2.INTER_CUBIC)
    for _ in range(12): ax=ii-rm(Dx,ax,ay); ay=jj-rm(Dy,ax,ay)
    return rm(Hh,ax,ay)
def stat(n,h,T):
    d=T/h.shape[0]; sx=(np.roll(h,-1,1)-np.roll(h,1,1))/2/d; sy=(np.roll(h,-1,0)-np.roll(h,1,0))/2/d
    z=(h-h.mean())/h.std(); print(f'{n}: rms height {h.std()*1000:.2f} mm, rms slope {np.sqrt((sx**2+sy**2).mean()):.3f}, crest skew {np.mean(z**3):.2f}')
def out(n,h,T,q=92):
    lo,hi=h.min(),h.max(); cv2.imwrite(f'{HERE}/{n}_h.png',np.rint((h-lo)/(hi-lo)*65535).astype(np.uint16)); open(f'{HERE}/{n}_h.txt','w').write(f'min_m {lo:.6f} max_m {hi:.6f} tile_m {T}\n')
    jpg(f'{OUT}/{n}.jpg',dither((normal(h,T)[...,::-1]*.5+.5)*255,1),q); stat(n,h,T)
if __name__=='__main__':
    out('water_n',surface(1024,4.,.62,.030,.155,1.0,5,spread=.25,rip=(.075,.35,.05)),4.)
    out('water_n2',surface(1024,4.,.21,.016,.125,.9,17,spread=.15),4.)
    # --- caustics
    N=1024;T=3.; h=surface(N,T,.62,.105,.105,.6,23,pw=3.4); stat('caustic surface',h,T)
    d=T/N; sx=F((np.roll(h,-1,1)-np.roll(h,1,1))/2/d); sy=F((np.roll(h,-1,0)-np.roll(h,1,0))/2/d); L2=C_.CDLL(HERE+'/libcaustic.so'); o=np.zeros((N,N),np.float32); f=C_.c_float
    L2.caustic(P(o),P(sx),P(sy),P(F(h)),N,7,f(T),f(1.05),f(.05),f(.03),f(.0062))
    print('caustic: min %.2f max %.1f p50 %.2f p99 %.2f clipped>4: %.4f'%(o.min(),o.max(),np.median(o),np.percentile(o,99),(o>4).mean()))
    s=.25
    for _ in range(20): s*=.25/np.clip(o*s,0,1).mean()
    c=np.clip(o*s,0,1); print('mean',c.mean()); cv2.imwrite(HERE+'/caustics_16.png',np.rint(c*65535).astype(np.uint16))
    cv2.imwrite(OUT+'/caustics.jpg',np.clip(np.rint(dither(c*255)),0,255).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,90,cv2.IMWRITE_JPEG_OPTIMIZE,1,cv2.IMWRITE_JPEG_PROGRESSIVE,1])
    # --- condensation drops, 0.15 m tile, dropwise size distribution, touching drops merge
    N=1024;T=.15; px=N/T/1000; r=np.random.default_rng(3); occ=np.zeros((N,N),np.uint8); hh=np.zeros((N,N),np.float32); X=[];Y=[];R=[]
    rad=np.sort(np.concatenate([np.exp(r.uniform(np.log(2.2),np.log(4.6),46)),np.exp(r.uniform(np.log(.9),np.log(2.2),420)),np.exp(r.uniform(np.log(.30),np.log(.9),5200))]))[::-1]*px
    for q in rad:
        for _ in range(40 if q>.9*px else 6):
            x,y=r.random(2)*N; g=max(int(q*.80),1); ys=(np.arange(int(y)-g,int(y)+g+1,max(g//4,1)))%N; xs=(np.arange(int(x)-g,int(x)+g+1,max(g//4,1)))%N
            if occ[np.ix_(ys,xs)].any(): continue
            m=int(q+1); yy,xx=np.ogrid[-m:m+1,-m:m+1]; D=(yy**2+xx**2)<=q*q; Y0=(int(y)+np.arange(-m,m+1))%N; X0=(int(x)+np.arange(-m,m+1))%N; occ[np.ix_(Y0,X0)]|=D.astype(np.uint8); X.append(x);Y.append(y);R.append(q); break
    n=len(X); X,Y,R=map(np.array,(X,Y,R)); e=r.uniform(.86,1.,n); ellipses(hh,X,Y,R,R*e,r.normal(1.57,.5,n),R*.46,1,.62,.10,9)
    hh=np.maximum(blur(hh,1.1),0); hh+=spec(N,1.5,30,300,seed=4)*.05*(hh<.4); print('drops',n,'coverage',(hh>.5).mean())
    h=cv2.resize(hh/px/1000,(512,512),interpolation=cv2.INTER_AREA); out('droplets_n',h,T,90)
