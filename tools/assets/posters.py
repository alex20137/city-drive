"""Invented advertising for the shelters and columns, and put onto their blank panels.
   Blender -b -t 4 -P posters.py           draws import/textures/posters.png (six posters side by side)
   python3 posters.py --apply              puts it on the Blank_Poster faces of the two models (run once per fresh model)"""
import json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
IMPORT = os.path.join(HERE, "..", "..", "import")
PNG = os.path.join(IMPORT, "textures", "posters.png")
CELLS = 6
# background, ink, accent, big word, small line, shape
ADS = [((.95, .75, .15), (.12, .22, .14), (.98, .97, .9), "Florisoc", "soc & lime", "flower"),
       ((.30, .17, .10), (.95, .88, .74), (.90, .60, .22), "ZORI", "cafea · caffè", "sun"),
       ((.10, .22, .36), (.96, .96, .96), (.92, .66, .22), "Ulmul", "banca ta", "tree"),
       ((.62, .14, .16), (.97, .93, .86), (.98, .80, .35), "NUVOLA", "gelato", "cloud"),
       ((.86, .89, .84), (.14, .34, .30), (.82, .36, .26), "Glicine", "libri", "book"),
       ((.13, .46, .48), (.98, .98, .95), (.95, .85, .30), "firicel", "fibra 1000", "wave")]


def draw():
    import bpy
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    made = {}

    def mat(c):
        if c not in made:
            m = bpy.data.materials.new("c"); m.use_nodes = True; n = m.node_tree.nodes; n.clear()
            e = n.new("ShaderNodeEmission"); e.inputs[0].default_value = (*[v ** 2.2 for v in c], 1)
            out = n.new("ShaderNodeOutputMaterial"); m.node_tree.links.new(e.outputs[0], out.inputs[0]); made[c] = m
        return made[c]

    def poly(points, c, z=0):
        me = bpy.data.meshes.new("p"); me.from_pydata([(x, y, z) for x, y in points], [], [list(range(len(points)))]); me.materials.append(mat(c))
        o = bpy.data.objects.new("p", me); sc.collection.objects.link(o)

    def disc(x, y, r, c, z=.1):
        poly([(x + r * math.cos(i / 40 * math.tau), y + r * math.sin(i / 40 * math.tau)) for i in range(40)], c, z)

    def rect(x0, y0, x1, y1, c, z=.1):
        poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], c, z)

    def text(s, x, y, size, c, width):
        cu = bpy.data.curves.new("t", "FONT"); cu.body = s; cu.align_x = "CENTER"; cu.size = size
        f = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
        if os.path.exists(f):
            cu.font = bpy.data.fonts.load(f, check_existing=True)
        o = bpy.data.objects.new("t", cu); sc.collection.objects.link(o); cu.materials.append(mat(c)); o.location = (x, y, .3)
        bpy.context.view_layer.update()
        if o.dimensions.x > width:
            o.scale = (width / o.dimensions.x,) * 3

    W, H = 1.0, 1.5
    for i, (bg, ink, acc, big, small, shape) in enumerate(ADS):
        x = i * W + W / 2
        rect(i * W, 0, i * W + W, H, bg, 0)
        rect(i * W + .05, .05, i * W + W - .05, .07, acc)
        cy = .93
        if shape == "flower":
            for k in range(6):
                disc(x + .2 * math.cos(k / 6 * math.tau), cy + .2 * math.sin(k / 6 * math.tau), .14, acc)
            disc(x, cy, .1, bg, .2)
        elif shape == "sun":
            disc(x, cy, .2, acc); rect(x - .4, cy - .3, x + .4, cy - .03, bg, .2)
            for k in range(5):
                a = (k + .5) / 5 * math.pi
                poly([(x + .26 * math.cos(a - .09), cy + .26 * math.sin(a - .09)), (x + .4 * math.cos(a), cy + .4 * math.sin(a)), (x + .26 * math.cos(a + .09), cy + .26 * math.sin(a + .09))], acc, .25)
        elif shape == "tree":
            rect(x - .04, cy - .3, x + .04, cy, acc)
            for dx, dy, r in ((0, .14, .2), (-.14, 0, .14), (.14, 0, .14)):
                disc(x + dx, cy + dy, r, acc)
        elif shape == "cloud":
            for dx, dy, r in ((0, .05, .2), (-.18, -.05, .13), (.18, -.05, .13)):
                disc(x + dx, cy + dy, r, ink)
            poly([(x - .12, cy - .12), (x + .12, cy - .12), (x, cy - .4)], acc, .2)
        elif shape == "book":
            poly([(x, cy - .2), (x - .3, cy - .12), (x - .3, cy + .22), (x, cy + .14)], ink); poly([(x, cy - .2), (x + .3, cy - .12), (x + .3, cy + .22), (x, cy + .14)], acc)
        else:
            for k, c in enumerate((acc, ink, acc)):
                pts = [(x - .38 + j * .038, cy + .16 - k * .14 + .06 * math.sin(j * .65)) for j in range(21)]
                poly(pts + [(a, b - .045) for a, b in reversed(pts)], c)
        text(big, x, .43, .27, ink, W * .86)
        text(small, x, .24, .11, acc, W * .8)
        text(big[:1].upper() + big[1:].lower(), x, 1.36, .07, ink, W * .5)
    cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = CELLS * W
    o = bpy.data.objects.new("c", cam); sc.collection.objects.link(o); o.location = (CELLS * W / 2, H / 2, 5); sc.camera = o
    sc.render.engine = "CYCLES"; sc.cycles.samples = 8; sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 2048, 512
    sc.render.filepath = PNG
    bpy.ops.render.render(write_still=True)


def apply(name, around):
    path = os.path.join(IMPORT, "assets", name + ".glb")
    data = open(path, "rb").read()
    size = struct.unpack_from("<I", data, 12)[0]
    head = json.loads(data[20:20 + size])
    body = bytearray(data[20 + size + 8:])
    if any(i.get("name") == "posters" for i in head.get("images", [])):
        return
    slot = [i for i, m in enumerate(head["materials"]) if m["name"] == "Blank_Poster"]

    def read(index, fmt):
        a = head["accessors"][index]; v = head["bufferViews"][a["bufferView"]]
        start, step = v.get("byteOffset", 0) + a.get("byteOffset", 0), v.get("byteStride", struct.calcsize(fmt))
        return [struct.unpack_from(fmt, body, start + k * step) for k in range(a["count"])]

    def view(blob):
        while len(body) % 4:
            body.append(0)
        head["bufferViews"].append({"buffer": 0, "byteOffset": len(body), "byteLength": len(blob)})
        body.extend(blob)
        return len(head["bufferViews"]) - 1

    def accessor(rows, kind, extra={}):
        n = {"VEC2": 2, "VEC3": 3, "SCALAR": 1}[kind]
        blob = b"".join(struct.pack("<%df" % n, *r) for r in rows)
        head["accessors"].append({"bufferView": view(blob), "componentType": 5126, "count": len(rows), "type": kind, **extra})
        return len(head["accessors"]) - 1

    for mesh in head["meshes"]:
        for p in mesh["primitives"]:
            if p.get("material") not in slot:
                continue
            pos, nor = read(p["attributes"]["POSITION"], "<3f"), read(p["attributes"]["NORMAL"], "<3f")
            kind = head["accessors"][p["indices"]]["componentType"]
            index = [i[0] for i in read(p["indices"], {5121: "<B", 5123: "<H", 5125: "<I"}[kind])]
            # the separate panels: vertices joined by triangles or lying on one another
            parent = list(range(len(pos)))

            def top(i):
                while parent[i] != i:
                    parent[i] = parent[parent[i]]; i = parent[i]
                return i
            seen = {}
            for i, q in enumerate(pos):
                k = tuple(round(c, 3) for c in q)
                if k in seen:
                    parent[top(i)] = top(seen[k])
                seen[k] = i
            for t in range(0, len(index), 3):
                for i in index[t + 1:t + 3]:
                    parent[top(i)] = top(index[t])
            boxes = {}
            for i, q in enumerate(pos):
                b = boxes.setdefault(top(i), [list(q), list(q)])
                for k in range(3):
                    b[0][k], b[1][k] = min(b[0][k], q[k]), max(b[1][k], q[k])
            order = {root: n for n, root in enumerate(sorted(boxes))}
            P, N, U = [], [], []
            for t in range(0, len(index), 3):
                tri = index[t:t + 3]
                root = top(tri[0]); lo, hi = boxes[root]
                face = [sum(nor[i][k] for i in tri) / 3 for k in range(3)]
                if around:
                    u = [-math.atan2(pos[i][2], pos[i][0]) / math.tau * 3 for i in tri]
                    if max(u) - min(u) > 1.5:
                        u = [x + 3 if x < max(u) - 1.5 else x for x in u]
                    u = [x / CELLS + .5 for x in u]
                else:
                    right = (face[2], 0, -face[0]); l = math.hypot(right[0], right[2]) or 1
                    ends = [right[0] / l * x + right[2] / l * z for x in (lo[0], hi[0]) for z in (lo[2], hi[2])]
                    a, b = min(ends), max(ends)
                    cell = (order[root] * 2 + (1 if face[0] > 0 else 0)) % CELLS
                    u = [(cell + (right[0] / l * pos[i][0] + right[2] / l * pos[i][2] - a) / max(b - a, 1e-3)) / CELLS for i in tri]
                for i, x in zip(tri, u):
                    P.append(pos[i]); N.append(nor[i]); U.append((x, (hi[1] - pos[i][1]) / max(hi[1] - lo[1], 1e-3)))
            p["attributes"] = {"POSITION": accessor(P, "VEC3", {"min": [min(q[k] for q in P) for k in range(3)], "max": [max(q[k] for q in P) for k in range(3)]}),
                               "NORMAL": accessor(N, "VEC3"), "TEXCOORD_0": accessor(U, "VEC2")}
            del p["indices"]
    head.setdefault("images", []).append({"name": "posters", "mimeType": "image/png", "bufferView": view(open(PNG, "rb").read())})
    head.setdefault("samplers", []).append({"wrapS": 10497, "wrapT": 33071})
    head.setdefault("textures", []).append({"source": len(head["images"]) - 1, "sampler": len(head["samplers"]) - 1})
    for i in slot:
        head["materials"][i]["name"] = "Poster"
        head["materials"][i]["pbrMetallicRoughness"] = {"baseColorTexture": {"index": len(head["textures"]) - 1}, "roughnessFactor": .25, "metallicFactor": 0}
    head["buffers"][0]["byteLength"] = len(body)
    text = json.dumps(head, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    body += b"\0" * (-len(body) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + len(body)) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", len(body), b"BIN\0") + body)
    print("posters on", name)


if "--apply" in sys.argv:
    apply("street_bus_shelter", False)
    apply("street_advertising_column", True)
else:
    draw()
