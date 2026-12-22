"""packs bluenoise.png, checks the blue-noise spectrum and previews the 3D noise slices"""
from tl import *
b=np.fromfile(HERE+'/bluenoise.raw',np.uint8).reshape(128,128,4); cv2.imwrite(OUT+'/bluenoise.png',b[...,[2,1,0,3]],[cv2.IMWRITE_PNG_COMPRESSION,9])
ky,kx=np.meshgrid(np.fft.fftfreq(128),np.fft.fftfreq(128),indexing='ij'); k=np.hypot(kx,ky); tiles=[]
for c in range(4):
    S=np.abs(np.fft.fft2(b[...,c]/255.-.5))**2/128**2; S0=S.copy(); S[0,0]=0
    print('ch',c,'uniq',len(np.unique(b[...,c])),'mean',b[...,c].mean().round(2),'radial power/(1/12):',[round(float(S[(k>=a)&(k<a+.05)].mean()*12),3) for a in np.arange(.0,.5,.05)])
    tiles.append(np.vstack([b[...,c],np.clip(np.fft.fftshift(S)*12*90,0,255).astype(np.uint8)]))
print('channel correlations',np.corrcoef(b.reshape(-1,4).T).round(3)[0])
cv2.imwrite(HERE+'/prev/blue.png',cv2.resize(np.hstack(tiles),None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
v=np.fromfile(OUT+'/noise3d.bin',np.uint8).reshape(64,64,64,4); rows=[]
for c in range(4):
    print('noise3d',c,v[...,c].min(),v[...,c].max(),v[...,c].mean().round(1),'seam step/inner step',(np.abs(v[0,...,c].astype(int)-v[-1,...,c]).mean()/np.abs(np.diff(v[...,c].astype(int),axis=0)).mean()).round(2))
    rows.append(np.hstack([np.tile(v[z,...,c],(2,2)) for z in (0,16,32)]+[np.tile(v[:,20,:,c],(2,2)),np.tile(v[...,c].mean(0),(2,2)).astype(np.uint8)]))
cv2.imwrite(HERE+'/prev/noise3d.png',cv2.resize(np.vstack(rows),None,fx=2.4,fy=2.4,interpolation=cv2.INTER_LINEAR))
w=np.fromfile(OUT+'/noise3d_hi.bin',np.uint8).reshape(32,32,32); print('hi',w.min(),w.max(),w.mean())
