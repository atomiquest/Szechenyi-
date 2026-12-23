"""freeze4.py DIR [page]: consistent copy of the true-plan page. Default: the test bench (index.html = lab.html); 'page': the real page."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import os,sys,re,json,shutil,hashlib,subprocess
R=os.environ.get('SITE',ROOT+'/site').rstrip('/')+'/'; D=sys.argv[1].rstrip('/')+'/'; page='page' in sys.argv      # SITE=/tmp/x/site: freeze another copy of the page than the working one
skip=re.compile((r'^js/rt/bake\S*\.js$|' if page else '')+r'(^|/)_|^test_|\.bin$|\.glb$|^js/proxy\.js$|^lab\.html$'); old={'assets/arch.glb.json','assets/props.glb.json','assets/rt.json','assets/colliders.json','tex/light_volume.json','tex/lm_ground.webp','tex/lm_walls.webp'}
src={}
for d,_,fs in os.walk(R):
    for f in fs:
        p=os.path.relpath(os.path.join(d,f),R)
        if skip.search(p) or p in old or (p=='js/lab.js' and page): continue
        src[p]=R+p
if not page: src['index.html']=R+'lab.html'
js=''.join(open(q).read() for p,q in src.items() if p.endswith('.js') and p!='js/manifest.js')
def used(p):
    if not p.startswith(('tex/','assets/')): return True
    if os.path.basename(p).startswith('ph_'): return True                     # light files for phones, made again below
    if p.startswith('tex/wx_'): return p.endswith('_v4.jpg')                  # surfaces.js puts the name together
    if p.startswith('tex/people_'): return os.path.basename(p)[7:] in js
    b=os.path.basename(p); stem=re.sub(r'_(a|n|o|orm|ao|normal)\.(jpg|webp|png)$','',b)
    return b in js or re.search(r"['\"`/]"+re.escape(stem)+r"['\"`_]",js) is not None
OLD=re.compile(r'tex/(cobble|granite|plaster_yellow|stone_light|stone_grey)_|droplets'); folk=bool(re.search(r"from './people.js'",''.join(open(q).read() for p,q in src.items() if p in('js/world.js','js/main.js'))))
scans=re.findall(r"'(\w+)'",re.search(r'export const SCANS = \[(.*?)\]',open(R+'js/scene_data_v4.js').read()).group(1)); stale=lambda p: p.startswith('assets/statues/') and os.path.basename(p).split('_')[0] not in scans      # maps of statues that this plan no longer shows
alone=bool(re.search(r'export const ALONE = true',open(R+'js/scene_data_v4.js').read())); GUESTS=re.compile(r'people|^assets/walkers\.json$|^js/(walkers|splash|routes|gait|swim)\.js$')      # ALONE: the visitor has the courtyard to himself, nothing of the guests goes along
drop=sorted(p for p in src if stale(p) or not used(p) or OLD.search(p) or ((alone or not folk) and GUESTS.search(p))); print('left out, nobody asks for them:',drop)
for p in drop: del src[p]
h=lambda p:hashlib.md5(open(p,'rb').read()).hexdigest(); ch=[]
for p,q in src.items():
    t=D+p; os.makedirs(os.path.dirname(t) or '.',exist_ok=True)
    if not os.path.exists(t) or h(t)!=h(q): shutil.copyfile(q,t); ch.append(p)
for d,_,fs in os.walk(D):
    for f in fs:
        p=os.path.relpath(os.path.join(d,f),D)
        if p not in src and p!='tex/small.json': os.remove(D+p); ch.append('-'+p)
l=open(D+'js/layout.js').read(); l2=re.sub(r"DEFAULT\s*=\s*'\d'","DEFAULT = '4'",l); assert "'4'" in l2; open(D+'js/layout.js','w').write(l2)
sys.path.insert(0,ROOT+'/build'); import greys                      # noise and light grid as pictures: a third of the size
for p,f in(('tex/noise3d.json',greys.noise),('tex/light_volume_v4.json',greys.volume)):
    c=D.rstrip('/')+'.greys.json'; C=json.load(open(c)) if os.path.exists(c) else {}; k=h(src[p]); o=D.rstrip('/')+'.'+os.path.basename(p)
    if C.get(p)!=k or not os.path.exists(o): print(p,'as a picture: bytes, error (rms, largest)',f(src[p],o)); C[p]=k; json.dump(C,open(c,'w'))
    shutil.copyfile(o,D+p)
subprocess.run([sys.executable,ROOT+'/build/small.py',D],check=True); few=json.load(open(D+'tex/small.json'))
M={p:os.path.getsize(D+p) for p in sorted(list(src)+['tex/small.json']) if p.startswith(('assets/','tex/')) and '/ph_' not in p and p not in few and not p.startswith(('tex/people_','tex/ev_')) and p not in('assets/colliders_v4.json','assets/walkers.json','assets/rt_v4.json','assets/arch_v4_fine.glb.json','assets/people.glb.json','assets/props_v4_more.glb.json')}
open(D+'js/manifest.js','w').write('// Sizes in bytes, for the loading bar. Generated.\nexport const MANIFEST = '+json.dumps(M,indent=1)+';\n')
subprocess.run([sys.executable,ROOT+'/build/phone/pack.py',D],check=True)      # what phones load instead; adds PHONE to js/manifest.js
bad=0
for p in src:
    if p.endswith('.js'):
        r=subprocess.run(['node','--input-type=module','--check'],stdin=open(D+p),capture_output=True,text=True)   # `node --check FILE.js` lets a broken module pass
        if r.returncode: bad+=1; print('BAD',p,r.stderr[:300])
print('needed before the start',round(sum(M.values())/1e6,1),'MB'); print(len(src),'files',round(sum(os.path.getsize(D+p) for p in src)/1e6,1),'MB, changed',len(ch),'bad',bad)
