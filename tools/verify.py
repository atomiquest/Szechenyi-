"""Loads the page once in headless Chromium, below a sub-path as on GitHub Pages, and checks what it asks for.
usage: python3 tools/verify.py [--query "?test=1&q=low"] [--js "code run after loading"] [--out picture.png] [--w 640 --h 360]
Reports missing files, console errors, requests outside the page's folder, and files of site/ that were never asked for
(ray tracing data and photo mode load on demand, so look before deleting one). Needs: pip install playwright, npm ci."""
import argparse
import asyncio
import os
import re
import socket
import sys
import threading

import serve
from playwright.async_api import async_playwright

a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
a.add_argument('--query', default='?test=1&q=low'); a.add_argument('--js'); a.add_argument('--out')
a.add_argument('--w', type=int, default=640); a.add_argument('--h', type=int, default=360); a.add_argument('--timeout', type=int, default=300)
A = a.parse_args()
PREFIX = '/Some-Repository/'
serve.H.prefix = PREFIX
s = socket.socket(); s.bind(('127.0.0.1', 0)); PORT = s.getsockname()[1]; s.close()
server = serve.S(('127.0.0.1', PORT), serve.H)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f'http://127.0.0.1:{PORT}'
QUIET = re.compile(r'GPU stall|GL_CLOSE_PATH|parallel_shader|swiftshader', re.I)
asked, missing, errors, outside, hosts = set(), [], [], [], set()


async def cdn(route):                                                   # three.js comes from node_modules, so no network is needed
    p = re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/', serve.ROOT.replace('\\', '/') + r'/node_modules/\1/', route.request.url.split('?')[0])
    if os.path.isfile(p):
        await route.fulfill(path=p, content_type='text/javascript', headers={'Access-Control-Allow-Origin': '*'})
    else:
        missing.append(route.request.url); await route.abort()


def request(r):
    if r.url.startswith(BASE + PREFIX):
        asked.add(r.url[len(BASE + PREFIX):].split('?')[0] or 'index.html')
    elif r.url.startswith(BASE):
        outside.append(r.url[len(BASE):])
    elif r.url.startswith('http'):
        hosts.add(r.url.split('/')[2])


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        pg = await b.new_page(viewport={'width': A.w, 'height': A.h})
        pg.on('request', request)
        pg.on('response', lambda r: missing.append(f'{r.status} {r.url[len(BASE):]}') if r.status >= 400 and r.url.startswith(BASE) else None)
        pg.on('console', lambda m: errors.append(f'[{m.type}] {m.text[:600]}') if m.type in ('error', 'warning') and not QUIET.search(m.text) else None)
        pg.on('pageerror', lambda e: errors.append(f'[page error] {str(e)[:600]}'))
        await pg.route('https://cdn.jsdelivr.net/**', cdn)
        await pg.route(re.compile(r'^https://fonts\.'), lambda r: r.abort())
        await pg.goto(f'{BASE}{PREFIX}index.html{A.query}')
        try:
            await pg.wait_for_function('window.READY===true', timeout=A.timeout * 1000)
        except Exception as e:
            errors.append('the page did not become ready: ' + str(e)[:200])
        if A.js:
            print('js:', await pg.evaluate(A.js))
        if A.out:
            await pg.screenshot(path=A.out, timeout=A.timeout * 1000)
        await b.close()

asyncio.run(main())
files = {os.path.relpath(os.path.join(d, f), serve.SITE).replace('\\', '/') for d, _, fs in os.walk(serve.SITE) for f in fs if f[0] != '.'}
errors = [e for e in errors if not re.search(r'fonts\.g|ERR_FAILED', e)]   # the two web fonts are blocked on purpose here
print(f'{len(asked)} files asked for, {len(files)} in site/; other hosts: {", ".join(sorted(hosts)) or "none"}')
for title, x in (('missing', missing), ('outside the folder of the page', outside), ('console', errors), ('never asked for', sorted(files - asked))):
    print(f'{title}: {len(x)}', *('\n  ' + str(i) for i in x))
sys.exit(bool(missing or outside or errors))
