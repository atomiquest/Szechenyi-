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
    drum=[(34.1+0.95*C(a),0.95*S(a),W) for a in range(-85,86,17)]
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
L={'version':4,'water_y':-0.15,'files':{'arch':'assets/arch_v4.glb.json','fine':'assets/arch_v4_fine.glb.json','props':'assets/props_v4.glb.json','propsMore':'assets/props_v4_more.glb.json','colliders':'assets/colliders_v4.json','rt':'assets/rt_v4.json','volume':'tex/light_volume_v4.json'}}
L['pools']={
 'swim':{'type':'poly','pts':ring(SW),'box':[-26,-11.5,26,10.6],'depth':1.6,'step_w':0.38,'step_n':8,'temp':27,'tint':[0.10,0.46,0.62]},
 'thermal':{'type':'poly','pts':ring(TH),'box':[28.5,-17.6,50.6,17.6],'cx':33,'cz':0,'r':17.25,'side':1,'depth':1.4,'step_w':0.38,'step_n':6,'temp':37,'tint':[0.16,0.60,0.56]},
 'leisure':{'type':'poly','pts':ring(flip(TH)),'box':[-50.6,-17.6,-28.5,17.6],'cx':-33,'cz':0,'r':17.25,'side':-1,'depth':1.2,'step_w':0.38,'step_n':6,'temp':33,'tint':[0.14,0.55,0.60]}}
L['whirl']=P['whirl']                         # low walls standing in the leisure pool
L['rim']={'coping':0.68,'gutter':0.85,'kerb':0.2,'note':'curved side and corners of the half pools, outside the water edge; straight parts and swim pool: coping 0.55'}
L['platform']={'cx':31.2,'cz':0,'r':3.0,'drum':[34.1,0,0.72],'lip_r':0.88,'note':'mirrored at -x'}
# where a visitor can walk: the deck at y=0 (terraces and stairs come with the colliders of the model)
half_walk=[(12.7,-27.9),(31.3,-27.9),(31.9,-25.0),(35.8,-24.5),(42.9,-24.5),(43.2,-22.0),(57.7,-22.0),(57.7,-25.8),(67.4,-25.8),(69.1,-23.4),(69.9,-21.2),(69.9,-4.8),(67.3,-4.7),(67.3,4.7),(69.3,5.2),(68.9,8.4),(67.2,12.2),(64.6,15.4),(61.8,17.6),(59.4,19.0),(55.6,21.3),(50.0,23.2),(40.0,25.9),(30.0,27.3),(25.7,27.7),(25.5,16.4),(24.6,15.0)]
AX=0.5                                       # the buildings mirror about this x, pools and lamps about 0
L['walk']=[[R(x),R(z)] for x,z in half_walk]+[[R(max(2*AX-x,-69.0)),R(z)] for x,z in half_walk[::-1]]
L['court']={'axis':AX,'x_end':70.0,'x_portal':69.4,'z_czigler':-26.3,'z_czigler_mid':-29.2,'z_francsek':28.9,'apse':[0.2,-25.6,12.4]}
L['lamps']=[[x,z,r] for x,z,r,t,_ in P['lamps'] if t.startswith('double')]; L['lamp_globe_y']=4.60; L['lamp_globe_dx']=0.50      # as the lamp model has them (props_v3)
L['showers']=[[x,z,r] for x,z,r,t,_ in P['lamps'] if not t.startswith('double')]      # posts on the deck: showers, no light
L['urns']=P['urns']; L['rails']=[r[:4] for r in P['rails']]; L['trees']=P['trees']; L['conifers']=P['conifers']+[c for c in ({'x':67.0,'z':1.4,'r':0.55,'h':3},{'x':66.0,'z':-10.7,'r':0.55,'h':3}) if not any(abs(c['x']-q['x'])+abs(c['z']-q['z'])<1 for q in P['conifers'])]
L['statues']=[
 {'node':'statue_thermal','x':34.1,'z':0,'rotY':1.5708,'pedestal_h':1.5},
 {'node':'statue_leisure','x':-34.1,'z':0,'rotY':-1.5708,'pedestal_h':1.5},
 {'node':'venus_group','x':0,'z':-10.75,'rotY':0,'pedestal_h':1.3},
 {'node':'triton_group_l','x':-7.45,'z':-10.95,'rotY':0,'pedestal_h':1.25},
 {'node':'triton_group_r','x':7.45,'z':-10.95,'rotY':0,'pedestal_h':1.25}]
L['pavilions']=[[24.4,-8.8,0],[-24.4,-8.8,0]]
L['fountains']=[[60.3,-0.2,2.3]]; L['planters']=[[-60.1,-0.1,2.1]]      # the left one is a round stone ring with earth and shrubs
# railings on the copings (y=0.10): x0,z0,x1,z1,y ; long runs are cut into pieces of whole 1.1 m units by the page
f=[]
for line in P['railings']:
    for (a,b),(c,d) in zip(line,line[1:]): f.append([R(a),R(b),R(c),R(d),0.10])
L['fence']=f
L['spots']=[
 {'id':'wing_r','pos':[60.3,10.05,-26.6],'tgt':[35.5,0.6,1.5],'half':40,'color':[1.0,0.71,0.30],'power':6000,'fog':0.75,'near':1.0,'far':66},
 {'id':'roof_r','pos':[13.85,10.98,21.7],'tgt':[34.5,1.4,-2.0],'half':27,'color':[1.0,0.68,0.30],'power':26000,'cut':[-2.0,1.0],'fog':0.115,'near':2.0,'far':74},
 {'id':'roof_l','pos':[-12.85,10.98,21.7],'tgt':[2.5,3.4,-13.0],'half':37,'color':[1.0,0.63,0.37],'power':46000,'cut':[-3.0,-1.2],'fog':0.08,'near':2.0,'far':74},
 {'id':'fence','pos':[27.35,0.5,-4.4],'tgt':[40.0,3.0,-10.6],'half':38,'color':[1.0,0.72,0.36],'power':800,'fog':1.7,'near':0.3,'far':45},
 {'id':'leda','pos':[27.4,2.5,-0.7],'tgt':[46.0,3.9,1.26],'half':27,'color':[1.0,0.73,0.38],'power':900,'near':0.5,'far':48},
 {'id':'wing_l','pos':[-59.4,10.05,-26.6],'tgt':[-35.5,0.6,1.5],'half':40,'color':[1.0,0.71,0.30],'power':6000,'fog':0.75,'near':1.0,'far':66}]
json.dump(L,open(ROOT+'/build/layout_v4.json','w'),indent=1)
[open(p,'w').write('// Generated by gen_layout_v4.py: courtyard plan in metres, Y up.\nexport default '+json.dumps(L)+';\n') for p in (ROOT+'/build/layout_v4.js',ROOT+'/site/js/layout_v4.js')]; open('/dev/null','w').write('// Generated by gen_layout_v4.py: courtyard plan in metres, Y up.\nexport default '+json.dumps(L)+';\n')
if __name__=='__main__':
    def area(p): return abs(sum(p[i][0]*p[i-1][1]-p[i-1][0]*p[i][1] for i in range(len(p))))/2
    print({k:(len(v['pts']),round(area(v['pts']))) for k,v in L['pools'].items()},len(L['lamps']),len(L['showers']),len(L['urns']),len(f))
