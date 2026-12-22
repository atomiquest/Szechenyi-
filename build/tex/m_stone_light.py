"""stone_light: pale porous Hungarian limestone (trim, columns, balusters), rain-stained. 2 m tile, 2048 px (1 mm/px). v is up."""
from common import *
N=2048;T=2.;mm=N/T/1000; r=np.random.default_rng(31)
grain=spec(N,.5,150,1000,seed=1); g2=spec(N,1.5,60,700,seed=2); und=spec(N,3.0,3,40,seed=3); lum=spec(N,2.4,20,300,seed=4)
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
c1=spec(N,2.3,3,300,seed=12); c2=spec(N,2.2,5,400,seed=13)
alb=mix(alb,rgb(.535,.455,.360),ss(-.4,2.2,c1)*.6); alb=mix(alb,rgb(.440,.340,.235),ss(0,2.4,c2)*.45)
alb*=(1+.025*bed+.030*g2+.045*grain)[...,None]; alb*=np.exp(np.clip(det*.95-.01,-.7,.6))
alb=mix(alb,rgb(.590,.515,.420),sh*.45); alb=mix(alb,rgb(.60,.525,.43),fl*.6); 
dk=ellipses(np.zeros((N,N),np.float32),*(lambda m:(r.random(m)*N,r.random(m)*N,r.uniform(.8,3,m)*mm,r.uniform(.6,1.6,m)*mm,r.normal(0,.5,m),r.uniform(.3,1,m)))(3500),mode=1,pw=.5,rough=.4,seed=6)
alb=mix(alb,rgb(.25,.19,.13),dk*.5)
hp=(h-blur(h,6))/.0004; alb*=(1+.035*np.clip(hp,-1.5,1.5))[...,None]
alb=mix(alb,rgb(.52,.43,.31)*np.ones_like(alb),np.clip(scar*.7,0,.6))
alb=mix(alb,rgb(.12,.100,.075),np.clip(pore*(.52+.12*g2),0,.8))
# --- rain washing: broad grey veils, sharper drips, black crust, algae specks
band=spec(N,1.8,7,400,ax=1.,ay=7,seed=14); D1=drips(N,r,70,.25*N/T,1.5*N/T,8*mm,45*mm,.2,.8,.02); D2=drips(N,r,320,.08*N/T,.9*N/T,1.8*mm,8*mm,.2,1.,.03)
brk=ss(-1.7,1.1,spec(N,1.7,20,900,ax=1,ay=1.8,seed=15)+.35*g2)
veil=np.clip(ss(.1,2.3,band+.35*c1)*.62+.55*D1+.60*D2,0,1.2)*brk
patch=ss(.1,2.9,spec(N,2.0,8,300,ax=1,ay=1.7,seed=16)*.8+.62*band+.25*c2); speck=ss(-.5,1.9,spec(N,1.5,40,900,seed=17)*.8+1.1*patch-.35+.35*pore)
bio=patch*speck
cur=drips(N,r,46,.18*N/T,1.1*N/T,16*mm,75*mm,.35,1.,.015); cur=blur(cur,9,26)                    # brown rain curtains hanging from the course above
brn=np.clip(.80*cur+.50*ss(.0,3.0,blur(band,3,8)*1.3+.6*spec(N,3.0,4,60,ax=1,ay=2.,seed=41)),0,1)*ss(-3.2,1.0,brk*2-1+.4*g2+.35*dl)
damp=ss(-.2,2.6,spec(N,3.1,4,300,ax=1,ay=1.5,seed=42)+.12*dl)                               # still wet, soft irregular border
alb*=1-brn[...,None]*(1-rgb(.56,.47,.40))*.95; alb*=1-damp[...,None]*(1-rgb(.68,.645,.655))*.95
eff=ss(1.0,2.5,spec(N,2.3,6,500,seed=43))*ss(-1.,1.2,spec(N,1.2,60,900,seed=44)); alb=mix(alb,rgb(.52,.50,.46),eff*.38)     # lime bloom
alb=mix(alb,rgb(.165,.140,.112),np.clip(veil*.20,0,.6)); 
alb=mix(alb,rgb(.060,.052,.042),np.clip(bio*.42,0,.8))
gr=ss(1.1,2.4,spec(N,2.4,5,300,seed=18))*ss(-.3,1.3,spec(N,1.,70,900,seed=19)); alb=mix(alb,rgb(.17,.175,.095),gr*.35)
rust=ss(1.3,2.8,spec(N,2.4,4,200,ax=1,ay=2.5,seed=20)); alb=mix(alb,rgb(.33,.205,.110),rust*.32*brk)
m=90; li=np.zeros((N,N),np.float32); x,y=scatter(m,patch+.4*c1,8,.6); R=np.exp(r.uniform(np.log(2.5),np.log(11),m))*mm
ellipses(li,x,y,R,R*r.uniform(.7,1,m),r.random(m)*6.28,1.,1,.4,.4,7); li=ss(.35,.62,li+spec(N,1.3,70,900,seed=21)*.16*(li>.01))
alb=mix(alb,rgb(.42,.41,.34)*np.ones_like(alb)*(1+.12*g2)[...,None],li*.6); h+=li*.00025*(1+.5*grain)
rough=-.20*damp-.05*brn-.02*dl+.80+.05*pore+.03*grain-.10*np.clip(veil,0,1)*.6+.05*bio-.04*sh+.03*lum; rough=np.clip(rough,.42,.97)
save_set('stone_light',h,np.clip(alb,.02,.75),rough,0,T,ao_r=.007,ao_s=.9,ns=1.,q=(82,80,75),ormsize=1024)
