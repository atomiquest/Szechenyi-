"""clouds.jpg: tileable plan view of the evening cloud layer, 2048 px, computed. One tile = 6.4 cloud heights.
Broad dark banks from slow noise; on them bright, torn crests at four sizes, each with a crisp edge and a soft veil behind it, denser
where the cloud is thin. Spectrum, stretch and skew follow measurements of a real dusk sky.
R = brightness structure (log scale, 0.5 = mean), G = a second, independent piece, B = broad banks of cloud."""
from tl import *
N=2048
KS=[1,1.5,2.5,4,6,8.5,12,17,24,34,48,67,95,135,190,270,380,540]                    # cycles per tile ...
DB=[-6.6,-5.5,-3.8,-2.6,-.4,-.1,-.2,-1.2,-3.6,-11,-16,-21.4,-27,-34,-41,-47.6,-54,-61]   # ... and power per mode in dB
def band(k0,k1,seed,stretch):
    """Gaussian noise between k0 and k1 cycles per tile with the measured power; stretch > 1: longer along x"""
    r=np.random.default_rng(seed); ky=np.fft.fftfreq(N,1/N)[:,None]; kx=np.fft.rfftfreq(N,1/N)[None]; K=np.maximum(np.hypot(kx*np.sqrt(stretch),ky/np.sqrt(stretch)),.5); l=np.log2(K)
    w=np.clip((l-np.log2(k0))/.5+.5,0,1)*np.clip((np.log2(k1)-l)/.5+.5,0,1); A=10**(np.interp(np.log(K),np.log(KS),DB)/20)*w; A[0,0]=0
    return sf.irfft2((r.standard_normal(A.shape)+1j*r.standard_normal(A.shape))*A,s=(N,N),workers=2).astype(np.float32)*N*N
def shift(a,dx,dy):
    p=260; b=np.pad(a,p,mode='wrap'); jj,ii=np.mgrid[0:N,0:N].astype(np.float32); return cv2.remap(b,(ii+np.clip(dx,-p+3,p-3)+p).astype(np.float32),(jj+np.clip(dy,-p+3,p-3)+p).astype(np.float32),cv2.INTER_CUBIC)
def tail(a,l,up):
    """one-sided exponential smear along y: a crisp edge with a soft veil behind it"""
    ky=np.fft.fftfreq(N)[:,None]; H=1/(1+(1j if up else -1j)*2*np.pi*ky*l); return sf.irfft2(sf.rfft2(a.astype(np.float32),workers=2)*H,s=(N,N),workers=2).astype(np.float32)
u=lambda a:(a-a.mean())/a.std()
def layer(seed):
    slow=u(band(.7,9,seed,1.6)); mid=u(band(6,30,seed+100,1.9)); f=.50*slow+.55*mid; sl=blur(slow,9); gx=(np.roll(sl,-6,1)-np.roll(sl,6,1)); gy=(np.roll(sl,-6,0)-np.roll(sl,6,0)); gx/=gx.std(); gy/=gy.std()
    for o,(k0,k1,st,wd,l,w) in enumerate(((5,20,2.4,.42,60,.72),(12,46,2.2,.40,30,.66),(30,120,1.9,.42,14,.40),(80,330,1.6,.5,6,.16))):
        n=u(band(k0,k1,seed*31+o,st)); L=N/np.sqrt(k0*k1); n=shift(n,np.tanh(gx/1.5)*L*.22,np.tanh(gy/1.5)*L*.22); c=np.exp(-(n/wd)**2)*np.exp(.9*np.tanh((.8*slow+.7*mid)/1.6))*ss(-1.4,1.2,spec(N,3.,3,20,seed=seed*7+o))
        k=ss(-.5,.5,spec(N,3.2,2,8,seed=seed*11+o)); f=f+w*u(tail(c,l,True)*k+tail(c,l,False)*(1-k))
    t=u(f); t=u(np.exp(.10*t)); return np.clip(t,-3.2,3.6)
A=layer(1); B=layer(8); C=spec(N,3.3,1.6,40,ax=1.2,ay=.85,seed=5); C=C-C.mean()
im=np.stack([np.clip(.5+.155*x,0,1) for x in (A,B,C)],-1).astype(np.float32); jpg(OUT+'/clouds.jpg',dither(im[...,::-1]*255,1),84); print('KB',os.path.getsize(OUT+'/clouds.jpg')//1024,'skew',(A**3).mean(),(B**3).mean()); np.save(HERE+'/clouds.npy',im.astype(np.float16))
