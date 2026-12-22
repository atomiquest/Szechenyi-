"""iron_green, iron_black (1 m, 512), copper_dark (2 m, 1024), roof_zinc (2 m, 512), brass (.5 m, 512), wood_door (1 m, 512). orm.B = metalness."""
from common import *
import sys
def dn(a): return cv2.resize(a,(a.shape[1]//2,a.shape[0]//2),interpolation=cv2.INTER_AREA)
def paint(name,col,col2,seed,chipk):
    """many coats of oil paint on cast iron: orange-peel, brush sags, chips to primer/rust, beads of condensation"""
    N=1024;T=1.;mm=N/T/1000; r=np.random.default_rng(seed)
    g=spec(N,.6,80,450,seed=seed); g2=spec(N,1.8,20,400,seed=seed+1); cast=spec(N,2.6,8,120,seed=seed+2); br=spec(N,1.8,12,400,ax=1.,ay=5,seed=seed+3); c1=spec(N,2.3,3,200,seed=seed+4)
    f=spec(N,2.0,14,450,seed=seed+5)+.55*c1; ch=ss(chipk,chipk+.12,f); old=ss(chipk-.55,chipk-.47,spec(N,2.0,14,450,seed=seed+5)*1+.55*c1)-ch   # lost top coat, earlier chips painted over
    ring=ss(chipk-.16,chipk,f)*(1-ch)
    m=260; bub=np.zeros((N,N),np.float32); R=np.exp(r.uniform(np.log(1.),np.log(4),m))*mm; ellipses(bub,r.random(m)*N,r.random(m)*N,R,R*r.uniform(.7,1,m),r.random(m)*6,1.,1,1.,.2,2)
    m=2600; bd=np.zeros((N,N),np.float32); R=np.clip(r.pareto(2.2,m)*.5+.45,.45,3.)*mm; ellipses(bd,r.random(m)*N,r.random(m)*N,R,R*r.uniform(.85,1,m),r.random(m)*6,R/mm*.00042,1,.6,.08,7)
    ht=cast*.00022+br*.000050+g2*.000030+bub*.00022*(1-ch); h=ht-ch*(.00042+.00006*g)-np.clip(old,0,1)*.00016; rust=spec(N,1.2,40,450,seed=seed+6); h+=ch*rust*.00009; h+=bd*(1-ch*.7)
    alb=np.broadcast_to(rgb(*col),(N,N,3)).copy(); alb=mix(alb,rgb(*col2),ss(-1,2,c1+.4*br)*.6); alb*=(1+.05*g2+.03*g)[...,None]
    alb=mix(alb,rgb(*col2)*1.5,ring*.35); alb=mix(alb,rgb(.17,.062,.022)*np.ones_like(alb)*(1+.35*rust)[...,None],ch*.92)
    halo=np.clip(blur(ch,3)*2.2-ch,0,1)+.7*np.clip(blur(ch,2.5,16)*2.5-ch,0,.6)*ss(-1,1,br); alb=mix(alb,rgb(.115,.052,.022),np.clip(halo*.42,0,.6))
    dust=ss(.0,2.4,spec(N,2.1,4,400,seed=seed+7)); alb=mix(alb,rgb(.19,.18,.155),dust*.05); alb=np.clip(alb,.008,.6)
    drop=ss(.00005,.0002,bd); film=ss(-1.2,1.4,spec(N,2.4,4,200,seed=seed+8))
    rough=(.46 if name=='iron_green' else .40)-.15*film+.10*dust+.03*g2; rough=mix(rough,.82+0*rough,ch); rough=mix(rough,.05+0*rough,drop*.9); rough=np.clip(rough,.05,.95)
    save_set(name,dn(h),dn(alb),dn(rough),dn(ch*.12),T,ao_r=.005,ao_s=.8,ns=1.,q=(88,86,84))
def copper():
    """the big dome: very dark brown sheet in level courses 0.5 m high, plates 1.0 m long in running bond, flat-locked seams"""
    N=1024;T=2.;mm=N/T/1000; r=np.random.default_rng(131); jj,ii=np.mgrid[0:N,0:N].astype(np.float32)+.5; PH=N/4; PW=N/2
    w1,w2=spec(N,3,3,40,seed=1)*.7,spec(N,3,3,40,seed=21)*.7; y=jj+w1; row=np.floor(y/PH).astype(int)%4; ey=y%PH
    off=np.array([.02,.53,.0,.48],np.float32)[row]*PW; x=ii+off+w2; col=np.floor(x/PW).astype(int)%2; ex=x%PW; pk=lambda s_,q:np.random.default_rng(s_).normal(0,q,(4,2)).astype(np.float32)[row,col]
    dy=np.minimum(ey,PH-ey)/mm/1000; dx=np.minimum(ex,PW-ex)/mm/1000; u=ex/PW-.5; v=ey/PH-.5
    g=spec(N,.6,90,500,seed=2); g2=spec(N,1.7,20,450,seed=3); c1=spec(N,2.4,3,250,seed=4); oil=spec(N,3.2,4,16,seed=5); dents=ss(1.2,2.6,spec(N,2.8,8,80,seed=6))
    low=PH-ey; lapy=ss(.024,.021,low/mm/1000); lapx=ss(.020,.017,(PW-ex)/mm/1000)*(1-lapy)        # folded edge lies on the plate below / beside it
    seam=np.maximum(np.exp(-(dy/.0022)**2),np.exp(-(dx/.0020)**2))
    h=oil*.0009+pk(1,.0009)+pk(2,.0012)*u+pk(3,.0016)*v+lapy*.0022+lapx*.0018-seam*.0026-(u*u+v*v)*.0014+g2*.00007+g*.00004-dents*.0006
    alb=np.broadcast_to(rgb(.050,.0335,.0275),(N,N,3)).copy()
    alb=mix(alb,rgb(.074,.043,.031),ss(-.2,2.2,c1)*.55); alb=mix(alb,rgb(.050,.048,.044),ss(-.2,2.3,spec(N,2.2,4,300,ax=1,ay=3,seed=7))*.60); alb*=(np.exp(pk(4,.13))*(1+.07*g2+.05*g))[...,None]
    band=spec(N,2.,4,400,ax=1,ay=9,seed=8); brk=ss(-1.5,1.2,spec(N,1.5,30,480,ax=1,ay=2,seed=9)); D=drips(N,r,130,.15*N/T,1.0*N/T,2*mm,14*mm,.2,1.,.02)
    ver=np.clip(ss(1.0,2.8,band+.5*c1)*.7+.4*D*ss(-.2,1.6,c1)+.35*np.exp(-dy/.012)*ss(.1,1.8,spec(N,2,6,300,seed=10)),0,1)*brk; alb=mix(alb,rgb(.105,.125,.105)*np.ones_like(alb)*(1+.10*g2)[...,None],ver*.34)
    soot=ss(.2,2.2,spec(N,2.2,4,400,ax=1,ay=2,seed=11)); alb=mix(alb,rgb(.020,.018,.017),soot*.40); edge=np.exp(-((dy-.0045)/.0022)**2)+.7*np.exp(-((dx-.004)/.002)**2)
    alb=mix(alb,rgb(.120,.080,.060),np.clip(edge,0,1)*.38*ss(-1.2,1.2,g2+.6*c1)); alb=mix(alb,rgb(.011,.009,.008),np.clip(seam,0,1)*.8)
    rough=.46+.18*ver+.10*soot+.04*g2+pk(5,.035)-.05*np.clip(edge,0,1)-.07*ss(-.5,1.5,spec(N,2.4,4,200,seed=12)); metal=np.clip(.50*(1-.8*ver)*(1-.6*soot)*(1-.8*np.clip(seam,0,1)),0,1)
    save_set('copper_dark',h,np.clip(alb,.008,.5),np.clip(rough,.25,.9),metal,T,ao_r=.02,ao_s=.9,ns=1.,q=(88,86,84))
def zinc():
    N=1024;T=2.;mm=N/T/1000; jj,ii=np.mgrid[0:N,0:N].astype(np.float32)+.5; r=np.random.default_rng(141)
    P1=N/4; wob=spec(N,3,3,30,seed=1)*.6; ds=np.abs((ii+wob+P1/2)%P1-P1/2)/mm/1000; bay=(np.floor((ii+wob+P1/2)/P1).astype(int))%4
    g=spec(N,.6,90,480,seed=2); g2=spec(N,1.7,20,450,seed=3); c1=spec(N,2.4,3,250,seed=4); oil=spec(N,3.2,3,14,ax=1.6,ay=1,seed=5); seam=ss(.012,.008,ds); fil=np.exp(-np.clip(ds-.012,0,1)/.012)
    h=oil*.0010+seam*.022+fil*(1-seam)*.0008+g2*.00006+g*.00004
    sp=voronoi(N,70,seed=6,wx=spec(N,2,10,200,seed=7)*3,wy=spec(N,2,10,200,seed=8)*3)[3]
    alb=np.broadcast_to(rgb(.330,.335,.335),(N,N,3)).copy(); alb*=((1+.05*(sp-.5)+.05*g2+.04*g)*np.array([1.,.95,1.05,.98],np.float32)[bay])[...,None]; alb=mix(alb,rgb(.44,.45,.45),ss(-.2,2.2,c1)*.5)
    D=drips(N,r,170,.15*N/T,1.5*N/T,2*mm,18*mm,.2,1.,.02); band=spec(N,2.,4,400,ax=1,ay=9,seed=9); brk=ss(-1.5,1.2,spec(N,1.5,30,480,ax=1,ay=2,seed=10))
    v=np.clip(.6*D+.6*ss(0,2.4,band)+.5*fil*(1-seam)*ss(-1,1.5,c1),0,1)*brk; alb=mix(alb,rgb(.135,.130,.115),v*.62); alb=mix(alb,rgb(.52,.53,.52),ss(.9,2.4,spec(N,2.2,5,400,ax=1,ay=2,seed=11))*brk*.35); alb=mix(alb,rgb(.16,.10,.055),ss(1.6,2.8,spec(N,2.,6,400,ax=1,ay=2,seed=12))*.5)
    rough=.52+.14*v+.05*g2+.05*(sp-.5); metal=np.clip(.62*(1-.8*v),0,1)
    save_set('roof_zinc',dn(h),dn(np.clip(alb,.03,.7)),dn(np.clip(rough,.3,.9)),dn(metal),T,ao_r=.03,ao_s=.9,ns=1.,q=(88,86,84))
def brass():
    N=1024;T=.5;mm=N/T/1000; r=np.random.default_rng(151); g=spec(N,.6,90,480,seed=1); g2=spec(N,1.8,15,400,seed=2); c1=spec(N,2.4,3,250,seed=3)
    br=spec(N,.9,60,500,ax=.03,ay=1.,seed=4); sc=np.zeros((N,N),np.float32); m=420; x,y=r.random(m)*N,r.random(m)*N; th=np.where(r.random(m)<.7,r.normal(0,.12,m),r.random(m)*6.28); l=np.exp(r.uniform(np.log(12),np.log(260),m))
    capsules(sc,x,y,x+np.cos(th)*l,y+np.sin(th)*l,.7,.5,r.uniform(.2,1,m),.1,mode=1); m=320; dp=np.zeros((N,N),np.float32); R=np.exp(r.uniform(np.log(1),np.log(6),m)); ellipses(dp,r.random(m)*N,r.random(m)*N,R,R*r.uniform(.6,1,m),r.random(m)*6,1.,1,1.,.3,3)
    h=br*.0000050+spec(N,2.8,4,60,seed=5)*.000045-sc*.000022-dp*.00006+g*.0000025
    tar=np.clip(ss(-.8,3.2,spec(N,3.0,3,120,seed=3)+.12*g2)+.5*dp,0,1); spot=ss(2.6,3.6,spec(N,1.7,20,480,seed=6)+.4*c1)
    alb=np.broadcast_to(rgb(.800,.560,.220),(N,N,3)).copy(); alb=mix(alb,rgb(.50,.300,.105),tar*.42); alb*=(1+.02*g+.025*br)[...,None]; alb=mix(alb,rgb(.16,.090,.040),spot*.65); alb=mix(alb,rgb(.30,.42,.30),ss(2.0,2.9,spec(N,1.8,14,480,seed=7))*.4)
    smear=ss(-.8,1.8,spec(N,2.2,4,300,ax=.7,ay=1,seed=8)); rough=.22+.12*smear+.13*tar+.25*spot+.03*br+.12*sc; metal=1-.55*spot-.15*tar
    m=900; bd=np.zeros((N,N),np.float32); R=np.clip(r.pareto(2.2,m)*.35+.3,.3,1.8)*mm; ellipses(bd,r.random(m)*N,r.random(m)*N,R,R*.95,0.,R/mm*.00032,1,.6,.06,7); h+=bd; dr=ss(.00004,.00015,bd); rough=mix(rough,.05+0*rough,dr*.8)
    save_set('brass',dn(h),dn(np.clip(alb,.03,.9)),dn(np.clip(rough,.06,.8)),dn(np.clip(metal,0,1)),T,ao_r=.002,ao_s=.6,ns=1.,q=(88,86,84))
def wood():
    """varnished oak joinery: vertical boards 0.125 m, quarter and flat sawn grain, worn varnish"""
    N=1024;T=1.;mm=N/T/1000; r=np.random.default_rng(161); jj,ii=np.mgrid[0:N,0:N].astype(np.float32)+.5; nb=8; P1=N/nb
    bd=(ii//P1).astype(int); u=(ii%P1)/P1-.5; de=(.5-np.abs(u))*P1/mm/1000; V=2*np.pi*jj/N; g=spec(N,.6,90,480,seed=1); c1=spec(N,2.4,3,200,seed=2)
    pk=lambda a:np.asarray(a,np.float32)[bd]; w=spec(N,3.0,2,60,ax=1,ay=5,seed=3); w2=spec(N,2.6,3,120,ax=1,ay=7,seed=4)
    # growth rings: the board is a plane cut through a slightly bent trunk
    x0=pk(r.uniform(-1.1,1.1,nb)); dep=pk(r.uniform(.15,.9,nb)); ph=pk(r.random(nb)*6.28); xx=u-x0+.05*w; zz=dep+.10*np.sin(V+ph)+.06*np.sin(2*V+ph*2)+.05*w
    R=np.sqrt(xx**2+zz**2)*17+.35*w2; fr=R-np.floor(R); late=ss(.45,.95,fr)*ss(1.,.965,fr); fib=spec(N,1.1,50,500,ax=1.,ay=.035*28,seed=5); fib=spec(N,1.1,60,500,ax=1,ay=18,seed=6)
    pores=ss(.9,2.2,spec(N,.8,90,480,ax=1,ay=14,seed=7))*(.35+.65*ss(.45,.05,fr)); ray=ss(1.5,2.6,spec(N,1.5,20,300,ax=.6,ay=2.5,seed=8))*pk((r.random(nb)<.4)*1.)
    alb=mix(np.broadcast_to(rgb(.250,.125,.052),(N,N,3)).copy(),rgb(.130,.058,.022),late*.62+.12); alb*=(pk(np.clip(r.normal(1,.13,nb),.75,1.25))*(1+.13*fib+.05*g+.06*c1))[...,None]; alb=mix(alb,rgb(.045,.022,.010),pores*.62); alb=mix(alb,rgb(.30,.17,.08),ray*.35)
    gap=ss(.0022,.0010,de); wear=ss(.9,2.3,spec(N,2.2,5,400,ax=1,ay=2.6,seed=9)); alb=mix(alb,rgb(.27,.20,.135)*np.ones_like(alb)*(1+.15*fib)[...,None],wear*.5); alb=mix(alb,rgb(.018,.012,.008),gap*.9); alb=mix(alb,alb*.55,np.exp(-de/.006)*.5)
    h=w*.00022-late*0-pores*.00011*(1+wear)+fib*.000028+late*.00005-np.clip(1-de/.004,0,1)**2*.0016-gap*.004+g*.000012
    rough=.33+.30*wear+.10*pores+.10*ss(-.5,2,c1)+.03*g; rough=mix(rough,.8+0*rough,gap)
    save_set('wood_door',dn(h),dn(np.clip(alb,.01,.6)),dn(np.clip(rough,.2,.9)),0,T,ao_r=.008,ao_s=1.,ns=1.,q=(88,86,84))
J=dict(iron_green=lambda:paint('iron_green',(.0125,.0460,.0465),(.0175,.0580,.0580),101,3.25),iron_black=lambda:paint('iron_black',(.017,.017,.018),(.026,.026,.028),121,3.05),copper_dark=copper,roof_zinc=zinc,brass=brass,wood_door=wood)
for k in (sys.argv[1:] or J): J[k]()
