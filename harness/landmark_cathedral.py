"""Recognizable, procedural cathedral and freestanding belfry for Cathedral Square."""

from math import atan2, cos, hypot, pi, sin, tau

IVORY = "#e8e1d1"
TRIM = "#f6f1e4"
OUTER = "#d6cdb9"
RECESSED = "#bfb29a"
STONE = "#aaa18e"
BASE = "#8b897f"
SILVER = "#727f81"
SLATE = "#4c5f65"
DARK_ROOF = "#3e5057"
COPPER = "#393f40"
OPENING = "#302e2a"
GLASS = "#394348"
GOLD = "#d3a94a"


class _CathedralPlan:
    def __init__(self, model, ring):
        self.model = model
        edges = list(zip(ring, ring[1:] + ring[:1]))
        span = max(x for x, _ in ring) - min(x for x, _ in ring)
        horizontal = [(b[0] - a[0], b[1] - a[1]) for a, b in edges
                      if abs(b[0] - a[0]) > span * 0.40 and abs(b[1] - a[1]) < span * 0.10]
        self.angle = atan2(
            sum(dz if dx > 0 else -dz for dx, dz in horizontal),
            sum(abs(dx) for dx, _ in horizontal),
        )
        self.c, self.s = cos(self.angle), sin(self.angle)
        self.ring = [(x * self.c + z * self.s, -x * self.s + z * self.c) for x, z in ring]

    def point(self, x, y, z):
        return [x * self.c - z * self.s, y, x * self.s + z * self.c]

    def box(self, x, y, z, width, height, depth, color):
        self.model.box(self.point(x, y, z), [width, height, depth], color, yaw=-self.angle)

    def column(self, x, y, z, top, bottom, height, color, sides=12):
        self.model.cylinder(self.point(x, y, z), top, bottom, height, color, sides=sides, yaw=-self.angle)

    def beam(self, start, end, radius, color, sides=6):
        self.model.beam(self.point(*start), self.point(*end), radius, color, sides=sides)

    def mesh(self, vertices, faces, color):
        self.model.mesh([self.point(*point) for point in vertices], faces, color)

    def sphere(self, x, y, z, size, color, sides=8):
        self.model.sphere(self.point(x, y, z), size, color, sides=sides)


def _gable(plan, west, east, center, half_span, eaves, ridge, color, gable_color=None):
    points = [
        (west, eaves, center - half_span), (west, ridge, center), (west, eaves, center + half_span),
        (east, eaves, center - half_span), (east, ridge, center), (east, eaves, center + half_span),
    ]
    plan.mesh(points, [(0, 3, 4), (0, 4, 1), (1, 4, 5), (1, 5, 2)], color)
    if gable_color:
        plan.mesh(points, [(0, 1, 2), (3, 5, 4)], gable_color)


def _sheet(plan, west, east, near, far, high, low):
    plan.mesh([(west, high, near), (east, high, near), (east, low, far), (west, low, far)],
              [(0, 1, 2), (0, 2, 3)], SLATE)


def _arched_window(model, plane, half_width, bottom, spring, color, segments=8):
    vertices = [plane(-half_width, bottom), plane(half_width, bottom)]
    vertices += [plane(half_width * cos(i * pi / segments), spring + half_width * sin(i * pi / segments))
                 for i in range(segments + 1)]
    model.mesh(vertices, [(0, i, i + 1) for i in range(1, len(vertices) - 1)], color)


def _figure(plan, x, y, z, scale, facing=1):
    """Use a draped silhouette and separate head to suggest carved rooftop figures."""
    plan.box(x, y + 0.26 * scale, z, 1.24 * scale, 0.52 * scale, 1.12 * scale, TRIM)
    plan.column(x, y + 1.22 * scale, z, 0.30 * scale, 0.48 * scale, 1.42 * scale, IVORY, 8)
    plan.column(x, y + 2.10 * scale, z, 0.35 * scale, 0.29 * scale, 0.82 * scale, TRIM, 8)
    plan.sphere(x, y + 2.71 * scale, z, [0.47 * scale, 0.58 * scale, 0.47 * scale], TRIM)
    plan.beam((x, y + 2.30 * scale, z + facing * 0.27 * scale),
              (x - 0.40 * scale, y + 1.94 * scale, z + facing * 0.58 * scale), 0.13 * scale, TRIM)


def _casimir_chapel(plan, east, south, width, h):
    """Southeastern square bay, octagonal windowed drum and metal dome."""
    x, z = east - width / 2, south - width / 2
    cream, sandstone, plaque = "#d9cdb6", "#c5b7a0", "#a0796d"
    plan.box(x, 6.7 * h, z, width, 13.4 * h, width, sandstone)
    plan.box(x, 0.48 * h, z, width + 0.25, 0.96 * h, width + 0.25, BASE)
    plan.box(x, 13.25 * h, z, width + 0.38, 0.62 * h, width + 0.38, cream)
    plan.box(x, 13.78 * h, z, width + 0.55, 0.42 * h, width + 0.55, SLATE)
    for dx in (-0.42, -0.25, 0.25, 0.42):
        plan.box(x + width * dx, 6.9 * h, south + 0.08, 0.55, 11.6 * h, 0.25, cream)
        plan.box(east + 0.08, 6.9 * h, z + width * dx, 0.25, 11.6 * h, 0.55, cream)
    _arched_window(plan, lambda t, y: (x + t, y, south + 0.08),
                   1.18, 8.3 * h, 9.5 * h, GLASS)
    _arched_window(plan, lambda t, y: (east + 0.08, y, z + t),
                   1.18, 8.3 * h, 9.5 * h, GLASS)
    plan.box(x, 5.2 * h, south + 0.12, 2.45, 1.85 * h, 0.22, plaque)

    radius = width * 0.40
    profile = [(14.0, radius), (17.7, radius), (18.0, radius * 1.025),
               (19.8, radius * 0.94), (21.5, radius * 0.78),
               (22.8, radius * 0.51), (23.55, radius * 0.21)]
    for index, ((low, r0), (high, r1)) in enumerate(zip(profile, profile[1:])):
        plan.column(x, (low + high) * h / 2, z, r1, r0, (high - low) * h,
                    cream if index == 0 else COPPER, sides=8 if index == 0 else 16)
    for i in range(8):
        angle = (i + 0.5) * tau / 8
        nx, nz = cos(angle), sin(angle)
        d = radius * cos(pi / 8) + 0.03
        def drum_face(t, y):
            return (x + d * nx - t * nz, y, z + d * nz + t * nx)
        _arched_window(plan, drum_face, 0.65, 14.6 * h, 16.3 * h, GLASS)
    for i in range(12):
        nx, nz = cos(i * tau / 12), sin(i * tau / 12)
        for (low, r0), (high, r1) in zip(profile[2:], profile[3:]):
            plan.beam((x + nx * r0, low * h, z + nz * r0),
                      (x + nx * r1, high * h, z + nz * r1), 0.055, DARK_ROOF, 4)
    plan.column(x, 24.44 * h, z, 0.81, 0.89, 1.8 * h, GLASS, sides=8)
    for i in range(8):
        angle = i * tau / 8
        plan.column(x + 0.94 * cos(angle), 24.44 * h, z + 0.94 * sin(angle),
                    0.12, 0.14, 1.8 * h, cream, sides=6)
    plan.column(x, 25.65 * h, z, 0.22, 1.13, 0.62 * h, COPPER, sides=8)
    plan.beam((x, 25.9 * h, z), (x, 27.1 * h, z), 0.085, GOLD)
    plan.beam((x - 0.36, 26.65 * h, z), (x + 0.36, 26.65 * h, z), 0.080, GOLD)


def cathedral(model, frame):
    """Construct the Cathedral Basilica around its cadastral exterior."""
    plan = _CathedralPlan(model, frame["ring"])
    west = min(x for x, _ in plan.ring)
    east = max(x for x, _ in plan.ring)
    length = east - west
    north = min(z for _, z in plan.ring)
    south = max(z for _, z in plan.ring)
    portico_ends = [z for x, z in plan.ring if x < west + 0.06 * length]
    front_north, front_south = min(portico_ends), max(portico_ends)
    center = (front_north + front_south) * 0.5
    span = front_south - front_north
    portico_back = west + 0.144 * length
    chapel_start = west + 0.787 * length
    chapel_width = 0.17 * length
    walls_north, walls_south = north + 3.2, south - 2.5
    h = frame["height"] / 20
    ridge = frame["height"]
    eaves, aisle_height = 14.5 * h, 11.5 * h
    width_across = walls_south - walls_north
    full_center = (walls_north + walls_south) / 2
    body_mid = (portico_back + east) / 2

    # Low aisles follow the main cadastral block. The projecting west porch stays open.
    plan.box(body_mid, aisle_height / 2, full_center, east - portico_back, aisle_height,
             width_across, IVORY)
    plan.box(body_mid, 0.48 * h, full_center, east - portico_back, 0.96 * h, width_across + 0.22, BASE)
    plan.box(body_mid, aisle_height, full_center, east - portico_back + 0.10,
             0.48 * h, width_across + 0.24, TRIM)
    nave_half_span = span * 0.49
    plan.box(body_mid, (aisle_height + eaves) / 2, center, east - portico_back,
             eaves - aisle_height, 2 * nave_half_span, IVORY)

    for sign, side in ((-1, walls_north), (1, walls_south)):
        high_end = center + sign * nave_half_span
        _sheet(plan, portico_back, east, high_end, side, 12.72 * h, 11.84 * h)
        for x in [portico_back + 3.0 + index * 6.7 for index in range(8)]:
            plan.box(x, 6.15 * h, side + sign * 0.10, 0.68, 9.0 * h, 0.24, TRIM)
            plan.box(x, 1.52 * h, side + sign * 0.10, 0.96, 0.33 * h, 0.31, TRIM)
            clerestory = high_end + sign * 0.025
            _arched_window(plan, lambda t, y: (x + 2.65 + t, y, clerestory),
                           0.78, 13.00 * h, 13.68 * h, GLASS, segments=6)

        # The eastern corner masonry and its darker metal cupola read as distinct masses.
        if sign > 0:
            se_corners = [x for x, z in plan.ring if z > south - 0.6]
            chapel_west = min(se_corners)
            _casimir_chapel(plan, east, south, east - chapel_west, h)
            # The square-side colonnade meets the corner chapel's west wall.
            porch_length = chapel_west - portico_back
            porch_z = south - 0.80
            plan.box(portico_back + porch_length / 2, 11.70 * h, porch_z - 0.75,
                     porch_length, 0.78 * h, 2.92, IVORY)
            for i in range(8):
                col_x = portico_back + (i + 0.5) * porch_length / 8
                plan.column(col_x, 5.85 * h, porch_z, 0.43, 0.55, 10.92 * h, TRIM)
                plan.box(col_x, 0.30 * h, porch_z, 1.25, 0.60 * h, 1.25, STONE)
            continue
        outer = north
        inner = outer - sign * 3.1
        chapel_x = chapel_start + chapel_width / 2
        plan.box(chapel_x, aisle_height / 2, (inner + outer) / 2, chapel_width,
                 aisle_height, abs(inner - outer), OUTER)
        plan.box(chapel_x, aisle_height, (inner + outer) / 2, chapel_width + 0.16,
                 0.62 * h, abs(inner - outer) + 0.35, TRIM)
        dome_z = outer - sign * 5.85
        plan.column(chapel_x, 12.89 * h, dome_z, 5.16, 5.26, 2.30 * h, IVORY, sides=16)
        for lower, upper in zip([(14.04, 5.24), (15.25, 4.93), (16.88, 4.14), (18.35, 2.90)],
                                [(15.25, 4.93), (16.88, 4.14), (18.35, 2.90), (19.16, 1.05)]):
            plan.column(chapel_x, (lower[0] + upper[0]) * h / 2, dome_z,
                        upper[1], lower[1], (upper[0] - lower[0]) * h, DARK_ROOF, sides=16)
        plan.column(chapel_x, 20.05 * h, dome_z, 0.88, 1.01, 1.78 * h, TRIM, sides=8)
        plan.column(chapel_x, 21.08 * h, dome_z, 0.22, 1.0, 0.44 * h, SLATE, sides=8)
        plan.sphere(chapel_x, 21.46 * h, dome_z, [0.41, 0.46 * h, 0.41], GOLD)

    # Six pale columns, with generous gaps to preserve the shaded colonnade.
    porch_edge = west + 0.84
    porch_middle = (portico_back + west) / 2
    plan.box(porch_middle, 0.20 * h, center, portico_back - west,
             0.40 * h, span, STONE)
    plan.box(porch_middle + 0.28, 0.43 * h, center, portico_back - west - 0.58,
             0.22 * h, span - 0.60, BASE)
    for index in range(6):
        z = center + (index - 2.5) * 0.166 * span
        plan.box(porch_edge, 0.60 * h, z, 2.10, 0.35 * h, 2.10, TRIM)
        plan.column(porch_edge, 0.92 * h, z, 0.86, 0.97, 0.30 * h, IVORY)
        plan.column(porch_edge, 6.70 * h, z, 0.65, 0.83, 11.30 * h, TRIM)
        plan.column(porch_edge, 12.53 * h, z, 0.91, 0.69, 0.40 * h, IVORY)
        plan.box(porch_edge, 12.88 * h, z, 1.93, 0.33 * h, 1.93, TRIM)

    entablature_west = west + 0.03
    porch_span = span * 0.97
    plan.box(porch_middle, 13.59 * h, center, portico_back - west + 0.10,
             1.08 * h, porch_span, IVORY)
    plan.box(porch_middle, 14.31 * h, center, portico_back - west + 0.28,
             0.45 * h, porch_span + 0.34, TRIM)
    for index in range(13):
        z = center + (index - 6) * porch_span / 14
        plan.box(entablature_west - 0.08, 13.69 * h, z, 0.21, 0.53 * h, 0.62, TRIM)

    # Recessed west facade. Arch outlines and small figures are sculptural shorthand.
    face_x = portico_back - 0.042
    plan.box(face_x, 6.2 * h, center, 0.10, 11.55 * h, 2 * nave_half_span - 0.20, RECESSED)
    plan.box(face_x - 0.11, 3.07 * h, center, 0.15, 5.12 * h, 4.46, TRIM)
    plan.box(face_x - 0.21, 2.92 * h, center, 0.12, 4.56 * h, 3.13, OPENING)
    plan.box(face_x - 0.29, 1.63 * h, center, 0.08, 1.86 * h, 0.15, STONE)
    for sign in (-1, 1):
        for offset in (5.4, 11.0, 20.0):
            z = center + sign * offset
            niche_x = face_x - (0.18 if offset < 12 else 0.07)
            _arched_window(plan, lambda t, y: (niche_x, y, z + t),
                           1.54, 2.1 * h, 5.2 * h, TRIM)
            _arched_window(plan, lambda t, y: (niche_x - 0.027, y, z + t),
                           1.28, 2.27 * h, 5.14 * h, RECESSED)
            _figure(plan, niche_x - 0.20, 2.27 * h, z, 0.83 * h, sign)

    _gable(plan, entablature_west - 0.04, east + 0.13, center, nave_half_span,
           eaves, ridge, SILVER, IVORY)
    plan.beam((entablature_west - 0.11, eaves, center - nave_half_span),
              (entablature_west - 0.11, ridge, center), 0.15, TRIM)
    plan.beam((entablature_west - 0.11, ridge, center),
              (entablature_west - 0.11, eaves, center + nave_half_span), 0.15, TRIM)
    plan.beam((entablature_west + 0.1, ridge + 0.02, center),
              (east + 0.06, ridge + 0.02, center), 0.15, DARK_ROOF)
    for index in range(-4, 5):
        z = center + index * 2.7
        relief = (1.55 - 0.24 * abs(index)) * h
        plan.sphere(entablature_west - 0.13, eaves + 0.36 * h + relief / 2, z,
                    [0.61, relief, 1.30], TRIM, sides=6)

    for sign in (-1, 1):
        _figure(plan, west + 0.90, eaves + 0.54 * h, center + sign * span * 0.437, 1.25 * h, sign)
    _figure(plan, west + 0.92, ridge + 0.03 * h, center, 1.33 * h)
    cross_base = ridge + 2.45 * h
    cross_tip = ridge + 6.70 * h
    plan.beam((west + 0.85, cross_base, center - 0.82), (west + 0.85, cross_tip, center - 0.82),
              0.16, GOLD, sides=4)
    plan.beam((west + 0.85, cross_tip - 1.23 * h, center - 2.08),
              (west + 0.85, cross_tip - 1.23 * h, center + 0.44), 0.14, GOLD, sides=4)


def _lathe(model, profile, sides, color, yaw=0.0):
    """Build one capped, edge-aligned shell from a vertical radius profile."""
    vertices = [[r * cos(yaw + i * tau / sides), y, r * sin(yaw + i * tau / sides)]
                for y, r in profile for i in range(sides)]
    faces = []
    for level in range(len(profile) - 1):
        for i in range(sides):
            a = level * sides + i
            b = level * sides + (i + 1) % sides
            faces += [(a, b + sides, b), (a, a + sides, b + sides)]
    end = len(vertices) - sides
    faces += [(0, i, i + 1) for i in range(1, sides - 1)]
    faces += [(end, end + i + 1, end + i) for i in range(1, sides - 1)]
    model.mesh(vertices, faces, color)


def _facade_plane(angle, apothem, origin=(0, 0)):
    c, s = cos(angle), sin(angle)
    return lambda x, y: [origin[0] + apothem * c - x * s, y, origin[1] + apothem * s + x * c]


def _clock(model, normal, apothem, height, radius, origin=(0, 0)):
    def disc(distance, color, rad):
        plane = _facade_plane(normal, distance, origin)
        vertices = [plane(0, height)]
        vertices += [plane(rad * cos(i * tau / 24), height + rad * sin(i * tau / 24))
                     for i in range(24)]
        model.mesh(vertices, [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)], color)

    disc(apothem + 0.035, TRIM, radius + 0.12)
    disc(apothem + 0.050, GOLD, radius)
    disc(apothem + 0.066, "#262b2c", 0.91 * radius)
    plane = _facade_plane(normal, apothem + 0.086, origin)
    marks = []
    for i in range(12):
        a = i * tau / 12
        marks.append((plane(0.74 * radius * cos(a), height + 0.74 * radius * sin(a)),
                      plane(0.86 * radius * cos(a), height + 0.86 * radius * sin(a))))
    for start, end in marks:
        model.beam(start, end, radius * 0.031, GOLD, sides=4)
    model.beam(plane(0, height), plane(0.43 * radius, height + 0.28 * radius),
               radius * 0.039, GOLD, sides=4)
    model.beam(plane(0, height), plane(-0.15 * radius, height + 0.62 * radius),
               radius * 0.027, GOLD, sides=4)


def belfry(model, frame):
    """Construct the separate medieval round base and three octagonal upper stages."""
    ground_radius = sum(hypot(x, z) for x, z in frame["ring"]) / len(frame["ring"])
    vertical = frame["height"] / 57.0
    radial = ground_radius / 7.1
    yaw = pi / 8

    def profile(rows, sides, color):
        _lathe(model, [(y * vertical, r * radial) for y, r in rows], sides, color, yaw)

    profile([(0, 7.10), (0.28, 7.10), (0.65, 6.98)], 32, BASE)
    profile([(0.65, 6.97), (5.7, 6.54), (12.0, 6.27), (16.2, 6.22)], 32, "#ccc4ac")
    profile([(16.15, 6.25), (16.42, 6.52), (16.68, 6.69), (16.88, 6.40)], 32, STONE)
    stages = [
        (16.70, 26.95, 6.63, IVORY),
        (27.38, 38.05, 6.33, IVORY),
        (38.52, 45.72, 5.83, TRIM),
    ]
    for low, high, radius, wall in stages:
        profile([(low, radius), (high, radius)], 8, wall)
        profile([(high - 0.02, radius), (high + 0.18, radius + 0.31),
                 (high + 0.36, radius + 0.31), (high + 0.72, radius - 0.18)], 8, TRIM)
        profile([(high + 0.39, radius + 0.32), (high + 0.60, radius + 0.13)],
                8, DARK_ROOF)

    for i in range(8):
        normal = i * tau / 8
        # Narrow medieval slits in the cylindrical lower stage.
        for bottom, top, r0 in [(6.60, 7.64, 6.51), (12.1, 13.0, 6.31)]:
            _arched_window(model, _facade_plane(normal, r0 * radial), 0.28 * radial,
                           bottom * vertical, top * vertical, OPENING, segments=6)

        # Plaster borders and dark sound openings emphasize the middle stages.
        for radius, bottom, spring, aperture in [(6.63, 18.21, 22.95, 0.77),
                                                  (6.33, 28.30, 34.58, 0.88)]:
            apothem = radius * cos(pi / 8) * radial
            _arched_window(model, _facade_plane(normal, apothem + 0.024), (aperture + 0.19) * radial,
                           (bottom - 0.16) * vertical, spring * vertical, TRIM)
            aperture_plane = _facade_plane(normal, apothem + 0.046)
            _arched_window(model, aperture_plane, aperture * radial,
                           bottom * vertical, spring * vertical, OPENING)
            for y in (bottom + 1.0, bottom + 2.65):
                model.beam(aperture_plane(-aperture * radial, y * vertical),
                           aperture_plane(aperture * radial, y * vertical), 0.06, "#736c5c", sides=4)

        # Top stage alternates between four dark clocks and tall glazed openings.
        apothem = 5.83 * cos(pi / 8) * radial
        plane = _facade_plane(normal, apothem + 0.036)
        for direction in (-1, 1):
            start = plane(direction * 1.93 * radial, 39.05 * vertical)
            end = plane(direction * 1.93 * radial, 44.92 * vertical)
            model.beam(start, end, 0.13 * radial, IVORY, sides=4)
        if i % 2 == 0:
            _clock(model, normal, apothem, 42.54 * vertical, 1.17 * radial)
        else:
            corners = [plane(x * radial, y * vertical)
                       for x, y in [(-0.89, 39.22), (0.89, 39.22), (0.89, 44.42), (-0.89, 44.42)]]
            model.mesh(corners, [(0, 1, 2), (0, 2, 3)], OPENING)
            for y in (40.95, 42.70):
                model.beam(plane(-0.89 * radial, y * vertical), plane(0.89 * radial, y * vertical),
                           0.078 * radial, STONE, sides=4)

    profile([(46.22, 5.60), (46.66, 4.49), (47.63, 4.22), (48.70, 3.78),
             (49.62, 3.05), (50.40, 2.06), (50.95, 1.16)], 16, COPPER)
    profile([(50.88, 1.22), (51.51, 1.07), (51.78, 0.95),
             (54.26, 0.31), (54.60, 0.20)], 8, "#333b3d")
    for i in range(8):
        angle = pi / 8 + i * tau / 8
        model.sphere([5.56 * radial * cos(angle), 46.57 * vertical, 5.56 * radial * sin(angle)],
                     [0.40 * radial, 0.82 * vertical, 0.40 * radial], COPPER, sides=6)
    model.sphere([0, 54.83 * vertical, 0], [0.48 * radial, 0.48 * vertical, 0.48 * radial],
                 GOLD, sides=8)
    model.beam([0, 55.0 * vertical, 0], [0, 57.0 * vertical, 0], 0.083 * radial, "#5d513d", sides=6)
    model.beam([-0.80 * radial, 56.22 * vertical, 0], [0.80 * radial, 56.22 * vertical, 0],
               0.075 * radial, "#5d513d", sides=6)
