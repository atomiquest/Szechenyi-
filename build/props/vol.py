"""Volume + mesh helpers for the props (numpy/numba). All coordinates: three.js axes, metres."""
import numpy as np, numba as nb, math
from numba import njit, prange

# ---------- mesh -> signed distance grid (narrow band) ----------
@njit(cache=True, fastmath=True)
def _ptd2(px,py,pz,a,b,c):
    abx=b[0]-a[0];aby=b[1]-a[1];abz=b[2]-a[2]
    acx=c[0]-a[0];acy=c[1]-a[1];acz=c[2]-a[2]
    apx=px-a[0];apy=py-a[1];apz=pz-a[2]
    d1=abx*apx+aby*apy+abz*apz; d2=acx*apx+acy*apy+acz*apz
    if d1<=0 and d2<=0: return apx*apx+apy*apy+apz*apz
    bpx=px-b[0];bpy=py-b[1];bpz=pz-b[2]
    d3=abx*bpx+aby*bpy+abz*bpz; d4=acx*bpx+acy*bpy+acz*bpz
    if d3>=0 and d4<=d3: return bpx*bpx+bpy*bpy+bpz*bpz
    vc=d1*d4-d3*d2
    if vc<=0 and d1>=0 and d3<=0:
        v=d1/(d1-d3); x=apx-v*abx;y=apy-v*aby;z=apz-v*abz; return x*x+y*y+z*z
    cpx=px-c[0];cpy=py-c[1];cpz=pz-c[2]
    d5=abx*cpx+aby*cpy+abz*cpz; d6=acx*cpx+acy*cpy+acz*cpz
    if d6>=0 and d5<=d6: return cpx*cpx+cpy*cpy+cpz*cpz
    vb=d5*d2-d1*d6
    if vb<=0 and d2>=0 and d6<=0:
        w=d2/(d2-d6); x=apx-w*acx;y=apy-w*acy;z=apz-w*acz; return x*x+y*y+z*z
    va=d3*d6-d5*d4
    if va<=0 and (d4-d3)>=0 and (d5-d6)>=0:
        w=(d4-d3)/((d4-d3)+(d5-d6))
        x=bpx-w*(c[0]-b[0]);y=bpy-w*(c[1]-b[1]);z=bpz-w*(c[2]-b[2]); return x*x+y*y+z*z
    den=1.0/(va+vb+vc); v=vb*den; w=vc*den
    x=apx-v*abx-w*acx;y=apy-v*aby-w*acy;z=apz-v*abz-w*acz
    return x*x+y*y+z*z

@njit(cache=True, fastmath=True)
def _sdf(V,F,o,h,nx,ny,nz,band):
    D=np.full((nx,ny,nz),band*band,np.float32)
    cross=np.zeros((nx,ny,nz),np.int8)
    for t in range(len(F)):
        a=V[F[t,0]];b=V[F[t,1]];c=V[F[t,2]]
        lo=np.empty(3,np.int64);hi=np.empty(3,np.int64);n=(nx,ny,nz)
        for k in range(3):
            lo[k]=max(0,int(math.floor((min(a[k],b[k],c[k])-band-o[k])/h)))
            hi[k]=min(n[k]-1,int(math.ceil((max(a[k],b[k],c[k])+band-o[k])/h)))
        for i in range(lo[0],hi[0]+1):
            x=o[0]+i*h
            for j in range(lo[1],hi[1]+1):
                y=o[1]+j*h
                for k in range(lo[2],hi[2]+1):
                    d=_ptd2(x,y,o[2]+k*h,a,b,c)
                    if d<D[i,j,k]: D[i,j,k]=d
        # parity crossings along +z columns (rays offset by a tiny amount)
        ex=1.37e-6;ey=2.11e-6
        i0=max(0,int(math.floor((min(a[0],b[0],c[0])-o[0])/h)));i1=min(nx-1,int(math.ceil((max(a[0],b[0],c[0])-o[0])/h)))
        j0=max(0,int(math.floor((min(a[1],b[1],c[1])-o[1])/h)));j1=min(ny-1,int(math.ceil((max(a[1],b[1],c[1])-o[1])/h)))
        den=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if den==0: continue
        for i in range(i0,i1+1):
            x=o[0]+i*h+ex
            for j in range(j0,j1+1):
                y=o[1]+j*h+ey
                u=((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/den
                v=((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/den
                if u>=0 and v>=0 and u+v<=1:
                    z=a[2]+u*(b[2]-a[2])+v*(c[2]-a[2])
                    k=int(math.ceil((z-o[2])/h))
                    if k<0:k=0
                    if k<nz: cross[i,j,k]^=1
    for i in range(nx):
        for j in range(ny):
            s=0
            for k in range(nz):
                s^=cross[i,j,k]
                d=math.sqrt(D[i,j,k]); D[i,j,k]=-d if s else d
    return D

class Grid:
    def __init__(s,D,o,h): s.D=D;s.o=np.asarray(o,float);s.h=float(h)
def mesh_grid(V,F,h,band=0.05):
    """exact distance within 2.5 voxels, extended to `band` with a Euclidean distance transform"""
    from scipy.ndimage import distance_transform_edt
    lo=V.min(0)-band-h; hi=V.max(0)+band+h
    n=np.ceil((hi-lo)/h).astype(int)+1; nb0=2.5*h
    D=_sdf(V.astype(np.float64),F.astype(np.int64),lo,h,n[0],n[1],n[2],nb0)
    far=np.abs(D)>=nb0*.999
    e,(i,j,k)=distance_transform_edt(far,return_indices=True); A=np.abs(D[i,j,k])+e.astype(np.float32)*h*.97
    D=np.where(far,np.sign(D)*np.minimum(A,band),D).astype(np.float32); return Grid(D,lo,h)

@njit(cache=True, fastmath=True, parallel=True)
def _samp(D,o,h,P,out,far):
    nx,ny,nz=D.shape
    for q in prange(P.shape[0]):
        x=(P[q,0]-o[0])/h;y=(P[q,1]-o[1])/h;z=(P[q,2]-o[2])/h
        if x<0 or y<0 or z<0 or x>=nx-1.001 or y>=ny-1.001 or z>=nz-1.001:
            out[q]=far; continue
        i=int(x);j=int(y);k=int(z);a=x-i;b=y-j;c=z-k
        out[q]=((D[i,j,k]*(1-c)+D[i,j,k+1]*c)*(1-b)+(D[i,j+1,k]*(1-c)+D[i,j+1,k+1]*c)*b)*(1-a)+((D[i+1,j,k]*(1-c)+D[i+1,j,k+1]*c)*(1-b)+(D[i+1,j+1,k]*(1-c)+D[i+1,j+1,k+1]*c)*b)*a
def sample(g,P,far=None):
    P=np.ascontiguousarray(P,np.float64); out=np.empty(len(P),np.float32)
    _samp(g.D,g.o,g.h,P,out,float(g.D.max()) if far is None else far); return out

# ---------- primitives, vectorised over P (N,3) ----------
def smin(a,b,k):
    if k<=0: return np.minimum(a,b)
    h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def smax(a,b,k): return -smin(-a,-b,k)
def sphere(P,c,r): return np.linalg.norm(P-np.asarray(c),axis=1)-r
def ellipsoid(P,c,r,R=None):
    q=P-np.asarray(c,float)
    if R is not None: q=q@R            # R columns = local axes
    r=np.asarray(r,float); k0=np.linalg.norm(q/r,axis=1); k1=np.linalg.norm(q/(r*r),axis=1)
    return k0*(k0-1)/np.maximum(k1,1e-9)
def cone(P,a,b,r1,r2):
    """rounded cone"""
    a=np.asarray(a,float);b=np.asarray(b,float); ba=b-a; l2=ba@ba; rr=r1-r2; a2=l2-rr*rr; il2=1/l2
    pa=P-a; y=pa@ba; z=y-l2; x=pa*l2-y[:,None]*ba; x2=np.einsum('ij,ij->i',x,x); y2=y*y*l2; z2=z*z*l2
    k=np.sign(rr)*rr*rr*x2
    out=(np.sqrt(np.maximum(x2*a2*il2,0))+y*rr)*il2-r1
    m1=np.sign(z)*a2*z2>k; m2=np.sign(y)*a2*y2<k
    out=np.where(m2,np.sqrt(np.maximum(x2+y2,0))*il2-r1,out)
    return np.where(m1,np.sqrt(np.maximum(x2+z2,0))*il2-r2,out)
def box(P,c,hs,R=None,r=0):
    q=P-np.asarray(c,float)
    if R is not None: q=q@R
    q=np.abs(q)-(np.asarray(hs,float)-r)
    return np.linalg.norm(np.maximum(q,0),axis=1)+np.minimum(q.max(1),0)-r
def tube(P,pts,rad,k=0.0):
    d=None
    for i in range(len(pts)-1):
        e=cone(P,pts[i],pts[i+1],rad[i],rad[i+1]+1e-6); d=e if d is None else smin(d,e,k)
    return d
def rot(ax,deg):
    a=math.radians(deg);c,s=math.cos(a),math.sin(a)
    if not isinstance(ax,str): pass
    elif ax=='x': return np.array([[1,0,0],[0,c,-s],[0,s,c]],float)
    elif ax=='y': return np.array([[c,0,s],[0,1,0],[-s,0,c]],float)
    elif ax=='z': return np.array([[c,-s,0],[s,c,0],[0,0,1]],float)
    ax=np.asarray(ax,float);ax=ax/np.linalg.norm(ax);K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]])
    return np.eye(3)+s*K+(1-c)*K@K
def align(a,b):
    """rotation taking direction a to direction b"""
    a=np.asarray(a,float)/np.linalg.norm(a);b=np.asarray(b,float)/np.linalg.norm(b)
    v=np.cross(a,b);s=np.linalg.norm(v)
    if s<1e-9: return np.eye(3) if a@b>0 else rot(np.cross(a,[1,.3,.2]),180)
    return rot(v,math.degrees(math.atan2(s,a@b)))

# ---------- value noise ----------
@njit(cache=True)
def _hash(i,j,k,s):
    n=(i*73856093)^(j*19349663)^(k*83492791)^(s*2654435761)
    n&=0xffffffff; n=((n>>13)^n)&0xffffffff; n=(n*((n*n*15731+789221)&0xffffffff)+1376312589)&0x7fffffff
    return n/1073741824.0-1.0
@njit(cache=True, parallel=True)
def _noise(P,f,s,out):
    for q in prange(P.shape[0]):
        x=P[q,0]*f;y=P[q,1]*f;z=P[q,2]*f
        i=int(math.floor(x));j=int(math.floor(y));k=int(math.floor(z));a=x-i;b=y-j;c=z-k
        a=a*a*a*(a*(a*6-15)+10);b=b*b*b*(b*(b*6-15)+10);c=c*c*c*(c*(c*6-15)+10);v=0.0
        for di in range(2):
            for dj in range(2):
                for dk in range(2):
                    v+=_hash(i+di,j+dj,k+dk,s)*(a if di else 1-a)*(b if dj else 1-b)*(c if dk else 1-c)
        out[q]=v
def noise(P,f,s=0):
    P=np.ascontiguousarray(P,np.float64); out=np.empty(len(P)); _noise(P,float(f),int(s),out); return out
def fbm(P,f,oct=4,s=0,g=.5,ridged=False):
    v=0;a=1;t=0
    for i in range(oct):
        n=noise(P,f,s+i); v=v+a*((1-2*np.abs(n)) if ridged else n); t+=a; a*=g; f*=2.03
    return v/t
@njit(cache=True, parallel=True)
def _worley(P,f,s,o1,o2):
    for q in prange(P.shape[0]):
        x=P[q,0]*f;y=P[q,1]*f;z=P[q,2]*f; i=int(math.floor(x));j=int(math.floor(y));k=int(math.floor(z)); a=9.;b=9.
        for di in range(-1,2):
            for dj in range(-1,2):
                for dk in range(-1,2):
                    u=i+di+.5+.45*_hash(i+di,j+dj,k+dk,s)-x;v=j+dj+.5+.45*_hash(i+di,j+dj,k+dk,s+7)-y;w=k+dk+.5+.45*_hash(i+di,j+dj,k+dk,s+13)-z
                    d=math.sqrt(u*u+v*v+w*w)
                    if d<a: b=a;a=d
                    elif d<b: b=d
        o1[q]=a;o2[q]=b
def worley(P,f,s=0):
    P=np.ascontiguousarray(P,np.float64); a=np.empty(len(P));b=np.empty(len(P)); _worley(P,float(f),int(s),a,b); return a,b

@njit(cache=True, parallel=True)
def _facet(P,f,s,out,edge):
    for q in prange(P.shape[0]):
        x=P[q,0]*f;y=P[q,1]*f;z=P[q,2]*f; i=int(math.floor(x));j=int(math.floor(y));k=int(math.floor(z)); a=9.;b=9.;v=0.
        for di in range(-1,2):
            for dj in range(-1,2):
                for dk in range(-1,2):
                    I=i+di;J=j+dj;K=k+dk
                    u=I+.5+.48*_hash(I,J,K,s)-x;w=J+.5+.48*_hash(I,J,K,s+7)-y;t=K+.5+.48*_hash(I,J,K,s+13)-z; d=math.sqrt(u*u+w*w+t*t)
                    if d<a: b=a;a=d;v=u*_hash(I,J,K,s+17)+w*_hash(I,J,K,s+19)+t*_hash(I,J,K,s+23)+.35*_hash(I,J,K,s+29)
                    elif d<b: b=d
        out[q]=v;edge[q]=b-a
def facet(P,f,s=0):
    """chiselled stone: random plane per cell -> (height ~+-1, distance to the crack)"""
    P=np.ascontiguousarray(P,np.float64); a=np.empty(len(P));b=np.empty(len(P)); _facet(P,float(f),int(s),a,b); return a,b
# ---------- polygonise ----------
def polygonise(fn,lo,hi,h,chunk=1_000_000,B=6,lip=1.6):
    """sparse: evaluate a coarse lattice first, then only blocks that may contain the surface"""
    from skimage.measure import marching_cubes
    lo=np.asarray(lo,float);hi=np.asarray(hi,float);nb_=np.ceil((hi-lo)/(h*B)).astype(int); n=nb_*B+1
    c=[lo[i]+h*B*(np.arange(nb_[i])+.5) for i in range(3)]; X=np.stack(np.meshgrid(*c,indexing='ij'),-1).reshape(-1,3)
    C=np.concatenate([fn(X[i:i+chunk]) for i in range(0,len(X),chunk)]).reshape(nb_)
    r=h*B*math.sqrt(3)/2*lip; act=np.argwhere(np.abs(C)<=r)
    D=np.repeat(np.repeat(np.repeat(np.where(C<0,-r,r).astype(np.float32),B,0),B,1),B,2); D=np.pad(D,((0,1),)*3,mode='edge')
    g=np.stack(np.meshgrid(*[np.arange(B+1)]*3,indexing='ij'),-1).reshape(-1,3); m=max(1,chunk//len(g))
    for i in range(0,len(act),m):
        I=(act[i:i+m]*B)[:,None,:]+g[None]; I=I.reshape(-1,3); D[I[:,0],I[:,1],I[:,2]]=fn(lo+h*I)
    V,F,_,_=marching_cubes(D,0.0,spacing=(h,h,h)); V=V+lo
    F=F[:,::-1] if signed_volume(V,F)<0 else F
    return V,F.astype(np.int64),Grid(D,lo,h)
def signed_volume(V,F):
    a,b,c=V[F[:,0]],V[F[:,1]],V[F[:,2]]; return np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6
def biggest(V,F,keep=1,minfrac=None):
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    n=len(V); e=np.concatenate([F[:,[0,1]],F[:,[1,2]]]); _,l=connected_components(coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(n,n)),directed=False)
    cnt=np.bincount(l[F[:,0]]); ok=np.argsort(-cnt)[:keep] if minfrac is None else np.where(cnt>minfrac*cnt.max())[0]
    m=np.isin(l[F[:,0]],ok); F=F[m]; u,inv=np.unique(F,return_inverse=True); return V[u],inv.reshape(-1,3)
def smooth(V,F,it=5,lam=.5,mu=-.53):
    from scipy.sparse import coo_matrix
    n=len(V); e=np.concatenate([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]])
    A=coo_matrix((np.ones(len(e)),(e[:,0],e[:,1])),(n,n)).tocsr(); A.data[:]=1
    d=np.asarray(A.sum(1)).ravel()
    for i in range(it):
        V=V+lam*(A@V/d[:,None]-V); V=V+mu*(A@V/d[:,None]-V)
    return V
def vnormals(V,F):
    n=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]]); N=np.zeros_like(V)
    for i in range(3): np.add.at(N,F[:,i],n)
    return N/np.maximum(np.linalg.norm(N,axis=1),1e-12)[:,None]

# ---------- ray-cast ambient occlusion (own BVH) ----------
@njit(cache=True)
def _bvh(cen,lo,hi):
    n=len(cen); idx=np.arange(n); nl=2*n; L=np.zeros((nl,3));H=np.zeros((nl,3));A=np.zeros(nl,np.int64);B=np.zeros(nl,np.int64);leaf=np.zeros(nl,np.int64)
    st=np.zeros((256,3),np.int64); sp=1; st[0]=(0,0,n); cnt=1
    while sp>0:
        sp-=1; nd,s,e=st[sp]
        l=np.full(3,1e30);h=np.full(3,-1e30);cl=np.full(3,1e30);ch=np.full(3,-1e30)
        for q in range(s,e):
            t=idx[q]
            for k in range(3):
                l[k]=min(l[k],lo[t,k]);h[k]=max(h[k],hi[t,k]);cl[k]=min(cl[k],cen[t,k]);ch[k]=max(ch[k],cen[t,k])
        L[nd]=l;H[nd]=h
        if e-s<=4: A[nd]=s;B[nd]=e;leaf[nd]=1; continue
        k=np.argmax(ch-cl); m=(s+e)//2; sub=idx[s:e]; o=np.argsort(cen[sub,k]); idx[s:e]=sub[o]
        A[nd]=cnt;B[nd]=cnt+1; st[sp]=(cnt,s,m); st[sp+1]=(cnt+1,m,e); sp+=2; cnt+=2
    return idx,L[:cnt],H[:cnt],A[:cnt],B[:cnt],leaf[:cnt]
@njit(cache=True, fastmath=True, parallel=True)
def _ao(P,N,V,F,idx,L,H,A,B,leaf,nr,maxd,seed):
    out=np.empty(len(P))
    for q in prange(len(P)):
        n=N[q]; t=np.array([1.,0,0]) if abs(n[0])<.8 else np.array([0,1.,0])
        t=t-n*(t@n); t/=math.sqrt(t@t); b=np.array([n[1]*t[2]-n[2]*t[1],n[2]*t[0]-n[0]*t[2],n[0]*t[1]-n[1]*t[0]])
        o=P[q]+n*1.5e-3; occ=0.; st=np.empty(128,np.int64); r0=(math.sin(q*12.9898+seed)*43758.5453)%1.0
        for r in range(nr):
            u=(r+.5)/nr; ph=2*math.pi*((r*0.61803398875+r0)%1.0); s=math.sqrt(u); z=math.sqrt(1-u)
            d=t*(s*math.cos(ph))+b*(s*math.sin(ph))+n*z
            inv=np.empty(3)
            for k in range(3): inv[k]=1/d[k] if abs(d[k])>1e-12 else 1e12
            best=maxd; sp=1; st[0]=0
            while sp>0:
                sp-=1; nd=st[sp]; a0=0.;a1=best
                for k in range(3):
                    x=(L[nd,k]-o[k])*inv[k];y=(H[nd,k]-o[k])*inv[k]
                    if x>y: x,y=y,x
                    if x>a0:a0=x
                    if y<a1:a1=y
                if a0>a1: continue
                if leaf[nd]:
                    for w in range(A[nd],B[nd]):
                        f=F[idx[w]];p0=V[f[0]]
                        e1x=V[f[1],0]-p0[0];e1y=V[f[1],1]-p0[1];e1z=V[f[1],2]-p0[2];e2x=V[f[2],0]-p0[0];e2y=V[f[2],1]-p0[1];e2z=V[f[2],2]-p0[2]
                        hx=d[1]*e2z-d[2]*e2y;hy=d[2]*e2x-d[0]*e2z;hz=d[0]*e2y-d[1]*e2x; det=e1x*hx+e1y*hy+e1z*hz
                        if abs(det)<1e-14: continue
                        iv=1/det; sx=o[0]-p0[0];sy=o[1]-p0[1];sz=o[2]-p0[2]; uu=(sx*hx+sy*hy+sz*hz)*iv
                        if uu<0 or uu>1: continue
                        qx=sy*e1z-sz*e1y;qy=sz*e1x-sx*e1z;qz=sx*e1y-sy*e1x; vv=(d[0]*qx+d[1]*qy+d[2]*qz)*iv
                        if vv<0 or uu+vv>1: continue
                        tt=(e2x*qx+e2y*qy+e2z*qz)*iv
                        if tt>1e-5 and tt<best: best=tt
                else: st[sp]=A[nd];st[sp+1]=B[nd];sp+=2
            if best<maxd: occ+=1-(best/maxd)**.7
        out[q]=1-occ/nr
    return out
def ao(P,N,V,F,nr=64,maxd=.6,ground=True):
    """ambient occlusion at points P with normals N against mesh V,F (optionally on a ground plane)"""
    V=np.asarray(V,float);F=np.asarray(F,np.int64)
    if ground:
        lo,hi=V.min(0),V.max(0);n=len(V);g=2.0
        V=np.concatenate([V,[[lo[0]-g,lo[1]-1e-3,lo[2]-g],[hi[0]+g,lo[1]-1e-3,lo[2]-g],[hi[0]+g,lo[1]-1e-3,hi[2]+g],[lo[0]-g,lo[1]-1e-3,hi[2]+g]]]); F=np.concatenate([F,[[n,n+2,n+1],[n,n+3,n+2]]])
    T=V[F]; b=_bvh(T.mean(1),T.min(1),T.max(1))
    return _ao(np.ascontiguousarray(P,float),np.ascontiguousarray(N,float),V,F,*b,nr,maxd,1.0)
