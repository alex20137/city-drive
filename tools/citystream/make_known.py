"""What is known of single houses beyond their outline and storeys -> data/houses_known.txt, read by make_tiles (houses.h).
make_known.py <folder with <city>_osm.json> <folder with overrides_<city>.json>
Only two kinds of line: MAPPED (tags of the OpenStreetMap object itself) and SOURCED (data/houses_sources.json: an open text page about this very house, its address given).
Guesses stay out: what is not here is decided by the building rules and marked there as inferred or invented.
Line: city id year flags style levels basis   flags 1 listed, 2 historic, 4 bad condition, 8 seismic risk; year 0, style -, levels 0 = not known."""
import json, os, re, sys, collections
here = os.path.dirname(os.path.abspath(__file__)); data = os.path.join(here, '..', '..', 'data'); src, over = sys.argv[1:3]
STYLES = 'mod neo ecl pan out new glass pub lib l19 con rin ind tow'.split()
own = json.load(open(os.path.join(data, 'houses_sources.json')))
out = ['# city id year flags style levels basis; made by tools/citystream/make_known.py, OpenStreetMap contributors (ODbL) and the pages named in houses_sources.json']; tell = {}
for c in ('bucuresti', 'milano'):
    n = collections.Counter(); fact = {}
    for e in json.load(open(f'{src}/{c}_osm.json'))['elements']:
        t = e.get('tags') or {}
        if 'building' not in t: continue
        m = re.search(r'(1[4-9]|20)\d\d', str(t.get('start_date') or t.get('year_of_construction') or '')); year = int(m.group()) if m else 0
        if re.match(r'C1\d\b', str(t.get('start_date', ''))): year = int(t['start_date'][1:3]) * 100 - 50
        cond = str(t.get('building:condition', '')).lower(); risk = 'risk class' in cond and not cond.startswith('no ') or cond.startswith(('urgency', 'u'))
        f = (1 if 'heritage' in t else 0) | (2 if t.get('historic') in ('building', 'castle', 'manor', 'house', 'palace', 'yes', 'heritage') else 0) | (4 if cond in ('bad', 'poor', 'ruinous', 'very_bad', 'deteriorated') else 0) | (8 if risk else 0)
        if year or f: fact[e['id']] = [year, f, '-', 0, 'MAPPED']; n['year'] += year > 0; n['listed or historic'] += (f & 3) > 0; n['bad condition'] += (f & 12) > 0
    for k, v in json.load(open(f'{over}/overrides_{c}.json')).items():
        b = (v.get('by_field') or {}).get('style', v); s = v.get('style')
        if v.get('level_of') == 'street' or s not in STYLES or b.get('basis') not in ('map', 'source'): continue
        q = fact.setdefault(int(k), [0, 0, '-', 0, 'MAPPED']); q[2] = s; q[4] = 'MAPPED' if b['basis'] == 'map' else 'SOURCED'; n['style'] += 1
    for v in own[c]:
        q = fact.setdefault(v['id'], [0, 0, '-', 0, '']); q[0] = v.get('year', q[0]); q[2] = v.get('style', q[2]); q[3] = v.get('levels', 0); q[4] = 'SOURCED'; n['from pages'] += 1
    out += [f'{c} {k} {" ".join(map(str, q))}' for k, q in sorted(fact.items())]; tell[c] = dict(n)
open(os.path.join(data, 'houses_known.txt'), 'w').write('\n'.join(out) + '\n'); print(tell)
