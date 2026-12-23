"""wx_walls.jpg / wx_ground.jpg: weathering masks in UV1 (lightmap) space, 2048 px. python3 m_wx.py [cast]     (cast: needed after every change of the model)
R = cavity (soot and dirt collect: 0 open .. 1 deep corner), G = drip (1 just below a ledge that lets rain water down, fading over about 1 m),
B = kind of piece: 0-.55 single stone (tint, .275 = neutral), .70 long moulding (upright joints), .85 ashlar wall, 1.0 painted window frame."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys,ctypes as C,numpy as np,cv2,os,subprocess
sys.path.insert(0,ROOT+'/build/tex')
from glb import load
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
H=ROOT+'/build/tex/'; OUT=os.environ.get('WX_OUT',ROOT+'/site/tex').rstrip('/')+'/'; W=2048; os.makedirs(OUT,exist_ok=True)        # WX_OUT=folder: masks for a model that is not in the page yet
L=C.CDLL(H+'libwx.so'); fp=C.POINTER(C.c_float); ip=C.POINTER(C.c_int); P_=lambda a:a.ctypes.data_as(fp)
M=load(ROOT+'/build/bake/arch_raw.glb'); rng=np.random.default_rng(5)
P=np.concatenate([m['POSITION'][m['I']].reshape(-1,9) for m in M]).astype(np.float32); N=np.concatenate([m['NORMAL'][m['I']].reshape(-1,9) for m in M]).astype(np.float32); U=np.concatenate([m['TEXCOORD_1'][m['I']].reshape(-1,6) for m in M]).astype(np.float32)
mat=np.concatenate([[m['mat']]*len(m['I']) for m in M]); gr=np.concatenate([[m['node']=='ground']*len(m['I']) for m in M]); print('triangles',len(P))
# ---- pieces: triangles joined by shared corner positions
q=np.round(P.reshape(-1,3)/4e-4).astype(np.int64); _,vid=np.unique(q,axis=0,return_inverse=True); vid=vid.reshape(-1,3); nt=len(P)
mi=np.unique(mat,return_inverse=True)[1]; key=vid+ (mi[:,None]*(vid.max()+1)); uq,key=np.unique(key,return_inverse=True); key=key.reshape(-1,3)
g=coo_matrix((np.ones(2*nt),(np.r_[key[:,0],key[:,1]],np.r_[key[:,1],key[:,2]])),shape=(len(uq),)*2); nc,lab=connected_components(g,directed=False); comp=lab[key[:,0]]
order=np.argsort(comp,kind='stable'); st=np.r_[0,np.flatnonzero(np.diff(comp[order]))+1,nt]; T=P.reshape(-1,3,3); print('pieces',nc)
glass=T[mat=='glass_window']; a=np.linspace(0,1,9); s=[]                                           # dense samples of all panes
for u in a:
    for v in a:
        if u+v<=1: s.append(glass[:,0]*(1-u-v)+glass[:,1]*u+glass[:,2]*v)
tree=cKDTree(np.concatenate(s)); kind=np.zeros(nt,np.float32); cnt={}
UV0=np.concatenate([m['TEXCOORD_0'][m['I']] for m in M])                                            # metres; u runs along the course
fn=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]); fn/=np.linalg.norm(fn,axis=1,keepdims=True)+1e-12
# faces that meet at less than 40 degrees belong to one face of a stone: this cuts long courses at their joints
E=np.sort(np.concatenate([vid[:,[0,1]],vid[:,[1,2]],vid[:,[2,0]]]),1); ek=E[:,0]*(vid.max()+1)+E[:,1]; oo=np.argsort(ek,kind='stable'); same=ek[oo][1:]==ek[oo][:-1]; fa=oo[:-1][same]%nt; fb=oo[1:][same]%nt
ok=(np.einsum('ij,ij->i',fn[fa],fn[fb])>.766)&(mi[fa]==mi[fb]); _,face=connected_components(coo_matrix((np.ones(ok.sum()),(fa[ok],fb[ok])),shape=(nt,nt)),directed=False)
size=lambda ix:(lambda v:(float(np.hypot(*(v.max(0)-v.min(0))[[0,2]])),float((v.max(0)-v.min(0))[1])))(T[ix].reshape(-1,3))
for i in range(len(st)-1):
    ix=order[st[i]:st[i+1]]; m=mat[ix[0]]; wid,hei=size(ix)
    if m not in('stone_light','stone_grey','granite','wood_white','marble'): kind[ix]=.275; continue
    k=None
    if m in('stone_light','wood_white') and wid<9 and len(ix)<900:
        d,_=tree.query(T[ix].reshape(-1,3),distance_upper_bound=.16)
        if d.max()<.155 and np.median(d)<.085: k='frame'
    if k is None and wid<=2.6: k='stone'
    if k: kind[ix]=1. if k=='frame' else np.clip(rng.normal(.275,.10),.03,.52); cnt[(str(m),k)]=cnt.get((str(m),k),0)+1; continue
    f=face[ix]; o2=np.argsort(f,kind='stable'); cut=np.r_[0,np.flatnonzero(np.diff(f[o2]))+1,len(ix)]; tint={}
    for c in range(len(cut)-1):
        jx=ix[o2[cut[c]:cut[c+1]]]; w2,h2=size(jx); k='ashlar' if w2>2.6 and h2>.55 else 'long' if w2>2.6 else 'cut'
        if k=='cut':
            u0=UV0[jx][...,0]; q_=int(round(float(u0.min()+u0.max())*.5/.35)); kind[jx]=tint.setdefault(q_,np.clip(rng.normal(.275,.10),.03,.52))
        else: kind[jx]={'ashlar':.85,'long':.70}[k]
        cnt[(str(m),k)]=cnt.get((str(m),k),0)+1
print(cnt)
if 'cast' in sys.argv or not os.path.exists(H+'wx_walls.npy'):
    L.wx_build(nt,P_(P))
    for name,sel in (('walls',~gr),('ground',gr)):
        p,n,u=[np.ascontiguousarray(z[sel]) for z in (P,N,U)]; tri=np.empty((W,W),np.int32); ba=np.empty((W,W,2),np.float32); L.wx_raster(len(p),P_(u),W,tri.ctypes.data_as(ip),P_(ba))
        o=[np.empty((W,W),np.float32) for _ in range(3)]; L.wx_masks(P_(p),P_(n),W,tri.ctypes.data_as(ip),P_(ba),24,C.c_float(.42),*[P_(z) for z in o]); np.save(H+f'wx_{name}.npy',np.stack(o,-1).astype(np.float16)); np.save(H+f'wx_{name}_tri.npy',tri); print(name,'covered',(tri>=0).mean())
from tl import jpg
for name,sel in (('walls',~gr),('ground',gr)):
    o=np.load(H+f'wx_{name}.npy').astype(np.float32); tri=np.load(H+f'wx_{name}_tri.npy'); k=kind[sel][np.maximum(tri,0)]; ok=(tri>=0)
    cav=np.clip((o[...,0]-.04)*1.75,0,1)**.85; dr=np.clip(o[...,1]*(1-.35*o[...,2]),0,1); im=np.stack([cav,dr,k],-1).astype(np.float32); im[~ok]=0
    # soften the ray noise inside the islands only
    w=ok.astype(np.float32); G=lambda z,s:cv2.GaussianBlur(z,(0,0),s); sm=G(im*w[...,None],.8)/np.maximum(G(w,.8),1e-3)[...,None]; im[...,:2]=np.where(ok[...,None],sm[...,:2],0)
    for _ in range(7):                                                                            # bleed outwards
        w2=cv2.dilate(w,np.ones((3,3))); s_=cv2.blur(im*w[...,None],(3,3)); n_=cv2.blur(w,(3,3)); f=(w==0)&(w2>0); im[f]=(s_/np.maximum(n_,1e-6)[...,None])[f]; w=w2
    im[w==0]=(.15,.1,.275)
    cv2.imwrite(H+f'prev/wx_{name}.png',(im[...,::-1]*255).astype(np.uint8)); jpg(OUT+f'wx_{name}.jpg',im[...,::-1]*255,76); print(name,'KB',os.path.getsize(OUT+f'wx_{name}.jpg')//1024,'mean',im[ok].mean(0))
