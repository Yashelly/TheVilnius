# SPDX-License-Identifier: GPL-3.0-or-later
"""Place panel doors on the final exterior, in the same metre frame as the renderer."""

from math import cos, dist, radians
import re

from shapely.geometry import LineString, Point, shape


def _fronts(ring):
    """Match the renderer's 2 cm collinearity and cumulative drift checks."""
    corners = []
    for i, (x, y) in enumerate(ring):
        a, c = ring[i - 1], ring[(i + 1) % len(ring)]
        ax, ay = x - a[0], y - a[1]
        bx, by = c[0] - x, c[1] - y
        if ax * bx + ay * by <= 0 or abs(ax * by - ay * bx) > .02 * dist(a, c):
            corners.append(i)
    if len(corners) < 3:
        return []
    walls = []
    wrapped = ring + ring[:corners[0] + 1]
    for start, end in zip(corners, corners[1:] + [corners[0] + len(ring)]):
        run = wrapped[start:end + 1]
        front = LineString([run[0], run[-1]])
        if len(run) == 2:
            walls.append(front)
            continue
        offsets = [front.project(Point(p)) for p in run]
        if (all(a < b for a, b in zip(offsets, offsets[1:]))
                and all(front.distance(Point(p)) <= .02 for p in run[1:-1])):
            walls.append(front)
        else:
            walls.extend(LineString([a, b]) for a, b in zip(run, run[1:]))
    return walls


def _outward(wall, ccw):
    (x, y), (u, v) = wall.coords
    sign = 1 if ccw else -1
    return sign * (v - y) / wall.length, sign * (x - u) / wall.length


def _locate(walls, point, ccw, approach_from, *, mapped):
    """Prefer a direct fit. At a corner, look for a perpendicular external path."""
    matches, offsets = [], []
    for wall in walls:
        if wall.length < 2.11 or wall.distance(point) > .245:
            continue
        x = wall.project(point)
        clearance = min(x, wall.length - x)
        if clearance >= 1.055:
            matches.append(wall.interpolate(x))
        elif mapped and wall.length >= 3.3 and wall.distance(point) <= .03:
            nx, ny = _outward(wall, ccw)
            # A small adjustment along the wall also fits nodes just shy of
            # the canopy clearance. At an actual corner we need a direction.
            if clearance < .7 and approach_from:
                dx, dy = approach_from[0] - point.x, approach_from[1] - point.y
                if dx * nx + dy * ny <= .9 * dist(approach_from, point.coords[0]):
                    continue
            offsets.append((wall.length, nx, ny, wall.interpolate(max(1.15, min(wall.length - 1.15, x))), clearance))
    if matches:
        return (matches[0], False) if len(matches) == 1 else None
    if offsets:
        # A slight bend can offer the same facing twice. Prefer the longer
        # span, and leave genuinely different walls unresolved.
        _, nx, ny, centre, clearance = max(offsets, key=lambda row: row[0])
        supported = approach_from or clearance >= .7 or len(offsets) == 2
        if supported and all(nx * u + ny * v > .998 for _, u, v, _, _ in offsets):
            return centre, True
    return None


def _paired_bays(walls, ccw):
    """Recognise the repeated nine-storey plan seen at Vydūno 19 and 21.

    The mapped stair is on the shallow projection opposite the deep return.
    Require that pair to repeat at the same section pitch. Roof fixtures alone
    cannot identify which side of a staircase has a street entrance.
    """
    deep, shallow = [], []
    for i, front in enumerate(walls):
        if not 3.1 <= front.length <= 5.1:
            continue
        first, last = front.coords
        nx, ny = _outward(front, ccw)
        left, right = walls[i - 1], walls[(i + 1) % len(walls)]
        a = (first[0] - left.coords[0][0]) * nx + (first[1] - left.coords[0][1]) * ny
        b = (last[0] - right.coords[-1][0]) * nx + (last[1] - right.coords[-1][1]) * ny
        if abs(a) < .97 * left.length or abs(b) < .97 * right.length:
            continue
        row = (front.interpolate(.5, normalized=True), nx, ny)
        lo, hi = sorted((a, b))
        if 4.1 <= lo and hi <= 5.6:
            deep.append(row)
        # The end section can meet a projecting wing on one side.
        if .8 <= hi <= 1.75 and (lo >= .8 or -2.7 <= lo <= -1.8):
            shallow.append(row)
    paired = []
    for p, nx, ny in shallow:
        for q, ux, uy in deep:
            dx, dy = p.x - q.x, p.y - q.y
            if (nx * ux + ny * uy < -.995 and 18 <= dx * nx + dy * ny <= 20.25
                    and abs(dx * ny - dy * nx) < .7):
                paired.append((p, nx, ny))
                break
    return [p for p, nx, ny in paired if any(
        nx * ux + ny * uy > .995 and 21 <= p.distance(q) <= 23.5
        and abs((p.x - q.x) * nx + (p.y - q.y) * ny) < 1
        for q, ux, uy in paired)]


def apply_entrances(feature, nodes, *, origin_lat):
    """Keep mapped and inferred centres distinct. Preserve a manual layout."""
    props = feature["properties"]
    fabric = props["fabric"]
    way = re.fullmatch(r"building-osm-way-([1-9][0-9]*)", feature.get("id", ""))
    if (not way or "panel_entrances" in fabric or "entrance_reference" in fabric
            or feature["geometry"]["type"] != "Polygon"):
        return feature
    paired_plan = fabric["family"] == "panel-relief" and props.get("floors") == 9
    if not nodes and not paired_plan:
        return feature
    outline = shape(feature["geometry"])
    if outline.is_empty or not outline.is_valid or outline.has_z or not -90 < origin_lat < 90:
        return feature
    west, south, east, north = outline.bounds
    scale = 111320 * cos(radians(origin_lat))

    def local(lon, lat):
        return ((lon - (west + east) / 2) * scale, (lat - (south + north) / 2) * 111132)

    walls = _fronts([local(x, y) for x, y in list(outline.exterior.coords)[:-1]])
    ccw = outline.exterior.is_ccw
    results, stairs = [], []
    has_mapped = any(n["kind"] != "approach" for n in nodes)
    for node in sorted(nodes, key=lambda n: n["node"]):
        kind = node["kind"]
        approach = kind == "approach"
        if approach and (not node["connected"] or has_mapped):
            continue
        point = Point(local(node["lon"], node["lat"]))
        if kind == "staircase" or node["flats"]:
            stairs.append(point)
        path = local(*node["approach_from"]) if node.get("approach_from") else None
        hit = _locate(walls, point, ccw, path, mapped=not approach)
        if not hit:
            continue
        p, shifted = hit
        if shifted:
            label = "Estimated beside a mapped corner entrance"
        elif approach:
            label = "Estimated from a footpath endpoint"
        elif kind == "staircase":
            label = "Mapped staircase"
        elif node["flats"]:
            label = "Mapped entrance with apartment ranges"
        else:
            label = "Mapped main entrance" if kind == "main" else "Mapped entrance"
        if all(p.distance(q) >= 2.21 for q, _ in results):
            results.append((p, label))

    # One unlabelled path cannot establish a complete entrance layout.
    if not has_mapped and len(results) < 2:
        results.clear()
    if paired_plan:
        bays = _paired_bays(walls, ccw)
        # Some similar blocks have the stairs on the deep side. Even a
        # mapped corner that cannot fit a canopy vetoes a conflicting guess.
        if any(not any(q.distance(p) < 2.21 for p in bays) for q in stairs):
            bays = []
        for p in bays:
            if all(p.distance(q) >= 2.21 for q, _ in results):
                results.append((p, "Estimated from repeated stair bays"))
    if not 1 <= len(results) <= 16:
        return feature
    results.sort(key=lambda row: (row[0].x, row[0].y))
    updated = dict(fabric,
                   panel_entrances=[[round(p.x, 3), round(p.y, 3)] for p, _ in results],
                   entrance_basis=[label for _, label in results],
                   entrance_reference=dict(name="© OpenStreetMap contributors (ODbL)",
                                           url="https://www.openstreetmap.org/way/" + way[1]))
    return dict(feature, properties=dict(props, fabric=updated))
