# SPDX-License-Identifier: GPL-3.0-or-later
"""Plan or measure flat roofs from a local cache of Vilnius ORT10LT exports."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import ceil, cos, floor, radians
from pathlib import Path
import sys
import time

from shapely.geometry import shape

from .panel_roofs import outline_id
from .panel_series import review
from .roof_housings import measure_housings
from .roof_imagery import CREDIT, LICENCE, SERVICE, SOURCE, load_export, pixel_outline
from .roof_measure import measure_roof


def candidates(scene):
    """Match the same input records as the panel generator, before adding any estimates."""
    protected = {m["target"] for m in scene.get("architecture", [])}
    result = {}
    for feature in scene["buildings"]["features"]:
        if feature.get("id") in protected:
            continue
        fabric = (feature.get("properties") or {}).get("fabric") or {}
        if ((fabric.get("facts") or {}).get("wall") or {}).get("value") != "panel":
            continue
        candidate, match = review(feature, register_storeys=True)
        if match:
            key = candidate["id"]
            if key in result:
                raise ValueError(f"Duplicate building ID {key}")
            result[key] = candidate
    return result


def read_scene(path):
    """Stream a baseline street atlas one district at a time, keeping only panel candidates."""
    scene = json.loads(path.read_bytes())
    lat = scene["origin"][1] if scene.get("origin") else sum(scene["bbox"][1::2])/2
    if scene.get("kind") != "street-atlas":
        return candidates(scene), lat
    features = {}
    for detail in scene["details"]:
        name = detail["scene"]
        if not name or Path(name).name != name or "/" in name or "\\" in name:
            raise ValueError("Expected a local district filename")
        raw = (path.parent / name).read_bytes()
        if sha256(raw).hexdigest() != detail["sha256"]:
            raise ValueError(f"District checksum mismatch for {name}")
        local = candidates(json.loads(raw))
        if not features.keys().isdisjoint(local):
            raise ValueError(f"Duplicate building ownership in {name}")
        features.update(local)
    return features, lat


def _bounds(feature):
    west, south, east, north = shape(feature["geometry"]).bounds
    # Leave space for the building's apparent lean in the photograph.
    pad = (16 + 6 * feature["properties"]["floors"] + 12) * .2
    dx = pad / (111320 * cos(radians((north + south) / 2)))
    dy = pad / 111132
    return west - dx, south - dy, east + dx, north + dy


def _square(group):
    west = min(v[0] for v in group.values())
    south = min(v[1] for v in group.values())
    east = max(v[2] for v in group.values())
    north = max(v[3] for v in group.values())
    lon, lat = round((west + east) / 2, 8), round((south + north) / 2, 8)
    width = (east - west) * 111320 * cos(radians(lat))
    return lon, lat, ceil(max(width, (north - south) * 111320) * 5) + 4


def _requests(group):
    lon, lat, size = _square(group)
    if size > 3000 and len(group) > 1:
        # Keep whole roofs even when a pair of long blocks spans the cell edges.
        keys = sorted(group, key=lambda k: (group[k][0], group[k][1], k))
        for half in (keys[:len(keys)//2], keys[len(keys)//2:]):
            yield from _requests({key: group[key] for key in half})
        return
    token = sha256(f"{lon:.8f},{lat:.8f},{size}".encode()).hexdigest()[:20]
    yield dict(key="ort-" + token, lon=lon, lat=lat, size=size, ids=sorted(group))


def plan(features, references=()):
    """Keep assignment independent of cache state, file order and interrupted batches."""
    remaining = {key: _bounds(f) for key, f in features.items()}
    tasks = []
    for path in references:
        receipt = json.loads(path.read_bytes())
        lon, lat, size = (receipt[k] for k in ("lon", "lat", "size"))
        dx = size * .1 / (111320 * cos(radians(lat)))
        dy = size * .1 / 111320
        # Existing imagery can cover a roof without the full planning margin.
        # measure_roof checks the aligned contour against all four image edges.
        ids = []
        for key in sorted(remaining):
            w, s, e, n = shape(features[key]["geometry"]).bounds
            if lon - dx < w and lon + dx > e and lat - dy < s and lat + dy > n:
                ids.append(key)
        if ids:
            tasks.append(dict(key=path.stem, lon=lon, lat=lat, size=size, ids=ids, folder=path.parent))
            for key in ids:
                del remaining[key]
    cells = defaultdict(dict)
    for key, (w, s, e, n) in remaining.items():
        cell = (floor(((w+e)/2 - 25.255) * 64320 / 370), floor(((s+n)/2 - 54.7) * 111132 / 370))
        cells[cell][key] = w, s, e, n
    tasks.extend(sorted((job for cell in cells.values() for job in _requests(cell)),
                        key=lambda r: (-len(r["ids"]), r["key"])))
    if len({r["key"] for r in tasks}) != len(tasks):
        raise ValueError("Duplicate export keys")
    return tasks


def scan(features, tasks, cache, origin_lat, fetch_limit=0):
    if type(fetch_limit) is not int or fetch_limit < 0:
        raise ValueError("Expected a non-negative export limit")
    report = dict(schema=1, origin_lat=origin_lat, source=SOURCE, credit=CREDIT,
                  service=SERVICE, licence=LICENCE, exports={}, buildings={})
    attempts = failures = 0
    for task in tasks:
        key, size = task["key"], task["size"]
        folder = task.get("folder", cache)
        missing = not any((folder / (key + suffix)).exists() for suffix in (".json", ".png"))
        fetch = missing and "folder" not in task and attempts < fetch_limit and failures < 3
        reason = None
        if size > 3000:
            reason = "Footprint exceeds export size"
        elif missing and not fetch:
            reason = "No cached export"
        else:
            if fetch:
                if attempts:
                    time.sleep(.5)
                attempts += 1
                print(f"Export {attempts}/{fetch_limit} {key} {len(task['ids'])} roofs", file=sys.stderr, flush=True)
            try:
                meta, rgb = load_export(folder, key, task["lon"], task["lat"], size, fetch=fetch)
            except (OSError, ValueError) as exc:
                if not fetch:
                    raise
                print(f"{key}: {exc}", file=sys.stderr, flush=True)
                failures += 1
                reason = "Export failed"
            else:
                failures = 0
                report["exports"][key] = meta
        for building_id in task["ids"]:
            f = features[building_id]
            props = f["properties"]
            if reason:
                row = dict(status="missing", reason=reason)
            else:
                pixels = pixel_outline(f["geometry"], meta)
                row = measure_roof(f, pixels, rgb, origin_lat=origin_lat)
                if row["status"] == "accepted":
                    housings = measure_housings(f, pixels, rgb, row, origin_lat=origin_lat)
                    if housings:
                        row["housings"] = housings
            report["buildings"][building_id] = dict(row, area=key, outline=outline_id(f["geometry"]),
                                                    floors=props["floors"], year=props.get("year_built"),
                                                    height_m=props.get("height_m"))
    rows = report["buildings"].values()
    report["counts"] = dict(Counter(r["status"] for r in rows), layouts=sum(bool(r.get("fixtures")) for r in rows),
                            units=sum(len(r.get("fixtures", [])) for r in rows), exports=len(report["exports"]),
                            muted_lids=sum(len(r.get("muted_lids", [])) for r in rows),
                            housing_roofs=sum(bool(r.get("housings")) for r in rows),
                            housings=sum(len(r.get("housings", [])) for r in rows))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scene", type=Path, help="Baseline street atlas or untiled district before panel details")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--reference", type=Path, action="append", default=[], help="Existing export receipt, in priority order")
    parser.add_argument("--fetch-limit", type=int, default=0, help="Maximum new exports in this run. Offline by default.")
    parser.add_argument("--output", type=Path, help="Write a new survey file. Without this flag only print the plan.")
    args = parser.parse_args()
    if args.fetch_limit < 0 or (args.fetch_limit and not args.output):
        parser.error("A positive fetch limit requires --output and a negative limit is invalid")
    if args.output and args.output.exists():
        parser.error("Use a new survey path to preserve the previous results")
    features, lat = read_scene(args.scene)
    if not features:
        parser.error("No eligible panel buildings. Use an atlas or district before applying panel details.")
    tasks = plan(features, args.reference)
    pending = [r for r in tasks if "folder" not in r and not (args.cache / (r["key"] + ".json")).exists()]
    print(json.dumps(dict(roofs=len(features), squares=len(tasks), pending=len(pending),
                          megapixels=round(sum(r["size"]**2 for r in pending)/1e6, 1))), flush=True)
    if not args.output:
        return
    report = scan(features, tasks, args.cache, lat, args.fetch_limit)
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(report, output, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))
    print(json.dumps(report["counts"]))


if __name__ == "__main__":
    main()
