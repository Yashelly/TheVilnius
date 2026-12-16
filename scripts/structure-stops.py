"""Camera stops for capture-structures.mjs from the structure inventory and a check-structures measurement.

For each requested structure: the normal-camera target at the middle of its longest drawn way, a heading oblique
to that way (side view), a distance from its length, and numbered marks: 1 at the middle of the deck (or over a
tunnel), 2 and 3 at the two ends, at the drawn top measured by check-structures.mjs.
  python3 scripts/structure-stops.py --bundle <tiles> --measure measure.json --ids id,id,... [--tilt 58] > stops.json
"""
import argparse
import json
import math
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--bundle", required=True)
parser.add_argument("--measure", required=True)
parser.add_argument("--ids", required=True, help="Comma-separated structure IDs, optionally id:label:heading_offset")
parser.add_argument("--inventory", default=str(Path(__file__).resolve().parents[1] / "docs/evidence/bridges-tunnels/structures.json"))
parser.add_argument("--tilt", type=float, default=58)
args = parser.parse_args()

inventory = {r["id"]: r for r in json.loads(Path(args.inventory).read_text())["structures"]}
measure = {r["id"]: r for r in json.loads(Path(args.measure).read_text())["results"]}
manifest = json.loads((Path(args.bundle) / "scene.json").read_text())
lines = {}
for entry in manifest["tiles"]:
    for f in json.loads((Path(args.bundle) / entry["file"]).read_text()).get("geography", []):
        if f["geometry"]["type"] == "LineString" and f["id"].startswith("osm-way-"):
            way = int(f["id"].split("-")[2])
            lines.setdefault(way, []).append(f["geometry"]["coordinates"])


def metric(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    return (b[0] - a[0]) * 111320 * math.cos(lat), (b[1] - a[1]) * 111132


def length(c):
    return sum(math.hypot(*metric(a, b)) for a, b in zip(c, c[1:]))


stops = []
for spec in args.ids.split(","):
    sid, *rest = spec.split(":")
    label = rest[0] if rest else sid
    turn = float(rest[1]) if len(rest) > 1 else 35
    s = inventory[sid]
    candidates = [c for w in s["road_way_ids"] or s["ways"] for c in lines.get(w, [])] or \
                 [c for w in s["ways"] for c in lines.get(w, [])]
    line = max(candidates, key=length)
    a, b = line[0], line[-1]
    dx, dz = metric(a, b)
    bearing = math.degrees(math.atan2(dx, dz)) % 360  # 0 = north
    mid = line[len(line) // 2] if len(line) > 2 else [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
    if len(line) == 2:
        mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]
    profile = [p for p in measure.get(sid, {}).get("measured", {}).get("profile", []) if p["top"] is not None]
    h = lambda p: round(p["top"] - p["ground"] + 0.4, 2) if p else 0.5
    mid_h = h(profile[len(profile) // 2]) if profile else 0.5
    total = length(line)
    stops.append(dict(id=label, structure=sid, name=s["name"], lon=mid[0], lat=mid[1],
                      distance_m=round(min(260, max(110, total * 1.25)), 0), heading_deg=round((bearing + 90 + turn) % 360, 1),
                      tilt_deg=args.tilt,
                      marks=[dict(n=1, lon=mid[0], lat=mid[1], h_m=mid_h if s["kind"] == "bridge" else 0.5),
                             dict(n=2, lon=a[0], lat=a[1], h_m=h(profile[0]) if profile and s["kind"] == "bridge" else 0.5),
                             dict(n=3, lon=b[0], lat=b[1], h_m=h(profile[-1]) if profile and s["kind"] == "bridge" else 0.5)]))
print(json.dumps(stops, ensure_ascii=False, indent=1))
