"""Hard-surface builder (three.js axes, metres). A Mesh collects closed parts with material names and metric UVs."""
import numpy as np, math
from vol import rot, align, signed_volume
class Mesh:
    def __init__(s): s.V=[];s.F=[];s.U=[];s.M=[];s.C=[];s.n=0
    def add(s,V,F,UV,mat,col=None):
        V=np.asarray(V,float);F=np.asarray(F,int); s.V.append(V);s.F.append(F+s.n);s.U.append(np.asarray(UV,float));s.M+= [mat]*len(F); s.C.append(np.ones((len(V),3))*(1 if col is None else np.asarray(col))); s.n+=len(V)
    def get(s): return np.concatenate(s.V),np.concatenate(s.F),np.concatenate(s.U),np.array(s.M),np.concatenate(s.C)
    def tris(s): return sum(map(len,s.F))
def _clean(V,F,UV):
    a=V[F]; ar=np.linalg.norm(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]),axis=1); k=ar>1e-10; return V,F[k],UV[k]
def weld(V,F):
    _,i,inv=np.unique(np.round(V,6),axis=0,return_index=True,return_inverse=True); return V[i],inv.ravel()[F]
def strip(P,U,closed_u,flip=False):
    """P (m,n,3) grid (rows along v, columns along u); U (m,n+1,2) or (m,n,2)"""
    m,n=P.shape[:2]; V=P.reshape(-1,3); cu=n if closed_u else n-1; F=[];T=[]
    for j in range(m-1):
        i=np.arange(cu); i1=(i+1)%n; a=j*n+i;b=j*n+i1;c=(j+1)*n+i1;d=(j+1)*n+i
        ua=U[j,i];ub=U[j,i+1];uc=U[j+1,i+1];ud=U[j+1,i]
        F+= [np.stack([a,b,c],1),np.stack([a,c,d],1)]; T+=[np.stack([ua,ub,uc],1),np.stack([ua,uc,ud],1)]
    F=np.concatenate(F);T=np.concatenate(T)
    if flip: F=F[:,::-1];T=T[:,::-1]
    return V,F,T
def lathe(prof,n=24,mod=None,uvr=None,c=(0,0,0)):
    """prof [(r,y)] from bottom to top, outward normals. mod(theta,j,r,y)->(r,y) optional"""
    prof=np.asarray(prof,float); m=len(prof); th=np.arange(n)*2*math.pi/n; P=np.empty((m,n,3))
    for j,(r,y) in enumerate(prof):
        rr,yy=(np.full(n,r),np.full(n,y)) if mod is None else mod(th,j,r,y)
        P[j]=np.stack([rr*np.sin(th),np.full(n,1.)*yy,rr*np.cos(th)],1)
    L=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(prof,axis=0).T))]); R=uvr or max(prof[:,0].mean(),1e-3)
    U=np.stack(np.broadcast_arrays((np.arange(n+1)*2*math.pi/n*R)[None],L[:,None]),-1)
    V,F,T=strip(P,U,True); V,F=weld(V+np.asarray(c,float),F); return _clean(V,F,T)
def square(prof,ch=.008,c=(0,0,0),asp=1.0):
    """square lathe: prof [(half width,y)], chamfered vertical corners"""
    prof=np.asarray(prof,float); P=np.empty((len(prof),8,3)); 
    for j,(w,y) in enumerate(prof):
        k=min(ch,w*.3); w2=w*asp; q=[(-w+k,w2),(w-k,w2),(w,w2-k),(w,-w2+k),(w-k,-w2),(-w+k,-w2),(-w,-w2+k),(-w,w2-k)]
        P[j]=[(a,y,b) for a,b in q]
    w=prof[:,0].max(); u=np.array([0,2*w,2*w,4*w,4*w,6*w,6*w,8*w,8*w]); L=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(prof,axis=0).T))])
    U=np.stack(np.broadcast_arrays(u[None],L[:,None]),-1); V,F,T=strip(P,U,True); V=V+np.asarray(c,float)
    # caps
    for j,fl in ((0,True),(len(prof)-1,False)):
        o=j*8; f=np.array([[o,o+i,o+i+1] for i in range(1,7)]); 
        if fl: f=f[:,::-1]
        F=np.concatenate([F,f]); T=np.concatenate([T,V[f][:,:,[0,2]]])
    return _clean(V,F,T)
def sweep(path,sec,up=(0,0,1),scale=None,caps=True,smooth_sec=True):
    """sweep a closed 2D section [(a,b)] along path; a is along `up`x tangent side, b along up"""
    path=np.asarray(path,float); sec=np.asarray(sec,float); m=len(path); n=len(sec)
    t=np.gradient(path,axis=0) if m>2 else np.repeat((path[-1]-path[0])[None],m,0); t/=np.linalg.norm(t,axis=1)[:,None]
    up=np.asarray(up,float)
    if up.ndim==1:
        N=np.empty_like(path); u=up-t[0]*(up@t[0]); 
        if np.linalg.norm(u)<1e-4: u=np.cross(t[0],[.3,.5,.8])
        u/=np.linalg.norm(u)
        for i in range(m):
            if i: u=u-t[i]*(u@t[i]); u/=np.linalg.norm(u)
            N[i]=u
    else: N=up
    S=np.cross(t,N); sc=np.ones((m,2)) if scale is None else np.asarray(scale,float).reshape(m,-1)*np.ones((1,2))
    P=path[:,None]+S[:,None]*(sec[None,:,0]*sc[:,:1])[...,None]+N[:,None]*(sec[None,:,1]*sc[:,1:])[...,None]
    per=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(np.vstack([sec,sec[:1]]),axis=0),axis=1))]); L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))])
    U=np.stack(np.broadcast_arrays(per[None],L[:,None]),-1); V,F,T=strip(P,U,True)
    if caps:
        for j in (0,m-1):
            o=j*n; f=np.array([[o,o+i,o+i+1] for i in range(1,n-1)]); f=f[:,::-1] if j==0 else f; F=np.concatenate([F,f]); T=np.concatenate([T,(sec[f-o])])
    if signed_volume(V,F)<0: F=F[:,::-1];T=T[:,::-1]
    return _clean(V,F,T)
def circ(r,n): a=np.arange(n)*2*math.pi/n; return np.stack([r*np.cos(a),r*np.sin(a)],1)
def tube(path,r,n=10,scale=None,up=(0,0,1)): return sweep(path,circ(r,n),up,scale)
def box(c,hs,R=None,ch=.004):
    hs=np.asarray(hs,float); V,F,T=square([(hs[0]-ch,-hs[1]),(hs[0],-hs[1]+ch),(hs[0],hs[1]-ch),(hs[0]-ch,hs[1])],ch,asp=hs[2]/hs[0])
    if R is not None: V=V@np.asarray(R).T
    return V+np.asarray(c,float),F,T
def xf(part,R=None,t=(0,0,0),mirror=None):
    V,F,T=part
    if mirror: V=V*np.where(np.arange(3)=='xyz'.index(mirror),-1,1); F=F[:,::-1];T=T[:,::-1]
    if R is not None: V=V@np.asarray(R).T
    return V+np.asarray(t,float),F,T
def arc(c,r,a0,a1,n,plane='xy'):
    a=np.radians(np.linspace(a0,a1,n)); p=np.zeros((n,3)); i,j='xyz'.index(plane[0]),'xyz'.index(plane[1]); p[:,i]=r*np.cos(a); p[:,j]=r*np.sin(a); return p+np.asarray(c,float)
def spiral(c,r0,r1,a0,a1,n,plane='xy'):
    a=np.radians(np.linspace(a0,a1,n)); r=np.linspace(r0,r1,n); p=np.zeros((n,3)); i,j='xyz'.index(plane[0]),'xyz'.index(plane[1]); p[:,i]=r*np.cos(a); p[:,j]=r*np.sin(a); return p+np.asarray(c,float)

# =============================================================== props
def lamp():
    m=Mesh()
    # --- stone pedestal 0..0.95
    pf=[(.350,0),(.360,.008),(.360,.300),(.350,.312),(.350,.335),(.335,.350),(.316,.362),(.300,.385),(.292,.415),(.292,.430),(.275,.440),(.272,.450),(.272,.760),(.280,.768),(.280,.785),(.272,.790),(.276,.805),(.292,.830),(.318,.848),(.340,.856),(.350,.860),(.350,.892),(.342,.900),(.280,.905),(.276,.912),(.270,.940),(.258,.950)]
    m.add(*square(pf,.010),'stone_light')
    p=[(-.165,.49,0),(-.165,.655,0)]+[tuple(q) for q in arc((0,.655,0),.165,180,0,13)*[1,.42,1]+[0,.655*(1-.42),0]][1:]+[(.165,.49,0),(-.165,.49,0)]
    P=np.array(p); 
    # densify corners by closing the loop with short lead-in
    sec=[(-.014,-.004),(.014,-.004),(.010,.007),(0,.011),(-.010,.007)]
    for a in (0,90,180,270):
        for seg in (P[:-1],P[-2:]):
            V,F,T=sweep(seg,sec,up=(0,0,1)); m.add(*xf((V+[0,0,.272],F,T),rot('y',a)),'stone_light')
    I='iron_green'
    # --- iron foot
    m.add(*square([(.205,.948),(.212,.955),(.212,.978),(.200,.988),(.180,.992)],.03),I)
    ft=[(.172,.985),(.176,1.0),(.168,1.018),(.146,1.030),(.122,1.052),(.106,1.085),(.100,1.115),(.108,1.125),(.112,1.138),(.106,1.150),(.092,1.158),(.086,1.175),(.090,1.20),(.098,1.235),(.099,1.265),(.090,1.300),(.076,1.325),(.070,1.340),(.080,1.350),(.082,1.362),(.076,1.374),(.066,1.380)]
    m.add(*lathe(ft,16),I)
    for a in range(45,405,90):      # four scroll claws
        q=np.concatenate([spiral((.182,1.040,0),.012,.036,-250,90,10),[(.150,1.082,0),(.118,1.105,0),(.098,1.145,0)]]); s=np.concatenate([np.linspace(.6,1,10),[1,.85,.6]])
        m.add(*xf(sweep(q,[(-.009,-.016),(.009,-.016),(.011,0),(.009,.016),(-.009,.016),(-.011,0)],up=(0,0,1),scale=s),rot('y',a)),I)
    # --- fluted lower shaft
    nf=14; ys=[1.375,1.395,1.42,2.20,2.225,2.245]; am=[0,0,1,1,0,0]; r0=np.interp(ys,[1.37,2.25],[.063,.053])
    def fl(th,j,r,y): return r-.0085*am[j]*np.abs(np.cos(th*nf/2))**1.2,y
    m.add(*lathe(list(zip(r0,ys)),nf*4,fl),I)
    ring=lambda y,r,b: [(b,y-.030),(r*.86,y-.022),(r,y-.010),(r,y+.004),(r*.88,y+.014),(r*.80,y+.022),(b*.98,y+.034)]
    m.add(*lathe(ring(2.268,.078,.053),16),I)
    m.add(*lathe([(.0505,2.29),(.049,2.9)],14),I)
    m.add(*lathe(ring(2.915,.062,.049),16),I)
    m.add(*lathe([(.047,2.93),(.043,4.05)],16),I)
    # collar below the arms (photo: two stacked mouldings)
    m.add(*lathe([(.043,4.03),(.052,4.045),(.060,4.055),(.060,4.068),(.050,4.078),(.048,4.092),(.062,4.108),(.078,4.120),(.080,4.140),(.070,4.155),(.054,4.165),(.050,4.180),(.043,4.195)],16),I)
    m.add(*lathe([(.040,4.19),(.038,4.88),(.050,4.892),(.052,4.905),(.042,4.918),(.036,4.93),(.036,4.965),(.046,4.978),(.048,4.992),(.036,5.012),(.022,5.035),(.010,5.062),(.0,5.075)],14),I)
    for y in (4.50,4.82):
        m.add(*tube([(-.115,y,0),(.115,y,0)],.0115,8),I); m.add(*lathe([(.038,y-.022),(.048,y-.014),(.048,y+.014),(.038,y+.022)],14),I)
    xg,yg=.62,4.72; xi=.108; R=(xg-xi)/2; cx=(xg+xi)/2; yc=5.045
    for sgn in (1,-1):
        A=[]
        A.append(tube(np.concatenate([[(xi,4.315,0),(xi,4.70,0)],arc((cx,yc,0),R,180,0,19),[(xg,5.03,0)]]),.0195,10))
        A.append(xf(lathe([(0,-.026),(.018,-.020),(.0265,-.002),(.024,.014),(.0195,.022)],10),t=(xi,4.315,0)))
        # leaf crown cap
        A.append(xf(lathe([(.118,.150),(.124,.158),(.124,.172),(.112,.182),(.100,.205),(.094,.235),(.080,.262),(.052,.285),(.034,.300),(.030,.318),(.0195,.328)],14),t=(xg,yg,0)))
        for k in range(8):
            t=np.linspace(0,1,5); q=np.stack([.094+.082*t**1.5,.188+.128*t-.0*t,0*t],1); w=np.array([.030,.037,.034,.021,.003])
            lf=sweep(q,[(-.0035,-1),(.009,0),(-.0035,1),(.002,0)],up=(0,0,1),scale=np.stack([np.linspace(1,.5,5),w],1)); A.append(xf(lf,rot('y',k*45+22.5),(xg,yg,0)))
        # lower cap + drop
        A.append(xf(lathe([(0,-.258),(.007,-.252),(.010,-.242),(.006,-.232),(.007,-.222),(.016,-.214),(.017,-.206),(.030,-.194),(.060,-.178),(.092,-.158),(.104,-.140),(.104,-.130),(.098,-.127)],12),t=(xg,yg,0)))
        for p_ in A: m.add(*(xf(p_,mirror='x') if sgn<0 else p_),I)
        # faceted frosted globe: staggered lattice, one flat facet per triangle
        nseg=20; el=np.radians([-53,-42,-29,-15,0,15,29,43,57,71,80]); K=len(el); P=np.array([[(.186*math.cos(e)**.94*math.sin(2*math.pi*(i+.5*(j%2))/nseg),.174*math.sin(e),.186*math.cos(e)**.94*math.cos(2*math.pi*(i+.5*(j%2))/nseg)) for i in range(nseg)] for j,e in enumerate(el)]).reshape(-1,3); f=[]
        for j in range(K-1):
            for i in range(nseg):
                p,q=j*nseg+i,j*nseg+(i+1)%nseg; o=(j+1)*nseg
                if j%2==0: r,s_=o+i,o+(i-1)%nseg; f+=[[p,q,r],[p,r,s_]]
                else: r,s_=o+i,o+(i+1)%nseg; f+=[[p,q,s_],[p,s_,r]]
        f=np.array(f); V=P[f].reshape(-1,3); F=np.arange(len(V)).reshape(-1,3); n_=np.cross(V[1::3]-V[::3],V[2::3]-V[::3]); 
        if np.einsum('ij,ij->i',n_,V[::3]).sum()<0: F=F[:,::-1]
        uv=np.stack([np.arctan2(V[:,0],V[:,2])*.186,V[:,1]],1)[F]; m.add(V+[sgn*xg,yg,0],F,uv,'glass_lamp')
    return m
def urn():
    m=Mesh(); S='stone_light'; rng=np.random.default_rng(4)
    pf=[(.372,0),(.380,.008),(.380,.190),(.372,.198),(.362,.200),(.362,.214),(.350,.226),(.330,.236),(.318,.254),(.312,.276),(.306,.284),(.300,.286),(.296,.294),(.290,.300),(.290,.500),(.282,.508)]
    m.add(*square(pf,.009),S)
    # foot: gadrooned torus, scotia, stem
    def tor(th,j,r,y): k=[0,.4,1,1,1,.4,0,0,0,0,0,0,0,0,0][j]; return r-.010*k*np.abs(np.sin(th*11))**.0*0-.011*k*(1-np.abs(np.sin(th*11))**.6),y
    m.add(*lathe([(.236,.506),(.250,.514),(.260,.530),(.262,.548),(.254,.566),(.238,.578),(.222,.582)],44,tor),S)
    m.add(*lathe([(.224,.580),(.218,.592),(.200,.600),(.170,.622),(.148,.655),(.140,.690),(.143,.708),(.160,.714),(.164,.728)],32),S)
    m.add(*lathe([(.164,.726),(.160,.744),(.146,.750),(.140,.762),(.10,.764)],32),S)
    # gadrooned bowl
    ng=20; y=[.758,.770,.800,.850,.905,.955,1.0,1.030,1.046]; r=[.10,.160,.218,.291,.342,.371,.385,.386,.362]; k=[0,.4,.9,1.15,1.2,1.2,1.0,.5,0]
    def gad(th,j,rr,yy):
        c=np.abs(np.sin(th*ng/2)); return rr-.026*k[j]*(1-c**.55), yy-(.020 if j in(6,7) else 0)*(1-c)
    m.add(*lathe(list(zip(r,y)),ng*4,gad),S)
    m.add(*lathe([(.372,1.040),(.380,1.050),(.380,1.060),(.366,1.066),(.352,1.080),(.346,1.105),(.348,1.130),(.358,1.152),(.372,1.162),(.374,1.172),(.366,1.178),(.370,1.188),(.386,1.200),(.390,1.216),(.384,1.232),(.366,1.240),(.340,1.238),(.330,1.225),(.330,1.190)],32),S)
    # four scroll brackets (ears of the photo)
    for a in range(0,360,90):
        q=np.concatenate([[(.345,1.205,0),(.372,1.222,0)],spiral((.418,1.168,0),.060,.052,115,-60,7),[(.428,1.085,0),(.398,1.040,0),(.384,.995,0)],spiral((.402,.960,0),.026,.010,150,420,6)])
        w=np.concatenate([[1,1],np.linspace(1.05,.95,7),[.8,.72,.66],np.linspace(.66,.6,6)])
        m.add(*xf(sweep(q,[(-.016,-.055),(.012,-.055),(.019,-.034),(.012,0),(.019,.034),(.012,.055),(-.016,.055)],up=(0,0,1),scale=np.stack([np.ones(len(w)),w],1)),rot('y',a)),S)
        m.add(*xf(tube([(.412,1.163,-.049),(.412,1.163,.049)],.049,12),rot('y',a)),S); m.add(*xf(tube([(.415,1.163,-.060),(.415,1.163,.060)],.020,8),rot('y',a)),S)
    G='foliage'
    m.add(*lathe([(.334,1.205),(.25,1.222),(.12,1.232),(0,1.235)],20),G,(.045,.032,.024))
    import yard; yard.pansies(m)
    return m
RH,RR=.9775,.0225         # axis height and radius of the tubular top rail (overall height 1.0 m)
def rail_post(m,T,cap=True):
    """T maps a local part (x along the rail, z across) to its place"""
    G='iron_green'
    m.add(*T(square([(.022,0),(.022,RH-.012)],.004)),G); m.add(*T(square([(.050,0),(.050,.008),(.027,.016)],.004)),G)
    m.add(*T(lathe([(.020,RH-.050),(.029,RH-.042),(.031,RH-.030),(.031,RH+.006),(.029,RH+.020),(.018,RH+.031),(0,RH+.035)],14)),G)
def flatbar(y0,y1,w=.017,t=.005): return box((0,(y0+y1)/2,0),(w,(y1-y0)/2,t),ch=.0015)
def fence_bar_unit():
    """1.10 m pitch, posts at x=-0.55 (tile along x; close a run with fence_post)"""
    m=Mesh(); G='iron_green'; at=lambda x:(lambda p:xf(p,t=(x,0,0))); rail_post(m,at(-.55))
    m.add(*tube([(-.55,RH,0),(.55,RH,0)],RR,14,up=(0,1,0)),G)
    for y,h_,w in ((RH-.12,.0075,.019),(.095,.0075,.019)): m.add(*box((0,y,0),(.55,h_,w),ch=.002),G)
    for i in range(1,8): m.add(*at(-.55+.1375*i)(flatbar(.095,RH-.12)),G)
    m.add(*at(0)(flatbar(RH-.12,RH-.01,.012,.006)),G); return m
def fence_post(): m=Mesh(); rail_post(m,lambda p:p); return m
def railing_arc():
    m=Mesh(); G='iron_green'; R=2.05; half=math.radians(50); at=lambda a:(lambda p:xf(p,rot('y',math.degrees(a)),(R*math.sin(a),0,R*math.cos(a))))
    t=np.linspace(-half,half,33); c=lambda y:np.stack([R*np.sin(t),np.full(33,y),R*np.cos(t)],1)
    m.add(*tube(c(RH),RR,12,up=(0,1,0)),G)
    for y in (RH-.12,.095): m.add(*sweep(c(y),[(-.019,-.0075),(.019,-.0075),(.019,.0075),(-.019,.0075)],up=(0,1,0)),G)
    for a in np.linspace(-half,half,4): rail_post(m,at(a))
    n=int(round(2*half*R/.14)); 
    for i in range(1,n):
        a=-half+2*half*i/n
        if min(abs(a-p) for p in np.linspace(-half,half,4))*R>.05: m.add(*at(a)(flatbar(.095,RH-.12)),G)
    for a in (np.linspace(-half,half,7)[1::2]): m.add(*at(a)(flatbar(RH-.12,RH-.01,.012,.006)),G)
    return m
def oleander():
    """bush of long narrow leathery leaves in whorls on upright stems; ~1.1 m high, 0.9 m wide"""
    m=Mesh(); rng=np.random.default_rng(12); G='foliage'; ns=24
    for i in range(ns):
        r0=.13*math.sqrt((i+.5)/ns); a=i*2.39996+rng.normal(0,.2); H=rng.uniform(.70,.93)*(1-.10*(i/ns)); out=(.06+.22*(i+.5)/ns)*rng.uniform(.75,1.25); d=np.array([math.sin(a),0,math.cos(a)])
        t=np.linspace(0,1,6); path=np.stack([d*(r0+out*x**1.5)+[0,H*x,0] for x in t])+np.concatenate([np.zeros((1,3)),rng.normal(0,.010,(5,3))]); st=tube(path,.0052,4,scale=np.linspace(1,.5,6)); m.add(*st,G,(.075,.066,.022))
        tan=lambda x:(lambda v:v/np.linalg.norm(v))(np.array([np.interp(min(1,x+.05),t,path[:,k])-np.interp(x-.05,t,path[:,k]) for k in range(3)])); nw=9
        for w in range(nw):
            x=.24+.76*((w+.5)/nw)**.85; p=np.array([np.interp(x,t,path[:,k]) for k in range(3)]); T=tan(x); s0=np.cross(T,[.3,.1,.9]); s0/=np.linalg.norm(s0); s1=np.cross(T,s0); top=x>.93
            for q in range(3):
                b=2*math.pi*q/3+w*1.05+rng.normal(0,.18); o=s0*math.cos(b)+s1*math.sin(b); el=math.radians(rng.uniform(28,52)+(22 if top else 0)); L=rng.uniform(.115,.175)*(.8 if top else 1); W=rng.uniform(.0085,.0115)
                u=T*math.sin(el)+o*math.cos(el); n=T*math.cos(el)-o*math.sin(el); s=np.cross(n,u); bend=-n*L*rng.uniform(.02,.12)
                V=np.array([p,p+u*L*.42-s*W+n*.0022,p+u*L*.40-n*.0010,p+u*L*.42+s*W+n*.0022,p+u*L+bend]); f=np.array([[0,2,1],[0,3,2],[1,2,4],[2,3,4]]); nn=np.cross(V[2]-V[0],V[1]-V[0])
                if nn@n<0: f=f[:,::-1]
                g=np.array([.034,.050,.0125])*rng.uniform(.65,1.45)*(.62+.62*x); g=g*(1+.25*rng.random()*np.array([1,.55,.3])); V2=np.concatenate([V,V-n*3e-4]); F=np.concatenate([f,f[:,::-1]+5]); c=np.concatenate([np.repeat(g[None],5,0),np.repeat(g[None]*[1.05,1.10,1.35],5,0)]); c[[0,5]]*=.7
                m.add(V2,F,V2[F][:,:,[0,1]],G,c)
    return m
def handrail():
    m=Mesh(); d=np.array([0,-.52,1.0]); d/=np.linalg.norm(d); a0=math.degrees(math.atan2(d[2],-d[1]))   # slope
    c=np.array([0,.80,.02]); r=.165; n=np.array([0,d[2],-d[1]])        # rail normal, upwards
    top=c+n*r; ang=math.degrees(math.atan2(n[1],n[2])); A=arc((0,c[1],c[2]),r,ang,ang+235,22,'zy')
    L=(top[1]+.42)/-d[1]; m.add(*tube(np.concatenate([[top+d*L,top+d*L*.5,top+d*.06],A]),.024,14,up=(1,0,0)),'brass')
    p=top+d*.13; m.add(*tube([(0,0,p[2]),(0,p[1]-.005,p[2])],.019,12,up=(1,0,0)),'iron_black'); m.add(*lathe([(.052,0),(.052,.008),(.030,.014),(.022,.022)],16,c=(0,0,p[2])),'iron_black')
    e=A[-1]; m.add(*xf(lathe([(0,-.027),(.020,-.022),(.026,-.010),(.026,.004)],14),t=e),'brass') if False else None
    q=top+d*(L-.18); m.add(*tube([(0,q[1],q[2]),(0,q[1]-.02,q[2]+.07),(0,q[1]-.35,q[2]+.09)],.016,10,up=(1,0,0)),'brass')
    return m
def pavilion():
    m=Mesh(); G='iron_green'; Z='roof_zinc'; n=8; R=.94
    # floor kerb and rings
    m.add(*lathe([(1.0,0),(1.0,.05),(.985,.065),(.90,.066),(0,.066)],32),'stone_grey')
    for y0,y1,r1 in ((.066,.14,.965),(.80,.845,.955),(2.12,2.23,.975)):
        m.add(*lathe([(.915,y0),(r1,y0),(r1,y1),(.915,y1),(.915,y0)],n*4),G)
    m.add(*lathe([(.93,2.21),(1.02,2.215),(1.045,2.235),(1.045,2.262),(1.02,2.272)],n*4),G)
    a=np.arange(n)*2*math.pi/n+math.pi/n
    for t in a:
        c=(R*math.sin(t),1.14,R*math.cos(t)); m.add(*box(c,(.035,1.08,.028),rot('y',math.degrees(t)),.005),G)
    for i in range(n):              # glass: single outward quad per bay, plus an inward one
        t0,t1=a[i]+.045,a[(i+1)%n]+(2*math.pi if i==n-1 else 0)-.045; p=lambda t,y:(R*math.sin(t),y,R*math.cos(t)); w=2*R*math.sin((t1-t0)/2)
        for y0,y1 in ((.14,.80),(.845,2.12)):
            V=np.array([p(t0,y0),p(t1,y0),p(t1,y1),p(t0,y1)]); f=np.array([[0,1,2],[0,2,3]]); uv=np.array([(0,y0),(w,y0),(w,y1),(0,y1)]); m.add(np.concatenate([V,V*[.995,1,.995]]),np.concatenate([f,f[:,::-1]+4]),np.concatenate([uv[f],uv[f[:,::-1]]]),'glass_clear')
    # dome: 8 slightly scalloped gores and standing ribs
    f=np.linspace(0,1,12); pr=[(1.025*math.cos(x*math.pi/2)**.85+.03,2.262+.83*math.sin(x*math.pi/2)) for x in f[:-1]]+[(.05,3.095)]
    # theta offset so ribs sit above the posts
    def sc(th,j,r,y): return r*(1-.035*np.abs(np.cos(th*4))**.8*0-.030*np.abs(np.sin(th*4+math.pi/2))*0-.028*(np.abs(np.cos((th)*4)))),y
    m.add(*lathe(pr,48,sc),Z)
    m.add(*lathe([(pr[j][0]*.93-.015,pr[j][1]-.03) for j in range(len(pr)-1,-1,-1)],24),Z)
    for t in a:
        q=np.array([((r+.008)*math.sin(t),y+.004,(r+.008)*math.cos(t)) for r,y in pr[:-1]]); rad=np.array([math.sin(t),0,math.cos(t)]); m.add(*sweep(q,[(-.018,-.014),(.018,-.014),(.014,.014),(-.014,.014)],up=rad if False else np.array([[(math.cos(x*math.pi/2)*rad[0]),math.sin(x*math.pi/2),math.cos(x*math.pi/2)*rad[2]] for x in f[:-1]])),G)
    m.add(*lathe([(.10,3.075),(.105,3.09),(.085,3.105),(.060,3.115),(.050,3.135),(.062,3.150),(.060,3.165),(.040,3.185),(.024,3.215),(.012,3.27),(0,3.33)],16),G)
    # door frame hint + bench and stool inside
    m.add(*box((0,.52,-.52),(.42,.022,.17),ch=.006),'wood_door'); [m.add(*box((x,.29,-.52),(.022,.22,.14),ch=.004),G) for x in (-.34,.34)]
    return m
def flood_ground():
    m=Mesh(); B='flood_body'; y=.45; w,h=.165,.115
    m.add(*box((0,.010,-.11),(.17,.010,.085),ch=.004),B)
    # yoke
    q=np.array([(-.19,y,-.075),(-.19,.20,-.095),(-.19,.055,-.110),(-.165,.026,-.112),(0,.024,-.112),(.165,.026,-.112),(.19,.055,-.110),(.19,.20,-.095),(.19,y,-.075)]); m.add(*sweep(q,[(-.004,-.020),(.004,-.020),(.004,.020),(-.004,.020)],up=(0,0,1)),B)
    for s in (-1,1): m.add(*tube([(s*.166,y,-.075),(s*.205,y,-.075)],.020,12,up=(0,1,0)),B)
    # housing, bezel, fins
    m.add(*box((0,y,-.055),(w,h,.040),ch=.008),B)
    for P,hs in (((0,y+h-.005,-.008),(w+.004,.011,.008)),((0,y-h+.005,-.008),(w+.004,.011,.008)),((-w+.004,y,-.008),(.009,h,.008)),((w-.004,y,-.008),(.009,h,.008))): m.add(*box(P,hs,ch=.003),B)
    for i in range(11): m.add(*box((-.145+.029*i,y,-.118),(.0035,h-.012,.028),ch=.001),B)
    m.add(*box((0,y-.03,-.155),(.06,.045,.018),ch=.006),B); m.add(*tube([(0,y-.07,-.15),(0,.20,-.19),(.03,.03,-.21),(.12,.012,-.26)],.006,6,up=(1,0,0)),'iron_black')
    V=np.array([(-w+.013,y-h+.016,-.012),(w-.013,y-h+.016,-.012),(w-.013,y+h-.016,-.012),(-w+.013,y+h-.016,-.012)]); f=np.array([[0,1,2],[0,2,3]]); uv=V[:,:2]*1.; m.add(V,f,uv[f],'flood_lens')
    return m
def bench():
    m=Mesh(); W='wood_door';K='iron_black'
    for z in (-.20,-.10,0,.10,.20): m.add(*box((0,.445,z),(.80,.016,.042),ch=.006),W)
    for i,y in enumerate((.60,.70,.80)): m.add(*box((0,y,-.275-.030*i),(.80,.040,.013),rot('x',-16),.005),W)
    for x in (-.62,.62):
        m.add(*sweep([(x,0,.23),(x,.20,.19),(x,.40,.21),(x,.425,.20),(x,.425,-.22),(x,.55,-.285),(x,.86,-.370)],[(-.007,-.022),(.007,-.022),(.007,.022),(-.007,.022)],up=(1,0,0)),K)
        m.add(*sweep([(x,.42,-.20),(x,.20,-.21),(x,0,-.28)],[(-.007,-.022),(.007,-.022),(.007,.022),(-.007,.022)],up=(1,0,0)),K)
    return m
def slippers():
    m=Mesh(); 
    for s,x,a in ((1,.065,8),(-1,-.07,-4)):
        t=np.linspace(0,2*math.pi,24,endpoint=False); X=np.sin(t)*(.044+.007*np.cos(t)); Z=np.cos(t)*.135; pr=[(0.98,0),(1,.004),(1,.017),(.96,.021)]
        P=np.stack([np.stack([X*k,np.full(24,y),Z*k],1) for k,y in pr]); U=np.stack(np.broadcast_arrays(np.linspace(0,.6,25)[None],np.array([0,.01,.02,.03])[:,None]),-1); V,F,T=strip(P,U,True)
        o=72; f=np.array([[o,o+i,o+i+1] for i in range(1,23)]); V=np.concatenate([V]); F=np.concatenate([F,f]); T=np.concatenate([T,V[f][:,:,[0,2]]]); 
        if signed_volume(V,F)<0: F=F[:,::-1];T=T[:,::-1]
        m.add(*xf((V,F,T),rot('y',a),(x,0,.01*s)),'cloth',(.015,.05,.20))
        q=arc((0,.018,.035),.044,0,180,9)*[1,.9,1]+[0,.002,0]; m.add(*xf(sweep(q,[(-.0015,-.028),(.0015,-.028),(.0015,.028),(-.0015,.028)],up=(0,0,1)),rot('y',a),(x,0,.01*s)),'cloth',(.55,.58,.62))
    return m
def towel():
    m=Mesh(); n=25; x=np.linspace(-.17,.17,n); L=[]
    for k in range(4): m.add(*box((0.004*(-1)**k,.018+.030*k,.003*k),(.165-.003*k,.0145,.115),rot('y',1.5*(-1)**k),.010),'cloth',(.62,.64,.66))
    return m
