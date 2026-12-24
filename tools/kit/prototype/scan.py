import sys,collections,areas
for k in sys.argv[1:]:
    n,D=areas.city(k); print(k,len(D['B']),'t',round(D['t_features'],1),round(D['t_pieces'],1)); print(collections.Counter(b['style'] for b in D['B']))
    st=collections.defaultdict(lambda: collections.Counter())
    for b in D['B']:
        for l in b['F']:
            if l['kind']=='front' and l['road'] and l['L']>4: st[l['road']['name'],l['road']['c']][b['style']+str(b['LV'])]+=round(l['L'])
    for (s,c),v in sorted(st.items(),key=lambda q:-sum(q[1].values()))[:24]: print(s,c,sum(v.values()),dict(v.most_common(9)))
