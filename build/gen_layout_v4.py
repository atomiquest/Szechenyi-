"""The true plan of the courtyard (aerial picture + OpenStreetMap + panoramas, see build/plan/PLAN.md). Everything is mirrored in x.
Writes build/layout_v4.json and build/layout_v4.js."""
import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import json, math
C=lambda a: math.cos(math.radians(a)); S=lambda a: math.sin(math.radians(a)); R=lambda v: round(v,3)
P=json.load(open(ROOT+'/build/plan/plan.json'))
W,ST=0,1                                   # edge kinds: upright wall, steps under water
def arc(cx,cz,r,a0,a1,n,k): return [(cx+r*C(a0+(a1-a0)*i/n),cz+r*S(a0+(a1-a0)*i/n),k) for i in range(n+1)]

# ---- half pool, x>0 side: outline of the water surface, starting at the statue platform and going round by +z. (x, z, kind of the edge that starts here)
def half():
    lower=[(30.92,3.0,W),(30.6,4.6,W),(30.32,6.2,W),(30.25,9.7,W),(29.9,9.85,W),(29.45,10.2,W),(29.3,10.7,W),(29.42,11.1,W),(31.4,11.1,W),(31.4,11.8,W)]
    lower+=[(29.4,11.8,ST),(29.4,16.05,ST)]+arc(30.6,16.05,1.2,180,90,6,ST)[1:]+[(33.0,17.25,ST)]
    curve=arc(33.0,0,17.25,90,-90,60,ST)[1:]
    upper=[(x,-z,0) for x,z,_ in lower][::-1]
    # kinds of the mirrored edges: the edge that starts at point i of the mirrored list is the mirrored edge that ended there
    kinds=[k for _,_,k in lower][::-1]; upper=[(x,z,kinds[min(i+1,len(kinds)-1)]) for i,(x,z,_) in enumerate(upper)]
    # platform: round the corner, along the curved front, round the statue's drum
    plat=[(31.2+3.0*C(a),3.0*S(a),W) for a in (-90,-78,-66,-54,-42,-30,-20)]
    drum=[(34.1+0.712*C(a),0.712*S(a),W) for a in range(-85,86,17)]      # the wall of the pool under the drum, as build/arch/after.py leaves it
    plat2=[(31.2+3.0*C(a),3.0*S(a),W) for a in (20,30,42,54,66,78,90)]
    return lower+curve+upper[1:]+plat+drum+plat2
# ---- swimming pool, clockwise seen from above with +z down
def swim():
    q=[(0,9.15,ST),(1.8,9.25,ST),(3.6,9.5,ST),(5.4,9.9,ST),(7.1,10.3,ST),(8.6,9.85,ST),(10.1,9.45,ST),(11.65,9.25,ST),(11.65,8.75,W),(22.9,8.75,W)]
    q+=[(24.55+1.65*C(a),8.25+1.65*S(a),W) for a in (180,205,230,255,275)]
    q+=[(24.78,5.9,ST),(24.98,4.9,ST),(25.2,3.4,ST),(25.4,1.7,ST),(25.47,0,ST),(25.4,-1.7,ST),(25.2,-3.4,ST),(24.98,-4.9,ST),(24.78,-5.9,W)]
    q+=[(24.45+1.65*C(a),-8.9+1.65*S(a),W) for a in (85,110,135,160,180)]
    q+=[(12.2,-8.85,W)]
    try: front=[p for p in json.load(open(ROOT+'/build/plan/cascade_front.json')) if 0<=p[0]<12.1]; front.sort(key=lambda p:-p[0])
    except Exception: front=[(11.3,-8.95),(10.4,-9.4),(9.7,-10.0),(9.1,-10.35),(8.4,-10.15),(7.6,-10.0),(6.8,-10.15),(6.0,-10.6),(5.2,-10.85),(4.2,-10.85),(3.2,-10.7),(2.2,-10.3),(1.1,-10.05),(0,-9.95)]
    q+=[(x,z,W) for x,z in front]
    m=[(-x,z) for x,z,_ in q]; k=[a for _,_,a in q]
    left=[(m[i][0],m[i][1],k[i-1]) for i in range(len(q)-1,0,-1)]       # mirrored edges keep their kind
    if abs(left[0][0])<1e-6: left=left[1:]
    return q+left
def flip(p):                                  # mirror a ring at x=0 and keep the kinds with their edges
    n=len(p); return [(-p[i][0],p[i][1],p[i-1][2]) for i in range(n-1,-1,-1)]
ring=lambda p:[[R(x),R(z),k] for x,z,k in p]
TH=half(); SW=swim()
# The leisure pool is the mirror image of the thermal one, but without the stone piers beside the corner stairs: open water there (aerial picture and scan).
# build/arch/after.py takes the piers away in the model; arch.py itself would still build them.
LE=flip([p for p in TH if not (p[0]==31.4 and abs(p[1]) in (11.1,11.8))])
L={'version':4,'water_y':-0.15,'files':{'arch':'assets/arch_v4.glb.json','fine':'assets/arch_v4_fine.glb.json','props':'assets/props_v4.glb.json','propsMore':'assets/props_v4_more.glb.json','colliders':'assets/colliders_v4.json','rt':'assets/rt_v4.json','volume':'tex/light_volume_v4.json'}}
L['pools']={
 'swim':{'type':'poly','pts':ring(SW),'box':[-26,-11.5,26,10.6],'depth':1.6,'step_w':0.38,'step_n':8,'temp':27,'tint':[0.10,0.46,0.62]},
 'thermal':{'type':'poly','pts':ring(TH),'box':[28.5,-17.6,50.6,17.6],'cx':33,'cz':0,'r':17.25,'side':1,'depth':1.4,'step_w':0.38,'step_n':6,'temp':37,'tint':[0.16,0.60,0.56]},
 'leisure':{'type':'poly','pts':ring(LE),'box':[-50.6,-17.6,-28.5,17.6],'cx':-33,'cz':0,'r':17.25,'side':-1,'depth':1.2,'step_w':0.38,'step_n':6,'temp':33,'tint':[0.14,0.55,0.60]}}
# Whirl corridor of the leisure pool: two round walls, open towards -x, that stand 0.2 m out of the water with copings of white tiles (prop whirl_walls, made from these numbers).
# plan.json has the first reading from photographs; these are measured in the scan (critic2).
L['whirl']={'cx':-41.65,'cz':-0.10,'top':0.05,'inner_ring':{'r_in':1.95,'r_out':2.25,'gap_deg':[145,215]},'outer_wall':{'r_in':4.5,'r_out':4.8,'gap_deg':[140,215]},'note':'angles from +x towards +z; top: height of the copings over the deck'}
L['rim']={'coping':0.68,'gutter':0.85,'kerb':0.2,'note':'curved side and corners of the half pools, outside the water edge; straight parts and swim pool: coping 0.55'}
# Pedestals of both pool statues: joint fit of photographs, agreed with leda (23 pictures). The model gets them from build/arch/after.py, the last step after arch.py;
# arch.py itself still builds the old ones and wants drum r 0.72, lip_r 0.88, pedestal_h 1.5 here when it is run again.
L['platform']={'cx':31.2,'cz':0,'r':3.0,'drum':[34.1,0,0.654],'lip_r':0.725,'lip':[0.59,0.334,0.92],'note':'mirrored at -x. lip: offset of the spout from the axis, radius and height of its slot'}
# where a visitor can walk: the deck at y=0 (terraces and stairs come with the colliders of the model)
half_walk=[(12.7,-27.9),(31.3,-27.9),(31.9,-25.0),(35.8,-24.5),(42.9,-24.5),(43.2,-22.0),(57.7,-22.0),(57.7,-25.8),(67.4,-25.8),(69.1,-23.4),(69.9,-21.2),(69.9,-4.8),(67.3,-4.7),(67.3,4.7),(69.3,5.2),(68.9,8.4),(67.2,12.2),(64.6,15.4),(61.8,17.6),(59.4,19.0),(55.6,21.3),(50.0,23.2),(40.0,25.9),(30.0,27.3),(25.7,27.7),(25.5,16.4),(24.6,15.0)]
AX=0.5                                       # the buildings mirror about this x, pools and lamps about 0
L['walk']=[[R(x),R(z)] for x,z in half_walk]+[[R(max(2*AX-x,-69.0)),R(z)] for x,z in half_walk[::-1]]
L['court']={'axis':AX,'x_end':70.0,'x_portal':69.4,'z_czigler':-26.3,'z_czigler_mid':-29.2,'z_francsek':28.9,'apse':[0.2,-25.6,12.4]}
# twin lamps: in the middle of the pedestals of the model; the last four, at the short ends of the swimming pool, stand on props (scan, his , two summer pictures)
SEAT={(12.0,9.0):(12.0,9.05),(21.4,-9.0):(21.4,-9.12),(12.0,-9.0):(11.94,-9.13)}
def seat(x,z): a,b=SEAT.get((abs(x),z),(abs(x),z)); return R(math.copysign(a,x)),b
L['lamp_bases']=[[sx*24.9,sz*5.35,1.5708] for sx in (1,-1) for sz in (1,-1)]
L['lamps']=[[*seat(x,z),r] for x,z,r,t,_ in P['lamps'] if t.startswith('double')]+[q[:] for q in L['lamp_bases']]; L['lamp_globe_y']=4.60; L['lamp_globe_dx']=0.50      # as the lamp model has them (props_v3)
L['showers']=[[x,z,r] for x,z,r,t,_ in P['lamps'] if not t.startswith('double')]      # posts on the deck: showers, no light
L['urns']=P['urns']; L['rails']=[r[:4] for r in P['rails']]; L['trees']=P['trees']; L['conifers']=P['conifers']+[c for c in ({'x':67.0,'z':1.4,'r':0.55,'h':3},{'x':66.0,'z':-10.7,'r':0.55,'h':3}) if not any(abs(c['x']-q['x'])+abs(c['z']-q['z'])<1 for q in P['conifers'])]
L['statues']=[
 {'node':'statue_thermal','x':34.1,'z':0,'rotY':1.5708,'pedestal_h':1.22},
 {'node':'statue_leisure','x':-34.1,'z':0,'rotY':-1.5708,'pedestal_h':1.22},
 {'node':'venus_group','x':0,'z':-10.75,'rotY':0,'pedestal_h':1.3},
 {'node':'triton_group_l','x':-7.45,'z':-10.95,'rotY':0,'pedestal_h':1.25},
 {'node':'triton_group_r','x':7.45,'z':-10.95,'rotY':0,'pedestal_h':1.25}]
L['pavilions']=[[24.4,-8.8,0],[-24.4,-8.8,0]]
L['fountains']=[[60.3,-0.2,2.3]]; L['planters']=[[-60.1,-0.1,2.1]]      # the left one is a round stone ring with earth and shrubs
# Railings on the copings (y=0.10): [x0,z0,x1,z1,y] straight runs, which the page fills with whole units of about fence_unit metres and a post at every end;
# [x0,z0,x1,z1,y,0] curves: only a barrier (and a line for the plans), their models are in fence_curves [name,x,y,z,rotY] (build/props/v3/rails.py has the same numbers).
# Both long sides of the swimming pool and the straight sides of the half pools, up to the lamps at (+-28.75,+-11.5): scan (the same ridge on both sides) and two summer pictures.
def ring_(cx,cz,r,a0,a1,n): return [(cx+r*C(a0+(a1-a0)*i/n),cz+r*S(a0+(a1-a0)*i/n)) for i in range(n+1)]
f=[]; Y=0.10
def run(p,q): f.append([R(p[0]),R(p[1]),R(q[0]),R(q[1]),Y])
def bend(P_): f.extend([R(a),R(b),R(c),R(d),Y,0] for (a,b),(c,d) in zip(P_,P_[1:]))
for sx in (1,-1):
    m=lambda *q: [(sx*x,z) for x,z in q]
    for a,b in (((12.33,-9.15),(21.02,-9.15)),((21.78,-9.15),(23.13,-9.15)),((24.83,-7.45),(24.97,-5.75)),((12.33,9.05),(21.02,9.05)),((21.78,9.05),(23.13,9.05)),((24.83,6.87),(24.97,5.75))): run(*m(a,b))
    bend(m((23.13,-9.15),*ring_(24.51,-8.83,1.38,180,90,5),(24.83,-7.45))); bend(m((23.13,9.05),*ring_(24.51,8.25,1.38,180,270,5),(24.83,6.87)))
    for sz in (1,-1):
        h=lambda *q: [(sx*x,sz*z) for x,z in q]
        run(*h((30.80,2.88),(30.14,6.20))); run(*h((30.14,6.20),(30.08,9.55))); bend(h(*ring_(31.2,0,2.88,21.2,90,5),(30.80,2.88))); bend(h((30.08,9.55),(29.80,9.74),(29.35,10.08),(29.15,10.60),(29.09,11.06)))
L['fence']=f; L['fence_unit']=1.55; L['fence_curves']=[['fence_half',31.2,Y,0,0],['fence_half',-31.2,Y,0,3.14159],['fence_swim_r',0,Y,0,0],['fence_swim_l',0,Y,0,0]]
# cut: degrees above the horizon where a floodlight starts to fade and where it ends. roof_l lights the stone ring over the eave of the apse (1.9 to 3.1 degrees) as in reference pictures; the sky stays free of it.
L['spots']=[
 {'id':'wing_r','pos':[60.3,10.05,-26.6],'tgt':[35.5,0.6,1.5],'half':40,'color':[1.0,0.71,0.30],'power':6000,'fog':0.75,'near':1.0,'far':66},
 {'id':'roof_r','pos':[13.85,10.98,21.7],'tgt':[34.5,1.4,-2.0],'half':27,'color':[1.0,0.68,0.30],'power':26000,'cut':[-2.0,1.0],'fog':0.115,'near':2.0,'far':74},
 {'id':'roof_l','pos':[-12.85,10.98,21.7],'tgt':[2.5,3.4,-13.0],'half':37,'color':[1.0,0.63,0.37],'power':46000,'cut':[1.0,5.0],'fog':0.08,'near':2.0,'far':74},
 {'id':'fence','pos':[27.35,0.5,-4.4],'tgt':[40.0,3.0,-10.6],'half':38,'color':[1.0,0.72,0.36],'power':800,'fog':1.7,'near':0.3,'far':45},
 {'id':'leda','pos':[27.4,2.5,-0.7],'tgt':[46.0,3.9,1.26],'half':27,'color':[1.0,0.73,0.38],'power':900,'near':0.5,'far':48},
 {'id':'wing_l','pos':[-59.4,10.05,-26.6],'tgt':[-35.5,0.6,1.5],'half':40,'color':[1.0,0.71,0.30],'power':6000,'fog':0.75,'near':1.0,'far':66}]
json.dump(L,open(ROOT+'/build/layout_v4.json','w'),indent=1)
[open(p,'w').write('// Generated by gen_layout_v4.py: courtyard plan in metres, Y up.\nexport default '+json.dumps(L)+';\n') for p in (ROOT+'/build/layout_v4.js',ROOT+'/site/js/layout_v4.js')]; open('/dev/null','w').write('// Generated by gen_layout_v4.py: courtyard plan in metres, Y up.\nexport default '+json.dumps(L)+';\n')
if __name__=='__main__':
    def area(p): return abs(sum(p[i][0]*p[i-1][1]-p[i-1][0]*p[i][1] for i in range(len(p))))/2
    print({k:(len(v['pts']),round(area(v['pts']))) for k,v in L['pools'].items()},len(L['lamps']),len(L['showers']),len(L['urns']),len(f))
