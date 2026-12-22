#!/usr/bin/env python3
"""Széchenyi props -> site/assets/props.glb + site/assets/statues/*.jpg. Run: python3 props.py [--only name,name] [--maps]
Statues: intact scans of the Three D Scans project (own UVs, normal and AO maps) on sculpted rocks."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, math, time, json, numpy as np, bpy
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import scans, hard, yard, rocks, view
from vol import *
OUT=ROOT+'/site/assets/'; HERE=os.path.dirname(os.path.abspath(__file__)); os.makedirs(OUT+'statues',exist_ok=True)

# ------------------------------------------------------------------ helpers
def decimate(V,F,target,UV=None):
    if len(F)<=target: return (V,F,UV)
    me=view.np2me('d',V,F,uv=UV); o=bpy.data.objects.new('d',me); bpy.context.scene.collection.objects.link(o)
    md=o.modifiers.new('d','DECIMATE'); md.ratio=target/len(F); md.use_collapse_triangulate=True
    e=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); e.calc_loop_triangles()
    b=np.array([v.co for v in e.vertices]); V2=np.stack([b[:,0],b[:,2],-b[:,1]],1); F2=np.array([t.vertices for t in e.loop_triangles]); U2=None
    if UV is not None:
        L=np.array([t.loops for t in e.loop_triangles]); u=np.empty(len(e.loops)*2,np.float32); e.uv_layers[0].data.foreach_get('uv',u); U2=u.reshape(-1,2)[L]
    bpy.data.objects.remove(o,do_unlink=True); bpy.data.meshes.remove(me); return V2,F2,U2
def boxuv(V,F):
    T=V[F]; n=np.abs(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])); k=n.argmax(1); ax=np.array([[2,1],[0,2],[0,1]])[k]
    return np.stack([np.take_along_axis(T[:,i],ax,1) for i in range(3)],1)
PARTS={}
def emit(name,parts,angle=None,aoargs=None,normals=None):
    """parts: list of (V,F,UV,mat or array,COL or None). Computes AO vertex colours and builds the object"""
    V=[];F=[];U=[];M=[];C=[];n=0
    for v,f,u,m,c in parts:
        V.append(v);F.append(np.asarray(f)+n);U.append(u);M+=[m]*len(f) if isinstance(m,str) else list(m);C.append(np.ones((len(v),3)) if c is None else c);n+=len(v)
    V=np.concatenate(V);F=np.concatenate(F);U=np.concatenate(U);C=np.concatenate(C)
    if aoargs is not None:
        nr,maxd,ground=aoargs; a=ao(V,vnormals(V,F),V,F,nr,maxd,ground); C=C*np.clip(a*1.06,.08,1)[:,None]
    names=sorted(set(M)); me=view.np2me(name,V,F,col=C,uv=U)
    for q in names: me.materials.append(bpy.data.materials.get(q) or bpy.data.materials.new(q))
    ix={q:i for i,q in enumerate(names)}; me.polygons.foreach_set('material_index',np.array([ix[q] for q in M],np.int32))
    if angle: me.set_sharp_from_angle(angle=math.radians(angle))
    if normals is not None: me.normals_split_custom_set_from_vertices(np.stack([normals[:,0],-normals[:,2],normals[:,1]],1))
    o=bpy.data.objects.new(name,me); bpy.context.scene.collection.objects.link(o)
    lo,hi=V.min(0),V.max(0); PARTS[name]=dict(tris=int(len(F)),min=lo.round(3).tolist(),max=hi.round(3).tolist(),materials=names); print('%-16s %6d tris  bb %s %s  %s'%(name,len(F),lo.round(2),hi.round(2),names),flush=True)

# ------------------------------------------------------------------ statues
def scan(n,H,y0=0,yaw=0,mirror=False,x=0,z=0):
    V,F,U=scans.load(n,H)
    if mirror: V=V*[-1,1,1]; F=F[:,::-1]; U=U[:,::-1]
    return V@rot('y',yaw).T+[x,y0,z],F,U
def group(name,sc,rk,box,h,rtris,stris,mat):
    """scan (V,F,U) + rock field: hides buried scan faces, decimates both, bakes contact shadow into COLOR_0"""
    V,F,U=sc; d=rk(V); keep=(d[F]>-.012).any(1); F=F[keep];U=U[keep]; ix,inv=np.unique(F,return_inverse=True); V=V[ix];F=inv.reshape(-1,3)
    V,F,U=decimate(V,F,stris,U)
    RV,RF,_=polygonise(rk,*box,h); RV,RF=biggest(RV,RF,minfrac=.02); RV,RF,_=decimate(RV,RF,rtris)
    AV=np.concatenate([V,RV]);AF=np.concatenate([F,RF+len(V)]); N=vnormals(V,F); a=ao(V,N,AV,AF,64,.8,True)/np.maximum(ao(V,N,V,F,64,.8,False),.15); c=np.clip(a,.25,1)[:,None]*np.ones(3)
    r=ao(RV,vnormals(RV,RF),AV,AF,96,.7,True); cav=np.clip(r*1.08,.06,1)[:,None]*np.ones(3)
    emit(name,[(V,F,U,mat,c),(RV,RF,boxuv(RV,RF),'marble',cav)])
def statues():
    # Leda with the swan after the visitor's photos (sculpted, see leda.py)
    import leda; V,F,U=leda.final(decimate,OUT+'statues/'); g=ao(V,vnormals(V,F),V,F,48,.9,True)/np.maximum(ao(V,vnormals(V,F),V,F,48,.9,False),.15)
    emit('statue_thermal',[(V,F,U,'marble_leda',np.clip(g,.3,1)[:,None]*np.ones(3))])
    E=lambda c,r,R=None:(lambda P:ellipsoid(P,c,r,R))
    # Penelope: seated, 1.9 m on a low rock
    s=scan('Penelope',1.9,.20)
    rk=rocks.rock([lambda P:box(P,(0,.10,0),(.64,.17,.43),r=.08),E((-.42,.08,.30),(.36,.20,.28)),E((.50,.10,.22),(.30,.26,.32)),E((.45,.12,-.25),(.32,.30,.28)),E((-.45,.10,-.22),(.36,.22,.27))],11,.045,3.6,.08)
    group('statue_leisure',s,rk,([-.95,-.02,-.75],[.95,.6,.75]),.018,3900,21000,'marble_penelope')
    # Venus group: Nymph 2.5 m on a wave-like rock, breaking waves on both sides
    s=scan('Nymph',2.5,.90,z=-.02)
    rk=rocks.rock([lambda P:cone(P,(0,.35,-.05),(0,.42,-.05),.74,.70)*.96,lambda P:box(P,(0,.46,-.02),(.66,.50,.62),r=.14),E((-1.0,.10,.05),(.78,.46,.62)),E((1.02,.08,.0),(.80,.42,.60)),E((.55,.35,.42),(.55,.42,.36)),E((-.5,.25,.50),(.62,.36,.34))],23,.055,2.4,.10,
        waves=[lambda P:rocks.crest(P,(-1.02,.62,.18),.40,.26,.05,-60,205,-.05,.10,10),lambda P:rocks.crest(P,(-.80,.42,-.30),.34,.24,.07,-50,190,0,-.08,9),lambda P:rocks.crest(P*[-1,1,1],(-1.08,.50,.10),.36,.25,.05,-60,215,.0,.12,10),lambda P:rocks.crest(P*[-1,1,1],(-.86,.74,-.28),.30,.20,.05,-60,200,.0,-.06,9)])
    group('venus_group',s,rk,([-1.95,-.02,-.95],[1.95,1.5,1.0]),.026,8800,16000,'marble_nymph')
    # Hermes on rocks (left of Venus)
    s=scan('Hermes',1.62,.30,yaw=0,x=.12)
    rk=rocks.rock([lambda P:box(P,(.12,.16,0),(.55,.24,.40),r=.08),E((-.85,.08,.05),(.62,.42,.52)),E((1.0,.06,.0),(.52,.36,.50)),E((.2,.1,.35),(.8,.26,.28))],37,.05,2.9,.09,
        waves=[lambda P:rocks.crest(P,(-.98,.50,.05),.34,.22,.05,-55,215,-.06,.12,10),lambda P:rocks.crest(P*[-1,1,1],(-1.10,.36,-.05),.26,.18,.05,-55,205,.04,-.08,9),lambda P:rocks.crest(P,(-.62,.30,.34),.22,.15,.04,-50,190,0,.05,8)])
    group('triton_group_l',s,rk,([-1.6,-.02,-.75],[1.65,1.25,.8]),.022,7400,17500,'marble_hermes')
    # Penelope mirrored on different rocks (right of Venus)
    s=scan('Penelope',1.62,.30,yaw=18,mirror=True,x=-.10)
    rk=rocks.rock([lambda P:box(P,(-.10,.14,0),(.60,.24,.42),R=rot('y',18),r=.08),E((.92,.12,-.02),(.60,.50,.50)),E((-1.0,.05,.05),(.58,.34,.50)),E((.75,.46,-.12),(.34,.36,.30)),E((-.35,.08,.38),(.7,.24,.28))],53,.055,3.2,.085,
        waves=[lambda P:rocks.crest(P*[-1,1,1],(-1.02,.44,.16),.32,.20,.045,-60,215,.0,.10,10),lambda P:rocks.crest(P,(-1.02,.34,.0),.27,.19,.05,-55,210,-.02,.10,9)])
    group('triton_group_r',s,rk,([-1.65,-.02,-.75],[1.6,1.25,.8]),.022,7400,17500,'marble_penelope')
def maps():
    from PIL import Image; Image.MAX_IMAGE_PIXELS=None
    for n,px in (('Nymph',2048),('Penelope',1024),('Hermes',1024)):
        a=np.asarray(Image.open(scans.B+scans.FILES[n]+'_normals.png').convert('RGB'),np.float32)/127.5-1; k=a.shape[0]//px
        if k>1: a=a.reshape(px,k,px,k,3).mean((1,3))
        a/=np.maximum(np.linalg.norm(a,axis=2,keepdims=True),1e-6); Image.fromarray(np.clip((a+1)*127.5+.5,0,255).astype(np.uint8)).save(OUT+'statues/%s_normal.jpg'%n.lower(),quality=90,subsampling=0,optimize=True)
        Image.open(scans.B+scans.FILES[n]+'_occlusion.png').convert('L').resize((px,px),Image.LANCZOS).save(OUT+'statues/%s_ao.jpg'%n.lower(),quality=86,optimize=True)
# ------------------------------------------------------------------ everything
def hardprops():
    for n,ang,a in (('lamp',38,(48,.35,True)),('urn',40,(64,.45,True)),('fence_bar_unit',38,(24,.2,True)),('fence_post',38,(24,.2,True)),('railing_arc',38,(24,.2,True)),('oleander',60,(40,.35,True)),('handrail',40,None),('pavilion',35,(48,.8,True)),('flood_ground',35,(48,.25,True)),('bench',35,(48,.4,True)),('robe_rack',50,(40,.30,True)),('bench_towels',40,(48,.3,True)),('conifer',45,(32,.35,True)),('tree_bare',50,None),('wall_lantern',40,(40,.12,False)),('slippers',40,(48,.1,True)),('towel',40,(48,.1,True))):
        emit(n,[getattr(hard if hasattr(hard,n) else yard,n)().get()],ang,a)
def export():
    p=OUT+'props.glb'; tmp=HERE+'/cache/props_tmp.glb'; bpy.ops.export_scene.gltf(filepath=tmp,export_format='GLB',export_yup=True,export_apply=False,export_texcoords=True,export_normals=True,export_tangents=False,export_materials='EXPORT',export_image_format='NONE',export_vertex_color='ACTIVE',export_all_vertex_colors=False,export_animations=False,export_skins=False,export_morph=False)
    import shutil; shutil.copy(tmp,HERE+'/cache/props_check.glb'); shutil.copy(tmp,OUT+'.props_new.glb'); os.replace(OUT+'.props_new.glb',p)      # atomic
    json.dump(PARTS,open(HERE+'/props_info.json','w'),indent=1); print('wrote',p,os.path.getsize(p)//1024,'kB')
if __name__=='__main__':
    t=time.time(); only=sys.argv[sys.argv.index('--only')+1].split(',') if '--only' in sys.argv else None
    for n in ('Athena','Nymph','Penelope','Hermes'): scans.load(n)     # fills the cache; must happen before the scene is built
    view.scene()
    if not only or 'statues' in only: statues()
    if not only or 'hard' in only: hardprops()
    if not only or 'bathers' in only:
        try: import bathers; bathers.run(emit,decimate,boxuv)
        except ModuleNotFoundError: print('no bathers yet')
    if '--maps' in sys.argv or not os.path.exists(OUT+'statues/athena_normal.jpg'): maps()
    if not only: export()
    else: bpy.ops.wm.save_as_mainfile(filepath=HERE+'/cache/part.blend')
    print('%.0f s'%(time.time()-t))
