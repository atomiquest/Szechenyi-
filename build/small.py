"""small.py SITE_DIR: small versions of the pictures in one file (tex/small.json). The page opens with these and fetches the full ones in the background."""
import sys,os,io,json,base64
from PIL import Image
D=sys.argv[1].rstrip('/')+'/'; out={}; big=0
KEEP=('bluenoise','signs','people_','ev_')            # needed whole from the start (data, atlases that are cut up)
LARGE=('pave_','gran_a','plas_a','lime_a','leda_','window_atlas','water_n','wx_')
for d in ('tex','assets/statues'):
    for f in sorted(os.listdir(D+d)):
        p=d+'/'+f
        if not f.endswith(('.jpg','.png','.webp')) or f.startswith(KEEP): continue
        im=Image.open(D+p); im=im.convert('RGBA' if im.mode in('RGBA','LA','P') and f.endswith(('png','webp')) and not f.startswith('lm') else 'RGB')
        if f.startswith('surf_layers'):                                      # layers below each other: each one by itself
            S=im.width; lo=Image.new('RGB',(S//2,im.height//2))
            for i in range(im.height//S): lo.paste(im.crop((0,i*S,S,i*S+S)).resize((S//2,S//2),Image.LANCZOS),(0,i*S//2))
            b=io.BytesIO(); lo.save(b,'WEBP',quality=80,method=6); out[p]=base64.b64encode(b.getvalue()).decode(); big+=os.path.getsize(D+p); continue
        m=1024 if f.startswith('lm') else 768 if f.startswith(LARGE) else 512 if max(im.size)>1024 else 320
        if max(im.size)<=m and os.path.getsize(D+p)<40000: continue
        k=min(1,m/max(im.size)); im=im.resize((max(1,round(im.width*k)),max(1,round(im.height*k))),Image.LANCZOS); b=io.BytesIO(); im.save(b,'WEBP',quality=86 if f.startswith('lm') else 74,method=4); out[p]=base64.b64encode(b.getvalue()).decode(); big+=os.path.getsize(D+p)
json.dump(out,open(D+'tex/small.json','w'),separators=(',',':')); print(len(out),'pictures',big//1024,'KB ->',os.path.getsize(D+'tex/small.json')//1024,'KB')
