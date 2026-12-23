"""How much of the smallest graphics cards in phones the shaders take: python3 build/phone/limits.py OUTDIR/programs.json (written by page.mjs)
Smallest values that WebGL2 allows and that phones really have: 224 uniform vectors in the pixel shader, 256 in the vertex shader, 15 varyings, 16 textures each."""
import json,re,subprocess,sys
from concurrent.futures import ThreadPoolExecutor
SIZE={'float':1,'int':1,'uint':1,'bool':1,'mat2':2,'mat3':3,'mat4':4}
def pre(src):
    t='\n'.join(l for l in src.split('\n') if not re.match(r'\s*#\s*(version|extension|pragma)',l))
    r=subprocess.run(['cpp','-P','-undef','-nostdinc','-w','-x','c','-'],input=t.replace("'"," "),capture_output=True,text=True); return r.stdout
def value(e,consts):
    e=re.sub(r'\b([A-Za-z_]\w*)\b',lambda m:str(consts.get(m.group(1),m.group(1))),e)
    try: return int(eval(e,{'__builtins__':{}}))
    except Exception: return -1
def decl(t,kinds):
    consts={m.group(1):value(m.group(2),{}) for m in re.finditer(r'const\s+int\s+(\w+)\s*=\s*([^;,]+)',t)}; structs={}
    for m in re.finditer(r'struct\s+(\w+)\s*\{(.*?)\}',t,re.S):
        n=0
        for q in re.finditer(r'(\w+)\s+([^;]+);',re.sub(r'\b(highp|mediump|lowp)\b','',m.group(2))):
            for v in q.group(2).split(','): k=re.search(r'\[(.+?)\]',v); n+=SIZE.get(q.group(1),1)*(value(k.group(1),consts) if k else 1)
        structs[m.group(1)]=n
    out=[]
    for m in re.finditer(r'(?:^|[;}\s])(?:(?:flat|smooth|centroid|layout\s*\([^)]*\))\s+)*('+kinds+r')\s+(?:(?:highp|mediump|lowp|flat)\s+)*(\w+)\s+([^;{}()]+);',t):
        for v in m.group(3).split(','):
            n=re.match(r'\s*(\w+)\s*(?:\[(.*?)\])?',v)
            if n: out.append((m.group(2),n.group(1),value(n.group(2),consts) if n.group(2) else 1,structs.get(m.group(2))))
    return out
def one(p):
    V,F=pre(p['vs']),pre(p['fs']); r={'name':p['name']}; live={re.sub(r'\[0\].*|\..*','',u['name']) for u in p['u']}
    for k,t in (('v',V),('f',F)):
        d=[(ty,n,c,s) for ty,n,c,s in decl(t,'uniform') if n in live and len(re.findall(r'\b'+n+r'\b',t))>1]
        r[k+'u']=sum((s or SIZE.get(ty,1))*c for ty,n,c,s in d if 'sampler' not in ty); r[k+'t']=sum(c for ty,n,c,s in d if 'sampler' in ty)
        r[k+'big']=sorted([((s or SIZE.get(ty,1))*c,n) for ty,n,c,s in d if 'sampler' not in ty],reverse=True)[:9]
    used=[(ty,n,c) for ty,n,c,s in decl(V,'out|varying') if len(re.findall(r'\b'+n+r'\b',F))>1]; W={'float':1,'vec2':2,'vec3':3,'vec4':4,'mat3':9,'int':1,'uint':1,'uvec2':2,'ivec2':2}
    k={q:sum(c for ty,n,c in used if W.get(ty,4)==q) for q in (1,2,3,4)}; rows=sum(SIZE.get(ty,1)*c for ty,n,c in used if W.get(ty,4)>4)+k[4]+k[3]+(k[2]+1)//2; left=max(0,k[1]-k[3]-2*(k[2]%2))      # as the GLSL ES rules pack them: a float beside each vec3, two vec2 in a row
    r['w']=rows+(left+3)//4; r['wf']=sum(W.get(ty,4)*c for ty,n,c in used); r['wl']=[f'{ty} {n}'+(f'[{c}]' if c>1 else '') for ty,n,c in used]; return r
P=json.load(open(sys.argv[1])); R=list(ThreadPoolExecutor(2).map(one,P))
print(len(R),'programs; vertex uniforms at most',max(r['vu'] for r in R),'of 256, pixel uniforms at most',max(r['fu'] for r in R),'of 224, varyings at most',max(r['w'] for r in R),'rows when packed (',max(r['wf'] for r in R),'numbers of 60 ) of 15 rows, textures at most',max(r['ft'] for r in R),'of 16')
for r in sorted(R,key=lambda r:-r['fu'])[:int(sys.argv[2]) if len(sys.argv)>2 else 12]: print('%-28s vertex %3d  pixel %3d  textures %2d+%d  varyings %2d (%d)'%(r['name'][:28],r['vu'],r['fu'],r['ft'],r['vt'],r['w'],r['wf']),r['fbig'][:6])
w=max(R,key=lambda r:r['w']); print('most varyings:',w['name'],w['wl']); w=max(R,key=lambda r:r['vu']); print('most vertex uniforms:',w['name'],w['vbig'])
