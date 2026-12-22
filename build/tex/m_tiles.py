"""tile_blue: glazed light-blue gutter tiles 0.24 x 0.12 m, running bond (long side along u). pool_tile: 0.15 m turquoise-white squares. 1.2 m, 1024."""
from common import *
N=1024;T=1.2;mm=N/T/1000
def tiles(name,nx,ny,bond,cols,p,grout,gw,seed,lime_c,lime_a,rmin,kiln,pill,half=False,edgeadd=.05,crz=.35):
    r=np.random.default_rng(seed); w,hh=N/nx,N/ny; Q=[];rr=[]
    for j in range(ny):
        for i in range(nx):
            x=(i+(.5 if (bond and j%2) else 0))*w; y=j*hh; g=lambda s=.45: r.normal(0,s*mm); G=gw*mm/2; dx,dy=g(),g()
            Q+=[x+G+dx+g(.2),y+G+dy+g(.2),x+w-G+dx+g(.2),y+G+dy+g(.2),x+w-G+dx+g(.2),y+hh-G+dy+g(.2),x+G+dx+g(.2),y+hh-G+dy+g(.2)]; rr.append(r.uniform(1.6,3.2)*mm)
    n=nx*ny; ed=spec(N,1.6,60,500,seed=seed+1)*.28*mm
    sd,idx,lu,lv=quads(N,np.array(Q),np.array(rr),ed,ed[::-1].copy(),margin=8*mm); d=-sd/mm/1000; t=ss(-.0004,.0006,d); idx=np.maximum(idx,0); pk=lambda a:np.asarray(a,np.float32)[idx]
    g=spec(N,.5,90,500,seed=seed+2); g2=spec(N,1.6,20,400,seed=seed+3); c1=spec(N,2.4,3,200,seed=seed+4); wav=spec(N,3.0,8,60,seed=seed+5)
    chips=ss(1.6,2.6,spec(N,1.8,25,350,seed=seed+6))*ss(.008,.001,d)*t
    ck=np.zeros((N,N),np.float32)                                  # glaze crazing in some tiles
    e=voronoi(N,60,seed=seed+7,wx=spec(N,2,20,200,seed=seed+8)*4,wy=spec(N,2,20,200,seed=seed+9)*4)[2]; ck=np.exp(-(e/.55)**2)*pk(r.random(n)<crz)*ss(-.6,1.2,c1+g2)*t
    ht=pill*(1-np.clip(lu*lu,0,1)**4)*(1-np.clip(lv*lv,0,1)**4)+wav*.00012+pk(r.normal(0,.00035,n))+pk(r.normal(0,.0003,n))*lu+pk(r.normal(0,.0003,n))*lv
    ht=ht-np.clip(1-d/.0022,0,1)**2*.0010-chips*.0008-ck*.00004+spec(N,2.4,40,300,seed=seed+10)*.000018
    hg=-.0014+g2*.00018+g*.00012; h=hg*(1-t)+ht*t
    cols=np.array(cols,np.float32); ci=r.choice(len(cols),n,p=p); v=np.clip(r.normal(1,.030,n),.92,1.08)
    alb=(cols[ci]*v[:,None])[idx]
    # glaze: pools darker towards the middle, thin and pale at the edges; kiln clouds; pin holes
    edge=ss(.007,.0005,d); alb*=(1+kiln*(.6*c1+.5*spec(N,2.2,12,200,seed=seed+11))+.012*g)[...,None]
    alb=mix(alb,np.minimum(alb*1.25+edgeadd,.85),edge*.45)
    pin=ss(2.5,3.2,spec(N,1.,120,500,seed=seed+12)); alb=mix(alb,rgb(.16,.17,.16),pin*.5*t); alb=mix(alb,rgb(.34,.33,.29),ck*.35)
    alb=mix(alb,rgb(.60,.52,.41)*(1+.08*g)[...,None],chips*.9)
    gc=rgb(*grout)*(1+.14*g2+.10*g+.10*c1)[...,None]; alb=mix(gc,alb,t)
    dirt=ss(-.3,2.2,spec(N,2.2,4,300,seed=seed+13)); alb=mix(alb,rgb(.13,.115,.085),(1-t)*dirt*.55)
    # lime scale: rims along the joints, dried drops
    li=np.clip(ss(.2,2.2,spec(N,2.2,4,400,seed=seed+14))*(.35+.65*np.exp(-d/.012))*ss(-1.2,1.2,spec(N,1.,50,500,seed=seed+15)),0,1)*t
    m=700; ring=np.zeros((N,N),np.float32); R=r.uniform(1.2,5.,m)*mm; x,y=r.random(m)*N,r.random(m)*N; ellipses(ring,x,y,R,R*r.uniform(.8,1,m),r.random(m)*6,1.,1,.5,.25,3)
    ring=np.exp(-((ring-.35)/.17)**2)*ss(-.2,1.5,c1)*t; li=np.clip(li+ring*.35,0,1)
    alb=mix(alb,rgb(*lime_c),li*lime_a)
    film=ss(-1.,1.2,spec(N,2.4,4,200,seed=seed+16))
    rough=rmin+.05*np.clip(wav,-1,1)*.4+.30*li+.45*chips+.05*ck+.02*g2+.04*film; rough=mix(.62-.28*film+.05*g,rough,t); rough=np.clip(rough,.05,.9)
    alb=np.clip(alb,.004 if half else .02,.85)
    if half: dn=lambda a:cv2.resize(a,(N//2,N//2),interpolation=cv2.INTER_AREA); h,alb,rough=dn(h),dn(alb),dn(rough)
    save_set(name,h,alb,rough,0,T,ao_r=.006,ao_s=.9,ns=1.,q=(88,86,84))
import sys; want=sys.argv[1:] or ['tile_blue','pool_tile','tile_dark']
if 'tile_blue' in want: tiles('tile_blue',5,10,True,[[.275,.492,.602],[.300,.515,.618],[.255,.470,.588],[.318,.528,.618]],[.42,.28,.2,.1],(.44,.415,.36),5.0,51,(.66,.69,.68),.55,.10,.045,.0007)
if 'pool_tile' in want: tiles('pool_tile',8,8,False,[[.510,.718,.707],[.548,.742,.727],[.480,.695,.688],[.585,.758,.743]],[.4,.3,.18,.12],(.52,.545,.52),4.0,71,(.74,.77,.75),.40,.12,.030,.0004)
# glossy blue-green waterline tiles of the Venus cascade
if 'tile_dark' in want: tiles('tile_dark',8,8,False,[[.0110,.0400,.0480],[.0140,.0480,.0540],[.0085,.0320,.0410],[.0170,.0540,.0560]],[.42,.27,.21,.10],(.300,.315,.290),4.0,91,(.36,.40,.38),.22,.16,.040,.0005,half=True,edgeadd=.006,crz=.2)
