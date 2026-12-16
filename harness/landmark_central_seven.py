"""Europa's shopping passage and the street elevations of Vaidila and Kasiulis."""

from math import hypot, pi, sin

from shapely.geometry import LineString, Point, Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_palaces import _pitched


def _roof_strip(surface, a, b, y, width, color):
    dx, dz = b[0] - a[0], b[1] - a[1]
    length = hypot(dx, dz)
    nx, nz = dz * width / (2 * length), -dx * width / (2 * length)
    surface.face(
        color, [(x + sign * nx, y, z + sign * nz) for (x, z), sign in ((a, 1), (b, 1), (b, -1), (a, -1))]
    )


def _atrium(surface, anchors, eave):
    # The exposed glass tapers and bends between the two solid roof ranges.
    sections = []
    for i in range(8):
        north, south = anchors[f"north{i}"], anchors[f"south{i}"]
        next_n, next_s = anchors[f"north{i + 1}"], anchors[f"south{i + 1}"]
        for j in range(3):
            along = j / 3
            sections.append(
                tuple(
                    [p[0] + (q[0] - p[0]) * along, p[1] + (q[1] - p[1]) * along]
                    for p, q in ((north, next_n), (south, next_s))
                )
            )
    sections.append((anchors["north8"], anchors["south8"]))

    def point(pair, fraction, lift=0):
        n, s = pair
        h = eave + 2.45 * sin(pi * fraction) + lift
        return [n[0] + fraction * (s[0] - n[0]), h, n[1] + fraction * (s[1] - n[1])]

    for left, right in zip(sections, sections[1:]):
        for j in range(8):
            low, high = j / 8, (j + 1) / 8
            corners = [point(left, low), point(right, low), point(right, high), point(left, high)]
            shade = ("#8eafaf", "#82a7a9", "#80a3a5", "#9abbbc")[(j // 2) % 4]
            surface.face(shade, corners)
            surface.face(
                "#677e80",
                [
                    point(left, low, 0.035),
                    point(right, low, 0.035),
                    point(right, low + 0.012, 0.035),
                    point(left, low + 0.012, 0.035),
                ],
            )
            rib = [[p[0] + 0.10, p[1] + 0.03, p[2]] for p in (corners[0], corners[3])]
            surface.face("#a7c0be", [corners[0], *rib, corners[3]])
    for end in (sections[0], sections[-1]):
        surface.face("#688f98", [point(end, 0), *[point(end, j / 8) for j in range(1, 9)]])


def europa_mall(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.25)
    top = frame["height"] - 2.5
    surface.prism(outline.exterior.coords, -1.5, top, "#abafb0", "#5a6261")
    for wall in _sides(outline.exterior.coords):
        # The south frontage follows the curved avenue edge. The eastern return
        # encloses the glazed entrance facing Europa Square.
        if wall.nz < 0.15 and wall.nx < 0.65:
            continue
        surface.wall(wall, 0, 1, -0.65, 4.7, "#566e73", 0.065)
        count = max(1, round(wall.length / 2.0))
        for i in range(count):
            at = i / count
            surface.wall(wall, at, min(1, at + 0.10 / wall.length), -0.65, 4.7, "#a9b5b4", 0.085)
        surface.wall(wall, 0, 1, 4.68, 5.1, "#454e50", 0.11)
        surface.wall(wall, 0, 1, 5.1, top - 2.5, "#a6aaac", 0.13)
        for i in range(max(1, round(wall.length / 1.7))):
            at = i * 1.7 / wall.length
            surface.wall(wall, at, min(1, at + 0.06 / wall.length), 5.1, top - 2.5, "#8c9295", 0.16)
        surface.wall(wall, 0, 1, top - 2.55, top - 0.38, "#e1e2de", 0.04)
        surface.wall(wall, 0, 1, top - 0.22, top + 0.13, "#7d8584", 0.11)
    _atrium(surface, frame["anchors"], top + 0.1)
    # Low grouped plant outside the glazed passage, visible on the aerial image.
    plant = frame["anchors"]["south2"]
    for i in range(3):
        model.box([plant[0] + i * 2.7, top + 0.55, plant[1] + 4.1], [2.4, 1.1, 3.0], "#a1a5a0", -0.16)
    surface.finish(model)


def europa_parking(model, frame):
    s = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.18)
    h = frame["height"]
    s.prism(outline.exterior.coords, -1.4, h, "#a6aaa6", "#a3a29c")
    for side in _sides(outline.exterior.coords):
        if side.length < 3:
            continue
        for floor in range(5):
            bottom = floor * h / 5 + 0.90
            s.wall(side, 0.005, 0.995, bottom, bottom + 2.0, "#555d60", 0.045)
        columns = max(1, round(side.length / 6))
        for i in range(columns + 1):
            at = i / columns
            s.wall(
                side,
                max(0, at - 0.25 / side.length),
                min(1, at + 0.25 / side.length),
                -0.5,
                h,
                "#c8cac5",
                0.08,
            )
    a = frame["anchors"]
    # Reconcile the commercial building and parking outlines within this GRPK
    # footprint. Stripes remain on the part identified as parking in OSM.
    deck = Polygon([a["deckNW"], a["deckNE"], a["inner"], a["deckSW"]]).intersection(outline)
    top = max(getattr(deck, "geoms", [deck]), key=lambda p: p.area)
    s.roof(top.exterior.coords, h + 0.025, "#b2b1aa")
    edge = _Side(a["deckNW"], a["deckNE"])
    sign = 1 if top.contains(Point(edge.at(0.5, 2))) else -1
    for i in range(1, int(edge.length / 2.6)):
        for distance in (2, 13, 19, 30):
            start = edge.at(i * 2.6 / edge.length, sign * distance)
            end = edge.at(i * 2.6 / edge.length, sign * (distance + 4.8))
            if top.covers(LineString([start, end])):
                _roof_strip(s, start, end, h + 0.07, 0.14, "#deddd0")
    for at in (0.16, 0.81):
        x, z = edge.at(at, sign * 10)
        model.box([x, h + 1.25, z], [9.1, 2.5, 5.5], "#919495", edge.yaw)
        model.box([x, h + 2.55, z], [9.4, 0.15, 5.8], "#747b7c", edge.yaw)
    s.finish(model)


def vaidila_theatre(model, frame):
    s = _Surfaces()
    footprint = Polygon(frame["ring"]).simplify(0.10)
    ring = footprint.exterior.coords
    h = 11.6
    brick, trim, metal = "#c5b492", "#d4c6a9", "#93989a"
    s.prism(ring, -1.0, h, brick, metal)
    _pitched(s, footprint, h, 2.0, metal)
    for side in _sides(ring):
        bays = int((side.length + 0.7) / 3.25)
        for i in range(bays):
            pos = (i + 0.5) / bays
            if side.nx < -0.60 or side.nz > 0.7:
                _window(s, side, pos, 1.16, 1.18, 2.18)
                _arch(s, side, pos, 1.66, 5.55, 8.44, trim, 0.09)
                _arch(s, side, pos, 1.32, 5.70, 8.42, "#515453", 0.12)
                s.wall(side, pos - 0.040 / side.length, pos + 0.040 / side.length, 5.70, 8.94, trim, 0.145)
                s.wall(side, pos - 0.72 / side.length, pos + 0.72 / side.length, 5.50, 5.66, trim, 0.15)
                if i % 2 == 0:
                    s.wall(
                        side,
                        pos - 0.30 / side.length,
                        pos + 0.30 / side.length,
                        9.98,
                        10.72,
                        "#97886e",
                        0.075,
                    )
            else:
                for floor in range(2):
                    _window(s, side, pos, 1.22, 1.1 + floor * 4.4, 2.3)
        if side.length > 1:
            s.wall(side, 0, 1, 4.08, 4.27, trim, 0.11)
            s.wall(side, 0, 1, h - 0.38, h - 0.18, trim, 0.15)
            s.wall(side, 0, 1, h - 0.13, h + 0.04, "#b0a590", 0.26)
    x, z = frame["anchors"]["turret"]
    # The chamfer at the street/court corner carries a polygonal balcony and
    # a pointed metal cap. Its pointed skyline is visible in the route archive.
    model.cylinder([x, 7.4, z], 1.65, 1.48, 6.65, brick, 8)
    model.cylinder([x, 4.54, z], 1.94, 1.60, 0.53, trim, 8)
    model.cylinder([x, 10.77, z], 1.86, 1.68, 0.37, trim, 8)
    model.cylinder([x, 11.38, z], 1.59, 1.66, 0.94, brick, 8)
    model.cylinder([x, 13.43, z], 0.05, 1.71, 3.55, metal, 8)
    model.cylinder([x, 15.38, z], 0.025, 0.052, 0.56, "#525b5b", 8)
    for wall in _sides(Point(x, z).buffer(1.65, quad_segs=2).exterior.coords):
        _arch(s, wall, 0.5, 0.68, 6.05, 8.65, "#585751", 0.065)
    s.finish(model)


def kasiulis_museum(model, frame):
    s = _Surfaces()
    footprint = Polygon(frame["ring"]).simplify(0.09)
    h = 8.55
    wall_color, stone, roof = "#e5ded2", "#e7dfd1", "#a5a8aa"
    s.prism(footprint.exterior.coords, -1.25, h, wall_color, roof)
    _pitched(s, footprint, h, 2.55, roof)
    for side in _sides(footprint.exterior.coords):
        bays = round(side.length / 3.15)
        for i in range(bays):
            for floor in range(2):
                _window(s, side, (i + 0.5) / bays, 1.23, 0.82 + 4.0 * floor, 1.85)
        if side.length > 1:
            s.wall(side, 0, 1, 0, 0.45, "#a5a49d", 0.08)
            s.wall(side, 0, 1, h - 0.33, h + 0.04, stone, 0.15)
    a = frame["anchors"]
    front = _Side(a["frontWest"], a["frontEast"])
    for u in (0.045, 0.355, 0.645, 0.955):
        x, z = front.at(u, 0.16)
        model.cylinder([x, 4.38, z], 0.30, 0.42, 7.55, stone, 16)
        model.cylinder([x, 0.72, z], 0.52, 0.56, 0.27, "#d1c9b9", 16)
        model.cylinder([x, 8.15, z], 0.48, 0.41, 0.30, stone, 16)
    front.box(model, 0.5, 0.22, 8.47, [front.length + 0.56, 0.61, 0.80], stone)
    face_top = 9.02
    for w, base, rise, color, offset in (
        (front.length + 0.9, face_top, 3.25, "#b9b3a5", 0.24),
        (front.length + 0.25, face_top + 0.10, 2.88, stone, 0.28),
        (front.length - 0.9, face_top + 0.32, 2.40, "#d7cdbb", 0.31),
    ):
        _pediment(s, front, 0.5, w, base, rise, color, offset)
    front.box(model, 0.5, 0.22, 9.01, [front.length + 1.0, 0.22, 0.85], stone)
    for half in (0, 1):
        start, mid = front.at(half, 0.23), front.at(0.5, 0.23)
        bstart, bmid = front.at(half, -7), front.at(0.5, -7)
        s.face(
            roof,
            [
                (start[0], face_top, start[1]),
                (mid[0], 12.27, mid[1]),
                (bmid[0], 10.9, bmid[1]),
                (bstart[0], h, bstart[1]),
            ],
        )
    s.finish(model)
