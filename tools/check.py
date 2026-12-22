"""Looks through everything git would commit: private data, stray pictures, absolute paths in the page, file sizes.
usage: python3 tools/check.py      ends with an error when something has to be looked at"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEXT = ('.js', '.mjs', '.py', '.sh', '.c', '.cpp', '.html', '.css', '.json', '.md', '.yml', '.txt', '.gitignore', '.gitattributes')
IMAGES = ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif', '.exr', '.hdr', '.tif', '.heic')
PLACES = ('site/tex/', 'site/assets/statues/', 'docs/')                 # the only homes of pictures
BLENDED = ('clouds',)                                                   # synthesised from private photographs by build/tex/m_sky.py
PATTERNS = {
    'e-mail address': r'[\w.+-]{1,64}@[\w-]{1,60}(?:\.[\w-]{1,60}){0,3}\.(?:com|org|net|edu|io|ai|dev|app|hu|ru|de|eu|uk|fr|at|ch|pl|info|me)\b',
    'private address': r'claude\.ai|/mnt/[u]ser-data|/[s]essions/|/[r]oot/',
    'absolute path': r'/home/\w+',
    'secret': r'\b(?:gh[opsu]_\w{20,}|github_pat_\w+|sk-ant-\w+|AKIA\w{12,}|AIza[\w-]{20,}|xox[bap]-\w+)|-{5}BEGIN|\beyJ[\w-]{20,}\.',
    'id': r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b|\bIMG_\d{4}\b|[\'"](?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{8}[\'"]|\w\.(?:mov|heic)\b',
}
PAGE = r"""(?:\bfrom\s*|\bimport\s*\(\s*|\bfetch\(\s*|\bsrc=|\bhref=|\burl\(\s*|\btex\(\s*|\bglb\(\s*|\bvolume\(\s*)['"`]?/(?![/*])"""
ALLOWED = {('tools/sync.sh', 'absolute path'), ('package-lock.json', 'e-mail address')}     # the working tree; a note of npm


def main():
    files = sorted(set(git('ls-files', '-co', '--exclude-standard').split('\n')) - {''})
    files = [f for f in files if os.path.exists(f'{ROOT}/{f}')]
    owner = re.search(r'[:/]([^/:]+)/[^/]+?$', git('remote', 'get-url', 'origin').strip() or '')
    patterns = {k: re.compile(v) for k, v in PATTERNS.items()}
    if owner:
        patterns['account name'] = re.compile(re.escape(owner.group(1)) + r'(?!\.github\.io/)', re.I)          # the address of the published page may stay
    found = []
    for f in files:
        ext, size = os.path.splitext(f)[1] or os.path.basename(f), os.path.getsize(f'{ROOT}/{f}')
        if size > 50e6:
            found.append(f'{f}: {size / 1e6:.0f} MB')
        if ext.lower() in IMAGES:
            found += picture(f)
        elif ext in TEXT:
            found += text(f, patterns)
        elif f != 'site/.nojekyll':
            found.append(f'{f}: unexpected kind of file')
    total = sum(os.path.getsize(f'{ROOT}/{f}') for f in files)
    largest = max(files, key=lambda f: os.path.getsize(f'{ROOT}/{f}'), default=None)
    print(f'{len(files)} files, {total / 1e6:.1f} MB, largest {largest} ({os.path.getsize(f"{ROOT}/{largest}") / 1e6:.1f} MB)')
    mixed = sorted({os.path.basename(f) for f in files if os.path.basename(f).startswith(BLENDED) and f.startswith('site/tex/')})
    if mixed:
        print('note: synthesised from photographs that are not in the repository:', ' '.join(mixed))
    for x in found:
        print('CHECK', x)
    print('nothing private found' if not found else f'{len(found)} places to look at')
    return bool(found)


def text(f, patterns):
    out = []
    with open(f'{ROOT}/{f}', encoding='utf8') as h:
        s = re.sub(r'[A-Za-z0-9+/=]{400,}', '', h.read())               # packed binary data
    for i, line in enumerate(s.split('\n'), 1):
        for kind, r in patterns.items():
            m = r.search(line)
            licence = kind == 'e-mail address' and f.startswith('site/js/lib/')          # the notice of its author has to stay
            if m and (f, kind) not in ALLOWED and not licence:
                out.append(f'{f}:{i}: {kind}: {line[max(0, m.start() - 30):m.end() + 30].strip()}')
        if f.startswith('site/') and re.search(PAGE, line):
            out.append(f'{f}:{i}: path that starts at the root of the server: {line.strip()[:120]}')
    return out


def picture(f):
    if not f.startswith(PLACES):
        return [f'{f}: picture outside {", ".join(PLACES)}']
    try:
        from PIL import Image
    except ImportError:
        return []
    with Image.open(f'{ROOT}/{f}') as im:
        extra = [k for k in im.info if k in ('exif', 'xmp', 'photoshop', 'comment', 'XML:com.adobe.xmp', 'icc_profile')]
    return [f'{f}: metadata {" ".join(extra)}'] if extra else []


def git(*a):
    return subprocess.run(['git', '-C', ROOT, *a], capture_output=True, text=True).stdout


if __name__ == '__main__':
    sys.exit(main())
