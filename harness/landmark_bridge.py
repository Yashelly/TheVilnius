"""Stylized exterior of Baltasis tiltas using its mapped deck and approaches."""

from math import atan2, cos, hypot, pi, sin

from shapely import affinity, constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon, box
from shapely.geometry.polygon import orient

DECK = "#66676c"
FASCIA = "#f3f5f2"
UNDERSIDE = "#424b54"
RAILING = "#f4f4ed"
FINIAL = "#d1d6d5"
GLAZING = "#d7d0ac"
STRIPE = "#e4e0d1"


def _ribbon(model, line, y, width, color):
    vertices, faces = [], []
    for (x1, z1), (x2, z2) in zip(line, line[1:]):
        length = hypot(x2 - x1, z2 - z1)
        if length < 0.0001:
            continue
        dx, dz = (z2 - z1) * width / (2 * length), (x1 - x2) * width / (2 * length)
        first = len(vertices)
        vertices.extend([
            [x1 + dx, y, z1 + dz], [x2 + dx, y, z2 + dz],
            [x2 - dx, y, z2 - dz], [x1 - dx, y, z1 - dz],
        ])
        faces.extend([[first, first + 2, first + 1], [first, first + 3, first + 2]])
    if faces:
        model.mesh(vertices, faces, color)


def _deck_skin(model, outline, from_run, surface=DECK, fascia=FASCIA):
    west, south, east, north = outline.bounds
    # Frequent cross sections let the viewer follow the shared deck elevation profile.
    along = [from_run(s, 0) for s in (west, east)]
    steps = max(1, round(hypot(along[1][0] - along[0][0], along[1][1] - along[0][1]) / 4))
    cuts = [west + (east - west) * i / steps for i in range(steps + 1)]
    vertices, faces = [], []
    for start, end in zip(cuts, cuts[1:]):
        section = outline.intersection(box(start, south - 1, end, north + 1))
        for triangle in constrained_delaunay_triangles(section).geoms:
            points = [from_run(s, t) for s, t in list(orient(triangle, sign=-1).exterior.coords)[:3]]
            offset = len(vertices)
            vertices.extend([[x, 0, z] for x, z in points])
            faces.append([offset, offset + 1, offset + 2])
    model.mesh(vertices, faces, surface)
    model.mesh([[x, -1.32, z] for x, _, z in vertices],
               [face[::-1] for face in faces], UNDERSIDE)
    boundary = outline.exterior
    positions = {0, boundary.length}
    distance = 0
    run = list(boundary.coords)
    for (s1, t1), (s2, t2) in zip(run, run[1:]):
        distance += hypot(s2 - s1, t2 - t1)
        positions.add(distance)
    positions.update(range(0, int(boundary.length), 4))
    ring = [from_run(*boundary.interpolate(pos).coords[0]) for pos in sorted(positions)]
    # Orient the perimeter outward as seen from outside the deck.
    if not Polygon(ring).exterior.is_ccw:
        ring.reverse()
    for top, bottom, color in [(0, -0.62, fascia), (-0.62, -1.32, UNDERSIDE)]:
        vertices, faces = [], []
        for (x1, z1), (x2, z2) in zip(ring, ring[1:]):
            offset = len(vertices)
            vertices.extend([
                [x1, top, z1], [x2, top, z2],
                [x2, bottom, z2], [x1, bottom, z1],
            ])
            faces.extend([[offset, offset + 1, offset + 2], [offset, offset + 2, offset + 3]])
        model.mesh(vertices, faces, color)


def _handrails(model, rails, lateral):
    vertices, faces = [], []
    sides = 6
    for rail in rails:
        stations = rail[::4]
        if stations[-1] != rail[-1]:
            stations.append(rail[-1])
        for y, radius in [(0.96, 0.083), (0.76, 0.035), (0.14, 0.04)]:
            start = len(vertices)
            for x, z in stations:
                for side in range(sides):
                    angle = 2 * pi * side / sides
                    dx = radius * cos(angle)
                    vertices.append([x + dx * lateral[0], y + radius * sin(angle), z + dx * lateral[1]])
            for index in range(len(stations) - 1):
                for side in range(sides):
                    first = start + index * sides + side
                    after = start + index * sides + (side + 1) % sides
                    faces.extend([[first, first + sides, after], [after, first + sides, after + sides]])
    model.mesh(vertices, faces, RAILING)


def _railing(model, outline, from_run, lateral):
    west, south, east, north = outline.bounds
    divisions = max(1, round((east - west - 0.8) / 3.45))
    intervals = divisions * 12
    rails = [[], []]
    picket_vertices, picket_faces = [], []
    for i in range(intervals + 1):
        station = west + 0.4 + (east - west - 0.8) * i / intervals
        section = outline.intersection(LineString([(station, south - 1), (station, north + 1)]))
        low, high = section.bounds[1], section.bounds[3]
        for side, across in enumerate([low + 0.13, high - 0.13]):
            x, z = from_run(station, across)
            rails[side].append((x, z))
            if i % 12 == 0:
                model.cylinder([x, 0.53, z], 0.123, 0.151, 1.06, RAILING, sides=10)
                model.cylinder([x, 0.95, z], 0.133, 0.133, 0.16, FINIAL, sides=10)
                model.cylinder([x, 1.016, z], 0.137, 0.137, 0.055, GLAZING, sides=10)
                continue
            point_a = from_run(station - 0.036, across - 0.02)
            point_b = from_run(station + 0.036, across + 0.02)
            offset = len(picket_vertices)
            for a, b in [point_a, point_b]:
                picket_vertices.extend([[a, 0.14, b], [a, 0.76, b]])
            picket_faces.extend([
                [offset, offset + 2, offset + 1], [offset + 2, offset + 3, offset + 1],
            ])
    model.mesh(picket_vertices, picket_faces, RAILING)
    _handrails(model, rails, lateral)


def _public_art(model, location, lateral):
    x, z = location
    vertices = []
    ring_count = 12
    rings = [(-5.4, 1.64, 0.036), (0.05, 0.0, 0.41), (3.4, -0.96, 0.36),
             (10.4, -2.91, 0.145), (14.3, -4.1, 0.025)]
    for y, displacement, radius in rings:
        for i in range(ring_count):
            angle = 2 * pi * i / ring_count
            vertices.append([
                x + displacement * lateral[0] + radius * cos(angle), y,
                z + displacement * lateral[1] + radius * sin(angle),
            ])
    facets = [[], [], []]
    for band in range(len(rings) - 1):
        for i in range(ring_count):
            a = band * ring_count + i
            b = band * ring_count + (i + 1) % ring_count
            group = 0 if i in {0, 1, 2, 6, 7} else 1 if i in {3, 4, 8, 9} else 2
            facets[group].extend([[a, a + ring_count, b], [b, a + ring_count, b + ring_count]])
    for color, faces in zip(("#edf5f4", "#b9c9cc", "#82959f"), facets):
        model.mesh(vertices, faces, color)
    model.cylinder([x, 0.045, z], 0.45, 0.5, 0.09, "#8d999a", sides=12)


def bridge(model, frame):
    """Emit the complete deck replacement in local X east, Z south coordinates."""
    line = frame["line"]
    if line[0][0] > line[-1][0]:
        line = line[::-1]
    centerline = LineString(line)
    x0, z0 = line[0]
    dx, dz = line[-1][0] - x0, line[-1][1] - z0
    chord = hypot(dx, dz)
    ux, uz = dx / chord, dz / chord
    lateral = (-uz, ux)

    def to_run(x, z):
        x, z = x - x0, z - z0
        return x * ux + z * uz, x * lateral[0] + z * lateral[1]

    def from_run(distance, across):
        return x0 + distance * ux + across * lateral[0], z0 + distance * uz + across * lateral[1]

    outline = Polygon([to_run(x, z) for x, z in frame["ring"]])
    _deck_skin(model, outline, from_run)
    _railing(model, outline, from_run, lateral)

    for shift in (-2.28, -0.22):
        path = [
            (p.x + shift * lateral[0], p.y + shift * lateral[1])
            for i in range(41)
            for p in (centerline.interpolate(i / 40, normalized=True),)
        ]
        _ribbon(model, path, 0.025, 0.095, STRIPE)

    # These exterior silhouettes meet the model's bank slopes.
    for fraction, visual_drop in [(0.047, 6.0), (0.385, 7.1)]:
        at = centerline.interpolate(fraction, normalized=True)
        model.box(
            [at.x, -0.85 - visual_drop / 2, at.y],
            [2.4, visual_drop, 3.85],
            "#c6cccd",
            yaw=-atan2(uz, ux),
        )

    if "artwork" in frame["anchors"]:
        _public_art(model, frame["anchors"]["artwork"], lateral)


def _pavilion_wall(model, footprint, low, high, color):
    vertices, faces = [], []
    points = list(orient(footprint).exterior.coords)
    for (x1, z1), (x2, z2) in zip(points, points[1:]):
        offset = len(vertices)
        vertices.extend([[x1, low, z1], [x2, low, z2], [x2, high, z2], [x1, high, z1]])
        faces.extend([[offset, offset + 2, offset + 1], [offset, offset + 3, offset + 2]])
    model.mesh(vertices, faces, color)


def _pavilion_top(model, footprint, height, color):
    vertices, faces = [], []
    for triangle in constrained_delaunay_triangles(footprint).geoms:
        start = len(vertices)
        vertices.extend([[x, height, z] for x, z in list(orient(triangle, sign=-1).exterior.coords)[:3]])
        faces.append([start, start + 1, start + 2])
    model.mesh(vertices, faces, color)


def _pavilion_storefront(model, footprint):
    vertices, faces = [], []
    rim = list(orient(footprint).exterior.coords)
    for (x1, z1), (x2, z2) in zip(rim, rim[1:]):
        length = hypot(x2 - x1, z2 - z1)
        if not 2.1 <= length <= 11:
            continue
        nx, nz = (z2 - z1) * 0.035 / length, (x1 - x2) * 0.035 / length
        sx, sz = 0.12 * (x2 - x1), 0.12 * (z2 - z1)
        a = (x1 + nx + sx, z1 + nz + sz)
        b = (x2 + nx - sx, z2 + nz - sz)
        first = len(vertices)
        vertices.extend([[a[0], 0.6, a[1]], [b[0], 0.6, b[1]],
                         [b[0], 2.48, b[1]], [a[0], 2.48, a[1]]])
        faces.extend([[first, first + 2, first + 1], [first, first + 3, first + 2]])
    if faces:
        model.mesh(vertices, faces, "#3b4e50")


def _pavilion_mast(model, roof, roof_y):
    center = roof.centroid
    x, z = center.x, center.y
    mast_y = roof_y + 8.2
    for side in (-1, 1):
        offset = side * 0.19
        model.cylinder([x + offset, (roof_y + mast_y) / 2, z], 0.13, 0.16,
                       mast_y - roof_y, "#e5e9e7", sides=8)
    for height in (mast_y - 1.65, mast_y - 0.78, mast_y):
        model.box([x, height, z], [0.7, 0.15, 0.42], "#f2f2eb")
    model.box([x, mast_y + 0.12, z], [0.61, 0.18, 0.44], "#70828a")
    perimeter = roof.exterior
    for index in range(7):
        edge = perimeter.interpolate((index + 0.24) / 7, normalized=True)
        model.beam([x, mast_y - 1.48, z], [edge.x, roof_y + 0.05, edge.y],
                   0.07, "#dce4e6", sides=5)


def pavilion(model, frame):
    """Render the paired riverside pavilions from one mapped building footprint."""
    line = frame["line"]
    first, last = line[0], line[-1]
    if first[0] > last[0]:
        first, last = last, first
    angle = atan2(last[1] - first[1], last[0] - first[0])
    x0, z0 = first
    mapped = Polygon(frame["ring"])
    translated = affinity.translate(mapped, -x0, -z0)
    aligned = affinity.rotate(translated, -angle, origin=(0, 0), use_radians=True)
    lo, cross_lo, hi, cross_hi = aligned.bounds

    for side, limits in [(-1, (cross_lo - 1, -3.48)), (1, (3.48, cross_hi + 1))]:
        clip = box(lo - 1, limits[0], hi + 1, limits[1])
        half = aligned.intersection(clip)
        footprint = affinity.translate(
            affinity.rotate(half, angle, origin=(0, 0), use_radians=True), x0, z0,
        )
        _pavilion_wall(model, footprint, -0.46, 0.47, "#c5ccca")
        _pavilion_wall(model, footprint, 0.47, 2.95, "#ebe9df")
        _pavilion_storefront(model, footprint)
        _pavilion_wall(model, footprint, 2.95, 3.28, "#f7f6ec")
        _pavilion_top(model, footprint, 3.28, "#a4a8a5")

        # Glazing wraps the rounded perimeter behind the white terrace edge.
        pod = affinity.scale(footprint, xfact=0.77, yfact=0.77, origin="centroid")
        _pavilion_wall(model, pod, 3.28, 5.96, "#365455" if side > 0 else "#557a79")
        roof = affinity.scale(footprint, xfact=0.89, yfact=0.89, origin="centroid")
        _pavilion_wall(model, roof, 5.96, 6.24, "#e6e9e1")
        _pavilion_wall(model, roof, 6.24, 6.36, "#45535a")
        _pavilion_top(model, roof, 6.36, "#77868b")

        glazing = pod.exterior
        for distance in range(0, int(glazing.length), 2):
            point = glazing.interpolate(distance)
            model.cylinder([point.x, 4.62, point.y], 0.032, 0.032, 2.68, "#a8b8b2", sides=5)
        edge = list(footprint.exterior.coords)
        for (x1, z1), (x2, z2) in zip(edge, edge[1:]):
            if hypot(x2 - x1, z2 - z1) > 16:
                continue
            model.beam([x1, 4.13, z1], [x2, 4.13, z2], 0.048, RAILING, sides=5)
            model.cylinder([x1, 3.7, z1], 0.045, 0.045, 0.86, RAILING, sides=5)

        _pavilion_mast(model, roof, 6.36)

    connecting_base = aligned.intersection(box(lo - 1, -3.48, hi + 1, 3.48))
    base = affinity.translate(
        affinity.rotate(connecting_base, angle, origin=(0, 0), use_radians=True), x0, z0,
    )
    _pavilion_wall(model, base, -0.46, 0.19, "#8c9996")
    _pavilion_top(model, base, 0.19, "#748581")
