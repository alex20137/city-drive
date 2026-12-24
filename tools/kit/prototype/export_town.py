"""Prototype -> text: the town as input and the prototype's decisions as the golden list. python3 export_town.py <area> <out folder>"""
import sys, areas, assign as A
k, out = sys.argv[1], sys.argv[2]; name, D = areas.city(k)
r = repr
with open(f'{out}/{k}_town.txt', 'w') as f:
    c = D['C']; cx, cy = [(c['centre'][1]-c['o'][1])*111320*__import__('math').cos(__import__('math').radians(c['o'][0])), (c['centre'][0]-c['o'][0])*111320]
    print('town', int(name == 'milano'), r(cx), r(cy), file=f)
    for w in D['roads']: print('road', w['c'], r(w['w']), len(w['p']), *(r(v) for p in w['p'] for v in p), file=f)
    for i, n in D['N'].items():
        t = n.get('tags', {})
        if t.get('amenity') in A.SHOPPY or 'shop' in t or t.get('office'): print('shop', *(r(v) for v in D['P'][i]), file=f)
    for b in D['B']:
        t = b['t']; print('house', b['id'], t['building'].split()[0].split(';')[0] or 'yes', b['lv'] or 0, r(b['year'] or 0.), int('heritage' in t), int(t.get('historic') in ('building','castle','manor','house')), int(b['lvsrc'] == 'height'), len(b['p']), *(r(v) for p in b['p'] for v in p), file=f)
with open(f'{out}/{k}_golden.txt', 'w') as f:
    for b in D['B']:
        print(b['id'], b['style'], b['LV'], len(b['I']), file=f)
        for i in b['I']: print(i[0], *(r(float(v)) for v in (i[6], i[7], i[3], i[8], i[4], i[5])), file=f)
print(k, len(D['B']), sum(len(b['I']) for b in D['B']))
