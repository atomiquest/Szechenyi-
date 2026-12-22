"""preview.py name tile_m [floor|wall|both] - lit preview of a finished JPEG set -> prev/<name>_{a2,floor,wall}.png"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, ctypes as C, numpy as np, cv2
sys.path.insert(0,ROOT+'/build/tex')
from tl import s2l, l2s, F, P, HERE, OUT
lib=C.CDLL(HERE+'/libprev.so')
def load(name):
    r=lambda k: cv2.imread(f'{OUT}/{name}_{k}.jpg')[...,::-1].astype(np.float32)
    a=s2l(r('a')); n=r('n')/127.5-1; o=r('orm')/255
    if o.shape[0]!=a.shape[0]: o=cv2.resize(o,a.shape[:2][::-1])
    return F(a),F(n),F(o)
def shade(sets,tile,eye,at,up,fov,lights,amb,W=960,H=600,SS=3,wetb=0,exp=1.):
    a,n,o=sets; out=np.zeros((H,W,3),np.float32); li=F(lights).reshape(-1,6)
    lib.render(P(out),W,H,SS,P(a),P(n),P(o),a.shape[0],C.c_float(tile),P(F(eye)),P(F(at)),P(F(up)),C.c_float(fov),len(li),P(li),P(F(amb)),wetb)
    x=out*exp; x=(x*(2.51*x+.03))/(x*(2.43*x+.59)+.14); return (l2s(x)*255)[...,::-1]
def save(p,im): cv2.imwrite(p,np.clip(im,0,255).astype(np.uint8))
if __name__=='__main__':
    name,tile=sys.argv[1],float(sys.argv[2]); mode=sys.argv[3] if len(sys.argv)>3 else 'both'
    s=load(name); wb=int(name=='cobble')
    a=cv2.imread(f'{OUT}/{name}_a.jpg'); a2=np.tile(cv2.resize(a,(500,500),interpolation=cv2.INTER_AREA),(2,2,1)); save(f'{HERE}/prev/{name}_a2.png',a2)
    k=max(tile,1.)
    if mode in('floor','both'):
        save(f'{HERE}/prev/{name}_floor.png',shade(s,tile,[.4,-1.2,1.6],[.6,1.6,0],[0,0,1],58,[[3.5,5.,3.2,70,48,24],[-3,3,2.5,9,14,22],[-1.5,-1.5,3,8,7,6]],[.03,.03,.035],wetb=wb,exp=1.3))
    if mode in('wall','both'):
        save(f'{HERE}/prev/{name}_wall.png',shade(s,tile,[k*.55,k*.5,k*.95],[k*.55,k*.5,0],[0,1,0],60,[[k*.2,-k*.75,k*.30,7.*k*k,5.6*k*k,4.*k*k],[k*1.5,k*1.1,k*1.2,.5*k*k,.56*k*k,.7*k*k]],[.10,.10,.11],exp=1.6))
    if mode=='macro':
        save(f'{HERE}/prev/{name}_macro.png',shade(s,tile,[.5,.5,.42],[.55,.62,0],[0,1,.2],55,[[-.4,.9,.35,.55,.45,.33],[1.3,-.2,.8,.4,.45,.55]],[.08,.08,.09],exp=1.6,wetb=wb))
