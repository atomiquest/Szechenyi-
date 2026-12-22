"""The rules of sync.sh: what is copied from the working tree, and how paths in the build scripts are made relative."""
import argparse
import ast
import os
import re
import shutil
import subprocess

# ---------------------------------------------------------------- what is copied
FOLDERS = ('arch', 'bake', 'people', 'props', 'rt', 'tex')              # of build/
SOURCE = ('.py', '.c', '.cpp', '.mjs', '.js', '.sh')
INPUTS = ('layout.json', 'lanterns.json', 'colliders_final.json', 'people/CREDITS.txt')
TOOLS = ('shot.py', 'live.py', 'flow.py', 'flow_fps.py', 'walkmap.py')   # from the top of the working tree into tools/
BY_HAND = {'README.md', 'requirements.txt', 'fetch_sources.sh'}         # files of build/ that exist only in this repository
SKIP = {                                                                # experiments and superseded versions
    'export_raw.py', 'arch/prof.py', 'bake/bake.py', 'bake/post.py', 'bake/calib.py',
    'props/t1.py', 'props/t2.py', 'props/heads0.py', 'props/scan_close.py', 'props/scan_look.py', 'props/thermal.py', 'props/cullcheck.py',
    'rt/bench.mjs', 'rt/bench.html.js', 'tex/crop.py', 'tex/crop2.py', 'tex/sheet.py', 'tex/skytest.py',
}
FRAGMENTS = {'arch/arch2.py', 'arch/arch3.py'}                          # run inside arch.py, which knows ROOT


# ---------------------------------------------------------------- the page
def modules(site):
    """every script that main.js imports, directly or through others"""
    seen, todo = [], ['js/main.js']
    while todo:
        f = os.path.normpath(todo.pop())
        if f in seen:
            continue
        seen.append(f)
        for m in re.finditer(r"""(?:\bfrom\s*|\bimport\s*\(\s*|\bimport\s+)['"](\.[^'"]+)['"]""", read(f'{site}/{f}')):
            todo.append(os.path.join(os.path.dirname(f), m.group(1)))
    return sorted(seen)


def copy_site(site, repo):
    js = modules(site)
    code = '\n'.join(read(f'{site}/{f}') for f in js if not f.endswith('manifest.js'))
    code = re.sub(r'/\*.*?\*/|(?<![:\'"`])//.*', '', code)             # names in comments do not count
    start = set(re.findall(r'"([^"]+)":', read(f'{site}/js/manifest.js')))                  # loaded at the start: written by build/manifest.py

    def named(f):                                                       # the others load on demand and are called by their full name
        return f in start or os.path.basename(f) in code

    files, left = ['index.html', 'ui.css', *js], []
    for folder in ('tex', 'assets', 'assets/statues'):
        for f in sorted(os.listdir(f'{site}/{folder}')):
            if os.path.isdir(f'{site}/{folder}/{f}') or f[0] in '._':
                continue
            raw = f.endswith('.bin') or (f.endswith('.glb') and os.path.exists(f'{site}/{folder}/{f}.json'))
            (left if raw or not named(f'{folder}/{f}') else files).append(f'{folder}/{f}')
    left += [f'js/{f}' for f in sorted(os.listdir(f'{site}/js')) if f.endswith('.js') and f'js/{f}' not in js]
    new = f'{repo}/site.new'
    shutil.rmtree(new, ignore_errors=True)
    for f in files:
        os.makedirs(os.path.dirname(f'{new}/{f}') or new, exist_ok=True)
        shutil.copyfile(f'{site}/{f}', f'{new}/{f}')
    open(f'{new}/.nojekyll', 'w').close()                               # GitHub Pages serves the files as they are
    shutil.rmtree(f'{repo}/site', ignore_errors=True)
    os.rename(new, f'{repo}/site')
    print(f'site: {len(files)} files, {sum(os.path.getsize(f"{repo}/site/{f}") for f in files) / 1e6:.1f} MB')
    print('  not loaded by the page, left out:', ' '.join(left) or '-')


# ---------------------------------------------------------------- the scripts
def copy_build(work, build, repo):
    todo = {f: f for f in INPUTS if os.path.exists(f'{build}/{f}')}
    for folder in ('', *FOLDERS):
        for f in sorted(os.listdir(f'{build}/{folder}')):
            p = f'{folder}/{f}'.lstrip('/')
            if f.endswith(SOURCE if folder else ('.py', '.sh')) and f[0] not in '._' and p not in SKIP:
                todo[p] = p
    out = {f'build/{p}': (f'{build}/{p}', p) for p in todo}
    out['build/gen_layout.py'] = (f'{work}/gen_layout.py', 'gen_layout.py')
    out.update({f'tools/{f}': (f'{work}/{f}', f) for f in TOOLS})
    glb = '/tmp/surf/glb.py'                                            # helper of tex/m_wx.py that may still live outside
    if 'tex/glb.py' not in todo and os.path.exists(glb) and 'tex/m_wx.py' in todo:
        out['build/tex/glb.py'] = (glb, 'tex/glb.py')
    names = photo_names({p: read(src) for src, p in out.values()})
    for d, _, fs in os.walk(f'{repo}/build'):                           # what no longer exists there goes here, too
        for f in fs:
            p = os.path.relpath(f'{d}/{f}', repo)
            if p not in out and f not in BY_HAND and '__pycache__' not in p:
                os.remove(f'{repo}/{p}')
    bad = 0
    for dst, (src, p) in sorted(out.items()):
        text = relative(p, read(src), work, dst.count('/'), names)
        os.makedirs(os.path.dirname(f'{repo}/{dst}'), exist_ok=True)
        with open(f'{repo}/{dst}', 'w') as f:
            f.write(text)
        if dst.endswith('.sh'):
            os.chmod(f'{repo}/{dst}', 0o755)
        e = [f'line {i}: {line.strip()[:140]}' for i, line in enumerate(text.split('\n'), 1) if work in line] + broken(f'{repo}/{dst}', text)
        for x in e:
            print('  CHECK', dst, x)
        bad += len(e)
    print(f'build: {len(out)} files' + (f', {bad} places to look at' if bad else ''))


def photo_names(texts):
    """Some textures take their grain from private photographs. Their file names become stone_1, sky_1 ..."""
    names = {}
    for p, s in sorted(texts.items()):
        if p.startswith('tex/') and 'photo' in s:
            for k in re.findall(r"'([0-9a-f]{8})'", s):
                kind = 'sky' if 'sky' in p else 'stone'
                names.setdefault(k, f'{kind}_{1 + sum(v.startswith(kind) for v in names.values())}')
    return names


PHOTO_FILE = '''PHOTOS = os.environ.get('PHOTOS', ROOT + '/photos')      # private, not in the repository: see build/README.md
def photo_file(name):
    f = glob.glob(f'{PHOTOS}/{name}.*')
    if not f: raise SystemExit(f'{name}: this step needs a photograph that is not in the repository, see build/README.md')
    return f[0]'''
GRAIN = '''# --- grain of weathered limestone: noise with the spectrum, the spread and the colour that were measured on a wall by daylight
def stone_grain(N,seed,fine=False):
    """log-RGB residual (N,N,3), tileable; exp() of it multiplies an albedo. fine: without the slow changes in brightness"""
    k=[1,5,7,10,13,19,27,38,54,76,108,152,215,304,431,609,861,1500]                                   # cycles per tile, and their power in dB
    p=[-14,-8.8,-8.3,-6.4,-3.5,-2.4,-1.6,-1,-.3,0,0,-.2,-1.3,-5.1,-15,-26,-40,-60] if fine else [-6,-.7,-1.9,-1.6,0,-3.3,-5.6,-7.5,-7.2,-7.5,-7.7,-7.8,-9.6,-14.8,-26.3,-37.3,-50.4,-70]
    r=np.random.default_rng(seed); ky=np.fft.fftfreq(N,1/N)[:,None]; kx=np.fft.rfftfreq(N,1/N)[None]; K=np.maximum(np.hypot(kx*1.07,ky*.93),1)
    A=10**(np.interp(np.log(K),np.log(k),p)/20); A[0,0]=0
    def noise(): o=sf.irfft2((r.standard_normal(A.shape)+1j*r.standard_normal(A.shape))*A,s=(N,N),workers=2); return (o/o.std()).astype(np.float32)
    o=np.sinh(.42*noise()); o/=o.std(); return np.stack([(o+.075*noise())*s for s in (.175,.194,.222)],-1)'''


def computed_grain(p, s):
    """The working tree takes the grain of some stones from private photographs. Here it is computed."""
    if p == 'tex/common.py' and 'def photo_detail' in s:
        a = s.index('# --- detail taken from')
        b = re.search(r'\n    return o/np\.sqrt\(q\)\[\.\.\.,None\]', s).end()
        s = s[:a] + GRAIN + s[b:]
    s = re.sub(r'photo_detail\((\w+),\[.*?\],[\d.]+,\d+,(\d+)(,flat=\d+)?\)', lambda m: f"stone_grain({m[1]},{m[2]}{',True' if m[3] else ''})", s)
    return s.replace('photo_detail', 'stone_grain').replace("print('photo grain std',", "print('grain std',")


def relative(p, s, work, depth, names):
    """depth: how many folders the file lies below the top of the repository"""
    up = '/'.join(['..'] * depth)
    if p.endswith('.sh'):
        s = s.replace(f'cd {work}', f'cd "$(dirname "$0")/{up}"')
        return s.replace(f'{work}/', '')                                # everything after the cd is relative
    if p.endswith(('.js', '.mjs')):
        return s.replace(f'{work}/node_modules/meshoptimizer/index.js', 'meshoptimizer').replace(f'{work}/node_modules/three/build/three.module.js', 'three')
    if not p.endswith('.py'):
        return s
    s = re.sub(r"the visitor's (?:own )?photographs", 'private photographs', s)             # notes on where shapes and colours come from
    s = re.sub(r"the visitor's (daylight |evening )?photos\b", r'\1reference photos', s)
    s = s.replace("the visitor's photo ", 'a reference photo ')
    if p == 'walkmap.py':                                               # a script inside an f-string
        s = s.replace(f"'{work}/{{SITE}}", "'{ROOT}/{SITE}").replace("run('mkdir", "run(f'mkdir").replace(f'{work}/node_modules/three', '{ROOT}/node_modules/three')
    s = re.sub(r"(?:; ?)?sys\.path\.insert\(0, ?'/tmp/surf'\)", '', s)
    s = s.replace("LIB = '/usr/local/lib/python3.13/site-packages/embreex.libs'", "LIB = os.path.join(os.path.dirname(os.path.dirname(importlib.util.find_spec('embreex').origin)), 'embreex.libs')      # Embree comes with this wheel")
    if 'importlib.util' in s:
        s = s.replace('import ctypes, json', 'import ctypes, importlib.util, json', 1)
    s = computed_grain(p, s)
    pro = []
    s, n = re.subn(r"glob\.glob\(f?'/mnt/" + r"user-data/uploads/\{(\w+)\}\*'\)\[0\]", r'photo_file(\1)', s)
    for k, v in names.items():
        s = s.replace(f"'{k}'", f"'{v}'")
    if n:
        pro.append(PHOTO_FILE)
    q = re.escape(work)
    s, a = re.subn(rf"""([rfRF]{{0,2}})(['"]){q}\2""", 'ROOT', s)
    s, b = re.subn(rf"""([rfRF]{{0,2}})(['"]){q}/""", r'ROOT+\1\2/', s)
    s = re.sub(r"sys\.path\.insert\(0, ?ROOT\)", "sys.path.insert(0,ROOT+'/tools')", s)
    if (n or re.search(r'\bROOT\b', s)) and p not in FRAGMENTS:
        pro.insert(0, f"import os{', glob' if n else ''}; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '{up}'))")
        s = after_docstring(s, '\n'.join(pro))
    return s


def after_docstring(s, new):
    lines, t = s.split('\n'), ast.parse(s)
    at = t.body[0].end_lineno if t.body and ast.get_docstring(t) is not None else 0
    while not at and lines and lines[0].startswith('#!') and at < 1:
        at = 1
    return '\n'.join(lines[:at] + [new] + lines[at:])


def broken(path, text):
    """syntax errors"""
    if path.endswith('.py'):
        try:
            compile(text, path, 'exec')
        except SyntaxError as e:
            return [f'line {e.lineno}: {e.msg}']
    for end, cmd in (('.sh', ['bash', '-n']), ('.mjs', ['node', '--check'])):
        if path.endswith(end):
            r = subprocess.run([*cmd, path], capture_output=True, text=True)
            return [r.stderr.strip()[:300]] if r.returncode else []
    return []


def read(path):
    with open(path, encoding='utf8') as f:
        return f.read()


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('what', choices=('all', 'site', 'build'))
    for k in ('work', 'site', 'build', 'repo'):
        a.add_argument('--' + k, required=True)
    a = a.parse_args()
    if a.what != 'build':
        copy_site(a.site, a.repo)
    if a.what != 'site':
        copy_build(a.work, a.build, a.repo)
