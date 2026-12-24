"""Style, storeys, bays and pieces for every building of the two present areas. Plain Python, reads the raw OpenStreetMap files.
Usage: python3 assign.py   -> out_<city>.json, inst_<city>.bin and printed statistics"""
import json, math, random, collections, statistics as st, struct, time, zlib, sys
from kit import K
import os
R_ = os.environ.get("CITY_DRIVE", ".").rstrip("/") + "/data/"   # set CITY_DRIVE to the project folder
CITY = {'bucuresti': dict(o=(44.4466, 26.0975), R=360, centre=(44.4355, 26.1025)), 'milano': dict(o=(45.4518, 9.2027), R=430, centre=(45.4642, 9.1900))}
ROAD = {'primary':3,'secondary':2,'tertiary':1,'residential':0,'unclassified':0,'living_street':0,'primary_link':3,'secondary_link':2,'tertiary_link':1}
SHOPPY = {'cafe','restaurant','fast_food','pharmacy','bank','bar','pub','ice_cream','bureau_de_change','post_office','veterinary','casino','clinic','dentist'}
def num(v, d=None):
    try: return float(str(v).split(';')[0].split()[0])
    except Exception: return d
def seed(i, salt=0): return random.Random(zlib.crc32(f'{i}/{salt}'.encode()))
def area2(p): return sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p)))
def inside(p, x, y):
    c = False; j = len(p)-1
    for i in range(len(p)):
        if (p[i][1] > y) != (p[j][1] > y) and x < (p[j][0]-p[i][0])*(y-p[i][1])/(p[j][1]-p[i][1])+p[i][0]: c = not c
        j = i
    return c
def cross(a, b, c, d):
    f = lambda p, q, r: (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    return f(a,b,c)*f(a,b,d) < 0 and f(c,d,a)*f(c,d,b) < 0
def box(p):   # smallest rectangle round the outline, tried along each edge
    best = None
    for a, b in zip(p, p[1:]+p[:1]):
        l = math.dist(a, b)
        if l < .5: continue
        ux, uy = (b[0]-a[0])/l, (b[1]-a[1])/l; U = [q[0]*ux+q[1]*uy for q in p]; V = [-q[0]*uy+q[1]*ux for q in p]; w, h = max(U)-min(U), max(V)-min(V)
        if best is None or w*h < best[0]: best = (w*h, max(w, h), min(w, h))
    return best
class Grid:
    def __init__(s, c): s.c, s.d = c, collections.defaultdict(list)
    def add(s, a, b, v):
        for k in s.cells(a, b): s.d[k].append(v)
    def cells(s, a, b):   # every cell the segment touches (sampled finely enough)
        n = int(math.dist(a, b)/(s.c*.45))+1; out = set()
        for i in range(n+1):
            t = i/n; x, y = a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t; out.add((int(x//s.c), int(y//s.c)))
        return out
def load(name):
    C = CITY[name]; E = C.get('E') or json.load(open(R_+f'osm_{name}_raw.json'))['elements']; N, W = {}, {}
    for e in E:
        D = N if e['type']=='node' else W if e['type']=='way' else None
        if D is not None and (e['id'] not in D or e.get('tags')): D[e['id']] = e
    k = 111320*math.cos(math.radians(C['o'][0])); pr = lambda la, lo: ((lo-C['o'][1])*k, (la-C['o'][0])*111320)
    P = {i: pr(n['lat'], n['lon']) for i, n in N.items()}; cx, cy = pr(*C['centre'])
    B, roads, pois = [], [], []
    for w in W.values():
        t = w.get('tags', {}); p = [P[n] for n in w['nodes'] if n in P]
        if 'building' in t and len(p) > 3 and p[0] == p[-1]:
            q = [p[0]]
            for z in p[1:-1]:
                if math.dist(z, q[-1]) > .05: q.append(z)
            if len(q) < 3: continue
            if area2(q) < 0: q.reverse()
            B.append(dict(id=w['id'], p=q, t=t, core=any(math.hypot(*z) < C['R'] for z in p)))
        if t.get('highway') in ROAD and len(p) > 1 and t.get('access') not in ('private','no'):
            one = t.get('oneway')=='yes'; c = ROAD[t['highway']]; ln = int(num(t.get('lanes'), 0) or 0) or ({3:3,2:2,1:1,0:1}[c] if one else 2); roads.append(dict(p=p, c=c, w=ln*3.1+.6, name=t.get('name',''), id=w['id'], t=t))
    for i, n in N.items():
        t = n.get('tags', {})
        if t.get('amenity') in SHOPPY or 'shop' in t or t.get('office'): pois.append(P[i])
    return C, B, roads, pois, (cx, cy), P, W, N
def features(name):
    C, B, roads, pois, (cx, cy), P, W, N = load(name); G = Grid(12); RG = Grid(25)
    for b in B:
        p = b['p']; b['area'] = area2(p)/2; b['per'] = sum(math.dist(p[i], p[(i+1)%len(p)]) for i in range(len(p))); b['c'] = (sum(q[0] for q in p)/len(p), sum(q[1] for q in p)/len(p))
        bx = box(p); b['L'], b['W'] = (bx[1], bx[2]) if bx else (1, 1); b['rect'] = b['area']/max(bx[0], 1) if bx else 1; b['ring'] = math.hypot(b['c'][0]-cx, b['c'][1]-cy)/1000
        for i in range(len(p)): G.add(p[i], p[(i+1)%len(p)], (b, i))
        t = b['t']; b['lv'] = int(num(t.get('building:levels'), 0) or 0) or None; h = num(t.get('height'))
        b['lvsrc'] = 'levels' if b['lv'] else None
        if not b['lv'] and h: b['lv'], b['lvsrc'] = max(1, round((h-1)/3.4)), 'height'
        b['year'] = num(str(t.get('start_date') or t.get('year_of_construction') or '')[:4])
    for r in roads:
        r['s'] = []
        for a, b in zip(r['p'], r['p'][1:]):
            l = math.dist(a, b); n = max(1, int(l/8))
            for i in range(n+1): r['s'].append((a[0]+(b[0]-a[0])*i/n, a[1]+(b[1]-a[1])*i/n))
        for s in r['s']: RG.d[(int(s[0]//25), int(s[1]//25))].append((s, r))
    byid = {}
    for b in B:
        p = b['p']; b['E'] = []
        for i in range(len(p)):
            a, c = p[i], p[(i+1)%len(p)]; L = math.dist(a, c); e = dict(a=a, b=c, L=L, kind='rear', nb=None, road=None, d=1e9); b['E'].append(e)
            if L < .3: continue
            u = ((c[0]-a[0])/L, (c[1]-a[1])/L); nrm = (u[1], -u[0]); e['u'], e['n'] = u, nrm; hits = []
            for f in (.2, .5, .8):
                x, y = a[0]+(c[0]-a[0])*f+nrm[0]*.6, a[1]+(c[1]-a[1])*f+nrm[1]*.6; seen = set()
                for o, _ in (q for dx in (-1,0,1) for dy in (-1,0,1) for q in G.d.get((int(x//12)+dx, int(y//12)+dy), ())):
                    if o is not b and id(o) not in seen:
                        seen.add(id(o))
                        if inside(o['p'], x, y): hits.append(o); break
            if len(hits) >= 2: e['kind'] = 'party'; e['nb'] = hits[0]['id']; continue
            # can a driver see it? try the road points in front, nearest first
            x, y = (a[0]+c[0])/2+nrm[0]*.4, (a[1]+c[1])/2+nrm[1]*.4; cand = []
            for dx in range(-4, 5):
                for dy in range(-4, 5):
                    for s, r in RG.d.get((int(x//25)+dx, int(y//25)+dy), ()):
                        vx, vy = s[0]-x, s[1]-y; d = math.hypot(vx, vy) or 1e-6
                        if d < 100 and (vx*nrm[0]+vy*nrm[1])/d > .12: cand.append((d, s, r))
            cand.sort(key=lambda q: q[0]); tries = cand[:6]+cand[6::max(1, len(cand)//10)]
            for d, s, r in tries:
                blocked = False; done = set()
                for k in G.cells((x, y), s):
                    for o, j in G.d.get(k, ()):
                        if (id(o), j) in done: continue
                        done.add((id(o), j)); q = o['p']
                        if cross((x, y), s, q[j], q[(j+1)%len(q)]): blocked = True; break
                    if blocked: break
                if not blocked:
                    e['kind'] = 'side'; e['d'] = d; e['road'] = r; vx, vy = s[0]-x, s[1]-y
                    if (vx*nrm[0]+vy*nrm[1])/d > .55 and d < r['w']/2+26: e['kind'] = 'front'
                    break
        b['party'] = sum(e['L'] for e in b['E'] if e['kind']=='party')/b['per']; F = [e for e in b['E'] if e['kind']=='front']
        b['front'] = sum(e['L'] for e in F); b['road'] = max((e['road']['c'] for e in F), default=-1); b['set'] = min((e['d']-e['road']['w']/2 for e in F), default=99)
        b['shops'] = 0; byid[b['id']] = b
    for x, y in pois:
        near = [(abs(x-b['c'][0])+abs(y-b['c'][1]), b) for b in B if abs(x-b['c'][0]) < 60 and abs(y-b['c'][1]) < 60]
        for _, b in sorted(near, key=lambda q: q[0]):
            if inside(b['p'], x, y): b['shops'] += 1; break
    return C, B, roads, byid, W, N, P
# ------------------------------------------------ storeys
SMALL = {'garage','garages','shed','roof','kiosk','guardhouse','service','houseboat','carport','hut','construction'}
def klass(b): t = b['t']['building']; return 'small' if t in SMALL or b['area'] < 35 else 'big'
def guess_lv(b, known, skip=None):
    W_ = []
    for o in known:
        if o is b or o['id'] == skip or klass(o) != klass(b): continue
        d = math.dist(o['c'], b['c'])
        if d > 320: continue
        w = math.exp(-d/75)*math.exp(-abs(math.log(max(o['area'], 5)/max(b['area'], 5)))/.7)*math.exp(-abs(o['party']-b['party'])/.35)
        if (o['t']['building']=='apartments') != (b['t']['building']=='apartments'): w *= .45
        if (o['front'] > 0) != (b['front'] > 0): w *= .5
        if any(e['nb'] == o['id'] for e in b['E']): w *= 1.6
        W_.append((o['lv'], w))
    if sum(w for _, w in W_) < 1e-4: return None
    W_.sort(); s = sum(w for _, w in W_)/2
    for v, w in W_:
        s -= w
        if s <= 0: return v
# ------------------------------------------------ style
CH = {'church','cathedral','chapel','synagogue','mosque','temple'}; PUB = {'school','kindergarten','university','hospital','clinic','civic','government','college','public'}
def style(name, b):
    t, lv, a, y = b['t']['building'], b['LV'], b['area'], b['year']; LW = b['L']/max(b['W'], 1); r = seed(b['id'], 'style').random(); party = b['party']
    if t in CH: return 'special'
    if t in SMALL or (a < 35 and lv <= 1): return 'small'
    if name == 'bucuresti':
        if y:
            if y < 1922: return 'ecl' if party > .12 or lv >= 3 else 'neo'
            if y < 1960: return 'mod' if lv >= 4 else 'neo'
            if y < 1991: return 'pan' if t in ('apartments','residential','yes') else 'glass'
            return 'glass' if t in ('office','commercial','hotel') and lv >= 5 else 'new'
        if t in ('office','commercial') and lv >= 5 and 'heritage' not in b['t']: return 'glass'
        if t in PUB: return 'pub'
        if 'heritage' in b['t'] or b['t'].get('historic') in ('building','castle','manor','house'): return 'mod' if lv >= 5 else 'ecl' if party > .12 or lv >= 3 else 'neo'
        if lv >= 12: return 'pan' if t == 'apartments' else 'glass'
        if lv >= 4:
            if party < .2 and a > 330 and (LW > 1.9 or lv >= 8) and (b['ring'] > 2.5 or b['road'] <= 0 or LW > 2.6): return 'pan'
            if lv >= 5: return 'new' if party < .12 and a < 330 and r < .45 else 'mod'
            return 'mod' if r < .7 else 'ecl'
        if b['ring'] < 3.6:
            if lv >= 3 and r < .3: return 'mod'
            if party > .22 and b['set'] < 6: return 'ecl'
            return 'neo' if a > 85 else 'out'
        return 'out'
    if y:
        if y < 1922: return 'lib'
        if y < 1990: return 'con'
        return 'tow' if lv >= 9 else 'new'
    if t in ('industrial','warehouse','manufacture'): return 'ind'
    if t in PUB: return 'pub'
    if t in ('office','commercial') and lv >= 5: return 'glass'
    if lv >= 12: return 'con' if r < .7 else 'tow'
    if lv >= 7: return 'con' if party < .45 or r < .75 else 'lib'
    if lv >= 4:
        if b['front'] < 3: return 'rin' if LW > 1.9 and lv <= 5 else ('con' if lv >= 5 and r < .5 else 'rin')
        if party > .16: return 'lib' if b['road'] >= 1 and r < .38 else ('l19' if r < .82 else 'rin' if lv <= 4 else 'con')
        return 'con' if r < .7 else 'l19'
    if b['front'] >= 3: return ('l19' if r < .6 else 'rin') if lv == 3 else ('rin' if a < 400 else 'ind')
    return 'ind' if a > 260 else ('rin' if lv >= 2 else 'small')
# name, storey m, ground floor m, bay m, side margin m, wall cells (weights), balcony, top, roof, tints
S = {
 'mod':  dict(n='interwar modernist', h=3.1, g=3.9, bay=3.0, m=.5, cell=[('b_mod_win',.68),('b_mod_ribbon',.32)], deep=('b_mod_loggia',.5), balc=[('x_balc_solid',.55),('x_balc_plain',.45)], pb=.22, top=['x_cornice_plain','x_parapet'], roof='flat', ac=.16, tint=['b7ab95','a89d8b','c4b69c','9c958a','b59f86','aaa59b']),
 'neo':  dict(n='Neo-Romanian villa', h=3.6, g=3.6, bay=3.0, m=.6, cell=[('b_neo_win',.8),('b_neo_arch',.2)], deep=None, balc=[('x_balc_iron',.5),('x_balc_solid',.5)], pb=.1, top=['x_eaves'], roof='hip', ac=.05, tint=['cdbb97','c9a988','b9b2a2','d3c4a4','a9a294','bfae95'], garden=1),
 'ecl':  dict(n='eclectic centre', h=4.0, g=4.2, bay=2.5, m=.7, cell=[('b_ecl_win',1)], deep=None, balc=[('x_balc_iron',1)], pb=.18, top=['x_cornice_rich'], roof='hip', ac=.05, quoin=1, tint=['c8b48b','b9a67f','cbb9a3','a8a08f','c49f7c','9fa096']),
 'pan':  dict(n='panel block', h=2.75, g=3.6, bay=3.2, m=.15, cell=[('b_pan_win',1)], deep=('b_pan_loggia',.42), balc=[], pb=0, top=['x_parapet'], roof='flat', ac=.2, stair='b_pan_stair', tint=['a8a59d','b5ad9c','9a9a96','c2b79d','b3a08c','8f9a9e']),
 'out':  dict(n='house of the outskirts', h=2.9, g=2.9, bay=3.0, m=.5, cell=[('b_out_win',1)], deep=None, balc=[('x_balc_plain',1)], pb=.08, top=['x_eaves'], roof='hip', ac=.12, garden=1, tint=['d2c6ab','cfae8a','bcb7ab','d8cfb9','b8c0b2','c9a58f']),
 'new':  dict(n='after 1990', h=2.95, g=3.4, bay=3.1, m=.4, cell=[('x_new_win',1)], deep=('x_new_balc',.35), balc=[], pb=0, top=['x_parapet'], roof='flat', ac=.12, tint=['ddd6c8','c9b89f','e0dcd3','b9a08c','a9adb0','d5c3a0']),
 'glass':dict(n='office', h=3.7, g=4.6, bay=3.0, m=.05, cell=[('x_glass',1)], deep=None, balc=[], pb=0, top=['x_parapet'], roof='flat', ac=0, tint=['5f7078','6f7a80','54656f','7d8486']),
 'pub':  dict(n='public building', h=3.8, g=4.0, bay=3.2, m=.6, cell=[('x_public',1)], deep=None, balc=[], pb=0, top=['x_cornice_plain','x_parapet'], roof='flat', ac=.06, tint=['c6b490','b8b0a0','c9bda6','a99f8d']),
 'lib':  dict(n='liberty', h=3.9, g=4.6, bay=2.5, m=.8, cell=[('m_lib_win',.72),('m_lib_balc',.28)], deep=None, balc=[('x_balc_iron',1)], pb=.26, top=['x_cornice_rich'], roof='tile', ac=.02, quoin=1, tint=['c9ad7c','c2a07a','b99b80','cfbd97','a79a84']),
 'l19':  dict(n='late 19th century', h=3.6, g=4.3, bay=2.4, m=.7, cell=[('m_l19_win',1)], deep=None, balc=[('x_balc_iron',1)], pb=.13, top=['x_cornice_rich'], roof='tile', ac=.03, tint=['d0ab6c','cf9f68','c98f66','d3bd8f','bfb098','c7a27d']),
 'con':  dict(n='1950s-70s condominium', h=3.1, g=4.0, bay=3.2, m=.4, cell=[('m_con_win',1)], deep=('m_con_loggia',.38), balc=[], pb=0, top=['x_cornice_plain','x_parapet'], roof='flat', ac=.05, tint=['a9745a','b98f6d','8f8272','bdb09a','a39a8c','7d6a5c']),
 'rin':  dict(n='ringhiera house', h=3.3, g=3.6, bay=2.9, m=.5, cell=[('m_rin_win',1)], deep=None, balc=[], pb=0, top=['x_eaves'], roof='tile', ac=.03, rear='m_rin_gal', tint=['d3a867','c99a63','cfb285','bb8f68','c7b59a']),
 'ind':  dict(n='industrial', h=4.5, g=4.8, bay=4.2, m=.4, cell=[('m_ind_win',1)], deep=None, balc=[], pb=0, top=['x_parapet'], roof='shed', ac=.02, tint=['a58a72','b5ab9a','95624b','a7a49c']),
 'tow':  dict(n='new tower', h=3.3, g=5.0, bay=3.3, m=.05, cell=[('x_glass',.6),('x_tow_balc',.4)], deep=None, balc=[], pb=0, top=['x_parapet'], roof='flat', ac=0, tint=['8a949a','a9adae','6d7a82','c5c3bd']),
}
def pick(o, r):
    x = r.random()*sum(w for _, w in o)
    for v, w in o:
        x -= w
        if x <= 0: return v
    return o[-1][0]
def lines(b):   # neighbouring edges of one kind that run nearly straight on become one front
    out = []
    for e in b['E']:
        if 'u' not in e: continue
        q = out[-1] if out else None
        if q and q['kind'] == e['kind'] and q['nb'] == e['nb'] and q['u'][0]*e['u'][0]+q['u'][1]*e['u'][1] > .985: q['seg'].append(e); q['L'] += e['L']; q['d'] = min(q['d'], e['d']); q['road'] = q['road'] or e['road']
        else: out.append(dict(kind=e['kind'], nb=e['nb'], u=e['u'], seg=[e], L=e['L'], d=e['d'], road=e['road']))
    return out
def build(name, b, byid):
    """All pieces of one building: (piece, line, u, z, scale u, scale z, x, y, heading)."""
    s = S.get(b['style']); out = []; b['F'] = lines(b); r = seed(b['id'], 'pieces'); b['tint'] = seed(b['id'], 'tint').randrange(len(s['tint'])) if s else 0
    if not s:
        b['H'] = {'small': 2.8, 'special': 14}[b['style']] if not b['lv'] else b['lv']*3+.3
        if b['style'] == 'small' and any(l['kind'] in ('front', 'side') for l in b['F']): out.append(('x_shed', 0, 0, 0, 1, 1, *b['c'], 0))
        return out
    lv = b['LV']; b['H'] = H = s['g']+(lv-1)*s['h']+.6
    def put(k, li, u, z, wu, hz):
        l = b['F'][li]; q = u
        for e in l['seg']:
            if q <= e['L'] or e is l['seg'][-1]: break
            q -= e['L']
        kw, kh = K[k][4], K[k][5]; out.append((k, li, u, z, wu/kw, hz/kh, e['a'][0]+e['u'][0]*q, e['a'][1]+e['u'][1]*q, math.atan2(e['u'][1], e['u'][0])))
    main = max((i for i, l in enumerate(b['F']) if l['kind'] == 'front'), key=lambda i: b['F'][i]['L']*(1+b['F'][i]['road']['c']), default=None); alt = seed(b['id'], 'mix')
    base = pick(s['cell'], alt); shopst = (b['road'] >= 2 or b['shops'] > 0 or (b['road'] == 1 and alt.random() < (.75 if name == 'milano' else .45))) and b['style'] not in ('neo','out','ind','pub','tow') and lv >= 2 and (b['set'] < 12 or b['shops'] > 0)
    for i, l in enumerate(b['F']):
        L = l['L']
        if l['kind'] == 'rear': continue
        if l['kind'] == 'party':
            o = byid.get(l['nb'])
            if o and H-o['H0'] > 1.2 and L > 1: put('x_blind', i, L/2, max(0, o['H0']-.5), L, H-o['H0']+.5)
            continue
        m = min(s['m'], L*.2)
        if L < 1.7: put('x_pier', i, L/2, 0, L, H); continue
        if b['style'] == 'pan' and L < 16 and l['kind'] == 'side' and L < b['L']*.7: put('x_blind', i, L/2, 0, L, H); continue   # gable end of a panel block
        n = max(1, round((L-2*m)/s['bay'])); bw = (L-2*m)/n; f = l['kind'] == 'front'
        for u in (m/2, L-m/2):
            if s.get('quoin') and f and m > .3:
                for z in range(lv): put('x_quoin', i, u, (s['g']+(z-1)*s['h']) if z else 0, m, s['h'] if z else s['g'])
            else: put('x_pier', i, u, 0, m, H)
        door = (n//2 if n < 9 else n//3) if i == main else None; doors = {door} | ({j for j in range(door%9, n, 9)} if door is not None and n >= 9 and b['style'] in ('pan','con','new') else set())
        deepcol = {j for j in range(n) if s['deep'] and (seed(b['id'], j).random() < s['deep'][1])}; balcol = {j for j in range(n) if s['pb'] and seed(b['id'], 1000+j).random() < s['pb']*1.6}
        shop = f and shopst; k = 0
        while k < n:   # ground floor
            u = m+(k+.5)*bw; j = None
            if k in doors: j = 'x_gate' if b['style'] in ('lib','l19','rin') and n >= 5 else 'x_door'
            elif shop: j = pick([('x_shop', .8), ('x_shop_shut', .13), ('x_shop_empty', .07)], r)
            elif b['style'] in ('glass','tow'): j = 'x_glass'
            elif b['style'] == 'ind': j = 'm_ind_gate' if (k*7+b['id'])%5 == 0 else 'm_ind_win'
            elif b['style'] == 'pub': j = 'x_public'
            elif b['style'] in ('neo','out'): j = base
            elif b['style'] == 'pan' and not f: j = 'b_pan_win'
            else: j = 'x_ground_win'
            put(j, i, u, 0, bw, s['g'])
            if j == 'x_shop':
                put('x_sign', i, u, s['g']-.75, bw*.94, .6)
                if r.random() < (.22 if name == 'milano' else .12): put('x_canopy', i, u, s['g']-1.3, bw*.95, .8)
            k += 1
        for z in range(1, lv):
            z0 = s['g']+(z-1)*s['h']
            for j in range(n):
                u = m+(j+.5)*bw; c = base
                if j in deepcol and f | (b['style'] == 'pan'): c = s['deep'][0]
                elif j in doors and s.get('stair'): c = s['stair']
                elif len(s['cell']) > 1 and s['cell'][1][0] in ('m_lib_balc','x_tow_balc','b_neo_arch') and j in balcol|({n//2} if z == 1 else set()): c = s['cell'][1][0]
                put(c, i, u, z0, bw, s['h'])
                if s['balc'] and j in balcol and f and c != (s['deep'] or [''])[0]: put(pick(s['balc'], seed(b['id'], 'b')), i, u, z0, bw, K['x_balc_plain'][5])
                if r.random() < s['ac']: put('x_ac', i, u+bw*.32, z0+.3, .8, .6)
                if c in ('b_pan_loggia','m_con_loggia','b_mod_loggia') and r.random() < .3: put('x_laundry', i, u, z0+.9, 1.6, 1)
        for tp in s['top']:
            z0 = H-.6+(.3 if tp == 'x_parapet' and 'x_cornice_plain' in s['top'] else 0)   # no gap between the last storey and the parapet
            for j in range(n): put(tp, i, (j+.5)*L/n, z0, L/n, H+.9-z0 if tp == 'x_parapet' else K[tp][5])
        if f and b['style'] not in ('glass','tow'):
            for u in ([.12, L-.12] if L > 14 else [.12]):
                put('x_downpipe', i, u, 0, .15, H)
        if f and name == 'bucuresti' and b['style'] in ('mod','ecl','pan') and r.random() < .45: put('x_cables', i, L/2, s['g']+.1, L*.8, .4)
        if f and s['roof'] in ('hip','tile') and b['style'] in ('ecl','lib','l19','neo') and seed(b['id'], 'dorm').random() < .4:
            for j in range(1, n, 3): put('x_dormer', i, m+(j+.5)*bw, H+.3, 1.6, 1.8)
        if s.get('garden') and f and l['d'] > 8 or (name == 'bucuresti' and b['style'] in ('neo','out') and f):
            for j in range(max(1, round(L/2.5))): put('x_fence', i, (j+.5)*2.5, 0, 2.5, 1.7)
    if any(l['kind'] in ('front','side') for l in b['F']):
        a = b['area']; x, y = b['c']; roof = (['x_hut']*max(1, round(a/450))+['x_vent']*round(a/110)+['x_aerial']*(1+(r.random() < .5))) if s['roof'] == 'flat' and lv >= 4 else ['x_vent']*round(a/150) if s['roof'] in ('flat','shed') else ['x_chimney']*max(1, round(a/90))+['x_skylight']*round(a/140)
        for k in roof: out.append((k, 0, 0, H, 1, 1, x+r.uniform(-.3, .3)*b['W'], y+r.uniform(-.3, .3)*b['W'], 0))
        if b['style'] in ('pan',) or b['style'] == 'con': out += [('x_dish', 0, 0, H*.6, 1, 1, x, y, 0)]*(lv//3)
        if name == 'bucuresti' and b['road'] >= 3 and lv >= 7 and r.random() < .35: out.append(('x_billboard', 0, 0, H, 1, 1, x, y, 0))
    return out
def shell(b, H):   # triangles of the simple body: walls in 2 per edge, roof fan, eaves
    return 2*len(b['p'])+(len(b['p'])-2)*(1 if b['style'] in ('mod','pan','new','glass','pub','con','ind','tow','small') else 3)+2*len(b['p'])
def ears(p):   # triangles of a simple outline
    idx = list(range(len(p))); out = []; f = lambda a, b, c: (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]); guard = 0
    while len(idx) > 3 and guard < 4000:
        guard += 1; hit = False
        for k in range(len(idx)):
            i, j, l = idx[k-1], idx[k], idx[(k+1)%len(idx)]
            if f(p[i], p[j], p[l]) <= 1e-9: continue
            if any(f(p[i], p[j], p[m]) >= 0 and f(p[j], p[l], p[m]) >= 0 and f(p[l], p[i], p[m]) >= 0 for m in idx if m not in (i, j, l)): continue
            out.append((i, j, l)); idx.pop(k); hit = True; break
        if not hit: idx.pop(0)
    if len(idx) == 3: out.append(tuple(idx))
    return out
def shell_tris(b):
    p, H = b['p'], b['H']; T = []
    for a, c in zip(p, p[1:]+p[:1]): T += [(*a, 0, *c, 0, *c, H), (*a, 0, *c, H, *a, H)]
    return T+[(*p[i], H, *p[j], H, *p[k], H) for i, j, k in ears(p)]
def city(name, quiet=False):
    T = time.time(); C, B, roads, byid, W, N, P = features(name); t1 = time.time()-T; known = [b for b in B if b['lv']]
    for b in B: g = b['lv'] or guess_lv(b, known); b['LV'] = max(1, g or 3); b['guessed'] = not b['lv']
    for b in B: b['style'] = style(name, b); s = S.get(b['style']); b['H0'] = s['g']+(b['LV']-1)*s['h']+.6 if s else 3
    t2 = time.time(); core = [b for b in B if b['core']]
    for b in B: b['I'] = build(name, b, byid)
    return dict(C=C, B=B, core=core, roads=roads, byid=byid, known=known, t_features=t1, t_pieces=time.time()-t2, W=W, N=N, P=P)
if __name__ == '__main__':
    for name in CITY:
        D = city(name); core, B = D['core'], D['B']; pc = [len(b['I']) for b in core]; q = lambda v, f: sorted(v)[min(len(v)-1, int(f*len(v)))]
        print(f"\n===== {name}: {len(core)} buildings in the area ({len(B)} in the file); analysis {D['t_features']:.2f} s, pieces {D['t_pieces']:.2f} s (one core, Python)")
        print('storeys: tagged', sum(b['lvsrc']=='levels' for b in core), 'from height', sum(b['lvsrc']=='height' for b in core), 'guessed', sum(b['guessed'] for b in core), dict(sorted(collections.Counter(min(b['LV'], 12) for b in core).items())))
        # leave one out: how good is the guess?
        E1, E2, E3 = [], [], []; med = st.median(b['lv'] for b in D['known'])
        for b in D['known']:
            g = guess_lv(b, D['known']); s0 = int(__import__('hashlib').md5(str(b['id']).encode()).hexdigest()[:6], 16)/0xffffff; old = ((13+s0*9 if name == 'milano' else 11+s0*12)-1.2)/3.3
            if g: E1.append(abs(g-b['lv'])); E2.append(abs(round(old)-b['lv'])); E3.append(abs(med-b['lv']))
        for n_, e in (('neighbour rule', E1), ('present random rule', E2), ('always the median', E3)): print(f"  storey guess, {n_:20}: mean error {st.mean(e):.2f}, exact {sum(x<.5 for x in e)/len(e):.0%}, within one {sum(x<1.5 for x in e)/len(e):.0%} (n={len(e)})")
        cs = collections.Counter(b['style'] for b in core); print('style: n, share, mean storeys, pieces mean')
        for k, n in cs.most_common(): M = [b for b in core if b['style']==k]; print(f"  {k:8}{S[k]['n'] if k in S else k:26}{n:5} {n/len(core):5.0%} {st.mean(b['LV'] for b in M):5.1f} {st.mean(len(b['I']) for b in M):7.0f}")
        ke = collections.Counter(); kl = collections.Counter()
        for b in core:
            for l in b['F']: ke[l['kind']] += 1; kl[l['kind']] += l['L']
        print('fronts:', dict(ke), 'metres:', {k: round(v) for k, v in kl.items()})
        print(f"pieces: total {sum(pc)}, mean {st.mean(pc):.0f}, median {st.median(pc):.0f}, 90% below {q(pc,.9)}, largest {max(pc)}; none {sum(p==0 for p in pc)}; bays per building {st.mean(len({(i[1],round(i[2],1)) for i in b['I'] if i[0] in K and K[i[0]][0].split(':')[0] in ('Bucharest interwar',) or i[0][2:6] in ('mod_','neo_','ecl_','pan_','out_','lib_','l19_','con_','rin_','ind_') or i[0] in ('x_glass','x_new_win','x_public')}) for b in core):.1f}")
        kinds = collections.Counter(i[0] for b in core for i in b['I']); print('  most used:', kinds.most_common(24)); print('  families used', len(kinds), 'of', len(K))
        tri = sum(K[i[0]][3] for b in core for i in b['I']); print(f"  triangles if drawn in full {tri/1e6:.1f} M; body triangles {sum(shell(b, b['H']) for b in core)} = {st.mean(shell(b, b['H']) for b in core):.0f} per building")
        R = D['C']['R']; ar = math.pi*R*R/1e6; print(f"  per km2: {len(core)/ar:.0f} buildings, {sum(pc)/ar:.0f} pieces")
        # check against dated buildings
        era = lambda y: 'pre1922' if y < 1922 else '1922-59' if y < 1960 else '1960-90' if y < 1991 else 'new'
        ST = {'ecl':'pre1922','neo':'pre1922','mod':'1922-59','pan':'1960-90','out':'?','new':'new','glass':'new','lib':'pre1922','l19':'pre1922','rin':'pre1922','con':'1960-90','tow':'new','pub':'?'}
        ok = n = 0; miss = []
        for b in B:
            if b['year'] and b['t']['building'] not in CH:
                y, b['year'] = b['year'], None; g = style(name, b); b['year'] = y; n += 1; hit = ST.get(g) == era(y); ok += hit
                if not hit: miss.append((b['id'], int(y), b['LV'], g))
        print(f"  era guessed without the date for {n} dated buildings: right {ok}", miss)
        with open(f'inst_{name}.bin', 'wb') as f:
            names = list(K); 
            for b in B:
                for i in b['I']: f.write(struct.pack('<9f', names.index(i[0]), i[6], i[7], i[3], i[8], i[4], i[5], K[i[0]][4], K[i[0]][5]))
        with open(f'shell_{name}.bin', 'wb') as f:
            for b in B:
                T_ = shell_tris(b); f.write(struct.pack('<ii', len(T_), 1 if b['core'] else 0)); [f.write(struct.pack('<9f', *t)) for t in T_]
        json.dump([dict(id=b['id'], style=b['style'], lv=b['LV'], guessed=b['guessed'], H=round(b['H'], 1), pieces=len(b['I']), area=round(b['area']), party=round(b['party'], 2), tris=shell(b, b['H']), box=[round(b['L'],1), round(b['W'],1)], c=[round(v, 1) for v in b['c']], p=[[round(v, 2) for v in q_] for q_ in b['p']]) for b in B], open(f'out_{name}.json', 'w'))
