"""Public exteriors from the tenth Vilnius architecture review."""

from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _glazing, _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def _outward(a, b, footprint):
    side = _Side(a, b)
    return _Side(b, a) if footprint.covers(Point(side.at(0.5, 0.15))) else side


def raduszkiewicz_palace(model, frame):
    anchors = frame["anchors"]
    walls, roof, trim = "#c69f80", "#65717b", "#d9b79a"
    outline = Polygon(frame["ring"])
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.4, 10.1, walls, roof)
    _pitched(surface, outline, 10.1, 2.8, roof)
    for side in _sides(frame["ring"]):
        if side.length < 3.1:
            continue
        bays = max(1, round(side.length / 3.4))
        for i in range(bays):
            pos = (i + 0.5) / bays
            for low, spring, width in ((1.3, 3.3, 1.5), (5.6, 7.3, 1.12)):
                _arch(
                    surface,
                    side,
                    pos,
                    width + 0.24,
                    low - 0.12,
                    spring + 0.08,
                    trim,
                    0.09,
                )
                _arch(surface, side, pos, width, low, spring, "#4a4b50", 0.12)
        for h in (4.72, 9.23, 9.82):
            surface.wall(side, 0, 1, h, h + 0.16, trim, 0.12)
    # The circular south-west projection in the cadastral ring fixes the turret centre.
    x, z = frame["anchors"]["round_tower"]
    model.cylinder([x, 7.45, z], 2.55, 2.68, 15.9, walls, sides=12)
    for y, rad, thick in (
        (5, 2.7, 0.3),
        (12.65, 2.76, 0.36),
        (14.6, 2.91, 0.54),
        (15.55, 2.96, 0.28),
    ):
        model.cylinder([x, y, z], rad, rad, thick, trim, sides=12)
    for i in range(12):
        angle = 2 * pi * i / 12
        model.box(
            [x + 2.72 * cos(angle), 16.01, z + 2.72 * sin(angle)],
            [0.45, 0.78, 0.85],
            walls,
            -angle,
        )
    front = _outward(anchors["entry_west"], anchors["entry_east"], outline)
    front.box(model, 0.5, 1.1, 4.0, [front.length, 8.0, 2.45], walls)
    for at in (0.16, 0.5, 0.84):
        side = _Side(front.at(0, 2.35), front.at(1, 2.35))
        _arch(surface, side, at, 1.12, 3, 6.1, "#484347", 0.06)
    for at in (0.04, 0.35, 0.65, 0.96):
        px, pz = front.at(at, 1.9)
        model.box([px, 10.05, pz], [0.82, 3.8, 0.82], trim, front.yaw)
        model.cylinder(
            [px, 12.76, pz], 0, 0.72, 1.68, roof, sides=4, yaw=front.yaw + pi / 4
        )
    surface.finish(model)


def kablys(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    outline = Polygon(frame["ring"])
    outer = _outward(a["outer_w"], a["outer_e"], outline)
    # The street porch occupies the northern end; the principal hall starts behind its columns.
    cut = Polygon(
        [outer.at(-0.3, 2), outer.at(1.3, 2), outer.at(1.3, -4.3), outer.at(-0.3, -4.3)]
    )
    body = outline.difference(cut)
    wall, stone = "#d5c8b7", "#e7daca"
    surface.prism(body.exterior.coords, -1.5, 9.0, wall, "#918c80")
    _pitched(surface, body, 9, 2.15, "#a09b91")
    for side in _sides(body.exterior.coords):
        if side.length < 5:
            continue
        bays = max(1, round(side.length / 4.5))
        for i in range(bays):
            _window(surface, side, (i + 0.5) / bays, 1.4, 3.9, 2.25)
    for step in range(5):
        outer.box(
            model,
            0.5,
            1.35 - step * 0.31,
            0.18 + step * 0.17,
            [outer.length * 0.91, 0.38, 0.9],
            "#b9a696",
        )
    for i in range(8):
        x, z = outer.at(0.055 + i * 0.89 / 7, -0.66)
        model.cylinder([x, 4.95, z], 0.41, 0.56, 7.8, stone, 16)
        model.cylinder([x, 8.65, z], 0.71, 0.42, 0.76, stone, 12)
        model.box([x, 8.95, z], [1.35, 0.55, 1.35], stone, outer.yaw)
        model.cylinder([x, 1.14, z], 0.64, 0.75, 0.38, stone, 12)
    outer.box(model, 0.5, -2, 9.5, [outer.length, 1.2, 5.1], stone)
    _pediment(surface, outer, 0.5, outer.length, 10, 2.94, "#d4c2a9", 0.56)
    _pediment(surface, outer, 0.5, outer.length * 0.86, 10.24, 2.26, stone, 0.68)
    # The top arm penetrates the pediment. The bend projects towards Kauno Street.
    # The profile is drawn in outward metres and height above the local ground.
    hook = [
        (0.45, 12.4),
        (2.65, 12.4),
        (2.65, 7.95),
        (2.83, 7.40),
        (3.17, 7.21),
        (3.50, 7.30),
        (3.85, 7.81),
        (3.80, 6.88),
        (3.36, 6.45),
        (2.76, 6.38),
        (2.22, 6.67),
        (1.95, 7.30),
        (1.95, 11.6),
        (0.45, 11.6),
    ]

    def vertex(point, across):
        depth, level = point
        x, z = outer.at(0.5 + across / outer.length, depth)
        return x, level, z

    for p, q in zip(hook, hook[1:] + hook[:1]):
        surface.face(
            "#694735",
            [vertex(p, -0.46), vertex(q, -0.46), vertex(q, 0.46), vertex(p, 0.46)],
        )
    for triangle in constrained_delaunay_triangles(Polygon(hook)).geoms:
        edge = list(triangle.exterior.coords)[:3]
        for across in (-0.46, 0.46):
            surface.face("#81513a", [vertex(point, across) for point in edge])
    surface.finish(model)


def pilaites_prayer_house(model, frame):
    surface = _Surfaces()
    walls = "#d4cbad"
    surface.prism(frame["ring"], -1.6, frame["height"], walls, "#686969")
    for side in _sides(frame["ring"]):
        if side.length < 3:
            continue
        bays = max(1, round(side.length / 3.6))
        for i in range(bays):
            for sill in (1.0, 4.4, 7.15):
                _window(surface, side, (i + 0.5) / bays, 1.55, sill, 1.48)
        surface.wall(side, 0, 1, 9.8, 10.1, "#b8b2a1", 0.10)
    surface.finish(model)


def big_vilnius(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    a = frame["anchors"]
    height = frame["height"]
    surface.prism(frame["ring"], -1.7, height, "#a8a9a7", "#686866")
    for side in _sides(frame["ring"]):
        if side.length > 12:
            surface.wall(side, 0, 1, height - 0.28, height + 0.15, "#d0cdc1", 0.10)
    street = _outward(a["forecourt_w"], a["street_end"], outline)
    surface.wall(street, 0, 1, 1.4, height - 0.7, "#c96e3d", 0.13)
    for end in ("forecourt_w", "forecourt_e"):
        side = _outward(a["forecourt_n"], a[end], outline)
        surface.wall(side, 0, 1, 1.23, height - 0.70, "#c96e3d", 0.12)
        _glazing(surface, side, 0.25, 2.50, 1, 2.4, 0.035, 0.15)
        side.box(model, 0.5, 0.8, 2.52, [side.length, 0.27, 1.80], "#a4a4a2")
    for side in _sides(frame["ring"]):
        if side.length < 13 and side.at(0.5)[0] > 0 and side.at(0.5)[1] > 0:
            _glazing(surface, side, 0.85, 8.9, 3, 2.6, 0.035, 0.10)
    long = _outward(a["roof_n"], a["roof_e"], outline)
    for u, depth in ((0.23, 9), (0.45, 11), (0.63, 12), (0.75, 26), (0.33, 25)):
        long.box(model, u, -depth, height + 0.78, [4.7, 1.56, 2.8], "#b8b7ae")
    surface.finish(model)


def markuciai_manor(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    outline = Polygon(ring)
    a = frame["anchors"]
    body, roof = "#c6a557", "#526377"
    surface.prism(ring, -1.5, 4.7, body, roof)
    _pitched(surface, outline, 4.7, 2.25, roof)
    for side in _sides(ring):
        surface.wall(side, 0, 1, -0.8, 0.8, "#a69b82", 0.06)
        if side.length < 2:
            if Point(side.at(0.5)).distance(Point(a["bay_center"])) < 4:
                _window(surface, side, 0.5, side.length * 0.82, 1.20, 2.45)
            continue
        n = max(1, round(side.length / 3.4))
        for j in range(n):
            _window(surface, side, (j + 0.5) / n, 1.28, 1.28, 2.00)
    # The west bay carries the octagonal belvedere over the dark timber balcony.
    x, z = a["bay_center"]
    model.cylinder([x, 4.75, z], 2.65, 2.7, 0.30, "#654c3b", sides=8)
    for i in range(8):
        ang = 2 * pi * i / 8
        model.box(
            [x + 2.34 * cos(ang), 5.65, z + 2.34 * sin(ang)],
            [0.18, 1.7, 0.18],
            "#624633",
        )
    model.cylinder([x, 5.10, z], 2.4, 2.45, 0.64, body, sides=8)
    model.cylinder([x, 7.38, z], 0, 3.1, 1.9, roof, sides=8)
    # Glazed veranda adjoining the rounded bay, facing the park steps.
    west = _outward(a["veranda_s"], a["veranda_n"], outline)
    west.box(model, 0.5, 0.55, 2.09, [west.length, 3, 1.15], body)
    _glazing(
        surface,
        _Side(west.at(0, 1.16), west.at(1, 1.16)),
        1.18,
        3.68,
        1,
        1.12,
        0.04,
        0.05,
    )
    # The park-facing glass wall has a shallow gable and a transverse metal roof.
    for depth in (1.39, -4.1):
        _pediment(surface, west, 0.5, west.length + 0.25, 3.80, 1.56, body, depth)
    for start, end, lower, upper in (
        (-0.025, 0.5, 3.88, 5.46),
        (0.5, 1.025, 5.46, 3.88),
    ):
        corners = [
            (start, 1.5, lower),
            (end, 1.5, upper),
            (end, -4.2, upper),
            (start, -4.2, lower),
        ]
        face = []
        for pos, depth, level in corners:
            px, pz = west.at(pos, depth)
            face.append((px, level, pz))
        surface.face(roof, face)
    surface.finish(model)
