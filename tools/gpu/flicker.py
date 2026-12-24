"""Where does the picture flicker? The page, drawn by the browser that bath.py chooses: the view settles, then N pictures in a row are taken and
compared, pixel by pixel: how much does the brightness jump back and forth from one picture to the next?

  python flicker.py DIR OUT JOBS [query] [w h]
  DIR    the folder of the page (site)
  JOBS   JSON text, or a file with it: a list of jobs
  query  default ?test&q=high&rt=off&tex=512   (rt=full: with ray tracing, about three times slower)   w h  default 480 300

A job: {"name": "v5", "pos": [x,y,z], "look": [x,y,z], "fov": 62, "clock": 979,        clock in minutes of the day, 979 = 16:19, see js/evening.js
        "settle": 30, "n": 24, "dt": 0.0167,                                            pictures before the measurement, pictures measured, seconds per picture
        "move": [dx,dy,dz], "turn": deg,                                                per picture: the eye moves, the head turns (yaw); a walk is about [0.023,0,0], a look around 0.3
        "play": [from, seconds, until],                                                 the clock runs meanwhile (evening.begin), e.g. [958, 20, 972] for the lamps coming on
        "crowd": 221.5,                                                                 the moving guests start at this second of their timetable
        "js": "APP.fog.params.density = 0"}                                             any statement, run once before the view settles (to switch a part off)
        "then": "APP.evening.every = 0.06"                                              a statement run after the clock was started (key N in the page sets this: the light is repainted every 0.06 s)

Per job: OUT/<name>_mean.jpg (the mean picture), OUT/<name>_heat.jpg (flicker drawn over it: blue 1, green 2.5, yellow 5, red 10 steps and more),
OUT/<name>_a.jpg, _b.jpg (two pictures in a row), OUT/<name>.json, and one line of numbers:
  d1     mean change from one picture to the next, in steps of 255 (luma). Drift of steam and waves is in here.
  d2     mean back-and-forth: half of |f[i-1] - 2 f[i] + f[i+1]|. Smooth motion gives little, flicker and noise give much.
  flick  share of the pixels (per cent) whose d2 is above 1.5, and the worst cells of an 8 x 5 grid (column, row from the top left; d2 there).
With "move" or "turn" every edge counts as change: compare such a job with the same job in another build or with a part switched off, not with zero,
or use "ref" (below), which takes the edges out.

More keys of a job (stability):
  "off": ["steam", "mirror", "water", "jitter", "sharp", "grain", "bloom", "local", "people", "fountains", "ropes", "sky"]
                      parts switched off before the view settles (and on again before the next job), to pin a hot spot on its source.
                      jitter: the sub-pixel shift of the temporal filter; sharp: the sharpening of the last pass; grain: film grain, and the dither stands still;
                      local: local contrast; mirror: the mirror image of the pools and the wet paving; people: all guests.
  "scale": 0.5        share of the canvas width that is drawn (the page: 0.77 at "high", 1 at "max", phones down to a third)
  "freeze": 1         time stands still while the pictures are taken (dt 0): water, steam, guests and grain hold; only the sub-pixel shift and the noise of the
                      passes go on. What flickers then is the sampling alone.
  "ref": 12           for "move"/"turn": time stands still; after the moving pictures the camera is put back to each of their eye points and settles there
                      for that many pictures. Measured is the moving picture minus the settled one from the same eye point, so edges and textures cancel:
                      err = mean difference (blur, trails, holes), d1/d2 = how it changes from picture to picture. <name>_a.jpg moving, _b.jpg settled.
  "pan": [p, q]       the head turns so that the middle of the picture slides by p pixels every q pictures (whole numbers; 3, 2 is one and a half pixels
                      per picture). Every q-th picture is then pushed back by p pixels and compared with its neighbours: what is left is the flicker of the
                      moving picture itself, without settled pictures. Use a narrow view ("fov" up to 20): farther out the picture slides a little faster.
  "bob": 1            the eye floats as it does in a pool (controls.js: it rises and sinks by 16 mm, rolls and nods a little, all the time): standing
                      in the water the picture is never still. Works with and without "ref"; without, compare with another build or a part switched off.
  "jpeg": 1, "grain": 1   as it was before 23 Dec 12:45: pictures as JPEG, film grain and dither running. Since then the pictures are lossless (PNG) and
                      the grain and the dither of the last pass stand still, because both are noise of the measurement, not flicker: on a plain wall and
                      paving (the same view, the same build) d2 was 1.02 with JPEG and grain, 0.47 with PNG and grain, 0.27 with PNG and the grain held.
                      With nothing changing at all the tool now reads 0.06 or less; the target "below 0.3" is meant for these numbers.
  "roi": [x0, y0, x1, y1]   also report d1 and d2 inside this rectangle of the picture (pixels from the top left), as roi
  "keep": 1           also write <name>_d2.npy, the d2 of every pixel (float16), for sums over any region afterwards
Every job also reports solid: d2 outside what the temporal filter takes for moving by itself (water, spray, guests who walk: its own flag, widened by
two pixels), with its worst cells; <name>.json has it as d2s, grids, worsts.
If the graphics context or the page is lost (memory), the page is loaded again and the job repeated; if a shader does not compile, the run stops at once.
"""
import asyncio,sys,os,json,base64,time
import numpy as np,cv2
D,O=sys.argv[1],sys.argv[2]; J=sys.argv[3]; J=json.load(open(J)) if os.path.isfile(J) else json.loads(J)
Q=sys.argv[4] if len(sys.argv)>4 else '?test&q=high&rt=off&tex=512'; W=int(sys.argv[5]) if len(sys.argv)>5 else 480; H=int(sys.argv[6]) if len(sys.argv)>6 else 300
sys.argv=['film2.py',D,'none']; import film2; from film2 import bath
from playwright.async_api import async_playwright
SWITCH="""() => { const A = APP, own = (o, k, v) => { Object.defineProperty(o, k, { value: v, configurable: true, writable: true }); return () => { delete o[k]; }; },
  get = (o, k, f) => { Object.defineProperty(o, k, { get: f, configurable: true }); return () => { delete o[k]; }; }, hide = list => { const l = list.filter(o => o && o.visible); l.forEach(o => { o.visible = false; }); return () => l.forEach(o => { o.visible = true; }); },
  look = (k, v) => { const L = A.post.look, old = L[k]; L[k] = v; return () => { L[k] = old; }; }, all = fs => () => fs.forEach(f => f());
  window.FLK = { undo: [], off: {
    steam: () => all([own(A.fog, 'render', () => {}), get(A.fog, 'texture', () => null), get(A.fog, 'auxTexture', () => null)]),
    mirror: () => { const r = A.reflection, was = r.enabled; r.enabled = false; return () => { r.enabled = was; r.valid = false; }; },
    water: () => hide([A.water.object]), fountains: () => hide([A.fountains.object]), ropes: () => hide([A.ropes.object]),
    sky: () => hide(A.scene.children.filter(o => o.material && o.material.uniforms && o.material.uniforms.uTime && o !== A.water.object)),
    people: () => { const l = [A.folk && A.folk.group, A.crowd && A.crowd.group]; A.world.root.traverse(o => { if (o.isInstancedMesh && o.userData.prop && o.userData.prop.startsWith('bather')) l.push(o); }); return hide(l); },
    jitter: () => own(A.post, 'begin', (c, i, dt) => A.post.temporal.begin(c, i, dt, false)),
    sharp: () => look('sharp', -0.15 * (A.post.cw / A.post.w - 1)), bloom: () => look('bloom', 0),
    local: () => all([look('large', 1), look('detail', 1), look('lift', 0)]),
    grain: () => { const d = A.post._develop.bind(A.post); return all([look('grain', 0), own(A.post, '_develop', (p, t, dt, ...more) => d(p, 0, dt, ...more))]); } },
    scale: s => { const c = A.renderer.domElement, W = Math.max(2, Math.round(c.width * s)), H = Math.max(2, Math.round(c.height * s)); A.post.setSize(W, H, c.width, c.height); A.fog.setSize(W, H); A.reflection.setSize(W, H); A.rt?.setSize?.(W, H); return () => dispatchEvent(new Event('resize')); },
    // what the temporal filter takes for moving by itself, one byte per drawn pixel, rows from the bottom
    mask: () => { const T = A.post.temporal, t = T.low[T.flip], w = t.width, h = t.height, b = new Uint16Array(w * h * 4), gl = A.renderer.getContext(); gl.getError(); A.renderer.readRenderTargetPixels(t, 0, 0, w, h, b, undefined, 1); if (gl.getError()) return null;
      let s = ''; for (let i = 0; i < w * h; i += 4096) { let q = ''; for (let k = i; k < Math.min(i + 4096, w * h); k++) { const v = b[k * 4 + 3]; q += v >= 0x2c00 && v < 0x7c00 ? '1' : '0'; } s += q; } return [w, h, s]; } }; }"""
START="""async J => { const A = APP; A.ui.hide?.(); window.FL = { J, up: new A.THREE.Vector3(0, 1, 0), poses: [], still: J.freeze || J.ref ? 0 : null };
  if (window.FLK) { for (const u of FLK.undo.splice(0).reverse()) u(); for (const k of [...(J.off || []), ...(J.grain || (J.off || []).includes('grain') ? [] : ['grain'])]) { if (!FLK.off[k]) throw new Error('off: no such part: ' + k); FLK.undo.push(FLK.off[k]()); } if (J.scale) FLK.undo.push(FLK.scale(J.scale)); }
  if (A.evening) { await A.evening.load?.(); A.evening.stop?.(); if (!J.play) A.evening.set(J.clock ?? 979); }
  A.walker.frozen = true; A.camera.fov = J.fov || 62; A.camera.updateProjectionMatrix(); A.camera.position.set(...J.pos); A.camera.lookAt(...J.look); A.camera.updateMatrixWorld();
  const e = new A.THREE.Euler().setFromQuaternion(A.camera.quaternion, 'YXZ'); A.walker.yaw = e.y;
  if (J.pan) FL.pan = Math.atan(J.pan[0] / J.pan[1] / (0.5 * A.renderer.domElement.height / Math.tan(A.camera.fov * Math.PI / 360)));
  if (J.bob) { let k = 0; FL.bob = () => { const t = -0.78 + k++ * (J.dt ?? 1 / 60), C = A.camera; C.position.y = J.pos[1] + 0.016 * Math.sin(t * 1.15) + 0.009 * Math.sin(t * 1.93 + 1); C.rotation.set(e.x + 0.004 * Math.sin(t * 1.15 + 0.9), e.y, 0.006 * Math.sin(t * 0.83 + 0.4), 'YXZ'); C.updateMatrixWorld(); }; }
  if (J.crowd != null) A.crowd?.start?.(J.crowd); if (J.js) (0, eval)(J.js);
  if (J.play) A.evening.begin(J.play[0], J.play[1], J.play[2]); if (J.then) (0, eval)(J.then);
  A.reflection.valid = false; A.fog.reset(); A.post.resetHistory(); A.rt?.reset?.();
  for (let i = 0; i < (J.settle ?? 30); i++) { FL.bob?.(); if (FL.pan && i >= (J.settle ?? 30) - 12) { A.camera.rotateY(FL.pan); A.walker.yaw += FL.pan; A.camera.updateMatrixWorld(); } A.frame(J.play ? 0 : 1 / 30); if (i % 8 === 7) await new Promise(r => setTimeout(r, 0)); }
  if (FL.still === 0) for (let i = 0; i < 8; i++) { FL.bob?.(); A.frame(0); }
  return A.evening ? A.evening.clock : null; }"""
STEP="""() => { const A = APP, J = FL.J; if (J.move) { A.camera.position.x += J.move[0]; A.camera.position.y += J.move[1]; A.camera.position.z += J.move[2]; }
  if (J.turn) { A.camera.rotateOnWorldAxis(FL.up, J.turn * Math.PI / 180); A.walker.yaw += J.turn * Math.PI / 180; } if (J.move || J.turn) A.camera.updateMatrixWorld(); FL.bob?.(); if (FL.pan) { A.camera.rotateY(FL.pan); A.walker.yaw += FL.pan; A.camera.updateMatrixWorld(); }
  if (J.ref) FL.poses.push([A.camera.position.clone(), A.camera.quaternion.clone(), A.walker.yaw]);
  A.frame(FL.still ?? J.dt ?? 1 / 60); return J.jpeg ? A.renderer.domElement.toDataURL('image/jpeg', 0.95) : A.renderer.domElement.toDataURL('image/png'); }"""
REF="""([i, k]) => { const A = APP, p = FL.poses[i]; A.camera.position.copy(p[0]); A.camera.quaternion.copy(p[1]); A.walker.yaw = p[2]; A.camera.updateMatrixWorld();
  for (let n = 0; n < k; n++) A.frame(0); return A.renderer.domElement.toDataURL('image/png'); }"""
def measure(name,frames,clock,mask=None,refs=None,roi=None,keep=False,pan=None):
    if pan:                                                                                         # every q-th picture, pushed back by the pixels it has slid
        p,q=pan; frames=frames[::q]; g=[cv2.cvtColor(x,cv2.COLOR_BGR2GRAY).astype(np.float32) for x in frames]; m=len(g); best=None
        for s in (1,-1):
            a=np.stack([np.roll(x,-s*i*p,1) for i,x in enumerate(g)]); e=float(np.abs(a[1:]-a[:-1])[:,:,m*p:a.shape[2]-m*p].mean())
            if best is None or e<best[0]: best=(e,s)
        s=best[1]; frames=[np.roll(x,-s*i*p,1) for i,x in enumerate(frames)]; w0=m*p
        for x in frames: x[:,:w0]=0; x[:,x.shape[1]-w0:]=0                                          # what slid in from the side is left out
        if mask is not None: mask=np.zeros_like(mask)
    f=np.stack([cv2.cvtColor(x,cv2.COLOR_BGR2GRAY).astype(np.float32) for x in frames]); n=len(f); err=None
    if refs:                                                                                        # moving minus settled, from the same eye point
        f=f-np.stack([cv2.cvtColor(x,cv2.COLOR_BGR2GRAY).astype(np.float32) for x in refs]); err=np.abs(f).mean(0)
    d1=np.abs(f[1:]-f[:-1]).mean(0); d2=(np.abs(f[:-2]-2*f[1:-1]+f[2:]).mean(0)/2) if n>2 else np.zeros_like(d1)
    mean=np.mean(np.stack(frames).astype(np.float32),0).astype(np.uint8); cv2.imwrite(f'{O}/{name}_mean.jpg',mean,[1,90]); cv2.imwrite(f'{O}/{name}_a.jpg',frames[n//2],[1,92]); cv2.imwrite(f'{O}/{name}_b.jpg',refs[n//2] if refs else frames[n//2+1],[1,92])
    s=cv2.GaussianBlur(d2,(0,0),1.2); t=np.clip(np.log2(np.maximum(s,1e-3))/np.log2(10.0),0,1)      # 1 step .. 10 steps
    heat=cv2.applyColorMap((t*255).astype(np.uint8),cv2.COLORMAP_JET); a=np.clip((s-0.7)/0.8,0,1)[...,None]*0.8; cv2.imwrite(f'{O}/{name}_heat.jpg',(mean*(1-a)*0.6+mean*0.0+heat*a+mean*(1-a)*0.0).clip(0,255).astype(np.uint8),[1,90])
    gh,gw=5,8; hh,ww=d2.shape; cells=[(float(d2[r*hh//gh:(r+1)*hh//gh,c*ww//gw:(c+1)*ww//gw].mean()),c,r) for r in range(gh) for c in range(gw)]; cells.sort(reverse=True)
    out={'name':name,'clock':clock,'n':n,'d1':round(float(d1.mean()),3),'d2':round(float(d2.mean()),3),'flick':round(float((d2>1.5).mean()*100),2),'p99':round(float(np.percentile(d2,99)),2),
         'worst':[[c,r,round(v,2)] for v,c,r in cells[:4]],'grid':[[round(float(d2[r*hh//gh:(r+1)*hh//gh,c*ww//gw:(c+1)*ww//gw].mean()),2) for c in range(gw)] for r in range(gh)]}
    if mask is not None:                                                                          # the same outside what moves by itself
        k=mask==0; cell=lambda r,c:(d2[r*hh//gh:(r+1)*hh//gh,c*ww//gw:(c+1)*ww//gw],k[r*hh//gh:(r+1)*hh//gh,c*ww//gw:(c+1)*ww//gw]); G=[[(float(a[b].mean()) if b.sum()>40 else -1.0) for a,b in [cell(r,c) for c in range(gw)]] for r in range(gh)]
        ws=sorted(((G[r][c],c,r) for r in range(gh) for c in range(gw)),reverse=True)[:4]
        out.update({'d2s':round(float(d2[k].mean()) if k.any() else 0.0,3),'d1s':round(float(d1[k].mean()) if k.any() else 0.0,3),'solid':round(float(k.mean()*100),1),'p99s':round(float(np.percentile(d2[k],99)) if k.any() else 0.0,2),'worsts':[[c,r,round(v,2)] for v,c,r in ws],'grids':[[round(v,2) for v in row] for row in G]})
        m=mean.copy(); m[mask>0]=(m[mask>0]*0.45+np.array([120,60,0])*0.55).astype(np.uint8); cv2.imwrite(f'{O}/{name}_mask.jpg',m,[1,80])
    if keep:
        np.save(f'{O}/{name}_d2.npy',d2.astype(np.float16)); np.save(f'{O}/{name}_d1.npy',d1.astype(np.float16))
        if mask is not None: np.save(f'{O}/{name}_mask.npy',mask.astype(np.uint8))
    if roi: x0,y0,x1,y1=roi; out['roi']=[round(float(d1[y0:y1,x0:x1].mean()),3),round(float(d2[y0:y1,x0:x1].mean()),3),round(float(np.percentile(d2[y0:y1,x0:x1],99)),2)]
    if err is not None:
        out['err']=round(float(err.mean()),3); out['errs']=round(float(err[mask==0].mean()),3) if mask is not None and (mask==0).any() else out['err']
        e=np.clip(err*12,0,255).astype(np.uint8); cv2.imwrite(f'{O}/{name}_err.jpg',cv2.applyColorMap(e,cv2.COLORMAP_INFERNO),[1,88])
    json.dump(out,open(f'{O}/{name}.json','w')); return out
def decode(d): return cv2.imdecode(np.frombuffer(base64.b64decode(d.split(',')[1]),np.uint8),cv2.IMREAD_COLOR)
def maskOf(m):
    w,h,s=m; a=(np.frombuffer(s.encode(),np.uint8).reshape(h,w)[::-1]==ord('1')).astype(np.uint8); a=cv2.resize(a,(W,H),interpolation=cv2.INTER_NEAREST)
    return cv2.dilate(a,np.ones((5,5),np.uint8))
def room():                                              # megabytes that our processes may still take (they share one limit), None if unknown
    try:
        g=[l.split(':')[2].strip() for l in open('/proc/self/cgroup') if ':memory:' in l][0]; d='/sys/fs/cgroup/memory'+g; s=dict(l.split() for l in open(d+'/memory.stat'))
        return (int(open(d+'/memory.limit_in_bytes').read())-int(s['rss'])-int(s['shmem']))/1048576
    except Exception: return None
async def main():
    port=film2.serve(); t0=time.time(); os.makedirs(O,exist_ok=True)
    async with async_playwright() as p:
        S={}; lost=[False]; dead=[False]                  # the graphics context or the whole page can be taken away when memory runs short: the job is then repeated on a fresh page
        async def load():
            for i in range(12):                           # a page needs about two gigabytes: wait up to a minute for others to finish
                r=room()
                if r is None or r>2000: break
                if i==0: print('%5.0f waiting for memory (%d MB left)'%(time.time()-t0,r),flush=True)
                await asyncio.sleep(5)
            if not S.get('b') or not S['b'].is_connected(): S['b']=await bath.launch(p)
            if S.get('pg'):
                try: await S['pg'].close()
                except Exception: pass
            pg=S['pg']=await S['b'].new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(1800000); dead[0]=False
            pg.on('console',lambda m:'GPU stall' in m.text or 'KHR_parallel' in m.text or 'does not belong to this context' in m.text or (('Context Lost' in m.text or 'CONTEXT_LOST' in m.text) and lost.__setitem__(0,True)) or ('Shader Error' in m.text and (print('A SHADER DOES NOT COMPILE, giving up:\n'+m.text[:1500],flush=True),os._exit(3))) or print('%5.0f [%s]'%(time.time()-t0,m.type),m.text[:300],flush=True)); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:600],flush=True)); pg.on('crash',lambda *_:(print('%5.0f the page crashed (out of memory?)'%(time.time()-t0),flush=True),dead.__setitem__(0,True)))
            bath.watch(pg); await pg.route('https://cdn.jsdelivr.net/**',bath.cdn)
            await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}'); await pg.wait_for_function('window.READY===true',timeout=240000)
            await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()"); print('%5.0f all there'%(time.time()-t0),flush=True)
            try: await pg.evaluate(SWITCH)
            except Exception as e: print('switches:',str(e)[:300],flush=True)
            return pg
        for again in range(3):
            try: pg=await load(); break
            except Exception as e: print('%5.0f loading failed: %s'%(time.time()-t0,str(e)[:200]),flush=True); await asyncio.sleep(10)
        for j in J:
            for again in range(4):
                lost[0]=False
                try:
                    clock=await pg.evaluate(START,j); frames=[]; refs=None; n=j.get('n',24)
                    for i in range(n): frames.append(decode(await pg.evaluate(STEP)))
                    try: mask=await pg.evaluate('window.FLK ? FLK.mask() : null'); mask=maskOf(mask) if mask else None
                    except Exception as e: mask=None; print('no mask:',str(e)[:200],flush=True)
                    if j.get('ref'): refs=[decode(await pg.evaluate(REF,[i,int(j['ref'])+(12 if i==0 else 0)])) for i in range(n)]
                    if not lost[0] and not dead[0] and not await pg.evaluate("APP.renderer.getContext().isContextLost()"): break
                except Exception as e:
                    await asyncio.sleep(1)
                    if not lost[0] and not dead[0]: raise
                print('%5.0f %s: the graphics context or the page was lost (memory?), the page is loaded again and the job repeated'%(time.time()-t0,j['name']),flush=True); await asyncio.sleep(5)
                try: pg=await load()
                except Exception as e: print('%5.0f loading failed: %s'%(time.time()-t0,str(e)[:200]),flush=True); dead[0]=True
            else: print('%5.0f %s: given up'%(time.time()-t0,j['name']),flush=True); continue
            r=measure(j['name'],frames,clock,mask,refs,j.get('roi'),j.get('keep'),j.get('pan')); print('%5.0f %-14s d1 %6.2f  d2 %6.2f  flick %5.1f %%  p99 %5.1f  worst cells %s'%(time.time()-t0,r['name'],r['d1'],r['d2'],r['flick'],r['p99'],r['worst'])+('   solid %.0f %%: d2 %.2f  p99 %.1f  worst %s'%(r['solid'],r['d2s'],r['p99s'],r['worsts']) if 'd2s' in r else '')+('   err %.2f (solid %.2f)'%(r['err'],r['errs']) if 'err' in r else '')+('   roi d1 %.2f d2 %.2f p99 %.1f'%tuple(r['roi']) if 'roi' in r else ''),flush=True)
        print('gl error',await pg.evaluate("APP.renderer.getContext().getError()"),'programs',await pg.evaluate("APP.renderer.info.programs.length")); await S['b'].close()
asyncio.run(main())
