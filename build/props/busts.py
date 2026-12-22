from vol import *
from pieces import grid
def basis(up,fwd):
    u=np.asarray(up,float);u/=np.linalg.norm(u);f=np.asarray(fwd,float);f=f-u*(f@u);f/=np.linalg.norm(f);return np.stack([np.cross(u,f),u,f])   # rows: source -> canonical
# canonical frame: origin at the pit of the neck / C7 centre, +y up, facing +z
N_O=np.array([-.047,1.125,-.050]); N_R=basis([0,1,.10],[0,-.1,1])
N_HO=np.array([-.062,1.165,-.012]); N_HR=basis([0.02,1,.02],[.80,0,.60])
H_O=np.array([-.165,1.445,.135]); H_R=basis([-.45,.42,.10],[-1,-1.0,0])
H_HO=np.array([-.205,1.475,.150]); H_HR=basis([-.10,1,-.05],[-.42,-.05,1])
def inv(P,O,R): return P@R+O            # canonical -> source
if __name__=='__main__':
    import view; view.scene(); rows=[]; m=view.mat()
    for n,O,R,hd in (('Nymph',N_O,N_R,0),('Nymph',N_HO,N_HR,1),('Hermes',H_O,H_R,0),('Hermes',H_HO,H_HR,1)):
        g=grid(n); f=lambda P:np.maximum(sample(g,inv(P,O,R)),(-.05-P[:,1]) if hd else np.maximum(-.55-P[:,1],np.abs(P[:,0])-.42)); lo,hi=([-.2,-.1,-.2],[.2,.32,.2]) if hd else ([-.45,-.6,-.35],[.45,.35,.5])
        V,F,_=polygonise(f,lo,hi,.005); me=view.np2me('a',V+[0,.1 if hd else .6,0],F); me.materials.append(m); rows.append([me])
    view.sheet(rows,'chk/bust0.png',yaws=(0,45,90,180,270),px=420,samples=8,grid=.1,cell=(1.0,.95))
