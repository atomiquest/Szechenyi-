"""check.py - seam test, size audit, 3x3 repetition sheet and the final contact sheet (prev/contact.jpg)"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys; sys.path.insert(0,ROOT+'/build/tex')
from preview import *
import os,glob
SETS=dict(cobble=4,granite=2,tile_blue=1.2,pool_tile=1.2,tile_dark=1.2,plaster_yellow=4,stone_light=2,stone_grey=2,marble=2,iron_green=1,iron_black=1,copper_dark=2,roof_zinc=2,wood_door=1,brass=.5)
worst=0
for f in sorted(glob.glob(OUT+'/*.jpg')):
    if 'atlas' in f: continue
    a=cv2.imread(f).astype(np.float32); s=[]
    for ax in (0,1):
        b=np.moveaxis(a,ax,0); st=np.abs(np.diff(b,axis=0)).mean((1,2)); sm=np.abs(b[0]-b[-1]).mean(); blk=st[7::8]; s.append(sm/np.percentile(blk,99.5))   # compare with 8x8 block borders
    print(f'{os.path.basename(f):24s} {a.shape[1]:5d} px  {os.path.getsize(f)//1024:5d} KB  seam/p99.5 {s[0]:.2f} {s[1]:.2f}'); worst=max(worst,*s)
print('worst seam ratio %.2f'%worst,' total MB %.2f'%(sum(os.path.getsize(x) for x in glob.glob(OUT+'/*'))/1e6))
t3=[np.tile(cv2.resize(cv2.imread(f'{OUT}/{n}_a.jpg'),(220,220),interpolation=cv2.INTER_AREA),(3,3,1)) for n in ('cobble','plaster_yellow','stone_light','granite','stone_grey','marble')]
save(HERE+'/prev/tile3.png',np.vstack([np.hstack(t3[:3]),np.hstack(t3[3:])]))
R=[]; H=300; SETS["tile_dark2"]=0; SETS.pop("tile_dark2")
for n,T in SETS.items():
    s=load(n); fl=n in('cobble','granite','tile_blue'); k=max(T,1.) if n!='plaster_yellow' else 4
    if fl: im=shade(s,T,[.4,-1.2,1.6],[.6,1.2,0],[0,0,1],52,[[3.5,5.,3.2,70,48,24],[-3,3,2.5,9,14,22],[-1.5,-1.5,3,8,7,6]],[.03,.03,.035],W=480,H=H,wetb=int(n=='cobble'),exp=1.3)
    else: im=shade(s,T,[k*.55,k*.5,k*.95],[k*.55,k*.5,0],[0,1,0],50,[[k*.2,-k*.75,k*.30,7.*k*k,5.6*k*k,4.*k*k],[k*1.5,k*1.1,k*1.2,.8*k*k,.9*k*k,1.1*k*k]],[.10,.10,.11],W=480,H=H,exp=1.6)
    a=cv2.resize(cv2.imread(f'{OUT}/{n}_a.jpg'),(H,H),interpolation=cv2.INTER_AREA); nn=cv2.resize(cv2.imread(f'{OUT}/{n}_n.jpg'),(150,150),interpolation=cv2.INTER_AREA); o=cv2.resize(cv2.imread(f'{OUT}/{n}_orm.jpg'),(150,150),interpolation=cv2.INTER_AREA)
    c=np.hstack([a.astype(np.float32),np.vstack([nn,o]).astype(np.float32),np.clip(im,0,255)]).astype(np.uint8).copy(); cv2.putText(c,f'{n}  {T} m',(8,H-10),0,.6,(0,0,0),3,16); cv2.putText(c,f'{n}  {T} m',(8,H-10),0,.6,(255,255,255),1,16); R.append(c)
R+= [np.zeros_like(R[0])]*(len(R)%2)
w=R[0].shape[1]; ex=cv2.resize(cv2.imread(HERE+'/prev/water_lit.png'),(w*2,int(w*2*.625)),interpolation=cv2.INTER_AREA).astype(np.float32)
cv2.imwrite(HERE+'/prev/contact.jpg',np.clip(np.vstack([np.hstack(R[i:i+2]) for i in range(0,len(R)-1,2)]+[ex]),0,255).astype(np.uint8),[1,90])
