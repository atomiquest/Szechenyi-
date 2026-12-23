"""The two groups beside Venus on the cascade wall (Szechenyi, swimming pool), after reference photos.
triton_group_r: bearded man crouching between two dolphins, face buried in his left hand.  triton_group_l: slim youth leaning over to his right, fist on a staff, dolphin with open mouth.
Bodies = posed Three D Scans statues (Marble Player, Shepherd Boy) in one smooth-union field with modelled muscles, arms, hair; dolphins, waves, cloth are sculpted fields.
Measuring frame M: metres, origin = node position of the group (+-7.65, 1.25, -10.95), +z to the pool; positions were triangulated from the photos. final() moves the group onto its own origin."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../..'))
import numpy as np, math, os, hashlib, sys
import scans
from vol import *
from numba import njit, prange
HERE=os.path.dirname(os.path.abspath(__file__))
def sst(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def unit(v): v=np.asarray(v,float); return v/np.linalg.norm(v)
def ga(x,c,s): return np.exp(-((x-c)/s)**2)

# ---------------------------------------------------------------- many capsules at once (locks, folds, foam, fingers)
@njit(cache=True, fastmath=True, parallel=True)
def _caps(P,A,B,ra,rb,ids,k,far,o,cs,nx,ny,nz,start,idx,out):
    for q in prange(len(P)):
        px,py,pz=P[q]; i=int((px-o[0])/cs);j=int((py-o[1])/cs);l=int((pz-o[2])/cs); d=far
        if px>=o[0] and py>=o[1] and pz>=o[2] and i<nx and j<ny and l<nz:
            c=(i*ny+j)*nz+l; cur=-1; best=1e9
            for w in range(start[c],start[c+1]+1):
                last=w==start[c+1]; s=0 if last else idx[w]
                if last or ids[s]!=cur:
                    if best<1e8:
                        if k<=0: d=min(d,best)
                        else:
                            h=.5+.5*(best-d)/k
                            if h<=0: d=best
                            elif h<1: d=best*(1-h)+d*h-k*h*(1-h)
                    if last: break
                    cur=ids[s]; best=1e9
                ax=A[s,0];ay=A[s,1];az=A[s,2]; bx=B[s,0]-ax;by=B[s,1]-ay;bz=B[s,2]-az; x=px-ax;y=py-ay;z=pz-az; l2=bx*bx+by*by+bz*bz+1e-12
                t=(x*bx+y*by+z*bz)/l2; t=0. if t<0 else (1. if t>1 else t); x-=t*bx;y-=t*by;z-=t*bz; e=math.sqrt(x*x+y*y+z*z)-(ra[s]+t*(rb[s]-ra[s])); best=min(best,e)
        out[q]=d
class Caps:
    """union of tapered capsules with a search grid; smooth minimum k; `far` is returned away from them"""
    def __init__(s,A,B,ra,rb,k=.006,far=.06,ids=None):
        s.A=np.asarray(A,float).reshape(-1,3);s.B=np.asarray(B,float).reshape(-1,3);n=len(s.A);s.ra=np.broadcast_to(np.asarray(ra,float),n).copy();s.rb=np.broadcast_to(np.asarray(rb,float),n).copy();s.k=k;s.far=far;s.ids=np.arange(n) if ids is None else np.asarray(ids,np.int64)
        r=np.maximum(s.ra,s.rb)+far; lo=np.minimum(s.A,s.B)-r[:,None]; hi=np.maximum(s.A,s.B)+r[:,None]; s.o=lo.min(0); ext=hi.max(0)-s.o; s.cs=max(.02,(np.prod(ext)/60000)**(1/3)); s.n=np.ceil(ext/s.cs).astype(int)+1
        a=np.floor((lo-s.o)/s.cs).astype(int); b=np.floor((hi-s.o)/s.cs).astype(int); C=[];I=[]
        for q in range(n):
            g=np.stack(np.meshgrid(*[np.arange(a[q,i],b[q,i]+1) for i in range(3)],indexing='ij'),-1).reshape(-1,3); c=s.o+(g+.5)*s.cs; ab=s.B[q]-s.A[q]; t=np.clip((c-s.A[q])@ab/(ab@ab+1e-12),0,1); m=np.linalg.norm(c-s.A[q]-t[:,None]*ab,axis=1)<r[q]+s.cs*.87; g=g[m]; C.append((g[:,0]*s.n[1]+g[:,1])*s.n[2]+g[:,2]); I.append(np.full(len(g),q))
        C=np.concatenate(C);I=np.concatenate(I); o=np.argsort(C,kind='stable'); s.idx=I[o]; s.start=np.searchsorted(C[o],np.arange(int(np.prod(s.n))+1)).astype(np.int64)
    def __call__(s,P):
        P=np.ascontiguousarray(P,float); out=np.empty(len(P)); _caps(P,s.A,s.B,s.ra,s.rb,s.ids,s.k,s.far,s.o,s.cs,*[int(v) for v in s.n],s.start,s.idx,out); return out
def curve(pts,n=24):
    from scipy.interpolate import CubicSpline
    p=np.asarray(pts,float); s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1)**.7)]); return CubicSpline(s,p)(np.linspace(0,s[-1],n))
def strand(q,r):                      # polyline + radii -> capsule arrays
    q=np.asarray(q,float); r=np.interp(np.linspace(0,1,len(q)),np.linspace(0,1,len(np.atleast_1d(r))),np.atleast_1d(r)); return q[:-1],q[1:],r[:-1],r[1:]
def sheet(A,B,n,nrm,r=.013,bow=.0,fold=(2.2,.02,.0),grow=(.4,1.),m=14,keep=None,off=.006,wob=.35,k=.012):
    """cloth between the edge curves A and B (n threads from A to B); fold = (number, depth, phase); keep: field it must stay outside of"""
    A=curve(A,n);B=curve(B,n); nrm=np.asarray(nrm,float); S=[]; t=np.linspace(0,1,m)[:,None]
    for i in range(n):
        u=i/(n-1.); ph=2*math.pi*(fold[0]*(u+.10*math.sin(7.3*u+fold[2]*6))+fold[2])+wob*np.sin(t[:,0]*5+u*9); f=np.cos(ph)*(1+.35*math.sin(11*u+2)); q=A[i]*(1-t)+B[i]*t+nrm*(bow*np.sin(math.pi*t)+fold[1]*(grow[0]+(grow[1]-grow[0])*t)*f[:,None])
        if keep is not None:
            for _ in range(5): g=fgrad(keep,q,.004)/.008; d=keep(q); of=off-.030*(1-sst(t[:,0],.0,.20))-.025*sst(t[:,0],.86,1.); q=q+g*(np.clip(of-d,-.02*(t[:,0]<.2),.04)/np.maximum((g*g).sum(1),.2))[:,None]
        S.append(strand(q,[r*.8,r,r,r*.85]))
    return bundle(S,k=k)
def bundle(strands,k=.006,far=.06): a=[np.concatenate(z) for z in zip(*strands)]; return Caps(*a,k=k,far=far,ids=np.repeat(np.arange(len(strands)),[len(q[0]) for q in strands]))
def boxed(fn,P,lo,hi,far=.2,pad=.045):
    q=np.maximum(np.maximum(np.asarray(lo)-P,P-np.asarray(hi)),0); o=np.linalg.norm(q,axis=1); d=o+pad; m=o<=0
    if m.any(): d[m]=np.minimum(fn(P[m]),far)
    return d

# ---------------------------------------------------------------- posed scans: bones with weights spread over the surface
_G={}
def scan_grid(n,h=.0036):
    if n not in _G: V,F,_=scans.load(n,1.0); _G[n]=mesh_grid(V,F,h,.045)
    return _G[n]
_C={}
def cloud(scan,px):
    """scan surface points (unit height) with the normals of its normal map"""
    if (scan,px) not in _C:
        import bake; from PIL import Image; Image.MAX_IMAGE_PIXELS=None
        V,F,U=scans.load(scan,1.0); N=vnormals(V,F); ID,B=bake.raster(U,px); ys,xs=np.nonzero(ID>=0); t=ID[ys,xs]; b=B[ys,xs]; P=np.einsum('ij,ijk->ik',b,V[F[t]]); Nn=np.einsum('ij,ijk->ik',b,N[F[t]]); Nn/=np.linalg.norm(Nn,axis=1)[:,None]
        G=np.full((px,px,3),9.,np.float32); G[ys,xs]=P; bad=np.zeros((px,px),bool)                      # texels beside a seam carry foreign normals
        for ax in (0,1):
            for q in (-2,-1,1,2): bad|=np.linalg.norm(np.roll(G,q,ax)-G,axis=2)>.012
        k=~bad[ys,xs]; ys,xs,t,P,Nn=ys[k],xs[k],t[k],P[k],Nn[k]
        fn=scans.B+scans.FILES[scan]+'_normals.png'; im=np.asarray(Image.open(fn).convert('RGB').resize((px,px),Image.BOX),np.float32)[::-1]/127.5-1; m=im[ys,xs]; T,Bt=bake.tangents(V,F,U,t,Nn); w=T*m[:,:1]+Bt*m[:,1:2]+Nn*m[:,2:3]; w/=np.linalg.norm(w,axis=1)[:,None]; _C[scan,px]=(P.astype(np.float32),w.astype(np.float32))
    return _C[scan,px]
def relief(V,F,scan,px=1400,amp=1.15,it=45,mir=np.ones(3),pull=.006):
    from scipy.spatial import cKDTree
    CP,CN=cloud(scan,px); tr=cKDTree(CP); fc=lambda X:np.cross(X[F[:,1]]-X[F[:,0]],X[F[:,2]]-X[F[:,0]]); S=V*mir; c=S[F].mean(1); fn=fc(S); fn/=np.maximum(np.linalg.norm(fn,axis=1),1e-12)[:,None]; fn*=1. if np.prod(mir)*signed_volume(V,F)>0 else -1.
    d,i=tr.query(c,k=8,distance_upper_bound=.012,workers=2); ok=np.isfinite(d); ii=np.minimum(i,len(CP)-1); w=np.where(ok,1/(d+.0008)**2,0)*np.clip(np.einsum('ijk,ik->ij',CN[ii],fn)-.15,0,1); tn=(CN[ii]*w[...,None]).sum(1); s=w.sum(1); tn=np.where(s[:,None]>0,tn/np.maximum(np.linalg.norm(tn,axis=1),1e-9)[:,None],fn); tn=fn+(tn-fn)*amp; tn/=np.linalg.norm(tn,axis=1)[:,None]
    n=len(V); cnt=np.maximum(np.bincount(F.ravel(),minlength=n),1); X=S.copy()
    for _ in range(it):
        c=X[F].mean(1); D=np.zeros_like(X)
        for j in range(3):
            v=F[:,j]; q=tn*np.einsum('ij,ij->i',tn,c-X[v])[:,None]
            for a in range(3): D[:,a]+=np.bincount(v,q[:,a],n)
        X=X+D/cnt[:,None]; X=X+(S-X)*pull
    return X*mir
class Rig:
    """closed piece of a scan (unit height), mirrored if wanted, with bones [(name,a,b,r)]; keep(P)<0 is kept"""
    def __init__(s,scan,keep,bones,mirror=False,h=.0042,spread=40,tag='',amp=1.15):
        s.scan=scan;s.m=np.array([-1. if mirror else 1.,1,1]);s.keep=keep;s.names=[b[0] for b in bones]
        import inspect; key=hashlib.md5((scan+inspect.getsource(keep)+repr([(b[0],np.round(b[1],4).tolist(),np.round(b[2],4).tolist(),b[3]) for b in bones])+str((mirror,h,spread,tag,amp,'r2'))).encode()).hexdigest(); c=HERE+'/cache/trit_rig_%s.npz'%key[:12]
        if os.path.exists(c): d=np.load(c); s.V,s.F,s.W=d['V'],d['F'],d['W'].astype(float)
        else:
            g=scan_grid(scan); lo=g.o; hi=g.o+g.h*(np.array(g.D.shape)-1); V,F,_=polygonise(lambda P:smax(sample(g,P),keep(P*s.m),.006),lo,hi,h); V,F=biggest(V,F); V=smooth(V,F,10,.6,-.62); V=V*s.m
            if mirror: F=F[:,::-1]
            if amp: V=relief(V,F,scan,amp=amp,mir=s.m)
            D=np.stack([s.seg(V,a,b)-r for _,a,b,r in bones],1); lab=D.argmin(1); W=np.eye(len(bones))[lab]
            from scipy.sparse import coo_matrix
            e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); A=coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(len(V),)*2).tocsr(); A.data[:]=1; dg=np.asarray(A.sum(1)).ravel()[:,None]
            for _ in range(spread): W=.5*W+.5*(A@W)/dg
            s.V,s.F,s.W=V,F,W/W.sum(1,keepdims=True); np.savez(c,V=s.V,F=s.F,W=s.W.astype(np.float32))
    @staticmethod
    def seg(P,a,b): a=np.asarray(a,float);ab=np.asarray(b,float)-a; t=np.clip((P-a)@ab/(ab@ab+1e-12),0,1); return np.linalg.norm(P-a-t[:,None]*ab,axis=1)
    def pose(s,M,post=None):
        """M: {bone: (R,t)} P->P@R.T+t in the target frame; post: extra map afterwards"""
        s.M=[M[n] for n in s.names]; s.post=post; s.X=s.map(s.V,s.W); return s
    def map(s,P,W):
        Q=np.zeros_like(P)
        for i,M in enumerate(s.M):
            w=W[:,i]; k=w>1e-5
            if k.any(): Q[k]+=w[k,None]*(M(P[k]) if callable(M) else P[k]@np.asarray(M[0]).T+M[1])
        return s.post(Q) if s.post else Q
    def T(s,P):                       # any source point (already mirrored)
        from scipy.spatial import cKDTree
        if not hasattr(s,'kd'): s.kd=cKDTree(s.V)
        d,i=s.kd.query(P,k=4,workers=2); w=1/(d+1e-4); w/=w.sum(1,keepdims=True); return s.map(P,(s.W[i]*w[...,None]).sum(1))
    def field(s,h=.006,infl=0.,band=.05):
        F=s.F if signed_volume(s.X,s.F)>0 else s.F[:,::-1]; g=mesh_grid(s.X,F,h,band); return lambda P:sample(g,P,band)-infl
def frames(c,L):
    """body frames along a spine: columns = left, up (tangent), forward"""
    c=np.asarray(c,float); t=np.gradient(c,axis=0); B=[]
    for u,l in zip(t,np.broadcast_to(np.asarray(L,float),c.shape)): u=unit(u); l=unit(l-u*(l@u)); B.append(np.stack([l,u,np.cross(l,u)],1))
    return np.array(B)
def spinemap(c0,L0,c1,L1,sl,sd,su=None):
    """bend a trunk: nodes c0 with left directions L0 -> c1, L1; scales sideways sl and in depth sd per node"""
    c0=np.asarray(c0,float);c1=np.asarray(c1,float);n=len(c0); B0=frames(c0,L0);B1=frames(c1,L1); a=np.linalg.norm(np.diff(c0,axis=0),axis=1); b=np.linalg.norm(np.diff(c1,axis=0),axis=1); k=b/a; ku=np.r_[k[0],(k[1:]+k[:-1])/2,k[-1]] if su is None else np.broadcast_to(su,n); S=np.r_[0,np.cumsum(a)]
    A=[B1[i]@np.diag([np.broadcast_to(sl,n)[i],ku[i],np.broadcast_to(sd,n)[i]])@B0[i].T for i in range(n)]
    def T(P):
        # smooth parameter: pieces weighted by closeness
        num=np.zeros(len(P)); den=np.zeros(len(P))+1e-12; D=[];Q_=[]
        for i in range(n-1):
            ab=c0[i+1]-c0[i]; lo,hi=(-3. if i==0 else -.6),(4. if i==n-2 else 1.6); t=np.clip((P-c0[i])@ab/(ab@ab),lo,hi); D.append(np.linalg.norm(P-c0[i]-np.clip(t,0,1)[:,None]*ab,axis=1)); Q_.append(S[i]+t*a[i])
        D=np.stack(D,1); m=D.min(1,keepdims=True); w=np.exp(-((D-m)/(.22*m+.012))**1.0); s=(w*np.stack(Q_,1)).sum(1)/w.sum(1)
        # partition of unity: raised cosine, a bit wider than the pieces
        W=np.stack([np.exp(-((np.clip(s,S[0],S[-1])-S[i])/(.62*a.mean()))**2) for i in range(n)],1); W/=W.sum(1,keepdims=True); Q=np.zeros_like(P)
        for i in range(n): Q+=W[:,i:i+1]*((P-c0[i])@A[i].T+c1[i])
        return Q
    T.A=A; T.c=c1; T.B=B1; return T
def chain(*steps):
    """compose steps (R,t): first applied first"""
    R=np.eye(3);t=np.zeros(3)
    for r,u in steps: R=r@R; t=r@t+u
    return R,t
def about(p,R): p=np.asarray(p,float); return R,p-R@p
def scaled(k): return np.eye(3)*k,np.zeros(3)

# ================================================================ right group: the bearded man
def tube_(P,pts,rad): return tube(P,[np.asarray(p,float) for p in pts],rad)
MP=dict(hipL=[.15,.33,-.19],knL=[.27,.205,.215],anL=[.09,.15,-.27],toL=[-.03,.12,-.36],hipR=[-.02,.40,-.19],knR=[-.21,.655,.20],anR=[-.275,.17,.155],toR=[-.36,.12,.33],shL=[.35,.71,-.06],elL=[.27,.46,.07],wrL=[.10,.22,.20],haL=[-.03,.12,.33],shR=[.05,.84,-.09],elR=[-.215,.93,-.18],wrR=[-.20,.72,.02],haR=[-.12,.69,.10])
MP={k:np.array(v) for k,v in MP.items()}
def seg(P,a,b): a=np.asarray(a,float);ab=np.asarray(b,float)-a; t=np.clip((P-a)@ab/(ab@ab+1e-12),0,1); return np.linalg.norm(P-a-t[:,None]*ab,axis=1)
def vor(P,segs): return np.stack([seg(P,a,b)/r for a,b,r in segs],1).min(1)
def mp_body(P):            # mirrored Marble Player without head, arms and slab
    m=MP; d=.112-P[:,1]; n=unit([.55,.28,.78]); hd=np.maximum(np.maximum(-((P-[.17,.80,.05])@n),.02-P[:,0]),.64-P[:,1]); d=np.maximum(d,-hd)
    body=vor(P,[([.06,.36,-.24],[.14,.62,-.22],.150),([.14,.62,-.22],[.19,.80,-.07],.150),([.16,.78,-.08],[.31,.735,-.075],.085),([.16,.80,-.08],[.075,.835,-.09],.085),(m['hipL'],m['knL'],.090),(m['hipR'],m['knR'],.092),(m['knL'],m['anL'],.065),(m['knR'],m['anR'],.065),(m['anL'],m['toL'],.05),(m['anR'],m['toR'],.05)])
    arms=vor(P,[(m['shL']+[.015,-.02,.015],m['elL'],.083),(m['elL'],m['wrL'],.066),(m['wrL'],m['haL']+[-.03,0,.05],.074),(m['shR']+[-.045,.02,-.02],m['elR'],.074),(m['elR'],m['wrR'],.064),(m['wrR'],m['haR']+[.05,-.012,.03],.074)]); return np.maximum(d,(body-arms)*.06)
MPS=np.array([[.06,.34,-.22],[.09,.47,-.25],[.14,.62,-.23],[.19,.76,-.13],[.19,.85,-.02]])      # its spine (section centres)
MPL=np.array([[.17,-.07,.0],[.2,-.085,.01],[.25,-.10,.02],[.30,-.13,.03],[.30,-.13,.03]])       # its left directions
def mp_rig():
    m=MP; return Rig('MarblePlayer',mp_body,[('sp',[.09,.32,-.22],[.15,.66,-.20],.15),('sp_',[.15,.66,-.20],[.19,.80,-.06],.14),('thL',m['hipL']+(m['knL']-m['hipL'])*.30,m['knL'],.07),('shL',m['knL'],m['anL'],.055),('ftL',m['anL'],m['toL'],.045),('thR',m['hipR']+(m['knR']-m['hipR'])*.34,m['knR'],.07),('shR',m['knR'],m['anR'],.05),('ftR',m['anR'],m['toR'],.04)],mirror=True,spread=90)
def aim(p,a,b,q,s=1.,roll=0.):
    """similarity that carries point p to q and direction a to direction b"""
    R=rot(b,roll)@align(a,b)*s; return R,np.asarray(q,float)-R@np.asarray(p,float)
# target joints of the man (metres, frame M), measured in three photographs
MAN=dict(P=[-.135,.555,-.055],hipL=[-.040,.54,.03],hipR=[-.235,.555,-.135],knL=[-.545,.37,.295],knR=[-.615,.815,.215],anL=[-.06,.30,.155],toL=[.095,.045,.42],anR=[-.55,.27,-.03],
  shL=[.045,1.175,.165],elL=[-.225,.772,.115],wrL=[-.497,1.012,.135],shR=[-.345,1.19,-.12],head=[-.195,1.385,.215],head2=[-.640,1.232,.105])
MAN={k:np.array(v,float) for k,v in MAN.items()}
def man_pose(r):
    m,q=MP,MAN; S=1.33; lp=[math.cos(math.radians(-48)),0,-math.sin(math.radians(-48))]; ls=[math.cos(math.radians(-36)),.02,-math.sin(math.radians(-36))]
    sp=spinemap(MPS,MPL,[q['P'],[-.105,.74,-.125],[-.095,.95,-.135],[-.11,1.14,-.065],[-.145,1.285,.055]],[lp,lp,ls,ls,ls],[1.33,1.30,1.38,1.42,1.40],[1.33,1.30,1.36,1.38,1.36]); A0=sp.A[0]/1.33
    def limb(p0,p1,q0,q1,s,R0,roll=0): R=align(R0@(m[p1]-m[p0]),q[q1]-q[q0]); R=rot(q[q1]-q[q0],roll)@R@R0*s; return R,q[q1]-R@m[p1]
    U,_,Vt=np.linalg.svd(A0); R0=U@Vt; thL=limb('hipL','knL','hipL','knL',S,R0); shL=limb('knL','anL','knL','anL',S,R0); ftL=limb('anL','toL','anL','toL',S,R0); thR=limb('hipR','knR','hipR','knR',S,R0); shR=limb('knR','anR','knR','anR',S,R0)
    for M,n,p in ((shL,'knL','knL'),(ftL,'anL','anL'),(shR,'knR','knR')): pass
    shL=(shL[0],q['knL']-shL[0]@m['knL']); shR=(shR[0],q['knR']-shR[0]@m['knR']); ftL=(ftL[0],q['anL']-ftL[0]@m['anL']); ftR=(shR[0],shR[1])
    return r.pose(dict(sp=sp,sp_=sp,thL=thL,shL=shL,ftL=ftL,thR=thR,shR=shR,ftR=ftR))

# ---------------------------------------------------------------- anatomy
def ell(P,c,R,r): return ellipsoid(P,c,r,R)
def basis3(u,b): u=unit(u); b=np.asarray(b,float); b=unit(b-u*(b@u)); return np.stack([b,u,np.cross(b,u)],1)      # columns: b, u, b x u
def arm_field(S,E,W,out,k=1.45,bulk=1.):
    """muscular arm: S shoulder, E elbow, W wrist, out = direction away from the body"""
    S,E,W=[np.asarray(q,float) for q in (S,E,W)]; u=unit(E-S); f=unit(W-E); L=np.linalg.norm(E-S); Lf=np.linalg.norm(W-E); b=unit(f-u*(f@u)); U=basis3(u,b); h=U[:,2]; o=np.asarray(out,float); o=unit(o-u*(o@u)); D=basis3(u,o)
    bf=unit(u*-1-f*(-(u@f))); Fm=basis3(f,h); q=bulk*k/1.45
    ang=math.degrees(math.acos(np.clip(u@f,-1,1)))
    def fn(P):
        d=cone(P,S,E,.066*q,.052*q)
        d=smin(d,ell(P,S+u*L*.16+o*.018*q,D,(.080*q,.36*L,.086*q)),.03)                                    # deltoid
        d=smin(d,ell(P,S+u*L*.62+b*.030*q,U,(.050*q,.30*L,.056*q)),.022)                                     # biceps
        d=smin(d,ell(P,S+u*L*.50-b*.030*q+h*.014,U,(.056*q,.38*L,.052*q)),.022); d=smin(d,ell(P,S+u*L*.56-b*.024*q-h*.020,U,(.048*q,.34*L,.044*q)),.018)      # triceps
        d=smin(d,cone(P,S+u*L*.72-b*.030*q,E-u*.012+(-b)*.030*q,.034*q,.030*q),.02)                            # its tendon and the point of the elbow
        for s in (-1,1): d=smin(d,sphere(P,E+h*s*.034*q-u*.01,.031*q),.018)
        e=cone(P,E,W,.050*q,.034*q); e=smin(e,ell(P,E+f*Lf*.30+bf*.020*q+h*.010,Fm,(.050*q,.36*Lf,.047*q)),.022); e=smin(e,ell(P,E+f*Lf*.33-bf*.018*q-h*.004,Fm,(.050*q,.37*Lf,.040*q)),.022)
        e=smin(e,ell(P,W-f*.02,Fm,(.043*q,.07,.030*q)),.02); return smin(d,e,.022)
    return fn
def hand_strands(W,kn,tips,r=.0135,palm=.030,bend=.0,up=(0,0,1)):
    """capsules of a hand: wrist, knuckles kn (4), finger tips (4) + thumb [base,mid,tip] as last entries"""
    S=[]; W=np.asarray(W,float); up=np.asarray(up,float)
    for a,b in zip(kn,tips): a=np.asarray(a,float);b=np.asarray(b,float); m=(a+b)/2+up*bend; S.append(strand([W,(W+a)/2+up*bend*.5,a],[palm,palm*.82,r*1.18])); S.append(strand([a,(a*.45+m*.55)+up*bend*.2,m,(m+b)/2+up*bend*.15,b],[r*1.15,r*1.0,r*1.05,r*.92,r*.80]))
    return S
# ---------------------------------------------------------------- leaves: fins, tail, cloth strips
def leaf(P,q,n,half,thick,ribs=0,rib=.006,cup=0.,edge=.7,phase=0.):
    """flat blade along the spine q (n,3) with normals n (3) or (n,3): half width and half thickness as profiles over T"""
    q=np.asarray(q,float); N=np.broadcast_to(np.asarray(n,float),q.shape); L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))]); best=np.full(len(P),1e9); T=np.zeros(len(P)); C=np.zeros_like(P); X=np.zeros_like(P); Y=np.zeros_like(P); X0=np.zeros_like(P); G_=nz(np.gradient(q,axis=0))
    for i in range(len(q)-1):
        a,b=q[i],q[i+1]; ab=b-a; t=np.clip((P-a)@ab/(ab@ab),0,1); c=a+t[:,None]*ab; d=((P-c)**2).sum(1); m=d<best; best[m]=d[m]; T[m]=(L[i]+t[m]*(L[i+1]-L[i]))/L[-1]; C[m]=c[m]; X0[m]=unit(ab); X[m]=G_[i]+(G_[i+1]-G_[i])*t[m,None]; Y[m]=N[i]+(N[i+1]-N[i])*t[m,None]
    X=nz(X)
    D=P-C; Y=Y-X*np.einsum('ij,ij->i',Y,X)[:,None]; Y/=np.maximum(np.linalg.norm(Y,axis=1),1e-9)[:,None]; Z=np.cross(X,Y); a=np.einsum('ij,ij->i',D,Y); c=np.einsum('ij,ij->i',D,Z); e=np.einsum('ij,ij->i',D,X0); G=np.linspace(0,1,len(half)); h=np.interp(T,G,half); G=np.linspace(0,1,len(np.atleast_1d(thick))); th=np.interp(T,G,np.atleast_1d(thick)); f=c/h
    a=a-cup*c*c/np.maximum(h,.02); w=np.sqrt(np.maximum(np.abs(f),1e-9)**(2/edge)+1e-9)
    if ribs: a=a+rib*np.tanh(a/.006)*(np.cos((f*ribs+2*phase)*math.pi)*.5+.10*np.cos((f*ribs+2*phase)*3*math.pi))*np.clip((1.0-np.abs(f))*2.2,0,1)
    r=np.sqrt(np.abs(f)**(2/edge)+(a/th)**2+(e/.03)**2); return (r-1)*np.minimum(h,th)*.85
def proj_seg(P,o,ax): q=P-np.asarray(o,float); return [q@unit(a) for a in ax]

def onto(fn,P,off=.0,it=6,e=.004):
    """push points onto the surface of a field, off metres outside"""
    P=np.asarray(P,float).copy()
    for _ in range(it): g=fgrad(fn,P,e)/(2*e); P=P-g*(np.clip(fn(P)-off,-.05,.05)/np.maximum((g*g).sum(1),.15))[:,None]
    return P
# ---------------------------------------------------------------- hair: locks over an ellipsoid
def locks(c,R,r,k0,n=60,seed=1,span=(1.6,2.4),wav=(.10,3.2),rad=(.017,.007),fan=150,start=(.05,.5),curl=1.,lift=.0,steps=15,up=0.):
    """wavy locks from the crown direction k0 (local) over the ellipsoid (c,R,r). Returns strands"""
    g=np.random.default_rng(seed); k0=unit(k0); t0=unit(np.cross(k0,[.31,.77,.55])); b0=np.cross(k0,t0); S=[]
    for i in range(n):
        al=math.radians(fan*(2*((i*.61803398875+g.random()*.12)%1.)-1)); ln=g.uniform(*span); st=g.uniform(*start); T=np.linspace(0,1,steps); am=wav[0]*g.uniform(.6,1.3); ph=g.uniform(0,6.28); q=[]
        d0=t0*math.cos(al)+b0*math.sin(al); nn=np.cross(k0,d0)
        for t in T:
            th=st+(ln-st)*t; w=am*math.sin(ph+t*wav[1]*2*math.pi)*(.4+.6*t)+curl*.22*max(0,t-.78)**1.0*math.copysign(1,math.sin(ph*3))*3
            v=k0*math.cos(th)+d0*math.sin(th); v=unit(v*math.cos(w)+nn*math.sin(w)); q.append(v*(1+lift*math.sin(math.pi*t)+.05*math.sin(ph*2+t*7)*.6))
        q=np.array(q)*np.asarray(r)@np.asarray(R).T+c; q[:,1]-=up*T**2; S.append(strand(q,[rad[0]*.75,rad[0]*g.uniform(.85,1.15),rad[0],rad[1]*1.3,rad[1]*.8]))
    return S
def twist(q,nrm,rho,r,turns=1.2,ph=0.,k=3):
    """k strands wound round the path q (n,3) with outward normals nrm: rho = distance from the path, r = radii along it"""
    q=np.asarray(q,float); n=len(q); T=np.gradient(q,axis=0); T/=np.maximum(np.linalg.norm(T,axis=1),1e-9)[:,None]; N=np.broadcast_to(np.asarray(nrm,float),q.shape); N=N-T*np.einsum('ij,ij->i',N,T)[:,None]; N=N/np.maximum(np.linalg.norm(N,axis=1),1e-9)[:,None]; B=np.cross(T,N); t=np.linspace(0,1,n); e=np.interp(t,[0,.12,.85,1],[.5,1,.9,.25]); rr=np.interp(t,np.linspace(0,1,len(r)),r); S=[]
    for j in range(k): a=ph+2*math.pi*(j/k+turns*t); S.append(strand(q+(B*np.cos(a)[:,None]+N*(.62*np.sin(a))[:,None])*(rho*e)[:,None],rr))
    return S
def locks3(c,R,r,k0,n=70,seed=1,span=(1.7,2.7),wav=(.13,3.),rho=.012,rad=.0095,fan=165,start=(.05,.9),steps=17,fn=None,sink=.0,drop=.0):
    """wavy locks (three strands each) from the crown k0 over the ellipsoid (c,R,r)"""
    g=np.random.default_rng(seed); k0=unit(k0); t0=unit(np.cross(k0,[.31,.77,.55])); b0=np.cross(k0,t0); S=[]; r=np.asarray(r,float)
    for i in range(n):
        al=math.radians(fan*(2*((i*.61803398875+g.random()*.10)%1.)-1)); ln=g.uniform(*span); st=g.uniform(*start); T=np.linspace(0,1,steps); am=wav[0]*g.uniform(.8,1.2); ph=3.1*al+.35*(i%3)+g.normal(0,.25); d0=t0*math.cos(al)+b0*math.sin(al); nn=np.cross(k0,d0); q=[]
        for t in T:
            th=st+(ln-st)*t; w=am*math.sin(ph+t*wav[1]*2*math.pi)*(.35+.65*t); v=unit(k0*math.cos(th)+d0*math.sin(th)); v=unit(v*math.cos(w)+nn*math.sin(w)); q.append(v*(1-sink+.045*math.sin(ph*2+t*6.5)+.05*(i%3-1)))
        v=np.array(q); p=(v*r)@np.asarray(R).T+c; m=(v/r)@np.asarray(R).T; p[:,1]-=drop*T**2; s=g.uniform(.8,1.25); S+=twist(p,m,rho*s,[rad*.6*s,rad*s,rad*1.05*s,rad*.95*s,rad*.5],g.uniform(.6,1.5)*g.choice([-1,1]),ph)
    return S
def ribbon(q,nrm,w,r,m=4,arch=.35,ends=(.35,.12),ph=0.):
    """flat lock of hair: m parallel strands along the path q with normals nrm; w = half width, r = strand radius; narrow at both ends, raised in the middle"""
    q=np.asarray(q,float); n=len(q); T=np.gradient(q,axis=0); T/=np.maximum(np.linalg.norm(T,axis=1),1e-9)[:,None]; N=np.broadcast_to(np.asarray(nrm,float),q.shape); N=N-T*np.einsum('ij,ij->i',N,T)[:,None]; N=N/np.maximum(np.linalg.norm(N,axis=1),1e-9)[:,None]; B=np.cross(T,N); t=np.linspace(0,1,n); e=np.interp(t,[0,.22,.70,1],[ends[0],1,.92,ends[1]]); S=[]
    for j in range(m):
        c=(2*j/(m-1.)-1) if m>1 else 0.; h=arch*w*(1-c*c)+.12*w*math.sin(ph+j*2.1); a=q+B*(c*w*e)[:,None]+N*(h*e)[:,None]; L=1-.13*((j*7+int(ph*10))%4)/3.*(m>1); k=max(4,int(round(n*L))); S.append(strand(a[:k],np.interp(np.linspace(0,1,k),[0,.15,.75,1],[.65,1.,.95,.45])*r))
    return S
def slocks(c,R,r,k0,n=120,seed=1,ln=(.55,1.05),wav=(.55,1.4),w=.013,rs=.0062,start=(.05,2.0),fan=180,curl=2.6,m=4,steps=17,lift=.02,flow=None):
    """carved hair: flat S-shaped locks that flow from the crown k0 (local) over the ellipsoid (c,R,r) and roll up at their ends; ln = length in radians"""
    g=np.random.default_rng(seed); k0=unit(k0); t0=unit(np.cross(k0,[.31,.77,.55])); b0=np.cross(k0,t0); R=np.asarray(R); r=np.asarray(r,float); S=[]
    for i in range(n):
        al=math.radians(fan*(2*((i*.61803398875+g.random()*.05)%1.)-1)); th=start[0]+(start[1]-start[0])*((i*.7548776662+g.random()*.06)%1.)**.72; d0=t0*math.cos(al)+b0*math.sin(al); v=unit(k0*math.cos(th)+d0*math.sin(th)); L=g.uniform(*ln); ds=L/(steps-1); ph=g.uniform(0,6.28); am=wav[0]*g.uniform(.75,1.25); wn=wav[1]*g.uniform(.8,1.2); sg=1. if math.sin(3*al+2.3*th+g.normal(0,.6))>0 else -1.; cu=curl*g.uniform(.6,1.25); q=[v]; hd=0.
        for j in range(1,steps):
            t=j/(steps-1.); md=v*(k0@v)-k0; md=md+1e-9; md=unit(md-v*(md@v)); sd=np.cross(v,md); de=am*math.sin(ph+t*wn*2*math.pi)+sg*cu*max(0.,(t-.58)/.42)**1.7; h=md*math.cos(de)+sd*math.sin(de); v=unit(v*math.cos(ds)+h*math.sin(ds)); q.append(v)
        v=np.array(q); T=np.linspace(0,1,steps); s=g.uniform(.8,1.2); up=1+lift*(np.sin(math.pi*T)*g.uniform(.2,1.)+.9*np.clip((T-.6)/.4,0,1)**1.5*g.uniform(.2,1.)); p=(v*r*up[:,None])@R.T+c; nn=(v/r)@R.T; S+=ribbon(p,nn,w*s,rs*g.uniform(.85,1.15),m,ph=ph)
    return S
def curls(pts,nrm,r=.022,seed=1,turn=1.25,tube_=.0085,n=9):
    """small snail curls lying on a surface: points and outward normals"""
    g=np.random.default_rng(seed); S=[]
    for p,m in zip(np.asarray(pts,float),np.asarray(nrm,float)):
        m=unit(m); a=unit(np.cross(m,g.normal(size=3))); b=np.cross(m,a); s=g.choice([-1,1]); ph=g.uniform(0,6.28); rr=r*g.uniform(.75,1.25); t=np.linspace(0,1,n); an=ph+s*t*turn*2*math.pi; rho=rr*(1-.80*t); S.append(strand(p+np.outer(rho*np.cos(an),a)+np.outer(rho*np.sin(an),b)+np.outer(.012*t-.004,m),[tube_*.9,tube_,tube_*.8]))
    return S
def ellpts(c,R,r,n,keep,seed=0):
    """quasi-regular points on an ellipsoid with keep(local unit vectors)->bool"""
    i=np.arange(n)+.5; y=1-2*i/n; ph=i*2.399963; s=np.sqrt(1-y*y); v=np.stack([s*np.cos(ph),y,s*np.sin(ph)],1); v=v[keep(v)]; r=np.asarray(r); nn=v/r; nn/=np.linalg.norm(nn,axis=1)[:,None]; return (v*r)@np.asarray(R).T+c,nn@np.asarray(R).T

# ================================================================ right group, assembled
FOOT_R=np.array([[-1.93,.28],[-1.93,.60],[-1.50,.70],[-.95,.58],[-.42,.47],[-.05,.35],[.22,.34],[.60,.48],[1.00,.54],[1.33,.46],[1.37,.10],[1.27,-.20],[.90,-.45],[.30,-.64],[-.30,-.71],[-.90,-.60],[-1.50,-.25],[-1.86,.03]])
def polydist(P,Q):
    """signed distance in the xz plane to the closed polygon Q (negative inside)"""
    x,z=P[:,0],P[:,2]; d=np.full(len(P),1e9); ins=np.zeros(len(P),bool); n=len(Q)
    for i in range(n):
        a,b=Q[i],Q[(i+1)%n]; e=b-a; wx,wz=x-a[0],z-a[1]; t=np.clip((wx*e[0]+wz*e[1])/(e@e),0,1); d=np.minimum(d,(wx-e[0]*t)**2+(wz-e[1]*t)**2); c=(a[1]>z)!=(b[1]>z); ins^=c&(x<(b[0]-a[0])*(z-a[1])/((b[1]-a[1]) if abs(b[1]-a[1])>1e-12 else 1e-12)+a[0])
    return np.where(ins,-1,1)*np.sqrt(d)
def roundpoly(Q,n=6,r=.35):
    out=[]; m=len(Q)
    for i in range(m):
        a,b,c=Q[i-1],Q[i],Q[(i+1)%m]; p,q=b+(a-b)*r,b+(c-b)*r
        for t in np.linspace(0,1,n): out.append((1-t)**2*p+2*t*(1-t)*b+t*t*q)
    return np.array(out)
def az(deg): a=math.radians(deg); return np.array([math.sin(a),0,math.cos(a)])        # horizontal direction with this azimuth (0 = +z, 90 = +x)
UP=np.array([0,1.,0])
def dolphin_a(P):
    """left dolphin: s along its axis (0 = tip of the snout, growing to the tail), v up, w sideways to the viewer"""
    a=az(-45); n=az(45); tip=np.array([-1.885,.655,.645]); q=P-tip; s=-(q@a); w=q@n; v=P[:,1]
    def se(sc,vc,wc,rs,rv,rw,e=2.25): f=(np.abs((s-sc)/rs)**e+np.abs((v-vc)/rv)**e+np.abs((w-wc)/rw)**e+1e-12)**(1/e); return (f-1)*min(rs,rv,rw)
    d=se(.62,.535,.0,.405,.395,.395)
    c=lambda p,q_,r0,r1: cone(np.stack([s,v,w],1),p,q_,r0,r1)
    d=smin(d,c((.78,.52,-.02),(1.45,.30,-.04),.345,.17),.10)                      # body running to the back
    # flaring upper lip: a hollow cone cut by the mouth plane
    top=np.interp(s,[-.02,.0,.03,.06,.10,.155,.20,.24,.32],[.655,.660,.640,.624,.613,.625,.655,.70,.80]); wm=np.interp(s,[-.03,.0,.03,.08,.16,.28,.42,.60],[.004,.022,.075,.15,.235,.315,.375,.395]); mp=.640-.965*s
    tv=mp+(top-mp)*np.sqrt(np.clip(1-(np.abs(w)/wm)**2.4,0,1)); lip=np.maximum(np.maximum((v-tv)*.72,(mp-v)*.72),np.abs(w)-wm); lip=np.where(s<.55,lip,.05+np.clip(s-.55,0,1)); d=smin(d,lip,.045)
    d=smax(d,np.where(s<.62,(mp-.012-v)*.72,-1),.012)
    return d
def dolphin_a_lip():
    a=az(-45); n=az(45); tip=np.array([-1.885,.655,.645]); T=np.linspace(-1,1,33); S=[]; pts=[]
    for t in T: k=abs(t); s=.415*k**1.55; w=np.interp(s,[-.03,.0,.03,.08,.16,.28,.42,.60],[.004,.022,.075,.15,.235,.315,.375,.395])*math.copysign(1,t); pts.append(tip-a*s+n*w*1.0+UP*(.640-.965*s-.655)+UP*.006)
    pts=np.array(pts); r=np.interp(np.abs(T),[0,.12,.5,1],[.017,.024,.028,.024]); return bundle([strand(pts,r)],k=.004)
FLIP=dict(q=curve([[-1.475,.375,.700],[-1.33,.385,.665],[-1.13,.360,.565],[-.955,.345,.455]],12),n=curve([[.55,.35,.75],[.60,.32,.73],[.66,.25,.71],[.70,.2,.68]],12))
def flipper_a(P): return leaf(P,FLIP['q'],FLIP['n'],[.026,.062,.086,.090,.076,.040],[.016,.022,.024,.022,.020,.015],ribs=4,rib=.0062,cup=.10,edge=.62)
def tailfin_b(P):
    e=np.array([.55,0,-.835]); B=np.array([1.150,0,-.045]); pt=lambda u,v,o=0:B+e*(u-.692)+UP*(v-.012)+az(57)*o
    q=curve([pt(.535,.355,-.02),pt(.655,.330,.0),pt(.735,.385,.015),pt(.750,.500,.02),pt(.716,.600,.02),pt(.655,.652,.03),pt(.605,.668,.045)],30)
    return leaf(P,q,az(57),[.080,.098,.112,.108,.092,.062,.040,.016],[.050,.058,.056,.050,.042,.033,.024,.015],ribs=4.4,rib=.0125,cup=.10,edge=.74,phase=.12)
def dolphin_b(P):
    d=ellipsoid(P,(.48,.285,-.11),(.43,.375,.37),rot('y',14)); d=smin(d,ellipsoid(P,(.10,.30,-.20),(.36,.27,.32)),.10); d=smin(d,cone(P,(.80,.27,-.13),(1.12,.17,-.03),.23,.11),.08); d=smin(d,cone(P,(1.10,.10,.0),(1.17,.24,-.05),.13,.09),.06); d=smin(d,cone(P,(.98,.285,.14),(1.22,.262,.02),.022,.030),.02); return smin(d,box(P,(.930,.285,.165),(.068,.112,.056),rot('y',50)@rot('z',7),r=.052),.05)
def foam_(P,seed,amp=.05,f=5.2):
    """foam carved in stone: rounded lumps with sharp creases, smaller ones on top"""
    w=.075*np.stack([noise(P,3.6,seed+k) for k in range(3)],1); n=np.abs(noise(P+w,f,seed+9)); n2=np.abs(noise(P+w*1.5,f*2.3,seed+19)); n3=noise(P,30,seed+29); return -amp*(1.9*n**.8+.62*n2**.85+.10*n3-.62)
def swell(P,seed,amp=.05,ang=28,f=6.5):
    """running water carved in stone: slanting crests, steep on the lower side, with fine lines along them"""
    a=math.radians(ang); w=noise(P,1.9,seed)*.75+noise(P,4.3,seed+3)*.35; t=(P[:,1]*math.cos(a)*1.25-P[:,0]*math.sin(a)+.55*P[:,2])*f+w*1.6; s=t-np.floor(t); h=np.where(s<.80,(s/.80)**1.6,((1-s)/.20)**.7); k=np.floor(t); am=.55+.45*np.sin(k*2.4+P[:,0]*3.1+seed)
    l=np.abs(np.sin((t*3.1+noise(P,7,seed+5)*1.1)*math.pi))**.7; return -amp*(1.25*h*am+.16*l+.34*np.abs(noise(P,9,seed+11))+.14*noise(P,26,seed+13)-.45)
def base_r(P):
    Q=roundpoly(FOOT_R); e=polydist(P,Q); y=P[:,1]; x,z=P[:,0],P[:,2]
    top=np.interp(x,[-1.95,-1.7,-1.4,-1.0,-.75,-.4,-.10,.12,.35,.8,1.15,1.45],[.27,.33,.30,.25,.19,.185,.13,.11,.19,.24,.26,.20])-.10*np.exp(-((x-.08)/.20)**2-((z-.36)/.16)**2); m=np.abs(np.maximum(e,y-top))<.16; d=smax(e+.030*np.clip((y-.02)/.25,0,1)-.012,y-top,.06)
    if m.any(): p=P[m]; w=.16*np.stack([noise(p,2.3,61),noise(p,2.3,62),noise(p,2.3,63)],1); d[m]=d[m]+(.42*foam_(p,5,.052,6.5)+.85*swell(p+w,41,.044,10,6.2)*(1-.55*sst(x[m],.35,.7)))*(.50+.50*sst(y[m],.02,.13))
    return smax(d,-.045-y,.004)
def embrace_heads(m):
    """the two heads of the right group: the old man (bald, furrowed, bowed, broad beard), the mass of hair he presses his temple on, his left hand in it"""
    import heads
    c2=np.array([-.662,1.243,.055]); a2=unit([.641,.749,.169]); a1=unit(np.array([.768,-.627,-.134])-a2*(np.array([.768,-.627,-.134])@a2)); R2=np.stack([a2,a1,np.cross(a2,a1)],1); r2=np.array([.238,.193,.225])
    lobe=lambda P:ellipsoid(P,(-.475,1.368,.06),(.12,.075,.13),rot('z',-14))
    skull=lambda P:smin(ellipsoid(P,c2,r2*.985,R2),lobe(P),.05)
    h_=slocks(c2,R2,r2*.995,(.97,-.05,.10),n=170,seed=4,ln=(.55,.95),wav=(.55,1.3),w=.0145,rs=.0066,start=(.10,2.6),curl=2.4,m=4,steps=18,lift=.02)+slocks(c2,R2,r2*1.03,(.97,-.05,.10),n=170,seed=9,ln=(.60,1.05),wav=(.60,1.3),w=.0150,rs=.0070,start=(.10,2.6),curl=3.0,m=4,steps=18,lift=.07)
    cl=np.array([-.475,1.368,.06]); Rl=rot('z',-14); h_+=slocks(cl,Rl,(.125,.080,.135),(.9,.35,.0),n=60,seed=3,ln=(.7,1.3),wav=(.5,1.2),w=.0140,rs=.0066,start=(.1,2.2),curl=2.6,m=4,steps=18,lift=.05)
    hb_=bundle(h_,k=.0045)
    V,F=heads.build('H'); hg=mesh_grid(V,F,.0028,.04); k=1.43; Rh=rot('y',15)@rot('x',68)@rot('z',14); C=np.array([-.156,1.346,.267]); H=C-Rh@np.array([0,.012,-.004])*k
    X=lambda a,b,c:H+Rh@np.array([a,b,c])*k
    def skullH(L,i): return smin(ellipsoid(L,(.0015,.014,-.006),(.090+i,.092+i,.101+i)),ellipsoid(L,(.0015,-.035,-.002),(.080+i,.085+i,.088+i)),.02)
    def hd(P):
        L=(P-H)@Rh/k; q=L-[.0,-.02,-.02]; d=sample(hg,L,.04); x,y,z=np.abs(L[:,0]-.0015),L[:,1],L[:,2]; w=sst(y,.022,.040)*sst(z+.55*(y-.05),-.055,-.020)*(1-sst(x,.066,.084)); d=d*(1-w)+w*skullH(L,.0035)
        cr=y+1.1*x*x-.10*L[:,0]*x; d=d-(.0021+.0006*np.sin(L[:,0]*90))*np.cos((cr-.0405+.0012*np.sin(L[:,0]*70+y*90))*2*math.pi/.0150)*sst(y,.024,.034)*(1-sst(y,.066,.082))*sst(z,.03,.06)*(1-sst(x,.045,.072))          # furrows of the forehead
        for s in (-1,1): d=smin(d,ellipsoid(L,(.0015+s*.031,.0195,.0905),(.030,.0085,.0125),rot('z',s*-7)@rot('y',s*17)),.008); d=smin(d,ellipsoid(L,(.0015+s*.046,-.028,.070),(.021,.015,.021)),.012)
        return np.maximum(np.maximum(d,-L[:,1]-.092-.62*L[:,2]),np.linalg.norm(q,axis=1)-.172)*k
    g=np.random.default_rng(3); B=[]
    ends=np.array([-.262,.945,.150]); bw=np.array([math.cos(math.radians(35)),0,-math.sin(math.radians(35))]); bn=az(35)
    bcore=lambda P:smin(ellipsoid(P,(-.272,1.085,.138),(.088,.135,.040),np.stack([bw,UP,np.cross(bw,UP)],1)),cone(P,X(0,-.095,.055),[-.25,1.13,.145],.060,.055),.05)
    for i in range(46):
        s=((i*.61803)%1.)*2-1; lay=i%3; a=X(s*.060,-.068-.030*(lay==1)-.045*(lay==2)*(1-s*s*.6),.088-.050*s*s-.012*(lay==2)); e=ends+bw*(s*.070)+[0,.135*abs(s)**1.6+.03*g.random()+.045*(lay==0),0]+bn*(.010+.012*(lay==0)); mid=(a*.45+e*.55)+bw*(s*.030)+[0,.012,0]+bn*(.036*(1-.6*s*s)+.010*(lay==0)); q=curve([a,(a+mid)/2+bn*.018,mid,(mid+e)/2+bn*.008,e],18); T_=np.linspace(0,1,18); q=q+np.outer(np.sin(T_*9.0+i*1.3)*(.004+.009*T_),bw); B+=ribbon(q,bn,.0125*g.uniform(.8,1.2),.0060,4,ph=i)
    for s in (-1,1):
        for j in range(4): q=curve([X(.004*s,-.050-.004*j,.116),X(.022*s,-.057-.006*j,.110-.002*j),X(.040*s,-.075-.010*j,.092),X(.050*s,-.105-.012*j,.074)],12); B.append(strand(q,[.004*k,.0052*k,.0050*k,.0025*k]))
    beard_=bundle(B,k=.0045)
    beard=lambda P:smin(beard_(P),bcore(P)+.006,.006)
    hc=[.0015,-.004,-.018]; wr=slocks(X(*hc),Rh,np.array([.087,.086,.094])*k,(0,1,-.05),n=90,seed=6,ln=(.35,.6),wav=(.5,1.),w=.0100,rs=.0052,start=(1.15,2.3),curl=2.6,m=3,steps=12,lift=.06)
    wr=[q for q in wr if ((q[0]-H)@Rh[:,2]).max()<.012*k]
    wreath=bundle(wr,k=.004)
    W=np.array([-.497,1.012,.135]); kn=np.array([[-.571,1.080,.2115],[-.5305,1.093,.2065],[-.480,1.100,.201],[-.444,1.100,.181]]); tp=np.array([[-.560,1.198,.236],[-.522,1.210,.232],[-.468,1.232,.222],[-.438,1.212,.191]]); surf=lambda P:skull(P)-.012
    kn=onto(surf,kn,.010); tp=onto(surf,tp,.006); mids=onto(surf,(kn+tp)/2,.020)
    S=[]
    for a,b,c in zip(kn,mids,tp): S.append(strand([W,(W+a)/2+az(40)*.010,a],[.036,.031,.0205])); S.append(strand(curve([a,b,c],7),[.0215,.0180,.0195,.0165,.0135]))
    th=onto(surf,np.array([[-.431,1.060,.166],[-.395,1.110,.175],[-.370,1.158,.172]]),.021); S.append(strand([W,th[0],th[1],th[2]],[.036,.027,.0215,.0150]))
    hand=bundle(S,k=.008)
    hair2=lambda P:smax(smin(skull(P),hb_(P),.006),.0025-hand(P),.008)
    old=lambda P:smin(hd(P),wreath(P),.004)
    neck=[([-.125,1.28,.045],X(.0,-.055,-.035),.092,.082),([-.06,1.265,.09],X(.035,-.06,-.03),.075,.06),([-.20,1.265,.01],X(-.035,-.06,-.03),.075,.06)]
    return dict(hand=hand,hd=old,beard=beard,skull=skull,hair2=hair2,neck=neck,H=H,c2=c2,W=W)
def right_parts(h=.0065):
    import heads
    r=man_pose(mp_rig()); body0=r.field(h); m=MAN; gr=[(np.array([.085,1.0,.045]),.11),(np.array([-.19,.43,.20]),.10),(np.array([-.19,.43,.20]),.06),(np.array([-.17,.66,.10]),.12),(np.array([-.255,.60,.03]),.12),(np.array([.02,.68,-.02]),.09),(np.array([-.06,.50,.14]),.09)]
    def body(P):
        d=body0(P)
        for c,q in gr: e=np.linalg.norm(P-c,axis=1); k=e<q*2.2; d[k]=d[k]+.022*np.exp(-(e[k]/q)**2)
        k=np.linalg.norm(P-m['knL'],axis=1)<.20
        for n_,r_ in ((unit([-.62,-.78,.10]),.082),(unit([-.20,-.75,.62]),.084)): d[k]=smax(d[k],(P[k]-m['knL'])@n_-r_,.045)          # the scan knelt on a slab: round the knee
        return d
    print('body',r.X.min(0).round(2),r.X.max(0).round(2),flush=True)
    arm=arm_field(m['shL'],m['elL'],m['wrL'],np.array([.55,.1,.83]),bulk=1.12); armR=arm_field(m['shR'],[-.60,.96,-.55],[-.89,.93,-.44],np.array([-.3,.3,-.9]))
    e_=embrace_heads(m); hand,hd,beard,hair2,neck,H,c2=[e_[q] for q in ('hand','hd','beard','hair2','neck','H','c2')]
    # her body behind his raised thigh: torso of the Nymph, leaning to him
    import pieces
    TV,TF=pieces.piece('torso'); n0=np.array([pieces.SX,1.135,-.035]); p0=np.array([pieces.SX,.62,-.115]); n1=np.array([-.70,1.02,-.215]); p1=np.array([-.755,.36,-.43]); kt=np.linalg.norm(n1-p1)/np.linalg.norm(n0-p0); Rt=basis3(n1-p1,az(125))@basis3(n0-p0,[0,0,1]).T; TX=(TV-n0)@Rt.T*kt+n1; tg=mesh_grid(TX,TF,.008,.05); Fw=az(125); Lf=np.array([math.cos(math.radians(125)),0,-math.sin(math.radians(125))])
    sh_=n1-UP*.10-Fw*.02; s1,s2=sh_+Lf*.20,sh_-Lf*.20; arm2=arm_field(s1,[-.46,.86,-.56],[-.24,.86,-.40],np.array([.2,0,-1]),k=1.2,bulk=.80); arm3=arm_field(s2,[-.88,.72,-.10],[-.66,.66,-.02],np.array([-.8,0,.2]),k=1.2,bulk=.80)
    def torso2(P):
        d=sample(tg,P,.05)-.004; d=smin(d,cone(P,n1-UP*.03,c2+[-.02,-.08,-.06],.068,.062),.04)
        for q in (s1,s2): d=smin(d,smin(sphere(P,q,.074),cone(P,q,n1-UP*.05,.062,.05),.04),.05)
        d=smin(d,ellipsoid(P,p1+[0,-.06,0],(.24,.16,.22)),.06); return smin(smin(d,arm2(P),.03),arm3(P),.03)
    hL,kL,aL,tL,hR,kR=[m[q] for q in ('hipL','knL','anL','toL','hipR','knR')]; w1=np.array([-.12,.660,-.085]); Bw=basis3([.03,1,-.05],[math.cos(math.radians(-44)),.0,-math.sin(math.radians(-44))]); fd=unit(tL-aL)
    def hips(P):
        d=ellipsoid(P,w1+[.004,.0,-.008],(.203,.160,.186),Bw); d=smin(d,ellipsoid(P,hL+[.030,.012,-.020],(.150,.140,.150)),.06); d=smin(d,ellipsoid(P,hR+[-.0,.0,-.03],(.145,.140,.145)),.06); d=smin(d,cone(P,hL+[.0,.01,.0],hL+(kL-hL)*.62+[0,.004,0],.139,.116),.05)
        d=smin(d,cone(P,kL+[.02,-.030,-.005],kL+(aL-kL)*.45+[.0,-.005,.0],.080,.088),.03); d=smin(d,cone(P,kL+(aL-kL)*.45+[.0,-.005,.0],aL+[-.01,.0,.0],.088,.047),.03); d=smin(d,ellipsoid(P,kL+[-.004,-.010,.004],(.092,.084,.088)),.03); cu=unit(aL-kL); return smin(d,ell(P,kL+(aL-kL)*.40+[.0,-.024,.030],basis3(cu,UP),(.076,.215,.072)),.014)
    ft=basis3(fd,np.cross(fd,az(20))); toes=bundle([strand([aL+[.0,-.01,.01],aL+fd*.16+np.cross(fd,az(20))*(.030-.016*q),aL+fd*(.300-.014*abs(q-.6)**1.3)+np.cross(fd,az(20))*(.046-.0225*q)-az(35)*.006],[.040,.027,.0180-.0014*q]) for q in range(5)],k=.005)
    def foot(P): d=smin(sphere(P,aL+[.012,.005,-.012],.046),ell(P,aL+fd*.10+az(200)*.012,ft,(.050,.125,.040)),.03); d=smin(d,sphere(P,aL-fd*.045+[-.0,.0,-.03],.040),.035); return smin(d,toes(P),.018)
    # drapery between the thighs, strip between knee and dolphin, cloth below the hip
    fold=lambda p,r,n=9:strand(curve(p,n),r)
    hb=lambda P:np.minimum(hips(P),body(P))
    crumple=lambda fn,a=.0045,q=5:(lambda P:fn(P)+a*(noise(P,13,q)+.6*noise(P,27,q+1)))
    la=kR+(hR-kR)*.20; lb=hR+np.array([.035,.02,.06]); lu=unit(lb-la); lL=np.linalg.norm(lb-la); l1=unit(np.cross(lu,UP)); l2=np.cross(lu,l1)
    def lap(P):                                  # cloth over the raised thigh, its folds run along the thigh
        q=P-la; t=np.clip(q@lu/lL,0,1); w=q-np.outer(t*lL,lu); r_=np.linalg.norm(w,axis=1); ph=np.arctan2(w@l2,w@l1); R_=np.interp(t,[0,.25,.6,1],[.080,.101,.112,.120]); fo=.0075*np.cos(5*ph+1.9*np.sin(3.5*t+.4)+.6)+.0045*np.cos(9*ph-2.6*t+1.)+.002*np.cos(17*ph+5*t); return (r_-R_-fo*sst(t,.0,.22))*.8
    tu=np.linspace(0,1,27); Ae=curve([[-.945,.660,.180],[-.905,.712,.195],[-.850,.738,.200],[-.795,.738,.205],[-.745,.700,.210]],27); Be=curve([[-1.010,.180,.300],[-.935,.170,.340],[-.855,.178,.332],[-.785,.195,.310],[-.725,.240,.285]],27); Sa=[]; tt=np.linspace(0,1,15)
    for u,a_,b_ in zip(tu,Ae,Be): ph=2*math.pi*(.55*u+2.5*u**2.2)+.9*np.sin(2.6*tt+2.2*u)+.35*np.sin(6.1*tt+7*u); dp=(.013+.021*u)*(.55+.55*tt); Sa.append(strand(a_*(1-tt)[:,None]+b_*tt[:,None]+az(38)*(dp*np.cos(ph)*(1+.25*math.sin(9*u))-.010*np.sin(math.pi*tt)+.02*u*0)[:,None],[.013,.0165,.0165,.015]))
    clothA=crumple(bundle(Sa,k=.020),.0045)         # hangs between knee and dolphin
    clB=sheet([[.045,.590,-.235],[.095,.610,-.170],[.150,.612,-.110]],[[.150,.060,.270],[.215,.050,.300],[.300,.080,.325]],18,unit([.45,.62,.64]),r=.0150,bow=.150,fold=(2.9,.015,.2),grow=(.6,1.1),k=.016,wob=.8)      # below his hip over the second dolphin
    clothB=clB; lipA=dolphin_a_lip()
    # jaw, foam under the snout
    a=az(-45);n=az(45); tip=np.array([-1.885,.655,.645]); A=lambda s,v,w:tip-a*s+n*w+UP*(v-.655)
    jaw=bundle([strand([A(.42,.22,.20),A(.27,.30,.17),A(.14,.352,.09),A(.10,.365,0),A(.14,.352,-.09),A(.27,.30,-.17),A(.42,.22,-.20)],[.05,.045,.036,.030,.036,.045,.05])],k=.01)
    foam=[]; g=np.random.default_rng(8)
    for i in range(26): foam.append(A(.0+.20*g.random(),.10+.22*g.random(),-.22+.46*g.random()))
    foam=np.array(foam); fr=g.uniform(.018,.040,len(foam)); mounds=lambda P:smin(smin(ellipsoid(P,(.58,.19,.27),(.37,.150,.135)),ellipsoid(P,(1.10,.13,.20),(.24,.115,.24)),.05),ellipsoid(P,(1.17,.09,-.12),(.12,.13,.15)),.05)
    lg=[]; g=np.random.default_rng(21)                   # crests of foam: ragged ledges with drilled hollows below
    for x0,x1,y0,y1,z0,z1,n_ in ((.20,.92,.262,.235,.355,.335,30),(.50,1.30,.150,.140,.470,.420,32),(1.02,1.36,.20,.215,.36,.10,16),(-1.80,-.98,.225,.215,.690,.545,30),(-1.72,-.60,.120,.110,.745,.560,36)):
        t=np.linspace(0,1,n_); q=np.stack([x0+(x1-x0)*t,y0+(y1-y0)*t+.016*np.sin(t*23+x0*9)+.012*np.sin(t*51),z0+(z1-z0)*t+.014*np.abs(np.sin(t*31+x0*5))],1)+g.normal(0,.004,(n_,3)); lg.append(strand(q,np.r_[.008,g.uniform(.014,.030,n_-2),.008]))
    lg=[strand(onto(base_r if i>2 else (lambda P:smin(base_r(P),mounds(P),.05)),np.vstack([q[0],q[1][-1:]]),-.006),np.r_[q[2],q[3][-1:]]*.85) for i,q in enumerate(lg)]; ledges=bundle(lg,k=.03); hx=np.stack([g.uniform(.22,1.25,16),g.uniform(.10,.24,16),np.zeros(16)],1); hx[:,2]=np.interp(hx[:,0],[.2,.6,1.0,1.3],[.375,.45,.44,.30])-.35*(hx[:,1]-.12)
    Rs=np.stack([n,UP,a],1); snout=lambda P:smin(ellipsoid(P,A(.33,.15,.0),(.150,.115,.15),Rs),ellipsoid(P,A(.36,.12,.14),(.13,.11,.12),Rs),.05)+.75*foam_(P,81,.046,8.5)+.3*swell(P,83,.04,12,7.)
    seat=lambda P:ellipsoid(P,(-.38,.07,-.01),(.36,.200,.23))+.7*foam_(P,55,.045,6.5)
    def foamf(P):
        d=smin(smin(snout(P),ledges(P),.015),seat(P),.02); m=mounds(P); k=np.abs(m)<.12; p=P[k]; m[k]=m[k]+foam_(p,71,.060,8.)*.9+.012*fbm(p,17,3,77)+.12*swell(p,41,.04,10,7.)
        d=smin(d,m,.025)
        for q in hx[::2]: d=smax(d,.014-np.linalg.norm((P-q)*[1,1,.45],axis=1),.012)
        return d
    SL,SR=m['shL'],m['shR']
    def shoulder(P):
        N57=basis3([.0,1,.0],az(62)); d=ellipsoid(P,SL+[-.02,-.01,-.02],(.105,.115,.105)); d=smin(d,cone(P,SL+[-.01,.02,-.03],[-.075,1.265,.02],.088,.075),.05)                  # joint, trapezius
        d=smin(d,cone(P,SL+[-.03,-.05,.0],[-.14,1.03,.10],.085,.080),.05)                                                                                  # pectoral
        d=smin(d,ellipsoid(P,SL+[.022,-.075,-.115],(.105,.105,.075),basis3([.0,1,-.1],az(78))),.04)                                                          # infraspinatus, teres
        d=smin(d,cone(P,SL+[.020,-.16,-.12],[-.005,.80,-.045],.088,.092),.05); d=smin(d,cone(P,SL+[-.03,-.10,-.02],[-.03,.86,-.01],.085,.085),.06)              # latissimus, flank
        d=smin(d,cone(P,SR+[.02,-.02,.02],[-.24,1.02,.02],.085,.075),.05); return smin(d,cone(P,SR+[.03,-.04,-.02],[-.23,.92,-.13],.080,.080),.06)
    F_=dict(hips=(hips,[-.75,.18,-.42],[.24,.88,.52]),foot=(foot,[-.22,-.05,.0],[.28,.42,.62]),shoulder=(shoulder,[-.6,.60,-.4],[.26,1.42,.42]),body=(body,[-.95,-.1,-.65],[.35,1.45,.65]),arm=(arm,[-.75,.6,-.12],[.27,1.36,.42]),armR=(armR,[-1.15,.8,-.6],[-.2,1.36,.05]),hand=(hand,[-.68,.88,-.02],[-.28,1.32,.34]),head=(hd,H-.30,H+.30),beard=(beard,[-.48,.86,-.02],[.06,1.4,.50]),torso2=(torso2,[-1.1,-.05,-.75],[-.12,1.25,.12]),hair2=(hair2,c2-.38,c2+.42),lap=(lap,[-.72,.42,-.28],[-.03,.98,.36]),clothA=(clothA,[-1.12,.08,.02],[-.60,.82,.40]),clothB=(clothB,[-.02,.05,-.32],[.42,.74,.48]),dolA=(dolphin_a,[-2.02,-.05,-.75],[-.45,1.0,1.1]),lipA=(lipA,[-2.0,.15,.25],[-1.2,.75,1.0]),flip=(flipper_a,[-1.6,.2,.3],[-.8,.56,.85]),jaw=(jaw,[-2.0,.1,.1],[-1.2,.45,.9]),foam=(foamf,[-2.05,-.06,-.34],[1.52,.46,.95]),dolB=(dolphin_b,[-.35,-.1,-.62],[1.35,.75,.45]),tail=(tailfin_b,[.9,.05,-.45],[1.5,.78,.3]))
    return F_,neck,r
def Caps_spheres(P,c,r):
    d=np.full(len(P),.2)
    for q,s in zip(c,r): d=smin(d,np.linalg.norm(P-q,axis=1)-s,.02)
    return d
def right_field(F_,neck):
    G=lambda n,P:boxed(F_[n][0],P,F_[n][1],F_[n][2])
    nub=lambda P:ellipsoid(P,(-1.325,.915,.10),(.075,.045,.022),rot('y',-45))
    def f(P):
        d=base_r(P); a=G('dolA',P); a=smin(a,nub(P),.03); d=smin(d,smin(a,G('lipA',P),.014),.02); d=smin(d,G('flip',P),.010); d=smin(d,G('jaw',P),.02); d=smin(d,G('foam',P),.03)
        b=G('dolB',P); d=smin(d,b,.03); d=smin(d,G('tail',P),.022)
        m=smin(smin(G('body',P),G('hips',P),.035),G('shoulder',P),.045); m=smin(m,G('foot',P),.02); m=smin(m,G('arm',P),.030); m=smin(m,G('armR',P),.04)
        nk=np.full(len(P),.2); k=np.linalg.norm(P-[-.15,1.33,.1],axis=1)<.42
        for p,q,r0,r1 in neck: nk[k]=smin(nk[k],cone(P[k],p,q,r0,r1),.02)
        hd=smin(G('head',P),G('beard',P),.007); m=smin(m,smin(nk,hd,.018),.03)
        m=smin(m,G('torso2',P),.015); m=smin(m,G('hair2',P),.005); m=smin(m,G('hand',P),.003)
        m=smin(m,G('lap',P),.014); m=smin(m,G('clothA',P),.010); m=smin(m,G('clothB',P),.012); return smin(d,m,.008)
    return f,dict(lo=[-2.06,-.055,-.86],hi=[1.56,1.62,.98])

# ================================================================ light mesh, unwrap, maps
def raster_(U,n): import bake; return bake.raster(U,n)
def fgrad(f,P,h): return np.stack([f(P+h*np.eye(3)[i])-f(P-h*np.eye(3)[i]) for i in range(3)],1).astype(float)
def nz(v): return v/np.maximum(np.linalg.norm(v,axis=1),1e-9)[:,None]
def chunks(fn,P,n=400000): return np.concatenate([fn(P[i:i+n]) for i in range(0,len(P),n)])
def focus_map(V,foc):
    """radial magnification around several points (keeps more triangles there when the mesh is thinned out). foc: [(centre, r0, r1, gain)]"""
    J=[]
    for c,r0,r1,g in foc:
        rr=np.linspace(0,4,1600); gg=np.cumsum(np.concatenate([[0],(1+g*(1-sst(rr[1:],r0,r1)))*np.diff(rr)])); dv=V-c; q=np.linalg.norm(dv,axis=1); V=np.asarray(c)+dv*(np.interp(q,rr,gg)/np.maximum(q,1e-9))[:,None]; J.append((c,rr,gg))
    def back(W):
        for c,rr,gg in J[::-1]: dv=W-c; q=np.linalg.norm(dv,axis=1); W=np.asarray(c)+dv*(np.interp(q,gg,rr)/np.maximum(q,1e-9))[:,None]
        return W
    return V,back
def visible(V,F,n=220,ground=None):
    """share of directions from which each face can be seen (outside the group)"""
    import kit
    T=V[F]; c=T.mean(1); nn=nz(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0])); a,_=kit.occlusion(c+nn*.002,nn,V,F,64,6.,False); return a
def unwrap(V,F,px,pad=10,cost=8.,dev=.6):
    import xatlas
    A=xatlas.Atlas(); co=xatlas.ChartOptions(); co.max_cost=cost; co.normal_deviation_weight=dev; co.max_iterations=4; co.straightness_weight=2.; co.roundness_weight=.2; co.normal_seam_weight=.5; po=xatlas.PackOptions(); po.padding=pad; po.resolution=px; po.bilinear=True; po.bruteForce=False; po.rotate_charts_to_axis=True
    A.add_mesh(V.astype(np.float32),F.astype(np.uint32)); A.generate(co,po); vm,I,U=A[0]; print('  atlas %dx%d, charts %d, use %.2f'%(A.width,A.height,A.chart_count,A.utilization if np.isscalar(A.utilization) else A.utilization[0]),flush=True); return I.astype(np.int64),U[I.astype(np.int64)].astype(np.float64),vm,A.chart_count
def finalize(name,f,I,rockd,foc,mat,mapname,OUT,px=1536,tris=24650,hi=.0072,shift=(0,0,0),scale=1.,rockshare=1.,clouds=(),log=print):
    """-> kit.Part"""
    import bake,kit,props,time; from scipy.ndimage import distance_transform_edt,gaussian_filter; t0=time.time()
    V,F,_=polygonise(f,I['lo'],I['hi'],hi,chunk=300000); del _; V,F=biggest(V,F); log('%s fine mesh %d  %.0f s'%(name,len(F),time.time()-t0),flush=True)
    M,back=focus_map(V,foc); LV,LF,_=props.decimate(M,F,int(tris*1.05)); LV=back(LV); AV,AF,_=props.decimate(V,F,70000); del M
    # back onto the exact surface
    for _ in range(3): G=chunks(lambda P:fgrad(f,P,.002),LV)/.004; l2=np.maximum((G*G).sum(1),.09); d=chunks(f,LV); LV=LV-G*(np.clip(d,-.01,.01)/l2)[:,None]*.8
    y0=LV[:,1].min(); LF=LF[~(LV[LF][:,:,1]<y0+.007).all(1)]; vis=visible(LV,LF); drop=vis<.012; log('  unseen faces',int(drop.sum())); LF=LF[~drop]; LV,LF=biggest(LV,LF,minfrac=.004); log('  light mesh',len(LF),'%.0f s'%(time.time()-t0),flush=True)
    N=vnormals(LV,LF)
    # labels: rock and waves take the common marble
    c=LV[LF].mean(1); lab=rockd(c)>0          # True: own map
    e=np.concatenate([LF[:,[0,1]],LF[:,[1,2]],LF[:,[2,0]]]); 
    for _ in range(4):
        cnt=np.zeros(len(LV)); tot=np.zeros(len(LV)); 
        for j in range(3): np.add.at(cnt,LF[:,j],lab.astype(float)); np.add.at(tot,LF[:,j],1.)
        lab=(cnt/np.maximum(tot,1))[LF].mean(1)>.5
    own=LF[lab]; rock=LF[~lab]; ix,inv=np.unique(own,return_inverse=True); OV=LV[ix]; OF=inv.reshape(-1,3); ON=N[ix]; log('  own map %d, rock %d'%(len(own),len(rock)))
    SV=smooth(OV,OF,14,.55,-.50); crumb=np.zeros((0,3),int)
    for it in range(3):
        If,U,vm,nch=unwrap(SV,OF,px)
        if it==2 or nch<150: break
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
        n2=len(vm); gr=coo_matrix((np.ones(3*len(If)),(np.r_[If[:,0],If[:,1],If[:,2]],np.r_[If[:,1],If[:,2],If[:,0]])),(n2,n2)); nc,l=connected_components(gr,False); ch=l[If[:,0]]; small=np.bincount(ch,minlength=nc)[ch]<(12 if it==0 else 7)
        if not small.any(): break
        crumb=np.vstack([crumb,ix[OF[small]]]); OF=OF[~small]
    rock=np.vstack([rock,crumb]); log('  %d faces of tiny charts moved to the common marble'%len(crumb))
    # shading of all vertices
    a,ins=kit.occlusion(LV,N,LV,LF,96,.55,float(y0)); a2,_=kit.occlusion(LV,N,LV,LF,64,.12,False); occ=np.clip(a*1.08,0,1)*(.35+.65*np.clip(a2*1.1,0,1)); g=np.clip(occ,.10,1.)
    # maps
    F3=vm.astype(np.int64)[If]; ID,B=bake.raster(U,px); ys,xs=np.nonzero(ID>=0); t=ID[ys,xs]; b=B[ys,xs]; P=np.einsum('ij,ijk->ik',b,OV[F3[t]]); Nn=nz(np.einsum('ij,ijk->ik',b,ON[F3[t]])); Q=P.copy()
    for _ in range(2): G=chunks(lambda P:fgrad(f,P,.0015),Q)/.003; Q=Q-G*(np.clip(chunks(f,Q),-.012,.012)/np.maximum((G*G).sum(1),.09))[:,None]
    H=nz(chunks(lambda P:fgrad(f,P,.0014),Q)); bad=np.einsum('ij,ij->i',H,Nn)<.10; H[bad]=Nn[bad]; log('  normals %.0f s'%(time.time()-t0),flush=True)
    for CP,CN in clouds:
        from scipy.spatial import cKDTree
        d,i=cKDTree(CP).query(Q,k=3,distance_upper_bound=.007,workers=2); ok=np.isfinite(d[:,0]); ii=np.minimum(i[ok],len(CP)-1); w=np.where(np.isfinite(d[ok]),1/(d[ok]+4e-4),0); q=nz((CN[ii]*w[...,None]).sum(1)); k=np.clip(1-(d[ok,0]-.002)/.0035,0,1)*np.clip((np.einsum('ij,ij->i',q,H[ok])-.5)/.25,0,1); H[ok]=nz(H[ok]*(1-k[:,None])+q*k[:,None])
    H=nz(H+.0*Nn); fine=stone_grain(Q); H=nz(H+fine-H*np.einsum('ij,ij->i',fine,H)[:,None]); T,Bt=bake.tangents(OV,F3,U,t,Nn); m=np.linalg.solve(np.stack([T,Bt,Nn],2)+1e-9*np.eye(3),H[...,None])[...,0]; m[:,2]=np.maximum(m[:,2],.15); m=nz(m)
    im=np.zeros((px,px,3),np.float32); im[...,2]=1; im[ys,xs]=m; miss=ID<0; _,(iy,ix_)=distance_transform_edt(miss,return_indices=True); im=im[iy,ix_]
    k=2; sel=(ys%k==0)&(xs%k==0); sn=nz(H[sel]*.3+Nn[sel]*.7); ao1,bur=kit.occlusion(Q[sel]+sn*.0045,sn,AV,AF,48,.10,False); A=np.full((px//k,px//k),np.nan); A[ys[sel]//k,xs[sel]//k]=np.where(bur,np.nan,np.clip(.38+.68*ao1,.38,1)); mi=np.isnan(A); _,(iy,ix_)=distance_transform_edt(mi,return_indices=True); A=gaussian_filter(A[iy,ix_],.7)
    save_maps(im,A,mapname,OUT); log('  maps %.0f s'%(time.time()-t0),flush=True)
    # part
    out=kit.Part(name); W=(LV-[0,y0,0]+np.array([shift[0],0,shift[2]]))*scale; OW=W[ix]; Cc=np.repeat(g[:,None],3,1)
    def prim(P,N,U,C,Fi):
        q=np.concatenate([np.round(P*1e5),np.round(N*500),np.round(U*1e5)],1).astype(np.int64); _,first,inv=np.unique(q,axis=0,return_index=True,return_inverse=True); return dict(P=P[first].astype('f4'),N=N[first].astype('f4'),U=U[first].astype('f4'),C=C[first].astype('f4'),I=inv.ravel().astype('u4'))
    out.prims[mat]=prim(OW[F3].reshape(-1,3),ON[F3].reshape(-1,3),U.reshape(-1,2)*[1,-1]+[0,1],Cc[ix][F3].reshape(-1,3),None)
    if len(rock):
        GN=nz(chunks(lambda P:fgrad(f,P,.009),LV)); GN=nz(GN*.6+N*.4); ub=kit.boxuv(W,rock); NR=GN[rock]; NR[len(rock)-len(crumb):]=N[crumb]; out.prims['marble']=prim(W[rock].reshape(-1,3),NR.reshape(-1,3),ub.reshape(-1,2),Cc[rock].reshape(-1,3),None)
    out.tris=len(LF); out.lo=W[np.unique(LF)].min(0); out.hi=W[np.unique(LF)].max(0); log('%s: %d triangles (%d own), charts %d, %s %s  %.0f s'%(name,len(LF),len(OF),nch,out.lo.round(3),out.hi.round(3),time.time()-t0),flush=True); return out
def stone_grain(P):
    """weathered limestone: very soft pitting, as a tangential push of the normal"""
    e=.0022; amp=.00055; n=lambda Q:noise(Q,95,3)+.6*noise(Q,210,8)+.8*noise(Q,38,5); b=n(P); return -amp/e*np.stack([n(P+e*np.eye(3)[i])-b for i in range(3)],1)*.55
def save_maps(im,A,name,OUT):
    from PIL import Image
    a=np.clip((im[::-1]+1)*127.5+.5,0,255).astype(np.uint8)
    for q in (90,87,84,80,76,72,66):
        Image.fromarray(a).save(OUT+'%s_normal.jpg'%name,quality=q,subsampling=0,optimize=True)
        if os.path.getsize(OUT+'%s_normal.jpg'%name)<1.0e6: break
    for q in (88,82,76,70):
        Image.fromarray(np.clip(A[::-1]*255,0,255).astype(np.uint8)).save(OUT+'%s_ao.jpg'%name,quality=q,optimize=True)
        if os.path.getsize(OUT+'%s_ao.jpg'%name)<.3e6: break
    print('  maps kB',os.path.getsize(OUT+'%s_normal.jpg'%name)//1024,os.path.getsize(OUT+'%s_ao.jpg'%name)//1024,'q',q)
SITE=ROOT+'/site/assets/statues/'
def triton_group_r(OUT=SITE,**kw):
    F_,neck,r=right_parts(.006); f,I=right_field(F_,neck)
    G=lambda n,P:boxed(F_[n][0],P,F_[n][1],F_[n][2])
    def rockd(P): a=np.minimum(base_r(P),np.minimum(G('foam',P),G('jaw',P))); b=np.full(len(P),1.); [np.minimum(b,G(n,P),out=b) for n in F_ if n not in ('foam','jaw')]; return a-b
    foc=[(MAN['head'],.17,.42,.75),(MAN['head2'],.20,.42,.45),(np.array([-.64,1.10,.08]),.07,.2,.5)]
    return finalize('triton_group_r',f,I,rockd,foc,'marble_tritonr','tritonr',OUT,shift=(.28,0,.0),scale=.985,**kw)

# ================================================================ left group: the youth (Shepherd Boy, posed)
SB=dict(shR=[-.125,.775,-.28],elR=[-.13,.575,-.15],wrR=[-.08,.495,.005],haR=[-.072,.43,.07],shL=[.135,.785,-.335],elL=[.17,.66,-.41],wrL=[.20,.60,-.25],haL=[.19,.54,-.17],neck=[.02,.815,-.262],head=[.062,.905,-.187])
SB={k:np.array(v) for k,v in SB.items()}
def sb_body(P):            # Shepherd Boy: head, trunk and right arm with its hand; without staff, left arm, legs, tree
    m=SB; body=vor(P,[([.045,.47,-.235],[.03,.64,-.24],.125),([.03,.64,-.24],[.015,.755,-.27],.125),([.0,.785,-.29],[-.115,.775,-.285],.055),([.0,.785,-.29],[.11,.785,-.325],.055),([.02,.80,-.27],[.055,.90,-.19],.060),([.055,.90,-.19],[.07,.93,-.19],.125),(m['shR'],m['elR'],.055),(m['elR'],m['wrR'],.047)])
    out=vor(P,[(m['shL']+[.022,-.012,-.008],m['elL'],.062),(m['elL'],m['wrL'],.055),(m['wrL'],m['haL'],.06),([-.09,.685,-.125],[-.062,.47,.045],.017),([-.09,.70,-.135],[-.09,.62,-.085],.022)])
    trunk=np.maximum(smax((body-out)*.05,.618-P[:,1],.02),np.maximum(np.minimum(P[:,0]-.122,.69-P[:,1]),np.minimum(-.332-P[:,2],.65-P[:,1])))
    u=unit(m['elR']-m['shR']); arm=(vor(P,[(m['shR']+[0,-.03,.02],m['elR'],.050)])-1)*.045; cut=(P-m['shR'])@u-.120; return np.where(P[:,0]<-.092,np.maximum(np.minimum(trunk,arm),cut),np.minimum(trunk,np.maximum(arm,cut)))      # forearm and hand are modelled
SBS=np.array([[.045,.485,-.235],[.035,.60,-.235],[.025,.69,-.252],[.012,.765,-.278],[.018,.815,-.262]]); SBL=np.array([[.26,.0,-.05]]*5)
def sb_rig():
    m=SB; return Rig('ShepherdBoy',sb_body,[('sp',[.045,.47,-.235],[.02,.70,-.255],.12),('sp_',[-.07,.775,-.285],[.09,.785,-.32],.05),('neck',m['neck'],[.035,.845,-.24],.045),('head',[.05,.885,-.205],[.066,.92,-.18],.085),('upR',m['shR']+[-.004,-.045,.03],m['elR'],.045)],h=.0036,spread=70,amp=1.2)
BOY=dict(n=[[.335,.635,.085],[.225,.82,.125],[.145,.97,.160],[.085,1.095,.190],[.045,1.185,.225]],shR=[-.13,1.03,.355],elR=[.215,.765,.445],wrR=[.475,.555,.44],haR=[.62,.44,.475],shL=[.22,1.25,.02],elL=[.43,.985,.165],wrL=[.19,1.30,.205],fist=[.15,1.43,.15],head=[-.105,1.278,.455],knL=[.68,.715,.49],hipL=[.45,.655,.02],hipR=[.25,.575,.17],knR=[.32,.415,.535])
BOY={k:np.array(v,float) for k,v in BOY.items()}
def boy_pose(r,yaw=-38,pitch=10,roll=0,hs=1.84):
    m,q=SB,BOY; ls=unit([.39,.21,-.28]); lp=unit([.60,.20,-.42]); L=[lp,unit(lp*.7+ls*.3),unit(lp*.3+ls*.7),ls,ls]
    sp=spinemap(SBS,SBL,q['n'],L,[1.85,1.85,1.95,1.95,1.85],[1.85,1.85,1.9,1.9,1.8]); U,_,Vt=np.linalg.svd(sp.A[3]); R3=U@Vt
    Rh=rot('y',yaw)@rot(ls,pitch)@rot(az(35),roll)@R3; head=(Rh*hs,q['head']-Rh*hs@m['head']); nb=q['n'][4]; mid=(q['head']+nb)/2; ms=(m['head']+m['neck'])/2; U,_,Vt=np.linalg.svd(R3+Rh); Rn=U@Vt*1.78; neck=(Rn,mid-Rn@ms)
    def limb(p0,p1,q0,q1,s,R0,roll=0): R=align(R0@(m[p1]-m[p0]),q[q1]-q[q0]); R=rot(q[q1]-q[q0],roll)@R@R0*s; return R,(q[q0]+q[q1])/2-R@(m[p0]+m[p1])/2
    up=limb('shR','elR','shR','elR',1.85,R3); return r.pose(dict(sp=sp,sp_=sp,neck=neck,head=head,upR=up))

FOOT_L=np.array([[-1.60,.50],[-1.62,.76],[-1.30,.80],[-.80,.70],[-.25,.62],[.30,.60],[.92,.70],[1.40,.86],[1.72,.74],[1.88,.38],[1.90,.02],[1.62,-.26],[1.10,-.44],[.50,-.52],[-.10,-.48],[-.70,-.25],[-1.20,.10]])
DC=dict(o=np.array([1.340,0,.300]),a=az(39.5),n=np.array([math.cos(math.radians(39.5)),0,-math.sin(math.radians(39.5))]))      # dolphin with the open mouth: centre, facing, its left (right in the picture)
def dcP(w,v,d): return DC['o']+DC['n']*w+UP*v+DC['a']*d
DT=np.radians([-180,-110,-80,-50,-34,-22,-11,0,11,22,34,50,80,110,180]); DY=[.35,.345,.35,.365,.392,.448,.525,.558,.548,.498,.432,.396,.368,.348,.35]; DR=[.33,.355,.390,.430,.455,.475,.495,.505,.505,.497,.488,.478,.462,.41,.33]      # lip of the dolphin: height and reach round the head
from scipy.interpolate import PchipInterpolator
LIPY,LIPR=PchipInterpolator(DT,DY),PchipInterpolator(DT,DR)
def dolphin_c(P):
    q=P-DC['o']; w=q@DC['n']; d=q@DC['a']; v=P[:,1]; Q=np.stack([w,v,d],1); r=np.hypot(w,d); th=np.arctan2(w,d); yb=LIPY(th); rb=LIPR(th)
    dome=lambda y:.362*np.sqrt(np.clip(1-np.clip((y-.455)/.437,-1,1)**2,1e-4,1)); fl=np.clip(rb-dome(yb),0,.3); rs=dome(v)+fl*np.exp(-np.clip(v-yb,0,1)/.062)-.011*ga(v-yb,.082,.020)*(1-sst(np.abs(th),1.2,1.7))*(.55+.45*sst(th,-.6,.6)); sl=1/np.sqrt(1+(fl/.062*np.exp(-np.clip(v-yb,0,1)/.062))**2*.6)
    b=ellipsoid(Q,(0,.455,-.005),(.362,.437,.36)); skirt=smax((r-rs)*sl,yb-.030-v,.022); skirt=np.maximum(skirt,v-.86); b=smin(b,skirt,.035)
    b=smin(b,cone(Q,(.0,.38,-.10),(-.36,.05,-.74),.30,.14),.08); b=smin(b,ellipsoid(Q,(0,.200,.17),(.32,.15,.27)),.05)
    # mouth: half moon under the lip, its back wall hollow
    top=yb-.026; hol=np.maximum(np.maximum(v-top,.385-v),np.abs(w-.02)-.36); hol=smax(hol,.215+3.0*(w-.01)**2+3.2*(v-.45)**2-d,.02); b=smax(b,-hol,.010)
    jaw=smax(smax(np.abs(v-.352-.05*w-.05*np.clip(d-.3,0,1))-.026,np.abs(w-.005)-.205,.02),np.hypot(w/1.18,d-.16)-.318,.02); jaw=smax(jaw,.12-d,.02)-.003; b=smin(b,jaw,.010)
    return smax(b,-(np.maximum(np.maximum(np.abs(v-.300-.05*w)-.014,np.abs(w)-.19),.36-d)),.010)
def fan(P,o,ax,up,r0,r1,half,ribs,th=.028,rib=.010):
    """ribbed fin spreading like a shell from o along ax; up = its normal"""
    ax=unit(ax); up=np.asarray(up,float); up=unit(up-ax*(up@ax)); si=np.cross(up,ax); q=P-np.asarray(o,float); x=q@ax; y=q@si; z=q@up; r=np.hypot(x,y); a=np.arctan2(y,x); f=a/half; z=z-.10*(r/r1)**2*r1+.35*np.clip(r-.6*r1,0,1)*0
    e=np.abs(np.cos(f*ribs*math.pi/2))**.7; t=th*(1-.45*r/r1); d=np.abs(z+rib*(e-.6)*np.clip(r/r1*1.6,0,1))-t; rim=r1*(1-.022*(1-e)-.12*f*f); return np.maximum(np.maximum(d,(r-rim)*.9),np.maximum((np.abs(f)-1)*half*np.maximum(r,.03),r0-r))
def tailfin_d(P):
    e=np.array([.50,0,-.866]); B=np.array([-1.42,0,.44]); pt=lambda u,v,o=0:B+e*u+UP*v+az(60)*o
    q=curve([pt(-.035,.10,.0),pt(-.045,.27,.01),pt(-.010,.41,.02),pt(.085,.515,.03),pt(.215,.568,.05)],22); n=np.array([az(60)*.96-e*.25]*22)
    d=leaf(P,q,n,[.150,.155,.150,.130,.100,.066,.036,.016],[.060,.058,.053,.046,.039,.031,.024,.018],ribs=0,cup=-.40,edge=.75)
    H1=basis3([.10,1,.02],e); d=smax(d,-ellipsoid(P,pt(.065,.33,.105),(.085,.175,.075),H1),.030); return smax(d,-ellipsoid(P,pt(.045,.35,-.10),(.10,.18,.07),H1),.03)
def base_l(P):
    Q=roundpoly(FOOT_L); e=polydist(P,Q); y=P[:,1]; x=P[:,0]; top=np.interp(x,[-1.65,-1.4,-1.1,-.88,-.6,-.2,.3,.8,1.2,1.6,1.95],[.14,.19,.21,.27,.23,.20,.18,.19,.22,.22,.17]); m=np.abs(np.maximum(e,y-top))<.17; d=smax(e+.035*np.clip((y-.02)/.25,0,1)-.015,y-top,.07)
    if m.any(): p=P[m]; k=sst(x[m],.75,1.05); d[m]=d[m]+(swell(p,17,.050,24)*(1-k)+(.55*foam_(p,23,.050)+.6*swell(p,19,.04,34,6.))*k)*(.50+.50*sst(y[m],.0,.12))
    return smax(d,-.105-y,.004)
def left_parts(h=.0065):
    r=boy_pose(sb_rig()); body0=r.field(h); m=BOY; wu=unit(m['n'][2]-m['n'][1]); wc=m['n'][1]+(m['n'][2]-m['n'][1])*.20
    def body(P): return body0(P)+.050*(1-sst((P-wc)@wu,.0,.15))*(1-sst(P[:,1],.96,1.06))*sst(np.linalg.norm(P-m['elR'],axis=1),.08,.14)+.035*np.exp(-(((P-m['shR'])@unit(m['elR']-m['shR'])-.235)/.045)**2)*(1-sst(np.linalg.norm(P-(m['shR']+(m['elR']-m['shR'])*.55),axis=1),.11,.17))
    print('boy',r.X.min(0).round(2),r.X.max(0).round(2),flush=True)
    armR=arm_field(m['shR'],m['elR'],m['wrR'],np.array([-.8,.1,.5]),k=1.38,bulk=1.0); armL=arm_field(m['shL'],m['elL'],m['wrL'],np.array([.8,.2,-.5]),k=1.38,bulk=.98)
    W=m['wrR']; kn=[[.572,.500,.505],[.590,.492,.470],[.592,.485,.435],[.580,.482,.402]]; tp=[[.655,.408,.530],[.692,.408,.490],[.696,.402,.445],[.665,.402,.405]]
    handR=bundle(hand_strands(W,kn,tp,r=.0145,palm=.029,bend=.010,up=(.45,.85,.2))+[strand([W,[.555,.52,.40],[.575,.475,.375],[.600,.435,.372]],[.030,.022,.017,.013])],k=.011)
    # fist on the staff
    F0=m['fist']; sd=unit(np.array([.43,.84,.36])-F0); fr=basis3(sd,az(60)); fs=[]
    eu=np.array([.597,0,-.802]); fw=az(53); up_=-sd
    for i in range(4): c=F0+up_*(-.046+.031*i)+fw*.004*(i%2); q=[c-eu*.046-fw*.012+up_*.010,c-eu*.040+fw*.026+up_*.006,c-eu*.006+fw*.047,c+eu*.030+fw*.036-up_*.004,c+eu*.041+fw*.006-up_*.006,c+eu*.030-fw*.022-up_*.006]; fs.append(strand(curve(q,12),[.0165,.0185,.0180,.0165,.0155,.0135]))
    fs.append(strand([m['wrL'],(m['wrL']+F0)/2-eu*.016,F0-eu*.034-fw*.004+up_*.012],[.034,.037,.036])); fs.append(strand([F0-eu*.036-fw*.012-up_*.030,F0-eu*.018+fw*.038-up_*.066,F0+eu*.014+fw*.050-up_*.076],[.022,.0185,.0145])); fist_=bundle(fs,k=.007); fist=lambda P:smin(fist_(P),ellipsoid(P,F0-eu*.036-fw*.010,(.026,.055,.036),basis3(up_,eu)),.018)
    staff=lambda P:np.minimum(smin(cone(P,F0-sd*.068,F0+sd*.98,.024,.030),sphere(P,F0-sd*.066,.031),.01),1)
    # hips, thighs, tail
    P0=m['n'][0]; hL,hR,kL,kR=m['hipL'],m['hipR'],m['knL'],m['knR']; tail=curve([kR,[.05,.375,.475],[-.25,.310,.405],[-.60,.235,.335],[-1.0,.12,.33],[-1.36,.10,.42]],26); tr=np.interp(np.linspace(0,1,26),[0,.10,.25,.45,.65,1],[.148,.152,.128,.092,.075,.07]); tails=bundle([strand(tail,tr)],k=.05,far=.12)
    def legs(P):
        B1=basis3(m['n'][1]-P0,m['n'][1]*0+unit([.39,.21,-.28])); d=ellipsoid(P,P0+[.0,.0,.0],(.195,.165,.165),basis3(m['n'][1]-P0,unit([.60,.20,-.42]))); d=smin(d,ellipsoid(P,m['n'][1]+[-.012,.02,.0],(.158,.20,.118),B1),.07); d=smin(d,ellipsoid(P,(m['n'][1]+P0)/2+[.01,0,.01],(.162,.17,.125),B1),.05); d=smin(d,ellipsoid(P,m['n'][2]+[-.004,-.03,-.012],(.158,.18,.134),B1),.06); d=smin(d,ellipsoid(P,(-.08,1.105,.30),(.065,.050,.060)),.03); d=smin(d,cone(P,hL,kL+[-.01,.0,-.02],.128,.098),.05); d=smin(d,ellipsoid(P,kL+[.0,.005,.015],(.090,.092,.098)),.03); d=smin(d,cone(P,hR,kR+[.0,.02,-.05],.128,.115),.05)
        d=smin(d,tails(P),.045); d=smin(d,ellipsoid(P,kR+[.055,.045,.055],(.085,.10,.085)),.03); d=smin(d,ellipsoid(P,kR+[.02,-.06,.06],(.10,.07,.09)),.03)
        d=smin(d,ellipsoid(P,kR+[.040,.030,.118],(.060,.066,.040)),.022); d=smin(d,ellipsoid(P,kL+[-.004,.022,.066],(.055,.052,.045)),.02)
        t=P[:,0]+.35*(P[:,1]-.42)+.018*np.sin(P[:,1]*21); near=np.exp(-((P[:,1]-.40)/.16)**2)*(P[:,2]>.42)
        for x0,a,w_ in ((.215,.008,.016),(.150,.005,.022),(-.02,.003,.03)): d=d+a*ga(t,x0,w_)*near*np.clip(.6+.7*np.sin(P[:,1]*13+x0*40),0,1)
        return smin(d,cone(P,kL+[0,-.03,-.03],[.80,.30,.42],.088,.066),.03)
    # long hair combed from the crown over neck and shoulder: strands laid on the surface
    H=m['head']; Rh=r.M[r.names.index('head')][0]/np.linalg.norm(r.M[r.names.index('head')][0][:,0]); g=np.random.default_rng(6); hs=[]; bk=unit(Rh@np.array([.10,.25,-.97])); cr_=unit(Rh@np.array([-.05,1,-.15])); sd_=np.cross(cr_,bk)
    end=np.array([.115,1.19,.03]); bfn=lambda P:body(P)
    mane=lambda P:smin(cone(P,H+bk*.070-cr_*.005,H+bk*.155-cr_*.045,.098,.062),cone(P,H+bk*.155-cr_*.045,end,.062,.045),.04); hfn=lambda P:smin(body(P),mane(P),.05)
    for i in range(46):
        t=(i+.5)/46; al=(2*t-1)*1.30; pts=[]
        for u in np.linspace(0,1,7): v=cr_*math.cos(.55+u*1.15)+(bk*math.cos(al)+sd_*math.sin(al))*math.sin(.55+u*1.15); pts.append(H+v*.20)
        lng=.20+.13*g.random(); dn=unit(end-pts[-1]*.6-(H+bk*.17)*.4); pts+=[pts[-1]+dn*lng*.5,pts[-1]+dn*lng]; q=curve(pts,18); q=onto(hfn,q,.001+.004*(i%3)); w=np.linspace(0,1,18); q=q+np.outer(.006*np.sin(w*10+g.uniform(0,6))*w,sd_); hs.append(strand(q,[.007,.0145,.0165,.0165,.009]))
    hairL_=bundle(hs,k=.008); hairL=lambda P:smin(mane(P)+.004,hairL_(P),.006)
    fans=lambda P:np.minimum(fan(P,dcP(-.33,.36,.20),DC['n']*-.72+UP*-.30+DC['a']*.62,UP*.75+DC['a']*.62-DC['n']*.1,.02,.29,.80,7),fan(P,dcP(.33,.40,.14),DC['n']*.86+UP*-.62+DC['a']*-.10,UP*.72+DC['a']*.62+DC['n']*.45,.02,.325,.66,7))
    def crests(P):
        d=smin(ellipsoid(P,(-.90,.17,.36),(.23,.165,.17),rot('z',10)),ellipsoid(P,(-1.50,.07,.62),(.15,.105,.14)),.05); d=smin(d,ellipsoid(P,(.92,.30,.27),(.25,.25,.20)),.05); d=smin(d,ellipsoid(P,(1.56,.11,.12),(.26,.24,.32)),.05); d=smin(d,ellipsoid(P,(1.55,.06,.60),(.28,.20,.21)),.05); d=smin(d,ellipsoid(P,(-.30,.10,.52),(.45,.12,.12)),.05); d=smin(d,ellipsoid(P,(.22,.10,.22),(.55,.20,.22)),.05)
        m=np.abs(d)<.12; p=P[m]; k=sst(p[:,0],.75,1.05); d[m]=d[m]+swell(p,17,.042,24)*(1-k)+(.5*foam_(p,23,.045)+.6*swell(p,19,.038,34,6.))*k; return d
    weed=bundle([strand(curve([[x0,.28-.03*abs(i-2),.55+.012*(i%3)],[x0-.02+.03*(i%2),.17,.60+.012*(i%2)],[x0-.035+.03*(i%3),.05-.02*(i%2),.625]],8),[.016,.027+.006*(i%2),.012]) for i,x0 in enumerate((.16,.235,.29,.39,.455,.55))],k=.03)
    B3=lambda lo,hi:(np.asarray(lo),np.asarray(hi))
    return dict(body=(body,*B3([-.45,.5,-.3],[.5,1.62,.8])),armR=(armR,*B3([-.32,.42,.2],[.62,1.2,.66])),armL=(armL,*B3([.0,.86,-.2],[.60,1.45,.4])),handR=(handR,*B3([.40,.34,.3],[.76,.64,.6])),fist=(fist,*B3([.02,1.2,.02],[.32,1.56,.32])),staff=(staff,*B3([.05,.4,.05],[.65,1.6,.6])),legs=(legs,*B3([-1.55,-.05,-.30],[1.0,1.28,.80])),hair=(hairL,*B3([-.5,.95,-.1],[.4,1.6,.75])),dolC=(dolphin_c,*B3([.7,-.1,-.55],[1.95,.98,.95])),fans=(fans,*B3([.75,.05,-.2],[2.0,.6,1.05])),tail=(tailfin_d,*B3([-1.75,.0,.1],[-1.05,.66,.75])),crests=(crests,*B3([-1.8,-.08,-.35],[2.05,.62,1.05])),weed=(weed,*B3([.0,-.1,.4],[.7,.4,.75]))),r
def left_field(F_):
    G=lambda n,P:boxed(F_[n][0],P,F_[n][1],F_[n][2])
    def f(P):
        d=smin(base_l(P),G('crests',P),.05); d=smin(d,G('weed',P),.02); d=smin(d,smin(G('dolC',P),G('fans',P),.012),.03); d=smin(d,G('tail',P),.03)
        m=smin(G('body',P),G('legs',P),.05); m=smin(m,G('armR',P),.028); m=smin(m,smin(G('armL',P),G('fist',P),.02),.035); m=smin(m,G('handR',P),.012); m=smin(m,G('hair',P),.010); m=smin(m,G('staff',P),.006); return smin(d,m,.010)
    return f,dict(lo=[-1.78,-.115,-.72],hi=[2.05,1.63,1.08])

def triton_group_l(OUT=SITE,**kw):
    F_,r=left_parts(.006); f,I=left_field(F_); G=lambda n,P:boxed(F_[n][0],P,F_[n][1],F_[n][2])
    def rockd(P): a=np.minimum(base_l(P),np.minimum(G('crests',P),G('weed',P))); b=np.full(len(P),1.); [np.minimum(b,G(n,P),out=b) for n in F_ if n not in ('crests','weed')]; return a-b
    foc=[(BOY['head'],.18,.42,.85),(BOY['fist'],.08,.20,.6),(np.array([.62,.46,.47]),.08,.2,.6)]
    return finalize('triton_group_l',f,I,rockd,foc,'marble_tritonl','tritonl',OUT,shift=(-.13,0,-.12),scale=.96,**kw)
