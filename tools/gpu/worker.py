"""GPU worker: runs test jobs for the page on this computer's graphics card. Start it with start_gpu_worker.cmd in the top folder.

It does three things, again and again:
  1. unpacks new files that arrive as inbox/*.zip into this folder (each zip once, in the order of their names),
  2. runs the jobs in jobs/*.json, one after the other, each with the scripts of tools/gpu (nothing else can be started through a job),
  3. writes what a job produced to out/<job name>/, with log.txt and, when it has ended, done.json.

A job is a JSON object. "type" is one of:
  info     {"site": "site", "query": "?test&q=high&rt=full&tex=1024"}                       which card draws, does the page start, milliseconds per picture
  stills   {"site", "w", "h", "views": [[name, eye, look, clock or null, fov or null], ...], "query", "frames"}
  flicker  {"site", "w", "h", "jobs": [...], "query"}                                        see flicker.py
  show     {"site", "w", "h", "query"}                                                       key N from the start to the end, a picture every four seconds
  page     {"site", "query", "size": "1280x800"}                                             the real page: title, enter, walk
  film     {"site", "takes": "day,lamps,leda,you", "w", "h", "tex", "query", "speed"}        pictures of the film, then film.mp4 if ffmpeg is there
Every job may carry "timeout" (seconds, default 1800), "window" (headless | hidden | shown), "fresh": true (a new browser profile:
all shaders are compiled again) and "overlay": {"js/fog.js": "candidates/fog_x.js", ...} (the job runs on a copy of the page in which these
files are exchanged; the copy is removed afterwards).
"""
import glob, json, os, shutil, subprocess, sys, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); os.chdir(ROOT)
PY = sys.executable; say = lambda *a: print(time.strftime('%H:%M:%S'), *a, flush=True)
INBOX, JOBS, OUT = 'inbox', 'jobs', 'out'

def inside(p):
    """a path inside this folder, or an error"""
    f = os.path.abspath(os.path.join(ROOT, p))
    if os.path.commonpath([f, ROOT]) != ROOT: raise ValueError('outside the folder: ' + p)
    return f

def unpack():
    """new zips of the inbox, oldest name first; True if this file itself was replaced"""
    done_file = os.path.join(INBOX, 'applied.json'); done = json.load(open(done_file)) if os.path.exists(done_file) else []; me = os.path.getmtime(__file__); n = 0
    for z in sorted(glob.glob(os.path.join(INBOX, '*.zip'))):
        name = os.path.basename(z)
        if name in done: continue
        try:
            with zipfile.ZipFile(z) as f:
                for m in f.infolist():
                    if m.is_dir(): continue
                    t = inside(m.filename); os.makedirs(os.path.dirname(t), exist_ok=True)
                    with f.open(m) as a, open(t, 'wb') as b: b.write(a.read())
                    n += 1
        except Exception as e: say('could not unpack', name, ':', e); continue          # perhaps still being written: next round
        done.append(name); json.dump(done, open(done_file, 'w')); say('unpacked', name)
    return n and os.path.getmtime(__file__) != me

def command(job, out):
    k = job['type']; site = inside(job.get('site', 'site')); q = job.get('query')
    if job.get('overlay'):                          # a copy of the page with some files exchanged, for trying a candidate beside the page as it is
        v = os.path.join(out, '_site'); shutil.rmtree(v, ignore_errors=True); shutil.copytree(site, v)
        for rel, src in job['overlay'].items():
            t = os.path.abspath(os.path.join(v, rel))
            if os.path.commonpath([t, v]) != v: raise ValueError('outside the page: ' + rel)
            shutil.copyfile(inside(src), t)
        site = v
    w, h = str(job.get('w', 1280)), str(job.get('h', 800)); env = {}
    s = lambda name: [PY, os.path.join(HERE, name)]
    def file(name, data):
        f = os.path.join(out, name); json.dump(data, open(f, 'w')); return f
    if k == 'info': return s('info.py') + [site] + ([q] if q else []), env
    if k == 'stills':
        if job.get('frames'): env['STILL_FRAMES'] = str(int(job['frames']))
        return s('stills.py') + [site, out, w, h, file('views.json', job['views']), q or '?test&q=high&rt=full&tex=1024'], env
    if k == 'flicker': return s('flicker.py') + [site, out, file('jobs.json', job['jobs']), q or '?test&q=high&rt=full&tex=1024', w, h], env
    if k == 'show': return s('show.py') + [site, out, q or '?test&q=high&rt=full&tex=1024', w, h], env
    if k == 'page':
        env['PAGE_SIZE'] = str(job.get('size', '1280x800')); return s('pagetest.py') + [site, q or '?q=high&tex=1024', os.path.join(out, 'page.png')], env
    if k == 'film':
        env['BATH_OUT'] = out; env['SPEED'] = str(job.get('speed', 1))
        if q: env['BATH_FILM_QUERY'] = q
        return s('film2.py') + [site, str(job.get('takes', 'preview')), w, h, str(job.get('tex', 2048))], env
    raise ValueError('unknown type of job: ' + str(k))

def encode(out):
    """film.mp4 from the pictures of the takes, if the ffmpeg of imageio-ffmpeg is there"""
    try: import imageio_ffmpeg; ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e: return 'no ffmpeg: ' + str(e)
    made = []
    for d in sorted(glob.glob(os.path.join(out, 'film', '*', ''))):
        if len(glob.glob(os.path.join(d, '*.jpg'))) < 24: continue
        t = os.path.join(out, os.path.basename(os.path.dirname(d)) + '.mp4')
        r = subprocess.run([ff, '-y', '-loglevel', 'error', '-framerate', '24', '-i', os.path.join(d, '%04d.jpg'), '-c:v', 'libx264', '-crf', '15', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', t], capture_output=True, text=True)
        made.append(os.path.basename(t) if r.returncode == 0 else 'ffmpeg: ' + r.stderr[-300:])
    return made

def run(path):
    name = os.path.splitext(os.path.basename(path))[0]; out = inside(os.path.join(OUT, name)); os.makedirs(out, exist_ok=True); t0 = time.time(); res = {'name': name}
    try:
        job = json.load(open(path, encoding='utf8')); res['type'] = job.get('type'); cmd, env = command(job, out)
        e = {**os.environ, **env, 'PYTHONIOENCODING': 'utf8', 'PYTHONUNBUFFERED': '1'}
        if job.get('window') in ('headless', 'hidden', 'shown'): e['BATH_WINDOW'] = job['window']
        if job.get('fresh'): e['BATH_PROFILE'] = 'none'             # a new browser profile: every shader is compiled again (to see what the compiler says, and how long it takes)
        say('job', name, '(' + str(job.get('type')) + ')')
        with open(os.path.join(out, 'log.txt'), 'w', encoding='utf8') as log:
            try: res['exit'] = subprocess.run(cmd, cwd=ROOT, env=e, stdout=log, stderr=subprocess.STDOUT, timeout=float(job.get('timeout', 1800))).returncode
            except subprocess.TimeoutExpired: res['exit'] = 'timeout'
        if job.get('type') == 'film' and res['exit'] == 0: res['video'] = encode(out)
        shutil.rmtree(os.path.join(out, '_site'), ignore_errors=True)
    except Exception as e: res['error'] = str(e)[:500]
    res['seconds'] = round(time.time() - t0, 1); res['files'] = sorted(os.path.relpath(os.path.join(d, f), out).replace(os.sep, '/') for d, _, fs in os.walk(out) for f in fs)[:400]
    res['tail'] = open(os.path.join(out, 'log.txt'), encoding='utf8', errors='replace').read()[-1500:] if os.path.exists(os.path.join(out, 'log.txt')) else ''
    json.dump(res, open(os.path.join(out, 'done.json'), 'w'), indent=1); say('   ', 'exit', res.get('exit', res.get('error')), 'after', res['seconds'], 's')

def card():
    """once at the start: which way of opening the browser gets the fast card"""
    os.makedirs(inside(os.path.join(OUT, '_worker')), exist_ok=True); best = None; tried = []
    for window in ('headless', 'hidden'):
        try:
            r = subprocess.run([PY, os.path.join(HERE, 'info.py'), inside('site'), '?test&q=low&rt=off&tex=256'], cwd=ROOT, env={**os.environ, 'BATH_WINDOW': window, 'PYTHONIOENCODING': 'utf8'}, capture_output=True, text=True, timeout=600)
            i = json.loads(r.stdout.strip().splitlines()[-1]); i['window'] = window
        except Exception as e: i = {'window': window, 'error': (str(e) + ' ' + (r.stderr[-400:] if 'r' in dir() else ''))[:600]}
        tried.append(i); say('   ', window, ':', i.get('card') or i.get('error'))
        good = 'card' in i and not any(x in i['card'] for x in ('SwiftShader', 'Basic Render', 'llvmpipe'))
        if good and (best is None or ('NVIDIA' in i['card'] or 'AMD' in i['card'] or 'Radeon' in i['card']) and 'Intel' in best['card']): best = i
        if best and 'Intel' not in best['card']: break
    json.dump({'chosen': best, 'tried': tried, 'python': sys.version, 'at': time.strftime('%Y-%m-%d %H:%M:%S')}, open(os.path.join(OUT, '_worker', 'info.json'), 'w'), indent=1)
    return best

def main():
    for d in (INBOX, JOBS, OUT): os.makedirs(d, exist_ok=True)
    say('GPU worker in', ROOT)
    if unpack(): say('the worker itself was renewed: starting again'); os.execv(PY, [PY, os.path.abspath(__file__)])
    if not os.path.isdir('site'): say('there is no page yet (site/): waiting for it in', INBOX)
    best = None
    while True:
        if unpack(): say('the worker itself was renewed: starting again'); os.execv(PY, [PY, os.path.abspath(__file__)])
        if best is None and os.path.isdir('site') and (os.name == 'nt' or os.environ.get('BATH_GPU') == 'gpu'):
            say('looking for the graphics card ...'); best = card()
            if best: os.environ['BATH_WINDOW'] = best['window']; say('drawing on:', best['card'], '(' + best['window'] + ')')
            else: say('no browser could be started on a graphics card: see out/_worker/info.json. Jobs will be tried all the same.'); best = {}
        todo = [j for j in sorted(glob.glob(os.path.join(JOBS, '*.json'))) if not os.path.exists(os.path.join(OUT, os.path.splitext(os.path.basename(j))[0], 'done.json'))]
        if todo: run(todo[0])
        else: time.sleep(2)

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: say('stopped')
