"""How many atlas ways the municipal boundary cuts, with the bare district union and with the closed one.

Compiles the city's streets twice from the cached sources (harness.street_atlas.city_streets) and compares every
atlas feature: ids, geometry and properties. The difference must be limited to the ways the hairline gaps cut.
  .venv/bin/python scripts/boundary-cuts.py [--city vilnius] > boundary-cuts.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

from shapely.geometry import shape
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from harness.context import BuildContext, DEFAULT_CACHE, area  # noqa: E402
from harness.street_atlas import city_streets, municipal_boundary  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--city", default="vilnius")
args = parser.parse_args()
config = area(args.city)
context = BuildContext(config, os.environ.get("CITY_CACHE", DEFAULT_CACHE), True)
sources = json.loads(context.reference(config["inventory"]).read_text())["sources"]
paths = {k: context.fetch(v["key"], v["url"]) for k, v in sources.items()}
districts = [shape(f["geometry"]) for f in json.loads(paths["districts"].read_text())["features"]]
result = {}
atlases = {}
for label, boundary in (("bare", unary_union([d.buffer(0) for d in districts])), ("closed", municipal_boundary(districts))):
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        atlas, _, _, _ = city_streets(context, boundary, paths)
    features = {f["id"]: f for tile in atlas.tiles.values() for f in tile}
    parts = {}
    for f in features.values():
        if f["id"].startswith("osm-way-") and f["properties"].get("osmId") is not None:
            parts.setdefault(f["properties"]["osmId"], []).append(f["id"])
    atlases[label] = features
    result[label] = dict(features=len(features), ways=len(parts),
                         boundary_vertices=sum(1 for n in atlas.vertices if n < 0),
                         multi_part_ways=sum(1 for v in parts.values() if len(v) > 1))
    result[label + "_parts"] = parts
bare, closed = atlases["bare"], atlases["closed"]
only_bare = sorted(set(bare) - set(closed))
only_closed = sorted(set(closed) - set(bare))
changed = sorted(k for k in set(bare) & set(closed)
                 if json.dumps(bare[k], sort_keys=True) != json.dumps(closed[k], sort_keys=True))
ways = sorted({f["properties"].get("osmId") for f in [*(bare[k] for k in only_bare + changed), *(closed[k] for k in only_closed)]
               if f["properties"].get("osmId") is not None})
joined = [w for w in ways if len(result["bare_parts"].get(w, [])) > len(result["closed_parts"].get(w, []))]
def shift(a, b):
    ca, cb = a["geometry"]["coordinates"], b["geometry"]["coordinates"]
    if a["geometry"]["type"] != "LineString" or b["geometry"]["type"] != "LineString":
        return None
    import math
    far = 0.0
    for p in ca:
        far = max(far, min(math.hypot((p[0] - q[0]) * 64300, (p[1] - q[1]) * 111132) for q in cb))
    for q in cb:
        far = max(far, min(math.hypot((p[0] - q[0]) * 64300, (p[1] - q[1]) * 111132) for p in ca))
    return round(far, 3)
changes = []
for k in changed:
    props = sorted(key for key in set(bare[k]["properties"]) | set(closed[k]["properties"])
                   if bare[k]["properties"].get(key) != closed[k]["properties"].get(key))
    changes.append(dict(id=k, geometry_shift_m=shift(bare[k], closed[k]), properties=props))
out_changes = dict(max_shift_m=max((c["geometry_shift_m"] or 0) for c in changes) if changes else 0,
                   changed_properties=sorted({p for c in changes for p in c["properties"]}),
                   shifted_over_0_5m=[c for c in changes if (c["geometry_shift_m"] or 0) > 0.5])
out = dict(city=args.city, changes=out_changes, bare=result["bare"], closed=result["closed"],
           features_only_with_bare=len(only_bare), features_only_with_closed=len(only_closed), features_changed=len(changed),
           ways_differing=ways, ways_joined_by_closing=joined,
           detail={str(w): dict(bare=result["bare_parts"].get(w), closed=result["closed_parts"].get(w)) for w in ways})
print(json.dumps(out, ensure_ascii=False, indent=1))
