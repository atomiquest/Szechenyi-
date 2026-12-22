"""Eight bathers, cut 0.35 m under the water line (y=0 = water). Torso: one intact scan bust (Nymph or Hermes) as a volume.
Head: high-resolution head of the same scan (heads.py), individual proportions, closed lids, set rigidly on a modelled neck.
Marching cubes -> about 7k triangles for head and neck, 3k for the body; colours in COLOR_0 (linear)."""
import numpy as np, math, heads
from scipy.spatial import cKDTree
from vol import *
from busts import *
def ss(x,a,b): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def ga(x,c,s): return np.exp(-((x-c)/s)**2)
SKIN=dict(medium=(.52,.34,.25),pale=(.60,.42,.33),tan=(.38,.23,.16),brown=(.20,.115,.075))
# landmarks in the head frame (metres)
LM=dict(N=dict(mid=.002,ex=.0385,ey=-.0085,brow=.0105,nose=-.044,mouth=-.0725,chin=-.108,lipw=.0215,ear=(.012,-.052)),
        H=dict(mid=.0015,ex=.0355,ey=.0005,brow=.0165,nose=-.036,mouth=-.0675,chin=-.105,lipw=.0220,ear=(.012,-.036)))
_G={}
def headgrid(k):
    if k not in _G: V,F=heads.build(k); _G[k]=(mesh_grid(V,F,.0022,.04),V,F)
    return _G[k]
def arm(P,S,E,W,H,r=(.053,.043,.030),k=.03):
    S,E,W,H=[np.asarray(x,float) for x in (S,E,W,H)]; mid=S+(E-S)*.42; f=E+(W-E)*.28
    d=smin(cone(P,S,mid,r[0],r[0]*.93),cone(P,mid,E,r[0]*.93,r[1]),.03); d=smin(d,cone(P,E,f,r[1],r[1]*1.03),.02); d=smin(d,cone(P,f,W,r[1]*1.03,r[2]),.02)
    u=(H-W)/np.linalg.norm(H-W); n=np.array([0,1.,0]); n=n-u*(n@u); n/=np.linalg.norm(n); s=np.cross(n,u); R=np.stack([s,n,u],1)
    d=smin(d,ellipsoid(P,W+u*.055,(.041,.017,.052),R),.02)
    for i,(o,l) in enumerate(((-.030,.062),(-.010,.075),(.011,.072),(.030,.055))): a=W+u*.088+s*o; b=a+u*l*.55-n*.006; c=b+u*l*.45-n*.016; d=smin(d,smin(cone(P,a,b,.0095,.0088),cone(P,b,c,.0088,.0072),.004),.007)
    d=smin(d,cone(P,W+u*.03+s*.034,W+u*.075+s*.062-n*.004,.012,.009),.012); return d
class B:
    def __init__(s,cfg):
        s.c=cfg; s.k=cfg['src']; s.L=LM[s.k]; s.m=-1. if cfg.get('mirror') else 1.; s.w=cfg['water']; s.g=grid('Nymph' if s.k=='N' else 'Hermes'); s.O,s.R=(N_O,N_R) if s.k=='N' else (H_O,H_R); s.hg=headgrid(s.k)[0]
        C,Bm=heads.FR[s.k]; piv=np.array([0.,.055,.030 if s.k=='N' else .0]); cc=(C-s.O)@s.R.T
        s.A=rot('y',cfg['yaw'])@rot('x',cfg.get('pitch',3))@rot('z',cfg.get('roll',0)); v=cc-piv; v=rot('y',cfg.get('tw',-45))@v
        s.H=piv+np.array([v[0]*.7,v[1],v[2]*.8])+[0,cfg.get('up',-.015 if s.k=='N' else -.004),0]
        X=np.stack(np.meshgrid(np.arange(-.09,.09,.004),[.004],np.arange(-.10,.12,.004),indexing='ij'),-1).reshape(-1,3); ins=X[sample(s.g,X@s.R+s.O,.05)<0]; s.stub=np.array([np.median(ins[:,0]),-.012,np.median(ins[:,2])]); s.rs=min(math.sqrt(len(ins)*.004**2/math.pi),.066)
        s.pr={**dict(sx=1,sy=1,sz=1,jaw=0,nose=0,nosew=0,brow=0,chin=0,lip=0,cheek=0,neck=0),**cfg.get('pr',{})}
    def body(s,P): Q=P*[s.m,1,1]-[0,s.w,0]; return Q
    def head(s,Q):          # canonical body space -> head frame of the scan (individual proportions undone)
        h=(Q-s.H)@s.A; p=s.pr; h=h/[p['sx'],p['sy'],p['sz']]; x,y,z=h[:,0]-s.L['mid'],h[:,1],h[:,2]; L=s.L
        jw=1+p['jaw']*(1-ss(y,-.085,-.030))*ss(y,-.16,-.12); nw=1+p['nosew']*ga(y,L['nose'],.016)*(1-ss(np.abs(x),.012,.030))*ss(z,.07,.09)
        dz=p['nose']*ga(x,0,.013)*np.where(y>L['nose'],ga(y,L['nose'],.024),ga(y,L['nose'],.009))*ss(z,.075,.10); dy=p['chin']*(1-ss(y,L['chin']-.004,L['mouth']-.004))*ss(z,.0,.06)*ss(y,-.17,-.13)
        return np.stack([x/jw/nw+L['mid'],y+dy,z-dz],1)
    def skull(s,h,i): z0=-.006; h=h-[s.L['mid'],0,0]; return smin(ellipsoid(h,(0,.006 if s.k=='N' else .014,z0),(.090+i,.092+i,.101+i)),ellipsoid(h,(0,-.035,z0+.004),(.080+i,.085+i,.088+i)),.02)
    def capline(s,h): return h[:,1]-(s.c.get('capy',.035)+h[:,2]*s.c.get('capt',.25))
    def headsdf(s,h):
        x,y,z=h.T; x=x-s.L['mid']; L=s.L; p=s.pr; d=sample(s.hg,h,.04)
        if s.k=='N' and s.c.get('nobun'):
            d=np.where((z<-.02),smax(d,s.skull(h,.004),.010),d); d=np.where((z<-.035)&(y<-.075),smax(d,np.hypot(x,z+.004)-.056,.006),d)
        if s.k=='H':                                       # closed lids over the carved eyeballs
            for q in (-1,1): d=smin(d,ellipsoid(h,(q*L['ex']+L['mid'],L['ey']-.0015,.0745),(.0165,.0120,.0125)),.0025)
        else:
            for q in (-1,1): d=smin(d,ellipsoid(h,(q*L['ex']+L['mid'],L['ey']-.001,.0655),(.0155,.0105,.0115)),.003)
        d=d-p['brow']*ga(y,L['brow']-.001,.0075)*(1-ss(np.abs(x),.040,.056))*ss(z,.05,.08)-p['lip']*ga(y,L['mouth'],.0085)*(1-ss(np.abs(x),.012,.022))*ss(z,.08,.09)-p['cheek']*ga(y,-.062,.035)*ga(np.abs(x),.058,.028)*ss(z,.0,.03)
        d=d+.0016*ga(y,L['mouth']+.0002,.0013)*(1-ss(np.abs(x),.014,.022))*ss(z,.08,.09)
        hm=s.hairline(h); m=(np.abs(d)<.02)&(hm>-.004)
        if m.any(): d[m]=d[m]-.0021*ss(hm[m],-.002,.012)*s.groove(h[m])
        if s.c.get('beard'): d=d-.0045*ss(s.beard(h),-.002,.012)*(1+.5*fbm(h,160,2,4))
        low=smin(np.hypot(x,z+.012)-.064,ellipsoid(np.stack([x,y,z],1),(0,-.055,.045),(.083,.078,.080)),.01); d=np.where(y<-.055,smax(d,low-.35*np.clip(y+.085,0,.03),.006),d)
        return smax(d,-(y+.108+.16*z),.006)                # keep down to just below the jaw
    def beard(s,h):
        x,y,z=h.T; a=np.abs(x-s.L['mid']); L=s.L; top=np.interp(a,[0,.022,.034,.055,.070],[L['nose']-.013,L['nose']-.014,L['mouth']+.002,L['mouth']+.018,L['mouth']+.045]); f=np.minimum(np.minimum(top-y,z-.018),y+.135); return np.minimum(f,np.hypot(a/1.9,(y-L['mouth']+.001))-.0088)
    def hairline(s,h):       # >0 where scalp hair grows
        x,y,z=h.T; a=np.abs(x-s.L['mid'])
        if s.k=='H':
            side=np.interp(z,[-.10,-.055,-.03,-.012,-.006,.026,.031,.048,.052,.060,.072],[-.092,-.086,-.060,-.046,.000,.002,-.020,-.022,.008,.020,.034]); fr=np.interp(a,[0,.03,.05,.065],[.055,.051,.036,.018]); g=np.where(z>.056,fr,side); g=g+s.c.get('recede',0)*ss(z,.02,.06)*(1+.6*ga(a,.04,.018))
        else:
            side=np.interp(z,[-.09,-.03,.0,.0145,.031,.0475,.054,.064],[-.088,-.080,-.072,-.056,-.026,.006,.029,.050]); fr=np.interp(a,[0,.02,.05,.07,.085],[.069,.064,.047,.022,.0]); g=np.where(z>.060,fr,side)
        return np.minimum(y-g,y+.125)
    def groove(s,h):         # wet strands: combed back on the women, falling from the crown on the men
        x,y,z=h.T; x=x-s.L['mid']; w=1.6*noise(h,26,3)+.8*noise(h,60,4)
        t=np.arctan2(y+.015,np.abs(x)+.004)*30+w if s.k=='N' else np.arctan2(x,z+.035)*21+z*22+1.5*w
        return 1-2*np.abs(np.sin(t))**.8
    def neckpts(s):
        up=lambda q:s.H+(np.asarray(q,float)*[s.pr['sx'],s.pr['sy'],s.pr['sz']])@s.A.T; f=s.A[:,2]
        return up((s.L['mid'],-.070,-.014)),up,s.stub
    def tail(s,Q):
        up=s.neckpts()[1]; return tube(Q,[up((0,.022,-.096)),up((.002,-.012,-.118)),up((.003,-.060,-.110)),up((.004,-.110,-.092)),up((.004,-.160,-.084))],[.016,.023,.023,.020,.010],.010)
    def torso(s,Q):
        c=s.c; x,y,z=Q.T; wide,deep,fat=c.get('wide',1.),c.get('deep',1.),c.get('fat',0.); q=np.stack([x/wide,y,(z+.02)/deep-.02],1); d=sample(s.g,q@s.R+s.O,.05); X,Y,Z=q.T
        if s.k=='N':
            d=np.maximum(d,np.where(Y<-.36,Z-.07,-1)); d=np.maximum(d,-box(q,(.10,-.47,.17),(.20,.10,.14))); d=smax(d,Y-.030-.9*np.clip(np.hypot(X-s.stub[0],Z-s.stub[2])-.05,0,1)*-1,.018)
        else:
            zl=np.interp(np.abs(X),[.075,.115],[.17,.070]); d=smax(d,Z-zl,.05); d=np.maximum(d,np.where(Y<-.30,Z-.10,-1)); d=smax(d,Y-.012,.02)
            for sx in (-1,1):
                if not c.get('noarms'): d=smin(d,arm(q,(sx*.160,-.098,.0),(sx*.218,-.37,.030),(sx*.150,-.52,.20),(sx*.10,-.55,.28),(.058+fat*.3,.048,.032)),.045)
                d=smin(d,cone(q,(sx*.150,-.095,.012),(sx*.062,-.135,.052),.050+fat*.3,.045+fat*.3),.06); d=smin(d,cone(q,(sx*.155,-.12,.0),(sx*.085,-.24,.035),.052+fat*.3,.050+fat*.3),.06)
        return d-fat
    def neck(s,Q):
        top,up,bot=s.neckpts(); n=s.pr['neck']; r0,r1=(.046+n,min(.053,s.rs)+n) if s.k=='N' else (.055+n,min(.062,s.rs)+n); d=cone(Q,top,bot,r0,r1)
        zc=.050 if s.k=='N' else .058
        for q in (-1,1):                                    # sternocleidomastoid, trapezius edge
            d=smin(d,cone(Q,up((q*.060,-.062,-.018)),np.array([q*.016,-.050,zc-.004]),.0125,.0085),.018)
        return smin(d,cone(Q,up((0,-.105,.040)),np.array([0,-.035,zc-.016]),.016,.018),.028)
    def fn(s,P):
        Q=s.body(P); d=smin(s.torso(Q),s.neck(Q),.030 if s.k=='N' else .035); r=np.linalg.norm(Q-s.H,axis=1); m=r<.24
        if m.any():
            h=s.head(Q[m]); e=s.headsdf(h); u=smin(d[m],e,.012)
            if s.c.get('tail'): an=Q[m][:,1]*42; u=smin(u,s.tail(Q[m])-.0016*np.sin(an+7*np.sin(Q[m][:,0]*60)),.006)
            cap=s.c.get('cap')
            if cap:
                cl=s.capline(h); a=np.arctan2(h[:,0],h[:,2]); i=.0015 if cap=='beanie' else .0010
                k=s.skull(h,i)
                if cap=='beanie':
                    k=k-.0011*np.cos(a*40)-.012*ss(h[:,1],.065,.11)*(1-np.clip(np.hypot(h[:,0],h[:,2]+.02)/.10,0,1)**2); k=smax(k,-cl,.008); k=smin(k,smax(np.abs(s.skull(h,.0060))-.0048,np.abs(cl-.020)-.021,.006)-.0009*np.cos(a*40),.004)
                else: k=k-.0012*fbm(h*[1,.5,1],45,2,5); k=smax(k,-cl,.003)
                u=np.where(cl>.003,smax(u,s.skull(h,i-.003),.004),u); u=np.minimum(u,k)
            d[m]=u
        for a_ in s.c.get('arms',()): d=smin(d,arm(P*[s.m,1,1],*a_,r=(.052,.043,.029)),.045)
        return smax(d,-.35-P[:,1],.002)
def split(V,F,f,mask=None):
    """cut mesh edges where f changes sign (only edges with both ends in mask); stays conforming"""
    f=np.where(np.abs(f)<1e-4,1e-4,f); s=f>0; mk=np.ones(len(V),bool) if mask is None else mask; nv=len(V);E={};VV=[];new=[]
    X=lambda i,j:(s[i]!=s[j])&mk[i]&mk[j]; c=np.stack([X(F[:,q],F[:,(q+1)%3]) for q in range(3)],1); n=c.sum(1); cr=n>0
    def mid(i,j):
        k=(i,j) if i<j else (j,i)
        if k not in E: t=f[i]/(f[i]-f[j]); E[k]=nv+len(VV); VV.append((i,j,min(max(t,.04),.96)))
        return E[k]
    for t,e in zip(F[cr].tolist(),c[cr].tolist()):
        if sum(e)==2: o=(e.index(False)+2)%3; a,b,d=t[o],t[(o+1)%3],t[(o+2)%3]; p,q=mid(a,b),mid(a,d); new+=[(a,p,q),(p,b,d),(p,d,q)]
        else: o=e.index(True); a,b,d=t[o],t[(o+1)%3],t[(o+2)%3]; p=mid(a,b); new+=[(a,p,d),(p,b,d)]
    if not new: return V,F
    i,j,t=[np.array(z) for z in zip(*VV)]; t=t[:,None]; return np.concatenate([V,V[i]*(1-t)+V[j]*t]),np.concatenate([F[~cr],np.array(new)])
def make(cfg,decimate,h=.0028):
    b=B(cfg); L=b.L; c=cfg; wx=.80 if 'arms' in c else .40; V,F,_=polygonise(b.fn,[-wx,-.36,-.36],[wx,.56,.50],h); V,F=biggest(V,F); V=smooth(V,F,1,.5,-.52)
    if b.k=='H':                                            # melt the cut edges on the chest
        from scipy.sparse import coo_matrix
        Q=b.body(V); w_=(ss(Q[:,2],.0,.03)*ss(Q[:,1],-.42,-.34)*(1-ss(Q[:,1],-.095,-.065))*(1-ss(np.abs(Q[:,0]),.13,.17)))[:,None]; a=np.where(w_[:,0]>0)[0]; e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); A_=coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(len(V),)*2).tocsr(); dg=np.asarray(A_.sum(1)).ravel()[:,None]; Aa=A_[a]
        for _ in range(420): V[a]=V[a]+.6*w_[a]*(Aa@V/dg[a]-V[a])
    HV,HF=V,F; HN_=vnormals(V,F); Cw=(b.H+[0,b.w,0]+b.A[:,2]*.035)*[b.m,1,1]          # face-weighted decimation
    rr=np.linspace(0,1.9,1200); gg=np.cumsum(np.concatenate([[0],(1+c.get('mag',4.2)*(1-ss(rr[1:],.165,.27))+.9*(1-ss(rr[1:],.05,.12)))*np.diff(rr)])); dv=V-Cw; q=np.linalg.norm(dv,axis=1); M=Cw+dv*(np.interp(q,rr,gg)/np.maximum(q,1e-9))[:,None]
    V,F,_=decimate(M,F,c.get('tris',10400)); dv=V-Cw; q=np.linalg.norm(dv,axis=1); V=Cw+dv*(np.interp(q,gg,rr)/np.maximum(q,1e-9))[:,None]
    def near(V): return np.linalg.norm(b.body(V)-b.H,axis=1)<.235
    def fields(V,want=False):
        Q=b.body(V); h=b.head(Q); nr=near(V); hf=np.where(nr,b.hairline(h),-1.)
        if b.k=='N' and not c.get('nobun'): hf=np.where(nr,np.maximum(hf,np.minimum(-.050-h[:,2],np.minimum(h[:,1]+.120,np.maximum(np.hypot(h[:,0]-L['mid'],h[:,2]+.004)-.060,h[:,1]+.075)))),hf)
        if c.get('tail'): hf=np.maximum(hf,np.minimum(.0075-b.tail(Q),.02))
        cf=np.where(nr,np.minimum(b.capline(h)+.001,b.skull(h,.0)+.003),-1.) if c.get('cap') else np.full(len(V),-1.)
        x=np.abs(Q[:,0]); y=Q[:,1]; neckl=np.where(Q[:,2]>-.055,-.158,-.235); sf=np.maximum(np.minimum(neckl-y,.126-x),np.minimum(.0095-np.abs(x-.080),np.minimum(y+.36,.032-y))) if b.k=='N' else np.full(len(V),-1.)
        ax=np.abs(h[:,0]-L['mid']); lx=(ax-L['ex'])/.0150; ly=L['ey']-.0050+.0040*lx**2; ew=nr&(h[:,2]>.04)&(np.abs(h[:,1]-L['ey'])<.022)&(np.abs(lx)<1.6); th=.00105*(1.15-.35*np.clip(np.abs(lx),0,1)); lf=np.where(ew,np.minimum(th-np.abs(h[:,1]-ly),.0150-np.abs(ax-L['ex'])),-1.)
        bx=(ax-.013)/.039; by=L['brow']+(.0045 if b.k=='N' else .0030)*np.sin(np.clip(bx,-.1,1.1)*2.7)-.0030*np.clip(bx-.55,0,1); bt=(.0024 if b.k=='N' else .0034)*c.get('browk',1)*(1-.60*np.clip(bx,0,1)); bw=nr&(h[:,2]>.04)&(np.abs(h[:,1]-by)<.022)&(bx>-.35)&(bx<1.35); bf=np.where(bw,np.minimum(bt-np.abs(h[:,1]-by),.0195-np.abs(ax-.0325)),-1.)
        s_l=((h[:,1]-ly-th,ew),(h[:,1]-ly+th,ew),(.0150-np.abs(ax-L['ex']),ew),(h[:,1]-by-bt,bw),(h[:,1]-by+bt,bw),(.0195-np.abs(ax-.0325),bw))
        if want: return s_l
        hf=hf+np.where(nr,.0032*fbm(h,75,2,21),0); return Q,h,hf,cf,sf,lf,bf
    V,F=split(V,F,fields(V)[3]) if c.get('cap') else (V,F); 
    if b.k=='N':
        for g_,mk in ((lambda Q:.126-np.abs(Q[:,0]),lambda Q:(Q[:,1]<-.13)&(Q[:,1]>-.36)),(lambda Q:np.abs(Q[:,0])-.0895,lambda Q:(Q[:,1]>-.26)&(Q[:,1]<.05)),(lambda Q:np.abs(Q[:,0])-.0705,lambda Q:(Q[:,1]>-.26)&(Q[:,1]<.05)),(lambda Q:np.where(Q[:,2]>-.055,-.158,-.235)-Q[:,1],lambda Q:np.abs(Q[:,0])<.14)): Q=b.body(V); V,F=split(V,F,g_(Q),mk(Q))
    for q in range(6): f_,m_=fields(V,True)[q]; V,F=split(V,F,f_,m_)
    a=V[F]; F=F[np.linalg.norm(np.cross(a[:,1]-a[:,0],a[:,2]-a[:,0]),axis=1)>1e-10]
    d,i=cKDTree(HV).query(V,k=4,workers=2); w_=1/(d+3e-4); N=(HN_[i]*w_[...,None]).sum(1); N/=np.maximum(np.linalg.norm(N,axis=1),1e-9)[:,None]
    AV,AF,_=decimate(HV,HF,60000); fine=ao(V,N,AV,AF,56,.030,False); wide_=ao(V,N,AV,AF,72,.30,False)
    fc=V[F].mean(1); _,_,h2,c2,s2,l2,b2=fields(fc); lab=np.where(c2>0,2,np.where(l2>0,4,np.where(h2>0,1,np.where(b2>0,5,np.where(s2>0,3,0))))); un,inv=np.unique(F*6+lab[:,None],return_inverse=True); vi=un//6; T=un%6; F2=inv.reshape(-1,3); P=V[vi]; Nn=N[vi]; fine=fine[vi]; wide_=wide_[vi]
    Q,h,hf,cf,sf,lf,bf=fields(P); x=h[:,0]-L['mid']; ax=np.abs(x); y=h[:,1]; z=h[:,2]; nr=near(P); sk=np.array(SKIN[c['skin']]); lum=sk.mean()
    col=sk*(1+.10*fbm(Q,9,3,31)+.05*fbm(Q,60,2,12))[:,None]; hc=np.array(c['haircol'])
    face=nr*ss(z,.035,.065); red=.42*ga(ax,.043,.022)*ga(y,L['nose']-.004,.024)*face+.45*ga(x,0,.012)*ga(y,L['nose'],.012)*nr*ss(z,.085,.105)+.40*nr*ga(z,L['ear'][0],.024)*ga(y,L['ear'][1],.030)*ss(ax,.062,.075)+.16*ss(Q[:,1],-.16,-.05)*(1-ss(Q[:,1],-.03,.03))+.12*fbm(Q,14,2,8)
    red=np.clip(red,0,.7)[:,None]; col=col*(1-red*np.array([.02,.24,.26])); 
    lid=.20*ga(ax,L['ex'],.019)*ga(y,L['ey']-.003,.011)*face; col=col*(1-lid[:,None]*[.7,1.,1.])
    lipc=np.clip(1.2-np.maximum(np.abs(x)/L['lipw'],np.abs(y-L['mouth'])/(.0095*(1-.45*np.clip(ax/L['lipw'],0,1)**2))),0,.35)/.35*face; lc=sk*np.array([.80,.50,.52])+np.array([.015,0,0]); col=col*(1-.75*lipc[:,None])+lc*.75*lipc[:,None]; col=col*(1-.55*(ga(y,L['mouth'],.0013)*(ax<L['lipw'])*face))[:,None]
    st=c.get('stubble',0)*ss(b.beard(h),-.010,.012)*nr if (c.get('stubble') or c.get('beard')) else np.zeros(len(P))
    if c.get('beard'): st=.86*ss(b.beard(h),-.004,.008)*nr*(1+.18*fbm(h,150,2,9))
    st=np.clip(st,0,.92)[:,None]; col=col*(1-st)+(hc*1.25+sk*.06)*st
    br=((T==5)*(.80+.25*fbm(h*[1,.5,1],240,1,3))*(.55+.45*ss(ax,.012,.022))*(1-.35*ss(ax,.040,.052)))[:,None]; col=col*(1-br)+(hc*1.15+sk*.04)*br
    strand=.42*b.groove(h)+.30*fbm(np.stack([h[:,0]*1.6,h[:,1]*.55,h[:,2]*.9],1),130,2,6)+.6*np.clip((fine-.85)*4,-1,.6); th_=c.get('thin',0); s_=ss(hf,-.0055,.0050+.045*th_)*(1-.5*th_*ss(y,.03,.07)); s_=np.where((T==2)|(T==4),0,s_)[:,None]; col=col*(1-s_)+hc*np.clip(1+strand,.22,2.1)[:,None]*s_
    if c.get('cap'): cc=np.array(c['capcol'])*np.clip(1+.10*fbm(h,50,2,3)+(.35*np.cos(np.arctan2(h[:,0],h[:,2])*40) if c['cap']=='beanie' else 0),.4,1.5)[:,None]; col[T==2]=cc[T==2]
    col[T==3]=np.array(c.get('suit',(.012,.016,.05))); col[T==4]=(hc*.55+.006)
    skin_=((T==0)|(T==5))[:,None]*(1-s_); occ=np.clip(.10+.94*fine,.18,1.)[:,None]*np.clip(wide_*1.10,.25,1)[:,None]; tint=occ**(1+skin_*np.array([-.20,.08,.14])); under=(1-.30*ss(-P[:,1],.0,.20))[:,None]; col=np.clip(col*tint*under,.002,1)
    return P,F2,np.array(['skin','hair','cloth','cloth','hair','skin'],object)[lab],col,Nn,int((near(fc)).sum())
BLACK=(.013,.010,.0085);DARK=(.024,.0145,.0095);BROWN=(.050,.027,.015);GREY=(.20,.19,.18)
CFG=dict(
 bather_a=dict(src='N',water=.150,yaw=11,pitch=5,roll=2,tw=-42,skin='pale',haircol=BROWN,suit=(.010,.014,.045),browk=.8,pr=dict(lip=.0008)),
 bather_b=dict(src='H',water=.180,yaw=29,pitch=3,roll=-2,tw=-60,wide=1.05,deep=1.04,fat=.003,haircol=BLACK,skin='medium',stubble=.42,pr=dict(jaw=.03,nose=-.0015,brow=.0010)),
 bather_c=dict(src='N',mirror=True,water=.120,yaw=23,pitch=7,roll=2,tw=-30,skin='medium',haircol=(.040,.021,.012),cap='beanie',capcol=(.26,.020,.018),capy=.006,capt=.27,nobun=True,suit=(.02,.02,.022),pr=dict(sx=1.03,sy=.97,nose=-.003,nosew=.10,cheek=.0025,lip=.0012)),
 bather_d=dict(src='H',mirror=True,water=.215,yaw=44,pitch=6,roll=2,tw=-45,wide=1.17,deep=1.20,fat=.007,haircol=GREY,skin='pale',recede=.009,thin=.35,browk=.7,stubble=.12,pr=dict(sx=1.055,sz=1.02,jaw=.11,nose=.003,nosew=.18,brow=.0022,chin=-.003,cheek=.0055,lip=-.0008,neck=.007)),
 bather_e=dict(src='N',water=.095,yaw=-5,pitch=-2,roll=-3,tw=-58,wide=1.06,deep=1.07,fat=.006,skin='tan',haircol=BLACK,cap='cap',capcol=(.42,.47,.52),capy=.022,capt=.42,nobun=True,suit=(.09,.012,.03),pr=dict(sx=1.02,jaw=.05,nose=.002,cheek=.0035,lip=.0016,neck=.003)),
 bather_f=dict(src='H',mirror=True,water=.150,yaw=7,pitch=-2,roll=-3,tw=-82,wide=1.02,haircol=BLACK,skin='tan',beard=True,pr=dict(sx=.975,sy=1.02,jaw=-.04,nose=.0035,nosew=-.06,brow=.0016)),
 bather_g=dict(src='N',water=.165,yaw=3,pitch=3,roll=3,tw=-50,skin='tan',haircol=BLACK,nobun=True,tail=True,suit=(.012,.012,.014),pr=dict(sx=.985,sy=1.015,nose=.0025,jaw=-.03,lip=.0010)),
 bather_h=dict(src='H',water=.170,yaw=19,pitch=-7,roll=3,tw=-70,wide=1.05,deep=1.03,fat=.003,haircol=(.018,.012,.009),skin='brown',noarms=True,stubble=.3,arms=[((s*.162,.075,-.004),(s*.405,.135,-.125),(s*.595,.195,-.075),(s*.68,.197,-.045)) for s in (-1,1)],pr=dict(sx=1.02,sy=.985,jaw=.06,nose=-.004,nosew=.24,brow=.0008,lip=.0030)))
def run(emit,decimate,boxuv,only=None):
    for n,c in CFG.items():
        if only and n not in only: continue
        V,F,mat,col,N,hd=make(c,decimate); emit(n,[(V,F,boxuv(V,F),mat,col)],normals=N); print('   head/neck triangles',hd)
if __name__=='__main__':
    import sys,view,props,bpy; names=['bather_'+q for q in sys.argv[1]]; view.scene(); rows=[]
    M={'skin':view.mat('skin',(1,1,1),.38,vcol=True),'hair':view.mat('hair',(1,1,1),.30,vcol=True),'cloth':view.mat('cloth',(1,1,1),.7,vcol=True)}
    for n in names:
        V,F,mat,col,N,hd=make(CFG[n],props.decimate); print(n,len(F),'head',hd,V.min(0).round(2),V.max(0).round(2),flush=True); kp=(V[F][:,:,1]>-.03).any(1); F=F[kp]; mat=mat[kp]; me=view.np2me(n,V,F,col=col); me.normals_split_custom_set_from_vertices(np.stack([N[:,0],-N[:,2],N[:,1]],1))
        ks=['skin','hair','cloth']; [me.materials.append(M[k]) for k in ks]; me.polygons.foreach_set('material_index',np.array([ks.index(k) for k in mat],np.int32)); rows.append([me])
    l=bpy.data.lights.new('key','SUN'); l.energy=3.2; l.color=(1,.80,.56); l.angle=.05; o=bpy.data.objects.new('key',l); o.rotation_euler=(math.radians(62),0,math.radians(-58)); bpy.context.scene.collection.objects.link(o); np.savez('cache/dbg.npz',V=V,F=F)
    far=len(sys.argv)>5; view.sheet(rows,sys.argv[2],yaws=[float(x) for x in sys.argv[3].split(',')],px=int(sys.argv[4]),samples=40,cell=(.72,.52) if far else (.50,.50),center=.225,world=(.16,.21,.36),energy=.0001)
