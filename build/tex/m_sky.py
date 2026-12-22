"""clouds.jpg: tileable plan view of the cloud layer, synthesised from the evening clouds in the visitor's own photographs.
R = brightness structure (log scale, 0.5 = mean), G = a second, independent piece, B = broad banks of cloud. One tile = 6.4 cloud heights."""
import os, glob; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
PHOTOS = os.environ.get('PHOTOS', ROOT + '/photos')      # private, not in the repository: see build/README.md
def photo_file(name):
    f = glob.glob(f'{PHOTOS}/{name}.*')
    if not f: raise SystemExit(f'{name}: this step needs a photograph that is not in the repository, see build/README.md')
    return f[0]
from tl import *
import glob
N=2048; PU=N/6.4
def plan(key,yh,x0,x1,y0,y1):
    """unprojects the sky part of a photograph onto the cloud layer; returns log brightness residual and a validity mask, PU px per unit"""
    a=cv2.imread(photo_file(key)).astype(np.float32); H,W=a.shape[:2]; f=W*901/900.; cx,cy=W/2,H/2; p=np.arctan((yh*H-cy)/f)
    l=np.log(np.clip(s2l(a[...,::-1])@np.array([.21,.72,.07],np.float32),1e-4,1)); l=cv2.GaussianBlur(l,(0,0),1.6)
    ys,xs=np.mgrid[0:H,0:W]; m=(xs>x0*W)&(xs<x1*W)&(ys>y0*H)&(ys<y1*H); X=np.stack([np.ones(m.sum()),(xs[m]-cx)/W,(ys[m]-cy)/W,((xs[m]-cx)/W)**2,((ys[m]-cy)/W)**2,(xs[m]-cx)*(ys[m]-cy)/W**2],1); c=np.linalg.lstsq(X[::50],l[m][::50],rcond=None)[0]
    xx,yy=(xs-cx)/W,(ys-cy)/W; l=l-(c[0]+c[1]*xx+c[2]*yy+c[3]*xx**2+c[4]*yy**2+c[5]*xx*yy).astype(np.float32)
    D,Xg=np.mgrid[int(1.0*PU):int(2.7*PU),int(-1.4*PU):int(1.4*PU)].astype(np.float32)/PU; zc=D*np.cos(p)+np.sin(p); yc=np.cos(p)-D*np.sin(p); u=cx+f*Xg/zc; v=cy-f*yc/zc
    ok=(u>x0*W)&(u<x1*W)&(v>y0*H)&(v<y1*H); return cv2.remap(l.astype(np.float32),u.astype(np.float32),v.astype(np.float32),cv2.INTER_LINEAR),ok.astype(np.uint8)
P_=[plan('sky_1',.583,.42,1.,0,.268),plan('sky_2',.583,.45,1.,0,.25),plan('sky_3',.60,.50,1.,0,.255)]
for l,k in P_: print('patch',l.shape,'valid %.2f'%k.mean(),'std %.3f'%l[k>0].std())
cv2.imwrite(HERE+'/prev/plan.png',np.vstack([np.clip((l*k)*300+128,0,255) for l,k in P_]))
def synth(seed,win):
    r=np.random.default_rng(seed); w=int(win*PU)//2*2; c=w//2; n=N//c; c=N/n; t=np.sin((np.arange(w)+.5)/w*np.pi)**2; Wt=(t[:,None]*t[None]).astype(np.float32); o=np.zeros((N,N),np.float32); q=np.zeros((N,N),np.float32)
    val=[np.argwhere(cv2.erode(k,np.ones((w,w),np.uint8),anchor=(0,0),borderValue=0)[:k.shape[0]-w,:k.shape[1]-w]>0) for _,k in P_]; print('window',w,'positions',[len(v) for v in val])
    for j in range(n):
        for i in range(n):
            z=r.integers(3); 
            while len(val[z])==0: z=r.integers(3)
            y,x=val[z][r.integers(len(val[z]))]; s=P_[z][0][y:y+w,x:x+w]; s=s-s.mean()*.6
            if r.random()<.5: s=s[:,::-1]
            if r.random()<.35: s=s[::-1]
            ys=(np.arange(w)+int(j*c))%N; xs=(np.arange(w)+int(i*c))%N; o[np.ix_(ys,xs)]+=s*Wt; q[np.ix_(ys,xs)]+=Wt*Wt
    o=o/np.sqrt(q); return (o-o.mean())/o.std()
A=synth(1,.62); B=synth(7,.50); C=spec(N,3.3,1.6,40,ax=1.2,ay=.85,seed=5)
im=np.stack([np.clip(.5+.17*x,0,1) for x in (A,B,C)],-1).astype(np.float32); jpg(OUT+'/clouds.jpg',dither(im[...,::-1]*255,1),84); print('KB',os.path.getsize(OUT+'/clouds.jpg')//1024)
np.save(HERE+'/clouds.npy',im.astype(np.float16))
