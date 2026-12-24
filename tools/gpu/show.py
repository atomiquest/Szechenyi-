"""The show as key N starts it: python show.py DIR OUT [query] [w h]  -> pictures every few seconds of the show, the clock beside them"""
import asyncio,sys,os,json,base64,time
D,O=sys.argv[1],sys.argv[2]; Q=sys.argv[3] if len(sys.argv)>3 else '?test&q=high&rt=off&tex=512'; W=int(sys.argv[4]) if len(sys.argv)>4 else 400; H=int(sys.argv[5]) if len(sys.argv)>5 else 250
sys.argv=['film2.py',D,'none']; import film2; from film2 import bath
from playwright.async_api import async_playwright
async def main():
    port=film2.serve(); t0=time.time(); os.makedirs(O,exist_ok=True)
    async with async_playwright() as p:
        b=await bath.launch(p)
        pg=await b.new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(900000)
        pg.on('console',lambda m:'GPU stall' in m.text or 'KHR_parallel' in m.text or print('%5.0f [%s]'%(time.time()-t0,m.type),m.text[:300],flush=True)); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:600],flush=True)); pg.on('crash',lambda *_:(print('CRASH',flush=True),os._exit(1)))
        bath.watch(pg); await pg.route('https://cdn.jsdelivr.net/**',bath.cdn)
        await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}'); await pg.wait_for_function('window.READY===true',timeout=240000)
        await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()")
        await pg.evaluate("""async () => { const A = APP; A.ui.hide?.(); A.walker.frozen = true; A.camera.fov = 52; A.camera.updateProjectionMatrix(); A.camera.position.set(29.5, 1.66, 6.0); A.camera.lookAt(37.4, 3.0, -3.0); A.camera.updateMatrixWorld();
          const e = new A.THREE.Euler().setFromQuaternion(A.camera.quaternion, 'YXZ'); A.walker.yaw = e.y; for (let i = 0; i < 12; i++) A.frame(1 / 30); A.crowd?.start?.(0); }""")
        print('%5.0f before: clock'%(time.time()-t0),await pg.evaluate("APP.evening.clock"),'playing',await pg.evaluate("APP.evening.playing"),flush=True)
        await pg.evaluate("(async () => { const p = APP.evening.play(); for (let i = 0; i < 400 && !APP.evening.playing; i++) { APP.frame(1 / 30); await new Promise(r => setTimeout(r, 30)); } await Promise.race([p, new Promise(r => setTimeout(r, 100))]); })()")
        print('%5.0f started: clock'%(time.time()-t0),await pg.evaluate("APP.evening.clock"),'playing',await pg.evaluate("APP.evening.playing"),flush=True)
        log=[]; n=0
        for k in range(14):
            r=await pg.evaluate("""() => { const A = APP; for (let i = 0; i < 24; i++) A.frame(1 / 6); const u = A.lighting.uniforms; return { clock: +A.evening.clock.toFixed(2), playing: A.evening.playing, spots: A.lighting.spots.map(s => +(s.gain ?? 0).toFixed(2)), jpg: A.renderer.domElement.toDataURL('image/jpeg', 0.88) }; }""")
            open(f'{O}/{k:02d}.jpg','wb').write(base64.b64decode(r['jpg'].split(',')[1])); print('%5.0f show second %3d clock %s playing %s floodlights %s'%(time.time()-t0,(k+1)*4,r['clock'],r['playing'],r['spots']),flush=True)
            if not r['playing']: break
        print('gl error',await pg.evaluate("APP.renderer.getContext().getError()"),'programs',await pg.evaluate("APP.renderer.info.programs.length")); await b.close()
asyncio.run(main())
