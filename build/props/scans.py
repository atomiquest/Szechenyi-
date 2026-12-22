"""Three D Scans statues as numpy meshes in three.js axes, scaled to human metres (cached)."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, os
B=ROOT+'/ext/ThreeDScans/Assets/ThreeDScans/'
FILES=dict(Athena='Athena/Athena',Nymph='Nymph/Nymph',Hermes='Hermes/Hermes',Penelope='Penelope/Penelope',ShepherdBoy='SphepherdBoy/ShepherdBoy',MarblePlayer='MarblePlayer/MarblePlayer')
C=os.path.join(os.path.dirname(os.path.abspath(__file__)),'cache'); os.makedirs(C,exist_ok=True)
def load(n,H=2.2):
    """-> V (nv,3), F (nt,3), UV (nt,3,2). Total height H, base on y=0, centred, facing +z"""
    p=C+'/scan_%s.npz'%n
    if not os.path.exists(p):
        import bpy
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.fbx_import(filepath=B+FILES[n]+'.fbx')
        o=[o for o in bpy.data.objects if o.type=='MESH'][0]; me=o.data; me.transform(o.matrix_world); me.calc_loop_triangles()
        v=np.array([v.co for v in me.vertices]); V=np.stack([v[:,0],v[:,2],-v[:,1]],1)
        F=np.array([t.vertices for t in me.loop_triangles]); L=np.array([t.loops for t in me.loop_triangles])
        uv=np.empty(len(me.loops)*2,np.float32); me.uv_layers[0].data.foreach_get('uv',uv); UV=uv.reshape(-1,2)[L]
        np.savez_compressed(p,V=V,F=F,UV=UV)
    d=np.load(p); V=d['V'].astype(float); lo,hi=V.min(0),V.max(0); s=H/(hi[1]-lo[1])
    return (V-[(lo[0]+hi[0])/2,lo[1],(lo[2]+hi[2])/2])*s,d['F'].astype(np.int64),d['UV']
