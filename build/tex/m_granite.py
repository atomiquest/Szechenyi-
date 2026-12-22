"""granite: bush-hammered grey-beige granite rim slabs, slab joints on the integer-metre grid (u and v = 0, 1), dark wet film. 2 m, 1024."""
from common import *
N=1024;T=2.;mm=N/T/1000; r=np.random.default_rng(41)
# mineral mosaic: feldspar / quartz / mica crystals 2-6 mm
wx,wy=spec(N,1.5,40,400,seed=1)*1.2,spec(N,1.5,40,400,seed=2)*1.2
up=lambda a:cv2.resize(a,(2*N,2*N),interpolation=cv2.INTER_CUBIC)*2; dn=lambda a:cv2.resize(a,(N,N),interpolation=cv2.INTER_AREA)
cid=voronoi(2*N,400,seed=3,wx=up(wx),wy=up(wy))[3]; cid2=voronoi(2*N,230,seed=4,wx=up(wx),wy=up(wy))[3]     # 2x supersampled mosaic
g=spec(N,.5,100,500,seed=5); g2=spec(N,1.5,30,400,seed=6); c1=spec(N,2.4,3,200,seed=7); und=spec(N,3,3,40,seed=8)
# joints: 6 mm mortar lines at integer metres, arrises slightly rounded and chipped
jj,ii=np.mgrid[0:N,0:N].astype(np.float32)+.5; P1=N/2
dist=lambda p,w: np.abs((p+w+P1/2)%P1-P1/2)
wj=spec(N,2.5,6,300,seed=9)*.9; dj=np.minimum(dist(ii,wj),dist(jj,wj))/mm/1000   # metres to joint centre
chip=ss(1.0,2.2,spec(N,2.2,20,300,seed=10))*ss(.022,.004,dj); da=dj-.0032-chip*.006
joint=ss(.0012,-.0008,da)
sid=(np.floor(ii/P1).astype(int)%2)+2*(np.floor(jj/P1).astype(int)%2); tone=np.array([.96,1.05,1.02,.97],np.float32)[sid]; lift=np.array([0,.0008,-.0006,.0004],np.float32)[sid]
# bush hammering: rows of small crushed pits
hx,hy=spec(N,1.5,30,300,seed=11)*1.5,spec(N,1.5,30,300,seed=12)*1.5
b1,_,be,_=voronoi(N,250,jit=.85,seed=13,wx=hx,wy=hy); pit=1-np.clip(b1/(N/250*.62),0,1)
arris=np.clip(1-da/.007,0,1)
h=und*.0006+lift+spec(N,2.2,25,300,seed=14)*.00038+g*.00016-pit*.00075*(1-.7*ss(.03,.012,dj))-arris**2*.0030
h=np.where(joint>0,h*(1-joint)+joint*(-.0042+spec(N,1.6,60,500,seed=15)*.0005),h).astype(np.float32)
# colour
pal=np.array([[.50,.455,.375],[.42,.385,.33],[.345,.325,.29],[.55,.52,.455],[.27,.25,.22],[.095,.09,.085]],np.float32)
k=np.digitize(cid,[.28,.50,.68,.82,.905]); alb=dn(pal[k])*(1+.10*g)[...,None]
alb=mix(alb,rgb(.47,.40,.315)*np.ones_like(alb),dn(ss(.78,.86,cid2))*.45)
alb*=((1+.035*c1+.05*g2)*tone)[...,None]
alb=mix(alb,alb*rgb(.52,.48,.42),np.clip(pit*.55,0,1)*.8)
stain=ss(.2,2.4,spec(N,2.3,3,400,seed=16)); alb=mix(alb,rgb(.13,.10,.066),stain*.28)
lime=ss(.9,2.3,spec(N,2.2,4,400,seed=17))*ss(-.8,1.2,spec(N,1.2,60,500,seed=18)); alb=mix(alb,rgb(.60,.585,.54),lime*.22)
alb=mix(alb,rgb(.34,.32,.28)*(1+.16*g2)[...,None],joint*.9)
alb=mix(alb,rgb(.12,.105,.08),np.exp(-((da-.001)/.0035)**2)*.35)
# wet film
low=ss(1.5,-1.6,und*.6+.75*spec(N,2.3,5,300,seed=19)); film=np.clip(.62+.36*low+.20*pit+.25*joint,0,1)
alb=mix(alb,np.clip(alb,0,1)**1.25*.66,film*.95)
pool=ss(.68,.95,low+.10*pit); rough=.72-.40*film+.05*g; rough=mix(rough,.10+0*rough,pool*.75); rough=np.clip(rough,.07,.9)
h=h*(1-.0*pool)+0; hb=blur(h,1.6); h=h*(1-.6*pool)+hb*.6*pool
save_set('granite',h,np.clip(alb,.012,.75),rough,0,T,ao_r=.010,ao_s=.9,ns=1.,q=(86,84,82))
