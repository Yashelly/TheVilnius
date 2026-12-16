"""Vilnius civic buildings, the Balsiai shopping hall and the Vingis burial chapel."""

from shapely.geometry import Point, Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def _gable(surface, side, depth, eave, rise, wall, roof):
    def p(at, back, y):
        x, z = side.at(at, -back)
        return x, y, z

    for back in (0, depth):
        surface.face(
            wall, [p(0, back, eave), p(1, back, eave), p(0.5, back, eave + rise)]
        )
    for edge in (0, 1):
        surface.face(
            roof,
            [
                p(edge, 0, eave),
                p(edge, depth, eave),
                p(0.5, depth, eave + rise),
                p(0.5, 0, eave + rise),
            ],
        )


def town_hall(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    body = Polygon([a[k] for k in ("body_nw", "body_ne", "body_se", "body_sw")])
    walls = "#e8e1cf"
    trim = "#f3eddf"
    roof = "#948879"
    s.prism(body.exterior.coords, -1.4, 11.6, walls, roof)
    _pitched(s, body, 11.6, 6.5, roof)
    front = _Side(a["portico_e"], a["portico_w"])
    # Orient the outward normal toward the plaza in the local east/south frame.
    if front.nz > 0:
        front = _Side(front.b, front.a)
    for side in _sides(body.exterior.coords):
        s.wall(side, 0, 1, 0.1, 0.68, "#a9a092", 0.1)
        s.wall(side, 0, 1, 10.96, 11.52, trim, 0.16)
        if side.nx * front.nx + side.nz * front.nz > 0.95:
            for bay in range(5):
                at = 0.5 + (bay - 2) * 0.176
                s.wall(front, at - 0.030, at + 0.030, 0.85, 4.49, "#403f3a", -5.88)
                s.wall(front, at - 0.025, at + 0.025, 6.02, 8.82, "#515453", -5.88)
            continue
        bays = 9 if side.length > 39 else 7
        for i in range(bays):
            at = (i + 0.5) / bays
            _window(s, side, at, 1.44, 1.15, 2.45)
            _window(s, side, at, 1.65, 6.18, 3.06)
    width = front.length
    for step in range(5):
        depth = 2.6 - 0.43 * step
        front.box(
            model,
            0.5,
            (depth - 6.1) / 2,
            0.095 + 0.17 * step,
            [width + (4 - step) * 0.24, 0.20, 6.1 + depth],
            "#a19888",
        )
    for i in range(6):
        at = 0.055 + 0.89 * i / 5
        x, z = front.at(at, -0.9)
        model.cylinder([x, 5.19, z], 0.64, 0.83, 8.72, trim, 18)
        model.cylinder([x, 9.69, z], 0.94, 0.64, 0.33, trim, 18)
        front.box(model, at, -0.9, 9.97, [1.87, 0.28, 1.87], trim)
    for at in (0, 1):
        front.box(model, at, 0.24, 0.69, [1.55, 1.36, 4.76], "#a39c90")
    front.box(model, 0.5, -3.1, 10.72, [width, 1.5, 6.6], walls)
    front.box(model, 0.5, -3.05, 11.56, [width + 0.58, 0.32, 6.9], trim)
    _gable(s, front, 12, 11.72, 4.15, "#ded7c9", roof)
    _pediment(s, front, 0.5, width * 0.83, 12.02, 3.18, "#c8bfad", 0.10)
    for i in range(17):
        front.box(model, 0.027 + i * 0.059, 0.26, 10.82, [0.37, 0.77, 0.13], trim)
    # The civic arms read as a shallow stone shield at the centre of the tympanum.
    shield = [
        (-0.72, 14.48),
        (0.72, 14.48),
        (0.67, 13.50),
        (0.42, 13.12),
        (0, 12.92),
        (-0.42, 13.12),
        (-0.67, 13.50),
    ]
    points = []
    for dx, y in shield:
        x, z = front.at(0.5 + dx / width, 0.17)
        points.append([x, y, z])
    s.face("#b7af9f", points)
    for start, end in zip(points, points[1:] + points[:1]):
        model.beam(start, end, 0.07, trim)
    for at in (0, 1):
        x, z = front.at(at, 0.15)
        u, v = front.at(0.5, 0.15)
        model.beam([x, 11.86, z], [u, 16.0, v], 0.19, trim)
    s.finish(model)


def repnin_chapel(model, frame):
    s = _Surfaces()
    sides = _sides(frame["ring"])
    end = min(sides, key=lambda side: side.nx)
    length = max(side.length for side in sides)
    pink, ivory = "#c8a9a0", "#e7d8c5"
    s.prism(frame["ring"], -1.1, 4.0, pink, "#806451")
    _gable(s, end, length, 4.08, 1.85, pink, "#816457")
    for side in sides:
        s.wall(side, 0, 1, 3.77, 4.10, ivory, 0.15)
        if side.length > end.length + 0.5:
            _arch(s, side, 0.5, 1.4, 1.05, 2.0, ivory, 0.05)
            _arch(s, side, 0.5, 1.1, 1.13, 1.97, "#534c47", 0.08)
    for at in (0.05, 0.19, 0.81, 0.95):
        x, z = end.at(at, 0.07)
        model.cylinder([x, 1.94, z], 0.21, 0.31, 3.8, ivory, 12)
    end.box(model, 0.5, 0.07, 1.40, [1.6, 2.77, 0.14], "#494440")
    _pediment(s, end, 0.5, end.length * 0.8, 4.22, 1.45, "#a58c80", 0.07)
    # The low walled burial enclosure and pedimented opening appear in the 2022 photograph.
    edge = 2.45
    left, right = -edge / end.length, 1 + edge / end.length
    enclosure = [
        end.at(left, edge),
        end.at(right, edge),
        end.at(right, -length - edge),
        end.at(left, -length - edge),
    ]
    for wall in _sides(enclosure):
        gate = wall.nz > 0.8
        runs = [(0, 0.40), (0.60, 1)] if gate else [(0, 1)]
        for lo, hi in runs:
            wall.box(
                model,
                (lo + hi) / 2,
                0,
                0.62,
                [(hi - lo) * wall.length, 1.35, 0.27],
                pink,
            )
            wall.box(
                model,
                (lo + hi) / 2,
                0,
                1.34,
                [(hi - lo) * wall.length, 0.16, 0.34],
                ivory,
            )
        if gate:
            for at in (0.39, 0.61):
                wall.box(model, at, 0, 1.12, [0.37, 2.38, 0.47], ivory)
            wall.box(model, 0.5, 0, 2.31, [wall.length * 0.26, 0.24, 0.55], ivory)
            _pediment(s, wall, 0.5, wall.length * 0.27, 2.42, 0.55, pink, 0.23)
    u, v = end.at(0.5, -length / 2)
    model.beam([u, 5.6, v], [u, 6.45, v], 0.045, "#534e46")
    model.beam([u, 6.22, v - 0.22], [u, 6.22, v + 0.22], 0.04, "#534e46")
    s.finish(model)


def zali_centre(model, frame):
    s = _Surfaces()
    outline = Polygon(frame["ring"])
    s.prism(frame["ring"], -1.6, 6.6, "#826c54", "#878979")
    garden = outline.buffer(-0.85, join_style="mitre")
    s.roof(garden.exterior.coords, 6.69, "#72804c")
    for side in _sides(frame["ring"]):
        s.wall(side, 0, 1, 6.04, 6.7, "#655749", 0.13)
        if side.nz > 0.55:
            continue
        bays = max(1, round(side.length / 3.5))
        for i in range(bays):
            s.wall(
                side, (i + 0.05) / bays, (i + 0.95) / bays, 0.42, 4.70, "#40575a", 0.08
            )
        for i in range(bays * 2):
            pos = (i + 0.5) / (2 * bays)
            side.box(model, pos, 0.31, 3.30, [0.20, 6, 0.47], "#ae8b63")
    for x, z in frame["anchors"].values():
        model.box([x, 6.94, z], [1.2, 0.51, 1.65], "#b8b7a5")
    s.finish(model)


def foreign_ministry(model, frame):
    s = _Surfaces()
    outline = Polygon(frame["ring"])
    a = frame["anchors"]
    street = _Side(a["front_s"], a["front_n"])
    if street.nx < 0:
        street = _Side(street.b, street.a)
    main = Polygon(
        [
            street.at(-0.012, 0.35),
            street.at(1.012, 0.35),
            street.at(1.012, -17.8),
            street.at(-0.012, -17.8),
        ]
    )
    front_wing = main.intersection(outline)
    stone, trim = "#998f7d", "#b4a893"
    s.prism(frame["ring"], -1.5, 13.3, "#a69e8f", "#797c7b")
    s.prism(front_wing.exterior.coords, 13.25, 16.5, stone, "#797d79")
    _pitched(s, front_wing, 16.5, 2.3, "#797d79")
    for side in _sides(outline.exterior.coords):
        if side.length < 5:
            continue
        street_side = Point(side.at(0.5)).distance(Point(street.at(0.5))) < 4
        if street_side:
            continue
        count = max(1, round(side.length / 4.0))
        for i in range(count):
            at = (i + 0.5) / count
            for y in (1.25, 4.75, 8.35):
                _window(s, side, at, 1.22, y, 1.78)
    s.wall(street, 0, 1, -1.2, 16.52, stone, 0.07)
    for y in (1.0, 7.88, 15.77, 16.4):
        s.wall(street, 0, 1, y, y + 0.22, trim, 0.24)
    bays = 15
    for i in range(bays):
        at = (i + 0.5) / bays
        for y in (1.3, 4.7, 8.35):
            _window(s, street, at, 1.41, y, 2.24)
        _arch(s, street, at, 1.75, 11.85, 13.93, "#525853", 0.12)
        if 1 <= i < bays - 2:
            street.box(model, (i + 1) / bays, 0.18, 9.99, [0.64, 11.52, 0.52], trim)
    for at in (0.375, 0.5, 0.625):
        street.box(model, at, 0.28, 3.45, [1.5, 6.9, 0.8], trim)
    s.finish(model)
