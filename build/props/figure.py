"""Posed standing female figure, volumetric kitbash of Three D Scans statues (Nymph torso/head/arms, Hermes leg).
Everything is in a 'human' space: hip joints at y=HIP, soles y=0, facing +z; scaled up at the end."""
import numpy as np, scans, view
from vol import *
from pieces import J, SX, mir, piece, SRC
HIP=.862; LS=.93            # hip joint height, Hermes leg scale
def sst(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def frame(u,h):             # orthonormal frame from limb direction and hinge axis
    u=u/np.linalg.norm(u); w=np.cross(u,h); w/=np.linalg.norm(w); return np.stack([u,np.cross(w,u),w],1)
class Pose: pass
def torso_T(pelvis_tilt=10,chest_back=-24,side=6,chest_side=-10,twist=0,yaw=0):
    piv0=np.array([SX,.635,-.115]); piv1=np.array([SX,.80,-.11])
    R0=rot('y',yaw)@rot('z',side)@rot('x',pelvis_tilt)
    def T(P):
        t=sst(P[:,1],.66,1.02)[:,None]; Q=P-piv1; n=4
        for i in range(n):              # small successive rotations = clean bend
            w=t/n; R=rot('z',chest_side)@rot('x',chest_back)@rot('y',twist); K=R-np.eye(3)
            Q=Q+w*(Q@K.T)
        Q=Q+piv1-piv0
        return Q@R0.T+[0,HIP+.0,0]
    return T
def arm_T(S,E_dir,F_dir,scale=1.0,mirror=False,wrist=0,srcS=None,wroll=0):
    """map the Nymph right-arm piece: shoulder joint -> S, upper arm along E_dir, forearm along F_dir (for a left arm: mirror=True)"""
    s,e,w=J['n_rsh'].copy(),J['n_rel'].copy(),J['n_rwr'].copy(); m=np.array([-1.,1,1]) if mirror else np.ones(3)
    s,e,w=s*m,e*m,w*m; u=e-s; f=w-e; h=np.cross(u,f)
    E_dir=np.asarray(E_dir,float);F_dir=np.asarray(F_dir,float); H=np.cross(E_dir,F_dir)
    Ru=frame(E_dir,H)@frame(u,h).T; Rf=frame(F_dir,H)@frame(f,h).T; Lu=np.linalg.norm(u);uu=u/Lu
    E=np.asarray(S,float)+scale*Lu*E_dir/np.linalg.norm(E_dir)
    fu=f/np.linalg.norm(f); Lf=np.linalg.norm(f); W=E+scale*Lf*F_dir/np.linalg.norm(F_dir)
    Rw=rot(H,wrist)@rot(F_dir,wroll)
    def T(P):
        P=P*m; bis=uu+fu; bis/=np.linalg.norm(bis)
        t=sst((P-e)@bis,-.045,.045)[:,None]
        a=(P-e)@Ru.T*scale+E; b=(P-e)@Rf.T*scale+E
        tw=sst((P-w)@fu,-.03,.03)[:,None]; b=b*(1-tw)+((b-W)@Rw.T+W)*tw
        return a*(1-t)+b*t
    T.S=np.asarray(S,float);T.E=E;T.W=W;T.H=W+.09*scale*(Rw@(F_dir/np.linalg.norm(F_dir))); return T
def leg_T(hipx,flex=0,knee=0,foot=0,abd=0,yaw=0,mirror=False,lean=2):
    k0=J['h_hip']; Ry=rot('y',90)
    def T(P):
        Q=(P-k0)@Ry.T*LS                 # hip joint at the origin, facing +z, left leg
        kn=(J['h_knee']-k0)@Ry.T*LS; an=(J['h_ank']-k0)@Ry.T*LS
        t=sst(Q[:,1],an[1]+.05,an[1]-.02)[:,None] if False else (1-sst(Q[:,1],an[1]-.02,an[1]+.05))[:,None]
        Q=Q*(1-t)+((Q-an)@rot('x',foot).T+an)*t
        t=(1-sst(Q[:,1],kn[1]-.06,kn[1]+.06))[:,None]
        Q=Q*(1-t)+((Q-kn)@rot('x',knee).T+kn)*t
        t=(1-sst(Q[:,1],-.10,.10))[:,None]; Q=Q*(1-t)+(Q@(rot('z',abd)@rot('x',-flex+lean)).T)*t
        Q=Q@rot('y',yaw).T
        if mirror: Q=Q*[-1,1,1]
        return Q+[hipx,0,0]+[0,HIP,0]
    return T
class Part:
    """deformed closed piece + its scan surface for detail transfer"""
    def __init__(s,name,T,infl=0.0,h=.005,flip=False,band=.05):
        V,F=piece(name); V=T(V)
        if signed_volume(V,F)<0: F=F[:,::-1]
        s.g=mesh_grid(V,F,h,band); s.name=name; s.T=T; s.infl=infl; s.V=V; s.F=F
    def __call__(s,P): return sample(s.g,P,.05)-s.infl
