"""pave: small worn setts, 16 exactly level courses of 0.125 m in a 2 m tile (2048 px). The shader moves every course on its own, so nothing repeats.
The course borders (v = k/16) always lie in the sand of a joint. All colours DRY: the shader adds water. pave_o.B = sand of the joints."""
from pack2 import *
from common import photo_detail
N=2048;T=2.;mm=N/T/1000; r=np.random.default_rng(211); NC=16; ch=N/NC
Q=[];rad=[]
for j in range(NC):
    n=int(r.choice([14,15,15,16])); w=np.clip(r.normal(1,.17,n),.62,1.5); w*=N/w.sum(); x=np.concatenate([[0],np.cumsum(w)])+r.random()*N/n
    lean=r.normal(0,2.6*mm,n+1); lean[-1]=lean[0]                                         # joints are rarely square to the course
    for i in range(n):
        jx=(3.6+abs(r.normal(0,1.3)))*mm; t=(4.3+abs(r.normal(0,1.2)))*mm; b=(4.3+abs(r.normal(0,1.2)))*mm; g=lambda s=1.2: np.clip(r.normal(0,s),-2.2,2.2)*mm
        Q+=[x[i]+jx+lean[i]+g(),j*ch+t+g(),x[i+1]-jx+lean[i+1]+g(),j*ch+t+g(),x[i+1]-jx-lean[i+1]+g(),(j+1)*ch-b+g(),x[i]+jx-lean[i]+g(),(j+1)*ch-b+g()]
        rad.append(np.clip(r.normal(17,5),8,30)*mm)
Q=np.array(Q,np.float32).reshape(-1,8); n=len(Q); print('stones',n)
wx=spec(N,2.6,14,300,seed=1)*1.5*mm; wy=spec(N,2.6,14,300,seed=2)*1.2*mm
sd,idx,lu,lv=quads(N,Q,np.array(rad),wx,wy,margin=16*mm)
sd=sd+(spec(N,2.1,50,600,seed=5)*.75+spec(N,3,20,120,seed=55)*.55)*mm
d=-sd/mm/1000; stone=ss(-.0008,.0008,d); I=np.maximum(idx,0); pk=lambda a:np.asarray(a,np.float32)[I]
# --- worn tops: cushion with a flat, polished middle
R=pk(np.clip(r.normal(.0145,.0035,n),.008,.022)); q=np.clip(R-d,0,None)
dome=-.55*(R-np.sqrt(np.clip(R*R-np.minimum(q,R)**2,0,None)))-pk(r.uniform(.0008,.0030,n))*np.clip((lu**2+lv**2)/1.5,0,1.4)
top=pk(np.where(r.random(n)<.07,r.normal(-.0045,.0015,n),r.normal(0,.0014,n))); tx,ty=pk(r.normal(0,.0014,n)),pk(r.normal(0,.0014,n))
grit=photo_detail(N,[('stone_1',352,2006,672,2196),('stone_2',350,1996,670,2186)],2.05,14,177,flat=9); gl=grit@np.array([.3,.5,.2],np.float32); gl/=gl.std()
gr=pk(r.uniform(.45,1.35,n))                                                                # some stones are coarser than others
hew=spec(N,2.5,34,700,seed=7); fine=spec(N,1.0,170,1000,seed=8); pit=ss(1.5,2.7,spec(N,1.1,130,700,seed=9)); scar=np.clip(spec(N,2.4,24,300,seed=10)-1.05,0,None)
# grains 2-5 mm: rounded bumps in a softer matrix
f1,f2,e,cid=voronoi(N,560,seed=12,wx=spec(N,1.4,60,500,seed=13)*1.0,wy=spec(N,1.4,60,500,seed=14)*1.0); grain=np.clip(e/1.7,0,1)
polish=ss(.012,.034,d)*pk(r.uniform(.25,1.,n))                                              # feet have closed the pores in the middle
mic=(hew*.00060+gl*.00022*gr+(grain-.6)*.00022*gr+fine*.00003)*(1-.45*polish)-pit*.0011*(1-.5*polish)-scar*.0011
chip=ss(1.15,2.1,spec(N,2.5,30,400,seed=11))*ss(.020,.002,d)
hs=top+tx*lu+ty*lv+dome+mic-chip*.0036
# --- joints: dark damp sand, grit, a few pebbles; lowest along the middle
fill=spec(N,2.3,6,200,seed=15); hj=-.0118+fill*.0014+spec(N,1.5,90,900,seed=16)*.00055
m=15000; peb=np.zeros((N,N),np.float32); pr=np.clip(r.lognormal(.15,.42,m),.6,3.6)*mm; ellipses(peb,r.random(m)*N,r.random(m)*N,pr,pr*r.uniform(.6,1,m),r.random(m)*6.28,pr/mm*.00060,1,.5,.25,3); hj=hj+peb
k=.0020; hh=np.clip(.5+.5*(hs-hj)/k,0,1); hs2=np.where(d>-.004,hs,-1.); h=np.where(d>-.004,hj*(1-hh)+hs2*hh+k*hh*(1-hh),hj); on=(ss(.35,.65,hh)*ss(-.004,.001,d)).astype(np.float32)
# --- colour, dry
base=np.array([[.345,.318,.283],[.315,.298,.272],[.375,.345,.305],[.285,.274,.262],[.325,.288,.245],[.405,.382,.348],[.300,.268,.236]],np.float32)
ci=r.choice(7,n,p=[.27,.22,.17,.13,.09,.07,.05]); v=np.clip(r.normal(1,.085,n),.78,1.24); alb=(base[ci]*v[:,None])[I]
alb*=np.exp(np.clip(grit*gr[...,None]*.95,-.7,.6)); alb*=(1+.13*(cid-.5)*gr+.035*fine)[...,None]
alb*=(1+.10*spec(N,2.2,12,300,seed=19)*.6)[...,None]
alb=mix(alb,np.minimum(alb*1.13+.008,.7),polish*.55)                                         # worn crowns are paler
dirt=rgb(.090,.074,.056); rim=ss(.0125,.0005,d+.0035*spec(N,2,30,500,seed=20)); alb=mix(alb,dirt,np.clip(rim*.62+pit*.55+chip*.25+scar*.18,0,.85))
alb=mix(alb,dirt*1.5,ss(.6,2.4,spec(N,2.4,7,500,seed=21))*.38)
sand=rgb(.088,.072,.054)*(1+.24*spec(N,1.,120,900,seed=22)+.22*fill)[...,None]; pb=ss(.0008,.0015,peb)[...,None]; pc=(.75+.9*voronoi(N,420,seed=23)[3])[...,None]
sand=sand*(1-pb)+pb*rgb(.225,.200,.168)*pc; moss=ss(.9,1.9,spec(N,2.3,7,400,seed=24))*ss(-1.2,.8,spec(N,1.,100,700,seed=25)); sand=mix(sand,rgb(.048,.066,.024)*np.ones_like(sand),moss*.75)
alb=mix(sand,alb,on)
rough=.80-.20*polish+.05*np.clip(gl,-2,2)*.5+.08*pit; rough=mix(.95+0*rough,rough,on)
save2('pave',h,np.clip(alb,.015,.75),np.clip(rough,.35,1),1-on,T,span=(-.016,.004),ao_r=.020,ao_s=.95,q=(84,83,80),osize=1024)
