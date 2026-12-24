"""Film of nightfall: the page's own clock stepped picture by picture (browser and folders: see bath.py).
python film2.py DIR preview|TAKE[,TAKE] [w h] [tex]     pictures: <BATH_OUT>/film/<take>/0000.jpg, sound events: <BATH_OUT>/film/<take>.json
BATH_FILM_QUERY: how the page is opened, default ?test&q=high&rt=off (on a fast card: ?test&q=max&rt=full)
A take with clocks is a time-lapse (evening.begin); without, time runs as it is."""
import asyncio,sys,re,os,socket,threading,http.server,time,json,base64
from playwright.async_api import async_playwright
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import bath
D=os.path.abspath(sys.argv[1]); MODE=sys.argv[2]; W=int(sys.argv[3]) if len(sys.argv)>3 else 720; H=int(sys.argv[4]) if len(sys.argv)>4 else 1280; TEX=sys.argv[5] if len(sys.argv)>5 else '1024'; FPS=int(os.environ.get('BATH_FPS','24'))
# name: seconds, eye at start, end; point looked at at start, end; field of view; clock at start, end (minutes, None: real time); what happens
# The first three cameras are the places where the visitor stood with his own camera (solved from his pictures); the others are view points of the page.
# Since 23 Dec nobody else is in the courtyard: the takes show the lamps, the floodlights and the shadows in the steam, in the order of the clock
# (lamps, leda, wedge, fence, you, lamp, night = 57 s; leda is cut to wedge when Leda's floodlight strikes, 973.4; in wedge and fence the eye walks sideways).
TAKES={
 'day':   (12.0,[29.75,1.98,20.50],[29.39,1.98,20.04],[35.9,3.7,1.9],[36.55,3.6,1.44],56.0,909,950,'',None),
 'lamps': ( 8.5,[27.55,1.58,2.35],[27.15,1.58,2.12],[9.6,3.9,-6.4],[9.35,3.61,-6.76],47.6,950,966.5,'',None),
 'leda':  (12.5,[29.35,1.66,6.15],[29.67,1.66,5.74],[37.3,3.0,-2.9],[37.63,2.84,-3.16],48.0,966.5,973.4,'',None),
 'wedge': (10.0,[52.3,1.68,3.0],[52.1,1.68,0.8],[34.1,3.6,0],[34.1,4.4,0],58.0,973.4,979,'',None),
 'fence': ( 6.0,[26.36,1.68,-5.14],[27.34,1.68,-3.16],[37.7,1.9,-9.5],[37.7,2.3,-9.5],60.0,None,None,'',None),
 'you':   ( 7.0,[29.05,1.68,-5.3],[29.22,1.68,-5.42],[37.2,4.5,-11],[37.2,4.8,-11],70.0,None,None,'wave',None),
 'lamp':  ( 6.0,[39.0,0.23,4.5],[38.6,0.23,4.3],[28.75,4.0,11.5],[28.75,4.6,11.5],60.0,1034,1034,'',None),
 'night': ( 7.0,[52.3,1.68,2.6],[52.1,1.68,1.2],[34.1,3.9,0],[34.1,4.3,0],58.0,1034,1034,'',None),
 # the night film (no daylight): the clock starts at 16:20 with every light on; in the order of the clock
 'wedge2':(10.0,[52.3,1.68,3.0],[52.1,1.68,0.8],[34.1,3.6,0],[34.1,4.4,0],58.0,980,983,'',None),
 'water2':( 8.0,[45.09,0.23,1.16],[42.61,0.23,0.90],[34.1,3.0,0],[34.1,3.4,0],60.0,983,985.5,'',None),
 'fence2':( 8.0,[26.36,1.68,-5.14],[27.34,1.68,-3.16],[37.7,1.9,-9.5],[37.7,2.3,-9.5],60.0,985.5,988,'',None),
 'you2':  ( 7.0,[29.05,1.68,-5.3],[29.22,1.68,-5.42],[37.2,4.5,-11],[37.2,4.8,-11],70.0,988,990,'wave',None),
 'lamp2': ( 6.0,[39.0,0.23,4.5],[38.6,0.23,4.3],[28.75,4.0,11.5],[28.75,4.6,11.5],60.0,1012,1014,'',None),
 'night2':( 8.0,[52.3,1.68,2.6],[52.1,1.68,1.2],[34.1,3.9,0],[34.1,4.3,0],58.0,1034,1034,'',None),
 # night falls (key N, from 16:20 to 17:15), at half the page's length: for looking at outlines while the light goes
 'fall_leda': (14.0,[29.9,1.68,5.4],[29.9,1.68,5.4],[36.6,3.9,-2],[36.6,3.9,-2],62.0,980,1035,'',None),
 'fall_lamp': (14.0,[36.5,0.23,6.2],[36.5,0.23,6.2],[28.75,3.9,11.5],[28.75,3.9,11.5],62.0,980,1035,'',None),
 'fall_far':  (14.0,[52.2,1.68,1.89],[52.2,1.68,1.89],[34.1,3.7,0],[34.1,3.7,0],62.0,980,1035,'',None),
 # for measuring, not for the film: the camera of his video 4089 held still (share of the upper half that changes within 3.2 s; shoot upright)
 'm_leda':( 5.0,[28.1985,1.6796,7.9867],[28.1985,1.6796,7.9867],[40.67,2.828,-7.607],[40.67,2.828,-7.607],30.541,None,None,'',None)}
K=float(os.environ.get('SPEED','1'))          # SPEED=4: a quarter of the pictures, for trying the cuts
class Hd(http.server.SimpleHTTPRequestHandler):
    extensions_map={**http.server.SimpleHTTPRequestHandler.extensions_map,'.js':'text/javascript','.json':'application/json','.webp':'image/webp'}
    def __init__(s,*a,**k): super().__init__(*a,directory=D,**k)
    def handle_one_request(s):
        try: super().handle_one_request()
        except (ConnectionResetError,BrokenPipeError): s.close_connection=True
    def log_message(s,*a): pass
class Deep(http.server.ThreadingHTTPServer):
    request_queue_size=256; daemon_threads=True      # the default queue of 5 made Windows refuse connections while the page loaded its files (24 Dec)
def serve():
    s=socket.socket(); s.bind(('127.0.0.1',0)); port=s.getsockname()[1]; s.close()
    srv=Deep(('127.0.0.1',port),Hd); threading.Thread(target=srv.serve_forever,daemon=True).start(); return port
cdn=bath.cdn
JS="""
window.FILM = { heard: [], on: false, t: 0,
  at(P, u) { const [sec, a, b, c, d, fov, c0, c1, what, crowd] = P, e = u * u * (3 - 2 * u), k = 0.5 * e + 0.5 * u, q = (x, y) => x.map((v, i) => v + (y[i] - v) * k), A = APP;
    A.walker.frozen = true; A.camera.fov = fov; A.camera.updateProjectionMatrix(); A.camera.position.set(...q(a, b)); A.camera.lookAt(...q(c, d)); A.camera.updateMatrixWorld();
    const r = new A.THREE.Euler().setFromQuaternion(A.camera.quaternion, 'YXZ'); A.walker.yaw = r.y; A.walker.pitch = 0;
    const t = u * sec, s = (x, lo, hi) => { const v = Math.min(1, Math.max(0, (x - lo) / (hi - lo))); return v * v * (3 - 2 * v); }; A.walker.waving = what === 'wave' ? s(t, 1.2, 2.2) * (1 - s(t, 5.2, 6.3)) : 0; },
  async start(P) { const A = APP, [sec, , , , , , c0, c1, , crowd] = P; if (crowd != null) A.crowd?.start?.(crowd); A.ui.hide?.(); this.on = false; this.heard = []; this.t = 0; this.at(P, 0);
    if (!this.hooked) { this.hooked = true; for (const k of ['lamp', 'other', 'step', 'splash']) if (A.sound?.[k]) A.sound[k] = (...a) => { if (this.on) this.heard.push([+this.t.toFixed(3), k, a]); }; }
    if (A.evening) { await A.evening.load?.(); if (c0 != null) A.evening.begin(c0, sec, c1); else { A.evening.stop?.(); A.evening.set(979); } }
    A.reflection.valid = false; A.fog.reset(); A.post.resetHistory(); for (let i = 0; i < 16; i++) A.frame(0); this.on = true; },
  shot(P, i, n) { this.t = i / 24; this.at(P, i / (n - 1)); APP.frame(1 / 24 * (P[6] == null ? window.SPEEDK || 1 : 1)); return APP.renderer.domElement.toDataURL('image/jpeg', 0.94); } };
"""
async def main():
    port=serve(); t0=time.time(); say=lambda *a: print('%5.0f'%(time.time()-t0),*a,flush=True)
    async with async_playwright() as p:
        b=await bath.launch(p)
        pg=await b.new_page(viewport={'width':W,'height':H})
        pg.on('console',lambda m:'GPU stall' in m.text or say('[%s]'%m.type,m.text[:300])); pg.on('pageerror',lambda e:say('[pageerror]',str(e)[:600])); pg.on('crash',lambda *_:(say('CRASH'),os._exit(1)))
        pg.set_default_timeout(1800000); bath.watch(pg); await pg.route('https://cdn.jsdelivr.net/**',cdn)
        await pg.goto(f"http://127.0.0.1:{port}/index.html{os.environ.get('BATH_FILM_QUERY','?test&q=high&rt=off')}&tex={TEX}"); await pg.wait_for_function('window.READY===true',timeout=240000); say('ready')
        await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()"); say('all there'); await pg.evaluate(JS); await pg.evaluate(f'window.SPEEDK={K}')
        names=list(TAKES) if MODE=='preview' else MODE.split(',')
        for n in names:
            P=list(TAKES[n]); P[0]/=K; N=round(P[0]*FPS); o=os.path.join(bath.FILM,n)+os.sep; os.makedirs(o,exist_ok=True); await pg.evaluate("P=>FILM.start(P)",P)
            pick=set(range(N)) if MODE!='preview' else {0,N//4,N//2,3*N//4,N-1}
            for i in range(N):
                d=await pg.evaluate("([P,i,n,keep])=>{ const d=FILM.shot(P,i,n); return keep?d:''; }",[P,i,N,i in pick])
                if d: open(f'{o}{i:04d}.jpg','wb').write(base64.b64decode(d.split(',')[1]))
                if i%24==0: say(n,i,'of',N,await pg.evaluate("APP.evening?+APP.evening.clock.toFixed(1):null"))
            json.dump(await pg.evaluate("FILM.heard"),open(os.path.join(bath.FILM,n+'.json'),'w')); say(n,'done')
        await b.close(); say('done')
if __name__=='__main__': asyncio.run(main())
