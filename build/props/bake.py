"""UV unwrap + normal/AO baking for sculpted meshes (no Cycles bake: field gradient + scan detail by nearest surface point)."""
import numpy as np, bpy, math, scans, view
from numba import njit
from vol import *
def unwrap(V,F,margin=.0035,angle=62):
    me=view.np2me('u',V,F); o=bpy.data.objects.new('u',me); bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.objects.active=o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(angle),island_margin=margin,area_weight=.0,correct_aspect=False,scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
    u=np.empty(len(me.loops)*2,np.float32); me.uv_layers.active.data.foreach_get('uv',u); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',vi); ls=np.empty(len(me.polygons),np.int32); me.polygons.foreach_get('loop_start',ls)
    F2=np.stack([vi[ls+i] for i in range(3)],1); U=u.reshape(-1,2); U2=np.stack([U[ls+i] for i in range(3)],1); bpy.data.objects.remove(o,do_unlink=True); return F2.astype(np.int64),U2
@njit(cache=True)
def _rast(U,n,ID,B):
    for t in range(len(U)):
        a=U[t,0]*n-.5;b=U[t,1]*n-.5;c=U[t,2]*n-.5; den=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
        if abs(den)<1e-12: continue
        x0=max(0,int(min(a[0],b[0],c[0])-1));x1=min(n-1,int(max(a[0],b[0],c[0])+2));y0=max(0,int(min(a[1],b[1],c[1])-1));y1=min(n-1,int(max(a[1],b[1],c[1])+2))
        for y in range(y0,y1+1):
            for x in range(x0,x1+1):
                v=((x-a[0])*(c[1]-a[1])-(c[0]-a[0])*(y-a[1]))/den; w=((b[0]-a[0])*(y-a[1])-(x-a[0])*(b[1]-a[1]))/den; u=1-v-w; m=min(u,v,w); e=-1.2/max(1.,math.sqrt(abs(den)))
                if m>=e and (ID[y,x]<0 or m>=0):
                    ID[y,x]=t; B[y,x,0]=max(u,0);B[y,x,1]=max(v,0);B[y,x,2]=max(w,0); s=B[y,x,0]+B[y,x,1]+B[y,x,2]; B[y,x]/=s
def raster(U,n): ID=np.full((n,n),-1,np.int64);B=np.zeros((n,n,3)); _rast(U.astype(np.float64),n,ID,B); return ID,B
def scan_cloud(part,HT,px=2048,region=None):
    """posed scan surface points with normal-map detail: (P,N) in the sculpture's space"""
    from PIL import Image; Image.MAX_IMAGE_PIXELS=None
    from pieces import SRC,HN,HH
    n=SRC[part.name][0]; V,F,U=scans.load(n,HN if n=='Nymph' else HH); reg=region or SRC[part.name][1]; keep=(reg(V)[F]<.004).all(1); F=F[keep];U=U[keep]; N=vnormals(*scans.load(n,HN if n=='Nymph' else HH)[:2])
    ID,B=raster(np.mod(U,1.0) if False else U,px); ys,xs=np.nonzero(ID>=0); t=ID[ys,xs]; b=B[ys,xs]; P=np.einsum('ij,ijk->ik',b,V[F[t]]); Nn=np.einsum('ij,ijk->ik',b,N[F[t]]); Nn/=np.linalg.norm(Nn,axis=1)[:,None]
    im=np.asarray(Image.open(scans.B+scans.FILES[n]+'_normals.png').convert('RGB').resize((px,px),Image.BOX),np.float32)[::-1]/127.5-1; m=im[ys,xs]
    T,Bt=tangents(V,F,U,t,Nn); w=T*m[:,:1]+Bt*m[:,1:2]+Nn*m[:,2:3]; w/=np.linalg.norm(w,axis=1)[:,None]
    e=1e-3; t1=np.cross(w,[.31,.77,.55]); t1/=np.linalg.norm(t1,axis=1)[:,None]; t2=np.cross(w,t1); Q=part.T(P); d1=part.T(P+e*t1)-Q; d2=part.T(P+e*t2)-Q; d3=part.T(P+e*w)-Q; q=np.cross(d1,d2); q*=np.sign(np.einsum('ij,ij->i',q,d3))[:,None]; q/=np.maximum(np.linalg.norm(q,axis=1),1e-12)[:,None]
    return Q,q
def tangents(V,F,U,t,N):
    """three.js derivative tangent frame (per triangle, projected on N, common scale)"""
    p=V[F[t]]; u=U[t]; e1=p[:,1]-p[:,0];e2=p[:,2]-p[:,0]; d1=u[:,1]-u[:,0];d2=u[:,2]-u[:,0]; g=np.cross(e1,e2); s=np.sign(np.einsum('ij,ij->i',g,N))[:,None]
    a=np.cross(e2,N)*s; b=np.cross(N,e1)*s; T=a*d1[:,:1]+b*d2[:,:1]; B=a*d1[:,1:2]+b*d2[:,1:2]      # gradients of u and v
    k=1/np.sqrt(np.maximum(np.maximum((T*T).sum(1),(B*B).sum(1)),1e-20)); return T*k[:,None],B*k[:,None]
def bake(V,F,U,grid,clouds,px,scale,aomesh,nr=48,maxd=.45):
    """V,F: low mesh in sculpture space. Returns normal (px,px,3) and ao (px,px) images, row 0 = v=0"""
    from scipy.spatial import cKDTree; from scipy.ndimage import distance_transform_edt,gaussian_filter
    ID,B=raster(U,px); ys,xs=np.nonzero(ID>=0); t=ID[ys,xs]; b=B[ys,xs]; N=vnormals(V,F); P=np.einsum('ij,ijk->ik',b,V[F[t]]); Nn=np.einsum('ij,ijk->ik',b,N[F[t]]); Nn/=np.linalg.norm(Nn,axis=1)[:,None]
    h=grid.h; Q=P.copy()
    def grad(Q): return np.stack([sample(grid,Q+h*np.eye(3)[i]*.9)-sample(grid,Q-h*np.eye(3)[i]*.9) for i in range(3)],1).astype(float)
    for _ in range(2):
        G=grad(Q); G/=np.maximum(np.linalg.norm(G,axis=1),1e-9)[:,None]; Q=Q-G*np.clip(sample(grid,Q),-.012,.012)[:,None]
    H=grad(Q); H/=np.maximum(np.linalg.norm(H,axis=1),1e-9)[:,None]; bad=np.einsum('ij,ij->i',H,Nn)<.05; H[bad]=Nn[bad]
    for CP,CN in clouds:
        d,i=cKDTree(CP).query(Q,k=3,distance_upper_bound=.006,workers=2); ok=np.isfinite(d[:,0]); 
        if not ok.any(): continue
        ii=np.minimum(i[ok],len(CP)-1); w=np.where(np.isfinite(d[ok]),1/(d[ok]+4e-4),0); q=(CN[ii]*w[...,None]).sum(1); q/=np.maximum(np.linalg.norm(q,axis=1),1e-9)[:,None]
        f=np.clip(1-(d[ok,0]-.0018)/.0030,0,1)*np.clip((np.einsum('ij,ij->i',q,H[ok])-.45)/.25,0,1); H[ok]=H[ok]*(1-f[:,None])+q*f[:,None]
    H/=np.linalg.norm(H,axis=1)[:,None]; T,Bt=tangents(V,F,U,t,Nn); M=np.stack([T,Bt,Nn],2); m=np.linalg.solve(M+1e-9*np.eye(3),H[...,None])[...,0]; m[:,2]=np.maximum(m[:,2],.08); m/=np.linalg.norm(m,axis=1)[:,None]
    im=np.zeros((px,px,3));im[...,2]=1; im[ys,xs]=m; miss=ID<0; _,(iy,ix)=distance_transform_edt(miss,return_indices=True); im=im[iy,ix]
    # AO at half resolution
    k=2; sel=(ys%k==0)&(xs%k==0); a=ao(P[sel],H[sel]*.35+Nn[sel]*.65,*aomesh,nr,maxd,False); A=np.full((px//k,px//k),np.nan); A[ys[sel]//k,xs[sel]//k]=a; mi=np.isnan(A); _,(iy,ix)=distance_transform_edt(mi,return_indices=True); A=A[iy,ix]; A=gaussian_filter(A,.8)
    return im,A
def save(im,A,name,OUT,q=90):
    from PIL import Image
    Image.fromarray(np.clip((im[::-1]+1)*127.5+.5,0,255).astype(np.uint8)).save(OUT+'%s_normal.jpg'%name,quality=q,subsampling=0,optimize=True)
    Image.fromarray(np.clip(A[::-1]*255,0,255).astype(np.uint8)).save(OUT+'%s_ao.jpg'%name,quality=86,optimize=True)
