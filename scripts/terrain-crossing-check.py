"""What a derived crossing correction changed under other layers (follow-up 3).

Compares the terrain of two builds of one district (correction off and on) and reports, for every place the ground
moved by more than 0.1 m: the buildings whose footprint vertices or centroid sit on moved ground (and by how much),
the water surfaces whose level changed, the steepest grade the correction put on any street or path it moved, and
the size of the terrain data.
  .venv/bin/python scripts/terrain-crossing-check.py before/scene.json now/scene.json
"""
import json
import math
import sys

import numpy as np
from shapely.geometry import shape

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))
from harness.terrain_crossings import Lattice  # noqa: E402

before, now = (json.loads(open(p).read()) for p in sys.argv[1:3])
lb, ln = Lattice(before["terrain"]), Lattice(now["terrain"])
height = lambda lat, lon, la: lat.at(*lat.xy(lon, la))
delta = lambda lon, la: height(ln, lon, la) - height(lb, lon, la)
buildings = []
for f in now["buildings"]["features"]:
    g = shape(f["geometry"])
    ring = list((g.geoms[0] if g.geom_type == "MultiPolygon" else g).exterior.coords)
    moves = [delta(*p) for p in ring] + [delta(g.centroid.x, g.centroid.y)]
    if max(abs(m) for m in moves) > 0.1:
        buildings.append(dict(id=f["id"], max_drop_m=round(float(-min(moves)), 2), spread_m=round(float(max(moves) - min(moves)), 2)))
streets, steep = 0, []
for f in now["geography"]["features"]:
    p = f["properties"]
    if p.get("kind") not in {"road", "path", "rail"} or p.get("tunnel") or f["geometry"]["type"] != "LineString":
        continue
    coords = f["geometry"]["coordinates"]
    pts = []
    for a, b in zip(coords, coords[1:]):
        n = max(1, int(math.hypot((b[0] - a[0]) * ln.mx, (b[1] - a[1]) * ln.mz) / 2))
        pts += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]
    moved = [abs(delta(*q)) > 0.1 for q in pts]
    if not any(moved):
        continue
    streets += 1
    def worst_grade(lat):
        hs = [height(lat, *q) for q in pts]
        return max((abs(hs[i + 1] - hs[i]) / max(math.hypot((pts[i + 1][0] - pts[i][0]) * ln.mx, (pts[i + 1][1] - pts[i][1]) * ln.mz), 0.5)
                    for i in range(len(pts) - 1) if moved[i] or moved[i + 1]), default=0)
    worst, was = worst_grade(ln), worst_grade(lb)
    steep.append((round(float(worst), 3), f["id"], round(float(was), 3)))
water = []
for fb, fn in zip(before.get("hydrography", {}).get("features", []), now.get("hydrography", {}).get("features", [])):
    lb_, ln_ = fb["properties"].get("level"), fn["properties"].get("level")
    if lb_ and ln_ and abs(lb_["elevation"] - ln_["elevation"]) > 0.01:
        water.append(dict(id=fn["id"], before=lb_["elevation"], now=ln_["elevation"]))
size = lambda s: len(json.dumps(s["terrain"]["elevations"]))
crossings = now["metrics"]["geography"].get("terrainCrossings", {})
print(json.dumps(dict(
    lattice_before=[before["terrain"]["rows"], before["terrain"]["columns"]], lattice_now=[now["terrain"]["rows"], now["terrain"]["columns"]],
    terrain_json_bytes_before=size(before), terrain_json_bytes_now=size(now),
    corrections=len(crossings.get("corrections", [])), skipped=len(crossings.get("skipped", [])),
    nodes_changed=crossings.get("nodes_changed"), max_change_m=crossings.get("max_change_m"),
    buildings_on_moved_ground=len(buildings), buildings_moved_over_0_5m=int(sum(b['max_drop_m'] > 0.5 for b in buildings)), buildings_moved_over_1m=int(sum(b['max_drop_m'] > 1 for b in buildings)), buildings_max_drop_m=max([b["max_drop_m"] for b in buildings], default=0),
    buildings=sorted(buildings, key=lambda b: -b["max_drop_m"])[:20],
    streets_moved=streets, moved_streets_over_15pct=sum(g > 0.15 for g, _, _ in steep), moved_streets_over_30pct=sum(g > 0.30 for g, _, _ in steep), moved_streets_steeper_by_10_points=sum(g - w > 0.10 for g, _, w in steep), moved_streets_over_15pct_before=sum(w > 0.15 for _, _, w in steep), steepest_moved_grades=sorted(steep, reverse=True)[:10], water_levels_changed=water), indent=1, default=float))
