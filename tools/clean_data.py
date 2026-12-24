"""The two squares without anything read from Google or Esri pictures: the only city data the Unreal game may load.
Usage: python3 clean_data.py <out folder>      (reads ../../data/<city>.json and ../../data/osm_<city>_raw.json, changes neither)

Kept: OpenStreetMap, and remarks of people who drive there (src "osm" or "driver"). Dropped: wear, patches, hatching, ghost arrows, extra arrows,
remarks and parking read from street or air pictures, the place of the ZTL panel. Wear becomes one even value, marked as invented.
Two remarks are written again from map facts alone: turn:lanes = left|through|through on Dacia, and the map's own note 'This is not a roundabout'."""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2] / 'data'
OURS = ('osm', 'driver')
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)

def middle(D, way):
    w = next(w for w in D['ways'] if w['id'] == way); p = w.get('p') or [D['nodes'][str(n)] for n in w['n']]
    return p[len(p) // 2]

def again(D, tags):  # the two remarks from map facts
    left, ring = 448266583, 448266588
    assert tags[left].get('turn:lanes') == 'left|through|through' and tags[ring].get('note') == 'This is not a roundabout', 'the map has changed: read it again'
    x, y = middle(D, left); u, v = middle(D, ring)
    return [dict(x=round(x), y=round(y), r=14, top=1, way=left, t='The left arrow with no left',
                 d='The map marks the inside lane for a left turn, but the first road on your left is one-way towards you. Go straight over it and turn left at the next one.', src='osm'),
            dict(x=round(u), y=round(v), r=15, t='It looks like a roundabout. It is not one.',
                 d='Signals run this square. Entering does not give you priority the way a roundabout does.', src='osm')]

for city in ('bucuresti', 'milano'):
    D = json.loads((ROOT / f'{city}.json').read_text())
    tags = {}
    for e in json.loads((ROOT / f'osm_{city}_raw.json').read_text())['elements']:
        if e['type'] == 'way' and e.get('tags'): tags[e['id']] = e['tags']
    S = D['survey']
    notes = [n for n in S['notes'] if n.get('src') in OURS]
    if city == 'bucuresti': notes += again(D, tags)
    dropped = len(S['notes']) - sum(n.get('src') in OURS for n in S['notes'])
    D['survey'] = dict(defaultWear=0.3, notes=notes, guides=S.get('guides', []), fills=S.get('fills', []), branches=S.get('branches', []))
    D['sources'] = {k: v for k, v in D['sources'].items() if k in OURS}
    parked = 0
    for w in D['ways']:
        t = tags.get(w['id']) or tags.get(w['id'] // 10, {})
        side = lambda s: int(any(t.get(k) not in (None, 'no', 'separate', 'no_parking', 'no_stopping') for k in (f'parking:{s}', 'parking:both', f'parking:lane:{s}', 'parking:lane:both')))
        r, l = side('right'), side('left')
        if (r, l) != (w['pr'], w['pl']): parked += 1; w['pr'], w['pl'] = r, l; w['w'] = round(w['lanes'] * w['lw'] + 0.6 + 2.1 * (r + l), 2)
        w['wear'] = 0.3; w['thr'] = int(w['name'].startswith('Pia'))
    width = {w['id']: w['w'] for w in D['ways']}
    for q in D['sig'] + D['yield_']: q['w'] = width[q['way']]
    for c in D['cross']: c['wear'] = 0.4; c['seen'] = 0
    text = json.dumps(D, separators=(',', ':'), ensure_ascii=False)
    for bad in ('google', 'esri', '_sv_', '_gm_', '_air', 'street view'):
        assert bad not in text.lower(), (city, bad)
    (out / f'{city}.json').write_text(text)
    print(f'{city}: remarks {len(notes)} kept or rewritten, {dropped} dropped; parking put back to the map on {parked} roads; {len(text) // 1024} KB')
