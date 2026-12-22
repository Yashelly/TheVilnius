# SPDX-License-Identifier: GPL-3.0-or-later
"""Place panel doors on the final exterior, in the same metre frame as the renderer."""

from itertools import pairwise
from math import cos, dist, hypot, inf, radians
import re
from typing import NamedTuple

from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, shape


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


def _returns(walls, ccw, min_width, max_width, alignment):
    """Measure signed depths of nearly perpendicular neighbouring walls."""
    for i, wall in enumerate(walls):
        if not min_width <= wall.length <= max_width:
            continue
        nx, ny = _outward(wall, ccw)
        left, right = walls[i - 1], walls[(i + 1) % len(walls)]
        (x, y), (u, v) = wall.coords
        a = (x - left.coords[0][0]) * nx + (y - left.coords[0][1]) * ny
        b = (u - right.coords[-1][0]) * nx + (v - right.coords[-1][1]) * ny
        if abs(a) >= alignment * left.length and abs(b) >= alignment * right.length:
            yield i, wall, nx, ny, min(a, b), max(a, b)


def _paired_bays(walls, ccw):
    """Recognise the repeated nine-storey plan seen at Vydūno 19 and 21.

    The mapped stair is on the shallow projection opposite the deep return.
    Require that pair to repeat at the same section pitch. Roof fixtures alone
    cannot identify which side of a staircase has a street entrance.
    """
    deep, shallow = [], []
    for _, front, nx, ny, lo, hi in _returns(walls, ccw, 3.1, 5.1, .97):
        row = (front.interpolate(.5, normalized=True), nx, ny)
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


def _stair_runs(walls, ccw, floors):
    """Group parallel bays by width, return depth and spacing, in metres."""
    groups = {}
    for _, wall, nx, ny, lo, hi in _returns(walls, ccw, 3.7, 12.6, .965):
        length = wall.length
        kind = None
        if floors == 5:
            if 7.3 <= length <= 8.55 and -1.6 <= lo <= hi <= -.8:
                kind = "recess"
            elif 3.7 <= length <= 4.45 and .8 <= lo <= hi <= 1.65:
                kind = "projection"
        elif 5.35 <= length <= 6.1 and 1.18 <= lo <= hi <= 1.9:
            kind = "core"
        elif ((11.5 <= length <= 12.6 and -1.65 <= lo <= hi <= -.8)
              or (8.95 <= length <= 9.8 and -3.85 <= lo <= -3.1 and -1.65 <= hi <= -.8)):
            kind = "stepped"
        if kind:
            groups.setdefault(kind, []).append((wall.interpolate(.5, normalized=True), nx, ny, length))

    for kind, group in groups.items():
        if len(group) < 2:
            continue
        p, nx, ny, _ = group[0]
        if any(nx * u + ny * v < .995 or abs((q.x - p.x) * nx + (q.y - p.y) * ny) > .8
               for q, u, v, _ in group):
            continue

        def along(x, y):
            return (x - p.x) * ny - (y - p.y) * nx

        centres = sorted((q for q, *_ in group), key=lambda q: along(q.x, q.y))
        pitch = [a.distance(b) for a, b in zip(centres, centres[1:])]
        if kind == "stepped":
            # A row of just the longer recesses also occurs opposite the stairs.
            if not (min(w for *_, w in group) < 10 < max(w for *_, w in group)
                    and all(24.5 <= d <= 25.65 for d in pitch)):
                continue
            standalone = True
        elif kind == "core":
            # The automatic renderer already recognises these cores. Only
            # complete a partial map that would otherwise hide the rest.
            if not all(22.9 <= d <= 23.7 for d in pitch):
                continue
            standalone = False
        else:
            # The renderer already handles pairs. Wider pitches occur in
            # both orientations, so require a mapped entrance on that side.
            standalone = kind == "recess" and len(group) >= 3 and all(15.75 <= d <= 16.65 for d in pitch)
            if not all(15.75 <= d <= 16.65 or 19.3 <= d <= 20.15 or 21.7 <= d <= 22.9 for d in pitch):
                continue
        yield centres, nx, ny, standalone


def _complete_stairs(walls, ccw, floors, mapped, stairs):
    """A mapped stair can disambiguate a row or continue it on a plain end section."""
    choices = []
    for row, nx, ny, supported in _stair_runs(walls, ccw, floors):
        if not mapped and not supported:
            continue
        plan = list(row)
        for anchor in mapped:
            if any(anchor.distance(p) <= 2 for p in row):
                continue
            # A five-storey terminal section can be set back from the repeated
            # projection. Only a mapped residential stair can complete that end.
            nearest = min(row, key=anchor.distance)
            dx, dy = anchor.x - nearest.x, anchor.y - nearest.y
            if (floors == 5 and nearest in (row[0], row[-1])
                    and any(anchor.distance(p) < .25 for p in stairs)
                    and 21.7 <= abs(dx * ny - dy * nx) <= 22.9 and abs(dx * nx + dy * ny) <= 3.35):
                plan.append(anchor)
            else:
                break
        else:
            # Avoid applying a partial row to a longer slab, a corner or a wing.
            p = row[0]
            points = [w.coords[0] for w in walls]
            depth = [(x - p.x) * nx + (y - p.y) * ny for x, y in points]
            axis = [x * ny - y * nx for x, y in points]
            centres = [q.x * ny - q.y * nx for q in plan]
            if (11 <= max(depth) - min(depth) <= 19.5 and 6 <= min(centres) - min(axis) <= 16
                    and 6 <= max(axis) - max(centres) <= 16):
                choices.append(row)
    return choices[0] if len(choices) == 1 else []


def public_frontage(props):
    """Keep the same access rules for finding doors and their possible approaches."""
    return (props.get("kind") in ("path", "road")
            and props.get("highway") in ("footway", "path", "pedestrian", "service", "living_street")
            and props.get("service") in (None, "driveway", "alley")
            and props.get("footway") != "crossing" and not props.get("access:conditional") and not props.get("foot:conditional")
            and props.get("layer") in (None, 0, "0") and props.get("level") in (None, 0, "0")
            and all(props.get(k) in (None, False, "no") for k in ("bridge", "tunnel", "indoor", "area"))
            and all(props.get(k) in (None, "yes", "public", "permissive", "designated") for k in ("access", "foot")))


def access_index(features):
    """Index public ground-level frontages once per district, in WGS84."""
    lines, driveways = [], []
    for feature in features:
        props = feature.get("properties") or {}
        geometry = feature.get("geometry") or {}
        highway = props.get("highway")
        if geometry.get("type") != "LineString" or not public_frontage(props):
            continue
        coords = geometry.get("coordinates") or []
        if len(coords) >= 2 and coords[0] != coords[-1]:
            lines.append(LineString(coords))
            driveways.append(highway in ("service", "living_street"))
    return (STRtree(lines), driveways) if lines else None


class _Section(NamedTuple):
    axis: Point
    pair: tuple[Point, Point]
    nx: float
    ny: float
    kind: str
    deep_wall: int | None = None


def _paired_sections(walls, ccw, floors):
    """Pair shallow stair bays with the opposite wall and validate the full row."""
    projections, opposite = [], []
    mixed = floors == 9
    for i, wall, nx, ny, lo, hi in _returns(walls, ccw, 3.4, 8.6, .97 if mixed else .95):
        centre = wall.interpolate(.5, normalized=True)
        if wall.length <= 4.8 and .7 <= lo and hi <= 1.9:
            flanks = sorted(walls[(i + j) % len(walls)].length for j in (-2, 2))
            if 5.75 <= flanks[0] <= 7.65 and flanks[1] <= (7.3 if mixed else 13.5):
                projections.append((centre, nx, ny))
        elif 7.1 <= wall.length <= 8.6 and -1.8 <= lo <= hi <= -.7:
            opposite.append((centre, nx, ny, "recess", None))
        elif not mixed and 4.5 <= wall.length <= 5.8 and -4.1 <= lo <= -2 and -1.8 <= hi <= -.7:
            opposite.append((centre, nx, ny, "end", None))
        elif mixed and 4 <= wall.length <= 5 and 3.25 <= lo <= hi <= 5.3:
            opposite.append((centre, nx, ny, "deep", i))
    if not 3 <= len(projections) <= (3 if mixed else 16):
        return []

    # Store both faces in a consistent orientation for the frontage check.
    # Mixed nine-storey plans have deep stairs facing the shallow stairs' way.
    row = []
    for p, u, v in projections:
        hits = []
        for q, x, y, kind, index in opposite:
            if x * u + y * v > -.995:
                continue
            dx, dy = p.x - q.x, p.y - q.y
            depth, bias = dx * u + dy * v, abs(dx * v - dy * u)
            if kind == "deep":
                if 18.5 <= depth <= 19.8 and bias <= .55:
                    hits.append(_Section(p, (p, q), x, y, kind, index))
            elif 13.6 <= depth <= 15.1 and (1 <= bias <= 1.85 if kind == "end" else bias < .6):
                hits.append(_Section(p, (q, p), u, v, kind))
        if len(hits) != 1:
            return []
        row.append(hits[0])

    # Staggered units may differ in depth. Check pitches on the shared axis.
    nx, ny = sum(r.nx for r in row), sum(r.ny for r in row)
    norm = hypot(nx, ny)
    if norm < .995 * len(row):
        return []
    nx, ny = nx / norm, ny / norm
    if any(nx * r.nx + ny * r.ny < .995 for r in row):
        return []

    def along(x, y):
        return x * ny - y * nx

    row.sort(key=lambda r: along(r.axis.x, r.axis.y))
    xs = [along(r.axis.x, r.axis.y) for r in row]
    ends = [along(*w.coords[0]) for w in walls]
    left, right = xs[0] - min(ends), max(ends) - xs[-1]
    gaps = [b - a for a, b in pairwise(xs)]
    if mixed:
        if (row[0].kind == row[-1].kind or not (10 <= left <= 12.5 and 10 <= right <= 12.5)
                or not all(21.5 <= step <= 23.2 for step in gaps)):
            return []
        # A single deep stair has a mapped side door at Tolminkiemio g. 9.
        # On the twin plan at No. 17 both paths approach the front corners.
        # Use the same corner clearance as for an adjusted mapped entrance.
        twin = sum(r.kind == "deep" for r in row) == 2
        pairs = []
        for section in row:
            back, front = section.pair
            index = section.deep_wall
            if index is not None:
                if twin:
                    front = walls[index].interpolate(-1.15 if ccw else 1.15)
                else:
                    side = walls[(index + 1) % len(walls)] if ccw else walls[index - 1]
                    front = side.interpolate(1.15 if ccw else -1.15)
            pairs.append((back, front))
        return pairs
    if (any(r.kind == "end" for r in row[1:-1]) or not (7 <= left <= 13.5 and 7 <= right <= 13.5)
            or not all(15.6 <= step <= 16.7 or 19.2 <= step <= 20.3 or 21.5 <= step <= 24.1 for step in gaps)):
        return []
    return [section.pair for section in row]


def _frontage(access, outline, local, scale, pairs):
    """Measure the nearest parallel paths in front of each bay, in metres."""
    def distances(side, segments):
        for pair in pairs:
            p, other = pair[side], pair[1 - side]
            length = p.distance(other)
            nx, ny = (p.x - other.x) / length, (p.y - other.y) / length
            closest = inf
            for a, b in segments:
                # The segment must cross the outward ray almost at right angles.
                u, v = b[0] - a[0], b[1] - a[1]
                width = u * ny - v * nx
                if abs(width) < .89 * hypot(u, v) or not width:
                    continue
                x, y = a[0] - p.x, a[1] - p.y
                t = (y * nx - x * ny) / width
                if 0 <= t <= 1:
                    gap = (x + t * u) * nx + (y + t * v) * ny
                    if 1 <= gap <= 16:
                        closest = min(closest, gap)
            yield closest

    paths, drives = [], []
    if access:
        index, driveways = access
        footprint = Polygon([local(x, y) for x, y in outline.exterior.coords])
        for i in index.query(outline, predicate="dwithin", distance=16 / min(scale, 111132)):
            line = LineString([local(x, y) for x, y in index.geometries[i].coords])
            if line.length >= 5 and line.distance(footprint) >= 1:
                (drives if driveways[i] else paths).extend(pairwise(line.coords))
    # Missing ray hits are infinite. The upper median requires a strict majority.
    middle = len(pairs) // 2
    return [(sorted(distances(side, paths))[middle], sorted(distances(side, drives)))
            for side in (0, 1)]


def _section_entrances(walls, ccw, floors, year, access, outline, local, scale):
    """Resolve the two faces of a slab only for recognisable plans."""
    if type(year) is not int:
        return []
    if floors == 9 and not 1992 <= year <= 1999:
        return []
    if floors == 5 and not (1978 <= year <= 1990 or 1992 <= year <= 1996):
        return []
    pairs = _paired_sections(walls, ccw, floors)
    if not pairs:
        return []
    (walk_in, drives_in), (walk_out, drives_out) = _frontage(access, outline, local, scale, pairs)
    middle = len(pairs) // 2
    # Earlier blocks usually open onto the recessed side. A competing driveway
    # vetoes the guess unless a closer one serves the entire recessed row.
    if year <= 1990:
        if drives_out[middle] < inf and drives_in[-1] + 3 > drives_out[middle]:
            return []
        label = "Estimated from paired facade bays"
        if drives_in[middle] < inf:
            label = "Estimated from paired bays and a driveway"
        elif walk_in < inf:
            label = "Estimated from paired bays and a footpath"
        return [(recess, label) for recess, _ in pairs]
    # Later variants reverse the plan. Require corroborating pedestrian access.
    if walk_out == inf or drives_in[middle] < inf:
        return []
    return [(projection, "Estimated from paired bays and a footpath") for _, projection in pairs]


def apply_entrances(feature, nodes, *, origin_lat, access=None):
    """Keep mapped and inferred centres distinct. Preserve a manual layout."""
    props = feature["properties"]
    fabric = props["fabric"]
    way = re.fullmatch(r"building-osm-way-([1-9][0-9]*)", feature.get("id", ""))
    if (not way or "panel_entrances" in fabric or "apartment_entrances" in fabric or "entrance_reference" in fabric
            or feature["geometry"]["type"] != "Polygon"):
        return feature
    floors = props.get("floors")
    paired_plan = fabric["family"] == "panel-relief" and floors == 9
    repeated = (fabric["family"] in ("panel-relief", "panel-renovated", "panel-loggia")
                and floors in (5, 9))
    if not nodes and not repeated:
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
    bays = []
    if paired_plan:
        bays = _paired_bays(walls, ccw)
        # Some similar blocks have the stairs on the deep side. Even a
        # mapped corner that cannot fit a canopy vetoes a conflicting guess.
        if any(not any(q.distance(p) < 2.21 for p in bays) for q in stairs):
            bays = []
        for p in bays:
            if all(p.distance(q) >= 2.21 for q, _ in results):
                results.append((p, "Estimated from repeated stair bays"))
    if (repeated and not bays and not outline.interiors and (has_mapped or not nodes)
            and len(results) == sum(n["kind"] != "approach" for n in nodes)):
        row = _complete_stairs(walls, ccw, floors, [p for p, _ in results], stairs)
        extra = [(p, "Estimated from repeated facade bays") for p in row
                 if all(p.distance(q) >= 2.21 for q, _ in results)]
        if len(results) + len(extra) <= 16:
            results.extend(extra)
    if (not results and not nodes and not outline.interiors
            and (paired_plan or floors == 5 and fabric["family"] in ("panel-relief", "panel-renovated"))):
        results = _section_entrances(walls, ccw, floors, props.get("year_built"), access, outline, local, scale)
    if not 1 <= len(results) <= 16:
        return feature
    return with_entrances(feature, "panel_entrances", results)


def with_entrances(feature, field, results):
    """Keep the per-door evidence aligned with the sorted render coordinates."""
    props = feature["properties"]
    way = feature["id"].removeprefix("building-osm-way-")
    results = sorted(results, key=lambda row: (row[0].x, row[0].y))
    updated = dict(props["fabric"],
                   entrance_basis=[label for _, label in results],
                   entrance_reference=dict(name="© OpenStreetMap contributors (ODbL)",
                                           url="https://www.openstreetmap.org/way/" + way))
    updated[field] = [[round(p.x, 3), round(p.y, 3)] for p, _ in results]
    return dict(feature, properties=dict(props, fabric=updated))
