# Facade kit

One mesh per wall field (one window wide, one storey high), put together by `core/citygen` from footprint, height and rules.
`PY` is Blender's own Python (it has numpy); `W` is a work folder outside the project.

| Step | Command | Result |
|---|---|---|
| surfaces | `PY kit_textures.py ../../import/textures W/tex` | `kit_*_color/_nr/_hr.png` from `textures/scans` (CC0, see its README); clinker and mosaic are drawn by us with a scan's grain |
| pictures behind the glass, signs | `blender -b -P kit_pictures.py -- W/tex` | 16 rooms, 16 trades with their show windows, 2 gateways; add `signs` at the end to paint the 32 plain trade words again; no brands |
| adverts, scrawls | `swiftc -O kit_murals.swift -o W/murals; W/murals ../../import/textures` | `kit_mural.png` (8 invented old adverts) and the fourth channel of `kit_weather.png` (8 scrawls from our `life_decals.png`); stops if the channel is there |
| meshes | `PY kit_build.py W/out` | `kit.glb`, `kit.json`, `kit_mask.png` (soot, rain, damage, corner shade), 45 s on 4 cores |
| list | `python3 kit_list.py` | `data/kit.json`: number, mesh, size, triangles, budget, light box, stand-ins |
| budget check | `PY count.py` | triangles of every piece against its budget |
| into Unreal | `CityDrive/Content/Python/import_kit.py` in the editor | `/Game/CityStream/Kit`: 202 Nanite meshes, 9 materials; `KIT_ONLY=materials` leaves the meshes |
| look, Blender | `KIT_WORK=W python3 look/jobs.py`, then `look/run.sh parts dorobanti beller portaromana` | street pictures; street lists come from `core/citygen/tests/street.cpp` |
| look, Unreal | `show_kit.py` in an EMPTY project (it makes a new level) | the same street in the engine |

`import/kit` and `import/textures/kit` hold the finished files (without `_hr`, which only Blender needs).
Rules: `core/citygen/tests/run.sh` compares the C++ with the prototype in `prototype/`, piece by piece.

Free values of a copy: 0 colour r\*65536+g\*256+b; 1 wear + 256\*surface + 65536\*(frame + 8\*trim); 2 shutter + 8\*base + 256\*room + 65536\*lit; 3 chance 0..1 (curtains, blinds, plants, rooms, gables).
Vertex colour of a pane: place on it (0..1 both ways) and its size / 4 m; size 0 = the leaf stands open. Alpha .94 of painted parts: may be sprayed on.
What single houses are known to be (year, listing, style): `data/houses_known.txt`, made by `tools/citystream/make_known.py`; pages in `data/houses_sources.json`.
`MPC_Kit.Milan` = 1 gives Italian words on the signs.
