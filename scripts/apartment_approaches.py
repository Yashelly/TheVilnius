# SPDX-License-Identifier: GPL-3.0-or-later
"""Place mapped apartment stairs first, then infer missing rows from approaches."""

from itertools import pairwise
from math import cos, dist, hypot, inf, radians
import re

from shapely import STRtree, union_all
from shapely.geometry import LineString, Point, Polygon, shape

if __package__:
    from .panel_entrances import _frontage, _fronts, _outward, with_entrances
else:
    from panel_entrances import _frontage, _fronts, _outward, with_entrances


def entrance_field(feature):
    """Select ordinary apartment buildings independently of panel series and roof type."""
    props = feature.get("properties") or {}
    fabric = props.get("fabric") or {}
    if (not re.fullmatch(r"building-osm-way-[1-9][0-9]*", feature.get("id", ""))
            or (feature.get("geometry") or {}).get("type") != "Polygon"
            or any(key in fabric for key in ("panel_entrances", "apartment_entrances",
                                             "entrance_reference", "entrance_basis"))):
        return None
    floors = props.get("floors")
    if type(floors) is not int or not 3 <= floors <= 12:
        return None
    family = fabric.get("family")
    if family in ("panel-balcony", "panel-relief", "panel-renovated", "panel-loggia", "panel-tower"):
        return "panel_entrances"
    purposes = (props.get("activity") or {}).get("registeredPurposes") or []
    apartment = (any(p.get("code") in (140, "140") for p in purposes)
                 if purposes else props.get("building_type") == "apartments")
    if apartment and family in ("brick", "rendered", "plaster", "panel", "contemporary"):
        return "apartment_entrances"
    return None


def municipal_lawns(scene):
    for feature in (scene.get("land_cover") or {}).get("features") or []:
        if (feature.get("id", "").startswith("vilnius-mowing-")
                and (feature.get("properties") or {}).get("cover") == "lawn"
                and (feature.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")):
            yield feature["geometry"]


def _regular_row(positions, length):
    """Require a full run of stair sections, including both ends of the wall."""
    if not 2 <= len(positions) <= 16:
        return False
    pitch = [b - a for a, b in pairwise(positions)]
    ends = (positions[0], length - positions[-1])
    return (10 <= min(pitch) and max(pitch) <= 26
            and max(pitch) - min(pitch) <= max(2, .15 * min(pitch))
            and 4 <= min(ends) and max(ends) <= min(16, .95 * min(pitch)))


def _scan(lawn, project, length):
    """Measure gaps bounded by grass at the wall and a little farther out."""
    def sample(depth):
        transect = LineString([project(0, depth), project(length, depth)])
        clear = transect.difference(lawn)
        gaps = []
        for piece in getattr(clear, "geoms", [clear]):
            if piece.is_empty:
                continue
            width = length * piece.length / transect.length
            x = length * transect.project(piece.centroid, normalized=True)
            if 1 <= width <= 5 and 3 < x < length - 3:
                gaps.append(x)
        return sorted(gaps), 1 - clear.length / transect.length

    gaps, coverage = sample(2)
    if coverage < .35 or not _regular_row(gaps, length):
        return gaps, False
    # Reject thin slivers and gaps formed by a single irregular boundary.
    nearby = sample(1.55)[0] + sample(2.45)[0]
    return gaps, all(any(abs(x - y) < .75 for y in nearby) for x in gaps)


def _fit(footprint, axes, normal, world, neighbours, *, approaches=None):
    """Return indexed placements. Only independently linked stairs can skip a tight end."""
    walls = _fronts(list(footprint.exterior.coords)[:-1])
    # Mapped nodes must fall on the actual outline. A lawn transect follows
    # the enclosing rectangle, so a walk may lead into a shallow recess.
    tolerance = .245 if normal is None else 1.8
    centres, landings = [], []
    for i, axis in enumerate(axes):
        hits = []
        linked = False
        if approaches is not None:
            x, y = approaches[i]
            dx, dy = x - axis.x, y - axis.y
            if any(axis.distance(other) < 2.21 for other in axes[:i]):
                return []
        for wall in walls:
            gap = axis.distance(wall)
            if gap > tolerance or not wall.length:
                continue
            nx, ny = _outward(wall, footprint.exterior.is_ccw)
            # A skipped corner still needs a path from outside and a
            # marker on the outline, within the straight-front tolerance.
            aligned = approaches is None or (gap <= .02 and dx * nx + dy * ny > .6 * hypot(dx, dy))
            linked = linked or aligned
            if wall.length < 2.3:
                continue
            if normal and nx * normal[0] + ny * normal[1] <= .995:
                continue
            t = wall.project(axis)
            if 1.15 <= t <= wall.length - 1.15:
                if not aligned:
                    return []
                hits.append((wall.interpolate(t), nx, ny))
        if approaches is not None:
            if not linked:
                return []
            if not hits:
                continue
        if len(hits) != 1:
            return []
        p, nx, ny = hits[0]
        if any(p.distance(q) < 2.21 for _, q in centres):
            return []
        landing = Polygon([world(p.x + u * ny + d * nx, p.y - u * nx + d * ny)
                           for u, d in ((-1.1, .05), (1.1, .05), (1.1, 2.2), (-1.1, 2.2))])
        if len(neighbours.query(landing, predicate="intersects")):
            return []
        if approaches is not None:
            if any(landing.intersects(other) for other in landings):
                return []
            landings.append(landing)
        centres.append((i, p))
    return centres


def _stair(node):
    return node["kind"] == "staircase" or node.get("flats")


def _linked_row(footprint, nodes, local):
    """Only add a weaker marker when its public path ends on the same regular front."""
    linked = [n for n in nodes if _stair(n) or n.get("connected") and n.get("approach_from")]
    if not 2 <= len(linked) <= 16 or all(_stair(n) for n in linked):
        return []
    walls = _fronts(list(footprint.exterior.coords)[:-1])
    points = [Point(local(n["lon"], n["lat"])) for n in linked]
    for wall in walls:
        if wall.length < 28 or any(wall.distance(p) > .245 for p in points):
            continue
        if not _regular_row(sorted(wall.project(p) for p in points), wall.length):
            continue
        nx, ny = _outward(wall, footprint.exterior.is_ccw)
        for node, p in zip(linked, points):
            if _stair(node):
                continue
            x, y = local(*node["approach_from"])
            if (x - p.x) * nx + (y - p.y) * ny <= .6 * dist((x, y), (p.x, p.y)):
                break
        else:
            return linked
    return []


def _basis(node):
    if node["kind"] == "staircase":
        return "Mapped staircase"
    if node.get("flats"):
        return "Mapped entrance with apartment ranges"
    if node["kind"] == "approach":
        return "Estimated from a footpath endpoint"
    return "Mapped entrance connected to a footpath"


def _layout(outline, neighbours, scale, access, lawns, nodes, field):
    west, south, east, north = outline.bounds
    lon0, lat0 = (west + east) / 2, (south + north) / 2

    def local(lon, lat):
        return ((lon - lon0) * scale, (lat - lat0) * 111132)

    def world(x, y):
        return (lon0 + x / scale, lat0 + y / 111132)

    footprint = Polygon([local(x, y) for x, y in outline.exterior.coords])
    if field == "apartment_entrances" and len(nodes) >= 2:
        # If a connected endpoint cannot fit, still keep the actual stairs.
        for row in (_linked_row(footprint, nodes, local), [n for n in nodes if _stair(n)]):
            if 2 <= len(row) <= 16:
                axes = [Point(local(n["lon"], n["lat"])) for n in row]
                centres = _fit(footprint, axes, None, world, neighbours)
                if centres:
                    return [(p, _basis(row[i])) for i, p in centres]
        # A corner can leave too little room for one porch. Preserve the other
        # mapped centres only when every stair has its own exterior path.
        if 3 <= len(nodes) <= 16 and all(n["kind"] != "approach" and _stair(n)
                                        and n.get("connected") and n.get("approach_from") for n in nodes):
            axes = [Point(local(n["lon"], n["lat"])) for n in nodes]
            approaches = [local(*n["approach_from"]) for n in nodes]
            centres = _fit(footprint, axes, None, world, neighbours, approaches=approaches)
            if len(centres) >= 2:
                return [(axes[i], _basis(nodes[i])) for i, _ in centres]
    if not access or not len(lawns) or any(n["kind"] != "approach" for n in nodes):
        return None

    rectangle = list(footprint.minimum_rotated_rectangle.exterior.coords)
    edges = [(dist(a, b), a, b) for a, b in pairwise(rectangle)]
    length, a, b = max(edges)
    width = min(edges)[0]
    if (not 9 <= width <= 21 or length < max(28, 1.8 * width)
            or footprint.area < .88 * width * length):
        return None
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
    cx, cy = ((rectangle[0][i] + rectangle[2][i]) / 2 for i in (0, 1))

    def point(x, side, offset=0):
        d = side * (width / 2 + offset)
        return (cx + ux * (x - length / 2) - uy * d, cy + uy * (x - length / 2) + ux * d)

    # Five metres cover both transects even on slightly recessed facades.
    radius = 5 / min(scale, 111132)
    parcels = lawns.geometries.take(lawns.query(outline, predicate="dwithin", distance=radius))
    if not len(parcels):
        return None
    lawn = union_all([g if g.is_valid else g.buffer(0) for g in parcels])
    scans = {s: _scan(lawn, lambda x, d: world(*point(x, s, d)), length) for s in (-1, 1)}
    # A single break can lead to a bin store. It cannot outweigh a regular
    # row of three or more walks, but two competing walks are ambiguous.
    side = next((s for s in (-1, 1) if scans[s][1] and
                 (not scans[-s][0] or len(scans[-s][0]) == 1 and len(scans[s][0]) >= 3)), None)
    if side is None:
        return None
    gaps = scans[side][0]
    pairs = [(Point(point(x, side)), Point(point(x, -side))) for x in gaps]
    (walk, drives), (_, other_drives) = _frontage(access, outline, local, scale, pairs)
    mid = len(gaps) // 2
    if drives[mid] < inf and drives[mid] + 2 < other_drives[mid]:
        basis = "Estimated from lawn gaps and a driveway"
    elif walk < inf and other_drives[mid] == inf:
        basis = "Estimated from lawn gaps and a footpath"
    else:
        return None

    nx, ny = -uy * side, ux * side
    centres = _fit(footprint, [p for p, _ in pairs], (nx, ny), world, neighbours)
    if not centres:
        return None
    for node in nodes:
        if not any(p.distance(Point(local(node["lon"], node["lat"]))) <= 1.5 for _, p in centres):
            return None
    return [(p, basis) for _, p in centres]


def approach_layouts(scene, entrances, origin_lat, access):
    """Place mapped stairs or infer a complete row where the evidence agrees."""
    buildings = scene["buildings"]["features"]
    protected = {m["target"] for m in scene.get("architecture", [])}
    candidates = []
    for i, feature in enumerate(buildings):
        key = feature.get("id")
        if key in protected or key not in entrances:
            continue
        field = entrance_field(feature)
        if not field:
            continue
        nodes = entrances[key]
        if (field == "apartment_entrances" and len(nodes) >= 2
                or access and all(n["kind"] == "approach" for n in nodes)):
            candidates.append((i, field, nodes))
    if not candidates or not -90 < origin_lat < 90:
        return
    scale = 111320 * cos(radians(origin_lat))
    lawns = STRtree([shape(g) for g in municipal_lawns(scene)]) if access else None
    neighbours = STRtree([shape(f["geometry"]) for f in buildings
                          if (f.get("geometry") or {}).get("type") in ("Polygon", "MultiPolygon")])
    for i, field, nodes in candidates:
        feature = buildings[i]
        outline = shape(feature["geometry"])
        if outline.is_empty or not outline.is_valid or outline.has_z or outline.interiors:
            continue
        result = _layout(outline, neighbours, scale, access, lawns, nodes, field)
        if result:
            yield i, with_entrances(feature, field, result)
