"""Interiors behind the lit windows, seen from the middle of the window just inside the glass.
python3 m_window2.py render ids [spp]   -> win/p<i>.npy      python3 m_window2.py            -> window_atlas2.jpg
Atlas 2048 x 1792: hall of the apse 2048 x 768 on top, eight rooms of 512 x 512 below in two rows.
Picture coordinates are slopes of the view ray: right / inwards = -1.7 .. 1.7; up / inwards: hall -0.30 .. 0.975, rooms -1.36 .. 2.04."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, math, random
HERE=ROOT+'/build/tex'; W=HERE+'/win'
SRC=open(HERE+'/m_window.py').read(); MARK='def '+'compose():'
CZ=[1.55,1.55,1.5,1.7,1.6,1.55,1.6,1.4,4.6]; DIM=[(5,5,4),(4,4,4),(5,6,4),(7,11,5),(3.2,16,3.8),(4,4,4),(5,7,3.6),(4.5,4.5,3.8),(8.4,5.6,7.0)]
HALL='''        if i==8:   # ring hall of the apse: groined vault on a tall inner arcade, domed room behind it, everything cream white
            wh=mat('wh',(.86,.81,.70),.7); band=mat('band',(.66,.58,.44),.7); line=mat('line',(.46,.38,.26),.7); fl=mat('fl',(.50,.45,.36),.25); R0,R1,ZS,YC=9.6,15.1,5.1,15.1; P=lambda r,a,z:(r*math.sin(a),YC-r*math.cos(a),z)
            def grid(f,nu,nv,ms,mf=None):
                ms=ms if isinstance(ms,list) else [ms]; v=[f(u/nu,w/nv) for u in range(nu+1) for w in range(nv+1)]; k=nv+1; fc=[(u*k+w,(u+1)*k+w,(u+1)*k+w+1,u*k+w+1) for u in range(nu) for w in range(nv)]
                me=bpy.data.meshes.new('g'); me.from_pydata(v,[],fc); o=bpy.data.objects.new('g',me); bpy.context.collection.objects.link(o)
                for m in ms: me.materials.append(m)
                for n,p in enumerate(me.polygons):
                    p.use_smooth=True
                    if mf: p.material_index=mf(((n//nv)+.5)/nu,((n%nv)+.5)/nv)
            A=math.radians(75); bay=lambda a:((a+math.radians(15))%math.radians(30))/math.radians(15)-1
            def ys(a,r):
                b=bay(a); return ZS+2.75*math.sqrt(max(1-((r-(R0+R1)/2)/((R1-R0)/2))**2,0)), ZS+2.95*math.sqrt(max(1-(b/.90)**2,0)) if abs(b)<.90 else 0, b
            def ceil(u,w):
                a=-A+2*A*u; r=R0+(R1-R0)*w; ya,yb,b=ys(a,r); z=max(ya,yb); return P(r,a,z-(.16 if abs(b)>.90 else 0)-(.05 if yb>ya and abs(b)>.80 else 0))
            def cm(u,w):
                a=-A+2*A*u; r=R0+(R1-R0)*w; ya,yb,b=ys(a,r); return 1 if abs(b)>.90 else 2 if abs(ya-yb)<.07 or (yb>ya and .78<abs(b)<.80) else 1 if yb>ya and abs(b)>.80 else 0
            grid(ceil,1500,160,[wh,band,line],cm); grid(lambda u,w:P(.05+(R1-.05)*w,math.pi*2*u,0),64,6,fl); grid(lambda u,w:P(R1+.02,-A+2*A*u,8.4*w),60,2,wh)
            for k in range(-2,3):                                       # arches of the inner arcade with a dark moulded edge
                a0=math.radians(30*k)
                def wall(u,w,k=k):
                    x=(u-.5)*2; ax=abs(x); hw=.70; zs=4.9; top=ZS+3.3; zo=zs+1.85*math.sqrt(max(1-(x/hw)**2,0)) if ax<hw else 0; return P(R0,a0+x*math.radians(15),zo+(top-zo)*w)
                grid(wall,420,46,[wh,band,line],lambda u,w:(lambda x,ax:2 if ax<.70 and w<.03 else 1 if ax<.70 and w<.16 else 2 if ax<.70 and .16<=w<.182 else 1 if ax>.90 else 0)((u-.5)*2,abs((u-.5)*2)))
                def jamb(u,w,a0=a0):
                    t=math.pi*u; x=-math.cos(t)*.70; z=4.9+math.sin(t)*1.85; return P(R0-.55*w,a0+x*math.radians(15),z)
                grid(jamb,60,2,band)
                for sg in (-1,1):
                    a=a0+sg*math.radians(12.8); x,y,_=P(R0+.16,a,0); box((x,y,2.4),(.42,.42,4.8),wh,a); box((x,y,4.86),(.66,.66,.26),band,a); box((x,y,4.70),(.52,.52,.08),line,a); box((x,y,.3),(.62,.62,.6),band,a)
                x,y,_=P(14.4,a0+math.radians(12.5),0); sph((x,y,4.2),.16,globe); lamp((x,y,3.9),(1,.86,.64),60,.3)
                x,y,_=P(12.2,a0,0); lamp((x,y,2.6),(1,.90,.72),190,.9)
            dome=mat('dome',(.86,.82,.72),.8,(1,.94,.82),.34); rib=mat('rib',(.62,.54,.40),.8,(1,.90,.74),.16)
            grid(lambda u,w:((9.9-(0 if (u*24)%1>.18 else .22))*math.cos(w*math.pi/2)*math.cos(u*2*math.pi),YC+(9.9-(0 if (u*24)%1>.18 else .22))*math.cos(w*math.pi/2)*math.sin(u*2*math.pi),8.2+7.5*math.sin(w*math.pi/2)),960,60,[dome,rib],lambda u,w:1 if (u*24)%1<.18 or .22<w<.26 or .55<w<.58 else 0)
            back=mat('back',(.82,.77,.66),.8,(1,.92,.76),.40); grid(lambda u,w:(9.4*math.cos(math.pi*u),YC+9.4*math.sin(math.pi*u),8.2*w),384,40,[back,rib],lambda u,w:1 if w>.93 or .60<w<.63 or (u*18)%1<.16 else 0)
            lamp((0,YC,6.5),(1,.93,.78),700,1.2)
'''
def patched():
    a=SRC.index('def render():'); b=SRC.index(MARK); s=SRC[a:b]
    s=s.replace("s.cycles.samples=96","s.cycles.samples=SPP").replace("s.cycles.use_denoising=False","s.cycles.use_denoising=True").replace("s.render.resolution_x=s.render.resolution_y=320","s.render.resolution_x,s.render.resolution_y=RES[i]")
    s=s.replace("co.location=(.25,-3.2,1.1); co.rotation_euler=(math.radians(97),0,math.radians(3)); cam.lens=36*3.2/2.35/1.0; cam.sensor_width=36",
      "co.location=(0,.05,CZ[i]); co.rotation_euler=(math.radians(90),0,0); cam.sensor_fit='HORIZONTAL'; cam.sensor_width=36; cam.lens=36/3.4; cam.shift_y=(.3375 if i==8 else .34)/3.4; cam.clip_start=.01")
    s=s.replace("f'{W}/c{i}.exr'","f'{W}/p{i}.exr'").replace("for i in range(8): sc(i)","for i in IDS: sc(i)")
    k=s.index("        s.render.image_settings.file_format"); return s[:k]+HALL+s[k:]
def compose():
    sys.path.insert(0,HERE); import numpy as np
    from tl import cv2, spec, l2s, OUT, dither, jpg
    A=np.zeros((1792,2048,3),np.float32); tgt=[.34,.30,.030,.30,.34,.38,.26,.060,.62]
    for i in range(9):
        if os.path.exists(f'{W}/p{i}.npy'): a=np.load(f'{W}/p{i}.npy')
        else:                                                                    # stand-in: older fisheye picture
            f=np.load(f'{W}/f{i}.npy').astype(np.float32); S=f.shape[0]; w,h=(1024,384) if i==8 else (256,256); f=cv2.medianBlur(f,3)
            jj,ii=np.mgrid[0:h,0:w].astype(np.float32); sx=((ii+.5)/w-.5)*3.4; sy=(.5-(jj+.5)/h)*(1.275 if i==8 else 3.4)+(.3375 if i==8 else .34); r=np.hypot(sx,sy)+1e-6; k=np.arctan(r)/(np.pi/2)/r
            a=cv2.remap(f,((sx*k*.5+.5)*S-.5).astype(np.float32),((.5-sy*k*.5)*S-.5).astype(np.float32),cv2.INTER_CUBIC); print('stand-in',i)
        a=np.minimum(a.astype(np.float32),8); H,S=a.shape[:2]; m=cv2.medianBlur(a,3); sp=(a.mean(-1)>m.mean(-1)*1.6+.02); a=np.where(sp[...,None],m,a)          # fireflies
        g=cv2.GaussianBlur(a,(0,0),S/40.); a=cv2.GaussianBlur(a,(0,0),.8)*.88+g*.16; n=(2048,768) if i==8 else (512,512); c=cv2.resize(a,n,interpolation=cv2.INTER_CUBIC) if (S,H)!=n else a; c=np.maximum(c,0)
        if i==8:                                                                 # nothing was built beyond the outer arches: fill them with softly lit wall
            k=np.clip(1-cv2.GaussianBlur(c.mean(-1),(0,0),1.5)/.24,0,1)[...,None]; v=np.linspace(1.05,.80,c.shape[0],dtype=np.float32)[:,None,None]; c=c*(1-k)+k*v*np.percentile(c.mean(-1),40)*np.array([1.18,1.0,.66],np.float32); c=cv2.GaussianBlur(c,(0,0),1.7)
            c=c/np.percentile(c.mean(-1),62); c=c**1.10*tgt[i]
        else: c=(c/c.mean())**1.10*tgt[i]*.8
        c=1.10*c/(1+.35*c); x,y=(0,0) if i==8 else (i%4*512,768+i//4*512); A[y:y+n[1],x:x+n[0]]=c; print(i,'mean',c.mean((0,1)).round(3),'p5',np.percentile(c,5).round(3),'p99',np.percentile(c,99).round(3))
    jpg(OUT+'/window_atlas2.jpg',dither(l2s(A)[...,::-1]*255),88); cv2.imwrite(HERE+'/prev/window2.png',np.clip(l2s(A)[...,::-1]*255,0,255).astype(np.uint8)); print('KB',os.path.getsize(OUT+'/window_atlas2.jpg')//1024)
if __name__=='__main__':
    if 'render' in sys.argv:
        IDS=[int(q) for q in sys.argv[2].split(',')]; SPP=int(sys.argv[3]) if len(sys.argv)>3 else 24; RES=[(512,512)]*8+[(2048,768)]
        exec(patched(),globals()); render()
        import bpy, numpy as np
        for i in IDS:
            im=bpy.data.images.load(f'{W}/p{i}.exr'); im.colorspace_settings.name='Non-Color'; w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); np.save(f'{W}/p{i}.npy',a.reshape(h,w,4)[::-1,:,:3])
    else: compose()
