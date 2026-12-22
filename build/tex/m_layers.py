"""surf_layers.jpg: 512 x (512 * 7), one texture array. Tileable in x and y.
0 noise A  : R soft fBm (2-40 cycles), G finer fBm (7-180), B rain streaks (down = +row)
1 noise B  : R flake field (cellular, sharp borders), G hairline cracks, B grain
2 sandstone: R,G normal xy (OpenGL Y+), B albedo / cavity (0.5 = neutral). 0.25 m
3 plaster  : same, 0.30 m      4 crystals (marble, granite): same, 0.20 m      5 paint on iron: same, 0.20 m      6 drops: normal, B = drop. 0.15 m"""
from pack2 import *
from common import drips, walks, photo_detail
S=512; N=1024
dn=lambda a:cv2.resize(a.astype(np.float32),(S,S),interpolation=cv2.INTER_AREA)
u=lambda a,p=.4:norm(a.astype(np.float32),p)
def flat(a):   # equalise: mean .5, uniform spread, so that thresholds in the shader mean area shares
    r=np.argsort(np.argsort(a.ravel())).reshape(a.shape)/a.size; return (.55*r+.45*u(a)).astype(np.float32)
L=[]
r=np.random.default_rng(301)
A=flat(spec(S,2.7,2,40,seed=1)); B=flat(spec(S,2.1,7,180,seed=2)+.25*spec(S,2.4,20,240,seed=3))
st=.55*spec(N,1.5,6,420,ax=1.,ay=16,seed=4)+.45*spec(N,1.7,14,480,ax=1,ay=9,seed=5); D=drips(N,r,190,.25*N,1.1*N,2.2,13,.2,1.,.012); D2=drips(N,r,520,.08*N,.6*N,1.2,3.6,.2,1.,.02)
st=np.clip(ss(-1.,2.6,st)*.55+D*.55+D2*.42,0,1.25)*(.55+.45*ss(-1.6,1.,spec(N,1.7,24,480,ax=1,ay=2,seed=6))); L.append([A,B,u(dn(st),.2)])
w1,w2=spec(N,2.3,10,300,seed=11)*9,spec(N,2.3,10,300,seed=12)*9
f1,f2,e,cid=voronoi(N,26,seed=13,wx=w1,wy=w2); fl=.55*cid+.25*flat(spec(N,2.4,5,300,seed=14))+.20*np.clip(e/14,0,1); fl=np.maximum(fl*.98,.0)
ck=np.zeros((N,N),np.float32); capsules(ck,*walks(r,N,20,lambda q:q.uniform(160,900),7,.11,lambda q:q.uniform(.75,1.2),lambda q:q.uniform(.5,1.),persist=.35,bias=.16),mode=1)
capsules(ck,*walks(r,N,46,lambda q:q.uniform(40,240),5,.17,lambda q:q.uniform(.6,.9),lambda q:q.uniform(.3,.8),persist=.3,bias=.1),mode=1)
e2=voronoi(N,15,seed=15,wx=spec(N,3.4,10,70,seed=16)*13,wy=spec(N,3.4,10,70,seed=17)*13)[2]; ck=np.maximum(ck,np.exp(-(e2/1.0)**2)*.75*ss(-.1,1.0,spec(N,2.4,3,40,seed=18)))
L.append([u(dn(fl),.3),np.clip(cv2.resize(ck,(S,S),interpolation=cv2.INTER_AREA)*1.7,0,1),u(spec(S,.0,40,900,seed=19))])
def det(h,T,alb,amp):
    """h metres at N px over T metres; amp: albedo contrast"""
    n=nrm(h.astype(np.float32),T,1.); s=np.degrees(np.arccos(n[...,2])).mean(); n=np.stack([dn(n[...,0]),dn(n[...,1])],-1); print('  slope %.1f deg'%s); a=dn(alb); a=(a-a.mean())/a.std(); return [n[...,0]*.5+.5,n[...,1]*.5+.5,np.clip(.5+a*amp,0,1)]
# sandstone: rounded quartz grains 0.6-3 mm in a sunken matrix, pores
T=.25; mm=N/T/1000; wx,wy=spec(N,1.5,30,400,seed=21)*3,spec(N,1.5,30,400,seed=22)*3
e1,c1=voronoi(N,96,seed=23,wx=wx,wy=wy)[2:]; e3,c3=voronoi(N,190,seed=24,wx=wx,wy=wy)[2:]
big=c1>.55; g1=np.sqrt(np.clip(e1/(.62*N/96),0,1))*big; g3=np.sqrt(np.clip(e3/(.6*N/190),0,1)); po=ss(1.35,2.5,spec(N,1.6,20,260,seed=25))
h=g1*(.35+.65*c1)*.00042+g3*.00017*(1-.6*big)+spec(N,1.7,20,500,seed=26)*.00005-po*.00085; al=(g1*(c1-.2)*1.1+.45*g3*(c3-.3)+.18*spec(N,1.,60,500,seed=27)-po*1.5-.55*(1-np.maximum(g1,g3)))
L.append(det(h,T,al,.17))
# plaster: fine lime sand dragged by the float
T=.30; dr=spec(N,1.3,30,500,ax=1.,ay=.45,seed=31); gr=spec(N,1.0,90,430,seed=32); po=ss(2.1,3.0,spec(N,1.4,40,300,seed=33)); lum=spec(N,2.6,5,80,seed=34)
h=lum*.00016+dr*.000042+gr*.000020-po*.00034-np.clip(1-np.abs(spec(N,1.6,20,300,ax=1,ay=.3,seed=35))*3,0,1)*.000045; al=gr*.55+dr*.35+lum*.35-po*2.2
L.append(det(h,T,al,.11))
# crystals
T=.20; e1,c1=voronoi(N,130,seed=41,wx=spec(N,1.5,40,400,seed=42)*2.4,wy=spec(N,1.5,40,400,seed=43)*2.4)[2:]; po=ss(1.7,2.8,spec(N,1.5,30,300,seed=44))
jj,ii=np.mgrid[0:N,0:N].astype(np.float32); a=c1*62.8; tilt=np.clip(e1/4,0,1)*(np.cos(a)*spec(N,3,40,200,seed=45)+np.sin(a)*spec(N,3,40,200,seed=46)); h=tilt*.000050+(c1-.5)*.000030+spec(N,2.4,8,200,seed=47)*.000085-po*.00042; al=(c1-.5)*1.9+.5*spec(N,2.2,8,300,seed=48)-po*2.0
L.append(det(h,T,al,.12))
# thick oil paint on cast iron: brush drags, orange peel, nibs
T=.20; pe=spec(N,3.0,14,90,seed=51); br=spec(N,1.9,14,300,ax=1.,ay=9,seed=52); m=420; nb=np.zeros((N,N),np.float32); R=np.exp(r.uniform(np.log(1.6),np.log(6),m)); ellipses(nb,r.random(m)*N,r.random(m)*N,R,R*r.uniform(.7,1,m),r.random(m)*6,R*.4,1,.8,.2,5)
h=pe*.000075+br*.000026+nb*T/N*.45; al=pe*.5+br*.5; L.append(det(h,T,al,.07))
# drops of condensation (height made by m_water.py), 0.15 m
q=cv2.imread(HERE+'/droplets_n_h.png',-1).astype(np.float32)/65535; lo,hi=[float(x) for x in open(HERE+'/droplets_n_h.txt').read().split()[1:4:2]]; hd=lo+q*(hi-lo); n=nrm(hd,.15,1.); L.append([n[...,0]*.5+.5,n[...,1]*.5+.5,ss(.00004,.00022,hd-np.percentile(hd,20))]); print('  drops cover',L[-1][2].mean())
im=np.vstack([np.stack(l,-1) for l in L]); print(im.shape,[ [round(float(c.mean()),2) for c in l] for l in L])
jpg(OUT+'/surf_layers.jpg',dither(im[...,::-1]*255,3),84); print('KB',os.path.getsize(OUT+'/surf_layers.jpg')//1024)
cv2.imwrite(HERE+'/prev/layers.png',np.vstack([np.hstack([(im[k*S:(k+1)*S,:,c]*255).astype(np.uint8)[:340,:340] for c in range(3)]+([] )) for k in range(3)])); cv2.imwrite(HERE+'/prev/layers2.png',np.vstack([np.hstack([(im[k*S:(k+1)*S,:,c]*255).astype(np.uint8)[:340,:340] for c in range(3)]) for k in range(3,6)]))
