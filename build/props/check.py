"""python3 check.py out.png node[,node] [yaws] [px] [back] - renders nodes of the exported GLB with the shipped maps"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys,view,bpy,numpy as np,os,math
from mathutils import Matrix
A=ROOT+'/site/assets/'
out,nodes=sys.argv[1],sys.argv[2].split(','); yaws=[float(x) for x in (sys.argv[3] if len(sys.argv)>3 else '0,90,180').split(',')]; px=int(sys.argv[4]) if len(sys.argv)>4 else 480; opt=sys.argv[5:] 
view.scene(); (bpy.ops.wm.open_mainfile(filepath='cache/part.blend') if 'part' in opt else bpy.ops.import_scene.gltf(filepath='cache/props_check.glb'))
COL=dict(bark=(.10,.085,.07),fairy=(1,.8,.45),stone_light=(.60,.54,.44),stone_grey=(.35,.34,.32),iron_green=(.030,.062,.050),iron_black=(.02,.022,.024),glass_lamp=(1,.95,.85),glass_clear=(.6,.7,.7),roof_zinc=(.16,.18,.19),brass=(.70,.50,.16),flood_body=(.06,.06,.065),flood_lens=(1,.9,.7),wood_door=(.20,.10,.045),foliage=(1,1,1),skin=(1,1,1),hair=(1,1,1),cloth=(1,1,1))
for m in bpy.data.materials:
    b=m.name.split('.')[0]; m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); o=nt.nodes.new('ShaderNodeOutputMaterial'); p=nt.nodes.new('ShaderNodeBsdfPrincipled'); c=COL.get(b,(.72,.70,.66)); p.inputs['Roughness'].default_value=.35 if b.startswith('iron') or b=='brass' else .55; p.inputs['Metallic'].default_value=1 if b=='brass' else 0
    a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name='Color'; x=nt.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; x.inputs[7].default_value=(*c,1); nt.links.new(a.outputs[0],x.inputs[6]); src=x.outputs[2]
    if b.startswith('marble_'):
        n=b[7:]
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(A+'statues/%s_normal.jpg'%n,check_existing=True); t.image.colorspace_settings.name='Non-Color'; k=nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0],k.inputs[1]); nt.links.new(k.outputs[0],p.inputs['Normal'])
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(A+'statues/%s_ao.jpg'%n,check_existing=True); t.image.colorspace_settings.name='Non-Color'; y=nt.nodes.new('ShaderNodeMix'); y.data_type='RGBA'; y.blend_type='MULTIPLY'; y.inputs[0].default_value=.8; nt.links.new(src,y.inputs[6]); nt.links.new(t.outputs[0],y.inputs[7]); src=y.outputs[2]
    nt.links.new(src,p.inputs['Base Color'])
    if b in('glass_lamp','flood_lens'): p.inputs['Emission Color'].default_value=(*c,1); p.inputs['Emission Strength'].default_value=.6
    g=nt.nodes.new('ShaderNodeNewGeometry'); e=nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=(1,0,1,1); mx=nt.nodes.new('ShaderNodeMixShader'); lp=nt.nodes.new('ShaderNodeLightPath'); mu=nt.nodes.new('ShaderNodeMath'); mu.operation='MULTIPLY'; nt.links.new(g.outputs['Backfacing'],mu.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'],mu.inputs[1]); nt.links.new(mu.outputs[0],mx.inputs[0]); nt.links.new(p.outputs[0],mx.inputs[1]); nt.links.new(e.outputs[0],mx.inputs[2])
    if b=='glass_clear':
        tr=nt.nodes.new('ShaderNodeBsdfTransparent'); m2=nt.nodes.new('ShaderNodeMixShader'); m2.inputs[0].default_value=.75; nt.links.new(p.outputs[0],m2.inputs[1]); nt.links.new(tr.outputs[0],m2.inputs[2]); nt.links.new(m2.outputs[0],o.inputs[0])
    else: nt.links.new(mx.outputs[0],o.inputs[0])
rows=[]
for n in nodes:
    ob=bpy.data.objects[n]; me=ob.data; me.transform(ob.matrix_world); rows.append([me])
for ob in list(bpy.data.objects): bpy.data.objects.remove(ob,do_unlink=True)
kw={}
if 'back' in opt: kw=dict(back=True,world=(1,1,1))
P=[o for o in opt if o.startswith('pitch=')]; 
if P: kw['pitch']=float(P[0][6:])
G=[o for o in opt if o.startswith('grid=')]
if G: kw['grid']=float(G[0][5:])
if 'people' in opt:
    import bmesh
    for r in rows:
        bm=bmesh.new(); bm.from_mesh(r[0]); bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,0),plane_no=(0,0,1),clear_inner=True); bm.to_mesh(r[0]); bm.free()
    l=bpy.data.lights.new('key','SUN'); l.energy=3.0; l.color=(1,.78,.52); l.angle=.05; ob=bpy.data.objects.new('key',l); ob.rotation_euler=(math.radians(64),0,math.radians(-58)); bpy.context.scene.collection.objects.link(ob)
    view.sheet(rows,out,yaws=yaws,px=px,samples=48,cell=(.66,.50),center=.235,world=(.10,.15,.30),energy=.0001); sys.exit()
S=[o for o in opt if o.startswith('sun=')]
if S: kw['sun']=tuple(float(x) for x in S[0][4:].split(','))
view.sheet(rows,out,yaws=yaws,px=px,samples=24,world=kw.pop('world',(.20,.22,.27)),energy=3,**kw)
