"""Stills of the page: python stills.py DIR OUT_DIR W H VIEWS [query]
VIEWS: JSON text or a file with it: a list of [name, eye, point looked at, clock or null, field of view or null]. STILL_FRAMES: pictures drawn before one is kept (default 20).
The pictures of a view are drawn in one go. (Until 24 Dec the tool handed control back to the browser every 8 pictures; with the window hidden and, it seems, the screen
asleep, each hand-over could block for 10 to 30 s while the card idled. &handover in the query brings that back; &tprobe times every picture and samples the card.)"""
import asyncio,sys,os,json,base64,time
sys.argv_keep=sys.argv; D,O,W,H,S=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),None; Q=sys.argv[6] if len(sys.argv)>6 else '?test&q=high&rt=off&tex=512'
sys.argv=['film2.py',D,'none']; import film2; from film2 import bath; S=bath.text_or_file(sys.argv_keep[5])
from playwright.async_api import async_playwright
def load_probe():
    """With tprobe in the query: is the PC on mains power, and the graphics card's own totals once a second into OUT/load.csv (load, memory, temperature, power: no list of programs)."""
    import subprocess, shutil
    try:
        import ctypes
        class P(ctypes.Structure): _fields_=[('ac',ctypes.c_ubyte),('flag',ctypes.c_ubyte),('percent',ctypes.c_ubyte),('saver',ctypes.c_ubyte),('left',ctypes.c_ulong),('full',ctypes.c_ulong)]
        q=P(); ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(q)); print('power: %s, battery %d %%, battery saver %s'%({0:'ON BATTERY',1:'on mains'}.get(q.ac,'unknown'),q.percent,'ON' if q.saver==1 else 'off'),flush=True)
    except Exception as e: print('power: not read (%s)'%str(e)[:80],flush=True)
    exe=shutil.which('nvidia-smi')
    if not exe: print('load: no nvidia-smi found',flush=True); return None
    try: return subprocess.Popen([exe,'--query-gpu=timestamp,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,pstate','--format=csv,noheader','-l','1'],stdout=open(os.path.join(O,'load.csv'),'w'),stderr=subprocess.STDOUT)
    except Exception as e: print('load: not started (%s)'%str(e)[:80],flush=True); return None
async def main():
    port=film2.serve(); t0=time.time(); os.makedirs(O,exist_ok=True); log=[]
    smi=load_probe() if 'tprobe' in Q else None
    async with async_playwright() as p:
        b=await bath.launch(p)
        pg=await b.new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(900000)
        pg.on('console',lambda m:'GPU stall' in m.text or 'KHR_parallel' in m.text or (log.append(m.text[:300]),print('%5.0f [%s]'%(time.time()-t0,m.type),m.text[:300],flush=True))); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:600],flush=True)); pg.on('crash',lambda *_:(print('CRASH',flush=True),os._exit(1)))
        bath.watch(pg); await pg.route('https://cdn.jsdelivr.net/**',bath.cdn)
        await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}'); await pg.wait_for_function('window.READY===true',timeout=240000); print('%5.0f ready'%(time.time()-t0),flush=True)
        await pg.evaluate('window.NF=%d'%int(os.environ.get('STILL_FRAMES','20'))); await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()"); print('%5.0f all there'%(time.time()-t0),flush=True)
        for name,pos,look,clock,fov in S:
            d=await pg.evaluate("""async ([pos,look,clock,fov])=>{ const A=APP, T0=performance.now(); let TW=0; A.ui.hide?.(); if (A.evening) { await A.evening.load?.(); A.evening.stop?.(); A.evening.set(clock ?? 979); } const T1=performance.now();
              A.walker.frozen=true; A.camera.fov=fov||62; A.camera.updateProjectionMatrix(); A.camera.position.set(...pos); A.camera.lookAt(...look); A.camera.updateMatrixWorld(); const e=new A.THREE.Euler().setFromQuaternion(A.camera.quaternion,'YXZ'); A.walker.yaw=e.y;
              A.reflection.valid=false; A.fog.reset(); A.post.resetHistory(); const FT=[], PRB=location.search.includes('tprobe'), GL=A.renderer.getContext(); for (let i=0;i<(window.NF||34);i++) { const f0=performance.now(); A.frame(1/30); if (PRB) GL.finish(); FT.push(performance.now()-f0); if (location.search.includes('handover') && i%8===7 && i<(window.NF||34)-1) { const w=performance.now(); await new Promise(r=>setTimeout(r,0)); TW+=performance.now()-w; } } A.renderer.getContext().finish(); const T2=performance.now(), D=A.renderer.domElement.toDataURL('image/jpeg',0.9); const mx=Math.max(...FT); window.STILL_T=[T1-T0, T2-T1-TW, TW, performance.now()-T2, mx, FT.indexOf(mx), FT.filter(v=>v>100).length, A.renderer.info.programs.length].map(v=>Math.round(v)); return D; }""",[pos,look,clock,fov])
            open(f'{O}/{name}.jpg','wb').write(base64.b64decode(d.split(',')[1])); print('%5.0f'%(time.time()-t0),time.strftime('%H:%M:%S') if smi else '',name,'  ms: clock %d, pictures %d, waits %d, read-out %d; slowest picture %d ms (number %d), %d over 100 ms; programs %d'%tuple(await pg.evaluate('window.STILL_T')),flush=True)
        print('gl error',await pg.evaluate("APP.renderer.getContext().getError()"),'programs',await pg.evaluate("APP.renderer.info.programs.length")); await b.close()
        if smi: smi.terminate()
asyncio.run(main())
