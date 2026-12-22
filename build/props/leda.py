"""Leda (Szechenyi, thermal pool fountain) after the visitor's photos: standing nude seen from behind, left hand in her thick hair,
right arm hanging, weight on the left leg, right knee bent, swan with folded wings against her legs, rough slab.
Body = posed Nymph/Hermes scan volumes in one smooth-union field; hair, swan and slab are sculpted. Human space, facing +z, soles y=0."""
from figure import *
from rocks import rough
from pieces import r_torso_ra
def ell_frame(u,n): u=np.asarray(u,float);u/=np.linalg.norm(u);n=np.asarray(n,float);n=n-u*(n@u);n/=np.linalg.norm(n);return np.stack([np.cross(u,n),u,n],1)
def spine(P,q):          # closest parameter/point along a polyline q (n,3) -> t in [0,1], distance vector
    best=np.full(len(P),1e9);T=np.zeros(len(P)); C=np.zeros_like(P); L=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(q,axis=0),axis=1))])
    for i in range(len(q)-1):
        a,b=q[i],q[i+1];ab=b-a;t=np.clip((P-a)@ab/(ab@ab),0,1);c=a+t[:,None]*ab;d=((P-c)**2).sum(1);m=d<best;best[m]=d[m];T[m]=(L[i]+t[m]*(L[i+1]-L[i]))/L[-1];C[m]=c[m]
    return T,P-C,np.sqrt(best)
def curve(pts,n=24):
    from scipy.interpolate import CubicSpline
    p=np.asarray(pts,float); s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]); return CubicSpline(s,p)(np.linspace(0,s[-1],n))
def boxed(fn,P,lo,hi):
    q=np.maximum(np.maximum(np.asarray(lo)-P,P-np.asarray(hi)),0); o=np.linalg.norm(q,axis=1); d=o+.045; m=o<=0; 
    if m.any(): d[m]=np.minimum(fn(P[m]),.2)
    return d
def build(h=.005):
    Tt=torso_T(8,-22,5,-7,-10,0); tp=lambda p:Tt(np.asarray(p,float).reshape(1,3))[0]
    neck=tp([SX,1.135,-.035]); sl=tp([2*SX-J['n_rsh'][0],*J['n_rsh'][1:]]); Sl=sl+[-.020,.052,.004]
    al=arm_T(Sl,[.27,.83,.42],[-.222,.112,-.098],wrist=0,mirror=True,scale=.97)
    H0=np.array([-.065,1.150,-.022]); Rh=rot('z',-4)@rot('x',-3)@rot('y',52+-52-14); N=tp(H0)
    mx=np.array([-1.,1,1]); H0m=H0*mx              # mirrored head: turned to her right
    Th=lambda P:(P*mx-H0m)@Rh.T+N+[0,.008,.004]
    lL=leg_T(.080,flex=5,knee=4,abd=-1,lean=3,yaw=-4); lR0=leg_T(-.092,flex=11,knee=36,foot=-20,abd=-5,yaw=4,mirror=True); lR=lambda P:lR0(P)-[0,.022,0]
    parts=[Part('torso_ra',Tt,h=h),Part('arm_r',al,h=h),Part('head',Th,h=h),Part('leg',lL,.0015,h=h),Part('leg',lR,.0015,h=h)]
    t,arml,hd,ll,lr=parts
    fill=[L(np.array([[.275,.945,.085],[.255,.74,.080]])) for L in (lL,lR)]
    ab=tp([SX,.80,-.090]); ab2=tp([SX,.725,-.066]); hc=Th(np.array([[-.075,1.300,.035]]))[0]; fwd=Th(np.array([[-.075+.80*.1,1.300,.035+.60*.1]]))[0]-hc; fwd/=np.linalg.norm(fwd); up=np.array([0,1.,0]); rt=np.cross(up,fwd)
    print('neck',neck.round(3),'elbow',al.E.round(3),'wrist',al.W.round(3),'hand',al.H.round(3),'headC',hc.round(3),'fwd',fwd.round(2))
    pec=tp([SX+.085,.985,.03]); lat=tp([SX+.105,.93,-.12]); U=al.E-Sl
    gro=[(np.array([.076,HIP+.035,.070]),lL(np.array([[.235,.76,.088]]))[0],.066,.066),(np.array([-.080,HIP+.025,.072]),lR(np.array([[.235,.76,.088]]))[0],.066,.066)]
    Fd=(al.W-al.E)/np.linalg.norm(al.W-al.E)
    def body(P):
        d=t(P)
        q=smin(cone(P,Sl+[0,-.005,0],Sl+U*.42,.055,.044),cone(P,Sl,neck+[.055,-.040,-.03],.05,.036),.03)
        q=smin(q,cone(P,Sl+U*.22+[0,0,.01],pec,.040,.035),.05); q=smin(q,cone(P,Sl+U*.22+[0,0,-.015],lat,.038,.036),.05); d=smin(d,q,.05)
        d=smin(d,cone(P,N+[0,-.055,-.012],hc+[0,-.070,0]-fwd*.030,.050,.045),.03); d=smin(d,hd(P),.022)
        d=smin(d,ellipsoid(P,ab,[.117,.105,.070]),.045); d=smin(d,ellipsoid(P,ab2,[.115,.085,.066]),.045)
        L=1.
        for l,q in zip((ll,lr),fill): L=np.minimum(L,smin(l(P),cone(P,q[0],q[1],.076,.066),.03))
        for c,r in (([.080,HIP-.012,-.055],[.088,.096,.086]),([-.086,HIP-.030,-.054],[.092,.098,.092]),([0,HIP+.045,.022],[.115,.085,.066]),([.102,HIP-.02,.0],[.066,.13,.08]),([-.106,HIP-.035,.005],[.068,.13,.08]),([0,HIP-.03,.03],[.06,.07,.05]),([0,HIP+.035,.078],[.106,.110,.074])): L=smin(L,ellipsoid(P,c,r),.05)
        for a,b,r0,r1 in gro: L=smin(L,cone(P,a,b,r0,r1),.05)
        cl=np.exp(-((P[:,0]-.0)/.010)**2)*np.exp(-((P[:,1]-HIP+.03)/.055)**2)*(P[:,2]<-.07)*.010
        d=smin(smin(d,L,.055)+cl,smax(arml(P),(P-al.W)@Fd-.012,.006),.018); return smin(d,sphere(P,al.E+(Sl-al.E)*.10+(al.W-al.E)*.10,.040),.02)
    # --- hair: big waved mass swept back, lock falling behind the left shoulder
    X=lambda a,b,c: hc+rt*a+up*b+fwd*c            # head frame (right-hand side of the FACE = +rt = her left)
    lock=curve([X(-.050,.00,-.030),X(-.066,-.060,-.052),X(-.060,-.118,-.076),X(-.040,-.168,-.092),X(-.022,-.196,-.098)],20)
    def hair(P):
        Q=np.stack([(P-hc)@rt,(P-hc)@up,(P-hc)@fwd],1)
        m=ellipsoid(Q,(.0,.026,-.050),(.100,.098,.112)); m=smin(m,ellipsoid(Q,(.0,-.025,-.095),(.082,.088,.074)),.04); m=smin(m,ellipsoid(Q,(0,.060,.010),(.086,.062,.088)),.03)
        T,dv,ds=spine(P,lock); k=ds-(.047*(1-.42*T)+.007*np.sin(T*13+1)); 
        sa=np.arcsin(np.clip((Q[:,0]-.01)/.118,-1,1)); an_=np.arctan2(Q[:,1]-.01,-Q[:,2]-.02); wv=.42*np.sin(an_*7+1.5*noise(Q,9,3)+Q[:,0]*20); wave=1-2*np.abs(np.sin(sa*5.2+wv+.5*noise(Q,12,5)))**.7
        m=m-.0065*wave-.0020*np.sin(sa*31+wv*3+3*noise(Q,18,7))
        an=np.arctan2(dv@rt,dv@fwd); k=k-.0062*np.sin(an*4+T*11)-.0025*np.sin(an*11+T*20+2*noise(P,18,4))
        d=smin(m,k,.03); face=ellipsoid(Q,(0,-.035,.090),(.066,.105,.078)); return smax(d,-face,.014)
    # --- left hand laid over the crown, fingers combing down through the hair on the camera side
    S_=lambda phi,r,c: hc+(-rt*math.cos(math.radians(phi))*r+up*math.sin(math.radians(phi))*(r*1.10)+fwd*c)
    fing=[[S_(66,.123,-.030+.021*i),S_(47,.122,-.040+.022*i),S_(29,.117,-.047+.0225*i),S_(11+5*abs(i-1.4),.110,-.050+.022*i)] for i in range(4)]
    thumb=[S_(82,.128,.030),S_(66,.124,.058),S_(52,.116,.074)]
    def hand(P):
        d=None
        for i,f_ in enumerate(fing):
            e=smin(cone(P,al.W-Fd*.01,f_[0],.0225,.0135),cone(P,f_[0],f_[1],.0125,.0105),.008); e=smin(e,cone(P,f_[1],f_[2],.0105,.0092),.004); e=smin(e,cone(P,f_[2],f_[3],.0094,.0070),.003); d=e if d is None else smin(d,e,.0065)
        e=smin(cone(P,al.W,thumb[0],.022,.015),cone(P,thumb[0],thumb[1],.0145,.0115),.008); return smin(d,smin(e,cone(P,thumb[1],thumb[2],.0115,.0085),.004),.010)
    # --- swan in front of her, wings folded round both legs
    W=[]
    for s,top,bot,n,wd in ((-1,[-.180,.505,.045],[-.090,.075,-.020],[-.95,.1,-.35],.102),(1,[.150,.500,.035],[.118,.080,-.005],[.95,.1,-.40],.092)):
        q=curve([top,np.array(top)*.55+np.array(bot)*.45+np.array(n)*[.034,.0,.034],bot],16); W.append((q,np.asarray(n,float)/np.linalg.norm(n),wd,s))
    nk=curve([[.015,.40,.235],[.02,.50,.305],[-.01,.61,.315],[-.055,.70,.265],[-.105,.755,.215],[-.150,.800,.205]],20)
    def swan(P):
        b=ellipsoid(P,(.0,.285,.165),(.150,.215,.115),rot('x',14)); b=smin(b,ellipsoid(P,(.01,.40,.225),(.085,.10,.075)),.06); b=smin(b,cone(P,(.02,.09,.10),(.05,.035,.02),.075,.030),.05)
        u_=np.arctan2(P[:,0],P[:,2]-.10); b=b-.0032*np.abs(np.sin(P[:,1]*62+np.abs(np.sin(u_*9))*1.3))**.6*np.clip((.42-P[:,1])*9,0,1)
        for s in (-1,1): b=smin(b,cone(P,(s*.085,.36,.15),(s*.140,.44,.060),.065,.040),.05)
        T,_,ds=spine(P,nk); b=smin(b,ds-np.interp(T,[0,.25,.6,.9,1],[.060,.040,.031,.029,.027]),.035)
        hd_=nk[-1]; b=smin(b,ellipsoid(P,hd_+[-.006,.008,-.004],(.030,.026,.040),rot('y',-60)),.012); b=smin(b,cone(P,hd_+[-.025,.002,-.010],hd_+[-.068,-.018,-.030],.014,.007),.008)
        for q,n,wd,s in W:
            T,dv,ds=spine(P,q); ax=q[-1]-q[0]; ax/=np.linalg.norm(ax); v=np.cross(n,ax); a=dv@n; c=dv@v
            half=wd*np.interp(T,[0,.12,.35,.7,1],[.80,1.0,1.0,.74,.30]); thick=.026*np.interp(T,[0,.3,1],[1.25,1.,.5]); bend=.35*c*c/np.maximum(half,.02)
            e=dv@ax; r=np.sqrt((c/half)**2+((a+bend)/thick)**2+(e/.055)**2); w=(r-1)*np.minimum(half,thick)*.9
            f=c/half; long=np.abs(np.sin((f*3.2+.9*T)*math.pi)); cov=np.abs(np.sin(T*21+np.abs(np.sin(f*9))*1.4))
            w=w+np.where(T>.38,.0060*(1-long**.35),.0045*(1-cov**.45))*np.clip(.05-np.abs(w),0,.02)*50
            b=smin(b,w,.012)
        return b
    fc=(lR(np.array([[.30,.105,.02]]))[0]); print('foot',fc.round(3))
    def slab(P):
        x,y,z=P.T; Rz=rot('y',28); q=P@Rz; e=np.maximum(np.abs(q[:,0]+.02+.05*noise(P,2.2,4))-.56,np.abs(q[:,2]+.02+.05*noise(P,2.2,9))-.40)
        top=-.006+.020*fbm(P*[1,.2,1],5,3,2)+.012*facet(P*[1,.5,1],8,3)[0]*np.clip((np.hypot(x,z)-.13)/.12,0,1)
        d=smax(y-top,e+.018*facet(P,9,6)[0]+.012*fbm(P,16,3,8),.018); d=smin(d,smax(ellipsoid(P,(.02,-.035,-.03),(.30,.075,.27)),y-.02,.02),.05); d=smin(d,ellipsoid(P,fc-[-.01,.062,0],(.19,.068,.17)),.05); return smax(d,-.098-y,.004)
    def f(P):
        d=body(P); d=smin(d,boxed(hair,P,hc+[-.22,-.32,-.24],hc+[.22,.20,.24]),.010); d=smin(d,boxed(hand,P,hc+[-.22,-.10,-.24],hc+[.24,.26,.24]),.004); d=smin(d,boxed(swan,P,[-.36,-.02,-.22],[.36,.90,.42]),.007); return smin(d,boxed(slab,P,[-.75,-.12,-.75],[.75,.08,.75]),.014)
    return f,parts,dict(lo=[-.72,-.11,-.72],hi=[.72,1.80,.72])
TOTAL=2.25; YAW=62.        # height incl. slab; the page turns the node by +90 deg, she then faces -z and slightly +x
def final(decimate,OUT,px=2048,tris=24800,hi=.0048,log=print):
    """-> V (world metres, base y=0), F, UV; writes leda_normal/ao.jpg"""
    import bake,os,hashlib,pieces,inspect; from pieces import r_arm_r,r_head,r_leg,r_torso_ra
    key=hashlib.md5((s_all()+str((px,tris,hi))).encode()).hexdigest(); c=scans.C+'/leda.npz'
    if os.path.exists(c) and os.path.exists(OUT+'leda_normal.jpg'):
        d=np.load(c); 
        if str(d['key'])==key: return d['V'],d['F'],d['U']
    f,parts,I=build(.0045); V,F,g=polygonise(f,I['lo'],I['hi'],hi); V,F=biggest(V,F); log('leda high',len(F))
    HV,HF=V,F; 
    # keep more triangles in head and hands: magnify that region before decimation
    C=np.array([-.02,1.53,.07]); rr=np.linspace(0,3,900); w=lambda x:1-sst(x,.16,.75); gg=np.cumsum(np.concatenate([[0],(1+.55*w(rr[1:]))*np.diff(rr)])); dv=V-C; q=np.linalg.norm(dv,axis=1); M=C+dv*(np.interp(q,rr,gg)/np.maximum(q,1e-9))[:,None]
    LV,LF,_=decimate(M,F,tris+300); dv=LV-C; q=np.linalg.norm(dv,axis=1); LV=C+dv*(np.interp(q,gg,rr)/np.maximum(q,1e-9))[:,None]
    y0=LV[:,1].min(); LF=LF[~(LV[LF][:,:,1]<y0+.006).all(1)]                       # no faces under the slab
    ix,inv=np.unique(LF,return_inverse=True); LV=LV[ix]; LF=inv.reshape(-1,3)
    F2,U=bake.unwrap(LV,LF); t=parts; cl=[]
    cl.append(bake.scan_cloud(parts[2],None,region=lambda P:r_head(P)+.018))      # face and curls of the scan; the body keeps the clean sculpted field
    AV,AF,_=decimate(HV,HF,60000); im,A=bake.bake(LV,F2,U,g,cl,px,1.,(AV,AF)); bake.save(im,A,'leda',OUT)
    s=TOTAL/(LV[:,1].max()-LV[:,1].min()); W=(LV-[0,LV[:,1].min(),0])*s@rot('y',YAW).T; log('scale',s)
    np.savez(c,V=W,F=F2,U=U,key=key); return W,F2,U
def s_all():
    import inspect,sys,figure,pieces; return inspect.getsource(sys.modules[__name__])+inspect.getsource(figure)+inspect.getsource(pieces)
if __name__=='__main__':
    import time,sys; t=time.time(); f,parts,I=build(); print('parts',time.time()-t); V,F,g=polygonise(f,I['lo'],I['hi'],.0065); V,F=biggest(V,F); print(len(F),V.min(0),V.max(0),time.time()-t)
    np.savez('cache/leda_prev.npz',V=V,F=F)
    view.scene(); me=view.np2me('a',V,F); me.materials.append(view.mat(col=(.72,.60,.42))); view.sheet([[me]],'chk/leda1.png',yaws=(208,180,150,90,0,-50),px=1000,samples=10,sun=(50,-60),cell=(.86,1.95))
