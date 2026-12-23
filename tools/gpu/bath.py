"""Shared by the scripts in this folder: which browser draws the page, where the files go.

On Windows the page is drawn by the installed Chrome (or Edge) on the fast graphics card of the computer; elsewhere, or with BATH_GPU=soft,
by the software renderer that comes with playwright.

  BATH_GPU      gpu | soft                  default: gpu on Windows, soft elsewhere
  BATH_WINDOW   headless | hidden | shown   gpu only. headless: no window; hidden: a window off the screen; shown: a window you can watch
  BATH_CHANNEL  chrome | msedge             default: chrome, then msedge
  BATH_OUT      folder for films and other files that have no place of their own (default: the temporary folder)
"""
import os, re, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
GPU = os.environ.get('BATH_GPU', 'gpu' if os.name == 'nt' else 'soft'); WINDOW = os.environ.get('BATH_WINDOW', 'headless')
OUT = os.environ.get('BATH_OUT') or os.path.join(tempfile.gettempdir(), 'bath'); FILM = os.path.join(OUT, 'film')
MODULES = os.environ.get('BATH_MODULES') or os.path.join(ROOT, 'node_modules')      # three.js beside the page, if it is there; otherwise it comes from the network
SOFT = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
FAST = ["--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist", "--force_high_performance_gpu", "--disable-background-timer-throttling", "--disable-renderer-backgrounding", "--disable-backgrounding-occluded-windows"]

async def launch(p):
    """the browser for a test: p is the playwright object"""
    if GPU == 'soft': return await p.chromium.launch(args=SOFT)
    args = FAST + (['--window-position=-32000,-32000'] if WINDOW == 'hidden' else []); err = None
    for ch in ([os.environ['BATH_CHANNEL']] if os.environ.get('BATH_CHANNEL') else ['chrome', 'msedge']):
        try: return await p.chromium.launch(channel=ch, headless=WINDOW == 'headless', args=args)
        except Exception as e: err = e
    raise err

async def cdn(route):
    """three.js from a folder beside the page when there is one (machines without network), else from where the page asks for it"""
    f = re.sub(r'^https://cdn\.jsdelivr\.net/npm/((?:@[^/]+/)?[^/@]+)@[^/]+/', lambda m: os.path.join(MODULES, m.group(1)) + '/', route.request.url.split('?')[0])
    if os.path.isfile(f): await route.fulfill(path=f, content_type='text/javascript' if f.endswith('.js') else None, headers={'Access-Control-Allow-Origin': '*'})
    else: await route.continue_()

def text_or_file(a):
    """an argument that is JSON text or the name of a file with it (long JSON on a Windows command line is no pleasure)"""
    import json
    return json.load(open(a, encoding='utf8')) if os.path.isfile(a) else json.loads(a)
