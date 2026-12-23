"""greys.py: packs numbers into the brightness of WebP pictures, for a shorter start of the page (called by freeze4.py).
noise(src,dst): tex/noise3d.json (rgba8 64x64x64) ; volume(src,dst): tex/light_volume*.json (gzip, see lighting.js) -> { format, picture:[w,h], ..., data }"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import json,shutil,base64,gzip,io,struct,numpy as np
from PIL import Image
def webp(im,q):
    b=io.BytesIO(); Image.fromarray(im).save(b,'WEBP',quality=q,method=6); b=b.getvalue(); d=np.asarray(Image.open(io.BytesIO(b)).convert('RGB'))[...,1].astype(int)-im.astype(int); return b,float(np.sqrt((d**2).mean())),int(abs(d).max())
def noise(src,dst,q=88):
    j=json.load(open(src))
    if 'picture' in j: shutil.copyfile(src,dst); return os.path.getsize(dst),0.,0      # is one already
    n=64; a=np.frombuffer(base64.b64decode(j['data']),np.uint8).reshape(n,n,n,4); W=1024; im=np.zeros((W,W),np.uint8); i=0
    for c in range(4):
        for z in range(n): X,Y=(i%16)*n,(i//16)*n; im[Y:Y+n,X:X+n]=a[z,:,:,c]; i+=1
    b,r,m=webp(im,q); json.dump({'format':'rgba8 64x64x64, slices as brightness of a WebP picture','picture':[W,W],'encoding':'base64','data':base64.b64encode(b).decode()},open(dst,'w')); return len(b),r,m
up=lambda v: (v+15)//16*16
def volume(src,dst,q=96):
    j=json.load(open(src))
    if 'picture' in j: shutil.copyfile(src,dst); return os.path.getsize(dst),0.,0      # is one already
    raw=gzip.decompress(base64.b64decode(j['data'])); L=struct.unpack('<I',raw[:4])[0]; h=json.loads(raw[4:4+L]); s=np.frombuffer(raw,np.uint8,offset=4+L); nx,ny,nz=h['dim']; fine=h['fine']; o=0
    fx,fz,cx,cz=up(nx),up(nz),up(nx//2),up(nz//2); rf=(fine+1)//2; rc=(ny-fine+3)//4; cw,ch=up(max(2*fx,4*cx)),rf*fz+rc*cz; im=np.zeros((3*ch,3*cw),np.uint8)
    for p in range(9):
        X0,Y0=(p%3)*cw,(p//3)*ch
        for k in range(ny):
            f=k<fine; w,d=(nx,nz) if f else (nx//2,nz//2); t=s[o:o+w*d].reshape(d,w).copy(); o+=w*d; t[:,0]=np.cumsum(t[:,0],dtype=np.uint8); t=np.cumsum(t,axis=1,dtype=np.uint8)
            q_=k if f else k-fine; pw,pd=(fx,fz) if f else (cx,cz); x,y=((q_%2)*fx,(q_//2)*fz) if f else ((q_%4)*cx,rf*fz+(q_//4)*cz); im[Y0+y:Y0+y+pd,X0+x:X0+x+pw]=np.pad(t,((0,pd-d),(0,pw-w)),mode='edge')
    assert o==len(s); b,r,m=webp(im,q); json.dump({'format':'light volume, planes as brightness of a WebP picture, see lighting.js','head':h,'picture':[im.shape[1],im.shape[0]],'encoding':'base64','data':base64.b64encode(b).decode()},open(dst,'w')); return len(b),r,m
if __name__=='__main__':
    print('noise',noise(ROOT+'/site/tex/noise3d.json','/tmp/n.json')); print('volume',volume(ROOT+'/site/tex/light_volume_v4.json','/tmp/v.json'))
