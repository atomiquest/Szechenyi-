"""stone_grey: rough-faced (rock-faced) base course, blocks 1.0 x 0.5 m, running bond, joints at v = 0, .5, 1 .. 2 m, 1024."""
from common import *
N=1024;T=2.;mm=N/T/1000; r=np.random.default_rng(61); nx,ny=2,4; w,hh=N/nx,N/ny; Q=[]
for j in range(ny):
    for i in range(nx):
        x=(i+(.5 if j%2 else 0))*w; y=j*hh; g=lambda: r.normal(0,1.2*mm); G=5*mm
        Q+=[x+G+g(),y+G+g(),x+w-G+g(),y+G+g(),x+w-G+g(),y+hh-G+g(),x+G+g(),y+hh-G+g()]
n=nx*ny; ex,ey=spec(N,2.2,10,300,seed=1)*2.0*mm,spec(N,2.2,10,300,seed=2)*2.0*mm
sd,idx,lu,lv=quads(N,np.array(Q),7*mm,ex,ey,margin=16*mm); d=-sd/mm/1000; t=ss(-.001,.0015,d); idx=np.maximum(idx,0); pk=lambda a:np.asarray(a,np.float32)[idx]
g=spec(N,.5,90,500,seed=3); g2=spec(N,1.5,25,400,seed=4); c1=spec(N,2.1,5,300,seed=5)
# hewn boss: planar fracture facets of several sizes
def facets(k,seed,amp):
    f1,f2,e,cid=voronoi(N,k,seed=seed,wx=spec(N,2.2,8,200,seed=seed+1)*N/k*.22,wy=spec(N,2.2,8,200,seed=seed+2)*N/k*.22)
    a=cid*6.283*7; jj,ii=np.mgrid[0:N,0:N].astype(np.float32); return ((np.cos(a)*np.sin(ii*0+cid*40)+0)*0+cid-.5)*amp*ss(0,N/k*.16,e)+np.clip(f1/(N/k),0,1)*(-amp)*.9
boss=ss(.004,.050,d+spec(N,2.4,8,200,seed=6)*.004)
F=facets(14,10,.0062)+facets(30,20,.0026)+facets(80,30,.0009)
rough_h=spec(N,2.7,5,400,seed=7)*.0020+F+g2*.00036+g*.00018
hs=boss*.0100+rough_h*(.30+.70*boss)-np.clip(1-d/.010,0,1)**2*.0045
pores=ss(1.5,2.6,spec(N,1.2,60,450,seed=8)); hs-=pores*.0011
hj=-.0110+g2*.0007+g*.0004; h=hj*(1-t)+hs*t
base=np.array([[.350,.328,.282],[.338,.320,.280],[.362,.337,.287],[.332,.311,.268]],np.float32)[r.integers(0,4,n)]*np.clip(r.normal(1,.025,n),.95,1.05)[:,None].astype(np.float32)
alb=base[idx]*(1+.06*g+.09*g2+.07*c1)[...,None]
alb=mix(alb,rgb(.45,.41,.33)*np.ones_like(alb),ss(.2,2.4,spec(N,2.2,6,400,seed=9))*.45)
alb=mix(alb,rgb(.25,.18,.105),ss(.4,2.6,spec(N,2.2,5,300,seed=11))*.45)
hp=(h-blur(h,8))/.0022; alb*=(1+.10*np.clip(hp,-1.6,1.6))[...,None]; alb=mix(alb,rgb(.11,.095,.07),np.clip(np.clip(-hp-.3,0,2)*.16+pores*.45,0,.7))
band=spec(N,2.,3,300,ax=1,ay=7,seed=12); D=drips(N,r,90,.15*N/T,1.1*N/T,3*mm,16*mm,.2,1.,.03); brk=ss(-1.6,1,spec(N,1.6,20,450,ax=1,ay=1.8,seed=13))
veil=np.clip(ss(0,2.3,band)*.7+.7*D,0,1.2)*brk; alb=mix(alb,rgb(.115,.11,.09),np.clip(veil*.72,0,.8))
eff=ss(1.,2.5,spec(N,2.3,4,400,seed=14))*brk; alb=mix(alb,rgb(.55,.53,.47),eff*.45)
alg=ss(.8,2.2,spec(N,2.2,4,300,seed=15)+.5*(1-t))*ss(-.8,1.4,g2); alb=mix(alb,rgb(.085,.105,.045),alg*.40)
mort=rgb(.33,.305,.255)*(1+.14*g2+.08*g)[...,None]; alb=mix(mort,alb,t); alb=mix(alb,rgb(.13,.115,.085),(1-t)*ss(-.6,1.6,c1)*.6)
rough=.88+.03*g-.16*np.clip(veil,0,1)+.03*g2; rough=np.clip(rough,.5,.98)
save_set('stone_grey',h,np.clip(alb,.02,.7),rough,0,T,ao_r=.035,ao_s=1.,ns=1.,q=(86,84,82))
