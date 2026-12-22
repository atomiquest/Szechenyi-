"""gran: washed fine granite / exposed aggregate of the copings and kerbs, WITHOUT joints (the shader cuts the slabs). 1.5 m, 2048 px, dry colours.
gran_o.B = share of dark, dense crystals (they stay glossy when the stone dries)."""
from pack2 import *
N=2048;T=1.5;mm=N/T/1000; r=np.random.default_rng(241)
wx,wy=spec(N,1.5,60,700,seed=1)*2.0,spec(N,1.5,60,700,seed=2)*2.0
e1,c1=voronoi(N,330,seed=3,wx=wx,wy=wy)[2:]; e2,c2=voronoi(N,560,seed=4,wx=wx,wy=wy)[2:]
g=spec(N,.5,200,1000,seed=5); g2=spec(N,1.5,50,700,seed=6); low=spec(N,2.4,6,200,seed=7)
bump=np.clip(e1/2.6,0,1); b2=np.clip(e2/1.6,0,1)
pit=ss(1.55,2.7,spec(N,1.2,140,800,seed=8)); wear=ss(-.6,1.6,spec(N,2.2,6,300,seed=9))
h=(bump-.6)*.00042*(1-.55*wear)+(b2-.5)*.00014+spec(N,2.4,30,500,seed=10)*.00022+g*.00004-pit*.0009
pal=np.array([[.385,.350,.300],[.335,.310,.275],[.290,.275,.250],[.450,.420,.370],[.230,.215,.195],[.110,.104,.098]],np.float32)
k=np.digitize(c1,[.27,.50,.69,.82,.925]); alb=pal[k]; dark=(k==5).astype(np.float32); alb=alb*(1-.35*(1-ss(0,1.8,e1)))[...,None]
alb=mix(alb,pal[np.digitize(c2,[.3,.55,.75,.88,.97])],np.full((N,N),.35,np.float32)); alb*=(1+.07*g+.05*g2+.035*low)[...,None]
alb=mix(alb,rgb(.105,.090,.070),np.clip(pit*.62+ss(-.55,-1.4,h/.0003)*.25,0,.8)); alb=mix(alb,alb*1.07+.012,wear*.5)
rough=.74-.12*wear+.05*g2*.5-.10*dark+.08*pit
dn=lambda a:cv2.resize(a.astype(np.float32),(N//2,N//2),interpolation=cv2.INTER_AREA)
save2('gran',h,np.clip(alb,.02,.7),np.clip(rough,.3,1),dark,T,span=(-.003,.003),ao_r=.006,ao_s=.9,q=(80,80,74),osize=1024,nb=.7)
