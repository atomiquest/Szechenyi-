"""Which graphics card draws the page, and does the page start on it? python info.py DIR [query]   -> one line of JSON"""
import asyncio, sys, os, json, time
D = sys.argv[1]; Q = sys.argv[2] if len(sys.argv) > 2 else '?test&q=high&rt=full&tex=1024'
sys.argv = ['film2.py', D, 'none']; import film2; from film2 import bath
import gltime
from playwright.async_api import async_playwright
async def main():
    port = film2.serve(); t0 = time.time(); log = []; failed = []; out = {'mode': bath.GPU, 'window': bath.WINDOW}; step = lambda t: print('%5.1f %s' % (time.time() - t0, t), file=sys.stderr, flush=True)
    async with async_playwright() as p:
        step('launching the browser (' + bath.WINDOW + ')'); b = await bath.launch(p); out['browser'] = b.version; step('browser up')
        pg = await b.new_page(viewport={'width': 1280, 'height': 800}); pg.set_default_timeout(600000)
        pg.on('console', lambda m: m.type in ('warning', 'error') and 'GPU stall' not in m.text and log.append([m.type, m.text[:400]])); pg.on('pageerror', lambda e: log.append(['pageerror', str(e)[:600]]))
        bath.watch(pg, failed); await pg.route('https://cdn.jsdelivr.net/**', bath.cdn)
        if 'gltime' in Q: await pg.add_init_script(gltime.JS)
        step('page made'); await pg.goto(f'http://127.0.0.1:{port}/index.html{Q}'); step('page loaded'); await pg.wait_for_function('window.READY===true', timeout=240000); out['ready_s'] = round(time.time() - t0, 1); step('ready')
        await pg.evaluate("(async()=>{ while (!window.SHARP || APP.loader.sharp.length) { while (APP.loader.sharpen(APP.renderer)); await new Promise(r=>setTimeout(r,60)); } })()"); out['all_there_s'] = round(time.time() - t0, 1)      # the traced passes are compiled by now
        out.update(await pg.evaluate("""() => { const gl = APP.renderer.getContext(), e = gl.getExtension('WEBGL_debug_renderer_info');
          return { card: e ? gl.getParameter(e.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER), maxTexture: gl.getParameter(gl.MAX_TEXTURE_SIZE), programs: APP.renderer.info.programs.length, quality: APP.state.quality, rays: APP.state.rays, glError: gl.getError() }; }"""))
        t = time.time(); out['ms_per_picture'] = await pg.evaluate("(async () => { const A = APP; for (let i = 0; i < 20; i++) A.frame(1 / 60); const gl = A.renderer.getContext(); gl.finish(); const t = performance.now(); for (let i = 0; i < 60; i++) A.frame(1 / 60); gl.finish(); return +((performance.now() - t) / 60).toFixed(2); })()")
        out['programs_with_a_log'] = await pg.evaluate("""() => { const gl = APP.renderer.getContext(), d = gl.getExtension('WEBGL_debug_shaders'), o = [];
          for (const p of APP.renderer.info.programs) { const l = (gl.getProgramInfoLog(p.program) || '').trim(); let n = 0, head = '';
            try { const s = gl.getAttachedShaders(p.program) || []; for (const x of s) if (gl.getShaderParameter(x, gl.FRAGMENT_SHADER ? gl.SHADER_TYPE : gl.SHADER_TYPE) === gl.FRAGMENT_SHADER) { const t = gl.getShaderSource(x) || ''; n = t.length; head = (t.match(/uniform [^;]*;/g) || []).slice(-6).join(' ').slice(0, 300); } } catch (e) {}
            if (l) o.push({ name: p.name, id: p.id, used: p.usedTimes, log: l.slice(0, 300), pixelShaderChars: n, lastUniforms: head }); }
          return o; }""")
        if 'gltime' in Q: gltime.report(await pg.evaluate(gltime.READ))
        out['log'] = log[:20]; out['failed'] = failed[:20]; step('measured'); await b.close()
    print(json.dumps(out))
asyncio.run(main())
