"""Posed stone bodies for the sculptor: MakeHuman base mesh (CC0) -> pose with the rig -> closed surface -> distance grid.
Space of the results: the sculpture's own metres (y up, front +z). Used by venus.py and bather2.py."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import sys, os, numpy as np
sys.path.insert(0,ROOT+'/build/people')
import mh
from rigpose import Pose,E_,Ro
from vol import mesh_grid,sample,Grid,signed_volume,smooth as laplace
_R=[None]
def rig():
    if _R[0] is None: _R[0]=mh.Rig()
    return _R[0]
def child_macro(age='baby',weight=.6,muscle=.5,gender=1.):
    """macro sliders for babies and children (mh.macro only covers adults). age: 'baby' (1 year), 'child' (12 years) or a mix (0..1)"""
    mix={'baby':1.} if age=='baby' else {'child':1.} if age=='child' else {'baby':1-age,'child':age}; W=mh.tri(weight,'minweight','averageweight','maxweight'); M=mh.tri(muscle,'minmuscle','averagemuscle','maxmuscle'); out={}
    for a,aw in mix.items():
        for g,gw in (('male',gender),('female',1-gender)):
            if aw*gw<=0: continue
            out['macrodetails/caucasian-%s-%s'%(g,a)]=aw*gw
            for m,mw in M.items():
                for w,ww in W.items():
                    if mw*ww>0: out['macrodetails/universal-%s-%s-%s-%s'%(g,a,m,w)]=aw*gw*mw*ww
    return out
def quads():
    B=mh.load_base(); return B['f'][B['g']=='body']
def catmull(V,Q):
    """one Catmull-Clark step for a closed quad mesh"""
    n=len(V); fp=V[Q].mean(1); e=np.sort(np.stack([Q,np.roll(Q,-1,1)],2).reshape(-1,2),1); E,inv,cnt=np.unique(e,axis=0,return_inverse=True,return_counts=True); inv=inv.reshape(-1,4); m=len(E)
    s=np.zeros((m,3)); np.add.at(s,inv.ravel(),np.repeat(fp,4,0)); ep=(V[E[:,0]]+V[E[:,1]]+s)/4; mid=(V[E[:,0]]+V[E[:,1]])/2
    F_=np.zeros((n,3));R_=np.zeros((n,3));k=np.zeros(n); np.add.at(F_,Q.ravel(),np.repeat(fp,4,0)); np.add.at(k,Q.ravel(),1); ke=np.zeros(n)
    for i in (0,1): np.add.at(R_,E[:,i],mid); np.add.at(ke,E[:,i],1)
    use=k>0; k=np.maximum(k,1); ke=np.maximum(ke,1); vp=np.where(use[:,None],(F_/k[:,None]+2*R_/ke[:,None]+(k-3)[:,None]*V)/k[:,None],V)
    a=np.arange(len(Q))+n+m; q=[np.stack([Q[:,i],n+inv[:,i],a,n+inv[:,i-1]],1) for i in range(4)]; return np.concatenate([vp,ep,fp]),np.concatenate(q)
def tris(Q): return np.concatenate([Q[:,[0,1,2]],Q[:,[0,2,3]]])
class Body:
    """w: morph weights, pose(P): sets the joints in human metres, S: scale to the statue, o: where the human origin lies in the sculpture"""
    def __init__(s,w,pose,S=1.,o=(0,0,0),dq=.65,mirror=False):
        s.V0=mh.morph(w); s.P=Pose(rig(),s.V0); s.S=S; s.o=np.asarray(o,float); s.to=lambda g:(np.asarray(g,float)-s.o)/S; pose(s.P,s); s.P.solve(); V=s.P.skin(s.V0,rig().W,dq)*S+s.o; s.V=V; s.H=s.V0[:mh.NB,1].max(); B=mh.load_base()
        s.eyes=[]
        for n in ('helper-l-eye','helper-r-eye'):
            i=np.unique(B['f'][B['g']==n]); q=V[i]; lo=s.V0[i]; c=q.mean(0); r=np.linalg.norm(q-c,axis=1).max(); s.eyes.append((c,r))
    def J(s,n): i=s.P.ix[n]; return s.P.p[i]*s.S+s.o            # posed joint in the sculpture
    def T(s,n): i=s.P.ix[n]; return (s.P.R[i].apply(s.P.t[i]-s.P.h[i])+s.P.p[i])*s.S+s.o
    def R(s,n): return s.P.R[s.P.ix[n]].as_matrix()
    def at(s,n,p):
        """a point given in rest pose metres, carried rigidly by bone n"""
        i=s.P.ix[n]; return (s.P.R[i].apply(np.asarray(p,float)-s.P.h[i])+s.P.p[i])*s.S+s.o
    def mesh(s,sub=1):
        V,Q=s.V[:mh.NB+0],quads(); 
        for _ in range(sub): V,Q=catmull(V,Q)
        F=tris(Q); u,inv=np.unique(F,return_inverse=True); V=V[u]; F=inv.reshape(-1,3); return V,(F if signed_volume(V,F)>0 else F[:,::-1])
    def grid(s,h=.007,band=.06,blur=.6,keep=None):
        from scipy.ndimage import gaussian_filter
        V,F=s.mesh(1)
        if keep is not None: k=keep(V)[F].any(1); F=F[k]; u,inv=np.unique(F,return_inverse=True); V=V[u];F=inv.reshape(-1,3)
        g=mesh_grid(V,F,h,band)
        if blur: g.D=gaussian_filter(g.D,blur)
        s.g=g; return g
    def region(s,drop=('head',)):
        """vertices of the base mesh that belong to 'head' (above the chin line) or 'arms'"""
        V=s.V0[:mh.NB]; W=rig().W[:mh.NB]; m=np.zeros(len(V),bool); ix=rig().ix
        if 'head' in drop: q=[i for n,i in ix.items() if n in('head','neck03','jaw') or 'eye' in n or 'oris' in n or 'levator' in n or 'special' in n or 'temporal' in n or 'risor' in n or 'orbic' in n or 'tongue' in n]; m|=(W[:,q].sum(1)>.5)
        if 'neck' in drop: m|=(W[:,[ix[n] for n in('neck01','neck02','neck03')]].sum(1)>.5)
        if 'arms' in drop: q=[i for n,i in ix.items() if n.split('.')[0].rstrip('0123456789-') in('upperarm','lowerarm','wrist','finger','metacarpal')]; m|=W[:,q].sum(1)>.55
        return m
    def without(s,drop=('head',),g=None):
        """copy of the grid in which the surface of the dropped regions does not exist"""
        from scipy.spatial import cKDTree
        g=g or s.g; m=s.region(drop); D=g.D.copy(); I=np.argwhere(np.abs(D)<float(D.max())*.999); I=np.concatenate([I,np.argwhere(D<=-float(D.max())*.999)]); P=g.o+I*g.h; d,i=cKDTree(s.V[:mh.NB]).query(P,workers=2); k=m[i]; J=I[k]; D[J[:,0],J[:,1],J[:,2]]=float(D.max()); return Grid(D,g.o,g.h)
    def sdf(s,P): return sample(s.g,P,float(s.g.D.max()))
