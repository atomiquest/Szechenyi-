"""plaster_yellow: Szechenyi's floated lime render under deep yellow silicate paint. 4 m tile, 2048 px. v is up (streaks run down)."""
from common import *
N=2048;T=4.;mm=N/T/1000; r=np.random.default_rng(21)
grain=spec(N,.6,120,1000,seed=1); g2=spec(N,1.6,60,600,seed=2)
# --- floated texture: overlapping arcs of the wooden float
st=np.zeros((N,N),np.float32); n=1500
strokes(st,r.random(n)*N,r.random(n)*N,r.uniform(130,420,n),r.random(n)*6.283,r.uniform(.5,1.5,n),r.uniform(45,95,n),r.uniform(.35,.95,n),lines=26,seed=5)
drag=np.abs(spec(N,1.0,90,700,seed=3))                       # dragged sand grains: short scores
und=spec(N,3.2,3,30,seed=4)                                   # hand-worked wall is never flat
lum=spec(N,2.6,18,200,seed=6)
h=und*.0024+lum*.00065+st*.00125+g2*.00016+grain*.00013-np.clip(1-drag*2.6,0,1)*.00022*ss(-.5,1.2,spec(N,2.,10,200,seed=7))
pock=ss(2.15,3.0,spec(N,1.1,110,600,seed=8)); h-=pock*.0011
# --- repairs: later patches, a touch smoother and off-tone
npt=11; Q=[];
for i in range(npt):
    cx,cy=r.random(2)*N; w,hh=r.uniform(.10,.36,2)*N/T; a=r.normal(0,.12); c,s=np.cos(a),np.sin(a)
    for px,py in ((-1,-1),(1,-1),(1,1),(-1,1)):
        px,py=px*w*r.uniform(.8,1.15),py*hh*r.uniform(.8,1.15); Q+= [cx+c*px-s*py,cy+s*px+c*py]
wx=spec(N,2.4,9,300,seed=9)*7*mm; wy=spec(N,2.4,9,300,seed=10)*7*mm
sd,pid,_,_=quads(N,np.array(Q),r.uniform(12,45,npt)*mm,wx,wy,margin=30*mm)
pin=ss(5*mm,-5*mm,sd+spec(N,2,30,400,seed=11)*3*mm); ptone=r.uniform(-1,1,npt)[np.maximum(pid,0)].astype(np.float32)*pin
h=h*(1-.28*pin)+pin*.0006+np.exp(-(sd/(5*mm))**2)*.0006*ss(-1,1,spec(N,2,20,200,seed=12))
# --- hairline cracks: wandering walks plus a little map cracking
ck=np.zeros((N,N),np.float32)
capsules(ck,*walks(r,N,26,lambda r:r.uniform(120,800),9,.10,lambda r:r.uniform(.55,.95),lambda r:r.uniform(.35,1.),persist=.35,bias=.18),mode=1)
capsules(ck,*walks(r,N,70,lambda r:r.uniform(30,160),6,.16,lambda r:r.uniform(.45,.7),lambda r:r.uniform(.25,.7),persist=.3,bias=.12),mode=1)
ww=spec(N,2.4,14,300,seed=13)*13; wz=spec(N,2.4,14,300,seed=14)*13
e=voronoi(N,46,seed=15,wx=ww,wy=wz)[2]; mapc=np.exp(-(e/.75)**2)*ss(1.1,2.1,spec(N,2.6,4,60,seed=16))*.55
ck=np.maximum(ck,mapc)*ss(-1.6,.2,spec(N,1.6,40,500,seed=17)); h-=ck*.0009
# --- small paint flakes
m=170; fl=np.zeros((N,N),np.float32); cl=spec(N,2.6,3,30,seed=18); fx,fy=r.random(m*6)*N,r.random(m*6)*N
keep=np.argsort(-cl[fy.astype(int)%N,fx.astype(int)%N]+r.normal(0,.6,m*6))[:m]; R=np.exp(r.uniform(np.log(1.2),np.log(15.),m)**1.)
ellipses(fl,fx[keep],fy[keep],R,R*r.uniform(.45,1,m),r.random(m)*6.28,1.,1,.45,.45,4)
fl=ss(.35,.6,fl+spec(N,1.6,60,800,seed=19)*.09*(fl>.02)); h-=fl*.00075
# --- run-off
D1=drips(N,r,150,.25*N/T,1.7*N/T,4*mm,18*mm,.15,.9); D2=drips(N,r,900,.08*N/T,.9*N/T,1.6*mm,4.5*mm,.15,.9,.03)
D3=drips(N,r,90,.3*N/T,1.3*N/T,8*mm,34*mm,.2,.8)              # pale washed / lime runs
band=np.clip(spec(N,2.2,4,300,ax=1,ay=14,seed=20)*.5+.35,0,1.6)
brk=ss(-1.5,1.,spec(N,1.7,30,900,ax=1,ay=2.2,seed=22))
streak=np.clip((.75*D1+.65*D2)*brk*1.0+.30*band*brk,0,1.2)
# --- colour
base=rgb(.508,.332,.103); deep=rgb(.425,.256,.066); fade=rgb(.530,.382,.165)   # white-balanced on the bath robes in the photo
alb=np.broadcast_to(base,(N,N,3)).copy()
c1=spec(N,2.3,3,400,seed=23); c2=spec(N,2.5,6,500,seed=24)
alb=mix(alb,deep,ss(-.2,3.2,c1)*.36); alb=mix(alb,fade,ss(.3,3.4,c2)*.26)
brush=spec(N,1.6,10,700,ax=1.,ay=4.5,seed=25); alb*=(1+.022*brush+.010*c2)[...,None]          # paint roller / brush density
alb*=(1+.045*ptone)[...,None]; alb=mix(alb,fade,np.clip(ptone,0,1)*.10)
alb*=(1+.028*grain+.022*g2)[...,None]
hp=(h-blur(h,5))/.0005; alb*=(1+.030*np.clip(hp,-2,2))[...,None]                               # worn crests are paler
dirt=rgb(.150,.118,.075)
cav=np.clip(-hp-.4,0,2)*.10+pock*.35; alb=mix(alb,dirt,np.clip(cav,0,.5))
grime=ss(-.3,2.6,spec(N,2.2,4,600,seed=26))*ss(-1.6,1.4,spec(N,1.,60,900,seed=27))
alb=mix(alb,dirt*1.15,np.clip(grime*.15,0,.4))
D4=drips(N,r,150,.12*N/T,.95*N/T,2.*mm,7*mm,.25,1.,.02)*brk*ss(-.8,1.2,spec(N,2.2,5,60,ax=1,ay=2,seed=31))      # dark runs, as under the ledges
alb=mix(alb,alb*rgb(.58,.555,.56)+rgb(.016,.014,.012),np.clip(streak*.62,0,.8)); alb=mix(alb,rgb(.155,.108,.052),np.clip(D4*.55,0,.65))
alb=mix(alb,rgb(.560,.450,.250),np.clip(D3*brk*.34,0,.5))
eff=ss(1.0,2.6,spec(N,2.4,4,700,seed=28))*ss(-.6,1.6,spec(N,1.2,70,900,seed=29)); alb=mix(alb,rgb(.590,.500,.320),eff*.22)
alb=mix(alb,rgb(.560,.500,.385)*np.ones_like(alb)*(1+.10*g2+.06*grain)[...,None],fl*.85)
alb=mix(alb,rgb(.085,.060,.034),np.clip(ck*.72,0,.8))
rough=.86+.03*grain-.05*np.clip(hp,-1,1)-.10*pin*.5-.10*np.clip(streak,0,1)+.05*fl+.03*c2; rough=np.clip(rough,.6,.98)
save_set('plaster_yellow',h,np.clip(alb,.02,.75),rough,0,T,ao_r=.012,ao_s=1.,ns=1.15,q=(84,80,75),ormsize=1024)
