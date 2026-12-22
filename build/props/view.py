"""Quick Cycles contact sheets of numpy meshes (three.js axes)."""
import bpy, numpy as np, math, os
from mathutils import Matrix, Vector
def np2me(name,V,F,col=None,uv=None,mats=None,smooth=True):
    me=bpy.data.meshes.new(name); V=np.asarray(V,float); B=np.stack([V[:,0],-V[:,2],V[:,1]],1)
    me.vertices.add(len(B)); me.vertices.foreach_set('co',B.ravel().astype(np.float32))
    F=np.asarray(F); me.loops.add(len(F)*3); me.loops.foreach_set('vertex_index',F.ravel().astype(np.int32))
    me.polygons.add(len(F)); me.polygons.foreach_set('loop_start',np.arange(0,len(F)*3,3,dtype=np.int32))
    me.update(calc_edges=True); me.polygons.foreach_set('use_smooth',np.full(len(F),bool(smooth)))
    if uv is not None: me.uv_layers.new(name='UVMap').data.foreach_set('uv',np.asarray(uv,np.float32).ravel())
    if col is not None:
        a=me.color_attributes.new('Color','FLOAT_COLOR','POINT'); c=np.ones((len(V),4),np.float32); c[:,:col.shape[1] if col.ndim>1 else 3]=col if col.ndim>1 else col[:,None]; a.data.foreach_set('color',c.ravel())
    me.validate(); return me
def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True); return bpy.context.scene
def mat(name='m',col=(.75,.72,.68),rough=.5,vcol=False,nrm=None,metal=0,emit=None,alpha=1):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; b.inputs['Alpha'].default_value=alpha
    if emit: b.inputs['Emission Color'].default_value=(*emit,1); b.inputs['Emission Strength'].default_value=1
    if vcol:
        a=nt.nodes.new('ShaderNodeVertexColor'); a.layer_name='Color'; x=nt.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; x.inputs[7].default_value=(*col,1); nt.links.new(a.outputs[0],x.inputs[6]); nt.links.new(x.outputs[2],b.inputs['Base Color'])
    if nrm:
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(nrm,check_existing=True); t.image.colorspace_settings.name='Non-Color'; k=nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(t.outputs[0],k.inputs[1]); nt.links.new(k.outputs[0],b.inputs['Normal'])
    return m
def sheet(items,path,yaws=(0,),cell=None,px=480,samples=16,sun=(55,-50),back=False,world=(.12,.13,.16),grid=0,persp=None,center=None,denoise=False,energy=3.5,pitch=0):
    """items: list of rows; each row is a list of mesh datablocks sharing one origin. yaws in deg: view from that azimuth (0 = front +z, 90 = from +x)."""
    sc=bpy.context.scene; col=sc.collection
    allv=np.concatenate([np.array([v.co for v in me.vertices]) for row in items for me in row]); 
    if cell is None:
        r=np.hypot(allv[:,0],allv[:,1]).max(); cell=(2*r*1.05,(allv[:,2].max()-min(0,allv[:,2].min()))*1.05)
    W,H=cell; z0=min(0,allv[:,2].min()) if center is None else center-H/2
    for i,row in enumerate(items):
        for j,y in enumerate(yaws):
            for me in row:
                o=bpy.data.objects.new('v',me); o.matrix_world=Matrix.Translation((j*W,0,-i*H))@Matrix.Rotation(math.radians(-y),4,'Z'); col.objects.link(o)
    if back:
        w=(1,1,1); 
    wd=bpy.data.worlds.new('w'); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes['Background'].inputs[0].default_value=(*world,1)
    if back: wd.node_tree.nodes['Background'].inputs[1].default_value=3
    if not back:
        l=bpy.data.lights.new('s','SUN'); l.energy=energy; l.angle=.03; lo=bpy.data.objects.new('s',l); lo.rotation_euler=(math.radians(sun[0]),0,math.radians(sun[1])); col.objects.link(lo)
    cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); col.objects.link(co); sc.camera=co
    nx,ny=len(yaws),len(items); cx=(nx-1)*W/2; cz=z0+H/2-(ny-1)*H/2
    cam.type='ORTHO'; co.location=(cx,-40*math.cos(math.radians(pitch)),cz+40*math.sin(math.radians(pitch))); co.rotation_euler=(math.pi/2-math.radians(pitch),0,0); cam.ortho_scale=max(nx*W,ny*H); cam.clip_end=200
    k=px/H; sc.render.resolution_x=int(nx*W*k); sc.render.resolution_y=int(ny*H*k)
    sc.render.engine='CYCLES'; sc.cycles.samples=samples; sc.cycles.use_denoising=denoise; sc.cycles.max_bounces=3; sc.view_settings.view_transform='Standard'
    sc.render.filepath=os.path.abspath(path); bpy.ops.render.render(write_still=True)
    if grid:
        from PIL import Image,ImageDraw; im=Image.open(path).convert('RGB'); d=ImageDraw.Draw(im)
        for i in range(ny):
            for j in range(nx):
                x0=(j+.5)*W*k; yb=(i+1)*H*k+z0*k
                for t in np.arange(-6,6,grid):
                    x=x0+t*k
                    if j*W*k<=x<(j+1)*W*k: d.line([(x,i*H*k),(x,(i+1)*H*k)],fill=(255,80,80) if abs(t)<1e-6 else (120,60,60)); d.text((x+1,i*H*k+1),'%.1f'%t,fill=(255,255,0))
                    y=yb-t*k
                    if i*H*k<=y<(i+1)*H*k: d.line([(j*W*k,y),((j+1)*W*k,y)],fill=(80,255,80) if abs(t)<1e-6 else (50,110,50)); d.text((j*W*k+1,y+1),'%.1f'%t,fill=(255,255,0))
        im.save(path)
