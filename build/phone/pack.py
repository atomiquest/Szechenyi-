"""pack.py SITE_DIR [--only pictures|models] : what phones load instead of the big files. Called by freeze4.py; for work in progress: python3 build/phone/pack.py site
  assets/ph_*.glb.json   lighter copies of the models (models.mjs)
  tex/ph_first.json  pictures in phone size, needed before the start; some of them small, their final version comes with
  tex/ph_later.json  the rest
  js/manifest.js     gets  export const PHONE = { file: bytes needed before the start }
Everything is made again only when its source or this folder has changed (cache/)."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys,os,io,json,base64,hashlib,subprocess,re
from PIL import Image
H=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(os.path.dirname(H)); D=os.path.abspath(sys.argv[1])+'/'; ONLY=sys.argv[sys.argv.index('--only')+1] if '--only' in sys.argv else ''
C=H+'/cache/'; os.makedirs(C,exist_ok=True); md=lambda b:hashlib.md5(b).hexdigest(); read=lambda p:open(p,'rb').read(); ME=md(read(H+'/models.mjs'))
Image.MAX_IMAGE_PIXELS=None

# ---- pictures: longest side before the start (0 = comes later as a whole), final side, WebP quality. The first pattern that fits counts.
PICTURES=[(r'lm4_walls',1024,2048,84),(r'lm4_ground',1024,1536,84),(r'surf_layers',256,256,84),
 (r'pave_[an]',512,1024,76),(r'(gran|plas|lime)_[an]',256,512,76),(r'(pave|gran|plas|lime)_o',256,512,72),
 (r'wx_walls_v4',512,1024,72),(r'wx_ground_v4',512,512,74),(r'window_atlas2',512,1024,76),(r'clouds',512,1024,74),
 (r'leda_normal',512,1024,80),(r'leda_ao',256,512,80),(r'(bather2|venus)_normal',64,1024,78),(r'triton[lr]_normal',64,512,80),(r'_ao',64,512,78),
 (r'(tile_blue|pool_tile|marble|copper_dark)_',256,512,74),(r'(iron|roof|wood|brass|tile_dark)',256,256,74),
 (r'people_a',0,1024,80),(r'people_locks\.',0,512,80),(r'people_(n|orm)',0,768,76),(r'people_',0,256,76),(r'signs',64,512,80)]
def put(p,b): open(p+'.tmp','wb').write(b); os.replace(p+'.tmp',p)                 # a new file, so that hard links to the old one keep what they had
SKIP=re.compile(r'bluenoise|water_n|caustics|small|ph_')           # data; pictures that no shader reads any more
def squeeze(path,side,q):
    b=read(D+path); key=md(b+f'{side} {q} 1'.encode()); c=C+key+'.webp'
    if os.path.exists(c): return read(c)
    im=Image.open(io.BytesIO(b)); im=im.convert('RGBA' if im.mode in('RGBA','LA','P') and 'lm4' not in path else 'RGB')
    if 'surf_layers' in path:                       # layers below each other: each one by itself
        S=im.width; lo=Image.new('RGB',(side,side*(im.height//S)))
        for i in range(im.height//S): lo.paste(im.crop((0,i*S,S,i*S+S)).resize((side,side),Image.LANCZOS),(0,i*side))
        im=lo
    else: k=min(1,side/max(im.size)); im=im.resize((max(1,round(im.width*k)),max(1,round(im.height*k))),Image.LANCZOS)
    o=io.BytesIO(); im.save(o,'WEBP',quality=q,method=6); open(c,'wb').write(o.getvalue()); return o.getvalue()
def pictures():
    first,later,sizes={},{},[]
    names=[d+'/'+f for d in('tex','assets/statues') for f in sorted(os.listdir(D+d)) if f.endswith(('.jpg','.png','.webp')) and not SKIP.search(f)]
    scans=re.findall(r"'(\w+)'",re.search(r'export const SCANS = \[(.*?)\]',open(D+'js/scene_data_v4.js').read()).group(1))
    for p in names:
        if p.startswith('assets/statues/') and os.path.basename(p).split('_')[0] not in scans: continue
        r=next((r for r in PICTURES if re.search(r[0],os.path.basename(p))),None)
        if not r: continue
        _,a,z,q=r; big=squeeze(p,z,q); later[p]=big
        if a==z: first[p]=big; del later[p]
        elif a: first[p]=squeeze(p,a,q)
    return first,later

# ---- models. err: metres that a surface may move, keep: smallest share of the triangles, far: more freedom with the distance from where one can stand
def models():
    L=json.loads(subprocess.run(['node','--input-type=module','-e',f"import L from '{D}js/layout_v4.js';console.log(JSON.stringify({{files:L.files,walk:[L.walk,...Object.values(L.pools).map(p=>p.pts.map(q=>[q[0],q[1]]))]}}))"],capture_output=True,text=True,check=True).stdout)
    rt=['_rt$',{'drop':1}]; F=L['files']; js=''.join(open(D+'js/'+f).read() for f in ('world.js','scene_data_v4.js','layout_v4.js')); idle=[[f'^{n}$',{'drop':1}] for n in ('flood_pair_off','lamp_half','railing_arc') if n not in js]      # things that nobody places
    jobs=[
     dict(src=F['arch'],walk=L['walk'],bits=[16,8,14],rules=[['^ground',dict(err=.0045,far=.0035,normal=.012,uv=.35)],['^balustrade',dict(err=.007,far=.0035,normal=.008,uv=.15)],['.',dict(err=.012,far=.005,normal=.004,uv=.10)]]),
     dict(src=F['fine'],walk=L['walk'],bits=[16,8,14],rules=[['.',dict(err=.035,far=.008,normal=.003,uv=.03)]]),
     dict(src=F['props'],bits=[14,8,13],rules=[rt,*idle,['^statue_thermal',dict(err=.004,keep=.35)],['^urn$',dict(err=.009,normal=.006,uv=.04,thin=[[.06,.5]],grow=1.35)],['^(lamp|lamp_half|shower_post)$',dict(err=.008,normal=.005,uv=.04)],
       ['^oleander',dict(err=.012,normal=.002,uv=.03,thin=[[.5,.62]],grow=1.22)],['^(fence|stair|swim)',dict(err=.004,normal=.004,uv=.05)],['.',dict(err=.006,normal=.006,uv=.05)]]),
     dict(src=F['propsMore'],bits=[13,8,13],rules=[rt,['^(venus|triton|statue_leisure)',dict(err=.007,keep=.30)],['^tree_bare',dict(err=.022,normal=.001,uv=.01,thin=[[.2,.16],[.4,.32],[.8,.6]])],['^(conifer|xmas_tree)',dict(err=.02,normal=.001,uv=.01,thin=[[.05,1],[.6,.40]],grow=1.5)],['^(pot|tub)_shrub',dict(err=.015,normal=.002,uv=.02,thin=[[.2,.36]],grow=1.6)],
       ['^(towel_rack|.*_towels)',dict(err=.006,normal=.010,uv=.04)],['^(lounger_stack|planter|fountain_tiered)',dict(err=.010,normal=.004,uv=.03)],['.',dict(err=.008,normal=.005,uv=.03)]]),
     dict(src='assets/people.glb.json',people=1,bits=[13,8,13,8],rules=[['_lod1$',dict(err=.012,normal=.002,keep=.40)],['.',dict(err=.0045,normal=.004,keep=.45)]])]
    jobs=[j for j in jobs if os.path.exists(D+j['src'])]      # a page without guests has no people.glb.json
    todo=[]
    for j in jobs:
        j['dst']=re.sub(r'([^/]+)$',r'ph_\1',j['src']); key=md(read(D+j['src'])+json.dumps(j,sort_keys=True).encode()+ME.encode()); c=C+key+'.json'; j['out']=D+j['dst']; j['cache']=c
        if not os.path.exists(c): todo.append({**j,'src':D+j['src'],'dst':c,'talk':'-v' in sys.argv})
    if todo: json.dump(todo,open('/tmp/ph_models.json','w')); subprocess.run(['node',H+'/models.mjs','/tmp/ph_models.json'],check=True)
    for j in jobs: b=read(j['cache']); (os.path.exists(j['out']) and read(j['out'])==b) or put(j['out'],b)
    return [j['dst'] for j in jobs]

if ONLY!='models':
    first,later=pictures()
    for n,q in(('first',first),('later',later)): b=json.dumps({**{k:base64.b64encode(v).decode() for k,v in q.items()},**({'later':list(later)} if n=='first' else {})},separators=(',',':')); put(D+f'tex/ph_{n}.json',b.encode()); print(f'ph_{n}.json',len(q),'pictures',round(len(b)/1e6,2),'MB'); '-v' in sys.argv and print('  ',' '.join(f'{os.path.basename(k)}:{len(v)//1000}' for k,v in sorted(q.items(),key=lambda x:-len(x[1]))))
if ONLY!='pictures': models()
# what a phone needs before the start, with sizes for the loading bar; 0: comes later
START=['assets/ph_arch_v4.glb.json','assets/ph_props_v4.glb.json','assets/visitor.json','tex/bluenoise.png','tex/light_volume_v4.json','tex/noise3d.json','tex/noise3d_hi.json','tex/ph_first.json']; LATER=['assets/ph_arch_v4_fine.glb.json','assets/ph_props_v4_more.glb.json','assets/ph_people.glb.json','tex/ph_later.json']
P={**{p:os.path.getsize(D+p) for p in START},**{p:0 for p in LATER if os.path.exists(D+p)}}; m=open(D+'js/manifest.js').read(); m=re.sub(r'\n*// Phones:.*',"",m,flags=re.S).rstrip()+'\n// Phones: sizes of the light files (build/phone/pack.py), 0: comes after the start.\nexport const PHONE = '+json.dumps(P,indent=1)+';\n'; put(D+'js/manifest.js',m.encode())
z=lambda q:round(sum(os.path.getsize(D+p) for p in q if os.path.exists(D+p))/1e6,2); print('a phone needs before the start',z(START),'MB, later',z(LATER),'MB')
