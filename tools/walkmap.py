"""Rasterises where a visitor can stand (same obstacles as controls.js) and reports the narrowest places of the main walkways."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import json,subprocess,sys,numpy as np,cv2
SITE=sys.argv[1] if len(sys.argv)>1 else 'site'
js=f'''
import {{ readFileSync }} from 'fs';
globalThis.window=undefined;
const m=await import('{ROOT}/{SITE}/js/controls.js'); const L=(await import('{ROOT}/{SITE}/js/layout.js')).default; const S=await import('{ROOT}/{SITE}/js/scene_data.js');
const c=JSON.parse(readFileSync('{ROOT}/{SITE}/assets/colliders.json'));
const THREE=await import('three'); const cam=new THREE.PerspectiveCamera(62,1.6,.1,100); const w=new m.Walker(cam,null,L,c);
const st=0.1,x0=-60,z0=-29,nx=1200,nz=590,o=new Uint8Array(nx*nz); let k=0;
for(let j=0;j<nz;j++)for(let i=0;i<nx;i++) o[k++]=w.isFree(x0+i*st,z0+j*st)?1:0;
process.stdout.write(Buffer.from(o));
'''
open('/tmp/wm.mjs','w').write(js); subprocess.run(f'mkdir -p /tmp/node_modules && ln -sfn {ROOT}/node_modules/three /tmp/node_modules/three',shell=True)
b=subprocess.run(['node','/tmp/wm.mjs'],capture_output=True); print(b.stderr.decode()[:500]); a=np.frombuffer(b.stdout,np.uint8).reshape(590,1200)
L=json.load(open(ROOT+'/build/layout.json'))
n,lab,st,_=cv2.connectedComponentsWithStats(a,connectivity=4); big=1+np.argmax(st[1:,4]); print('areas of connected ground (m2):',sorted((st[1:,4]/100).round(1).tolist(),reverse=True)[:6])
d=cv2.distanceTransform(a,cv2.DIST_L2,5)*.1
# free width along the two decks between the pools: for each z the widest free gap in x (body radius .28 already taken off)
for s in (1,-1):
    w=[]
    for z in np.arange(-20,19,.5):
        j=int(round((z+29)/.1)); i0,i1=sorted((int(round((s*24.5+60)/.1)),int(round((s*30.2+60)/.1)))); r=a[j,i0:i1]; m=c=0
        for v in r: c=c+1 if v else 0; m=max(m,c)
        w.append((round(m*.1,1),round(float(z),1)))
    print('deck x=%+d: narrowest free gap (centre of body) %s'%(s*27,sorted(w)[:5]))
im=np.where(a[...,None]>0,np.uint8([200,220,200]),np.uint8([40,40,40])).copy(); im[(a>0)&(lab!=big)]=(60,60,220)
for f in L['fence']: cv2.line(im,(int((f[0]+60)*10),int((f[1]+29)*10)),(int((f[2]+60)*10),int((f[3]+29)*10)),(0,200,255),1)
for q in L['lamps']: cv2.circle(im,(int((q[0]+60)*10),int((q[1]+29)*10)),4,(255,160,60),-1)
cv2.imwrite('/tmp/walk.png',cv2.resize(im,None,fx=1.6,fy=1.6,interpolation=cv2.INTER_NEAREST))
