"""Cut a square out of the whole-city map file. python3 cut.py <city> <lat> <lon> <half side m> <out.json> [street name to list]"""
import json, os, sys, math
P=os.path.join(os.path.dirname(os.path.abspath(__file__)),*['..']*4,'data','city','')
c,la,lo,R,out=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4]),sys.argv[5]
E=json.load(open(P+c+'_osm.json'))['elements']; k=111320*math.cos(math.radians(la))
N={e['id']:(e['lat'],e['lon']) for e in E if e['type']=='node'}
ok={i for i,(a,b) in N.items() if abs(a-la)*111320<R and abs(b-lo)*k<R}
W=[e for e in E if e['type']=='way' and any(n in ok for n in e.get('nodes',())) and (e.get('tags') or {}).keys()&{'building','highway','railway'}]
need={n for w in W for n in w['nodes']}|{e['id'] for e in E if e['type']=='node' and e['id'] in ok and e.get('tags')}
wid={w['id'] for w in W}; RL=[e for e in E if e['type']=='relation' and any(m['ref'] in wid for m in e.get('members',()))]
res=[e for e in E if e['type']=='node' and e['id'] in need]+W+RL
json.dump(dict(elements=res),open(out,'w')); print(len(res),len(W),len(RL))
names={}
for w in E:
    if w['type']=='way' and (w.get('tags') or {}).get('highway') and w['tags'].get('name') and any(s in w['tags']['name'] for s in sys.argv[6:]): names.setdefault(w['tags']['name'],[]).append((N.get(w['nodes'][0]),N.get(w['nodes'][-1]),w['tags']['highway'],w['tags'].get('lanes')))
for n,v in names.items(): print(n); [print('   ',q) for q in v]
