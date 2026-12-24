"""check_rules.py <dump_rules output> <city_osm.json>: does the city file teach something the map forbids?

Reads the raw map itself, on purpose without any code of make_city, and must find nothing:
  1 a bus lane (with or against the traffic) counted among the lanes for cars
  2 a road whose arrows are on the map but came out different, or carry a guess
  3 a guessed arrow that points where no car may go
"""
import json, re, sys
from collections import Counter, defaultdict

def ways(path):
    for l in open(path, encoding='utf-8'):
        if l.startswith('{"type":"way"'):
            w = json.JSONDecoder().raw_decode(l)[0]; yield w['id'], w.get('tags', {})

def num(v):
    m = re.match(r'\d+', v or ''); return int(m[0]) if m else 0

roads, guesses = [], []
for l in open(sys.argv[1], encoding='utf-8'):
    p = l.rstrip('\n').split('\t')
    (roads if p[0] == 'R' else guesses).append(p[1:])
want = {int(r[0]) for r in roads}
tags = {i: t for i, t in ways(sys.argv[2]) if i in want}
bad, seen = defaultdict(list), Counter()
for r in roads:
    way, one, f, b, bf, bb, tf, tb, saidTurns = int(r[0]), r[2] == '1', int(r[3]), int(r[4]), int(r[5]), int(r[6]), r[7], r[8], int(r[10])
    t = tags.get(way)
    if t is None: continue
    rev = t.get('oneway') == '-1'
    F, B = ('backward', 'forward') if rev else ('forward', 'backward')
    against = max(num(t.get('lanes:bus:' + B)), num(t.get('lanes:psv:' + B)), int('opposite_lane' in (t.get('busway'), t.get('busway:left'), t.get('busway:right'))))
    total = num(t.get('lanes'))
    if one and against:
        seen['one-way roads with a bus lane against the traffic'] += 1
        most = num(t.get('lanes:' + F)) or (max(1, total - against) if total else 0)
        if bb < 1 or (most and f > most): bad['1 bus lane against the traffic given to cars'].append((way, t.get('name'), f, most, bb))
    for key in ('bus:lanes', 'psv:lanes', 'bus:lanes:' + F, 'psv:lanes:' + F):
        if key in t and (one or key.endswith(F)):
            v = t[key].split('|'); k = v.count('designated')
            if not k or k == len(v): continue
            seen['roads with marked bus lanes'] += 1
            if f + bf > len(v) or f > len(v) - k: bad['1 bus lane given to cars'].append((way, t.get('name'), f, len(v) - k, t[key]))
            break
    for d, key in ((0, 'turn:lanes:' + F), (1, 'turn:lanes:' + B)):
        v = t.get(key) or (t.get('turn:lanes') if one and d == 0 else None)
        if not v or (one and d): continue
        seen['directions with arrows on the map'] += 1
        got = (tb if d else tf)
        a = ['' if x == 'none' else x for x in v.split('|')]; g = got.split('|') if got else ['']
        if not got and not any(a): continue
        # bus lanes and the lane of the oncoming buses have no place in ours: g must be a without some of its members, in order
        it = iter(a); same = all(any(x == y for y in it) for x in g)
        it = iter(a[::-1]); mirrored = all(any(x == y for y in it) for x in g)
        if same: continue
        if not got and one and against and len(a) > most > 0: seen['the map contradicts itself about a bus lane, arrows left out'] += 1; continue
        if saidTurns < 2 and any(x.startswith('next_') for x in a) and [x if not x.startswith('next_') else '' for x in a] == g: seen['"next_left" is no arrow of this junction, left out'] += 1; continue
        if not got and saidTurns < 2 and one and total and len(a) == total + 1 and 'lane' in (t.get('cycleway:right'), t.get('cycleway:both'), t.get('cycleway')): seen['a cycle lane counted among the arrows, arrows left out'] += 1; continue
        if [x.replace('leftleft', 'left') for x in a] == g: continue
        if mirrored and saidTurns < 2: seen['written from right to left on the map, turned round'] += 1; continue
        bad['2 arrows differ from the map'].append((way, t.get('name'), v, got))
recorded = {(int(r[0]), d) for r in roads for d, k in ((1, 7), (-1, 8)) if r[k]}
for g in guesses:
    way, d, arrows, lanes, exits = int(g[0]), int(g[1]), g[2], int(g[3]), g[4]
    seen['guessed approaches'] += 1
    if (way, d) in recorded: bad['2 a guess on a road with arrows on the map'].append((way, arrows))
    if len(arrows.split('|')) != lanes: bad['3 number of arrows'].append((way, arrows, lanes))
    for a in set(arrows.replace('|', ';').split(';')) - {''}:
        k = 'L' if 'left' in a else 'R' if 'right' in a else 'T'
        if k not in exits: bad['3 a guessed arrow points where no car may go'].append((way, tags.get(way, {}).get('name'), arrows, exits)); break
print('  looked at:', dict(seen))
for k, v in sorted(bad.items()): print(f'  WRONG {k}: {len(v)}', *v[:6], sep='\n     ')
print('  nothing wrong' if not bad else f'  {sum(map(len, bad.values()))} faults'); sys.exit(bool(bad))
