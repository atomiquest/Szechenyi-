import json,struct,numpy as np
def load(p):
    b=open(p,'rb').read(); n=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+n]); B=b[20+n+8:]
    A=j['accessors'];V=j['bufferViews']
    def arr(i):
        a=A[i];v=V[a['bufferView']];o=v.get('byteOffset',0)+a.get('byteOffset',0);t={5126:'f4',5125:'u4',5123:'u2',5121:'u1'}[a['componentType']];c={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        st=v.get('byteStride'); sz=int(t[1])*c
        if st and st!=sz: return np.stack([np.frombuffer(B,'<'+t,c,o+k*st) for k in range(a['count'])])
        return np.frombuffer(B,'<'+t,a['count']*c,o).reshape(-1,c)
    out=[]
    for nd in j['nodes']:
        if 'mesh' not in nd: continue
        for p in j['meshes'][nd['mesh']]['primitives']:
            at={k:arr(v) for k,v in p['attributes'].items()}
            out.append(dict(node=nd.get('name'),mat=j['materials'][p['material']]['name'],I=arr(p['indices']).reshape(-1,3).astype(np.int64),T=nd.get('translation'),**at))
    return out
