"""What the map says about the streets round a place: ways.py <area json> <lat0> <lon0> x y reach -> rows for kit_scene ("ways")."""
import json,math,sys
def ways(f,la,lo,x,y,R):
    kx=111320*math.cos(math.radians(la)); E=json.load(open(f))['elements']; N={e['id']:((e['lon']-lo)*kx,(e['lat']-la)*111320) for e in E if e['type']=='node'}; out=[]
    for w in E:
        t=w.get('tags') or {}
        if w['type']!='way' or 'highway' not in t or t['highway'] in('footway','path','steps','cycleway','service','pedestrian'): continue
        P=[N[n] for n in w['nodes'] if n in N]
        if not P or min(math.hypot(p[0]-x,p[1]-y) for p in P)>R: continue
        num=lambda k,d: int(t[k]) if t.get(k,'').isdigit() else d
        one=t.get('oneway')=='yes'; back=1 if t.get('busway')=='opposite_lane' or num('lanes:bus:backward',0) else 0; total=num('lanes',0)
        out.append(dict(p=P,name=t.get('name',''),oneway=one,total=total,forward=num('lanes:forward',0),busback=back if one else 0,bikeleft=1 if one and 'opposite' in t.get('cycleway:left','') else 0,parkl=t.get('parking:left',t.get('parking:both','')),parkr=t.get('parking:right',t.get('parking:both','')),tags={k:v for k,v in t.items() if any(s in k for s in('lane','busway','parking','oneway','cycleway','tram'))}))
    return out
if __name__=='__main__':
    a=sys.argv
    for w in ways(a[1],*map(float,a[2:7])): print(w['name'],[tuple(round(c) for c in p) for p in (w['p'][0],w['p'][-1])],w['tags'])
