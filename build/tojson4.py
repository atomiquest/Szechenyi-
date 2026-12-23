import sys,json,base64,os,gzip
a=sys.argv[1:]
for s,t in zip(a[::2],a[1::2]):
    b=open(s,'rb').read(); j=json.dumps({'format':'glb','encoding':'base64','data':base64.b64encode(b).decode()}); open(t+'.tmp','w').write(j); os.replace(t+'.tmp',t); print(t,round(len(b)/1e6,2),'MB, over the line',round(len(gzip.compress(j.encode(),6))/1e6,2))
