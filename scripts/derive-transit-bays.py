"""Deterministically certify terminal side-bay metre ranges from explicit street evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

BUS_WIDTH_M = 2.55
BUS_LENGTH_M = 12.0
LANE_OFFSET_M = 1.75
BAY_OFFSET_M = 2.8
SAFETY_GAP_M = 0.5
MIN_FULL_DRAWN_WIDTH_M = 2 * (LANE_OFFSET_M + BAY_OFFSET_M + BUS_WIDTH_M / 2 + SAFETY_GAP_M)


def certified_ranges(transit: dict, evidence: dict) -> dict:
    """Return conservative center-metre ranges for terminal approaches.

    Evidence rows are explicit street-space audit records: shapeId, fromM, toM,
    drawnWidthM, widthStatus, lanes, and streetSpaceClearanceM. Estimated width
    is never accepted. `streetSpaceClearanceM` is measured free width beyond the
    normal running body to the edge of the drawn carriageway, excluding cycle lanes.
    """
    terminal_ends: dict[str, list[float]] = {}
    import math
    for pattern in transit.get("patterns", []):
        matches = pattern.get("matches", [])
        if matches and matches[-1] and pattern.get("stops"):
            terminal_ends.setdefault(pattern.get("shape"), []).append(float(matches[-1][0]))
    out: dict[str, list[list[float]]] = {}
    for shape_id in sorted(x for x in terminal_ends if x in transit.get("shapes", {})):
        shape = transit["shapes"][shape_id]
        total = float(shape[-1][2]) if shape else 0.0
        ranges = []
        for row in evidence.get("segments", []):
            if row.get("shapeId") != shape_id:
                continue
            try:
                start, end = float(row["fromM"]), float(row["toM"])
                width, clearance = float(row["drawnWidthM"]), float(row["streetSpaceClearanceM"])
                lanes = int(row["lanes"])
            except (KeyError, TypeError, ValueError):
                continue
            if (not all(map(math.isfinite, (start, end, width, clearance))) or row.get("widthStatus") not in {"observed", "derived"} or lanes < 2 or
                    width < MIN_FULL_DRAWN_WIDTH_M or clearance < BAY_OFFSET_M + SAFETY_GAP_M or
                    start < 0 or end <= start or end > total):
                continue
            # Limit certification to the last 150 m before an arrival terminal.
            # This matches transit-follow's layover room and cannot certify a
            # through-route section farther up the shape.
            for terminal_m in terminal_ends[shape_id]:
                a = max(0.0, start + BUS_LENGTH_M / 2 + SAFETY_GAP_M, terminal_m - 150.0)
                b = min(total, end - BUS_LENGTH_M / 2 - SAFETY_GAP_M, terminal_m)
                if b > a:
                    ranges.append([math.ceil(a*10)/10, math.floor(b*10)/10, BUS_LENGTH_M])
        ranges.sort()
        merged = []
        for row in ranges:
            if merged and row[0] <= merged[-1][1]:
                merged[-1][1] = round(max(merged[-1][1], row[1]), 1)
            else:
                merged.append(row)
        if merged:
            out[shape_id] = merged
    return out


def terminal_spaces(transit, roads, crossings, xy):
    """Estimate queue centres on an approach or its parallel same-direction lane."""
    from bisect import bisect_right
    from math import hypot
    from shapely import LineString, Point, STRtree, union_all

    axes = STRtree([r[0] for r in roads])
    paved = [line.buffer(width/2, cap_style="flat") for line, width, _ in roads]
    excluded = STRtree(crossings)

    def supports(line, centre, dx, dy):
        if line.distance(centre) > .3:
            return False
        pos = line.project(centre)
        a, b = line.interpolate(max(0, pos-2)), line.interpolate(pos+2)
        return (b.x-a.x)*dx + (b.y-a.y)*dy > .992*a.distance(b)

    approaches = {}
    for key, pattern in enumerate(transit["patterns"]):
        if not pattern.get("matches") or not pattern["matches"][-1]:
            continue
        shape = transit["shapes"][pattern["shape"]]
        last = pattern["matches"][-1][0]
        prior = max((pt[0] for pt in pattern["matches"][:-1] if pt), default=0)
        metres = [p[2] for p in shape]

        def at(m):
            i = min(len(shape)-1, max(1, bisect_right(metres, m)))
            a, b = shape[i-1:i+1]
            t = (m-a[2])/(b[2]-a[2] or 1)
            return xy([a[k]+t*(b[k]-a[k]) for k in (0, 1)])

        spaces = []
        for back in range(12, 321, 4):
            m = round(last-back, 2)
            if m < prior+14:
                break
            x, y = at(m)
            nearby = axes.query(Point(x, y), predicate="dwithin", distance=.3)
            if not len(nearby):
                continue
            # Match the game's smoothed normal over +/-3 m. Reject curves so
            # the hinged rear also remains within the tested straight rectangle.
            a, b = at(m-3), at(m+3)
            span = hypot(b[0]-a[0], b[1]-a[1])
            if span < 5.85:
                continue
            dx, dy = (b[0]-a[0])/span, (b[1]-a[1])/span
            # Prefer a separate parallel queue. Otherwise stay in the arrival
            # lane, centred on very narrow single-lane links.
            for side in (-1.55, 1.55, 0):
                def eligible(i):
                    _, width, parallel = roads[i]
                    if side < 0:
                        return parallel
                    return width >= 6.05 if side else width < 6.05
                if not any(eligible(i) and supports(roads[i][0], Point(x,y), dx, dy) for i in nearby):
                    continue
                for length in (18, 12):
                    h = length/2+.5
                    if any(hypot(px-x-dx*d, py-y-dy*d) > .16 for d in (-h,-4,4,h)
                           for px,py in [at(m+d)]):
                        continue
                    ends = [(x+dx*d-dy*side, y+dy*d+dx*side) for d in (-h,h)]
                    body = LineString(ends).buffer(BUS_WIDTH_M/2+.24, cap_style="flat")
                    if len(excluded.query(body, predicate="dwithin", distance=2)):
                        continue
                    pieces = [paved[i] for i in axes.query(body.buffer(4)) if eligible(i) and
                              supports(roads[i][0], roads[i][0].interpolate(
                                  roads[i][0].project(Point(x,y))), dx, dy)]
                    if pieces and union_all(pieces).covers(body):
                        spaces.append([m, length, side])
                        break
        if spaces:
            approaches[str(key)] = sorted(spaces, key=lambda row: row[2] >= 0)
    return {"approaches": approaches}


def queue_roads(features, xy, roads, crossings):
    from shapely import LineString, Point
    for f in features:
        p, geom = f["properties"], f["geometry"]
        if p.get("bridge") or p.get("tunnel") or p.get("layer") not in (0, "0", None):
            continue
        if p.get("kind") == "crossing":
            if geom["type"] == "Point":
                crossings.append(Point(xy(geom["coordinates"])))
            elif geom["type"] == "LineString":
                crossings.append(LineString([xy(pt) for pt in geom["coordinates"]]))
            continue
        directions = p.get("motorDirections")
        if (p.get("kind") != "road" or geom["type"] != "LineString" or
                (p.get("width") or 0) < 3.2 or p.get("highway") in {"motorway", "trunk"}
                or "lane" in (p.get("cycleway") or {}).values()):
            continue
        axis = LineString([xy(pt) for pt in geom["coordinates"]])
        width = p["width"]
        one_way = directions in ([True, False], [False, True])
        parallel = one_way and width >= 6.4 and int(p.get("lanes") or 0) >= 2
        if not one_way and width < 6.05 and p.get("highway") != "service":
            continue
        if directions != [False, True]:
            roads.append((axis, width, parallel))
        if directions != [True, False]:
            roads.append((axis.reverse(), width, parallel))


def route_section(line, pair, xy):
    from shapely import Point
    if len(pair) != 2:
        return None
    a, b = [Point(xy(p)) for p in pair]
    if max(line.distance(a), line.distance(b)) > .6:
        return None
    start, end = line.project(a), line.project(b)
    return (start, end) if start < end else None


def loop_paths(points, spec, roads, xy):
    """Offer an internal detour only where the entire splice follows its own wired ways."""
    from math import dist
    from shapely import LineString, union_all
    yield points, spec.get("waitingSection")
    if not spec.get("sidings"):
        return
    line = LineString([xy(pt) for pt in points])
    for siding in spec["sidings"]:
        via = siding["via"]
        section = route_section(line, [via[0], via[-1]], xy)
        if not section:
            continue
        tracks = union_all([axis.buffer(.25) for axis, _, way in roads if way in siding["ways"]])
        if not tracks.covers(LineString([xy(pt) for pt in via])):
            continue
        before, after = [], []
        m = 0
        for i, pt in enumerate(points):
            if i:
                m += dist(xy(points[i-1]), xy(pt))
            if m < section[0]-.1:
                before.append(pt)
            if m > section[1]+.1:
                after.append(pt)
        yield before + via + after, siding["waitingSection"]


def access_limits(line, corridor, links, spec):
    """Match the two ends of a service loop against wired street geometry.

    The centreline of each street portion must follow a mapped direction.
    A clipped or stitched piece without an ID needs explicit name approval.
    Neither a road surface nor a crossing can become a waiting site here.
    """
    from math import ceil

    allowed = [axis for axis, way, name in links
               if way in spec["accessWays"] or (way is None and name in spec.get("unnumberedAccess", []))]
    if not allowed or corridor.is_empty:
        return None
    samples = ceil(line.length)
    entry, exit_start = None, None
    for i in range(samples+1):
        m = i*line.length/samples
        centre = line.interpolate(m)
        if corridor.covers(centre):
            if exit_start is not None:
                return None
            if entry is None:
                entry = m
            continue
        a, b = line.interpolate(max(0, m-.5)), line.interpolate(m+.5)
        if not any(axis.distance(centre) <= .5 and axis.project(b) > axis.project(a)
                   for axis in allowed):
            return None
        if entry is not None and exit_start is None:
            exit_start = m
    if entry is None or exit_start is None or exit_start-entry < 30:
        return None
    return [round(entry, 2), round(exit_start, 2)]


def terminal_loops(transit, config, roads, crossings, xy, links=()):
    """Match reviewed pairs of stops to their own continuous timetable turnaround.

    Require a common timetable vertex. Allow reviewed public approach links
    for transit only. Both parked halves must fit the service road surface.
    """
    from math import atan2, cos, sin, hypot
    from shapely import LineString, STRtree, union_all

    if not config:
        return {}
    allowed = {(str(row["arrival"]), str(row["departure"])): row for row in config}
    blocks = {}
    for trip in transit["trips"]:
        if len(trip) > 6 and trip[6] is not None:
            blocks.setdefault(trip[6], []).append(trip)
    pairs = set()
    for trips in blocks.values():
        trips.sort(key=lambda t: (t[5][0], t[0]))
        pairs.update((a[4], b[4]) for a, b in zip(trips, trips[1:]) if a[2] == b[2])
    loops = {}
    excluded = STRtree(crossings)

    def cut(shape, metre):
        for a,b in zip(shape, shape[1:]):
            if b[2] >= metre and b[2] > a[2]:
                f = (metre-a[2])/(b[2]-a[2])
                return [a[i]+f*(b[i]-a[i]) for i in (0,1)]
        return shape[-1][:2]

    for i, j in sorted(pairs):
        a,b = transit["patterns"][i], transit["patterns"][j]
        spec = allowed.get((str(a["stops"][-1]), str(b["stops"][0])))
        if not spec or not a["matches"][-1] or not b["matches"][0]:
            continue
        inbound, outbound = transit["shapes"][a["shape"]], transit["shapes"][b["shape"]]
        if inbound[-1][:2] != outbound[0][:2]:
            continue
        last, first = a["matches"][-1][0], b["matches"][0][0]
        points = [cut(inbound,last), *[p[:2] for p in inbound if p[2]>last],
                  *[p[:2] for p in outbound if p[2]<first], cut(outbound,first)]
        approved = set(spec["serviceWays"])
        for siding in spec.get("sidings", []):
            approved.update(siding["ways"])
        corridor = union_all([axis.buffer(width/2) for axis,width,way in roads if way in approved])
        variants = []
        for route, waiting in loop_paths(points, spec, roads, xy):
            path = [[*route[0],0]]
            for pt in route[1:]:
                step = hypot(*(x-y for x,y in zip(xy(path[-1]),xy(pt))))
                if step > .02:
                    path.append([*pt,round(path[-1][2]+step,4)])
            if len(path) < 3:
                continue
            line = LineString([xy(pt) for pt in path])
            access = None
            if spec.get("accessWays"):
                access = access_limits(line, corridor, links, spec)
                if not access:
                    continue
            elif not corridor.covers(line):
                continue

            section = route_section(line, waiting, xy) if waiting else None
            if waiting and not section:
                continue

            def heading(m):
                p, q = line.interpolate(m), line.interpolate(m+.01)
                return atan2(q.y-p.y, q.x-p.x)

            spaces = []
            for m in range(int(line.length)-22, 23, -2):
                if access and not access[0]+12 <= m <= access[1]-12:
                    continue
                if section and not section[0]+11 <= m <= section[1]-11:
                    continue
                centre, yaw = line.interpolate(m), heading(m)
                for length in (18, 12):
                    pivot = -.045*length
                    hinge = (centre.x+pivot*cos(yaw), centre.y+pivot*sin(yaw))
                    rear = heading(m-length*.45) if length == 18 else yaw
                    valid = True
                    for direction, extent in ((yaw,length/2-pivot),(rear,-length/2-pivot)):
                        end = (hinge[0]+extent*cos(direction),hinge[1]+extent*sin(direction))
                        body = LineString([hinge,end]).buffer(BUS_WIDTH_M/2+.10, cap_style="flat")
                        if not corridor.covers(body) or len(excluded.query(body,predicate="dwithin",distance=2)):
                            valid = False
                            break
                    if valid:
                        # A rigid body cannot use a bend simply because an
                        # articulated vehicle fits it. Certify the lengths separately.
                        spaces.append([m,length])
            if spaces:
                variant = {"path":path,"spaces":spaces}
                if access:
                    variant["access"] = access
                variants.append(variant)
        if variants:
            loops[f"{i}:{j}"] = variants[0]
            if len(variants) > 1:
                variants[0]["alternatives"] = variants[1:]
    return loops


def road_evidence(transit, root, atlas=None, loops=None):
    """Test the entire swept rectangle against one mapped road, never a union across a junction."""
    import math
    import sys
    from shapely import LineString, STRtree
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from harness.street_space import street_properties

    scene = json.loads((root / "scene.json").read_bytes())
    lon, lat = scene["origin"]
    mx = 111320 * math.cos(math.radians(lat))
    def xy(p):
        return ((p[0] - lon) * mx, (lat - p[1]) * 111132)

    surfaces, attributes, narrow, offsets = [], [], [], []
    roads, crossings, services, links = [], [], [], []
    drawn = set()
    for tile in scene["tiles"]:
        features = json.loads((root / tile["file"]).read_bytes())["geography"]
        queue_roads(features, xy, roads, crossings)
        drawn.update(f["properties"].get("osmId") for f in features if f["properties"].get("kind") == "road")
        for feature in features:
            p, geom = feature["properties"], feature["geometry"]
            width = p.get("width") or 0
            if (loops and p.get("kind") == "road" and p.get("highway") not in {None, "service", "motorway", "trunk"}
                    and geom["type"] == "LineString" and p.get("trolleyWire") and width >= 6.4
                    and not p.get("bridge") and not p.get("tunnel") and p.get("layer") in (0, "0", None)
                    and "lane" not in (p.get("cycleway") or {}).values()):
                axis = LineString([xy(pt) for pt in geom["coordinates"]])
                for enabled, oriented in zip(p.get("motorDirections") or [], (axis, axis.reverse())):
                    if enabled:
                        links.append((oriented, p.get("osmId"), p.get("name")))
            if (loops and p.get("kind") == "road" and p.get("highway") == "service"
                    and geom["type"] == "LineString" and p.get("trolleyWire")
                    and not p.get("bridge") and not p.get("tunnel") and p.get("layer") in (0, "0", None)):
                services.append((LineString([xy(pt) for pt in geom["coordinates"]]), width, p.get("osmId")))
            if (p.get("kind") == "road" and geom["type"] == "LineString" and 0 < width < 6.05 and
                    not p.get("bridge") and not p.get("tunnel") and p.get("layer") in (0, "0", None)):
                narrow.append(LineString([xy(pt) for pt in geom["coordinates"]]).buffer(.45))
                offsets.append(max(0., round(width/2 - BUS_WIDTH_M/2 - .45, 2)))
            if (p.get("kind") != "road" or geom["type"] != "LineString" or not p.get("lanes") or
                    not p.get("highway") or p.get("bridge") or p.get("tunnel") or p.get("layer") not in (0, "0", None) or
                    "lane" in (p.get("cycleway") or {}).values() or p.get("highway") in {"motorway", "trunk"}):
                continue
            cross = street_properties({"highway": p["highway"], "lanes": str(p["lanes"])})
            width = min(cross["width"], p.get("width") or 0)
            if width < MIN_FULL_DRAWN_WIDTH_M or cross["widthStatus"] != "derived":
                continue
            line = LineString([xy(pt) for pt in geom["coordinates"]])
            surfaces.append(line.buffer(width / 2, cap_style="flat"))
            attributes.append({"way": p.get("osmId"), "drawnWidthM": width, "widthStatus": "derived",
                               "streetSpaceClearanceM": width/2 - LANE_OFFSET_M - BUS_WIDTH_M/2,
                               "lanes": cross["lanes"]})
    # Away from detailed areas the street atlas supplies the mapped lanes.
    # Never use the atlas to widen a road already represented in the detail.
    if atlas is not None:
        for tile in json.loads((atlas / "scene.json").read_bytes())["tiles"]:
            payload = (atlas / tile["file"]).read_bytes()
            if hashlib.sha256(payload).hexdigest() != tile["sha256"]:
                raise ValueError("Stale street atlas tile")
            queue_roads((f for f in json.loads(payload) if f["properties"].get("kind") == "crossing"
                         or f["properties"].get("osmId") not in drawn), xy, roads, crossings)
    tree, rows = STRtree(surfaces), []
    for key, terminal in sorted({(p["shape"], p["matches"][-1][0]) for p in transit["patterns"]
                                 if p.get("matches") and p["matches"][-1]}):
        points = transit["shapes"][key]
        for a, b in zip(points, points[1:]):
            if b[2] < terminal-150 or a[2] > terminal or b[2]-a[2] < BUS_LENGTH_M+1:
                continue
            # Only straight runs. Leave room for the body's overhang and the smoothed offset at corners.
            line = LineString([xy(a), xy(b)])
            if abs(line.length - (b[2]-a[2])) > .02*line.length or line.length < 13:
                continue
            swept = line.offset_curve(LANE_OFFSET_M+BAY_OFFSET_M).buffer(BUS_WIDTH_M/2+SAFETY_GAP_M, cap_style="flat")
            for ix in sorted(tree.query(swept, predicate="covered_by")):
                rows.append(dict(attributes[ix], shapeId=key, fromM=a[2], toM=b[2]))
                break
    # Narrow service loops cannot accommodate the usual right-hand offset. Use only a
    # centreline match over an entire segment. The 45 cm allowance covers the match error.
    sparse = STRtree(narrow)
    limits = {}
    for key, points in transit["shapes"].items():
        spans = []
        for a, b in zip(points, points[1:]):
            if b[2]-a[2]<1:
                continue
            hits = sparse.query(LineString([xy(a), xy(b)]), predicate="covered_by")
            if not len(hits):
                continue
            side = min(offsets[i] for i in hits)
            if spans and spans[-1][1] == a[2] and spans[-1][2] == side:
                spans[-1][1] = b[2]
            else:
                spans.append([a[2], b[2], side])
        if spans:
            limits[key] = spans
    spaces = terminal_spaces(transit, roads, crossings, xy)
    if loops:
        spaces["loops"] = terminal_loops(transit, loops, services, crossings, xy, links)
        spaces["noWait"] = {str(rule["arrival"]): rule["noWaitBounds"] for rule in loops
                            if rule.get("noWaitBounds")}
    return {"segments": rows, "laneOffsets": limits, "terminalSpaces": spaces}


def derive(transit_path: Path, evidence_path: Path, atlas=None, loops=None) -> dict:
    raw = transit_path.read_bytes()
    transit = json.loads(raw)
    evidence = road_evidence(transit, evidence_path, atlas, loops) if evidence_path.is_dir() else json.loads(evidence_path.read_text())
    result = {"transitSha256": hashlib.sha256(raw).hexdigest(),
              "terminalBays": certified_ranges(transit, evidence), "laneOffsets": evidence.get("laneOffsets", {})}
    if evidence_path.is_dir():
        result["sceneSha256"] = hashlib.sha256((evidence_path/"scene.json").read_bytes()).hexdigest()
        result["terminalSpaces"] = evidence["terminalSpaces"]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transit", type=Path)
    parser.add_argument("street_evidence", type=Path, help="tiled scene directory or explicit audited street-space JSON")
    parser.add_argument("--loops", type=Path, help="reviewed stop pairs and service ways")
    parser.add_argument("--atlas", type=Path, help="optional street atlas outside detailed areas")
    parser.add_argument("--out", type=Path, help="write JSON here; stdout otherwise")
    args = parser.parse_args()
    result = json.dumps(derive(args.transit, args.street_evidence, args.atlas, json.loads(args.loops.read_bytes()) if args.loops else None), sort_keys=True, separators=(",", ":")) + "\n"
    if args.out:
        args.out.write_text(result)
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
