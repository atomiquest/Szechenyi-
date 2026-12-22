"""Yard objects after the visitor's daylight photos: robes, towels, spruce with fairy lights, winter tree, wall lantern, pansies."""
import numpy as np, math
from hard import *
from vol import rot, noise
def sheet(m,path,across,width,n=9,amp=.012,seed=0,col=(.6,.6,.6),th=.007,k=2.5,wfun=None,grow=1.0):
    """thick cloth panel: `path` (m,3) down the cloth, `across` unit vector; folds grow along the path"""
    rng=np.random.default_rng(seed); path=np.asarray(path,float); M=len(path); t=np.gradient(path,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]; a=np.asarray(across,float); N=np.cross(t,a); N/=np.linalg.norm(N,axis=1)[:,None]
    s=np.linspace(-.5,.5,n); v=np.linspace(0,1,M); ph=rng.uniform(0,6.28,3); g=(.25+.75*np.abs(2*v-1)**grow)[:,None]
    f=amp*g*(np.sin(2*math.pi*k*s[None]+ph[0]+.8*v[:,None])+.5*np.sin(2*math.pi*k*2.1*s[None]+ph[1]-1.3*v[:,None])); w=width*(np.ones(M) if wfun is None else wfun(v))*(1-.05*np.abs(2*v-1))
    P=path[:,None]+a[None,None]*(s[None]*w[:,None]+.008*np.sin(5*v+ph[2])[:,None])[...,None]+N[:,None]*f[...,None]; L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))])
    loop=np.concatenate([P+N[:,None]*th/2,(P-N[:,None]*th/2)[:,::-1]],1); q=loop.shape[1]; u=np.concatenate([s*width,(s*width)[::-1]+width]); U=np.stack(np.broadcast_arrays(np.append(u,u[0]+2*width)[None],L[:,None]),-1); V,F,T=strip(loop,U,True)
    for j in (0,M-1):
        o=j*q; c=[]; 
        for i in range(n-1): A,B,C,D=o+i,o+i+1,o+q-2-i,o+q-1-i; c+=[[A,B,C],[A,C,D]]
        c=np.array(c); c=c if j else c[:,::-1]; F=np.concatenate([F,c]); T=np.concatenate([T,V[c][:,:,[0,1]]])
    if signed_volume(V,F)<0: F=F[:,::-1];T=T[:,::-1]
    fold=(f/amp if amp else f); shade=np.clip(1-.16*np.clip(-fold,0,1.5),.6,1); sh=np.concatenate([shade,np.clip(1-.16*np.clip(fold,0,1.5),.6,1)[:,::-1]],1).reshape(-1,1); m.add(V,F,T,'cloth',np.asarray(col)*sh)
def robe(m,x,y,yaw,seed,col,L=1.05,n=22):
    """towelling robe hanging from a hook at (x,y,0)"""
    rng=np.random.default_rng(seed); ys=np.array([0,.035,.07,.12,.20,.34,.50,.66,.82,.95,1.0])*L; hw=np.array([.030,.060,.120,.175,.165,.150,.150,.165,.185,.200,.198]); hd=np.array([.022,.034,.046,.058,.066,.062,.064,.072,.080,.086,.080])
    th=np.arange(n)*2*math.pi/n; p1,p2=rng.uniform(0,6.28,2); P=np.empty((len(ys),n,3)); C=np.empty((len(ys),n))
    for j,(yy,w,d) in enumerate(zip(ys,hw,hd)):
        a=np.clip((yy/L-.12)/.6,0,1); f=1+a*(.20*np.cos(5*th+p1+.6*yy)+.13*np.cos(9*th+p2-1.1*yy)); sw=.012*math.sin(3*yy+p1)*a
        P[j]=np.stack([w*np.sin(th)*(1+.35*(f-1))+sw,np.full(n,-yy)+.012*a*np.cos(3*th+p2),d*np.cos(th)*f],1); C[j]=np.clip(.80+.55*(f-1),.55,1.05)*(1-.10*(yy/L<.1))
    U=np.stack(np.broadcast_arrays((np.arange(n+1)/n*.9)[None],ys[:,None]),-1); V,F,T=strip(P,U,True)
    b=np.arange((len(ys)-1)*n,len(ys)*n); c=len(V); V=np.concatenate([V,[P[-1].mean(0)+[0,.03,0]]]); f=np.array([[c,b[i],b[(i+1)%n]] for i in range(n)]); F=np.concatenate([F,f]); T=np.concatenate([T,V[f][:,:,[0,2]]]); C=np.append(C.ravel(),.35); c=len(V); V=np.concatenate([V,[P[0].mean(0)+[0,.012,0]]]); f=np.array([[c,i,(i+1)%n] for i in range(n)])[:,::-1]; F=np.concatenate([F,f]); T=np.concatenate([T,V[f][:,:,[0,2]]]); C=np.append(C,.7)
    if signed_volume(V,F)<0: F=F[:,::-1];T=T[:,::-1]
    R=rot('y',yaw); put=lambda V:V@R.T+[x,y,0]; m.add(put(V),F,T,'cloth',np.asarray(col)*C[:,None])
    for s in (-1,1):                # sleeves, flat and slack
        q=np.array([(s*.135,-.105,.0),(s*.195,-.17,.008),(s*.215,-.33,.016),(s*.205,-.50,.022),(s*.200,-.60+.05*rng.random(),.020)])*[1,L,1]; k=8; V,F,T=sweep(q,circ(1.,k)*[.058,.030],up=(0,0,1),scale=np.array([[.8,.9],[1.05,1],[1.05,.85],[1.1,.8],[1.15,.85]])); m.add(put(V),F,T,'cloth',np.asarray(col)*(.72+.22*np.clip(-(V[:,1:2]),0,1)))
    # belt and shawl collar
    m.add(*(lambda p:(put(p[0]),p[1],p[2]))(sweep([(-.028,-.05,.040),(-.020,-.22,.078),(-.012,-.42,.082)],[(-.022,-.005),(.022,-.005),(.022,.006),(-.022,.006)],up=(0,0,1))),'cloth',np.asarray(col)*.95)
W_=(.66,.65,.62); NAVY=(.018,.026,.085); ORANGE=(.62,.20,.035); CORAL=(.60,.13,.095)
def robe_rack():
    m=Mesh(); S='roof_zinc'; rng=np.random.default_rng(8)
    for x in (-1.2,1.2):
        for z0 in (-.30,.30): m.add(*tube([(x,0,z0),(x,1.70,z0*.55),(x,1.80,z0*.95)],.014,8),S)
        m.add(*tube([(x,.16,-.285),(x,.16,.285)],.011,6,up=(0,1,0)),S); m.add(*tube([(x,1.68,-.18),(x,1.68,.18)],.012,6,up=(0,1,0)),S)
    for z in (-.10,.10): m.add(*tube([(-1.2,1.68,z),(1.2,1.68,z)],.0135,8),S)
    m.add(*tube([(-1.2,.16,0),(1.2,.16,0)],.011,6),S)
    R=rot('x',9); m.add(*box((0,1.845,0),(1.30,.006,.40),R,.003),'cloth',(.62,.64,.66)); 
    for z in (-.38,.38): m.add(*box(tuple(np.array([0,1.845,0])+R@np.array([0,-.012,z])),(1.30,.014,.010),R,.003),S)
    items=[('r',-1.02,.10,W_,20),('t',-.78,-.10,ORANGE,0),('r',-.55,.10,NAVY,-28),('r',-.27,-.10,W_,14),('t',-.02,.10,W_,0),('r',.24,.10,W_,-20),('t',.50,-.10,CORAL,0),('r',.76,.10,W_,32),('t',1.02,.10,W_,0)]
    for i,(k,x,z,c,yaw) in enumerate(items):
        c=np.array(c)*rng.uniform(.92,1.04)
        if k=='r':
            q=Mesh(); robe(q,x,1.66,yaw+(180 if z<0 else 0),i+3,c,L=rng.uniform(.98,1.16)); V,F,U,M,C=q.get(); m.add(V+[0,0,z*1.25],F,U,'cloth',C)
        else:
            d1,d2=rng.uniform(.62,.95),rng.uniform(.35,.6); a=arc((x,1.68,z),.019,180,0,5,'zy'); a[:,0]=x
            pth=np.concatenate([[(x,1.68-d2*f,z-.021-.010*math.sin(3*f)) for f in (1,.66,.33)],a,[(x,1.68-d1*f,z+.021+.012*math.sin(3*f)) for f in (.25,.5,.75,1)]]); sheet(m,pth,(1,0,0),.36 if i%2 else .30,8,.017,i,c,k=2.2)
    return m
def bench_towels():
    m=bench()
    d=np.array([0,math.cos(math.radians(16)),-math.sin(math.radians(16))]); n=np.array([0,d[2]*-1,0]); 
    top=np.array([0,.852,-.365]); f=np.array([0,.0,.026]); up=lambda s,z:top-d*(s-.010)+[0,0,z*1.22]
    pth=[up(.46,-.040),up(.30,-.036),up(.12,-.034),up(.02,-.030),up(-.012,-.010),up(-.012,.014),up(.03,.034),up(.16,.036),up(.30,.040),(0,.480,-.215),(0,.470,-.10)]
    sheet(m,np.array(pth)+[-.33,0,0],(1,0,0),.46,9,.010,2,W_,k=2.0)
    pth=[(0,.475,-.20),(0,.472,-.08),(0,.473,.06),(0,.473,.20),(0,.468,.245),(0,.445,.262),(0,.36,.270),(0,.25,.268),(0,.16,.262)]; sheet(m,np.array(pth)+[.36,0,0],(1,0,.0),.44,9,.009,5,ORANGE,k=2.3)
    pth=[up(.34,-.040),up(.18,-.036),up(.02,-.030),up(-.012,-.010),up(-.012,.014),up(.03,.034),up(.16,.036),up(.26,.038)]; sheet(m,np.array(pth)+[.42,0,0],(1,0,0),.36,8,.010,9,np.array(ORANGE)*.9,k=1.8)
    return m
def blade(p,tip,w,nrm):
    s=np.cross(nrm,tip-p); s/=np.linalg.norm(s)+1e-9; return [p-s*w,p+s*w,tip]
def conifer():
    m=Mesh(); rng=np.random.default_rng(21); y0=.46; H=3.2
    m.add(*square([(.255,0),(.275,.02),(.285,.40),(.300,.405),(.300,.445),(.262,.446),(.262,.415)],.012),'wood_door'); m.add(*box((0,.405,0),(.262,.008,.262)),'foliage',(.03,.02,.013)); m.add(*tube([(0,.40,0),(0,1.6,0),(0,H-.05,0)],.034,6,up=(1,0,0),scale=np.array([1,.6,.12])),'bark',(.6,.5,.42))
    # dark inner body so the crown is not transparent
    core=lathe([(.02,y0+.14),(.30,y0+.12),(.27,y0+.45),(.225,y0+.9),(.165,y0+1.45),(.10,y0+2.0),(.045,y0+2.42),(0,y0+2.6)],12,lambda th,j,r,yy:(r*(1+.22*np.sin(th*5+j*2.2)),yy)); m.add(*core,'foliage',(.0045,.0095,.0055))
    V=[];C=[];A=[]; nt=31
    for k in range(nt):
        f=k/(nt-1); y=y0+.10+(H-.16-y0-.10)*f**.94; R=.60*(1-f)**.86*(1+.08*math.sin(k*2.1))+.035; nb=max(5,int(round(17*(1-f)**.55)))
        for b in range(nb):
            a=2*math.pi*(b+.5*(k%2))/nb+rng.normal(0,.12); L=R*rng.uniform(.82,1.12); o=np.array([math.sin(a),0,math.cos(a)]); droop=-.30-.34*(1-f)+rng.normal(0,.10); u=o+[0,droop+(.55*f if f>.8 else 0),0]; u/=np.linalg.norm(u); p=np.array([0,y+.07+rng.normal(0,.030)*(1-f),0])+o*.02; tip=p+u*L+[0,L*.10,0]; nn=np.cross(np.cross(u,[0,1,0]),u); nn/=np.linalg.norm(nn); s=np.cross(nn,u)
            tr=[blade(p+u*L*.12,tip,.026+.035*L,nn)]
            for t,sd in ((.30,1),(.38,-1),(.52,1),(.60,-1),(.74,1),(.80,-1)):
                q=p+(tip-p)*t; d=u*.72+s*sd*.70+[0,-.16,0]+rng.normal(0,.06,3); l=L*(.46-.26*t)+.03; tr.append(blade(q,q+d*l,.019+.030*L,nn))
            for z in tr:
                z=np.array(z); fl=np.cross(z[1]-z[0],z[2]-z[0])@[0,1,0]<0; z=z[::-1] if fl else z; r=np.hypot(z[:,0],z[:,2])/max(R,.05); g=np.array([.016,.034,.017])*rng.uniform(.75,1.35)*(.28+.85*np.clip(r,0,1.1))[:,None]
                V+=[z,(z-[0,6e-4,0])[::-1]]; C+=[g,g[::-1]*.8]
            A.append(tip)
    V=np.concatenate(V);C=np.concatenate(C);F=np.arange(len(V)).reshape(-1,3); m.add(V,F,V[F][:,:,[0,1]],'foliage',C)
    A=np.array(A); o=np.array([(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)],float); fo=np.array([(0,2,4),(4,2,1),(1,2,5),(5,2,0),(4,3,0),(1,3,4),(5,3,1),(0,3,5)]); 
    if signed_volume(o,fo)<0: fo=fo[:,::-1]
    for i in np.linspace(0,len(A)-1,62).astype(int): v=o*.0115+A[i]*[1.0,1,1.0]+[0,.012,0]; m.add(v,fo,v[fo][:,:,[0,1]],'fairy')
    return m
def tree_bare():
    m=Mesh(); rng=np.random.default_rng(5); cnt=[0]
    def limb(p,d,L,r,lev):
        seg=[7,5,3,2,1][lev]; k=[8,6,4,3,3][lev]; P=[p]; q=p.copy(); dd=d/np.linalg.norm(d)
        for i in range(seg): dd=dd+rng.normal(0,[.045,.10,.14,.16,.10][lev],3)+np.array([0,[.05,.10,.12,.10,.05][lev],0]); dd/=np.linalg.norm(dd); q=q+dd*L/seg; P.append(q.copy())
        P=np.array(P); sc=np.linspace(1,[.30,.28,.32,.38,.40][lev],seg+1); V,F,T=sweep(P,circ(r,k),up=(1,.02,.03) if abs(dd[1])>.5 else (0,1,0),scale=sc); nb_=len(F) if lev==0 else len(F)-2*(k-2); F=F[:nb_];T=T[:nb_]; m.add(V,F,T,'bark',np.full((len(V),3),[.75,.80,.85,.9,.95][lev]))
        if lev==4: return
        nc=[10,5,4,4][lev]; t0=[.30,.25,.25,.15][lev]
        for i in range(nc):
            t=t0+(1-t0)*(i+.6)/nc; x=t*seg; j=min(int(x),seg-1); b=P[j]+(P[j+1]-P[j])*(x-j); ax=P[j+1]-P[j]; ax/=np.linalg.norm(ax); s=np.cross(ax,[.2,.1,.97]); s/=np.linalg.norm(s); c=np.cross(ax,s); az=i*2.399+rng.normal(0,.4); sp=math.radians(rng.uniform(34,58)-(12*t if lev==0 else 0)); dn=ax*math.cos(sp)+(s*math.cos(az)+c*math.sin(az))*math.sin(sp)
            limb(b,dn,L*[.52,.56,.55,.55][lev]*(1.12-.60*t)*rng.uniform(.8,1.15),r*np.interp(x,range(seg+1),sc)*[.58,.62,.62,.65][lev],lev+1)
    limb(np.zeros(3),np.array([0,1.,0]),5.5,.105,0); m.add(*lathe([(.150,-.02),(.125,.05),(.108,.18),(.100,.30)],10),'bark',(.7,.7,.7))
    ys=max(v[:,1].max() for v in m.V); s=7.0/ys; m.V=[v*s for v in m.V]; m.U=[u*s for u in m.U]; return m
def wall_lantern():
    m=Mesh(); K='iron_black'; g=np.array([0,0,.42]); r=.115
    m.add(*xf(lathe([(0,0),(.060,0),(.064,.004),(.060,.012),(.040,.017),(.026,.028),(0,.032)],16),rot('x',90),(0,-.20,0)),K); m.add(*box((0,-.20,.004),(.030,.15,.005),ch=.002),K)
    q=np.array([(0,-.20,.02),(0,-.235,.10),(0,-.295,.20),(0,-.325,.30),(0,-.300,.385),(0,-.235,.42),(0,-.165,.42)]); from scipy.interpolate import CubicSpline; t=np.linspace(0,1,len(q)); m.add(*tube(CubicSpline(t,q)(np.linspace(0,1,18)),.0095,8,up=(1,0,0)),K)
    m.add(*tube(np.concatenate([[(0,-.075,.012)],spiral((0,-.115,.115),.055,.014,115,-300,20,'zy')]),.0065,6,up=(1,0,0)),K); m.add(*tube(spiral((0,-.245,.275),.048,.012,200,-200,16,'zy'),.006,6,up=(1,0,0)),K)
    m.add(*xf(lathe([(0,-.172),(.014,-.168),(.018,-.155),(.030,-.146),(.058,-.132),(.066,-.118),(.064,-.104),(.056,-.100)],16),t=g),K)
    a=np.linspace(-.66,.80,12); m.add(*xf(lathe([(r*math.cos(x*math.pi/2),r*math.sin(x*math.pi/2)) for x in a],24),t=g),'glass_lamp')
    m.add(*xf(lathe([(.046,.094),(.062,.098),(.060,.108),(.044,.120),(.026,.140),(.012,.150),(.009,.165),(.015,.176),(.008,.190),(0,.194)],16),t=g),K); return m
def pansies(m,y=1.225,R=.315):
    """low winter pansies for the urn: leaf cushion + yellow and violet blossoms with dark eyes"""
    rng=np.random.default_rng(7); G='foliage'
    dome=lambda r:y+.012+.052*(1-(r/R)**2)
    for i in range(125):
        r=R*math.sqrt((i+.5)/125); a=i*2.39996+rng.normal(0,.2); s=rng.uniform(.020,.031); p=np.array([r*math.sin(a),dome(r)+rng.uniform(-.012,.010),r*math.cos(a)]); Rm=rot('y',rng.random()*360)@rot('x',rng.uniform(-38,12)); V=np.array([(0,0,0),(-.55*s,.10*s,.8*s),(0,-.05*s,.9*s),(.55*s,.10*s,.8*s),(0,-.06*s,1.7*s)])@Rm.T+p; f=np.array([[0,1,2],[0,2,3],[1,4,2],[2,4,3]]); n=np.cross(V[f[:,1]]-V[f[:,0]],V[f[:,2]]-V[f[:,0]]).sum(0)
        if n@(Rm@[0,1,0])<0: f=f[:,::-1]
        F=np.concatenate([f,f[:,::-1]+5]); V=np.concatenate([V,V-Rm@[0,4e-4,0]]); m.add(V,F,V[F][:,:,[0,2]],G,np.array([.030,.075,.018])*rng.uniform(.6,1.5))
    YEL=(.72,.46,.012);VIO=(.085,.022,.22);DEEP=(.035,.012,.10)
    for i in range(54):
        r=R*.97*math.sqrt((i+.5)/54); a=i*2.39996+1.1+rng.normal(0,.15); c=np.array([r*math.sin(a),dome(r)+rng.uniform(.012,.030),r*math.cos(a)]); s=rng.uniform(.019,.026); out=np.array([math.sin(a),0,math.cos(a)])*.22*(r/R)+rng.normal(0,.13,3)+[0,1,0]; n=out/np.linalg.norm(out); B=align([0,1,0],n)@rot('y',rng.random()*360); th=np.arange(10)*2*math.pi/10; rad=s*np.where(np.arange(10)%2==0,1.,.72); V=np.concatenate([[[0,-.003,0]],np.stack([rad*np.sin(th),np.full(10,.002),rad*np.cos(th)],1)])@B.T+c; F=np.array([[0,1+j,1+(j+1)%10] for j in range(10)]); 
        if np.cross(V[1]-V[0],V[2]-V[0])@n<0: F=F[:,::-1]
        col=np.array(YEL if rng.random()<.52 else (VIO if rng.random()<.7 else DEEP))*rng.uniform(.8,1.15); C=np.repeat(col[None],11,0); C[0]=(.025,.006,.03) if col[0]>.3 else (.55,.36,.02); m.add(V,F,V[F][:,:,[0,2]],G,C)
