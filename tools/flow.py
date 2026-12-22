import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import asyncio,threading,socket,sys,re,os,time
sys.path.insert(0,ROOT+'/tools'); import serve
from playwright.async_api import async_playwright
s=socket.socket();s.bind(('127.0.0.1',0));port=s.getsockname()[1];s.close()
srv=serve.S(('127.0.0.1',port),serve.H);threading.Thread(target=srv.serve_forever,daemon=True).start()
async def cdn(route):
    p=re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/',ROOT+r'/node_modules/\1/',route.request.url.split('?')[0])
    await (route.fulfill(path=p,content_type='text/javascript',headers={'Access-Control-Allow-Origin':'*'}) if os.path.isfile(p) else route.abort())
async def run(p,name,w,h,mobile):
    b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
    c=await b.new_context(viewport={'width':w,'height':h},has_touch=mobile,is_mobile=mobile,device_scale_factor=1); pg=await c.new_page(); pg.set_default_timeout(240000)
    pg.on('console',lambda m:None if 'GPU stall' in m.text else print(name,'[%s]'%m.type,m.text[:300])); pg.on('pageerror',lambda e:print(name,'[pageerror]',str(e)[:600]))
    await pg.route('https://cdn.jsdelivr.net/**',cdn); await pg.goto(f'http://127.0.0.1:{port}/index.html?q=low')
    await pg.wait_for_selector('.enter:not([hidden])',state='visible'); await pg.screenshot(path=f'/tmp/f_{name}_title.png')
    await pg.click('.enter'); await asyncio.sleep(14); await pg.screenshot(path=f'/tmp/f_{name}_run.png')
    if not mobile:
        await pg.keyboard.press('4'); await asyncio.sleep(6); await pg.keyboard.down('f'); await asyncio.sleep(9); await pg.screenshot(path=f'/tmp/f_{name}_wave.png'); await pg.keyboard.up('f')
        p0=await pg.evaluate('JSON.stringify(APP.camera.position)'); await pg.keyboard.down('s'); await asyncio.sleep(8); await pg.keyboard.up('s'); print('moved',p0,await pg.evaluate('JSON.stringify(APP.camera.position)'))
    else:
        await pg.evaluate("APP.ui.togglePanel(true)"); await asyncio.sleep(3); await pg.screenshot(path=f'/tmp/f_{name}_panel.png')
    print(name,await pg.evaluate("JSON.stringify([APP.state.quality,APP.renderer.info.render,APP.renderer.info.memory])")); await b.close()
async def main():
    async with async_playwright() as p:
        await run(p,'desk',1100,640,False); await run(p,'phone',390,780,True)
asyncio.run(main())
