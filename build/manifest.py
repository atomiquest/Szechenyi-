import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import os,json
R=ROOT+'/site/'; M={}
OLD=('cobble_','granite_','plaster_yellow_','stone_light_','stone_grey_','window_atlas.jpg')     # replaced by pave, gran, plas, lime, window_atlas2; only ray tracing tests still read them
for d in('assets','assets/statues','tex'):
    for f in sorted(os.listdir(R+d)):
        p=f'{d}/{f}'
        if os.path.isfile(R+p) and f not in('colliders.json','rt.json') and not f.endswith(('.glb','.bin')) and 'droplets' not in f and 'wood_n' not in f and not f.startswith(OLD): M[p]=os.path.getsize(R+p)
open(R+'js/manifest.js','w').write('// Sizes in bytes, for the loading bar. Generated.\nexport const MANIFEST = '+json.dumps(M,indent=1)+';\n'); print(len(M),sum(M.values())/1e6,'MB')
