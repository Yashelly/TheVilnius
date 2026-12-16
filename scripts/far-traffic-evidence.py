"""Evidence for the far-traffic table (docs/FAR-TRAFFIC.md, F1): bake it once, then read only the written file back.

Writes into --out:
  far-traffic-<sha16>.bin       the table;
  city-HHMM.png                 the whole city coloured by congestion class at 02:00, 08:00, 13:00 and 17:30;
  results.json                  build time, sizes, city totals by hour, TomTom check, detectors, corridors.

The table is not kept in git (docs/evidence/far-traffic-f1/*.bin is ignored); its sha256 is in results.json and
the report, and this command rebuilds it byte for byte from the same inputs.

Usage: python scripts/far-traffic-evidence.py --atlas <street atlas dir> --base <scene dir with base-*.json>
       --out <dir> [--city vilnius]
"""

import argparse
import gzip
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness import far_traffic as ft  # noqa: E402
from harness.context import area  # noqa: E402

HOURS_DRAWN = ("02:00", "08:00", "13:00", "17:30")
COLOURS = [(64, 120, 92), (232, 196, 64), (240, 128, 40), (220, 36, 36)]
WIDTH = {"motorway": 3, "trunk": 3, "primary": 3, "secondary": 2, "tertiary": 2}
CORRIDORS = {
    "Geležinio Vilko g.": ["Geležinio Vilko g."],
    "Konstitucijos pr.": ["Konstitucijos pr."],
    "Ukmergės g.": ["Ukmergės g."],
    "Savanorių pr.": ["Savanorių pr."],
    "Kalvarijų g.": ["Kalvarijų g."],
}


def at(decoded, field, clock):
    """A field at a clock time: linear between the hourly slots (slot h is h:00)."""
    hh, mm = map(int, clock.split(":"))
    t = mm / 60
    a, b = decoded[field][hh], decoded[field][(hh + 1) % 24]
    return a * (1 - t) + b * t


def congestion_at(decoded, clock):
    hh, mm = map(int, clock.split(":"))
    if mm == 0:
        return decoded["congestion"][hh]
    ratio = at(decoded, "speedRatio", clock)
    t = decoded["header"]["classThresholds"]
    return (ratio < t[0]).astype(int) + (ratio < t[1]) + (ratio < t[2])


def link_geometry(decoded):
    """Per link: its polyline in travel order and its length (metres, from the stored simplified geometry)."""
    lines, lengths = [], []
    for s, r in zip(decoded["segment"], decoded["reverse"]):
        p = decoded["points"][s]
        p = p[::-1] if r else p
        lines.append(p)
        lengths.append(float(np.hypot(*np.diff(p, axis=0).T).sum()))
    return lines, np.array(lengths)


def water_polygons(base_dir):
    from shapely.geometry import Polygon
    base_dir = Path(base_dir)
    scene = json.loads((base_dir / "scene.json").read_text())
    base = json.loads((base_dir / scene["base"]["file"]).read_text())
    x0, z0 = base["rect"][0], base["rect"][1]
    from harness.base_layer import decode_line
    polys = []
    for cls, rings in base["water"]:
        shell = decode_line(rings[0], x0, z0)
        if len(shell) >= 3:
            polys.append(Polygon(shell, [decode_line(r, x0, z0) for r in rings[1:] if len(r) >= 6]).buffer(0))
    return polys, base["rect"]


def draw(decoded, lines, clock, rect, water, path):
    from PIL import Image, ImageDraw
    scale = 20.0  # metres per pixel
    x0, z0, x1, z1 = rect
    w, h = int((x1 - x0) / scale), int((z1 - z0) / scale)
    img = Image.new("RGB", (w, h), (24, 26, 30))
    d = ImageDraw.Draw(img)
    px = lambda p: [((x - x0) / scale, (z - z0) / scale) for x, z in p]
    for poly in water:
        for g in getattr(poly, "geoms", [poly]):
            if g.area > 2000:
                d.polygon(px(g.exterior.coords), fill=(30, 48, 70))
    cls = congestion_at(decoded, clock)
    kinds = [ft.CLASS_ORDER[k] for k in decoded["kind"]]
    order = np.lexsort((-np.array([WIDTH.get(k, 1) for k in kinds]), cls))
    for i in order:
        p = lines[i]
        if len(p) < 2:
            continue
        width = WIDTH.get(kinds[i], 1)
        colour = COLOURS[cls[i]] if cls[i] or width > 1 else (52, 70, 62)
        q = np.array(px(p))
        # Right-hand offset of 1 px, so both directions of a two-way road show.
        dxy = np.diff(q, axis=0)
        n = np.hypot(*dxy.T)[:, None]
        n[n == 0] = 1
        normal = np.c_[-dxy[:, 1], dxy[:, 0]] / n
        normal = np.vstack([normal, normal[-1:]])
        q = q - normal * (0.8 if width > 1 else 0.5)
        d.line([tuple(v) for v in q], fill=colour, width=width)
    d.rectangle([10, 10, 330, 112], fill=(16, 16, 18))
    d.text((20, 18), f"Far-traffic table F1, Tuesday {clock}", fill=(230, 230, 230))
    for k, (name, colour) in enumerate(zip(("0 free", "1 slow", "2 heavy", "3 jammed"), COLOURS)):
        d.rectangle([20, 40 + k * 17, 44, 50 + k * 17], fill=colour)
        d.text((52, 38 + k * 17), name, fill=(230, 230, 230))
    img.save(path, optimize=True)


def corridor_rows(decoded, lines, lengths, names, bridges, volume, capacity):
    groups = {k: [i for i, n in enumerate(names) if n in v] for k, v in CORRIDORS.items()}
    for name, ids in bridges.items():
        groups[f"{name} (Neris bridge)"] = ids
    rows = []
    for label, ids in groups.items():
        if not ids:
            rows.append(dict(corridor=label, missing=True))
            continue
        heads = np.array([lines[i][-1] - lines[i][0] for i in ids], float)
        weights = lengths[ids]
        # Principal axis of the corridor; a link's direction is the sign of its heading along it.
        cov = (heads * weights[:, None]).T @ heads
        axis = np.linalg.eigh(cov)[1][:, -1]
        if abs(axis[1]) > abs(axis[0]):
            axis = axis if axis[1] < 0 else -axis  # z grows south: negative z is north
            labels = ("northbound", "southbound")
        else:
            axis = axis if axis[0] > 0 else -axis
            labels = ("eastbound", "westbound")
        sign = heads @ axis >= 0
        for direction, mask in ((labels[0], sign), (labels[1], ~sign)):
            sel = np.array(ids)[mask]
            if not len(sel):
                continue
            row = dict(corridor=label, direction=direction, km=round(lengths[sel].sum() / 1000, 2), links=len(sel))
            for clock in HOURS_DRAWN:
                r = at(decoded, "speedRatio", clock)[sel]
                ratio = lengths[sel].sum() / (lengths[sel] / r).sum()
                t = decoded["header"]["classThresholds"]
                cls = congestion_at(decoded, clock)[sel]
                hh = int(clock[:2])
                vc = volume[hh][sel] / capacity[sel]
                row[clock] = dict(vc_max=round(float(vc.max()), 2), volume_max=round(float(volume[hh][sel].max())),
                                  ratio=round(float(ratio), 2), cls=int(ratio < t[0]) + int(ratio < t[1]) + int(ratio < t[2]),
                                  heavyShare=round(float(lengths[sel][cls >= 2].sum() / lengths[sel].sum()), 2))
            rows.append(row)
    return rows


def neris_bridges(table, order, water):
    """Road bridges (tertiary or higher) over the Neris: the bridge-tagged links of one name, which together cross at
    least 50 m of one water polygon of at least 0.3 km² (the Neris pieces are 0.48–1.05 km²; the Vilnia, the Vokė
    and the ponds are under 0.15 km²). A bridge is often split at a junction on its deck, so links are grouped by
    the way's name (or its id when unnamed), keeping only links within 60 m of such a polygon. Returns {name: [link positions in the file]} and their midpoints."""
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    net = table["net"]
    river = [p for p in water if p.area >= 3e5]
    position = {old: new for new, old in enumerate(order)}
    groups = {}
    for old, link in enumerate(net["links"]):
        seg = net["segments"][link["segment"]]
        if (seg["bridge"] and ft.CLASS_ORDER.index(link["kind"]) <= 4
                and any(LineString(seg["points"]).distance(p) < 60 for p in river)):
            groups.setdefault(seg["name"] or f"way {seg['way']}", []).append(old)
    found, where = {}, {}
    frame = ft.Frame(net["origin"])
    for name, ids in groups.items():
        line = unary_union([LineString(net["segments"][net["links"][i]["segment"]]["points"]) for i in ids])
        if any(line.intersection(p).length >= 50 for p in river):
            found[name] = [position[i] for i in ids]
            c = line.centroid
            where[name] = [round(c.x / frame.metres_lon + frame.lon0, 5), round(frame.lat0 - c.y / ft.METRES_LAT, 5)]
    return found, where


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--atlas", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--city", default="vilnius")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    city = area(args.city)
    far = json.loads((Path(city["_directory"]) / city["far_traffic_file"]).read_text())
    load = os.getloadavg()
    started = time.perf_counter()
    table, data, provenance = ft.build(args.atlas, city, far)
    build_seconds = time.perf_counter() - started
    sha = hashlib.sha256(data).hexdigest()
    name = f"far-traffic-{sha[:16]}.bin"
    for old in out.glob("far-traffic-*.bin"):
        old.unlink()
    (out / name).write_bytes(data)
    # Everything below reads the file back, except link names and the volumes, which the file does not carry.
    decoded = ft.decode((out / name).read_bytes())
    lines, lengths = link_geometry(decoded)
    order = table["order"]
    names = [table["net"]["segments"][table["net"]["links"][i]["segment"]]["name"] for i in order]
    water, rect = water_polygons(args.base)
    for clock in HOURS_DRAWN:
        draw(decoded, lines, clock, rect, water, out / f"city-{clock.replace(':', '')}.png")
    lanes = decoded["lanes"].astype(float)
    totals = []
    profile = json.loads((Path(args.atlas) / "scene.json").read_text())["roadTraffic"]
    volume = table["fields"]["volume"][:, order]
    for h in range(24):
        veh = float((decoded["density"][h] * lanes * lengths / 1000).sum())
        cls = decoded["congestion"][h]
        totals.append(dict(hour=h, vehicles=round(veh), queue_km=round(float((decoded["queue"][h] * lengths).sum() / 1000), 1),
                           class_km=[round(float(lengths[cls == k].sum() / 1000), 1) for k in range(4)],
                           network_ratio=round(ft.network_ratio(np.maximum(volume[h], 1e-9), lengths, np.maximum(decoded["speedRatio"][h], 1 / 255)), 3),
                           tomtom=round(ft.tomtom_target(profile, far, h), 3),
                           vkt=round(float((volume[h] * lengths).sum() / 1000))))
    major = np.array([k <= 4 for k in decoded["kind"]])
    major_km = []
    for clock in HOURS_DRAWN:
        cls = congestion_at(decoded, clock)
        major_km.append(dict(clock=clock, class_km=[round(float(lengths[major & (cls == k)].sum() / 1000), 1) for k in range(4)]))
    detectors = []
    for d in table["stats"]["detectors"]:
        pos = order.index(d["link"])
        detectors.append(dict(d, table_volume_0800=round(float(volume[8][pos])), lanes=int(lanes[pos]),
                              capacity=round(table["net"]["links"][d["link"]]["capacity"]),
                              signal=bool(decoded["signal"][pos]), ratio_0800=round(float(decoded["speedRatio"][8][pos]), 2)))
    bridges, bridge_points = neris_bridges(table, order, water)
    results = dict(
        file=name, sha256=sha, bytes=len(data), gzip_bytes=len(gzip.compress(data, 9)),
        links=len(order), segments=len(decoded["points"]), points=int(sum(len(p) for p in decoded["points"])),
        km_directed=round(float(lengths.sum() / 1000), 1),
        build_seconds=round(build_seconds, 1), load_average_before=[round(x, 2) for x in load],
        load_average_after=[round(x, 2) for x in os.getloadavg()],
        provenance=provenance, stats={k: v for k, v in table["stats"].items() if k != "detectors"},
        detectors=detectors, totals=totals, major_class_km=major_km,
        corridors=corridor_rows(decoded, lines, lengths, names, bridges, volume,
                                np.array([table["net"]["links"][i]["capacity"] for i in order], float)),
        bridges={k: dict(links=len(v), lonlat=bridge_points[k]) for k, v in bridges.items()})
    (out / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1, default=float))
    print(json.dumps({k: results[k] for k in ("file", "bytes", "gzip_bytes", "links", "build_seconds",
                                               "load_average_before", "bridges")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
