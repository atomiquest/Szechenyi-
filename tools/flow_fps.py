"""Checks the mouse look the way a visitor uses it: with pointer lock, and inside a sandboxed frame that forbids it."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import asyncio,threading,socket,sys,re,os
sys.path.insert(0,ROOT+'/tools'); import serve
from playwright.async_api import async_playwright
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
srv=serve.S(('127.0.0.1',port),serve.H);threading.Thread(target=srv.serve_forever,daemon=True).start()
W,H=900,560
async def cdn(route):
    p=re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/',ROOT+r'/node_modules/\1/',route.request.url.split('?')[0])
    await (route.fulfill(path=p,content_type='text/javascript',headers={'Access-Control-Allow-Origin':'*'}) if os.path.isfile(p) else route.abort())
async def page(b,url,html=None):
    pg=await b.new_page(viewport={'width':W,'height':H}); pg.set_default_timeout(240000)
    pg.on('console',lambda m:None if 'GPU stall' in m.text or 'parallel_shader' in m.text else print('  [%s]'%m.type,m.text[:300])); pg.on('pageerror',lambda e:print('  [pageerror]',str(e)[:600]))
    await pg.route('https://cdn.jsdelivr.net/**',cdn)
    if html: await pg.route('**/frame.html',lambda r:r.fulfill(body=html,content_type='text/html'))
    await pg.goto(url); return pg
S="(()=>{const w=APP.walker;return JSON.stringify({locked:w.locked,free:w.free,refused:w.lockRefused,yaw:+w.yaw.toFixed(3),pitch:+w.pitch.toFixed(3),zoom:+w.zoom.toFixed(2),fov:+APP.camera.fov.toFixed(1),pill:!document.querySelector('.relook').hidden,panel:!document.querySelector('#bath-panel').hidden,cursor:document.getElementById('view').style.cursor,x:+w.position.x.toFixed(2),z:+w.position.z.toFixed(2)})})()"
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(headless=os.environ.get('HEADED')!='1',args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        base=f'http://127.0.0.1:{port}/'
        print('A. plain page'); pg=await page(b,base+'index.html?q=low'); await pg.wait_for_selector('.enter:not([hidden])',state='visible'); await pg.click('.enter'); await asyncio.sleep(5)
        print('  after Enter  ',await pg.evaluate(S)); await pg.screenshot(path='/tmp/fps_a.png')
        await pg.mouse.move(450,280); await asyncio.sleep(1); print('  before move  ',await pg.evaluate(S))
        await pg.mouse.move(650,280,steps=8); await asyncio.sleep(1.5); print('  200 px right ',await pg.evaluate(S))
        await pg.mouse.move(650,380,steps=6); await asyncio.sleep(1.5); print('  100 px down  ',await pg.evaluate(S))
        await pg.keyboard.down('w'); await asyncio.sleep(4); await pg.keyboard.up('w'); print('  walked W 4 s ',await pg.evaluate(S))
        await pg.mouse.down(button='right'); await asyncio.sleep(2.5); print('  right button ',await pg.evaluate(S)); await pg.mouse.up(button='right'); await asyncio.sleep(2); print('  released     ',await pg.evaluate(S))
        await pg.keyboard.press('l'); await asyncio.sleep(1.5); print('  L (panel)    ',await pg.evaluate(S)); await pg.screenshot(path='/tmp/fps_panel.png')
        await pg.keyboard.press('l'); await asyncio.sleep(1.5); print('  L again      ',await pg.evaluate(S))
        await pg.evaluate('document.exitPointerLock()'); await asyncio.sleep(1.5); print('  mouse freed  ',await pg.evaluate(S)); await pg.screenshot(path='/tmp/fps_pill.png')
        await pg.mouse.click(300,200); await asyncio.sleep(1.5); print('  click picture',await pg.evaluate(S)); await pg.close()
        print('B. sandboxed frame without pointer lock'); pg=await page(b,base+'frame.html',f'<body style="margin:0"><iframe sandbox="allow-scripts allow-same-origin" src="{base}index.html?q=low" style="border:0;width:{W}px;height:{H}px"></iframe>')
        await asyncio.sleep(2); f=[x for x in pg.frames if 'index.html' in x.url][0]; await f.wait_for_selector('.enter:not([hidden])',state='visible'); await f.click('.enter'); await asyncio.sleep(5)
        print('  after Enter  ',await f.evaluate(S)); await pg.mouse.move(450,280); await asyncio.sleep(.8); print('  before move  ',await f.evaluate(S))
        await pg.mouse.move(600,280,steps=8); await asyncio.sleep(1.5); print('  150 px right ',await f.evaluate(S))
        await pg.mouse.move(890,280,steps=8); await asyncio.sleep(3); print('  at right edge',await f.evaluate(S)); await pg.mouse.move(450,280,steps=4); await asyncio.sleep(1); print('  back centre  ',await f.evaluate(S))
        await pg.keyboard.press('Escape'); await asyncio.sleep(1.2); print('  Esc          ',await f.evaluate(S)); await pg.mouse.click(400,250); await asyncio.sleep(1.2); print('  click picture',await f.evaluate(S))
        await b.close()
asyncio.run(main())
