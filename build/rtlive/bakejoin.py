"""bakejoin.py FILE... : joins the lightmaps the graphics card has baked (docs <run>-bake-*) -> /tmp/lmrtx_ground.webp, /tmp/lmrtx_walls.webp"""
import json,sys,base64,re
D={}
for f in sys.argv[1:]:
    for l in open(f):
        l=l.strip()
        if l: d=json.loads(l); D[d['id']]=d
B={k:v for k,v in D.items() if '-bake-' in k}
if not B: print('no bake here'); sys.exit(1)
run=max(B.values(),key=lambda d:d['updatedAt'])['id'].split('-')[0]
for k in(f'{run}-bake-info',f'{run}-bake-error'):
    if k in B: print(k,json.dumps(B[k]['data'])[:2500])
for m in('ground','walls'):
    p=sorted((k,v['data']) for k,v in B.items() if k.startswith(f'{run}-bake-{m}-'))
    if not p: print(m,'nothing'); continue
    n=p[0][1]['of']; print(m,len(p),'of',n,'pieces',p[0][1]['bytes'],'bytes',p[0][1]['type'],p[0][1]['size'])
    if len(p)==n:
        b=base64.b64decode(''.join(q['data'] for _,q in p)); assert len(b)==p[0][1]['bytes'],(len(b),p[0][1]['bytes']); open(f'/tmp/lmrtx_{m}.webp','wb').write(b); print('written',f'/tmp/lmrtx_{m}.webp')
