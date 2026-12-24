"""Street name at a place of an area: name.py <area json> <lat0> <lon0> x y [x y ...]; or list a street: name.py <json> lat lon = <part of name>"""
import json,math,sys
f,la,lo=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]); kx=111320*math.cos(math.radians(la)); ky=111320
E=json.load(open(f))['elements']; N={e['id']:((e['lon']-lo)*kx,(e['lat']-la)*ky) for e in E if e['type']=='node'}; W=[e for e in E if e['type']=='way' and 'highway' in (e.get('tags') or {}) and e['tags'].get('name')]
def dist(p,a,b): dx,dy=b[0]-a[0],b[1]-a[1]; t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/max(1e-9,dx*dx+dy*dy))); return math.hypot(p[0]-a[0]-dx*t,p[1]-a[1]-dy*t)
if sys.argv[4]=='=':
    for w in W:
        if sys.argv[5] in w['tags']['name']: P=[N[n] for n in w['nodes'] if n in N]; print(w['id'],w['tags']['name'],[tuple(round(c) for c in p) for p in P][:12],{k:w['tags'].get(k) for k in ('lanes','oneway','surface')})
else:
    v=list(map(float,sys.argv[4:]))
    for p in zip(v[::2],v[1::2]):
        b=[]
        for w in W: P=[N[n] for n in w['nodes'] if n in N]; b.append((min([dist(p,a,c) for a,c in zip(P,P[1:])] or [9e9]),w['tags']['name'],w['tags']['highway'],w['tags'].get('lanes'),w['tags'].get('oneway')))
        print(p,sorted(b,key=lambda q:q[0])[:2])
