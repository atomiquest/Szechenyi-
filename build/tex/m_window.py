"""window_atlas.jpg: 8 interiors rendered with Cycles (4 x 2 cells of 256 px), then seen through rolled old glass. python3 m_window.py [render] """
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, math, random
HERE=ROOT+'/build/tex'; W=HERE+'/win'; os.makedirs(W,exist_ok=True)
def render():
    import bpy, bmesh
    from mathutils import Vector
    def mat(name,col,rough=.6,em=None,st=0,trans=0,tex=None):
        m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough
        if em: b.inputs['Emission Color'].default_value=(*em,1); b.inputs['Emission Strength'].default_value=st
        if tex:   # tiles
            n=m.node_tree; t=n.nodes.new('ShaderNodeTexBrick'); t.inputs['Color1'].default_value=(*tex[0],1); t.inputs['Color2'].default_value=(*tex[1],1); t.inputs['Mortar'].default_value=(.25,.24,.22,1); t.inputs['Scale'].default_value=tex[2]; t.offset=0; t.inputs['Brick Width'].default_value=.5; t.inputs['Row Height'].default_value=.5; t.inputs['Mortar Size'].default_value=.012
            c=n.nodes.new('ShaderNodeTexCoord'); n.links.new(c.outputs['UV'],t.inputs['Vector']); n.links.new(t.outputs['Color'],b.inputs['Base Color'])
        if trans:
            n=m.node_tree; o=n.nodes['Material Output']; mx=n.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value=trans; tr=n.nodes.new('ShaderNodeBsdfTranslucent'); tr.inputs[0].default_value=(*col,1); n.links.new(b.outputs[0],mx.inputs[1]); n.links.new(tr.outputs[0],mx.inputs[2]); n.links.new(mx.outputs[0],o.inputs[0])
        return m
    def box(c,s,m,rot=0):
        bpy.ops.mesh.primitive_cube_add(size=1,location=c,rotation=(0,0,rot)); o=bpy.context.object; o.scale=s; o.data.materials.append(m); return o
    def quad(p,m,uv=None):
        me=bpy.data.meshes.new('q'); me.from_pydata(p,[],[(0,1,2,3)]); u=me.uv_layers.new(); a=(Vector(p[1])-Vector(p[0])).length; b=(Vector(p[3])-Vector(p[0])).length
        for i,t in enumerate(((0,0),(a,0),(a,b),(0,b))): u.data[i].uv=t
        o=bpy.data.objects.new('q',me); bpy.context.collection.objects.link(o); me.materials.append(m); return o
    def sph(c,r,m): bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=c,segments=24,ring_count=12); bpy.context.object.data.materials.append(m); bpy.ops.object.shade_smooth()
    def cyl(c,r,h,m): bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=h,location=c,vertices=24); bpy.context.object.data.materials.append(m); bpy.ops.object.shade_smooth()
    def room(w,d,h,wall,floor,ceil):   # y: 0 at the window .. d at the back
        a=w/2; quad([(-a,0,0),(a,0,0),(a,d,0),(-a,d,0)],floor); quad([(-a,0,h),(a,0,h),(a,d,h),(-a,d,h)],ceil); quad([(-a,d,0),(a,d,0),(a,d,h),(-a,d,h)],wall); quad([(-a,0,0),(-a,d,0),(-a,d,h),(-a,0,h)],wall); quad([(a,0,0),(a,d,0),(a,d,h),(a,0,h)],wall)
    def curtain(x0,x1,y,z0,z1,m,folds,amp,seed,gather=0):
        r=random.Random(seed); n=160; k=12; ph=[r.random()*6.28 for _ in range(4)]; v=[];f=[]
        for j in range(k+1):
            t=j/k; z=z1+(z0-z1)*t; g=1-gather*math.sin(min(t*1.5,1)*math.pi/2)
            for i in range(n+1):
                s=i/n; x=x0+(x1-x0)*s*g; a=s*folds*6.283; v.append((x,y+amp*(math.sin(a+.6*math.sin(a*.37+ph[0])+t*.4)+.35*math.sin(a*2.1+ph[1]))*(.6+.4*t),z))
        for j in range(k):
            for i in range(n): p=j*(n+1)+i; f.append((p,p+1,p+n+2,p+n+1))
        me=bpy.data.meshes.new('c'); me.from_pydata(v,[],f); o=bpy.data.objects.new('c',me); bpy.context.collection.objects.link(o); me.materials.append(m)
        for p in me.polygons: p.use_smooth=True
    def lamp(c,col,p,size=.2):
        l=bpy.data.lights.new('l','POINT'); l.color=col; l.energy=p; l.shadow_soft_size=size; o=bpy.data.objects.new('l',l); o.location=c; bpy.context.collection.objects.link(o)
    def arch(y,w,h,r,m,t=.3,W=6,H=5):  # wall with an arched opening
        import bmesh; n=24; pts=[(-w/2,0)]+[(-w/2,h-r)]+[(r*math.cos(math.pi-math.pi*i/n)*w/2/r,h-r+r*math.sin(math.pi*i/n)) for i in range(1,n)]+[(w/2,h-r),(w/2,0)]
        v=[];f=[]
        for i,(x,z) in enumerate(pts): v+= [(x,y,z),(x,y+t,z)]
        for i in range(len(pts)-1): f.append((2*i,2*i+2,2*i+3,2*i+1))
        b=len(v); v+=[(-W/2,y,0),(-W/2,y,H),(W/2,y,H),(W/2,y,0)]
        up=[i for i,p in enumerate(pts)]; m0=len(pts)//2
        f.append([b,b+1]+[2*i for i in range(m0,-1,-1)]); f.append([b+1,b+2]+[2*i for i in range(len(pts)-1,m0-1,-1)][::1] if 0 else [b+2,b+3]+[2*i for i in range(len(pts)-1,m0-1,-1)]); f.append((b+1,b+2,2*m0))
        me=bpy.data.meshes.new('a'); me.from_pydata(v,[],f); o=bpy.data.objects.new('a',me); bpy.context.collection.objects.link(o); me.materials.append(m)
    warm=(1,.62,.28); warm2=(1,.72,.42); cool=(.80,.92,1)
    def sc(i):
        bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.samples=96; s.cycles.use_denoising=False; s.cycles.max_bounces=6; s.render.resolution_x=s.render.resolution_y=320; s.render.threads_mode='FIXED'; s.render.threads=2; s.view_settings.view_transform='Standard'
        w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.006,.008,.014,1)
        cam=bpy.data.cameras.new('c'); co=bpy.data.objects.new('c',cam); s.collection.objects.link(co); s.camera=co; co.location=(.25,-3.2,1.1); co.rotation_euler=(math.radians(97),0,math.radians(3)); cam.lens=36*3.2/2.35/1.0; cam.sensor_width=36
        cream=mat('cream',(.62,.50,.30)); white=mat('w',(.7,.68,.62)); wood=mat('wood',(.16,.07,.028),.35); dark=mat('d',(.05,.045,.04)); par=mat('par',(.30,.17,.07),.3)
        globe=mat('g',(1,1,1),.4,warm2,9); gcool=mat('gc',(1,1,1),.4,cool,7); net=mat('net',(.80,.72,.58),.9,trans=.6); red=mat('red',(.42,.07,.035),.9,trans=.45); ochre=mat('och',(.55,.30,.08),.9,trans=.5); leaf=mat('leaf',(.05,.10,.03))
        if i==0:   # salon with a chandelier
            room(5,5,4,cream,par,white); box((0,4.95,3.3),(5,.12,.18),white); box((-1.2,4.9,1.6),(1.1,.08,1.7),wood); box((1.3,4.9,2.0),(1.2,.06,1.5),mat('pic',(.10,.07,.05),.2)); 
            for a in range(6): t=a*1.047; sph((.45*math.cos(t)-.1,2.6+.45*math.sin(t),2.75),.085,globe)
            cyl((-.1,2.6,3.3),.02,1.2,wood); lamp((-.1,2.6,2.5),warm,95); box((.9,3.8,.45),(1.4,.7,.9),wood)
        if i==1:   # heavy curtains, a gap of light
            room(4,4,4,cream,par,white); curtain(-1.7,-.15,.35,0,3.6,ochre,9,.07,1,.28); curtain(1.7,.55,.35,0,3.6,ochre,8,.07,2,.22); lamp((.2,2.4,2.9),warm,120); sph((.2,2.4,2.7),.16,globe); box((.6,3.9,1.2),(.9,.08,2.4),wood)
        if i==2:   # unlit room, light from an open door
            room(5,6,4,mat('gr',(.30,.26,.20)),dark,white); box((.8,5.9,1.1),(.95,.05,2.2),mat('door',(1,.8,.5),.6,warm,1.5)); lamp((.8,5.3,1.7),warm,9); box((-1,3,.5),(1.8,.8,1),dark); box((-1.5,4.8,1.2),(1.1,.5,2.4),dark)
        if i==3:   # tiled thermal hall
            ti=mat('t',(1,1,1),.15,tex=((.55,.66,.60),(.62,.70,.62),1.8)); fl=mat('f',(1,1,1),.12,tex=((.45,.33,.17),(.50,.40,.24),2.2)); room(7,11,5,ti,fl,white)
            for y in (3.2,6.4): arch(y,2.6,3.5,1.3,ti,.45,7,5)
            for y in (1.6,4.9,8.6): 
                for x in (-1.9,1.9): sph((x,y,3.3),.17,globe); lamp((x,y,2.9),warm2,60)
            quad([(-1.4,4,.02),(1.4,4,.02),(1.4,10,.02),(-1.4,10,.02)],mat('wat',(.10,.42,.40),.03,(.10,.55,.50),.35))
        if i==4:   # vaulted corridor with a row of lamps
            room(3.2,16,3.8,cream,mat('ff',(.35,.30,.24),.15),white)
            for k in range(6): arch(1.0+2.5*k,2.4,3.3,1.2,white,.25,3.4,3.9); sph((0,2.2+2.5*k,3.05),.13,globe); lamp((0,2.2+2.5*k,2.75),warm2,38)
            box((-1.55,5,1.05),(.08,.9,2.1),wood); box((1.55,8,1.05),(.08,.9,2.1),wood)
        if i==5:   # net curtain, glow and a plant on the sill
            room(4,4,4,cream,par,white); curtain(-1.8,1.8,.45,.0,3.8,net,17,.045,5); lamp((-.5,1.9,2.7),warm,85); sph((-.5,1.9,2.5),.2,globe)
            r=random.Random(4); cyl((.55,.15,.55),.13,.24,mat('pot',(.30,.12,.05)))
            for k in range(46): a=r.random()*6.28; q=r.uniform(.05,.38); bpy.ops.mesh.primitive_uv_sphere_add(radius=.09,location=(.55+q*math.cos(a),.15+.3*q*math.sin(a),.75+r.uniform(0,.5)),segments=8,ring_count=6,scale=(1,.3,.45),rotation=(r.random()*3,r.random()*3,r.random()*3)); bpy.context.object.data.materials.append(leaf)
        if i==6:   # changing cabins under cooler light
            room(5,7,3.6,mat('bw',(.52,.58,.56)),mat('ff',(1,1,1),.15,tex=((.40,.42,.40),(.12,.13,.13),2.2)),white)
            for x in (-1,1):
                for k in range(6): box((x*1.75,1.0+k*1.05,1.1),(.9,1.0,2.2),mat('cb',(.62,.60,.50),.4)); box((x*1.29,1.0+k*1.05,1.05),(.03,.72,1.9),mat('cd',(.10,.22,.24),.35))
            for k in range(3): sph((0,1.5+2.1*k,3.2),.16,gcool); lamp((0,1.5+2.1*k,2.9),(.95,.95,.85),42)
        if i==7:   # reading lamp in a dark office
            room(4.5,4.5,3.8,mat('gn',(.22,.25,.17)),par,white); box((-.3,2.6,.72),(1.7,.8,.07),wood); box((-.9,2.6,.36),(.1,.7,.7),wood); box((.4,2.6,.36),(.1,.7,.7),wood)
            bpy.ops.mesh.primitive_cone_add(radius1=.24,radius2=.13,depth=.24,location=(-.55,2.5,1.28)); bpy.context.object.data.materials.append(mat('sh',(.7,.5,.25),.8,(1,.55,.2),2.2)); cyl((-.55,2.5,.95),.025,.42,dark); lamp((-.55,2.5,1.12),warm,14,.05); lamp((-.55,2.5,1.45),warm,10,.05); box((1.2,4.2,1.1),(1.2,.4,2.2),wood); curtain(-2.0,-1.35,.3,0,3.7,red,5,.06,8)
        s.render.image_settings.file_format='OPEN_EXR'; s.render.filepath=f'{W}/c{i}.exr'; bpy.ops.render.render(write_still=True)
    for i in range(8): sc(i)
def compose():
    sys.path.insert(0,HERE)
    import numpy as np
    from tl import cv2, spec, blur, l2s, OUT, ss, dither, jpg, HERE as _
    atlas=np.zeros((512,1024,3),np.float32); S=320; tgt=[.30,.26,.045,.30,.32,.34,.24,.075]
    for i in range(8):
        a=np.load(f'{W}/c{i}.npy')   # made by exr2npy.py
        a=np.minimum(np.asarray(a,np.float32),6)
        a=cv2.GaussianBlur(a,(0,0),2.2); g=cv2.GaussianBlur(a,(0,0),14); a=a*.80+g*.26                                   # defocus and glare in the dusty pane
        wx=cv2.resize(spec(256,3.0,2,26,seed=i*3+1),(S,S),interpolation=cv2.INTER_CUBIC)*1.4; wy=cv2.resize(spec(256,3.0,2,26,ax=1,ay=1.8,seed=i*3+2),(S,S),interpolation=cv2.INTER_CUBIC)*1.2   # ripples of drawn glass
        jj,ii=np.mgrid[0:S,0:S].astype(np.float32); a=cv2.remap(a,ii+wx,jj+wy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
        a=(a/a.mean())**1.18; a*=tgt[i]/a.mean()*.74; a=1.08*a/(1+.42*a)                                                                       # soft shoulder instead of clipped lamps
        c=cv2.resize(a,(256,256),interpolation=cv2.INTER_AREA); d=cv2.resize(spec(256,1.6,3,120,seed=i+60),(256,256)); mist=ss(150,256,np.mgrid[0:256,0:256][0]+14*spec(256,2.2,2,40,seed=i+70))
        c=c*(1+.035*d)[...,None]; m=cv2.GaussianBlur(c,(0,0),20); c=c*(1-.45*mist[...,None])+m*.45*mist[...,None]             # breath of condensation at the bottom
        r,q=divmod(i,4); atlas[r*256:r*256+256,q*256:q*256+256]=c
    jpg(OUT+'/window_atlas.jpg',dither(l2s(atlas)[...,::-1]*255),92); jpg(HERE+'/prev/window.png',l2s(atlas)[...,::-1]*255); print('mean',atlas.mean((0,1)))
if __name__=='__main__':
    if 'render' in sys.argv or not os.path.exists(W+'/c7.exr'): render(); os.system('python3 '+HERE+'/exr2npy.py')
    compose()
