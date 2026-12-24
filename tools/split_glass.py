"""Moves the see-through faces of a model into a part of their own, so that the solid part can be drawn with Nanite.

    python3 tools/split_glass.py import/buildings/*.glb

Only the description at the head of the file changes; the geometry stays byte for byte. Running it again changes nothing.
"""
import copy
import json
import os
import struct
import sys


def split(path):
    with open(path, "rb") as f:
        magic, version, _ = struct.unpack("<4sII", f.read(12))
        size, kind = struct.unpack("<I4s", f.read(8))
        if magic != b"glTF" or version != 2 or kind != b"JSON":
            raise ValueError("%s is not a glTF 2 binary file" % path)
        head, rest = json.loads(f.read(size)), f.read()
    see_through = [m.get("alphaMode") == "BLEND" for m in head.get("materials", [])]
    is_glass = lambda p: "material" in p and see_through[p["material"]]
    moved = []
    for node in list(head["nodes"]):
        if "mesh" not in node:
            continue
        mesh = head["meshes"][node["mesh"]]
        glass, solid = [p for p in mesh["primitives"] if is_glass(p)], [p for p in mesh["primitives"] if not is_glass(p)]
        if not glass or not solid:
            continue
        if sum(n.get("mesh") == node["mesh"] for n in head["nodes"]) > 1:
            raise ValueError("%s: %s is used more than once" % (path, mesh.get("name")))
        name = node["name"] + "_glass"
        if any(n.get("name") == name for n in head["nodes"]):
            raise ValueError("%s already has a part %s" % (path, name))
        mesh["primitives"] = solid
        head["meshes"].append({**{k: copy.deepcopy(v) for k, v in mesh.items() if k != "primitives"}, "name": mesh.get("name", node["name"]) + "_glass", "primitives": glass})
        twin = {k: copy.deepcopy(v) for k, v in node.items() if k != "children"}
        twin.update(name=name, mesh=len(head["meshes"]) - 1)
        head["nodes"].append(twin)
        number, here = len(head["nodes"]) - 1, head["nodes"].index(node)
        for owner in head["nodes"] + head.get("scenes", []):
            key = "nodes" if owner in head.get("scenes", []) else "children"
            if here in owner.get(key, ()):
                owner[key].append(number)
        moved.append(name)
    if moved:
        text = json.dumps(head, separators=(",", ":"), ensure_ascii=False).encode()
        text += b" " * (-len(text) % 4)
        with open(path + ".new", "wb") as f:
            f.write(struct.pack("<4sIII4s", b"glTF", 2, 20 + len(text) + len(rest), len(text), b"JSON") + text + rest)
        os.replace(path + ".new", path)
    return moved


if __name__ == "__main__":
    for file in sys.argv[1:]:
        for part in split(file):
            print("%s: %s" % (os.path.basename(file), part))
