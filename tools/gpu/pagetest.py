"""The real page: does it start, enter and walk? python pagetest.py DIR [query] [out.png]   PAGE_SIZE=1280x800 sets the window (default 640x360)"""
import asyncio,sys,re,os,socket,threading,http.server,time,json
from playwright.async_api import async_playwright
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import bath
D=os.path.abspath(sys.argv[1]); Q=sys.argv[2] if len(sys.argv)>2 else '?q=low&tex=512&rt=off'; O=sys.argv[3] if len(sys.argv)>3 else os.path.join(bath.OUT,'page.png')
bad=[]
class Hd(http.server.SimpleHTTPRequestHandler):
    extensions_map={**http.server.SimpleHTTPRequestHandler.extensions_map,'.js':'text/javascript','.json':'application/json','.webp':'image/webp'}
    def __init__(s,*a,**k): super().__init__(*a,directory=D,**k)
    def handle_one_request(s):
        try: super().handle_one_request()
        except (ConnectionResetError,BrokenPipeError): s.close_connection=True
    def log_message(s,f,*a):
        if len(a)>1 and str(a[1]) not in('200','304'): bad.append(a[:2])
s=socket.socket(); s.bind(('127.0.0.1',0)); port=s.getsockname()[1]; s.close()
class Deep(http.server.ThreadingHTTPServer):
    request_queue_size=256; daemon_threads=True
srv=Deep(('127.0.0.1',port),Hd); threading.Thread(target=srv.serve_forever,daemon=True).start()
cdn=bath.cdn
async def main():
    t0=time.time()
    async with async_playwright() as p:
        b=await bath.launch(p)
        pg=await b.new_page(viewport=dict(zip(('width','height'),map(int,os.environ.get('PAGE_SIZE','640x360').split('x')))))
        pg.on('console',lambda m:'GPU stall' in m.text or print('%5.0f [%s]'%(time.time()-t0,m.type),m.text[:900],flush=True)); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:1500],flush=True)); pg.on('crash',lambda *_:(print('CRASH',flush=True),os._exit(3)))
        bath.watch(pg); await pg.route('https://cdn.jsdelivr.net/**',cdn)
        if 'gltime' in Q: import gltime; await pg.add_init_script(gltime.JS)
        await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}')
        await pg.wait_for_function('window.READY===true',timeout=400000); print('%5.0f ready'%(time.time()-t0),flush=True)
        os.makedirs(os.path.dirname(os.path.abspath(O)),exist_ok=True); await pg.screenshot(path=O.replace('.png','_title.png'),timeout=120000)
        await pg.keyboard.press('Enter'); await asyncio.sleep(6); await pg.screenshot(path=O.replace('.png','_open.png'),timeout=120000); await asyncio.sleep(6)
        print(await pg.evaluate("JSON.stringify({pos:APP.camera.position.toArray().map(v=>+v.toFixed(2)),inWater:APP.walker.inWater,clock:APP.evening.clock,q:APP.state.quality,rays:APP.state.rays,calls:APP.renderer.info.render.calls,frame:APP.renderer.info.render.frame})"))
        await pg.keyboard.down('KeyW'); await asyncio.sleep(10); await pg.keyboard.up('KeyW')
        print(await pg.evaluate("JSON.stringify({pos:APP.camera.position.toArray().map(v=>+v.toFixed(2))})"))
        await pg.screenshot(path=O,timeout=120000); print('requests that failed',bad)
        if 'gltime' in Q: gltime.report(await pg.evaluate(gltime.READ),sys.stdout)
        await b.close()
asyncio.run(main())
