"""make_wall.py <Wall.glb>: the one wall all houses are drawn with until their facade pieces stand: one metre long, one metre high, 25 cm deep.
The front lies on the line of the house and carries a picture from (0, 0) to (1, 1); the other faces have the picture place (-1, -1), which the material takes as "blank"."""
import json, struct, sys

def point(x, y, z): return (float(x), float(z), 0.0 if y else -0.25)   # along, up, out of the wall
faces = [  # four corners anticlockwise from outside, normal (along, up, out), picture
    ([(0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)], (0, 0, 1), True),
    ([(1, 0, 0), (0, 0, 0), (0, 0, 1), (1, 0, 1)], (0, 0, -1), False),
    ([(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)], (-1, 0, 0), False),
    ([(1, 1, 0), (1, 0, 0), (1, 0, 1), (1, 1, 1)], (1, 0, 0), False),
    ([(0, 1, 1), (1, 1, 1), (1, 0, 1), (0, 0, 1)], (0, 1, 0), False)]
pos, nor, uv, idx = [], [], [], []
for corners, n, front in faces:
    b = len(pos)
    pos += [point(*c) for c in corners]
    nor += [n] * 4
    uv += [(float(c[0]), float(c[2])) if front else (-1.0, -1.0) for c in corners]
    idx += [b, b + 1, b + 2, b, b + 2, b + 3]
parts = [b''.join(struct.pack('<3f', *p) for p in pos), b''.join(struct.pack('<3f', *p) for p in nor), b''.join(struct.pack('<2f', *p) for p in uv), struct.pack('<%dH' % len(idx), *idx)]
views, at = [], 0
for p in parts:
    views.append({"buffer": 0, "byteOffset": at, "byteLength": len(p)})
    at += len(p)
data = b''.join(parts)
doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": "Wall"}], "materials": [{"name": "Wall"}],
       "meshes": [{"name": "Wall", "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2}, "indices": 3, "material": 0}]}],
       "accessors": [{"bufferView": 0, "componentType": 5126, "count": 20, "type": "VEC3", "min": [0, 0, -.25], "max": [1, 1, 0]}, {"bufferView": 1, "componentType": 5126, "count": 20, "type": "VEC3"},
                     {"bufferView": 2, "componentType": 5126, "count": 20, "type": "VEC2"}, {"bufferView": 3, "componentType": 5123, "count": len(idx), "type": "SCALAR"}],
       "bufferViews": views, "buffers": [{"byteLength": len(data)}]}
text = json.dumps(doc).encode()
text += b' ' * (-len(text) % 4)
data += b'\0' * (-len(data) % 4)
with open(sys.argv[1], 'wb') as f:
    f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(data)) + struct.pack('<I4s', len(text), b'JSON') + text + struct.pack('<I4s', len(data), b'BIN\0') + data)
