"""cobble: small grey setts in running courses, 4 m tile, 2048 px. orm.B = WETNESS mask (0 dry/frost .. 1 standing water)."""
from tl import *
N=2048; T=4.0; mm=N/T/1000   # px per mm
r=np.random.default_rng(11)
# --- layout: 36 courses of ~30 stones, running bond with drift
NC=36; ch=N/NC
yb=np.arange(NC)*ch+r.normal(0,2.2*mm,NC)
Q=[];
for j in range(NC):
    n=int(r.choice([28,29,30,31,32])); w=np.clip(r.normal(1,.13,n),.68,1.4); w*=N/w.sum()
    x=np.concatenate([[0],np.cumsum(w)])+((j%2)*.5+r.normal(0,.10))*N/30
    top=yb[j]; bot=yb[(j+1)%NC]+(N if j==NC-1 else 0)
    for i in range(n):
        g=lambda s=1.: r.normal(0,2.1*mm*s)
        jx=(5.0+abs(r.normal(0,1.8)))*mm; jy=(5.2+abs(r.normal(0,1.6)))*mm
        a,b=x[i]+jx,x[i+1]-jx
        if r.random()<.05: b-=r.uniform(4,12)*mm      # an undersized sett, wide joint
        Q.append([a+g(),top+jy+g(),b+g(),top+jy+g(),b+g(),bot-jy+g(),a+g(),bot-jy+g()])
Q=np.array(Q,np.float32); n=len(Q); print('stones',n)
rad=np.clip(r.normal(17,5,n),7,30)*mm
wx=fbm(N,5,oct=3,seed=1)*13*mm+fbm(N,64,oct=4,gain=.6,seed=2)*3.6*mm
wy=fbm(N,4,oct=3,seed=3)*20*mm+fbm(N,64,oct=4,gain=.6,seed=4)*3.6*mm
sdf,idx,lu,lv=quads(N,Q,rad,wx,wy,margin=26*mm)
sdf=sdf+(spec(N,2.2,40,500,seed=5)*1.25+spec(N,3,18,120,seed=55)*1.1)*mm
d=-sdf/mm/1000                                       # metres inside the stone
stone=ss(-.0012,.0010,d)
pick=lambda a: a[np.maximum(idx,0)].astype(np.float32)
# --- height
G=spec(N,2.4,4,10,seed=6)*.0028                        # ground undulation
top=pick(np.where(r.random(n)<.06,r.normal(-.004,.002,n),r.normal(0,.0016,n)))
tx,ty=pick(r.normal(0,.0016,n)),pick(r.normal(0,.0016,n))
re=pick(np.clip(r.normal(.019,.005,n),.009,.032))
q=np.clip(re-d,0,None); dome=-.62*(re-np.sqrt(np.clip(re*re-np.minimum(q,re)**2,0,None)))-pick(r.uniform(.0012,.0035,n))*np.clip((lu**2+lv**2)/1.6,0,1.4)
hew=spec(N,2.6,40,700,seed=7)*.32                     # hewn lumps, 5 cm and smaller
b=spec(N,1.2,110,600,seed=8); pits=np.minimum(np.abs(b)*1.5-1,.6)   # sharp valleys along the zero set
pit2=ss(1.35,2.6,spec(N,1.0,150,600,seed=88))         # isolated pock marks
rough_i=pick(r.uniform(.45,1.5,n))
micro=(hew*.0022+pits*.00030-pit2*.0010)*rough_i+spec(N,.7,250,900,seed=9)*.00010
scl=np.clip(spec(N,2.4,25,300,seed=89)-.9,0,None); micro=micro-scl*.0011*rough_i   # flaked shallow scars
chip=ss(1.1,2.0,spec(N,2.6,36,400,seed=10))*ss(.022,.002,d)
hs=top+tx*lu+ty*lv+dome+micro-chip*.0042
# joints: compacted sand, grit, small pebbles
fill=fbm(N,12,oct=4,gain=.55,seed=12)
hj=-.0118+fill*.0070+spec(N,1.6,90,900,seed=13)*.00055
m=26000; gr=np.zeros((N,N),np.float32); R=np.clip(r.lognormal(.25,.45,m),.7,4.5)*mm
ellipses(gr,r.random(m)*N,r.random(m)*N,R,R*r.uniform(.6,1,m),r.random(m)*6.28,R/mm*.00055,1,.5,.25,3)
hj=hj+gr
k=.0022; hh=np.clip(.5+.5*(hs-hj)/k,0,1)             # smooth max: the sand laps against the stones
S=ss(-.004,.001,d)
hs2=np.where(d>-.004,hs,-1.); h=np.where(d>-.004,hj*(1-hh)+hs2*hh+k*hh*(1-hh),hj)
isst=(ss(.35,.65,hh)*S).astype(np.float32)
h=h+G
# --- water: a nearly level plane broken by capillarity
level=-.0111+spec(N,2.2,3,11,seed=14)*.0021
depth=level-h
water=ss(-.0003,.0007,depth)
damp=ss(-.0090,-.0002,depth)
hr=np.where(depth>0,level-0*h,h); hr=blur(hr,.7)*water+h*(1-water)
# --- albedo (dry), linear
base=np.array([[.365,.345,.305],[.335,.33,.315],[.40,.375,.325],[.29,.285,.275],[.33,.295,.25],[.43,.41,.37]],np.float32)
ci=r.choice(6,n,p=[.32,.22,.18,.12,.10,.06]); val=np.clip(r.normal(1,.11,n),.7,1.3)
alb=(base[ci]*val[:,None])[np.maximum(idx,0)]
grain=spec(N,.5,140,1000,seed=15); grain2=spec(N,1.6,70,700,seed=16)*.45
gi=pick(r.uniform(.5,1.4,n))
alb=alb*(1+gi*(.075*grain+.13*grain2))[...,None]
fleck=ss(1.5,2.6,spec(N,.3,220,1000,seed=17))*.35*gi; alb=alb*(1-fleck[...,None])
mica=ss(2.0,3.0,spec(N,.3,260,1000,seed=18)); alb=alb+mica[...,None]*.10
blot=spec(N,2.4,22,300,seed=19)*.55; alb=alb*(1+.17*blot)[...,None]
rim=ss(.020,.001,d+.006*fbm(N,60,oct=4,seed=20)); dirt=rgb(.100,.083,.062)
alb=mix(alb,dirt*np.ones_like(alb),np.clip(rim*.50+.22*ss(.5,2.2,spec(N,2.4,14,500,seed=21)),0,1))
alb=mix(alb,alb*rgb(.62,.60,.56),ss(-.2,-.95,pits)*.42)
alb=mix(alb,alb*rgb(.45,.42,.38),np.clip(pit2*.8+np.clip(scl,0,1)*.25+chip*.2,0,1))
sand=rgb(.128,.105,.078)*(1+.26*spec(N,1.,120,900,seed=22)+.45*fill)[...,None]
pb=ss(.0009,.0016,gr)[...,None]; gc=(.7+.7*voronoi(N,420,seed=23)[3])[...,None]
sand=sand*(1-pb)+pb*rgb(.26,.23,.19)*gc
moss=ss(.7,1.7,spec(N,2.4,8,400,seed=24))*ss(-1.2,.8,spec(N,1.,100,700,seed=25))
sand=mix(sand,rgb(.055,.075,.026)*np.ones_like(sand),moss*.8)
alb=mix(sand,alb,isst)
# wet darkening (Lekner & Dorf style: porous stone darkens and gains saturation)
film=np.clip(.54+.55*damp+.17*spec(N,2.6,8,300,seed=26),0,1)
film=film*(1-.55*isst*ss(.0015,.0065,h-G*0)*ss(-.6,1.4,spec(N,2.4,16,500,seed=27)))  # crowns dry out first
wet=np.maximum(film*.62,water)
wetc=np.clip(alb,0,1)**1.22*.66
alb=mix(alb,wetc,np.clip(wet*1.15,0,1))
# frost: hoar rims on high, not wet edges
fr=ss(.5,1.7,spec(N,2.2,12,500,seed=28))*ss(.014,.002,np.abs(d-.004))*ss(-.8,.9,spec(N,.8,150,900,seed=29))*(1-ss(.0,.35,water))*isst
fr=np.clip(fr*.85,0,1); alb=mix(alb,rgb(.70,.73,.77)*np.ones_like(alb),fr*.55)
hr=hr+fr*.0004*(.6+.8*np.random.default_rng(3).random((N,N),dtype=np.float32))
wet=wet*(1-fr)
rough=.82-.50*np.clip(film,0,1)+.10*hew-.06*isst+.05*pits+.03*grain
rough=mix(rough,.055+0*rough,water); rough=mix(rough,.72+0*rough,fr); rough=np.clip(rough,.045,.95)
save_set('cobble',hr,np.clip(alb,.012,.8),rough,wet,T,ao_r=.022,ao_s=.95,q=(82,80,78))
print('water',(water>.5).mean(),'frost',(fr>.3).mean())
