"""Vilnius Antakalnis church and Žvėrynas Composers' House exteriors."""

from itertools import pairwise
from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_museums import _arch, _pediment
from .landmark_next import _Side, _sides, _Surfaces


def _cap(s, x, z, profile, color, sides):
    """Turn a radial section around the vertical axis."""
    for (r0, low), (r1, high) in pairwise(profile):
        for i in range(sides):
            a, b = 2 * pi * i / sides, 2 * pi * (i + 1) / sides
            s.face(
                color,
                [
                    (x + r0 * cos(a), low, z + r0 * sin(a)),
                    (x + r0 * cos(b), low, z + r0 * sin(b)),
                    (x + r1 * cos(b), high, z + r1 * sin(b)),
                    (x + r1 * cos(a), high, z + r1 * sin(a)),
                ],
            )


def _cross(model, x, z, y, height, face):
    metal = "#68513b"
    model.beam([x, y, z], [x, y + height, z], 0.075, metal)
    x1, z1 = face.dx / face.length * height * 0.21, face.dz / face.length * height * 0.21
    model.beam(
        [x - x1, y + height * 0.66, z - z1], [x + x1, y + height * 0.66, z + z1], 0.068, metal
    )


def _gable(s, side, start, end, half, eave, peak, color):
    def at(u, v, y):
        x, z = side.at(u / side.length, v)
        return x, y, z

    for sign in (-1, 1):
        s.face(
            color,
            [
                at(start, sign * half, eave),
                at(end, sign * half, eave),
                at(end, 0, peak),
                at(start, 0, peak),
            ],
        )
    for u in (start, end):
        s.face("#e5d7bc", [at(u, -half, eave), at(u, half, eave), at(u, 0, peak)])


def peter_paul(model, frame):
    s = _Surfaces()
    rings, attrs = frame["part_rings"], frame["part_attributes"]
    cream, trim, tile = "#e7d8b8", "#f7edd6", "#a45b48"
    shell = Polygon(frame["ring"])
    s.prism(frame["ring"], -1.6, 9.9, cream, tile)
    for side in _sides(shell.simplify(0.23).exterior.coords):
        if side.length > 4:
            s.wall(side, 0, 1, 9.45, 9.9, trim, 0.09)
            count = max(1, round(side.length / 5))
            for i in range(count):
                _arch(s, side, (i + 0.5) / count, 1.65, 4.3, 6.85, "#5e6057", 0.06)

    # The long, low aisle roof, higher nave and transverse arm meet under the drum.
    cross = Polygon(rings["drum"]).centroid
    towers = [Polygon(rings[key]) for key in ("tower_n", "tower_s")]
    front_mid = (
        (towers[0].centroid.x + towers[1].centroid.x) / 2,
        (towers[0].centroid.y + towers[1].centroid.y) / 2,
    )
    axis = _Side(front_mid, (cross.x, cross.y))
    axis_length = axis.length
    all_uv = [
        (
            (x - front_mid[0]) * axis.dx / axis_length + (z - front_mid[1]) * axis.dz / axis_length,
            (x - front_mid[0]) * axis.nx + (z - front_mid[1]) * axis.nz,
        )
        for x, z in rings["nave"]
    ]
    nave_start, nave_end = min(p[0] for p in all_uv), max(p[0] for p in all_uv)
    low_half = max(abs(v) for _, v in all_uv)
    _gable(s, axis, nave_start, nave_end, low_half, 9.9, 15, tile)
    a, b = axis.at(nave_start / axis_length, -5.8), axis.at(nave_end / axis_length, 5.8)
    nave = [a, axis.at(nave_start / axis_length, 5.8), b, axis.at(nave_end / axis_length, -5.8)]
    s.prism(nave, 10.1, 15.1, cream, tile)
    high = float(attrs["crossing"]["height"])
    _gable(s, axis, nave_start, nave_end, 5.8, 15.1, high, tile)
    arm = _Side(axis.at(1, -12.2), axis.at(1, 12.2))
    transept = [arm.at(0, -6.8), arm.at(0, 6.8), arm.at(1, 6.8), arm.at(1, -6.8)]
    s.prism(transept, 9.4, 15, cream, tile)
    _gable(s, arm, 0, arm.length, 6.8, 15, high, tile)

    # Three round eastern appendages and the central drum have mapped height profiles.
    for key in ("apse", "chapel_n", "chapel_s", "drum", "lantern"):
        p = Polygon(rings[key])
        x, z = p.centroid.x, p.centroid.y
        r = (p.area / pi) ** 0.5
        h = float(attrs[key]["height"])
        rise = float(attrs[key]["roof:height"])
        eave = h - rise
        low = 26.5 if key == "lantern" else 15 if key == "drum" else -0.8
        s.prism(rings[key], low, eave, trim if key == "lantern" else cream, tile)
        steps = [(r * cos(i * pi / 20), eave + rise * sin(i * pi / 20)) for i in range(11)]
        _cap(s, x, z, steps, tile, 24)
        if key in {"drum", "lantern"}:
            for i in range(8):
                angle = 2 * pi * i / 8
                wall = _Side(
                    (x + r * cos(angle) - sin(angle), z + r * sin(angle) + cos(angle)),
                    (x + r * cos(angle) + sin(angle), z + r * sin(angle) - cos(angle)),
                )
                _arch(
                    s,
                    wall,
                    0.5,
                    1.35 if key == "drum" else 0.62,
                    eave - 2.65,
                    eave - 1.0,
                    "#77756a",
                    0.06,
                )
            model.cylinder([x, eave - 0.15, z], r + 0.24, r + 0.17, 0.36, trim)
        if key == "lantern":
            _cross(model, x, z, h, frame["height"] - h, arm)

    # Two short belfries flank the taller central screen seen from the forecourt.
    for p in towers:
        x, z = p.centroid.x, p.centroid.y
        w = (p.area / pi) ** 0.5
        s.prism(p.exterior.coords, -1.2, 12.8, cream, trim)
        model.cylinder([x, 15.95, z], w * 0.89, w * 0.98, 6.4, cream, 12)
        model.cylinder([x, 20.05, z], w * 0.86, w * 0.89, 3.8, trim, 12)
        for level, radius in ((12.8, w * 1.05), (18.4, w * 0.99), (21.72, w * 0.92)):
            model.cylinder([x, level, z], radius, radius - 0.16, 0.48, trim, 12)
        for i in range(8):
            angle = 2 * pi * i / 8
            for radius, foot, spring in ((w * 0.94, 14.05, 16.3), (w * 0.86, 19.1, 20.35)):
                a = (x + radius * cos(angle) - sin(angle), z + radius * sin(angle) + cos(angle))
                b = (x + radius * cos(angle) + sin(angle), z + radius * sin(angle) - cos(angle))
                _arch(s, _Side(a, b), 0.5, 1.04, foot, spring, "#706f63", 0.035)
        h = float(attrs["tower_n"]["height"])
        _cap(
            s,
            x,
            z,
            [(w * 0.94, 21.9), (w * 0.84, 22.7), (w * 0.54, 23.5), (w * 0.23, h - 0.7), (0.27, h)],
            tile,
            16,
        )
        model.cylinder([x, h + 0.35, z], 0.17, 0.40, 0.7, "#68513b")
        _cross(model, x, z, h + 0.7, 2.1, arm)

    # The portal projects beyond the towers and the rectangular aisle roof.
    end_walls = [
        wall
        for wall in _sides(shell.simplify(0.23).exterior.coords)
        if wall.length > 8 and (wall.nx * axis.dx + wall.nz * axis.dz) / axis.length < -0.93
    ]
    f = min(
        end_walls,
        key=lambda wall: (
            (wall.at(0.5)[0] - front_mid[0]) * axis.dx + (wall.at(0.5)[1] - front_mid[1]) * axis.dz
        ),
    )
    s.wall(f, 0, 1, -1.0, 17.4, cream, 0.28)
    for h in (10.55, 11.02, 16.95, 17.4):
        f.box(model, 0.5, 0.5, h, [f.length + 0.7, 0.27, 0.68], trim)
    for at in (0.09, 0.21, 0.79, 0.91):
        x, z = f.at(at, 0.71)
        model.cylinder([x, 5.54, z], 0.39, 0.49, 9.78, trim, 14)
        model.cylinder([x, 10.36, z], 0.61, 0.59, 0.56, trim, 12)
        model.cylinder([x, 1.04, z], 0.58, 0.65, 0.77, trim, 12)
    _arch(s, f, 0.5, 2.55, 0.02, 3.25, "#685344", 0.49)
    _arch(s, f, 0.5, 1.8, 6.12, 8.0, "#a18c71", 0.49)
    _arch(s, f, 0.5, 2.05, 11.68, 14.45, "#516370", 0.49)
    _pediment(s, f, 0.5, f.length + 1.1, 17.5, 2.9, trim, 0.53)
    _pediment(s, f, 0.5, 6.8, 17.59, 2.02, cream, 0.56)
    s.finish(model)


def composers_house(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    # South glazed end faces A. Mickevičiaus. The hall cantilevers over a recessed entrance.
    front = _Side(a["south_west"], a["south_east"])
    rear = _Side(a["north_west"], a["north_east"])

    def point(u, v):
        x, z = front.at(u)
        rx, rz = rear.at(u)
        return x + (rx - x) * v, z + (rz - z) * v

    def vertex(u, v, y):
        x, z = point(u, v)
        return x, y, z

    def roof(v):
        return 6.18 + (2.22 * (0.54 - v) / 0.54 if v < 0.54 else 1.78 * (v - 0.54) / 0.46)

    base = [point(0.06, 0.075), point(0.94, 0.075), point(0.94, 0.96), point(0.06, 0.96)]
    s.prism(base, -1.4, 3.45, "#905f4c", "#735544")
    basefront = min(_sides(base), key=lambda side: -side.nz)
    s.wall(basefront, 0.12, 0.87, 0.28, 3.32, "#414e4e", 0.025)
    for u in (0.13, 0.3, 0.47, 0.64, 0.81):
        s.wall(basefront, u, u + 0.012, 0.28, 3.32, "#87765e", 0.055)
    for v in (0, 1):
        color = "#f0ebdd"
        s.face(
            color,
            [vertex(0, v, 3.32), vertex(1, v, 3.32), vertex(1, v, roof(v)), vertex(0, v, roof(v))],
        )
        for i in range(7):
            left = 0.055 + i * 0.127
            s.face(
                "#6d8283",
                [
                    vertex(left, v - 0.002 if v == 0 else v + 0.002, 3.62),
                    vertex(left + 0.108, v - 0.002 if v == 0 else v + 0.002, 3.62),
                    vertex(left + 0.108, v - 0.002 if v == 0 else v + 0.002, roof(v) - 0.42),
                    vertex(left, v - 0.002 if v == 0 else v + 0.002, roof(v) - 0.42),
                ],
            )
            glass_v = -0.003 if v == 0 else 1.003
            for y in (3.96, roof(v) - 0.68):
                s.face(
                    "#706454",
                    [
                        vertex(left, glass_v, y),
                        vertex(left + 0.108, glass_v, y),
                        vertex(left + 0.108, glass_v, y + 0.075),
                        vertex(left, glass_v, y + 0.075),
                    ],
                )
    for v0, v1 in ((-0.025, 0.54), (0.54, 1.025)):
        for u in (0, 1):
            s.face(
                "#e8e2d4",
                [
                    vertex(u, v0, 3.32),
                    vertex(u, v1, 3.32),
                    vertex(u, v1, roof(v1)),
                    vertex(u, v0, roof(v0)),
                ],
            )
        s.face(
            "#a5a6a0",
            [
                vertex(-0.024, v0, roof(v0)),
                vertex(1.024, v0, roof(v0)),
                vertex(1.024, v1, roof(v1)),
                vertex(-0.024, v1, roof(v1)),
            ],
        )
        for u in (-0.024, 1.024):
            s.face(
                "#a8a99f",
                [
                    vertex(u, v0, roof(v0)),
                    vertex(u, v1, roof(v1)),
                    vertex(u, v1, roof(v1) - 0.18),
                    vertex(u, v0, roof(v0) - 0.18),
                ],
            )
    for v in (0.58, 0.76, 0.9):
        for u in (-0.002, 1.002):
            s.face(
                "#796b54",
                [
                    vertex(u, v, 3.8),
                    vertex(u, v + 0.022, 3.8),
                    vertex(u, v + 0.022, roof(v) - 0.65),
                    vertex(u, v, roof(v) - 0.65),
                ],
            )
    for u in (0.055, 0.945):
        for v in (0.07, 0.32):
            x, z = point(u, v)
            model.box([x, 1.67, z], [0.32, 3.35, 0.32], "#785a45", front.yaw)
    x, z = point(0.79, 0.62)
    model.box([x, roof(0.62) + 0.48, z], [1.35, 1.30, 1.18], "#965d48", front.yaw)
    s.finish(model)
