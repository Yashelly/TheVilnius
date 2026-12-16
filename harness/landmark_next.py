"""Model three Vilnius landmarks using their mapped outlines and exterior references."""

from collections import defaultdict
from math import atan2, cos, hypot, pi, sin, sqrt

from shapely import constrained_delaunay_triangles, set_precision
from shapely.errors import GEOSException
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

_STONE = "#c9c7bc"
_DARK = "#383d3d"
_GLASS = ("#4e6774", "#617b89", "#718995", "#8ba0a7")


class _Surfaces:
    """Collect flat surfaces by material before adding them to the model."""

    def __init__(self):
        self.batches = defaultdict(lambda: ([], []))

    def face(self, color, points):
        vertices, triangles = self.batches[color]
        first = len(vertices)
        vertices.extend(points)
        triangles.extend((first, first + i, first + i + 1) for i in range(1, len(points) - 1))

    def roof(self, ring, level, color):
        polygon = Polygon(ring)
        try:
            triangles = constrained_delaunay_triangles(polygon)
        except GEOSException:
            # A near-collinear vertex can stop GEOS's ear clipping ("Unable to find a convex corner"), e.g. when a reused
            # recipe meets a slightly different local metre scale. Snap to 1 mm and drop repeated points, then retry;
            # an outline that triangulates already never reaches this path, so existing models are unchanged.
            snapped = set_precision(polygon, 0.001)
            triangles = constrained_delaunay_triangles(orient(snapped, sign=1) if not snapped.is_empty else polygon)
        for triangle in triangles.geoms:
            points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
            self.face(color, [(x, level, z) for x, z in points])

    def prism(self, ring, low, high, walls, roof):
        for side in _sides(ring):
            self.wall(side, 0, 1, low, high, walls)
        self.roof(ring, high, roof)

    def wall(self, side, start, end, low, high, color, offset=0):
        a = side.at(start, offset)
        b = side.at(end, offset)
        self.face(color, [(a[0], low, a[1]), (b[0], low, b[1]),
                          (b[0], high, b[1]), (a[0], high, a[1])])

    def finish(self, model):
        for color, (vertices, triangles) in self.batches.items():
            model.mesh(vertices, triangles, color)


class _Side:
    def __init__(self, a, b):
        self.a, self.b = a, b
        self.dx, self.dz = b[0] - a[0], b[1] - a[1]
        self.length = hypot(self.dx, self.dz)
        self.nx, self.nz = self.dz / self.length, -self.dx / self.length
        self.yaw = -atan2(self.dz, self.dx)

    def at(self, fraction, offset=0):
        return (self.a[0] + self.dx * fraction + self.nx * offset,
                self.a[1] + self.dz * fraction + self.nz * offset)

    def box(self, model, fraction, offset, level, size, color):
        x, z = self.at(fraction, offset)
        model.box([x, level, z], size, color, yaw=self.yaw)


def _sides(ring):
    points = list(orient(Polygon(ring), sign=1).exterior.coords)
    return [_Side(a, b) for a, b in zip(points, points[1:]) if a != b]


def _scaled(ring, scale):
    return [(x * scale, z * scale) for x, z in ring]


def _glazing(surfaces, side, bottom, top, rows, bay_width, edge=0.1, offset=0.03, palette=_GLASS):
    columns = max(1, round(side.length / bay_width))
    storey = (top - bottom) / rows
    for row in range(rows):
        low = bottom + storey * row
        for column in range(columns):
            a = (column + edge) / columns
            b = (column + 1 - edge) / columns
            lateral = 0.5 - 0.5 * cos(pi * (column + 0.5) / columns)
            sky = (row + 0.5) / rows
            reflection = 0.14 + 0.57 * sky + 0.21 * lateral + 0.06 * side.nz
            color = palette[round(reflection * (len(palette) - 1))]
            surfaces.wall(side, a, b, low + storey * 0.13, low + storey * 0.84, color, offset)


def hotel(model, frame):
    """Build the original hotel slab over the full cadastral podium."""
    surfaces = _Surfaces()
    podium = frame["ring"]
    tower = frame["part_rings"]["tower"]
    tags = frame.get("part_attributes", {}).get("tower", {})
    podium_top = float(tags.get("min_height", 10))
    top = frame["height"]
    crown_base = top - 7
    surfaces.prism(podium, -1.5, podium_top, "#92928a", "#797d79")
    for side in _sides(podium):
        if side.length < 6:
            continue
        surfaces.wall(side, 0, 1, podium_top - 1.1, podium_top, _STONE, 0.05)
        if side.nz > 0.15 or side.nx > 0.6:
            surfaces.wall(side, 0, 1, 0.6, podium_top - 1.1, _DARK, 0.04)
            _glazing(surfaces, side, 0.8, podium_top - 1.4, 2, 3.2, 0.035, 0.07)
        else:
            _glazing(surfaces, side, 1.5, podium_top - 1.4, 2, 4.5)

    surfaces.prism(tower, podium_top, top, "#bcbab2", "#525a5c")
    floors = int(tags.get("building:levels", 21)) - 2
    for side in _sides(tower):
        if side.length > 20:
            surfaces.wall(side, 0.025, 0.975, podium_top + 0.9, crown_base, "#858b8a", 0.03)
            _glazing(surfaces, side, podium_top + 1, crown_base, floors, 3.15, 0.11, 0.06)
            for floor in range(1, floors + 1):
                level = podium_top + 1 + (crown_base - podium_top - 1) * floor / floors
                surfaces.wall(side, 0.012, 0.988, level - 0.2, level + 0.12, "#d5d1c7", 0.08)
        else:
            surfaces.wall(side, 0.38, 0.62, podium_top + 1, crown_base, "#777e7a", 0.04)
            _glazing(surfaces, side, podium_top + 1, crown_base, floors, 2.8)
        surfaces.wall(side, 0, 1, crown_base, top - 1.2, "#343e42", 0.05)
        _glazing(surfaces, side, crown_base, top - 1, 1, 2.15, 0.055, 0.09)
        surfaces.wall(side, 0, 1, top - 1.05, top, "#b9b9af", 0.1)
    surfaces.finish(model)


def hotel_annex(model, frame):
    """Build the eight-storey glazed hotel addition and its dark street base."""
    surfaces = _Surfaces()
    ring, top = frame["ring"], frame["height"]
    podium = 4
    surfaces.prism(ring, -1.5, top, "#466171", "#576362")
    for side in _sides(ring):
        surfaces.wall(side, 0, 1, 0, podium, _DARK, 0.02)
        _glazing(surfaces, side, -0.3, podium - 0.25, 1, 3.2, 0.065, 0.06)
        surfaces.wall(side, 0, 1, podium - 0.28, podium + 0.28, "#979c96", 0.1)
        _glazing(surfaces, side, podium, top - 0.5, 7, 1.8, 0.07, 0.06)
        fins = max(1, round(side.length / 1.8))
        for i in range(1, fins):
            if side.nz > 0 or i % 3 != 1:
                side.box(model, i / fins, 0.11, (podium + top - 0.5) / 2,
                         [0.11, top - 0.5 - podium, 0.22], "#a3afb0")
        surfaces.wall(side, 0, 1, top - 0.52, top, "#a2a9a7", 0.07)
    surfaces.finish(model)


def _opening(surfaces, side, center, width, bottom, spring, color, offset):
    height = width * 0.56
    half = width / side.length / 2
    profile = [(center - half, bottom), (center + half, bottom)]
    profile.extend((center + half * cos(pi * i / 8), spring + height * sin(pi * i / 8))
                   for i in range(9))
    surfaces.face(color, [(x, y, z) for fraction, y in profile
                          for x, z in [side.at(fraction, offset)]])


def gediminas(model, frame):
    """Follow the extant octagonal ruin, its stone base and the flag over the parapet."""
    surfaces = _Surfaces()
    raw_ring, top = frame["ring"], frame["height"]
    # The cadastral ring has a small rounded projection. Retain the eight main tower facets.
    ring = list(Polygon(raw_ring).simplify(0.9, preserve_topology=True).exterior.coords)
    if len(ring) > 9:
        ring = list(Polygon(raw_ring).simplify(1.25, preserve_topology=True).exterior.coords)
    deck = top - 1.65
    brick = ("#9b5140", "#aa5a47", "#a55843", "#b2634e", "#a15a4a")
    masonry = ("#82766c", "#a29481", "#736c64", "#b7a593", "#8e8371")
    surfaces.prism(raw_ring, -2.5, 4.1, "#84786b", "#82736a")
    surfaces.prism(ring, 4.1, deck, brick[0], "#726760")
    parapet = _scaled(ring, 1.025)
    inside = _scaled(ring, 0.90)
    for index, (wall, outer, inner) in enumerate(zip(_sides(ring), _sides(parapet), _sides(inside))):
        for row in range(12):
            low = -0.4 + row * 0.38
            cols = 8
            for column in range(cols):
                stagger = 0.5 * (row % 2)
                start = max(0, (column - stagger) / (cols - stagger))
                end = min(1, (column + 0.94 - stagger) / (cols - stagger))
                surfaces.wall(wall, start, end, low, low + 0.31,
                              masonry[(column * 13 + row * 17 + index) % len(masonry)], 0.055)
        brick_rows = 26
        columns = 10
        for row in range(brick_rows):
            low = 4.1 + (deck - 4.1) * row / brick_rows
            high = 4.1 + (deck - 4.1) * (row + 0.92) / brick_rows
            for column in range(columns):
                stagger = 0.5 * (row % 2)
                start = max(0, (column - stagger) / (columns - stagger))
                end = min(1, (column + 0.96 - stagger) / (columns - stagger))
                surfaces.wall(wall, start, end, low, high,
                              brick[(column * 11 + row * 17 + index) % len(brick)], 0.028)
        if wall.nz > 0.5 or wall.nx > 0.7:
            _opening(surfaces, wall, 0.53, 1.6, 0, 2.75, "#92705b", 0.11)
            _opening(surfaces, wall, 0.53, 1.26, 0, 2.64, "#3d3028", 0.13)
        for center, width, bottom in ((0.51, 0.77, 7.5), (0.50, 0.96, 13.2)):
            _opening(surfaces, wall, center, width + 0.34, bottom - 0.15,
                     bottom + 1.35, "#c07a59", 0.062)
            _opening(surfaces, wall, center, width, bottom, bottom + 1.29, "#382b26", 0.083)
        surfaces.prism([outer.at(0), outer.at(1), inner.at(1), inner.at(0)],
                       deck - 0.22, top - 0.83, "#99503f", "#b97660")
        for a, b in ((0.02, 0.17), (0.32, 0.57), (0.72, 0.97)):
            surfaces.prism([outer.at(a), outer.at(b), inner.at(b), inner.at(a)],
                           top - 0.83, top, "#a85c49", "#ba7b63")
    flag_x, flag_z = -0.58, -0.65
    model.beam([flag_x, deck, flag_z], [flag_x, top + 5.3, flag_z], 0.07, "#4c4945")
    for stripe, color in enumerate(("#e9bb3a", "#366f50", "#a63b38")):
        upper = top + 5.1 - stripe * 0.53
        for i in range(12):
            a, b = i / 12, (i + 1) / 12

            def flag_point(t, y):
                return (flag_x + t * 3.3, y - 0.28 * t, flag_z + 0.19 * sin(7 * t) + 0.58 * t)

            surfaces.face(color, [flag_point(a, upper), flag_point(a, upper - 0.53),
                                  flag_point(b, upper - 0.53), flag_point(b, upper)])
    anchors = frame.get("anchors", {})
    for direction in ("north", "south"):
        keys = [f"wall_{direction}_{point}" for point in ("join", "turn", "end")]
        if not all(key in anchors for key in keys):
            continue
        path = [anchors[key] for key in keys]
        if direction == "north":
            extra = [f"wall_north_outer_{point}" for point in ("turn", "bend", "end")]
            if all(key in anchors for key in extra):
                path.extend(anchors[key] for key in extra)
        for i, (start, end) in enumerate(zip(path, path[1:])):
            segment = _Side(start, end)
            wall = [segment.at(0, 0.66), segment.at(1.015, 0.66),
                    segment.at(1.015, -0.66), segment.at(0, -0.66)]
            # Outer sections descend with the sampled hillside. Heights and the low
            # burial allowance are estimates; the alignment is the mapped wall.
            relative_ground = (0, 0, -1.8, -5.1, -3.5, -3.5) if direction == "north" else (0, 0, 0)
            low = min(relative_ground[i], relative_ground[i + 1]) - 2
            topline = min(relative_ground[i], relative_ground[i + 1]) + 2.3
            surfaces.prism(wall, low, topline, "#8b7967", "#a89680")
            for face in _sides(wall):
                columns = max(1, round(face.length / 1.15))
                for row in range(5):
                    bottom = topline - 0.42 * (row + 1)
                    for column in range(columns):
                        surfaces.wall(face, (column + 0.06) / columns, (column + 0.94) / columns,
                                      bottom, bottom + 0.35,
                                      masonry[(column * 11 + row * 7 + i) % len(masonry)], 0.035)
    # The mapped southern tower is a ruin, not a roofed building. Its footprint is observed;
    # the low remaining wall profile and height are estimates based on the hilltop references.
    if all(f"south_ruin_{i}" in anchors for i in range(4)):
        ring = [anchors[f"south_ruin_{i}"] for i in range(4)]
        for side in _sides(ring):
            wall = [side.at(0, 0.65), side.at(1, 0.65), side.at(1, -0.65), side.at(0, -0.65)]
            surfaces.prism(wall, 0.5, 3.2, "#887468", "#a29281")
    if "lift_top" in anchors and "lift_bottom" in anchors:
        top, bottom = anchors["lift_top"], anchors["lift_bottom"]
        rail = _Side(top, bottom)
        # Elevation relative to the tower foundation, sampled from the pilot terrain.
        # The track is a straight structural estimate along the mapped funicular line.
        for offset in (-0.75, 0.75):
            a, b = rail.at(0, offset), rail.at(1, offset)
            model.beam([a[0], -7.5, a[1]], [b[0], -41.7, b[1]], 0.07, "#858986", sides=4)
        for i in range(36):
            t = i / 35
            a, b = rail.at(t, -0.95), rail.at(t, 0.95)
            y = -7.58 - 34.2 * t
            model.beam([a[0], y, a[1]], [b[0], y, b[1]], 0.045, "#696b69", sides=4)
    surfaces.finish(model)


def gediminas_palace_ruin(model, frame):
    """Standing brick palace remains, with pointed open bays and a protective pitched roof."""
    surfaces = _Surfaces()
    ring = frame["ring"]
    brick = "#9d5a48"
    for side in _sides(ring):
        surfaces.wall(side, 0, 1, -1.5, 1.1, "#8e8274")
        surfaces.wall(side, 0, 1, 1.1, 2.4, brick)
        bays = max(1, round(side.length / 5.0))
        for bay in range(bays):
            left, right = bay / bays, (bay + 1) / bays
            width = right - left
            a, b = left + width * 0.17, right - width * 0.17
            mid = (a + b) / 2
            surfaces.wall(side, left, a, 2.4, 7.5, brick)
            surfaces.wall(side, b, right, 2.4, 7.5, brick)
            # The opening rises to a pointed apex; these masonry polygons frame the void.
            surfaces.face(brick, [(side.at(a)[0], 5.2, side.at(a)[1]),
                                  (side.at(a)[0], 7.5, side.at(a)[1]),
                                  (side.at(mid)[0], 7.5, side.at(mid)[1]),
                                  (side.at(mid)[0], 6.7, side.at(mid)[1])])
            surfaces.face(brick, [(side.at(mid)[0], 6.7, side.at(mid)[1]),
                                  (side.at(mid)[0], 7.5, side.at(mid)[1]),
                                  (side.at(b)[0], 7.5, side.at(b)[1]),
                                  (side.at(b)[0], 5.2, side.at(b)[1])])
    corners = list(Polygon(ring).minimum_rotated_rectangle.exterior.coords)[:4]
    if hypot(corners[1][0] - corners[0][0], corners[1][1] - corners[0][1]) < hypot(corners[2][0] - corners[1][0], corners[2][1] - corners[1][1]):
        corners = corners[1:] + corners[:1]
    a, b, c, d = corners
    mid_a = ((a[0] + d[0]) / 2, (a[1] + d[1]) / 2)
    mid_b = ((b[0] + c[0]) / 2, (b[1] + c[1]) / 2)
    for side in ((a, b, mid_b, mid_a), (d, mid_a, mid_b, c)):
        surfaces.face("#a75e47", [(x, 9.0 if (x, z) in (mid_a, mid_b) else 7.5, z) for x, z in side])
    surfaces.finish(model)


def gediminas_lift_station(model, frame):
    """Low grey service enclosure at the mapped upper funicular station."""
    surfaces = _Surfaces()
    ring = frame["ring"]
    for side in _sides(ring):
        if side.nz < -0.5 and side.length > 3:
            surfaces.wall(side, 0, 0.2, -1, 3.7, "#777b78")
            surfaces.wall(side, 0.8, 1, -1, 3.7, "#777b78")
            surfaces.wall(side, 0.2, 0.8, 2.7, 3.7, "#777b78")
        else:
            surfaces.wall(side, 0, 1, -1, 3.7, "#777b78")
    surfaces.roof(ring, 3.7, "#777b78")
    surfaces.finish(model)


def _opera_glass(surfaces, model, side, base, top):
    """Use a dark glazed plane with pendant strands beneath the external mullions."""
    bays = max(2, round(side.length / 2.5))
    span = top - base
    surfaces.wall(side, 0, 1, base, top, "#3b4744", 0.05)
    surfaces.wall(side, 0, 1, base + 0.41 * span, base + 0.69 * span, "#49473b", 0.065)
    surfaces.wall(side, 0, 1, base + 0.08 * span, base + 0.16 * span, "#55493b", 0.065)
    for bay in range(1, bays, 2):
        center = bay + 0.54
        hanger_top = base + 0.90 * span
        for strand in range(5):
            across = (center + (strand - 2) * 0.115) / bays
            length = span * (0.25 - 0.034 * abs(strand - 2))
            width = (0.045 if strand % 2 else 0.062) / bays
            shade = "#b47d41" if strand in (0, 4) else "#dbab61"
            surfaces.wall(side, across - width / 4, across + width / 4,
                          hanger_top - length, hanger_top, "#70573a", 0.075)
            for crystal in range(4):
                y = hanger_top - length * (crystal + 1) / 4
                surfaces.wall(side, across - width, across + width,
                              y, y + 0.17, shade, 0.09)
    for row in (0.16, 0.31, 0.47, 0.63, 0.78):
        level = base + span * row
        surfaces.wall(side, 0, 1, level, level + 0.12, "#2c3432", 0.14)
    for i in range(1, bays):
        side.box(model, i / bays, 0.16, (base + top) / 2,
                 [0.12, span, 0.14], "#2e3735")


class _OperaGrid:
    """Align the foyer and stage volumes to the cadastral footprint's principal axes."""

    def __init__(self, ring):
        axes = _sides(Polygon(ring).minimum_rotated_rectangle.exterior.coords)
        self.front = max(axes, key=lambda side: side.nx * 0.94 - side.nz * 0.34)
        self.center = Polygon(ring).centroid.coords[0]

    def at(self, across, forward):
        x, z = self.center
        return (x + across * self.front.dx / self.front.length + forward * self.front.nx,
                z + across * self.front.dz / self.front.length + forward * self.front.nz)

    def rect(self, left, right, back, front):
        return [self.at(left, back), self.at(right, back), self.at(right, front), self.at(left, front)]

    def box(self, model, across, forward, level, size, color):
        x, z = self.at(across, forward)
        model.box([x, level, z], size, color, yaw=self.front.yaw)


def opera(model, frame):
    """Build the glazed public rooms, dark upper bands and taller scenic stack."""
    surfaces = _Surfaces()
    ring = frame["ring"]
    grid = _OperaGrid(ring)
    baseline = frame["height"]
    foundation = baseline * 0.17
    lower_roof = baseline * 0.74
    foyer_roof = baseline
    hall_roof = baseline * 1.19
    stage_roof = baseline * 1.68
    stage = grid.rect(-7, 31, -39, -9)
    hall = grid.rect(-29, 32, -15, 16)

    surfaces.prism(ring, -3, foundation, "#adada5", "#a09f95")
    foyer_cutout = Polygon(grid.rect(-39, 29.5, 12, 39))
    remaining = Polygon(ring).difference(foyer_cutout)
    wings = remaining.geoms if remaining.geom_type == "MultiPolygon" else [remaining]
    for wing in wings:
        surfaces.prism(wing.exterior.coords, foundation, lower_roof, "#c0beb3", "#5a5b56")
    surfaces.prism(hall, lower_roof, hall_roof, "#3d4140", "#434743")
    surfaces.prism(stage, lower_roof, stage_roof, "#383c3b", "#464b47")
    for side in _sides(stage):
        if side.length > 20:
            for i in range(1, 13):
                side.box(model, i / 13, 0.1, (hall_roof + stage_roof) / 2,
                         [0.17, stage_roof - hall_roof, 0.23], "#4f5350")
        surfaces.wall(side, 0, 1, stage_roof - 0.6, stage_roof, "#555953", 0.07)

    # The principal glass wall faces the fountain on A. Vienuolio Street.
    foyer = grid.rect(-38, 29, 13, 29)
    surfaces.prism(foyer, foundation, foyer_roof, "#44494a", "#444742")
    for side in _sides(foyer):
        if side.nx < -0.75:
            continue
        _opera_glass(surfaces, model, side, foundation + 0.16, foyer_roof - 0.8)
        surfaces.wall(side, 0, 1, foundation - 0.42, foundation + 0.16, "#78766e", 0.12)
        surfaces.wall(side, 0, 1, foyer_roof - 1.2, foyer_roof + 0.4, "#323735", 0.14)

    # Ribbed white end block, set forward of the lower offices.
    grid.box(model, -43, 13, (foundation + foyer_roof) / 2,
             [9, foyer_roof - foundation, 29], "#d3d2c8")
    for i in range(16):
        grid.box(model, -47.45 + i * 0.57, 27.55, (foundation + foyer_roof) / 2,
                 [0.14, foyer_roof - foundation, 0.21], "#b4b6af")

    # Successive terraces and a shorter flight tight to the glazed entrance.
    grid.box(model, -4, 31.7, foundation - 0.36, [59, 0.72, 5.4], "#77746b")
    step_depth = (0.53, 0.53, 3.2, 0.55, 0.55, 2.4, 0.56, 0.56, 0.56)
    front = 34.4
    for step, depth in enumerate(step_depth):
        level = foundation * (9 - step) / 10
        grid.box(model, -4 + step * 0.48, front + depth / 2, level / 2,
                 [51 - step * 1.65, level, depth], "#999288")
        front += depth

    for i, rise in enumerate((0.3, 1.3, 2.1, 2.6, 2.12, 1.4, 0.64)):
        grid.box(model, -5 + 5.3 * i, -12, stage_roof + rise * 0.5,
                 [2.4, rise, 3.6], "#353b3a")
    surfaces.finish(model)
