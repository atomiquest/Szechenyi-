"""Stills of the page: python stills.py DIR OUT_DIR W H VIEWS [query]
VIEWS: JSON text or a file with it: a list of [name, eye, point looked at, clock or null, field of view or null]. STILL_FRAMES: pictures drawn before one is kept (default 20)."""
import asyncio,sys,os,json,base64,time
sys.argv_keep=sys.argv; D,O,W,H,S=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),None; Q=sys.argv[6] if len(sys.argv)>6 else '?test&q=high&rt=off&tex=512'
sys.argv=['film2.py',D,'none']; import film2; from film2 import bath; S=bath.text_or_file(sys.argv_keep[5])
from playwright.async_api import async_playwright
async def main():
    port=film2.serve(); t0=time.time(); os.makedirs(O,exist_ok=True); log=[]
    async with async_playwright() as p:
        b=await bath.launch(p)
        pg=await b.new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(900000)
        pg.on('console',lambda m:'GPU stall' in m.text or 'KHR_parallel' in m.text or (log.append(m.text[:300]),print('%5.0f [%s]'%(time.time()-t0,m.type),m.text[:300],flush=True))); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:600],flush=True)); pg.on('crash',lambda *_:(print('CRASH',flush=True),os._exit(1)))
        await pg.route('https://cdn.jsdelivr.net/**',bath.cdn)
        await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}'); await pg.wait_for_function('window.READY===true'); print('%5.0f ready'%(time.time()-t0),flush=True)
        await pg.evaluate('window.NF=%d'%int(os.environ.get('STILL_FRAMES','20'))); await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()"); print('%5.0f all there'%(time.time()-t0),flush=True)
        for name,pos,look,clock,fov in S:
            d=await pg.evaluate("""async ([pos,look,clock,fov])=>{ const A=APP; A.ui.hide?.(); if (A.evening) { await A.evening.load?.(); A.evening.stop?.(); A.evening.set(clock ?? 979); }
              A.walker.frozen=true; A.camera.fov=fov||62; A.camera.updateProjectionMatrix(); A.camera.position.set(...pos); A.camera.lookAt(...look); A.camera.updateMatrixWorld(); const e=new A.THREE.Euler().setFromQuaternion(A.camera.quaternion,'YXZ'); A.walker.yaw=e.y;
              A.reflection.valid=false; A.fog.reset(); A.post.resetHistory(); for (let i=0;i<(window.NF||34);i++) { A.frame(1/30); if (i%8===7 && i<(window.NF||34)-1) await new Promise(r=>setTimeout(r,0)); } return A.renderer.domElement.toDataURL('image/jpeg',0.9); }""",[pos,look,clock,fov])
            open(f'{O}/{name}.jpg','wb').write(base64.b64decode(d.split(',')[1])); print('%5.0f'%(time.time()-t0),name,flush=True)
        print('gl error',await pg.evaluate("APP.renderer.getContext().getError()"),'programs',await pg.evaluate("APP.renderer.info.programs.length")); await b.close()
asyncio.run(main())
