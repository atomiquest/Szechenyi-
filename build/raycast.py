import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy,json,math
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath=ROOT+'/build/arch/arch.blend'); dg=bpy.context.evaluated_depsgraph_get(); S=bpy.context.scene
def cast(o,d):
    h,l,n,*_=S.ray_cast(dg,Vector((o[0],-o[2],o[1])),Vector((d[0],-d[2],d[1])).normalized()); return (l.x,l.z,-l.y,n.x,-n.y) if h else None
out=[]
Y=2.75
C=[((x,Y,-20),(0,0,-1)) for x in(-26.5,-20.5,20.5,26.5)]+[((x,Y,24),(0,0,1)) for x in(-28,-20,-16.5,16.5,20,28)]
for s in(1,-1):
    for a in(-62,-34,-13,13,34,62): C.append(((s*30,Y,.5),(s*math.cos(math.radians(a)),0,math.sin(math.radians(a)))))
for o,d in C:
    best=None
    for k in range(-6,7):   # look for a flat pier near the wanted place
        t=(-d[2],0,d[0]); q=(o[0]+t[0]*k*.15,o[1],o[2]+t[2]*k*.15); r=[cast((q[0]+t[0]*e,o[1]+f,q[2]+t[2]*e),d) for e in(-.12,0,.12) for f in(-.25,0,.25)]
        if any(x is None for x in r): continue
        ds=[(x[0]-q[0])*d[0]+(x[2]-q[2])*d[2] for x in r]; sp=max(ds)-min(ds); 
        if best is None or (sp,abs(k))<(best[0]-.01,best[1]): best=(sp,abs(k),r[4])
    if best and best[0]<.05: x,y,z,nx,nz=best[2]; out.append([round(x,3),round(y,3),round(z,3),round(math.atan2(-d[0],-d[2]),4)])
    else: print('skip',o,d,best and round(best[0],2))
print(json.dumps(out)); json.dump(out,open(ROOT+'/build/lanterns.json','w'))
