"""Model Ozas, Nu Wave, the Bible Baptist hall and the Vingis athletics ground."""

from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def ozas_centre(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    outline = Polygon(frame["ring"])
    surface.prism(frame["ring"], -2, 15, "#9d9e97", "#c5c0ae")
    # The upper parking deck occupies the broad northern shoulder.
    parking = Polygon([a[f"lot{i}"] for i in range(5)]).intersection(outline)
    surface.prism(parking.exterior.coords, 14.95, 16, "#9d9c94", "#7d7c76")
    row = _Side(a["lot0"], a["lot1"])
    for lane in range(6):
        for stall in range(20):
            start = row.at(stall * 2.65 / row.length, -(lane + 0.5) * 11)
            end = row.at(stall * 2.65 / row.length, -(lane + 0.5) * 11 - 4)
            if parking.covers(LineString([start, end])):
                model.beam(
                    [start[0], 16.09, start[1]],
                    [end[0], 16.09, end[1]],
                    0.095,
                    "#e0d9c4",
                    4,
                )
    x, z = a["circle"]
    model.cylinder([x, 16.5, z], 14, 14, 1, "#bdb9ac", 36)
    model.cylinder([x, 17.04, z], 3.6, 3.6, 0.1, "#525758", 20)
    # A continuous barrel skylight opens into three wider atrium bays.
    axis = _Side(a["skylight_sw"], a["skylight_ne"])

    def section(t, v):
        bulge = max(
            max(0, 1 - abs(t - c) / span)
            for c, span in ((0.05, 0.10), (0.51, 0.08), (0.96, 0.08))
        )
        radius = (5 + 6 * bulge) * min(1, (t + 0.003) * 65, (1.003 - t) * 65) ** 0.5
        x, z = axis.at(t, radius * cos(pi * v))
        return [x, 15.55 + (0.55 + radius * 0.43) * sin(pi * v), z]

    for i in range(72):
        t, tt = i / 72, (i + 1) / 72
        for j in range(6):
            v, vv = j / 6, (j + 1) / 6
            surface.face(
                ("#83a7a9", "#9ebdbd", "#c0d0ca")[min(j, 5 - j)],
                [section(t, v), section(tt, v), section(tt, vv), section(t, vv)],
            )
            if i % 2 == 0:
                model.beam(section(t, v), section(t, vv), 0.16, "#eeead9", 6)
    # Mechanical units flank the gallery and the pale western service roof.
    for t, offset, length in (
        (0.09, 15, 12),
        (0.25, -17, 9),
        (0.48, 16, 14),
        (0.61, -17, 18),
        (0.73, 15, 9),
        (0.85, -16, 11),
    ):
        axis.box(model, t, offset, 16.05, [length, 2.1, 4.4], "#a4a39a")
        for delta in (-0.22, 0.22):
            x, z = axis.at(t + length * delta / axis.length, offset)
            model.cylinder([x, 17.14, z], 1.2, 1.2, 0.15, "#666f6e", 12)
    for wall in _sides(frame["ring"]):
        if wall.nz > 0.15 or wall.nx < -0.2:
            _glazing(surface, wall, 0.25, 13.8, 3, 3.65, edge=0.025, offset=0.08)
            surface.wall(wall, 0, 1, 13.8, 15.2, "#b2b1ab", 0.25)
        else:
            for level in (4.5, 9, 13.5):
                surface.wall(wall, 0, 1, level, level + 0.8, "#62696a", 0.08)
    # At the public entrance the dark curtain wall curls into a glass drum.
    cx, cz = a["glass_corner"]
    for wall in _sides(frame["ring"]):
        if wall.a[0] < cx - 31 or wall.b[0] < cx - 31:
            continue

        def parapet(point):
            return 17.4 + 2.4 * cos((point[1] - cz) / 14)

        pa, pb = wall.a, wall.b
        top_a, top_b = parapet(pa), parapet(pb)
        s0, s1 = wall.at(0, -6), wall.at(1, -6)
        surface.face(
            "#52646c",
            [
                (pa[0], 14, pa[1]),
                (pb[0], 14, pb[1]),
                (pb[0], top_b, pb[1]),
                (pa[0], top_a, pa[1]),
            ],
        )
        surface.face(
            "#aca69b",
            [
                (pa[0], top_a, pa[1]),
                (pb[0], top_b, pb[1]),
                (s1[0], top_b, s1[1]),
                (s0[0], top_a, s0[1]),
            ],
        )
        model.beam([pa[0], top_a, pa[1]], [pb[0], top_b, pb[1]], 0.22, "#a1634f", 6)
    model.cylinder([cx, 11.3, cz], 6.35, 6.35, 22.6, "#536978", 36)
    for h in (4.4, 8.8, 13.2, 17.6, 22.6):
        model.cylinder([cx, h, cz], 6.46, 6.46, 0.24, "#849299", 36)
    for i in range(16):
        phi = i * pi / 8
        model.box(
            [cx + 6.36 * cos(phi), 11.35, cz + 6.36 * sin(phi)],
            [0.15, 22.7, 0.15],
            "#8a9496",
        )
    # Additional modules on the pale eastern roof shoulder. Preserve the skylight,
    # open deck, drum, equipment and existing panel bank.
    clear = outline.buffer(-7).difference(parking.buffer(4))
    clear = clear.difference(Polygon([a[f"pv{i}"] for i in range(4)]).buffer(6))
    for j in range(7):
        offset = 27 + j * 4.55
        for i in range(8):
            t = .65 + i * 8.3 / axis.length
            patch = Polygon([axis.at(t + du / axis.length, offset + dv)
                             for du, dv in ((-3.85,-1.7),(3.85,-1.7),(3.85,1.7),(-3.85,1.7))])
            if clear.covers(patch):
                axis.box(model, t, offset, 15.36, [7.7, .52, 3.4], "#485762")
                axis.box(model, t, offset, 15.64, [.09, .09, 3.4], "#96a1a1")
    bank = _Side(a["pv0"], a["pv1"])
    for i in range(6):
        for j in range(5):
            bank.box(
                model,
                (i + 0.5) / 6,
                -(j + 0.5) * 4,
                15.3,
                [bank.length / 6 - 0.5, 0.45, 3.55],
                "#626d71",
            )
    surface.finish(model)


def nu_wave(model, frame):
    s = _Surfaces()
    footprint = Polygon(frame["ring"])
    s.prism(frame["ring"], -1, 10.4, "#e0dbcc", "#ad705a")
    _pitched(s, footprint, 10.4, 3.1, "#a3614e")
    for wall in _sides(frame["ring"]):
        s.wall(wall, 0, 1, -0.3, 1.3, "#726f67", 0.04)
        _glazing(s, wall, 1.35, 10.15, 3, 2.9, edge=0.25)
    a = frame["anchors"]
    front = _Side(a["door_w"], a["door_e"])
    glass = [front.at(0), front.at(1), front.at(0.92, -0.65), front.at(0.08, -0.65)]
    s.prism(glass, 0, 10.4, "#51616a", "#88746b")
    for wall in _sides(glass):
        _glazing(s, wall, 0.1, 10.4, 4, 1.35, edge=0.035, offset=0.055)
    # The window bay continues through the eaves as a rounded dormer.
    for i in range(16):

        def arc(j, depth):
            angle = pi * j / 16
            x, z = front.at(0.5 + 0.5 * cos(angle), depth)
            return [x, 10.4 + sin(angle) * 1.75, z]

        p, q = arc(i, -0.65), arc(i + 1, -0.65)
        s.face("#637884", [[p[0], 10.4, p[2]], [q[0], 10.4, q[2]], q, p])
        s.face("#814f42", [p, q, arc(i + 1, 1.4), arc(i, 1.4)])
        model.beam(p, q, 0.12, "#764a3d", 6)
    s.finish(model)


def batoro_hall(model, frame):
    s = _Surfaces()
    outline = Polygon(frame["ring"])
    s.prism(frame["ring"], -0.8, 4.35, "#e3ddd0", "#adaeaa")
    # The two main slopes meet along the silver ridge in the overhead image.
    a = frame["anchors"]
    ridge = _Side(a["ridge_back"], a["ridge_front"])
    for sign, color in ((1, "#b8b9b3"), (-1, "#d8d8d0")):
        roof = Polygon(
            [
                ridge.at(-0.12),
                ridge.at(1.13),
                ridge.at(1.13, sign * 10),
                ridge.at(-0.12, sign * 10),
            ]
        ).intersection(outline)
        points = list(roof.exterior.coords)

        def level(x, z):
            return max(
                4.5,
                9.25
                - abs((x - ridge.a[0]) * ridge.nx + (z - ridge.a[1]) * ridge.nz) * 0.54,
            )

        for tri in constrained_delaunay_triangles(roof).geoms:
            s.face(
                color, [(x, level(x, z), z) for x, z in list(tri.exterior.coords)[:3]]
            )
        for p, q in zip(points, points[1:]):
            if (
                outline.boundary.distance(Point((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
                < 0.07
            ):
                s.face(
                    "#e3ddd0",
                    [
                        (p[0], 4.35, p[1]),
                        (q[0], 4.35, q[1]),
                        (q[0], level(*q), q[1]),
                        (p[0], level(*p), p[1]),
                    ],
                )
    for side in _sides(frame["ring"]):
        if side.length > 5:
            _glazing(s, side, 0.75, 3.4, 1, 3.4, edge=0.23)
    entry = min(
        _sides(frame["ring"]),
        key=lambda wall: LineString([wall.a, wall.b]).distance(Point(a["wing"])),
    )
    s.wall(entry, 0.24, 0.76, 0.02, 2.65, "#555f5d", 0.09)
    entry.box(model, 0.50, 0.40, 2.77, [entry.length * 0.65, 0.22, 0.85], "#b4b6ac")
    s.finish(model)


def _floodlights(model, anchors):
    """Four tapered standards, with a bank of luminaires aimed toward the infield."""
    for name in ("mast_nw", "mast_sw", "mast_se", "mast_ne"):
        x, z = anchors[name]
        model.cylinder([x, .36, z], .68, .84, 1.32, "#aca99d", 8)
        model.cylinder([x, 12.5, z], .20, .45, 24.5, "#a2aab0", 10)
        # The positive normal of the crossarm faces the track centre.
        arm = _Side((x - z, z + x), (x + z, z - x))
        arm.box(model, .5, 0, 23.12, [5.1, .2, 1.25], "#515c64")
        arm.box(model, .5, 0, 24.35, [4.6, 2.2, .28], "#435059")
        for row in range(2):
            for column in range(5):
                along = .5 + (column - 2) * .91 / arm.length
                arm.box(model, along, .22, 23.9 + row, [.78, .79, .21], "#eef5ff")
                model.parts[-1]["illumination"] = "cool wash"


def vingis_track(model, frame):
    _floodlights(model, frame["anchors"])
    surface_start = len(model.parts)
    s = _Surfaces()
    axis = _Side(frame["anchors"]["north"], frame["anchors"]["south"])

    def oval(radius):
        rings = []
        for end, angle in ((0, pi), (1, 0)):
            for i in range(33):
                phi = angle - pi / 2 + i * pi / 32
                rings.append(
                    axis.at(end + cos(phi) * radius / axis.length, sin(phi) * radius)
                )
            lateral = -radius if end == 0 else radius
            for i in range(1, 26):
                rings.append(axis.at(i / 26 if end == 0 else 1 - i / 26, lateral))
        return rings

    # Short segments follow the height grid used by the game for outdoor surfaces.
    inner = oval(35.5)
    outer = oval(44)
    for i, p in enumerate(inner):
        j = (i + 1) % len(inner)
        s.face("#b66550", [(x, 0.18, z) for x, z in (p, inner[j], outer[j], outer[i])])
    # Tessellate the turf so its surface follows the ground between its ends.
    for i in range(26):
        for j in range(16):
            p = [
                (x, 0.24, z)
                for u, v in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                for x, z in [axis.at(u / 26, (v / 16 - 0.5) * 71)]
            ]
            s.face("#638155", p)
    for end, angle in ((0, pi), (1, 0)):
        for radial in range(8):
            for i in range(32):
                points = []
                for radius, segment in (
                    (radial, i),
                    (radial + 1, i),
                    (radial + 1, i + 1),
                    (radial, i + 1),
                ):
                    phi = angle - pi / 2 + segment * pi / 32
                    x, z = axis.at(
                        end + cos(phi) * radius * 35.5 / 8 / axis.length,
                        sin(phi) * radius * 35.5 / 8,
                    )
                    points.append([x, 0.24, z])
                s.face("#ae634f", points)
    for lane in range(8):
        line = oval(35.5 + lane * 1.21)
        for p, q in zip(line, line[1:] + line[:1]):
            model.beam([p[0], 0.28, p[1]], [q[0], 0.28, q[1]], 0.085, "#dfcaba", 4)
    for end in (0, 1):
        depart = -1 if end == 0 else 1
        for offset in (-18, 15):
            axis.box(
                model,
                end + depart * 19 / axis.length,
                offset,
                0.28,
                [4.3, 0.14, 7.1],
                "#d4b992",
            )
    s.finish(model)
    # Share the authored night material with the lenses, using the existing
    # surface colours. No dynamic lights or extra geometry per fixture.
    for part in model.parts[surface_start:]:
        part["illumination"] = "cool wash"


def vingis_stand(model, frame):
    s = _Surfaces()
    walls = _sides(frame["ring"])
    west = min((w for w in walls if w.length > 30), key=lambda w: w.nx)
    depth = min(w.length for w in walls)
    for step in range(6):
        west.box(
            model,
            0.5,
            -(step + 0.5) * depth / 6,
            0.3 + step * 0.23,
            [west.length, 0.6 + step * 0.46, depth / 6 + 0.05],
            "#a4a499",
        )
    for at in (0.02, 0.14, 0.26, 0.38, 0.50, 0.62, 0.74, 0.86, 0.98):
        west.box(model, at, -depth * 0.79, 3.05, [0.24, 6.1, 0.24], "#687572")
    s.prism(frame["ring"], 5.4, 5.8, "#989993", "#6e7574")
    s.finish(model)
