from vol import *
def crest(P,c,R,r0,r1,a0,a1,z0=0,dz=0,n=11,squash=1.,yaw=0):
    """carved breaking wave: tapering roll on a spiral in a vertical plane, its eye filled like a stone volute"""
    a=np.radians(np.linspace(a0,a1,n)); t=np.linspace(0,1,n); rr=R*(1-.50*t); Ry=rot('y',yaw); c=np.asarray(c,float)
    q=np.stack([rr*np.cos(a),rr*np.sin(a)*squash,z0+dz*t],1)@Ry.T+c; d=tube(P,q,r0*(1-.15*np.sin(t*3.1))+(r1-r0)*t,.02)
    e=(c+Ry@np.array([R*.05,-.02,z0+dz*.5])); d=smin(d,ellipsoid(P,e,(R*.92,R*.92*squash,r0*.62),Ry),.02)
    Q=(P-c)@Ry; g=np.arctan2(Q[:,1],Q[:,0]); rad=np.hypot(Q[:,0],Q[:,1]); return d+.010*np.sin(26*np.log(np.maximum(rad,.02)/R)*.9+g*5)*np.clip(rad/R,0,1)
def rough(P,s,amp=.05,f=3.0,flow=(1,.62,1)):
    Q=P*np.asarray(flow)+.05*np.stack([noise(P,3.1,s+k) for k in range(3)],1); a,b=facet(Q,f,s); a2,b2=facet(Q+3.1,f*2.7,s+40)
    crack=np.exp(-(b/.10)**2)*.45+np.exp(-(b2/.12)**2)*.16
    return -amp*(1.15*a+.42*a2-crack+.25*fbm(P,f*4,3,s+20))
def rock(blobs,seed,amp=.05,f=3.,k=.12,waves=()):
    """rock = blobs with chiselled displacement; waves = smoother carved crests; bottom cut at y=0"""
    def fn(P):
        d=None
        for b in blobs: e=b(P); d=e if d is None else smin(d,e,k)
        m=np.abs(d)<amp*3+.12; d=d.copy(); q=P[m]
        if len(q): d[m]=d[m]+rough(q,seed,amp,f)
        for w in waves: d=smin(d,w(P)+.006*fbm(P,9,2,3),.07)
        return smax(d,-P[:,1],.004)
    return fn
