"""Europa Tower architectural massing from its cadastral ring and published elevation."""

from collections import defaultdict
from math import cos, pi, sin, tau

_SPINE_ANGLE = 31 * pi / 180
_PANEL_COUNT = 48
_GLASS = ("#4e677e", "#647e96", "#8196ab", "#a0b1bd", "#bdccd2")
_SPANDREL = "#465864"
_BRONZE = "#a87659"
_MULLION = "#91a4a4"
_CONCRETE = "#d2c8b6"
_CONCRETE_SHADE = "#aca89f"
_ROOF = "#6b7776"


def _radius_at(ring, angle):
    """Sample the outer wall along a ray in the cadastral footprint."""
    dx, dz = cos(angle), sin(angle)
    intersections = []
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        ex, ez = bx - ax, bz - az
        det = dx * ez - dz * ex
        if abs(det) < 1e-8:
            continue
        along_edge = (ax * dz - az * dx) / det
        radius = (ax * ez - az * ex) / det
        if -1e-7 <= along_edge <= 1 + 1e-7 and radius > 0:
            intersections.append(radius)
    return max(intersections, default=0)


def europa(model, frame):
    """Build the tower as two stepped curtain-wall wings around one pale service spine."""
    ring = frame["ring"]
    height = frame["height"]
    floors = frame.get("floors") or 33
    angles = [_SPINE_ANGLE + i * tau / _PANEL_COUNT for i in range(_PANEL_COUNT + 1)]
    radius = frame["width"] / 2
    radii = [_radius_at(ring, angle) or radius for angle in angles]
    batches = defaultdict(lambda: ([], []))

    def face(color, *points):
        vertices, triangles = batches[color]
        first = len(vertices)
        vertices.extend(points)
        triangles.extend((first, first + i, first + i + 1) for i in range(1, len(points) - 1))

    def wall(color, a, b, low, high, scale=1):
        xa, za = a
        xb, zb = b
        face(color, [xa * scale, low, za * scale], [xa * scale, high, za * scale],
             [xb * scale, high, zb * scale], [xb * scale, low, zb * scale])

    wall_ring = [(r * cos(angle), r * sin(angle)) for r, angle in zip(radii, angles)]
    base = height * 0.045
    for a, b in zip(wall_ring, wall_ring[1:]):
        wall(_SPANDREL, a, b, 0, base, 0.97)

    # The published section shows the curved volumes terminating at different levels.
    tall_roof, low_roof = height * 0.912, height * 0.845
    half = _PANEL_COUNT // 2
    storey = (tall_roof - base) / floors
    for wing_start, wing_end, roof in [(0, half, tall_roof), (half, _PANEL_COUNT, low_roof)]:
        for i in range(wing_start, wing_end):
            a, b = wall_ring[i:i + 2]
            for floor in range(floors):
                bottom = base + floor * storey
                if bottom >= roof:
                    break
                top = min(roof, bottom + storey)
                band_top = min(top, bottom + storey * 0.22)
                # The copper-toned panels read strongest across a run of middle floors.
                bronze = 5 <= floor <= 20 or (wing_start == half and floor % 6 == 2)
                wall(_BRONZE if bronze else _SPANDREL, a, b, bottom, band_top)
                # Vary neighboring panes together so the curved glass reads as a single surface.
                sky = 0.5 + 0.5 * cos(angles[i] + 0.72)
                glass = _GLASS[round(3.2 * sky ** 3 + 0.75 * floor / floors)]
                if band_top < top:
                    wall(glass, a, b, band_top, top)
            xa, za = a
            xb, zb = b
            face(_ROOF, [0, roof, 0], [xb, roof, zb], [xa, roof, za])
            wall(_MULLION, a, (xa + (xb - xa) * 0.045, za + (zb - za) * 0.045),
                 base, roof, 1.005)
            wall(_CONCRETE_SHADE, a, b, roof - 0.36, roof, 1.007)
    wall(_SPANDREL, wall_ring[half], wall_ring[0], low_roof, tall_roof)

    # The light NW–SE spine and offset service cap are visible above the curtain wall.
    ux, uz = cos(_SPINE_ANGLE), sin(_SPINE_ANGLE)
    width = radii[0] + radii[half]
    spine_width = width * 0.115
    model.box([(radii[0] - radii[half]) * ux / 2, tall_roof * 0.5,
               (radii[0] - radii[half]) * uz / 2],
              [width + 1.2, tall_roof, spine_width], _CONCRETE, yaw=-_SPINE_ANGLE)
    core_scale = 0.24 * width
    mid = (tall_roof + height) / 2
    model.box([-ux * core_scale, mid, -uz * core_scale],
              [width * 0.55, height - tall_roof, spine_width * 1.8], _CONCRETE,
              yaw=-_SPINE_ANGLE)
    shoulder = height * 0.974
    model.box([ux * width * 0.2, (low_roof + shoulder) / 2, uz * width * 0.2],
              [width * 0.46, shoulder - low_roof, spine_width * 1.65], _SPANDREL,
              yaw=-_SPINE_ANGLE)
    model.box([ux * width * 0.2, shoulder - 0.22, uz * width * 0.2],
              [width * 0.47, 0.44, spine_width * 1.75], _CONCRETE_SHADE,
              yaw=-_SPINE_ANGLE)

    # The red-and-white antenna is visible in the architect and aerial photographs.
    # This separate piece extends from the architectural top to the published tip.
    mast_x, mast_z = -ux * core_scale * 0.82, -uz * core_scale * 0.82
    mast_height = height * (153 / 129 - 1)
    mast_segments = 6
    mast_radii = (1.05, 0.38)
    mast_colors = ("#a85249", "#dad6c8")
    mast_rows = []
    for row in range(mast_segments + 1):
        progress = row / mast_segments
        radius = mast_radii[0] + (mast_radii[1] - mast_radii[0]) * progress
        mast_rows.append([
            [mast_x + x * radius, height + progress * mast_height * 0.88, mast_z + z * radius]
            for x, z in ((1, 1), (-1, 1), (-1, -1), (1, -1))
        ])
    for index, (lower, upper) in enumerate(zip(mast_rows, mast_rows[1:])):
        color = mast_colors[index % len(mast_colors)]
        for corner in range(len(lower)):
            next_corner = (corner + 1) % len(lower)
            model.beam(lower[corner], upper[corner], 0.12, color, sides=6)
            model.beam(lower[corner], upper[next_corner], 0.09, color, sides=6)
            model.beam(upper[corner], upper[next_corner], 0.1, color, sides=6)
    model.beam([mast_x, height + mast_height * 0.86, mast_z],
               [mast_x, height + mast_height, mast_z], 0.16, mast_colors[0], sides=6)

    # Read the repeated slabs as one balcony stack. The sector is photo-inferred.
    balcony_count = 4
    balcony_angles = [(-137 + i * 7) * pi / 180 for i in range(balcony_count + 1)]
    balcony_edges = []
    for angle in balcony_angles:
        r = _radius_at(ring, angle) or radius
        balcony_edges.append([(r + offset) * direction for offset in (0, 1.15)
                              for direction in (cos(angle), sin(angle))])
    for floor in range(7, min(floors - 2, 27)):
        level = base + storey * floor
        for (xa, za, pax, paz), (xb, zb, pbx, pbz) in zip(balcony_edges, balcony_edges[1:]):
            face(_CONCRETE, [xa, level, za], [xb, level, zb],
                 [pbx, level, pbz], [pax, level, paz])
            wall(_CONCRETE, (pax, paz), (pbx, pbz), level - 0.2, level + 0.16)
            wall(_SPANDREL, (pax, paz), (pbx, pbz), level + 0.16, level + 0.94)
            wall(_MULLION, (pax, paz), (pbx, pbz), level + 0.94, level + 1.04)

    for color, (vertices, triangles) in batches.items():
        model.mesh(vertices, triangles, color)
