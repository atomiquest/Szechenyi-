"""The page on a phone, in the software renderer: emulated screen, touch, a count of everything it allocates and downloads.
  ./run.sh browser python3 build/phone/phonetest.py DIR [--vp 390x844] [--dpr 3] [--query '?test=1&rt=off'] [--limits ios|android] [--steps FILE.py] [--out /tmp/phone/x] [--no-count]
DIR: site or a frozen copy. --limits ios hides what an iPhone does not have (32-bit float targets ...). FILE.py: code that runs when the page is ready; it may use
  pg, cdp, W, H, out, await shot(name), await js(code), await tap(x, y), await touch([[(id, x, y), ...], ...], ms), await mem(title), await frames(n)
Without --steps: waits for everything that loads later, prints the count and takes one picture."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import argparse,asyncio,json,os,re,socket,sys,threading,http.server,time,gzip,textwrap
from playwright.async_api import async_playwright
a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('dir');a.add_argument('--vp',default='390x844');a.add_argument('--dpr',type=float,default=3);a.add_argument('--query',default='?test=1&rt=off');a.add_argument('--limits',default='');a.add_argument('--steps');a.add_argument('--out',default='/tmp/phone/a')
a.add_argument('--no-count',action='store_true');a.add_argument('--desktop',action='store_true');a.add_argument('--timeout',type=int,default=280);a.add_argument('--page',default='index.html');a.add_argument('--list',type=int,default=40);a.add_argument('--init',default='');a.add_argument('--quiet',action='store_true');a.add_argument('--need',type=int,default=1200);a.add_argument('--small',type=int,default=0)
A=a.parse_args(); D=os.path.abspath(A.dir); W,H=map(int,A.vp.split('x')); HERE=os.path.dirname(os.path.abspath(__file__)); os.makedirs(os.path.dirname(A.out),exist_ok=True); net=[]; T0=time.time()
class Hd(http.server.SimpleHTTPRequestHandler):
    extensions_map={**http.server.SimpleHTTPRequestHandler.extensions_map,'.js':'text/javascript','.json':'application/json','.webp':'image/webp'}
    def __init__(s,*q,**k): super().__init__(*q,directory=D,**k)
    def end_headers(s): s.send_header('Cache-Control','no-store'); super().end_headers()
    def do_GET(s):
        p=os.path.join(D,s.path.split('?')[0].lstrip('/')); ok=os.path.isfile(p); net.append((time.time()-T0,s.path.split('?')[0],os.path.getsize(p) if ok else -1))
        try: super().do_GET()
        except (ConnectionResetError,BrokenPipeError): s.close_connection=True
    def log_message(s,*q): pass
s=socket.socket(); s.bind(('127.0.0.1',0)); port=s.getsockname()[1]; s.close()
srv=http.server.ThreadingHTTPServer(('127.0.0.1',port),Hd); srv.daemon_threads=True; threading.Thread(target=srv.serve_forever,daemon=True).start()
async def cdn(route):
    p=re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/',ROOT+r'/node_modules/\1/',route.request.url.split('?')[0])
    if os.path.isfile(p): net.append((time.time()-T0,'cdn:'+os.path.basename(p),os.path.getsize(p))); await route.fulfill(path=p,content_type='text/javascript' if p.endswith('.js') else None,headers={'Access-Control-Allow-Origin':'*'})
    else: await route.abort()
def lin(pid):                                       # peak and present size of a process, MB
    try: q=dict(l.split(':',1) for l in open(f'/proc/{pid}/status') if ':' in l); return round(int(q['VmHWM'].split()[0])/1024),round(int(q['VmRSS'].split()[0])/1024)
    except Exception: return (0,0)
def mine():
    kids={}; me=os.getpid()
    for p in filter(str.isdigit,os.listdir('/proc')):
        try: st=open(f'/proc/{p}/stat').read(); pp=int(st.rsplit(')',1)[1].split()[1]); cl=open(f'/proc/{p}/cmdline').read().replace('\0',' '); kids[int(p)]=(pp,cl)
        except Exception: pass
    def own(p):
        while p in kids:
            if p==me: return True
            p=kids[p][0]
        return False
    return {('gpu' if '--type=gpu' in c else 'page'):p for p,(pp,c) in kids.items() if ('--type=renderer' in c or '--type=gpu-process' in c) and own(p)}
LIMITS={'ios':"""(() => { const P = WebGL2RenderingContext.prototype, no = /EXT_color_buffer_float|EXT_float_blend|OES_texture_float_linear|WEBGL_debug_renderer_info|OES_draw_buffers_indexed/, ge = P.getExtension, gs = P.getSupportedExtensions, gp = P.getParameter;
  P.getExtension = function (n) { return no.test(n) ? null : ge.call(this, n); }; P.getSupportedExtensions = function () { return gs.call(this).filter(n => !no.test(n)); };
  P.getParameter = function (n) { const v = gp.call(this, n); return n === this.MAX_TEXTURE_SIZE || n === this.MAX_RENDERBUFFER_SIZE ? Math.min(v, 4096) : n === this.MAX_TEXTURE_IMAGE_UNITS || n === this.MAX_VERTEX_TEXTURE_IMAGE_UNITS ? 16 : n === this.RENDERER ? 'Apple GPU' : v; };
  Element.prototype.requestPointerLock = undefined; delete Element.prototype.requestPointerLock; delete Uint8Array.fromBase64; })();""",
 'android':"""(() => { const P = WebGL2RenderingContext.prototype, gp = P.getParameter; P.getParameter = function (n) { const v = gp.call(this, n); return n === this.MAX_TEXTURE_SIZE || n === this.MAX_RENDERBUFFER_SIZE ? Math.min(v, 4096) : n === this.MAX_TEXTURE_IMAGE_UNITS ? 16 : v; }; })();"""}
REST='(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()'      # what the live loop does between two pictures
def free():                                         # MB that jobs here can still take: the group of all shell jobs has a limit of its own (6 GB), which `free` does not show
    try:
        g=next(l.strip().split(':',2)[2] for l in open('/proc/self/cgroup') if ':memory:' in l); d='/sys/fs/cgroup/memory'+g; st=dict(l.split() for l in open(d+'/memory.stat'))
        return (int(open(d+'/memory.limit_in_bytes').read())-int(open(d+'/memory.usage_in_bytes').read())+int(st['total_inactive_file'])+int(st['total_active_file']))/2**20
    except Exception: return int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1])/1024
def room(mb):                                       # waits until there is some memory left: browsers are the first that get killed
    for i in range(45):
        if free()>mb: return
        time.sleep(2)
async def main():
    say=lambda *q: print('%5.0f'%(time.time()-T0),*q,flush=True)
    room(A.need); globals().__setitem__('T0',time.time())
    async with async_playwright() as p:
        b=await p.chromium.launch(args=["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader","--ignore-gpu-blocklist"])
        UA='Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1' if A.limits=='ios' else 'Mozilla/5.0 (Linux; Android 15; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Mobile Safari/537.36'
        cx=await b.new_context(viewport={'width':W,'height':H},device_scale_factor=A.dpr,**({} if A.desktop else dict(is_mobile=True,has_touch=True,user_agent=UA))); pg=await cx.new_page(); cdp=await cx.new_cdp_session(pg); pg.set_default_timeout(A.timeout*1000)
        gl=[0]
        def con(m):
            t=m.text
            if 'GPU stall' in t: return
            if 'WebGL' in t or 'GL_' in t: gl[0]+=1
            if not A.quiet or m.type in('error','warning'): (gl[0]>12 and 'GL' in t) or say('[%s]'%m.type,t[:900])
        pg.on('console',con); pg.on('pageerror',lambda e:say('[pageerror]',str(e)[:1200])); pg.on('crash',lambda *_:(say('CRASH'),os._exit(3)))
        await pg.route('https://cdn.jsdelivr.net/**',cdn); await pg.route('https://fonts.g*/**',lambda r:r.abort())
        if A.limits: await pg.add_init_script(LIMITS[A.limits])
        if not A.no_count: await pg.add_init_script(path=HERE+'/count.js')
        await pg.add_init_script("(()=>{let s=20251223;Math.random=()=>(s=(s*16807)%2147483647)/2147483647;})()")          # the same picture every time
        if A.init: await pg.add_init_script(A.init)
        if A.small: await pg.add_init_script("(()=>{const f=createImageBitmap;window.createImageBitmap=async(b,...o)=>{const i=await f(b,...o),k=%d/Math.max(i.width,i.height);if(k>=1||!(b instanceof Blob))return i;const j=await f(b,{...(o[0]||{}),resizeWidth:Math.round(i.width*k),resizeHeight:Math.round(i.height*k)});i.close();return j}})()"%A.small)          # small pictures: a quick run that needs little memory
        out=A.out; heap=[0,0,0]; stop=[False]
        async def js(code,*q): return await pg.evaluate(code,*q)
        async def poll():
            while not stop[0]:
                try: h=await cdp.send('Runtime.getHeapUsage'); v=(h['usedSize'],h.get('backingStorageSize',0)); heap[0]=max(heap[0],v[0]+v[1]); heap[1]=max(heap[1],v[0]); heap[2]=max(heap[2],v[1])
                except Exception: return
                await asyncio.sleep(.12)
        async def shot(n): await pg.screenshot(path=f'{out}{n}.png',timeout=240000); say('saved',f'{out}{n}.png')
        async def tap(x,y): await pg.touchscreen.tap(x,y)
        async def touch(steps,ms=16):                # each step: list of (id, x, y) that touch the glass at that moment
            had={}
            for st in steps:
                now={i:(x,y) for i,x,y in st}; pts=[{'x':x,'y':y,'id':i,'radiusX':12,'radiusY':12,'force':1} for i,(x,y) in now.items()]
                if set(now)-set(had): await cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':pts})
                elif set(had)-set(now): await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':pts})
                else: await cdp.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':pts})
                had=now; await asyncio.sleep(ms/1000)
            if had: await cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
        async def frames(n,dt=1/30): return await js("([n,dt])=>{for(let i=0;i<n;i++)APP.frame(dt);return APP.renderer.info.render.triangles}",[n,dt])
        async def mem(title,n=0):
            pr=mine(); h=await cdp.send('Runtime.getHeapUsage'); M=lambda v:round(v/1e6,1)
            say('==',title,'| JS heap MB',M(h['usedSize']),'arrays',M(h.get('backingStorageSize',0)),'(peaks',M(heap[1]),M(heap[2]),') | processes MB (peak, now)',{k:lin(v) for k,v in pr.items()})
            if A.no_count: return
            r=await js("n=>GLMEM.report(n)",n or A.list); say('   graphics MB',M(r['now']),'peak',M(r['peak']),{k:M(v) for k,v in r['by'].items()},'| decoded pictures made',r['bitmaps']['made'],M(r['bitmaps']['bytes']),'MB, never closed',M(r['bitmaps']['open']),'at worst',M(r['bitmaps']['peak']),'| canvases',M(r['canvases']),'| programs',r['programs'])
            if n>=0:
                for q in r['list']: print('      %7.2f  %-38s %s'%(q[0]/1e6,q[1],(q[2] or '')[:150]))
            return r
        def loaded(t0=0,t1=1e9):
            q=[n for n in net if t0<=n[0]<t1 and n[2]>0]; z=0
            for t,u,k in q:
                f=D+u if u.startswith('/') else None
                if f and u.endswith(('.json','.js','.css','.html')): z+=len(gzip.compress(open(f,'rb').read(),5))
                elif u.startswith('cdn:'): z+=k*.25
                else: z+=k
            return len(q),round(sum(n[2] for n in q)/1e6,2),round(z/1e6,2)
        polling=asyncio.create_task(poll())
        await pg.goto(f'http://127.0.0.1:{port}/{A.page}{A.query}')
        env=dict(pg=pg,cdp=cdp,W=W,H=H,out=out,js=js,shot=shot,tap=tap,touch=touch,frames=frames,mem=mem,say=say,asyncio=asyncio,net=net,loaded=loaded,T0=T0,json=json,rest=lambda: js(REST))
        if A.steps:
            code='async def _go():\n'+textwrap.indent(open(A.steps).read(),' '); exec(code,env); await env['_go']()
        else:
            await pg.wait_for_function('window.READY===true'); t1=time.time()-T0; say('ready; loaded so far: files, MB, MB when compressed',loaded(0,t1)); await mem('ready')
            await js(REST); say('all there; later',loaded(t1)); await frames(3); await mem('everything'); await shot('')
        stop[0]=True; say('GL messages',gl[0]); missing=[n[1] for n in net if n[2]<0]; missing and say('not found',missing)
        await b.close()
asyncio.run(main())
