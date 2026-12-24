"""The kit: every piece that must be modelled. One row = one family.
name: (group, what it is, variants, triangles per variant, nominal width m, nominal height m, status)
A 'cell' is one bay x one storey: wall, reveal, frame, glass, sill and moulding in ONE mesh, so one instance.
status: new = to be modelled, have = exists in unreal/import/assets, adapt = exists in the hand-made square or bldg_kit.py and has to be cut out"""
K = {
# ---- Bucharest cells
'b_mod_win':   ('Bucharest interwar', 'window cell, wide low window, thin steel or wood bars', 4, 900, 3.0, 3.1, 'adapt'),
'b_mod_ribbon':('Bucharest interwar', 'ribbon window cell, runs on into the next bay', 3, 800, 3.0, 3.1, 'new'),
'b_mod_loggia':('Bucharest interwar', 'recessed balcony cell with solid curved parapet', 3, 1400, 3.0, 3.1, 'new'),
'b_mod_round': ('Bucharest interwar', 'rounded corner, 90 degrees, one storey, curved window', 2, 1800, 3.0, 3.1, 'adapt'),
'b_neo_win':   ('Bucharest Neo-Romanian', 'window cell with carved frame, trefoil or round head', 4, 2400, 2.6, 3.6, 'adapt'),
'b_neo_arch':  ('Bucharest Neo-Romanian', 'triple arcade cell on short columns', 2, 4500, 3.4, 3.6, 'adapt'),
'b_neo_porch': ('Bucharest Neo-Romanian', 'open porch bay with twisted columns and steps', 2, 6000, 3.4, 3.8, 'adapt'),
'b_ecl_win':   ('Bucharest eclectic', 'tall window cell with pediment, keystone or garland', 5, 3200, 2.4, 4.0, 'adapt'),
'b_ecl_corner':('Bucharest eclectic', 'chamfered or round corner bay with window and turret base', 2, 5000, 3.0, 4.0, 'adapt'),
'b_pan_win':   ('Bucharest panel block', 'panel cell with joints; old wood or white plastic window', 5, 600, 3.2, 2.75, 'new'),
'b_pan_loggia':('Bucharest panel block', 'loggia cell: open, or glazed in by the owner in different ways', 7, 1300, 3.2, 2.75, 'new'),
'b_pan_stair': ('Bucharest panel block', 'staircase cell with narrow light', 2, 450, 2.8, 2.75, 'new'),
'b_out_win':   ('Bucharest outskirts', 'plain house window cell, roller box, grille', 5, 600, 2.8, 2.9, 'new'),
'b_out_porch': ('Bucharest outskirts', 'glazed veranda or covered entrance', 3, 1200, 3.0, 2.9, 'new'),
# ---- Milan cells
'm_lib_win':   ('Milan liberty', 'window cell with floral head, slatted shutters', 5, 3400, 2.4, 3.9, 'new'),
'm_lib_balc':  ('Milan liberty', 'French window cell with rich surround', 3, 3000, 2.4, 3.9, 'new'),
'm_l19_win':   ('Milan late 19th century', 'window cell, plain moulded frame, slatted shutters open/half/closed', 6, 2000, 2.3, 3.7, 'new'),
'm_con_win':   ('Milan 1950s-70s', 'window cell, roller shutter at any height, clinker/tile/render', 6, 700, 3.0, 3.1, 'new'),
'm_con_loggia':('Milan 1950s-70s', 'loggia or full-width balcony cell with awning rail', 5, 1400, 3.4, 3.1, 'new'),
'm_rin_win':   ('Milan ringhiera', 'small window cell, slatted shutters, worn plaster', 4, 1200, 2.6, 3.3, 'new'),
'm_rin_gal':   ('Milan ringhiera', 'gallery cell: door, window, stone slab on brackets, iron railing', 3, 2200, 3.0, 3.3, 'new'),
'm_ind_win':   ('Milan industrial', 'large steel-barred window cell, brick or render', 4, 1000, 4.0, 4.5, 'new'),
'm_ind_gate':  ('Milan industrial', 'works gate or loading door cell', 3, 900, 4.5, 4.5, 'new'),
# ---- both cities
'x_glass':     ('Both: office and tower', 'curtain wall cell, 1 storey', 5, 350, 3.0, 3.6, 'adapt'),
'x_tow_balc':  ('Both: office and tower', 'tower cell with deep balcony and glass parapet', 3, 1000, 3.6, 3.2, 'new'),
'x_new_win':   ('Both: after 1990', 'insulated render cell, plastic window, french balcony', 5, 600, 3.0, 2.9, 'new'),
'x_new_balc':  ('Both: after 1990', 'cell with projecting balcony, steel or glass parapet', 3, 1100, 3.2, 2.9, 'new'),
'x_public':    ('Both: school, hospital, office', 'wide window cell of public buildings', 4, 900, 3.2, 3.7, 'new'),
'x_shop':      ('Both: ground floor', 'shop front cell, lit interior behind glass', 10, 1800, 3.2, 4.0, 'adapt'),
'x_shop_shut': ('Both: ground floor', 'closed shop: roller shutter, some with scribbles', 3, 700, 3.2, 4.0, 'adapt'),
'x_shop_empty':('Both: ground floor', 'empty shop, papered or dirty glass', 2, 900, 3.2, 4.0, 'new'),
'x_ground_win':('Both: ground floor', 'barred ground-floor window cell on a plinth', 6, 1300, 2.6, 4.0, 'adapt'),
'x_door':      ('Both: ground floor', 'house door cell, one or two leaves, canopy', 8, 1800, 2.8, 4.0, 'adapt'),
'x_gate':      ('Both: ground floor', 'carriage gate cell, 2 of them open onto a passage', 5, 3000, 3.4, 4.0, 'new'),
'x_garage':    ('Both: ground floor', 'garage or service door cell', 4, 500, 3.0, 3.0, 'new'),
# ---- wall fillers
'x_pier':      ('Both: wall', 'plain wall strip, stretched to the full height of a front', 1, 12, 1.0, 1.0, 'new'),
'x_blind':     ('Both: wall', 'blind side wall above a lower neighbour, stretched', 1, 60, 1.0, 1.0, 'new'),
'x_quoin':     ('Both: wall', 'corner stones, one storey', 3, 500, .5, 3.8, 'adapt'),
# ---- things on walls
'x_balc_iron': ('Both: on walls', 'balcony, stone slab on brackets, wrought-iron railing (5 patterns)', 5, 4000, 2.4, 1.1, 'adapt'),
'x_balc_plain':('Both: on walls', 'balcony, concrete slab, bar railing', 3, 900, 3.0, 1.1, 'new'),
'x_balc_solid':('Both: on walls', 'balcony, solid parapet, straight', 3, 400, 3.0, 1.1, 'new'),
'x_bay_window':('Both: on walls', 'oriel, one storey', 3, 2600, 3.0, 3.8, 'adapt'),
'x_canopy':    ('Both: on walls', 'fabric awning over a shop, out or rolled in', 4, 300, 3.2, .8, 'adapt'),
'x_sign':      ('Both: on walls', 'shop sign band or projecting sign, invented lettering from an atlas', 8, 200, 3.0, .6, 'adapt'),
'x_ac':        ('Both: on walls', 'air conditioner outdoor unit with pipe', 3, 600, .8, .6, 'adapt'),
'x_dish':      ('Both: on walls', 'satellite dish', 1, 400, .8, .8, 'new'),
'x_downpipe':  ('Both: on walls', 'downpipe, one storey', 2, 160, .15, 3.2, 'adapt'),
'x_cables':    ('Both: on walls', 'loose cable bundle along a front (Bucharest)', 3, 400, 6.0, .4, 'adapt'),
'x_laundry':   ('Both: on walls', 'drying rack, flower boxes, blankets on a balcony', 6, 700, 1.6, 1.0, 'new'),
# ---- top
'x_cornice_rich':('Both: top', 'cornice, one bay, with brackets or dentils', 5, 1500, 2.4, .9, 'adapt'),
'x_cornice_plain':('Both: top', 'thin projecting slab, one bay', 3, 80, 3.0, .3, 'new'),
'x_parapet':   ('Both: top', 'parapet with sheet-metal cap, one bay', 4, 60, 3.0, .9, 'new'),
'x_eaves':     ('Both: top', 'eaves with gutter, one bay; plain, deep, or with rafters', 4, 700, 3.0, .6, 'adapt'),
'x_dormer':    ('Both: roof', 'dormer', 5, 1100, 1.6, 1.8, 'adapt'),
'x_skylight':  ('Both: roof', 'roof window', 2, 80, .8, 1.2, 'new'),
'x_chimney':   ('Both: roof', 'chimney', 5, 500, .8, 1.6, 'adapt'),
'x_turret':    ('Both: roof', 'corner turret cap or small dome', 4, 5000, 4.0, 5.0, 'adapt'),
'x_vent':      ('Both: roof', 'ventilation shaft of a flat roof', 3, 160, 1.4, 1.2, 'new'),
'x_hut':       ('Both: roof', 'lift and stair hut of a flat roof', 3, 200, 4.0, 2.8, 'new'),
'x_aerial':    ('Both: roof', 'aerial mast, phone mast', 4, 500, .6, 3.0, 'new'),
'x_billboard': ('Both: roof', 'roof advertisement frame, invented brand (Bucharest boulevards)', 2, 900, 9.0, 4.0, 'new'),
'x_fence':     ('Both: yard', 'front fence and gate, 2.5 m', 7, 900, 2.5, 1.7, 'adapt'),
'x_yard_wall': ('Both: yard', 'yard wall, 2.5 m', 3, 60, 2.5, 2.2, 'new'),
'x_shed':      ('Both: yard', 'garage or shed, whole', 5, 500, 3.2, 2.6, 'new'),
}
if __name__ == '__main__':
    g = {}
    for n, (gr, d, v, t, w, h, st) in K.items(): a = g.setdefault(gr, [0, 0, 0]); a[0] += 1; a[1] += v; a[2] += v * t
    for k, a in g.items(): print(f'{k:36} families {a[0]:3} meshes {a[1]:4} triangles {a[2]:7}')
    print('all', len(K), sum(a[1] for a in g.values()), sum(a[2] for a in g.values()), 'new', sum(v[2] for v in K.values() if v[6]=='new'), 'adapt', sum(v[2] for v in K.values() if v[6]=='adapt'))
