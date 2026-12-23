# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimate short, straight apartment approaches without adding routes to the street network."""

from itertools import pairwise
from math import cos, hypot, isfinite, radians

from shapely import STRtree
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point, Polygon, shape

if __package__:
    from .panel_entrances import _fronts, _outward, public_frontage
else:
    from panel_entrances import _fronts, _outward, public_frontage


def _features(scene, name):
    return (scene.get(name) or {}).get("features") or []


def _width(p):
    """Match the full strip width used by street-space.js."""
    w = p.get("width") or p.get("width_m")
    if w is None:
        lanes = p.get("lanes")
        w = 1.8 if p["kind"] == "path" else 3.1 * lanes if type(lanes) is int and lanes > 0 else 4.5
    return w if type(w) in (float, int) and isfinite(w) and w > 0 else None


def _surfaces(scene, metric):
    """Index solid obstacles, exact mowing outlines and all potential intervening streets."""
    solids, lawns, lines, streets = [], [], [], []
    for layer in ("buildings", "geography", "land_cover", "vegetation", "street_lighting", "outdoor_advertising"):
        for feature in _features(scene, layer):
            p = feature.get("properties") or {}
            geometry = feature.get("geometry") or {}
            if not geometry.get("coordinates"):
                continue
            if layer == "geography":
                kind = p.get("kind")
                if kind in ("road", "path") and geometry.get("type") == "LineString":
                    line = metric(geometry)
                    width = _width(p)
                    if width and line.length > .01:
                        lines.append(line)
                        streets.append((feature, width))
                    else:
                        solids.append(line)
                    continue
                if kind not in ("platform", "railway", "rail", "water", "waterway", "barrier", "wirePole",
                                "fence", "wall", "signal", "sign", "crossing"):
                    continue
            if layer == "land_cover":
                if p.get("cover") == "lawn":
                    # Broad OSM grass polygons can cover the entire block, including its driveway.
                    if feature["id"].startswith("vilnius-mowing-"):
                        lawn = metric(geometry)
                        lawns.append(lawn if lawn.is_valid else lawn.buffer(0))
                    continue
                if p.get("cover") == "meadow":
                    continue
            obstacle = metric(geometry)
            if layer == "vegetation" and obstacle.geom_type == "Point":
                diameter = p.get("trunk_diameter_m") or .24
                radius = diameter / 2 if type(diameter) in (float, int) and diameter > 0 else .12
                obstacle = obstacle.buffer(radius + .05, quad_segs=4)
            elif obstacle.geom_type == "Point":
                obstacle = obstacle.buffer(.15, quad_segs=4)
            solids.append(obstacle)
    return STRtree(solids), STRtree(lawns), STRtree(lines), streets


def _target(door, nx, ny, nearby):
    """Intersect the door normal with the near edge of a parallel street strip."""
    hits = []
    for f, line, width in nearby:
        p = f["properties"]
        kind = p["kind"]
        sidewalk = p.get("sidewalk") or {}
        if (not public_frontage(p) or p.get("location") not in (None, "surface")
                or width > 6.5 or line.is_ring or p.get("roof_access") or p.get("deck_outline_id")
                or not isinstance(sidewalk, dict) or any(v in ("yes", "both", "sidewalk") for v in sidewalk.values())):
            continue
        coords = [((y - door.y) * nx - (x - door.x) * ny, (x - door.x) * nx + (y - door.y) * ny)
                  for x, y in line.coords]
        for (u, a), (v, b) in pairwise(coords):
            if min(u, v) > 0 or max(u, v) < 0 or abs(v - u) < .1:
                continue
            slope = (b - a) / (v - u)
            if abs(slope) > .5:
                continue
            distance = a - u * slope - width * .5 * hypot(1, slope)
            if distance > 0:
                hits.append((distance, f["id"], kind, slope))
    return min(hits) if hits else None


def _joined(edge, nearby, kind):
    """The entire end must meet pavement, including across splits at a junction."""
    for f, line, width in nearby:
        if (f["properties"]["kind"] == kind and public_frontage(f["properties"])
                and line.distance(edge) <= width / 2):
            edge = edge.difference(line.buffer(width / 2, cap_style="flat", join_style="mitre", mitre_limit=2.3))
            if edge.is_empty:
                return True
    return False


def _walk(index, point, normal, surfaces, blocked):
    solids, lawns, lines, streets = surfaces
    nearby = [(streets[i][0], lines.geometries[i], streets[i][1])
              for i in lines.query(point, predicate="dwithin", distance=17)]
    if any(line.distance(point) < width / 2 for _, line, width in nearby):
        return None
    nx, ny = normal
    target = _target(point, nx, ny, nearby)
    if not target:
        return None
    length, source, kind, slope = target
    if not 2.4 <= length <= 12:
        return None

    def at(offset, depth):
        return (point.x + nx * depth - ny * offset, point.y + ny * depth + nx * offset)

    # Narrow the estimate for a tight gap. Never pave over a tree, parking
    # area or existing walk, even if a public driveway is visible beyond it.
    for width in (2., 1.6, 1.2):
        half = width / 2
        skew = half * slope
        strip = Polygon([at(-half, .1), at(half, .1), at(half, length + skew - .08),
                         at(-half, length - skew - .08)])
        if len(solids.query(strip, predicate="intersects")) or blocked(strip):
            continue
        if any(line.distance(strip) < w / 2 and line.buffer(w / 2, cap_style="flat").intersects(strip)
               for _, line, w in nearby):
            continue
        grass = sum(lawns.geometries[i].intersection(strip).area for i in lawns.query(strip))
        if grass > .01 * strip.area:
            continue
        edge = LineString([at(-half, length - skew + .04), at(half, length + skew + .04)])
        if not _joined(edge, nearby, kind):
            continue
        row = [index, round(length * nx, 3), round(length * ny, 3), width, round(skew, 3), kind]
        return row, source, strip
    return None


def _proposals(building, metric, surfaces, blocked):
    fabric = building["properties"]["fabric"]
    positions = fabric.get("apartment_entrances") or fabric.get("panel_entrances")
    basis = fabric.get("entrance_basis") or []
    if (not isinstance(positions, list) or not 2 <= len(positions) <= 16
            or not isinstance(basis, list) or len(basis) != len(positions)
            or any(not isinstance(xy, (list, tuple)) or len(xy) != 2 or
                   any(type(v) not in (float, int) or not isfinite(v) for v in xy) for xy in positions)):
        return []
    footprint = metric(building["geometry"])
    if footprint.is_empty or not footprint.is_valid or footprint.interiors or footprint.has_z:
        return []
    west, south, east, north = footprint.bounds
    walls = _fronts(list(footprint.exterior.coords)[:-1])
    rows = []
    for i, (xy, label) in enumerate(zip(positions, basis)):
        if not isinstance(label, str) or not label.startswith(("Mapped ", "Estimated from lawn gaps")):
            continue
        point = Point((west + east) / 2 + xy[0], (south + north) / 2 + xy[1])
        sides = [wall for wall in walls if wall.distance(point) <= .245]
        if len(sides) != 1:
            continue
        normal = _outward(sides[0], footprint.exterior.is_ccw)
        result = _walk(i, point, normal, surfaces, blocked)
        if result:
            rows.append(result)
    return rows


def add_entrance_walks(scene, entrances, origin_lat, walk_obstacles=None):
    """Attach estimates to the owning building only. Keep the connected feature IDs for inspection."""
    protected = {m["target"] for m in scene.get("architecture", [])}
    buildings = _features(scene, "buildings")
    candidates = []
    for i, building in enumerate(buildings):
        key = building.get("id")
        fabric = (building.get("properties") or {}).get("fabric") or {}
        if (key in entrances and key not in protected and (building.get("geometry") or {}).get("type") == "Polygon"
                and "entrance_walks" not in fabric and "entrance_walk_sources" not in fabric
                and (fabric.get("apartment_entrances") or fabric.get("panel_entrances"))):
            candidates.append(i)
    if not candidates or not -90 < origin_lat < 90:
        return 0
    scale = 111320 * cos(radians(origin_lat))

    def metric(geometry):
        return affine_transform(shape(geometry), (scale, 0, 0, 111132, 0, 0))

    def blocked(strip):
        if walk_obstacles is None:
            return False
        # The same regional index serves every district in the atlas.
        area = affine_transform(strip.buffer(.15), (1 / scale, 0, 0, 1 / 111132, 0, 0))
        return len(walk_obstacles.query(area, predicate="intersects")) > 0

    surfaces = _surfaces(scene, metric)
    proposed = {i: _proposals(buildings[i], metric, surfaces, blocked) for i in candidates}
    # Reject both participants in a crossing, independent of input order.
    strips = STRtree([strip for rows in proposed.values() for _, _, strip in rows])
    count = 0
    for i, rows in proposed.items():
        clear = [item for item in rows if len(strips.query(item[2], predicate="intersects")) == 1]
        # An isolated plausible line is weak evidence. Require another clear
        # approach on the same side of the building.
        keep = [(row, source) for row, source, _ in clear if any(
            row[0] != other[0] and row[1]*other[1] + row[2]*other[2] > .97 * hypot(*row[1:3]) * hypot(*other[1:3])
            for other, _, _ in clear)]
        if keep:
            props = buildings[i]["properties"]
            updated = dict(props["fabric"], entrance_walks=[row for row, _ in keep],
                           entrance_walk_basis="Estimated from entrance positions and nearby street edges",
                           entrance_walk_sources=[source for _, source in keep])
            buildings[i] = dict(buildings[i], properties=dict(props, fabric=updated))
            count += len(keep)
    return count
