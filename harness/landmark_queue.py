"""Vilnius station district, museums and television tower, in local metres."""

from math import atan2, cos, hypot, pi, sin, sqrt

from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .landmark_next import _glazing, _opening, _Side, _sides, _Surfaces


class _Grid:
    """Across and forward axes obtained from the footprint and a facade bearing."""

    def __init__(self, ring, forward):
        axes = _sides(Polygon(ring).minimum_rotated_rectangle.exterior.coords)
        self.front = max(axes, key=lambda s: s.nx * forward[0] + s.nz * forward[1])
        self.ux, self.uz = -self.front.nz, self.front.nx
        self.vx, self.vz = self.front.nx, self.front.nz
        self.yaw = -atan2(self.uz, self.ux)

    def xy(self, u, v):
        return u * self.ux + v * self.vx, u * self.uz + v * self.vz

    def point(self, u, v, y):
        x, z = self.xy(u, v)
        return x, y, z

    def ring(self, points):
        return [self.xy(u, v) for u, v in points]

    def box(self, model, u, v, y, size, color):
        model.box(self.point(u, v, y), size, color, self.yaw)

    def face(self, surfaces, coords, color):
        surfaces.face(color, [self.point(u, v, y) for u, v, y in coords])


def _roof(grid, surfaces, left, right, back, front, eave, peak, color, end):
    """Gable with its ridge running across the short ends of a hall."""
    middle = (left + right) / 2
    for v in (back, front):
        grid.face(surfaces, [(left, v, eave), (right, v, eave), (middle, v, peak)], end)
    grid.face(
        surfaces, [(left, back, eave), (left, front, eave), (middle, front, peak), (middle, back, peak)], color
    )
    grid.face(
        surfaces,
        [(middle, back, peak), (middle, front, peak), (right, front, eave), (right, back, eave)],
        color,
    )


def railway_station(model, frame):
    grid = _Grid(frame["ring"], (-0.53, -0.85))
    s = _Surfaces()
    plaster, trim, glass, slate = "#d6c6ab", "#efe2c8", "#374a50", "#5d666c"
    s.prism(frame["ring"], -1.3, 7.8, plaster, slate)
    for side in _sides(frame["ring"]):
        if side.length < 6:
            continue
        bays = max(1, round(side.length / 4.1))
        for i in range(bays):
            _opening(s, side, (i + 0.5) / bays, 1.65, 1.1, 4.15, glass, 0.045)
        s.wall(side, 0, 1, 7.3, 7.72, trim, 0.1)
    # The long lower wings and central projections are measured on way 4871081.
    grid.box(model, 0, 3.1, 9.7, [48.6, 4.0, 35.8], plaster)
    grid.box(model, 0, 2.8, 12.8, [21, 6.6, 36], plaster)
    grid.box(model, 0, 2.8, 16.25, [22.1, 0.65, 37.3], trim)
    _roof(grid, s, -11, 11, -15.6, 21.5, 16.55, 20.8, slate, plaster)
    grid.face(s, [(-11, 21.55, 16.55), (11, 21.55, 16.55), (0, 21.55, 20.8)], trim)
    grid.face(s, [(-9.2, 21.6, 16.95), (9.2, 21.6, 16.95), (0, 21.6, 20.25)], plaster)
    main = _Side(grid.xy(-10.5, 21.1), grid.xy(10.5, 21.1))
    # _Side's exterior normal faces this forecourt when it runs left to right.
    _opening(s, main, 0.5, 6.3, 0.3, 8.85, trim, 0.14)
    _opening(s, main, 0.5, 5.6, 0.35, 8.85, glass, 0.17)
    for u in (-1.6, 0, 1.6):
        grid.box(model, u, 21.34, 4.55, [0.09, 8.35, 0.1], trim)
    for y in (2.9, 5.25, 7.6):
        grid.box(model, 0, 21.35, y, [5.45, 0.1, 0.12], trim)
    # Paired classical columns and cornices frame the recessed clock window.
    for sign in (-1, 1):
        grid.box(model, sign * 15.3, 22.55, 11.45, [17.6, 0.85, 5.45], trim)
        for u in (8.5, 10.5, 21.5, 23.5):
            model.cylinder(grid.point(sign * u, 24.2, 5.9), 0.61, 0.71, 10.2, trim, 16)
            grid.box(model, sign * u, 24.2, 0.72, [1.72, 0.88, 1.72], trim)
            grid.box(model, sign * u, 24.2, 10.99, [1.75, 0.64, 1.75], trim)
    clock = [grid.point(cos(i * pi / 16) * 0.76, 21.43, 9.75 + sin(i * pi / 16) * 0.76) for i in range(32)]
    s.face("#efece1", clock)
    model.beam(grid.point(0, 21.49, 9.75), grid.point(0, 21.49, 10.27), 0.052, "#26373c")
    model.beam(grid.point(0, 21.49, 9.75), grid.point(0.38, 21.49, 9.56), 0.052, "#26373c")
    s.finish(model)


def _concourse_entry(model, grid, x, z):
    def opening(across, forward, y, size, color):
        model.box(
            [x + across * grid.ux - forward * grid.vx, y, z + across * grid.uz - forward * grid.vz],
            size,
            color,
            grid.yaw,
        )

    opening(0, 0.35, 1.92, [5.8, 3.8, 0.26], "#404a48")
    opening(0, 1.15, 3.77, [5.98, 0.24, 2.4], "#a4a69e")
    for u in (-1.12, 1.12):
        opening(u, 0.52, 1.64, [2.08, 3.10, 0.10], "#627980")
        opening(u, 0.59, 1.20, [0.08, 2.25, 0.12], "#b8beb4")
    opening(0, 0.56, 3.32, [4.38, 0.40, 0.10], "#768c8c")
    for u in (-2.67, 2.67):
        opening(u, 0.59, 1.66, [0.34, 3.26, 0.60], "#c4beb0")


def bus_station(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    grid = _Grid(ring, (-0.86, 0.51))
    s.prism(ring, -1.1, 8.8, "#a9a69a", "#777a74")
    for side in _sides(Polygon(ring).simplify(0.65).exterior.coords):
        if side.length < 5:
            continue
        s.wall(side, 0, 1, 1.1, 3.8, "#77796f", 0.03)
        _glazing(s, side, 0.75, 3.85, 1, 3.2, 0.09, 0.07)
        s.wall(side, 0, 1, 4.05, 4.95, "#d1cbb9", 0.13)
        s.wall(side, 0, 1, 5, 7.05, "#35464a", 0.05)
        _glazing(s, side, 4.88, 7.26, 1, 2.4, 0.035, 0.075)
        s.wall(side, 0, 1, 7.1, 8.8, "#d5d0be", 0.16)
    # Three blue rooftop fins over the continuous two-storey glazing.
    for u in (-27, -21, -15):
        for v in (-8, 8):
            grid.face(s, [(u - 1.6, v, 8.8), (u + 1.6, v, 10.45), (u + 1.6, v, 8.8)], "#506677")
        grid.face(
            s, [(u - 1.6, -8, 8.8), (u + 1.6, -8, 10.45), (u + 1.6, 8, 10.45), (u - 1.6, 8, 8.8)], "#607d9a"
        )
        grid.face(
            s, [(u + 1.6, -8, 8.8), (u + 1.6, -8, 10.45), (u + 1.6, 8, 10.45), (u + 1.6, 8, 8.8)], "#34495c"
        )
    for name in ("entrance_west", "entrance_middle", "entrance_east"):
        x, z = frame["anchors"][name]
        model.box([x + 0.10 * grid.vx, 1.53, z + 0.10 * grid.vz], [2.65, 3, 0.22], "#3d5155", grid.yaw)
    # The street entrance faces the opposite side of the concourse from the
    # boarding edge. Recessed paired doors and a transom sit under the fascia.
    for name in ("street_door_north", "street_door_south"):
        x, z = frame["anchors"][name]

        _concourse_entry(model, grid, x, z)
    s.finish(model)


def hales_market(model, frame):
    s = _Surfaces()
    # The principal hall runs north-west to south-east. Its lower parking
    # extension occupies the rest of the mapped market footprint.
    grid = _Grid(frame["ring"], (-0.49, -0.87))
    # Use the long west wall for the historic hall axis. The bounding rectangle
    # also includes the irregular rear extension and is not aligned to the hall.
    x1, z1 = frame["anchors"]["pylimo_north"]
    x2, z2 = frame["anchors"]["pylimo_south"]
    length = hypot(x2 - x1, z2 - z1)
    grid.vx, grid.vz = (x2 - x1) / length, (z2 - z1) / length
    grid.ux, grid.uz = grid.vz, -grid.vx
    grid.yaw = -atan2(grid.uz, grid.ux)
    brick, stone, metal = "#baa16d", "#d5bc8b", "#606c68"
    hall = grid.ring([(-32, -70), (3, -70), (3, 2), (-32, 2)])
    site = Polygon(frame["ring"])
    s.prism(frame["ring"], -1.2, 0.35, "#a69b83", "#a5a398")
    # Removing the ramp/parking volume from the base of the historic range
    # keeps the entrance stair and the lower portions of the end windows open.
    rear = site.difference(Polygon(hall).buffer(1.2))
    for part in getattr(rear, "geoms", (rear,)):
        if part.area > 12:
            s.prism(part.exterior.coords, 0.35, 4.6, "#a69b83", "#aaa99e")
    s.prism(hall, -0.8, 8.8, brick, metal)
    for side in _sides(hall):
        if side.length > 40:
            count = 15
            for i in range(count):
                s.wall(side, (i + 0.16) / count, (i + 0.84) / count, 3.2, 7.2, "#526264", 0.08)
                if i % 3 == 0:
                    side.box(model, i / count, 0.12, 5.7, [0.55, 7, 0.48], stone)
    # Raised clerestory and two ridge lights distinguish the basilican section.
    center = -14.5
    grid.box(model, center, -34, 9.37, [20.0, 1.28, 72.0], "#627575")
    _roof(grid, s, -24.6, -4.4, -70, 2, 10, 12.7, metal, brick)
    for v in (-47, -21):
        grid.box(model, center, v, 12.73, [2.1, 0.42, 4.7], "#8c9792")
    for v in (-70, 2):
        side = _Side(grid.xy(-32, v), grid.xy(3, v)) if v < 0 else _Side(grid.xy(3, v), grid.xy(-32, v))
        for i in range(3):
            _opening(s, side, (i + 0.5) / 3, 8.7, 2.45, 6.45, stone, 0.10)
            _opening(s, side, (i + 0.5) / 3, 7.9, 2.65, 6.35, "#596465", 0.16)
            for delta in (-0.18, 0, 0.18):
                side.box(model, (i + 0.5 + delta) / 3, 0.23, 5.45, [0.14, 5.6, 0.14], metal)
        s.wall(side, 0, 1, 8.45, 8.8, stone, 0.20)
    # The mapped side entry lies on the long Pylimo frontage.
    for i in range(5):
        grid.box(model, -32.35 - 0.34 * i, -36.8, 0.89 - i * 0.14, [0.48, 0.24, 4.95], stone)
    grid.box(model, -32.12, -36.8, 2.1, [0.19, 3.8, 3.6], "#455555")
    grid.box(model, -32.25, -36.8, 2.05, [0.18, 3.5, 0.11], stone)
    s.finish(model)


def national_gallery(model, frame):
    s = _Surfaces()
    grid = _Grid(frame["ring"], (-0.47, 0.88))
    grid.ux, grid.uz = -grid.ux, -grid.uz
    grid.yaw = -atan2(grid.uz, grid.ux)
    s.prism(frame["ring"], -1.25, 0.78, "#b2b0a5", "#c3c0b5")
    rear = grid.ring([(-53, -27), (53, -27), (53, -4), (-53, -4)])
    s.prism(rear, 0.78, 3.9, "#747b7b", "#9da5a2")
    for row in (-20, -11):
        for i in range(8):
            grid.box(model, -48 + i * 4.15, row, 4.17, [0.95, 0.58, 4.5], "#cad1c9")
    # The original galleries occupy the eastern half of the 2009 podium.
    for left, right, front in [(-14, 1.3, 18), (1.6, 16.9, 22), (17.2, 32, 25), (32.3, 42.4, 23.5)]:
        wing = grid.ring([(left, -11), (right, -11), (right, front), (left, front)])
        inner = grid.ring(
            [(left + 0.7, -11), (right - 0.7, -11), (right - 0.7, front - 3.8), (left + 0.7, front - 3.8)]
        )
        s.prism(inner, 0.78, 6.45, "#516369", "#798687")
        for side in _sides(inner):
            _glazing(s, side, 1, 6.45, 1, 1.6, 0.035, 0.06)
        grid.box(model, left + 1.25, front - 1.55, 3.6, [1.15, 5.75, 2.1], "#cecbbd")
        s.prism(wing, 6.45, frame["height"] + 2.55, "#e1ddd2", "#878982")
        grid.box(model, (left + right) / 2, front, 6.53, [right - left, 0.18, 0.18], "#adaea6")
    # The broad stair borders the east end of the halls.
    for i in range(18):
        grid.box(model, 46.8, 10 + i * 0.48, 3.62 - i * 0.16, [9.8, 0.4, 0.62], "#c0beb1")
    # The museum's visitor guide shows a ground-floor glazed entrance on the
    # sculpture side. The plaza reaches it from the side of the main stair.
    grid.box(model, 46.5, 0, 2.37, [12.2, 3.2, 21], "#6c7271")
    grid.box(model, 46.65, 0, 4.18, [12.7, 0.62, 21.7], "#dad5c6")
    grid.box(model, 53.42, 0.7, 0.89, [2.4, 0.22, 8.3], "#c3c4b8")
    grid.box(model, 54.45, 0.7, 0.82, [0.48, 0.17, 7.8], "#d9d7c8")
    for v in (-1.9, 2.15):
        grid.box(model, 52.68, v, 2.39, [0.22, 2.9, 2.84], "#b9c3c0")
        for leaf in (-0.66, 0.66):
            grid.box(model, 52.83, v + leaf, 2.4, [0.1, 2.66, 1.24], "#344c54")
            grid.box(model, 52.91, v + leaf * 0.35, 2.18, [0.09, 0.6, 0.065], "#d5d9cd")
    # Low ramp to the left of the single threshold, as described by the museum.
    grid.face(s, [(52.8, -4.5, 1.005), (54.6, -4.5, 1.005), (54.6, -7.2, 0.79), (52.8, -7.2, 0.79)], "#c3c4b8")
    for index in ("west", "east"):
        a, b = frame["anchors"][index + "_a"], frame["anchors"][index + "_b"]
        side = _Side(a, b)
        corners = [side.at(0, -2.25), side.at(1, -2.25), side.at(1, 2.25), side.at(0, 2.25)]
        shift = (side.nx * 2.7, side.nz * 2.7)
        low = [(x, 3.26, z) for x, z in corners]
        high = [(x + shift[0], 14.1, z + shift[1]) for x, z in corners]
        for i in range(4):
            j = (i + 1) % 4
            s.face("#292f30", [low[i], low[j], high[j], high[i]])
        s.face("#454b4d", high)
        for i in range(1, 20):
            x, z = side.at(i / 20, 2.29)
            model.beam([x, 3.29, z], [x + shift[0], 14.05, z + shift[1]], 0.035, "#606667")
    s.finish(model)


def _mo_access(model, surfaces, paths):
    """Assemble contiguous flights and landings measured along the mapped walks."""
    riser = 0.167
    base = 0.28
    intermediate = base + 30 * riser
    roof = intermediate + 27 * riser
    voids = []
    for name, points in paths.items():
        # The upper OSM line runs beside the west handrail of the broad
        # open staircase. Its eastern half-width follows the roof photograph.
        outside, inside = (-0.85, 15.1) if name == "upper_flight" else (-1.6, 1.6)
        start_level = base if name in {"street_passage", "hall_entry", "lower_flight"} else intermediate
        if name == "roof_terrace":
            start_level = roof
        iterations = {"lower_flight": 30, "upper_flight": 27}.get(name, 0)
        for a, b in zip(points, points[1:]):
            side = _Side(a, b)
            outline = [side.at(0, outside), side.at(1, outside), side.at(1, inside), side.at(0, inside)]
            voids.append(Polygon(outline).buffer(0.12))
            if not iterations:
                surfaces.prism(outline, start_level - 0.24, start_level, "#a9aeaa", "#c5c6bf")
                continue
            for i in range(iterations):
                lo, hi = i / iterations, (i + 1) / iterations
                tread = [side.at(lo, outside), side.at(hi, outside), side.at(hi, inside), side.at(lo, inside)]
                height = start_level + (i + 1) * riser
                surfaces.prism(tread, start_level - 0.22, height, "#a4aaa8", "#cbcbc4")
            for across in (outside + 0.16, inside - 0.16):
                x0, z0 = side.at(0, across)
                x1, z1 = side.at(1, across)
                model.beam(
                    [x0, start_level + 1.04, z0],
                    [x1, start_level + 1.04 + iterations * riser, z1],
                    0.062,
                    "#6b7779",
                )
                for i in range(5):
                    fraction = i / 4
                    x, z = side.at(fraction, across)
                    height = start_level + iterations * riser * fraction
                    model.beam([x, height, z], [x, height + 1.04, z], 0.05, "#6b7779")
    return unary_union(voids)


def mo_museum(model, frame):
    grid = _Grid(frame["ring"], (0.266, 0.964))
    # Here u follows the building's long edge eastward.
    grid.ux, grid.uz = -grid.ux, -grid.uz
    grid.yaw = -atan2(grid.uz, grid.ux)
    s = _Surfaces()
    white, roof, glass = "#e9e9df", "#686d6b", "#465b62"
    # Two volumes interlock diagonally; leave the stair and open terrace clear.
    s.prism(frame["ring"], -0.65, 0.24, "#a4a8a4", "#bcbdb5")
    # Roof plan from overhead imagery. The two re-entrant edges enclose the stair.
    upper = grid.ring([(-27.5, -17), (27.5, -17), (27.5, 17), (-1.5, 17), (-7, 1), (-27.5, 8)])
    s.prism(upper, 10, frame["height"], white, roof)
    lower = grid.ring([(-27.4, -16.9), (27.4, -16.9), (27.4, 16.9), (2.6, 16.9), (-2.2, -4.5), (-27.4, 4)])
    voids = _mo_access(model, s, frame["mapped_paths"])
    lower_body = Polygon(lower).difference(voids)
    for polygon in getattr(lower_body, "geoms", (lower_body,)):
        if polygon.area < 1:
            continue
        ring = list(polygon.exterior.coords)
        s.prism(ring, 0.24, 10.01, glass, glass)
        for side in _sides(ring):
            _glazing(s, side, 0.24, 10, 2, 2.4, 0.035, 0.055)
    side = _Side(grid.xy(-7, 1), grid.xy(-1.5, 17))
    s.wall(side, 0.03, 0.97, 10.25, frame["height"] - 0.45, "#566971", 0.065)
    _glazing(s, side, 10.14, frame["height"] - 0.3, 1, 2.2, 0.03, 0.11)
    # The upper walk terminates at the door alongside the open-air terrace.
    end = frame["mapped_paths"]["roof_terrace"][-1]
    normal = grid.xy(0, 1.52)
    wall = _Side((end[0] - normal[0], end[1] - normal[1]), (end[0] + normal[0], end[1] + normal[1]))
    s.wall(wall, 0, 1, 9.78, 12.58, "#d4d7d0", -0.13)
    for left, right in ((0.04, 0.485), (0.515, 0.96)):
        s.wall(wall, left, right, 9.83, 12.44, "#344b51", -0.16)
    s.finish(model)


def tv_tower(model, frame):
    """Revolve mapped tower-part radii at their OSM levels around the shaft."""

    def radius(name):
        return sqrt(Polygon(frame["part_rings"][name]).area / pi)

    x, z = Polygon(frame["part_rings"]["shaft"]).centroid.coords[0]

    def section(low, high, bottom, top, color):
        model.cylinder([x, (low + high) / 2, z], top, bottom, high - low, color, 56)

    base = sqrt(Polygon(frame["ring"]).area / pi)
    shaft, deck, upper = radius("shaft"), radius("restaurant"), radius("cap")
    concrete, glazing = "#c1bbb0", "#435965"
    red, rim = "#a3373b", "#d0d0c8"
    section(-1, 4, base, base, "#aaafa8")
    section(4, 11, base, base * .94, glazing)
    section(11, 14, base * .94, shaft * 1.35, red)
    section(14, 150, shaft * 1.32, shaft * .74, concrete)
    for i in range(32):
        angle = i * 2 * pi / 32
        dx, dz = cos(angle), sin(angle)
        model.beam([x + dx * base * .94, 11, z + dz * base * .94],
                   [x + dx * shaft * 1.35, 14, z + dz * shaft * 1.35], .17, "#733e3d", 5)

    # The low restaurant rim extends beyond the two glazed upper floors.
    section(150, 161, shaft * .74, deck * .97, "#9d9c97")
    section(161, 161.55, deck * .97, deck, rim)
    section(161.55, 165.7, deck, deck, glazing)
    section(165.7, 166.45, deck * 1.026, deck * 1.026, "#a9b5b7")
    section(166.45, 167, upper, upper, "#253540")
    section(167, 177.25, upper, upper, "#405963")
    for h in (167.4, 169.9, 172.4, 174.9, 177.25):
        section(h, h + .19, upper + .12, upper + .12, rim)
    for i in range(48):
        angle = i * 2 * pi / 48
        dx, dz = cos(angle), sin(angle)
        for radius_m, bottom, top, width in ((deck, 161.5, 165.8, .10), (upper, 167, 177.3, .075)):
            a, b = x + dx * radius_m, z + dz * radius_m
            model.beam([a, bottom, b], [a, top, b], width, "#b8bab1", 5)
    section(177.35, 178, upper, upper, "#8d9394")
    section(178, 181, upper * .72, upper * .72, "#663c41")
    section(181, 181.8, upper * .77, upper * .77, red)
    section(181.8, 189, upper * .52, upper * .52, concrete)
    section(189, 190, upper * .55, upper * .55, red)
    # The terrace fence is open in the middle. Do not cover the glazing with a solid disc.
    for i in range(40):
        a, b = (i * 2 * pi / 40, (i + 1) * 2 * pi / 40)
        r = deck * .91
        post = [x + cos(a) * r, 167.72, z + sin(a) * r]
        model.beam([post[0], 166.42, post[2]], post, .05, "#849197", 4)
        model.beam(post, [x + cos(b) * r, 167.72, z + sin(b) * r], .065, "#a4afb2", 4)
    for i in range(6):
        low, high = 190 + i * 71 / 6, 190 + (i + 1) * 71 / 6
        radii = [radius("base_mast") * (1 - t / 6) + radius("upper_mast") * t / 6 for t in (i, i + 1)]
        section(low, high, *radii, red if i % 2 == 0 else "#deded4")
    antenna = radius("antenna")
    for i in range(8):
        low = 261 + i * (326.4 - 261) / 8
        high = 261 + (i + 1) * (326.4 - 261) / 8
        section(
            low,
            high,
            antenna * (1 - i * 0.1),
            antenna * (0.9 - i * 0.1),
            "#cbcec4" if i % 2 == 0 else "#bc624e",
        )


def platform_canopy(model, frame):
    """Cover the mapped waiting area while retaining an open boarding edge."""
    s = _Surfaces()
    polygon = Polygon(frame["ring"])
    level = frame["height"]
    s.prism(frame["ring"], level - 0.26, level, "#9d9f99", "#a9aba4")
    axis = max(_sides(polygon.minimum_rotated_rectangle.exterior.coords), key=lambda side: side.length)
    cx, cz = polygon.centroid.coords[0]
    count = max(1, round(axis.length / 9))
    for index in range(count):
        distance = ((index + 0.5) / count - 0.5) * axis.length
        x, z = cx + axis.dx * distance / axis.length, cz + axis.dz * distance / axis.length
        if polygon.covers(Point(x, z)):
            model.cylinder([x, level / 2, z], 0.14, 0.18, level, "#838987", 8)
    s.finish(model)


def _parked_coach(model, x, z, yaw, body):
    def at(along, across, height):
        return [x + along * cos(yaw) + across * sin(yaw), height, z - along * sin(yaw) + across * cos(yaw)]

    model.box(at(0, 0, 1.22), [11.8, 1.48, 2.48], body, yaw)
    model.box(at(0, 0, 2.42), [11.7, 1.16, 2.45], "#364b53", yaw)
    model.box(at(0, 0, 3.15), [11.8, 0.34, 2.5], body, yaw)
    for across in (-1.24, 1.24):
        for along in (-4.2, -2.5, -0.8, 0.9, 2.6, 4.3):
            model.box(at(along, across, 2.44), [0.095, 1.16, 0.045], body, yaw)
        for along in (-3.35, 3.65):
            model.beam(at(along, across * 0.92, 0.66), at(along, across * 1.03, 0.66), 0.57, "#333834", 16)
    for across in (-0.87, 0.87):
        model.box(at(5.94, across, 1.05), [0.08, 0.14, 0.35], "#e6e1bb", yaw)


def coach_platform(model, frame):
    platform_canopy(model, frame)
    # Two synthetic parked coaches illustrate the boarding function. The bay
    # canopy and the operator's stop point supply the geometry and location.
    direction = frame["anchors"]["direction"]
    axis = frame["anchors"]["coach_a"]
    yaw = -atan2(direction[1] - axis[1], direction[0] - axis[0])
    for name, body in (("coach_a", "#b8c5bd"), ("coach_b", "#cbab80")):
        x, z = frame["anchors"][name]
        _parked_coach(model, x, z, yaw, body)


QUEUE_RECIPES = {
    "railway_station": railway_station,
    "bus_station": bus_station,
    "hales_market": hales_market,
    "national_gallery": national_gallery,
    "mo_museum": mo_museum,
    "tv_tower": tv_tower,
    "platform_canopy": platform_canopy,
    "coach_platform": coach_platform,
}
