"""Writes unreal/data/kit.json, the list of the kit: python3 kit_list.py. Sources: citygen::info (Buildings.cpp) for names, variants and budgets, import/kit/kit.json for what is modelled.
number = 100 * citygen::Part + variant; numbers never change and are never given twice, so new families go to the end of citygen::Part."""
import json, os, re
U = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
F = re.findall(r'\{"(\w+)", (\d+), (\d+), ([\d.]+), ([\d.]+)\}', open(U + '/core/citygen/Buildings.cpp').read()); K = json.load(open(U + '/import/kit/kit.json'))['pieces']; rows, over = [], []
for i, (name, n, budget, w, h) in enumerate(F):
    have = [f'{name}_{chr(97 + v)}' for v in range(26) if f'{name}_{chr(97 + v)}' in K]
    for v in range(int(n)):
        me = f'{name}_{chr(97 + v)}'; use = me if me in K else have[v % len(have)] if have else None; k = K.get(use)
        rows.append(dict(number=100 * i + v, name=me, mesh=f'/Game/CityStream/Kit/{use}' if use else None, borrowed=use != me, width=float(w), height=float(h), triangles=k and k['triangles'], budget=int(budget), first=bool(k and k.get('first')), ray=k and k['ray'], shadow=True))
        if k and k['triangles'] > int(budget): over.append(me)
head = dict(owner='Kit', about='mesh = what to draw for this number; borrowed = another variant of the same family stands in until this one is modelled; ray = the simple box for light rays (metres, front measured from the wall face)')
json.dump(dict(head, pieces=rows), open(U + '/data/kit.json', 'w'), indent=0)
print(len(F), 'families,', len(rows), 'numbers,', sum(r['mesh'] is not None and not r['borrowed'] for r in rows), 'with their own mesh,', sum(r['borrowed'] and r['mesh'] is not None for r in rows), 'borrowed,', [r['name'] for r in rows if not r['mesh']], 'without; over budget:', over or 'none')
