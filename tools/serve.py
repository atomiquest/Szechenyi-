"""Static web server for local runs.
usage: python3 tools/serve.py [port]      then open http://127.0.0.1:8000/ (8000 unless another port is given)
Serves site/ (another folder: SITE=/path) and node_modules/ under /npm/. Unlike `python3 -m http.server` it always sends
scripts with the right type, also on Windows systems whose registry says something else."""
import http.server
import os
import sys
from urllib.parse import unquote, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.abspath(os.environ.get('SITE', os.path.join(ROOT, 'site')))
TYPES = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.html': 'text/html', '.json': 'application/json',
         '.jpg': 'image/jpeg', '.png': 'image/png', '.webp': 'image/webp', '.glb': 'model/gltf-binary'}


class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, **TYPES}
    prefix = '/'                                    # verify.py serves the page below a sub-path, as GitHub Pages does

    def translate_path(self, path):
        path = unquote(urlsplit(path).path)
        base, rest = (os.path.join(ROOT, 'node_modules'), path[5:]) if path.startswith('/npm/') else (SITE, path[len(self.prefix):])
        if not path.startswith(('/npm/', self.prefix)):
            return os.path.join(SITE, 'no such file')
        parts = [p for p in rest.split('/') if p not in ('', '.', '..') and not os.path.dirname(p) and not os.path.splitdrive(p)[0]]
        full = os.path.join(base, *parts)
        return full + '/' if path.endswith('/') else full

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def log_message(self, *a):
        pass


class S(http.server.ThreadingHTTPServer):
    request_queue_size = 256                         # the default of 5 makes Windows refuse connections when the page asks for many files at once
    allow_reuse_address = True
    daemon_threads = True


if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f'http://127.0.0.1:{port}/   (Ctrl+C stops)', flush=True)
    try:
        S(('127.0.0.1', port), H).serve_forever()
    except KeyboardInterrupt:
        pass
