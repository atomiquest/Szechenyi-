"""lime: base for stone_light and stone_grey without stains (the shader adds them). stone_light: pale porous Hungarian limestone (trim, columns, balusters), rain-stained. 2 m tile, 2048 px (1 mm/px). v is up."""
from common import *
from pack2 import *
N=2048;T=2.;mm=N/T/1000; r=np.random.default_rng(31)
grain=spec(N,.5,150,1000,seed=1); g2=spec(N,1.5,60,700,seed=2); und=spec(N,2.6,14,60,seed=3)*.5; lum=spec(N,2.4,20,300,seed=4)
bed=spec(N,2.0,6,500,ax=.16,ay=1.,seed=5)                       # horizontal bedding of the sediment
# --- weathered comb-chisel tooling, nearly worn away
jj,ii=np.mgrid[0:N,0:N].astype(np.float32); ph=spec(N,3,3,30,seed=6)*1.6
tool=np.sin(2*np.pi*(ii*400/N)+ph*3+spec(N,2,20,200,seed=7)*.7)*ss(-.4,1.6,spec(N,2.4,5,120,seed=8))
h=und*.0008+lum*.00026+bed*.00013+g2*.00015+grain*.00007+tool*.00013
# --- pores and vugs, clustered along the bedding
def scatter(m,field,k,s=.5): # rejection by clustering field
    x,y=r.random(m*k)*N,r.random(m*k)*N; f=field[y.astype(int)%N,x.astype(int)%N]+r.normal(0,s,m*k); o=np.argsort(-f)[:m]; return x[o],y[o]
cl=.7*bed+.8*spec(N,2.2,6,200,seed=9)
po=np.zeros((N,N),np.float32)
m=42000; x,y=scatter(m,cl,4,.9); R=np.clip(r.pareto(2.4,m)*.55+.5,.5,3.2)*mm
ellipses(po,x,y,R*r.uniform(1.,2.0,m),R*r.uniform(.6,1,m),r.normal(0,.35,m),np.clip(R/2.2,.4,1),1,.6,.5,2)
m=800; x,y=scatter(m,cl,6,.5); R=np.exp(r.uniform(np.log(1.8),np.log(3.6),m))*mm
vug=np.zeros((N,N),np.float32); ellipses(vug,x,y,R*r.uniform(1.,2.6,m),R*r.uniform(.45,.9,m),r.normal(0,.3,m),1.,1,.5,.8,3)
vug=ss(.30,.72,vug+spec(N,1.6,60,700,seed=10)*.14*(vug>.01)); pore=np.maximum(ss(.10,.60,po)*.9,vug)
# --- shells: thin crescents and calcite flecks
A=[[] for _ in range(8)]
for i in range(1500):
    cx,cy=r.random(2)*N; rad=np.exp(r.uniform(np.log(2.5),np.log(13)))*mm; a0=r.random()*6.28; da=r.uniform(.9,2.9); el=r.uniform(.35,1.); th=r.normal(0,.6); k=8; w=r.uniform(.4,1.2)*mm*.8; am=r.uniform(.35,1)
    t=a0+np.linspace(0,da,k+1); px,py=rad*np.cos(t),rad*el*np.sin(t); X=cx+px*np.cos(th)-py*np.sin(th); Y=cy+px*np.sin(th)+py*np.cos(th)
    wd=w*np.sin(np.linspace(.25,np.pi-.25,k+1))+.25
    for z,v in zip(A,(X[:-1],Y[:-1],X[1:],Y[1:],wd[:-1],wd[1:],np.full(k,am),np.full(k,am))): z.extend(v)
sh=capsules(np.zeros((N,N),np.float32),*A,mode=1,pw=2.6)
m=5000; fl=np.zeros((N,N),np.float32); R=np.exp(r.uniform(np.log(.8),np.log(4.2),m))*mm
ellipses(fl,r.random(m)*N,r.random(m)*N,R*1.3,R*r.uniform(.3,.9,m),r.random(m)*6.28,r.uniform(.3,1,m),1,.4,.4,5)
h+=sh*.00022*(1-pore)+fl*.00010-pore*(.0012+.0010*vug)
scar=np.clip(spec(N,2.4,12,300,seed=11)-1.15,0,1.2); h-=scar*.0007                                 # spalled skin
# --- colour
# colours measured in the visitor's photo (drum pedestal, cascade), white-balanced; stains are multipliers relative to the clean drum wall
det=photo_detail(N,[('stone_1',352,2006,672,2196),('stone_2',350,1996,670,2186)],2.28,14,77); dl=det@np.array([.3,.5,.2],np.float32); dl/=dl.std(); print('photo grain std',det.std())
h+=np.clip(dl,-2.5,3)*.00022*(1-pore)                                                       # exposed sand grains stand proud
base=rgb(.470,.385,.290); alb=np.broadcast_to(base,(N,N,3)).copy()
c1=hp(spec(N,2.2,9,300,seed=12),70); c1/=c1.std(); c2=hp(spec(N,2.1,9,400,seed=13),60); c2/=c2.std()
alb=mix(alb,rgb(.535,.455,.360),ss(-.4,2.2,c1)*.6); alb=mix(alb,rgb(.440,.340,.235),ss(0,2.4,c2)*.45)
alb*=(1+.025*bed+.030*g2+.045*grain)[...,None]; alb*=np.exp(np.clip(det*.95-.01,-.7,.6))
alb=mix(alb,rgb(.590,.515,.420),sh*.45); alb=mix(alb,rgb(.60,.525,.43),fl*.6); 
dk=ellipses(np.zeros((N,N),np.float32),*(lambda m:(r.random(m)*N,r.random(m)*N,r.uniform(.8,3,m)*mm,r.uniform(.6,1.6,m)*mm,r.normal(0,.5,m),r.uniform(.3,1,m)))(3500),mode=1,pw=.5,rough=.4,seed=6)
alb=mix(alb,rgb(.25,.19,.13),dk*.5)
hp=(h-blur(h,6))/.0004; alb*=(1+.035*np.clip(hp,-1.5,1.5))[...,None]
alb=mix(alb,rgb(.52,.43,.31)*np.ones_like(alb),np.clip(scar*.7,0,.6))
alb=mix(alb,rgb(.12,.100,.075),np.clip(pore*(.52+.12*g2),0,.8))
rough=.80+.05*pore+.03*grain-.02*dl-.04*sh+.03*lum
sus=np.clip(.5+.22*c2+.16*g2+.30*pore-.12*dl,0,1)                      # lime_o.B: how readily a spot takes up dirt
save2('lime',h,np.clip(alb,.03,.75),np.clip(rough,.5,.97),sus,T,span=(-.004,.002),ao_r=.007,ao_s=.9,q=(82,82,78),osize=1024,nb=.7)
