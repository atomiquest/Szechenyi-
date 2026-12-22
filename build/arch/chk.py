"""check renders: python3 chk.py name [name...] ; backfaces show magenta"""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import bpy, sys, math, os
from mathutils import Vector
V = dict(leda=((25.2, 1.65, 6.5), (30, 2.6, -8), 68, 720, 860), venus=((7, 1.2, 6), (-3.5, 3.6, -11), 68, 720, 860), wfl=((33, 9.2, -20), (35, 9.6, -28), 40, 700, 500), casc2=((13, .9, 1), (6, .4, -9.5), 70, 960, 560), apw=((1.5, 1.7, -4), (4, 6, -15), 70, 800, 640),  # three.js coords: eye, target, hfov, w, h
 thermal=((44, 2.0, 19), (6, 5.2, -24), 72, 960, 640), axis=((-20, 1.75, 1.5), (50, 4.0, 0.2), 68, 960, 640), axisr=((24, 1.75, 0), (-50, 4.5, 0), 68, 960, 540),
 apse=((3, 1.7, 6), (-3, 7, -22), 75, 960, 640), loggia=((9, 1.7, 5), (-1, 5.5, 27), 72, 960, 640), inlog=((-9.5, 1.7, 23.2), (6, 3.0, 27.5), 75, 960, 540),
 arcade=((22, 1.7, 21.5), (26.5, 3.8, 29.5), 72, 960, 640), portal=((48, 1.7, 3), (59, 6, .5), 72, 960, 640), wing=((22, 1.7, -17), (24, 4.6, -28), 75, 960, 640),
 czend=((44, 1.7, -14), (52, 4.2, -21), 75, 960, 640), cascade=((3.5, 1.2, -3), (0, 1.0, -11), 75, 960, 540), rim=((51.6, 1.5, 9.5), (46, .0, 11.5), 70, 960, 540),
 frend=((44, 1.7, 14), (47, 4.2, 26), 80, 960, 640), dome=((36, 1.7, 10), (36, 16, -41), 45, 700, 700), terr=((16, 1.6, 12.5), (10, 1.2, 21), 70, 960, 540), top=((0, 95, 1), (0, 0, 0), 66, 1000, 560),
 aed=((26, 1.7, -21), (27.5, 4, -28), 85, 800, 640), swim=((-14, 1.6, 12), (-8, .1, 8.5), 75, 960, 540), turret=((22, 1.7, 8), (13, 13, -31), 28, 800, 600), flood=((3, 11.9, 26), (10.5, 11.2, 21.5), 60, 800, 500))
bpy.ops.wm.open_mainfile(filepath=ROOT+'/build/arch/arch.blend')
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; c = sc.cycles; c.device = 'CPU'; c.samples = int(os.environ.get('SPP', 14)); c.use_denoising = False; c.max_bounces = 3; c.use_adaptive_sampling = False
try: c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: print(e)
sc.render.threads_mode = 'FIXED'; sc.render.threads = 2; sc.view_settings.view_transform = 'AgX'; sc.view_settings.exposure = -.1
for m in bpy.data.materials:
    nt = m.node_tree; m.use_backface_culling = False; b = nt.nodes['Principled BSDF']; o = nt.nodes['Material Output']
    g = nt.nodes.new('ShaderNodeNewGeometry'); mx = nt.nodes.new('ShaderNodeMixShader'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = (1, 0, 1, 1); e.inputs[1].default_value = .8
    lp = nt.nodes.new('ShaderNodeLightPath'); mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; nt.links.new(g.outputs['Backfacing'], mu.inputs[0]); nt.links.new(lp.outputs['Is Camera Ray'], mu.inputs[1]); nt.links.new(mu.outputs[0], mx.inputs[0]); nt.links.new(b.outputs[0], mx.inputs[1]); nt.links.new(e.outputs[0], mx.inputs[2]); nt.links.new(mx.outputs[0], o.inputs[0])
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.45, .6, .85, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .7
s = bpy.data.lights.new('sun', 'SUN'); s.energy = 4.0; s.angle = .01; so = bpy.data.objects.new('sun', s); sc.collection.objects.link(so)
cam = bpy.data.cameras.new('c'); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co; cam.clip_end = 500
# water stand-in
me = bpy.data.meshes.new('water'); import numpy as np
vs = [(-25, -9, -.15), (25, -9, -.15), (25, 9, -.15), (-25, 9, -.15)]; fs = [(0, 1, 2, 3)]
for k, r in ((1, 20.7), (-1, 19.5)):
    n = len(vs); q = [(k*30+k*r*math.cos(t), k*r*math.sin(t), -.15) for t in np.linspace(-pi/2, pi/2, 40)] if False else [(k*30+k*r*math.cos(t), k*r*math.sin(t), -.15) for t in np.linspace(-math.pi/2, math.pi/2, 40)]
    vs += q; fs.append(tuple(range(n, n+40)))
me.from_pydata(vs, [], fs); wo = bpy.data.objects.new('water', me); sc.collection.objects.link(wo); wm = bpy.data.materials.new('water'); wm.use_nodes = True; wm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.08, .42, .5, 1); wm.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .2; me.materials.append(wm)
T = lambda p: Vector((p[0], -p[2], p[1]))
for n in sys.argv[1:]:
    e, t, f, W, H = V[n]; q = float(os.environ.get('K', 1)); W = int(W*q); H = int(H*q); e = T(e); t = T(t); co.location = e; co.rotation_euler = (t-e).to_track_quat('-Z', 'Y').to_euler(); cam.angle = math.radians(f)
    v = (t-e).normalized(); side = Vector((v.y, -v.x, 0)).normalized(); L = (v*.8+side*.75+Vector((0, 0, -.85))) if n not in ('top',) else Vector((.5, .4, -.8))
    so.rotation_euler = L.to_track_quat('-Z', 'Y').to_euler(); sc.render.resolution_x = W; sc.render.resolution_y = H; sc.render.filepath = ROOT+'/build/arch/chk/%s.png' % n; bpy.ops.render.render(write_still=True)
