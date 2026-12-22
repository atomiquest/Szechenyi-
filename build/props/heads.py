"""High-resolution heads: scan mesh + its normal map integrated into real relief. Head frame: x = the face's left, y up, z forward, origin at eye level."""
import numpy as np, os, scans, bake
from vol import *
from pieces import HN,HH
# frames found by mirror-symmetry fitting (heads0.py): source = head@B + C
FR=dict(N=(np.array([-.0519,1.3037,.0548]),np.array([[.2817,-.0882,-.9554],[.1166,.9915,-.0571],[.9524,-.0953,.2896]])),
        H=(np.array([-.2763,1.5381,.1594]),np.array([[.9206,.3859,.0598],[-.3905,.9071,.1572],[.0064,-.1681,.9858]])))
def src(k): return ('Nymph',HN) if k=='N' else ('Hermes',HH)
def cloud(k,px=4096):
    from PIL import Image; Image.MAX_IMAGE_PIXELS=None
    n,H=src(k); px=4096 if k=='N' else 2048; V,F,U=scans.load(n,H); N=vnormals(V,F); C,B=FR[k]; L=(V-C)@B.T; keep=(np.linalg.norm(L,axis=1)<.23)[F].all(1); F=F[keep];U=U[keep]
    ID,W=bake.raster(U,px); ys,xs=np.nonzero(ID>=0); t=ID[ys,xs]; b=W[ys,xs]; P=np.einsum('ij,ijk->ik',b,V[F[t]]); Nn=np.einsum('ij,ijk->ik',b,N[F[t]]); Nn/=np.linalg.norm(Nn,axis=1)[:,None]
    G=np.full((px,px,3),9.,np.float32); G[ys,xs]=P; bad=np.zeros((px,px),bool)          # drop texels next to a UV seam (their normals are bled or foreign)
    r=5 if px>3000 else 4
    for ax in (0,1):
        for q in (-r,-2,2,r): bad|=np.linalg.norm(np.roll(G,q,ax)-G,axis=2)>.0105
    good=~bad[ys,xs]; ys,xs,t,b,P,Nn=ys[good],xs[good],t[good],b[good],P[good],Nn[good]
    im=np.asarray(Image.open(scans.B+scans.FILES[n]+'_normals.png').convert('RGB'),np.float32)[::-1]/127.5-1; m=im[ys,xs]; T,Bt=bake.tangents(V,F,U,t,Nn); w=T*m[:,:1]+Bt*m[:,1:2]+Nn*m[:,2:3]; w/=np.linalg.norm(w,axis=1)[:,None]
    return (P-C)@B.T,w@B.T
def build(k,h=.0021):
    p=scans.C+'/head_%s_v4.npz'%k
    if os.path.exists(p): d=np.load(p); return d['V'],d['F']
    from scipy.spatial import cKDTree
    n,H=src(k); V,F,_=scans.load(n,H); C,B=FR[k]; y0=C[1]-.30; kp=(V[F][:,:,1]>y0).all(1); L=(V-C)@B.T
    # signed field is computed in source axes (parity rays along z stay valid above the cut), then sampled in the head frame
    kp&=(np.abs(V[F]-C).max((1,2))<.34) if k=='N' else True; ix,inv=np.unique(F[kp],return_inverse=True); g=mesh_grid(V[ix],inv.reshape(-1,3),h,.03)
    f=lambda P:np.maximum(sample(g,P@B+C,.03),np.linalg.norm(P-[0,-.02,-.02],axis=1)-.185)
    HV,HF,_=polygonise(f,[-.2]*3,[.2]*3,h); HV,HF=biggest(HV,HF); HV=smooth(HV,HF,30,.6,-.62); V0=HV.copy()
    CP,CN=cloud(k); tr=cKDTree(CP); c=HV[HF].mean(1); fn=np.cross(HV[HF[:,1]]-HV[HF[:,0]],HV[HF[:,2]]-HV[HF[:,0]]); fn/=np.maximum(np.linalg.norm(fn,axis=1),1e-12)[:,None]
    d,i=tr.query(c,k=12,distance_upper_bound=.012,workers=2); ok=np.isfinite(d); ii=np.minimum(i,len(CP)-1); w=np.where(ok,1/(d+.0008)**2,0)*np.clip(np.einsum('ijk,ik->ij',CN[ii],fn)-.1,0,1); tn=(CN[ii]*w[...,None]).sum(1); s=w.sum(1); tn=np.where(s[:,None]>0,tn/np.maximum(np.linalg.norm(tn,axis=1),1e-9)[:,None],fn)
    base=fn.copy(); hair=(c[:,1]>.03)|(c[:,2]<.045); amp=np.where(hair,1.7 if k=='N' else 1.35,1.12)[:,None]; tn=base+(tn-base)*amp; tn/=np.linalg.norm(tn,axis=1)[:,None]
    cnt=np.zeros(len(HV)); [np.add.at(cnt,HF[:,j],1) for j in range(3)]
    for it in range(60):                      # vertex update that makes the facets follow the mapped normals
        c=HV[HF].mean(1); D=np.zeros_like(HV)
        for j in range(3): v=HF[:,j]; np.add.at(D,v,tn*np.einsum('ij,ij->i',tn,c-HV[v])[:,None])
        HV=HV+D/cnt[:,None]; HV=HV+(V0-HV)*.006
    np.savez(p,V=HV,F=HF); return HV,HF
if __name__=='__main__':
    import view,time; view.scene(); m=view.mat(rough=.45); rows=[]
    for k in 'NH': t=time.time(); V,F=build(k); print(k,len(F),V.min(0),V.max(0),time.time()-t); me=view.np2me(k,V,F); me.materials.append(m); rows.append([me])
    view.sheet(rows,'chk/h1.png',yaws=(0,40,-40,90,180),px=700,samples=16,sun=(50,-45),cell=(.27,.30),center=-.01,grid=.01 if 0 else 0,energy=3)
