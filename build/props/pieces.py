"""Cut the scans into closed body-part pieces (source space of scans.load), cached.
A piece = isosurface of max(scan_sdf, region). region<0 keeps."""
import numpy as np, os, scans
from vol import *
HN,HH=1.41,1.65            # human-scale heights of the Nymph and Hermes scans
J=dict( # joints in source space
 n_rsh=np.array([-.205,1.055,-.045]), n_rel=np.array([-.215,.775,-.030]), n_rwr=np.array([-.208,.505,.058]), n_rhd=np.array([-.150,.34,.095]),
 n_lsh=np.array([.115,1.05,-.085]), n_lel=np.array([.170,.845,-.155]), n_lwr=np.array([.135,.785,.005]), n_lhd=np.array([.03,.70,.085]),
 n_neck=np.array([-.065,1.135,-.035]), n_head=np.array([-.075,1.30,.045]), n_pel=np.array([-.035,.635,-.115]),
 h_hip=np.array([.285,1.02,.110]), h_knee=np.array([.250,.585,.072]), h_ank=np.array([.335,.17,.005]), h_toe=np.array([.215,.125,.035]))
def plane(P,p,n):
    n=np.asarray(n,float);n/=np.linalg.norm(n); return (P-np.asarray(p,float))@n
def r_head(P):     # everything above the mid neck
    d=-plane(P,[-.065,1.176,-.02],[-.10,1,.32])
    return d
def r_arm_r(P):    # right arm, free of the torso
    j=J; d=tube(P,[j['n_rsh']+[0,.03,0],j['n_rsh']*.5+j['n_rel']*.5,j['n_rel'],j['n_rwr'],j['n_rhd']],[.062,.053,.054,.047,.062])
    d=np.minimum(d,sphere(P,[-.16,.40,.085],.068))
    lim=np.interp(P[:,1],[.50,.56,.97,1.10],[-.10,-.163,-.163,-.150])
    d=np.maximum(d,P[:,0]-lim); d=np.maximum(d,plane(P,[-.2,1.0,-.04],[0,1,0]))
    return np.maximum(d,-plane(P,[0,.318,0],[0,1,0]))
def r_arm_l(P):
    j=J; d=tube(P,[j['n_lsh']+[.01,.03,0],j['n_lel'],j['n_lwr'],j['n_lhd']],[.085,.070,.055,.075]); return d
SX=-.045   # sagittal plane of the Nymph torso
def r_torso(P,left_arm=False):
    d=np.maximum(-plane(P,[-.035,.60,-.13],[0,1,-.72]), plane(P,[-.065,1.150,-.02],[0,1,.12]))
    d=np.maximum(d,.566-P[:,1])
    # right arm off: vertical plane above y=.78 (air gap / armpit), arm capsule below it
    y=P[:,1]; back=P[:,2]<-.095
    lim=np.where(back,np.interp(y,[.80,.83,.985,1.12],[-.30,-.172,-.166,-.150]),np.interp(y,[.775,.785,.93,.965,.985,1.12],[-.30,-.126,-.150,-.160,-.166,-.150])); d=np.maximum(d,lim-P[:,0])
    e=.049-tube(P,[J['n_rsh']*.5+J['n_rel']*.5,J['n_rel'],J['n_rwr']],[.049,.049,.045])-.049+.0
    d=np.maximum(d,np.where(y<.80,e,-1))
    return d
def r_torso_ra(P):     # torso with the hanging right arm left in place (no cut), clean mirrored left half without an arm
    body=np.maximum(np.maximum(-plane(P,[-.035,.60,-.13],[0,1,-.72]),plane(P,[-.065,1.150,-.02],[0,1,.12])),.566-P[:,1])
    j=J; a=tube(P,[j['n_rsh']+[0,.03,0],j['n_rsh']*.5+j['n_rel']*.5,j['n_rel'],j['n_rwr'],j['n_rhd']],[.085,.062,.056,.047,.062]); a=np.minimum(a,sphere(P,[-.16,.40,.085],.068))
    lim=np.interp(P[:,1],[.50,.56,.97,1.10],[-.10,-.163,-.163,-.10]); a=np.maximum(np.maximum(a,P[:,0]-lim-.004),.318-P[:,1])
    return np.minimum(body,a)
def r_leg(P):
    j=J; d=tube(P,[j['h_hip']+[0,.03,0],j['h_knee'],[.31,.36,.035],j['h_ank']],[.145,.10,.090,.085]); d=np.minimum(d,cone(P,[.36,.12,.005],[.19,.11,.045],.085,.085))
    d=np.minimum(d,sphere(P,[.31,1.02,.10],.15))
    d=np.maximum(d,-plane(P,[0,.103,0],[0,1,0])); d=np.maximum(d,-plane(P,[.165,.9,0],[1,0,0])*(P[:,1]>.4)+(-1)*(P[:,1]<=.4))
    zc=.030-np.clip((.75-P[:,1])*.35,0,.2)+np.where(P[:,1]>.84,np.clip((.26-P[:,0])*.35,0,.04),0)
    return np.maximum(d,zc-P[:,2])
_g={}
def grid(n):
    if n not in _g:
        V,F,_=scans.load(n,{'Nymph':HN,'Hermes':HH,'Athena':1.75,'Penelope':1.45}[n]); _g[n]=mesh_grid(V,F,.004,.05)
    return _g[n]
def mir(P):
    Q=P.copy(); Q[:,0]=SX-np.sqrt((P[:,0]-SX)**2+4e-5); return Q
SRC=dict(torso_ra=('Nymph',None),head=('Nymph',r_head),arm_r=('Nymph',r_arm_r),arm_l=('Nymph',r_arm_l),torso=('Nymph',lambda P:r_torso(mir(P))),torso_la=('Nymph',lambda P:r_torso(P,True)),leg=('Hermes',r_leg))
def piece(name,h=.004):
    p=scans.C+'/piece_%s.npz'%name
    import inspect,hashlib
    key=hashlib.md5(((inspect.getsource(SRC[name][1]) if SRC[name][1] else inspect.getsource(r_torso_ra))+inspect.getsource(r_torso)*(name[:5]=='torso')+repr(sorted((k,v.tolist()) for k,v in J.items()))+str(h)+"s14").encode()).hexdigest()
    if os.path.exists(p):
        d=np.load(p)
        if str(d['key'])==key: return d['V'],d['F']
    sn,reg=SRC[name]; g=grid(sn)
    if name=='torso_ra':
        def full(P):
            R=P[:,0]<SX; M=mir(P); a=np.maximum(sample(g,P),r_torso_ra(P)); b=np.maximum(sample(g,M),r_torso(M)); d=np.where(R,a,b)
            w=np.clip(.5+(P[:,0]-SX)/.02,0,1); return np.where(np.abs(P[:,0]-SX)<.01,np.maximum(sample(g,P),r_torso_ra(P))*(1-w)+b*w,d)
        hi=g.o+g.h*(np.array(g.D.shape)-1); V,F,_=polygonise(full,g.o,hi,h); V,F=biggest(V,F); V=smooth(V,F,14,.6,-.62); np.savez(p,V=V,F=F,key=key); return V,F
    hi=g.o+g.h*(np.array(g.D.shape)-1)
    pre=mir if name=='torso' else (lambda P:P)
    V,F,_=polygonise(lambda P:np.maximum(sample(g,pre(P)),reg(P)),g.o,hi,h); V,F=biggest(V,F); V=smooth(V,F,14,.6,-.62)
    np.savez(p,V=V,F=F,key=key); return V,F
