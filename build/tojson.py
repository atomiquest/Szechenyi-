import os; ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import base64,json
R=ROOT+'/site/'
for a,b,f in[('assets/arch.glb','assets/arch.glb.json','glb'),('assets/props.glb','assets/props.glb.json','glb'),('tex/noise3d.bin','tex/noise3d.json','rgba8 64x64x64'),('tex/noise3d_hi.bin','tex/noise3d_hi.json','r8 32x32x32')]:
    open(R+b,'w').write(json.dumps({'format':f,'encoding':'base64','data':base64.b64encode(open(R+a,'rb').read()).decode()}))
