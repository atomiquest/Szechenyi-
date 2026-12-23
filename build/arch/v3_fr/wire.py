"""Called by pack4.sh before packing. Looks into build/bake/arch_raw.glb: were the repeated pieces of the Francsek side left out of the walls (instanced mode)?
Then site/js/instances_fr.js gets their places, else an empty list. Prints 1 or 0. With an argument: writes to that JS folder instead of site/js."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..'))
import sys, json, struct, os
W = ROOT+'/'; H = W+'build/arch/v3_fr/'; out = (sys.argv[1] if len(sys.argv) > 1 else W+'site/js')+'/instances_fr.js'; raw = sys.argv[2] if len(sys.argv) > 2 else W+'build/bake/arch_raw.glb'
b = open(raw, 'rb'); b.seek(12); n = struct.unpack('<I4s', b.read(8))[0]; j = json.loads(b.read(n)); t = 0
for nd in j['nodes']:
    if nd.get('name', '').startswith('facade_francsek') and 'mesh' in nd: t += sum(j['accessors'][p['indices']]['count']//3 for p in j['meshes'][nd['mesh']]['primitives'])
inst = t < 160000; D = json.load(open(H+'fr_instances.json')) if inst else {}
T = lambda v: '['+','.join('%g' % round(q, 3) for q in v)+']'
s = '// Columns, balusters, windows, balconies of the arcade side: places of the pieces in props_v4 [x, y, z, turn, scale, stretch along x]. Written by build/arch/v3_fr/wire.py.\nexport const FR = {'+','.join('\n  %s: [%s]' % (k, ','.join(T(v) for v in V)) for k, V in D.items())+'\n};\n'
if not os.path.exists(out) or open(out).read() != s: open(out+'.tmp', 'w').write(s); os.replace(out+'.tmp', out)
print(1 if inst else 0); print('francsek walls', t, 'triangles,', sum(map(len, D.values())), 'instances', file=sys.stderr)
