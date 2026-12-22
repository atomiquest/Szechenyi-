"""Keeps a page open. Drop /tmp/live/NAME.js -> evaluates it, writes NAME.png + NAME.txt."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import asyncio,threading,socket,sys,re,os,glob,time
sys.path.insert(0,ROOT+'/tools'); import serve
from playwright.async_api import async_playwright
Q=sys.argv[1]; W,H=int(sys.argv[2]),int(sys.argv[3]); D=os.environ.get('LIVE_DIR','/tmp/live'); os.makedirs(D,exist_ok=True)
for f in glob.glob(D+'/*'): os.remove(f)
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
srv=serve.S(('127.0.0.1',port),serve.H);threading.Thread(target=srv.serve_forever,daemon=True).start()
async def cdn(route):
    p=re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/',ROOT+r'/node_modules/\1/',route.request.url.split('?')[0])
    await (route.fulfill(path=p,content_type='text/javascript',headers={'Access-Control-Allow-Origin':'*'}) if os.path.isfile(p) else route.abort())
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        pg=await b.new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(900000)
        log=lambda *a:print(*a,flush=True)
        pg.on('console',lambda m:None if 'GPU stall' in m.text else log('[%s]'%m.type,m.text[:3000])); pg.on('pageerror',lambda e:log('[pageerror]',str(e)[:2000]))
        await pg.route('https://cdn.jsdelivr.net/**',cdn)
        t=time.time(); await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}')
        while not await pg.evaluate('window.READY===true'): await asyncio.sleep(1)
        log('READY',time.time()-t)
        while not os.path.exists(D+'/quit'):
            for f in sorted(glob.glob(D+'/*.js')):
                n=f[:-3]; c=open(f).read(); os.remove(f); t=time.time()
                try: r=await pg.evaluate(c); await pg.screenshot(path=n+'.png')
                except Exception as e: r='ERR '+str(e)[:1500]
                open(n+'.txt','w').write(f'{time.time()-t:.1f}s {r}'); log(n,open(n+'.txt').read()[:600])
            await asyncio.sleep(.3)
        await b.close()
asyncio.run(main())
