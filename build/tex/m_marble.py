"""marble: weathered white statuary marble, soft grey veins, brown stains, sugary slightly rough surface. 2 m, 1024."""
from common import *
N=1024;T=2.;mm=N/T/1000; r=np.random.default_rng(81)
g=spec(N,.4,110,500,seed=1); g2=spec(N,1.5,25,400,seed=2); c1=spec(N,2.5,2,200,seed=3); lum=spec(N,2.6,10,200,seed=4)
w1,w2=spec(N,3.2,2,60,seed=5)*.055,spec(N,3.2,2,60,seed=6)*.055
def veins(seed,lo,wd,ax,ay):   # zero set of a warped anisotropic field = continuous veins of varying width
    f=spec(N,3.0,lo,120,ax=ax,ay=ay,seed=seed); gx=np.hypot(np.roll(f,1,0)-np.roll(f,-1,0),np.roll(f,1,1)-np.roll(f,-1,1))/2+1e-4
    dd=np.abs(f)/gx; ww=wd*(.35+1.6*np.clip(spec(N,2.4,4,100,seed=seed+1)*.5+.5,0,2)); return np.exp(-(dd/(ww*mm+.35))**1.2)
A=np.array([[1,1],[1,1]])
v1=veins(20,2,11,1.6,.9)*ss(-.9,1.2,spec(N,2.6,2,40,seed=22)); v2=veins(30,4,4,1.1,1.5)*ss(-.3,1.4,spec(N,2.6,3,60,seed=32)); v3=veins(40,9,1.6,1,1)*ss(.1,1.6,spec(N,2.6,3,60,seed=42))
cloud=ss(-.5,2.4,c1+.4*spec(N,2.,8,200,seed=7))
alb=np.broadcast_to(rgb(.725,.655,.550),(N,N,3)).copy(); alb*=(1+.030*g+.018*g2)[...,None]
alb=mix(alb,rgb(.600,.545,.460),cloud*.35); alb=mix(alb,rgb(.37,.32,.26),np.clip(v1*.26+v2*.20+v3*.22,0,.5))
crys=voronoi(N,420,seed=8)[3]; alb*=(1+.06*(crys-.5))[...,None]
pits=ss(1.6,2.7,spec(N,1.2,70,500,seed=9)); pit2=ss(1.3,2.6,spec(N,2.,20,300,seed=10))
h=lum*.00026+g2*.00011+g*.00007-pits*.0007-pit2*.0004-(v1+v2)*.00016+crys*.00014
patina=ss(-1.2,3.0,spec(N,3.1,4,400,ax=1,ay=1.7,seed=11)); alb=mix(alb,rgb(.590,.450,.305),np.clip(patina*.85,0,1))
brown=ss(.3,2.8,spec(N,2.7,5,400,ax=1,ay=2.2,seed=12))*ss(-1.2,1.2,g2); alb=mix(alb,rgb(.400,.260,.140),brown*.40)
band=spec(N,2.,3,300,ax=1,ay=8,seed=13); D=drips(N,r,80,.2*N/T,1.3*N/T,2.5*mm,20*mm,.2,1.,.03); brk=ss(-1.6,1.,spec(N,1.6,20,450,ax=1,ay=1.8,seed=14))
veil=np.clip(ss(.2,2.4,band)*.6+.6*D,0,1.1)*brk; alb=mix(alb,rgb(.330,.270,.200),np.clip(veil*.34,0,.6))
bio=ss(.9,2.2,spec(N,1.9,5,450,ax=1,ay=1.5,seed=15)+.4*band)*ss(-.8,1.4,spec(N,1.2,50,500,seed=16)); alb=mix(alb,rgb(.10,.10,.082),bio*.30)
alb=mix(alb,rgb(.23,.20,.15),np.clip(pits*.5+pit2*.25,0,.7))
hv=np.zeros((N,N),np.float32)        # thin dark veins running nearly level, as on Leda's hips and back
capsules(hv,*walks(r,N,17,lambda r:r.uniform(250,900),8,.030,lambda r:r.uniform(.45,1.15),lambda r:r.uniform(.45,1.),dir0=0.,persist=.85,bias=.22,taper=.5),mode=1)
capsules(hv,*walks(r,N,42,lambda r:r.uniform(40,220),6,.10,lambda r:r.uniform(.35,.7),lambda r:r.uniform(.3,.8),dir0=-.12,persist=.7,bias=.12),mode=1)
hv*=ss(-1.7,.5,spec(N,1.7,12,400,ax=1,ay=1.,seed=17)); hl=np.clip(blur(hv,5,3)*2.4,0,1)
alb=mix(alb,rgb(.450,.330,.215),hl*.38); alb=mix(alb,rgb(.105,.078,.055),np.clip(hv*.85,0,.85)); h-=hv*.00035
rough=.50+.10*patina+.16*np.clip(pits+pit2,0,1)+.08*bio-.10*np.clip(veil,0,1)+.03*g; rough=np.clip(rough,.3,.85)
save_set('marble',h,np.clip(alb,.03,.8),rough,0,T,ao_r=.008,ao_s=.8,ns=1.,q=(86,84,82))
