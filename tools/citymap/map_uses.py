"""extras.py <osm.json> <out.txt> <lat0> <lon0>: what the map says about use of the ground and the packed city file does not carry: markets, kiosks, cafes that
sit outside, streets with big old trees (T). One line each: letter, who (0 mapped), then points in cm from the city's origin. Read by tools/citystream/places.h (--uses=file)."""
import json, math, sys, collections
els = json.load(open(sys.argv[1]))["elements"]; lat0, lon0 = float(sys.argv[3]), float(sys.argv[4]); k = 111320.0
at = lambda la, lo: (round((lo - lon0) * k * math.cos(math.radians(lat0)) * 100), round((la - lat0) * k * 100))
nodes = {e["id"]: (e["lat"], e["lon"]) for e in els if e["type"] == "node"}
OLD_TREES = ("Strada Locotenent Aviator Radu Beller",)   # seen on street photos: big old trees whose crowns meet over the road (S/turbo/beller/corrections.json)
out, n = [], collections.Counter(); stat = collections.Counter()
def pts(e):
    if e["type"] == "node": return [at(e["lat"], e["lon"])]
    if "geometry" in e: return [at(p["lat"], p["lon"]) for p in e["geometry"] if p]
    return [at(*nodes[i]) for i in e.get("nodes", []) if i in nodes]
for e in els:
    t = e.get("tags") or {}
    for a in ("landuse", "leisure", "natural", "barrier"):
        if t.get(a) in ("grass", "meadow", "village_green", "flowerbed", "park", "garden", "scrub", "grassland", "heath", "shrubbery", "tree_row", "tree", "wood", "hedge", "greenfield", "recreation_ground", "shrub"): stat[e["type"][0] + " " + a + "=" + t[a]] += 1
    kind = "M" if t.get("amenity") == "marketplace" else "K" if t.get("shop") in ("kiosk", "newsagent") and not t.get("building", "").startswith("app") else "F" if t.get("shop") == "florist" and e["type"] == "node" else "C" if t.get("amenity") in ("cafe", "bar", "restaurant", "pub", "ice_cream") and t.get("outdoor_seating") not in (None, "no") else "G" if t.get("landuse") == "flowerbed" or t.get("leisure") == "garden" and t.get("garden:type") else None
    if t.get("highway") and t.get("name") in OLD_TREES: kind = "T"
    if not kind or e["type"] == "relation": continue
    p = pts(e)
    if not p: continue
    out.append(" ".join([kind, "0"] + ["%d %d" % q for q in p])); n[kind] += 1
open(sys.argv[2], "w").write("\n".join(out) + "\n"); print(sys.argv[2], dict(n)); print("  ", dict(stat.most_common(30)))
