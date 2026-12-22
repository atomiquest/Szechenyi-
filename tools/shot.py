"""Screenshots of a page under site/ in headless Chromium (llvmpipe WebGL2). Starts its own server.
usage: shot.py --page index.html --out /tmp/a.png [--w 960 --h 540] [--wait "window.READY===true"] [--timeout 180]
       [--js "expr evaluated before each shot"] (repeat --js/--out pairs for several shots of one load) [--query "?x=1"]
Console messages and errors are printed. CDN requests to cdn.jsdelivr.net/npm/three@X/ are served from node_modules."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import argparse,asyncio,json,threading,socket,sys,re,os
sys.path.insert(0,ROOT+'/tools'); import serve
from playwright.async_api import async_playwright
a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--page',default='index.html');a.add_argument('--out',action='append',required=True);a.add_argument('--js',action='append',default=[])
a.add_argument('--w',type=int,default=960);a.add_argument('--h',type=int,default=540);a.add_argument('--wait',default='window.READY===true');a.add_argument('--timeout',type=int,default=180);a.add_argument('--query',default='')
A=a.parse_args()
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
srv=serve.S(('127.0.0.1',port),serve.H);threading.Thread(target=srv.serve_forever,daemon=True).start()
async def cdn(route):
    p=re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/',ROOT+r'/node_modules/\1/',route.request.url.split('?')[0])
    if os.path.isfile(p): await route.fulfill(path=p,content_type='text/javascript' if p.endswith('.js') else None,headers={'Access-Control-Allow-Origin':'*'})
    else: print('CDN MISS',route.request.url); await route.abort()
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        pg=await b.new_page(viewport={'width':A.w,'height':A.h})
        pg.on('console',lambda m:print('[%s]'%m.type,m.text[:1500])); pg.on('pageerror',lambda e:print('[pageerror]',str(e)[:1500]))
        await pg.route('https://cdn.jsdelivr.net/**',cdn)
        await pg.goto(f'http://127.0.0.1:{port}/{A.page}{A.query}')
        try: await pg.wait_for_function(A.wait,timeout=A.timeout*1000)
        except Exception as e: print('WAIT FAILED',str(e)[:200])
        for i,o in enumerate(A.out):
            if i<len(A.js) and A.js[i]:
                r=await pg.evaluate(A.js[i]); 
                if r is not None: print('js:',r)
            await pg.screenshot(path=o,timeout=A.timeout*1000); print('saved',o)
        await b.close()
asyncio.run(main())
