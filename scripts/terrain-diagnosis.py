"""Why the ground has no cutting where a crossed way fails its clearance under a bridge (follow-up 3).

For every failing crossing of a check-structures.mjs measurement (clearance flags) this reports:
  scene      the district lattice the city tile terrain takes there (lidar before Skadi, then scene index), its source
  lattice    the tile terrain at the crossing and at the bridge ends (from the measurement: drawn street - 0.62 m)
  source     the 2 m classified-ground grid of the municipal lidar (cached municipal-surface-v1-<bbox>.npz) at the
             crossing, at the bridge ends, and along the crossed way 25-60 m beyond the crossing on both sides
             (its grade outside the bridge), with the number of ground returns in the crossing's 2 m cell
and a class:
  lattice-lost      the 2 m grid has the separation (>= 3 m below the abutments) that the ~10 m lattice lost
  deck-as-ground    no separation in the 2 m grid and the crossing cell has ground returns (a deck or fill classified
                    as ground, or a real at-grade crossing under a raised deck)
  gap-filled        no separation and no ground return in the crossing cell (interpolated under the deck)
  no-lidar          the winning lattice is not lidar (Skadi fallback, about 30 m)
  flat-both-sides   the crossed way's grade outside the bridge is within 1 m of the crossing and of the abutments:
                    neither a cutting nor an embankment exists on the ground; the deck is lifted only by ramps or stairs
  .venv/bin/python scripts/terrain-diagnosis.py --measure measure.json --bundle <tiles> > terrain-diagnosis.json
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.ndimage import map_coordinates

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.context import DEFAULT_CACHE  # noqa: E402

PROJECT = Transformer.from_crs(4326, 3346, always_xy=True)
parser = argparse.ArgumentParser()
parser.add_argument("--measure", required=True)
parser.add_argument("--bundle", required=True)
parser.add_argument("--cache", default=str(DEFAULT_CACHE))
args = parser.parse_args()

measure = json.loads(Path(args.measure).read_text())
inventory = {r["id"]: r for r in json.loads((ROOT / "docs/evidence/bridges-tunnels/structures.json").read_text())["structures"]}
manifest = json.loads((Path(args.bundle) / "scene.json").read_text())
lattices = manifest["terrain"]["lattices"]
configs = {}
for l in lattices:
    path = ROOT / "configs" / f"{l['scene']}.json"
    configs[l["scene"]] = json.loads(path.read_text()) if path.exists() else {}
source_of = lambda scene: "skadi" if configs.get(scene, {}).get("terrain_source") == "skadi" else "lidar"
ordered = sorted(lattices, key=lambda l: (0 if source_of(l["scene"]) == "lidar" else 1, l["index"]))
grids = {}


def grid(scene):
    if scene not in grids:
        bbox = configs[scene].get("bbox")
        path = Path(args.cache) / ("municipal-surface-v1-" + "-".join(map(str, bbox)) + ".npz") if bbox else None
        if path and path.exists():
            with np.load(path) as d:
                grids[scene] = {k: d[k] for k in ("ground", "ground_count", "gaps", "west_east", "north_south")}
        else:
            grids[scene] = None
    return grids[scene]


def sample(g, lon, lat, key="ground"):
    x, y = PROJECT.transform(lon, lat)
    r = (y - g["north_south"][0]) / (g["north_south"][1] - g["north_south"][0])
    c = (x - g["west_east"][0]) / (g["west_east"][1] - g["west_east"][0])
    if key == "ground_count":
        return int(g[key][int(round(r)), int(round(c))]) if 0 <= round(r) < g[key].shape[0] and 0 <= round(c) < g[key].shape[1] else None
    return float(map_coordinates(g[key], [[r], [c]], order=1, mode="nearest")[0])


def scene_at(lon, lat):
    for l in ordered:
        w, s, e, n = l["bbox"]
        if w <= lon <= e and s <= lat <= n:
            return l["scene"]
    return None


# Geography of the bundle: crossed ways and bridge ways by OSM id.
lines = {}
for entry in manifest["tiles"]:
    for f in json.loads((Path(args.bundle) / entry["file"]).read_text()).get("geography", []):
        if f["geometry"]["type"] == "LineString" and f["id"].startswith("osm-way-"):
            lines.setdefault(int(f["id"].split("-")[2]), f["geometry"]["coordinates"])


def metric(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    return (b[0] - a[0]) * 111320 * math.cos(lat), (b[1] - a[1]) * 111132


def along_beyond(coords, at, near, far):
    """Points of the polyline at distances near..far (m) from `at`, on each side."""
    pts = []
    for a, b in zip(coords, coords[1:]):
        dx, dy = metric(a, b)
        length = math.hypot(dx, dy)
        for k in range(0, int(length) + 1, 2):
            p = (a[0] + (b[0] - a[0]) * k / max(length, 1e-6), a[1] + (b[1] - a[1]) * k / max(length, 1e-6))
            d = math.hypot(*metric(at, p))
            if near <= d <= far:
                pts.append(p)
    return pts


rows = []
for r in measure["results"]:
    for c in r["measured"].get("clearance", []):
        if c["kind"] == "water" or not (c["through"] or (c["kind"] == "road" and c["clearance_m"] < 4.5)):
            continue
        lon, lat = c["lonlat"]
        scene = scene_at(lon, lat)
        way = int(c["crossed"].split("way ")[-1].rstrip(")"))
        ends = [p for w in inventory[r["id"]]["ways"] if w in lines for p in (lines[w][0], lines[w][-1])]
        row = dict(structure=r["id"], name=r["name"], crossed=c["crossed"], kind=c["kind"], lonlat=c["lonlat"],
                   clearance_m=c["clearance_m"], scene=scene, scene_source=source_of(scene) if scene else None,
                   lattice_crossing=round(c["crossed_y"] - 0.62, 2), lattice_abutment_min=c["abutment_ground_min"],
                   lattice_separation_m=round(c["abutment_ground_min"] - (c["crossed_y"] - 0.62), 2))
        g = grid(scene) if scene and source_of(scene) == "lidar" else None
        if g is None:
            # Any lidar grid covering the point (another district), for what the best cached source says.
            for l in ordered:
                w, s, e, n = l["bbox"]
                if source_of(l["scene"]) == "lidar" and w <= lon <= e and s <= lat <= n and grid(l["scene"]) is not None:
                    g = grid(l["scene"]); row["source_scene"] = l["scene"]; break
        if g is not None:
            here = sample(g, lon, lat)
            abut = [sample(g, *p) for p in ends] or [here]
            outside = [sample(g, *p) for p in along_beyond(lines.get(way, []), (lon, lat), 25, 60)]
            row.update(source_crossing=round(here, 2), source_abutment_min=round(min(abut), 2),
                       source_separation_m=round(min(abut) - here, 2), returns_in_cell=sample(g, lon, lat, "ground_count"),
                       gap_m=round(sample(g, lon, lat, "gaps"), 1),
                       crossed_grade_outside=round(float(np.median(outside)), 2) if outside else None)
            if row["source_separation_m"] >= 3 and row["lattice_separation_m"] < 1.5:
                cls = "lattice-lost"
            elif outside and abs(row["crossed_grade_outside"] - here) < 1 and abs(min(abut) - here) < 1.5:
                cls = "flat-both-sides"
            elif row["returns_in_cell"]:
                cls = "deck-as-ground"
            else:
                cls = "gap-filled"
            if outside:
                row["real_separation_m"] = round(min(abut) - min(here, row["crossed_grade_outside"]), 2)
        else:
            cls = "no-lidar"
        row["class"] = cls
        rows.append(row)
from collections import Counter
by_structure = {}
for row in rows:
    by_structure.setdefault(row["structure"], Counter())[row["class"]] += 1
summary = dict(crossings=len(rows), structures=len(by_structure), crossings_by_class=dict(Counter(r["class"] for r in rows)),
               structures_by_main_class=dict(Counter(c.most_common(1)[0][0] for c in by_structure.values())),
               scenes_by_source=dict(Counter(r["scene_source"] for r in rows)))
print(json.dumps(dict(summary=summary, crossings=rows), ensure_ascii=False, indent=1))
