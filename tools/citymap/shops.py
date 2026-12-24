"""Where the map has shops: every shop, cafe, bank, pharmacy and the like, as "x y" in metres from the middle of the city, one a line.
python3 shops.py <city_osm.json> <bucuresti|milano> <out.txt>      make_tiles reads it (--shops=) and gives the house a point lies in shop windows.
Names and kinds are left out on purpose: no brand ever reaches the game. Map data (c) OpenStreetMap contributors, ODbL 1.0."""
import json
import math
import sys

MIDDLE = {"bucuresti": (44.4466, 26.0975), "milano": (45.4518, 9.2027)}   # as in make_city.cpp
AMENITY = {"cafe", "restaurant", "bar", "pub", "fast_food", "ice_cream", "bank", "pharmacy", "bureau_de_change", "betting", "gambling", "casino", "post_office", "money_transfer", "dentist", "veterinary"}
HIDDEN = {"vacant", "no", "mall"}


def wanted(t):
    if t.get("indoor") in ("yes", "room") or t.get("level", "0").split(";")[0] not in ("0", "") or t.get("disused") == "yes":
        return False
    return t.get("shop", "no") not in HIDDEN or t.get("amenity") in AMENITY or t.get("office") in ("estate_agent", "insurance", "travel_agent", "notary")


def main(source, city, target):
    la0, lo0 = MIDDLE[city]
    k = 111320 * math.cos(math.radians(la0))
    everything = json.load(open(source))["elements"]
    ways = [e for e in everything if e["type"] == "way" and wanted(e.get("tags") or {})]
    corners = {n for w in ways for n in w["nodes"]}
    place = {e["id"]: (e["lon"], e["lat"]) for e in everything if e["type"] == "node" and (e["id"] in corners)}
    spots = [(e["lon"], e["lat"]) for e in everything if e["type"] == "node" and wanted(e.get("tags") or {})]
    nodes = len(spots)
    for w in ways:   # drawn as an outline: its middle
        p = [place[n] for n in dict.fromkeys(w["nodes"]) if n in place]
        if p:
            spots.append((sum(q[0] for q in p) / len(p), sum(q[1] for q in p) / len(p)))
    lines = sorted({"%.2f %.2f" % ((lon - lo0) * k, (lat - la0) * 111320) for lon, lat in spots})
    with open(target, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("%s: %d shops (%d points, %d outlines)" % (city, len(lines), nodes, len(spots) - nodes))


if __name__ == "__main__":
    main(*sys.argv[1:4])
