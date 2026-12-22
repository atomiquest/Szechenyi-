"""plas: painted lime render of the walls, 2.4 m tile, 2048 px, only features smaller than about 0.3 m. Drips, damp, patches and flakes come from the shader.
plas_o.B = flake field (0..1): the shader peels the paint where it exceeds a threshold that varies over the wall."""
from pack2 import *
N=2048;T=2.4;mm=N/T/1000; r=np.random.default_rng(221)
grain=spec(N,.6,150,1000,seed=1); g2=spec(N,1.6,70,700,seed=2)
st=np.zeros((N,N),np.float32); n=1500; strokes(st,r.random(n)*N,r.random(n)*N,r.uniform(150,480,n),r.random(n)*6.283,r.uniform(.5,1.4,n),r.uniform(55,120,n),r.uniform(.3,.9,n),lines=24,seed=5)
lum=spec(N,2.6,16,160,seed=6); roll=spec(N,1.9,30,500,ax=1.,ay=1.6,seed=7); pock=ss(2.2,3.1,spec(N,1.2,90,500,seed=8))
h=lum*.00034+st*.00034+roll*.00009+g2*.00005+grain*.00003-pock*.0009
w1,w2=spec(N,2.2,12,500,seed=11)*11,spec(N,2.2,12,500,seed=12)*11; e,cid=voronoi(N,30,seed=13,wx=w1,wy=w2)[2:]; fl=np.clip(.52*cid+.26*norm(spec(N,2.3,5,400,seed=14))+.22*np.clip(e/20,0,1),0,1)
base=rgb(.560,.372,.112); deep=rgb(.500,.312,.078); fade=rgb(.590,.418,.158); alb=np.broadcast_to(base,(N,N,3)).copy()
c1=hp(spec(N,2.2,10,500,seed=23),60); c2=hp(spec(N,2.4,8,500,seed=24),70); alb=mix(alb,deep,ss(-.2,3.0,c1/c1.std())*.30); alb=mix(alb,fade,ss(.2,3.2,c2/c2.std())*.26)
alb*=(1+.022*grain+.020*g2+.018*roll)[...,None]; q=hp(h,5)/.0002; alb*=(1+.028*np.clip(q,-2,2))[...,None]; alb=mix(alb,rgb(.17,.125,.07),np.clip(np.clip(-q-.5,0,2)*.07+pock*.45,0,.5))
rough=.80+.03*grain-.05*np.clip(q,-1,1)-.04*ss(-1,2,c1/c1.std()); save2('plas',h,np.clip(alb,.02,.75),np.clip(rough,.55,.98),fl,T,span=(-.002,.002),ao_r=.010,ao_s=.9,q=(84,84,78),osize=1024,nb=.9)
