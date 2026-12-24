"""The three pieces the streets outside the square are fenced with, 2 m long, along x. Blender -b -t 4 -P street_rule.py"""
import bpy, bmesh, math, os, random

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "import", "assets")


def mat(name, rgb, rough=.8, metal=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m


def box(bm, x0, y0, z0, x1, y1, z1, slot):
    v = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        bm.faces.new([v[i] for i in f]).material_index = slot


def done(bm, name, mats, stem):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, stem + ".glb"), export_format="GLB", export_yup=True)


random.seed(5)
# hedge: a dark core and many small leaves
bm = bmesh.new()
box(bm, -1.0, -.2, 0, 1.0, .2, .78, 0)
for i in range(1500):
    x = random.uniform(-1.02, 1.02)
    face = random.random()
    if face < .34:
        p = (x, random.uniform(-.28, .28), .84 + random.uniform(-.06, .1) + .05 * math.sin(x * 7)); n = (0, 0, 1)
    else:
        s = 1 if face < .67 else -1
        p = (x, s * (.23 + random.uniform(-.03, .08) + .03 * math.sin(x * 9)), random.uniform(.06, .86)); n = (0, s, 0)
    a, t = random.uniform(0, math.tau), random.uniform(-.9, .9)
    u = (math.cos(a) * .055, math.sin(a) * .055 * (1 if n[2] else t), 0 if n[2] else math.sin(a) * .055)
    w = (-u[1] * .6 if n[2] else -u[2] * .6, u[0] * .6 if n[2] else 0, t * .03 if n[2] else u[0] * .6)
    q = [bm.verts.new(tuple(p[k] + d[k] for k in range(3))) for d in (u, w, tuple(-c for c in u), tuple(-c for c in w))]
    bm.faces.new(q).material_index = 1 + (i % 5 == 0) + (i % 7 == 0)
done(bm, "Hedge", [mat("Hedge_Core", (.10, .15, .06), .95), mat("Hedge_Leaf", (.22, .32, .11), .7), mat("Hedge_Leaf_Light", (.34, .43, .15), .7), mat("Hedge_Leaf_Dry", (.38, .33, .14), .8)], "street3_hedge")
# fence: painted steel, 1.05 m
bm = bmesh.new()
for x in (-1.0, 0.0):
    box(bm, x - .025, -.025, 0, x + .025, .025, 1.1, 0)
for z in (.22, .92):
    box(bm, -1.0, -.012, z, 1.0, .012, z + .035, 0)
for i in range(15):
    x = -.93 + i * .133
    box(bm, x - .008, -.008, .12, x + .008, .008, 1.05, 0)
done(bm, "Low_Fence", [mat("Fence_Paint", (.12, .17, .14), .5, .6)], "street3_fence")
# low wall: rendered, with a cap
bm = bmesh.new()
box(bm, -1.005, -.11, 0, 1.005, .11, .92, 0)
box(bm, -1.01, -.14, .92, 1.01, .14, 1.0, 1)
box(bm, -1.008, -.118, 0, 1.008, .118, .16, 2)
done(bm, "Low_Wall", [mat("Wall_Render", (.68, .63, .55), .92), mat("Wall_Cap", (.55, .53, .5), .8), mat("Wall_Foot", (.42, .39, .35), .95)], "street3_wall")
