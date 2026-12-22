"""Round 2 packing. <name>_n.jpg: R,G = tangent normal xy (OpenGL Y+), B = HEIGHT 0..1 (z is rebuilt in the shader).
<name>_o.jpg: R = occlusion, G = roughness, B = per-set mask (see each script). JPEG 4:4:4, written atomically."""
from tl import *
from tl import normal as nrm
def save2(name,h,alb,rough,mask,tile,span=None,ao_r=.03,ao_s=1.,ns=1.,q=(86,90,84),osize=None,extra_ao=None,out=OUT,nb=.75):
    """h in metres; span=(lo,hi): heights that map to B = 0 and 1 (metres)"""
    N=h.shape[0]; h=h.astype(np.float32); d=tile/N
    ao=np.clip(1-(1-hbao(h/d,ao_r/d))*ao_s,0,1)
    if extra_ao is not None: ao=ao*extra_ao
    lo,hi=span or (float(np.percentile(h,.02)),float(np.percentile(h,99.98)))
    cv2.imwrite(f'{HERE}/{name}_h.png',np.rint(np.clip((h-lo)/(hi-lo),0,1)*65535).astype(np.uint16)); open(f'{HERE}/{name}_h.txt','w').write(f'min_m {lo:.6f} max_m {hi:.6f} tile_m {tile}\n')
    jpg(f'{out}/{name}_a.jpg',dither(l2s(alb)[...,::-1]*255),q[0],True)
    n=nrm(blur(h,nb) if nb else h,tile,ns); b=np.clip((h-lo)/(hi-lo),0,1)
    jpg(f'{out}/{name}_n.jpg',dither(np.stack([b,n[...,1]*.5+.5,n[...,0]*.5+.5],-1)*255,1),q[1])
    o=np.stack([np.broadcast_to(np.asarray(z,np.float32),h.shape) for z in (mask,rough,ao)],-1)
    if osize: o=cv2.resize(o,(osize,osize),interpolation=cv2.INTER_AREA)
    jpg(f'{out}/{name}_o.jpg',dither(o*255,2),q[2])
    m=alb.reshape(-1,3); print(f'{name}: KB a/n/o',[os.path.getsize(f"{out}/{name}_{k}.jpg")//1024 for k in "ano"],f'height {1000*lo:.1f}..{1000*hi:.1f} mm albedo {m.mean(0).round(3)} p1 {np.percentile(m[::7],1):.3f} p99 {np.percentile(m[::7],99):.3f} rough {np.mean(rough):.2f} ao {ao.mean():.2f} slope {np.degrees(np.arccos(np.clip(n[...,2],-1,1))).mean():.1f} deg')
def hp(a,s): return a-blur(a,s)      # remove everything larger than about 4 s pixels
