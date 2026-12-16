"""Vilnius synagogue, cemetery chapel, arrivals terminal and ice arena."""

import itertools
from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _glazing, _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def _rectangle(side, left, right, near, far):
    return [
        side.at(left, near),
        side.at(right, near),
        side.at(right, far),
        side.at(left, far),
    ]


def _circle(surface, side, u, level, radius, color, offset):
    points = []
    for i in range(24):
        angle = 2 * pi * i / 24
        x, z = side.at(u + radius * cos(angle) / side.length, offset)
        points.append((x, level + radius * sin(angle), z))
    surface.face(color, points)


def _line(side, u, level, offset):
    x, z = side.at(u, offset)
    return [x, level, z]


def _gable(surface, model, face, eave, rise, depth, wall, roof, trim):
    # The ridge runs perpendicular to the front, between the two matching gables.
    rear = _Side(face.at(1, -depth), face.at(0, -depth))
    for edge in (face, rear):
        _pediment(surface, edge, 0.5, edge.length, eave, rise, wall, 0.01)
        for u in (0, 1):
            model.beam(
                _line(edge, u, eave, 0.05),
                _line(edge, 0.5, eave + rise, 0.05),
                0.13,
                trim,
            )
    for u in (0, 1):
        surface.face(
            roof,
            [
                _line(face, u, eave, 0),
                _line(face, 0.5, eave + rise, 0),
                _line(rear, 0.5, eave + rise, 0),
                _line(rear, 1 - u, eave, 0),
            ],
        )


def choral_synagogue(model, frame):
    surface = _Surfaces()
    cream, light, shadow = "#e0d4b8", "#f0e2c6", "#ac9b7e"
    blue, metal = "#657e8c", "#747c80"
    front = _Side(frame["anchors"]["front_nw"], frame["anchors"]["front_se"])
    surface.prism(frame["ring"], -1.2, 6.5, cream, metal)
    hall = _rectangle(front, 0.05, 0.96, -2.4, -26)
    surface.prism(hall, 6.4, 10.1, cream, metal)
    _pitched(surface, Polygon(hall), 10.1, 2.45, metal)
    for wall in _sides(hall):
        wall.box(model, 0.5, 0.15, 9.91, [wall.length, 0.35, 0.29], light)
        for u in (0.19, 0.39, 0.61, 0.81):
            _arch(surface, wall, u, 1.24, 6.6, 8.55, "#4a5357", 0.075)
    # From Pylimo Street the roundels bracket the deep portal and its triple arcade.
    facade = _Side(front.at(0.02, 1.02), front.at(0.98, 1.02))
    central = _Side(facade.at(0.24, 0.12), facade.at(0.76, 0.12))
    facade.box(model, 0.5, -1.42, 6.05, [facade.length, 12.1, 2.9], cream)
    _gable(surface, model, central, 12.05, 2.6, 3.4, light, metal, shadow)
    _arch(surface, central, 0.5, central.length * 0.995, 1.05, 6.1, light, 0.075)
    _arch(surface, central, 0.5, central.length * 0.875, 1.15, 6.12, "#77684f", 0.1)
    _arch(surface, central, 0.5, central.length * 0.775, 5.2, 6.18, "#627988", 0.14)
    central.box(model, 0.5, 0.36, 4.9, [central.length * 0.86, 0.4, 0.44], cream)
    for u in (0.245, 0.5, 0.755):
        _arch(surface, central, u, central.length * 0.205, 0.8, 3.38, light, 0.18)
        _arch(surface, central, u, central.length * 0.165, 1.01, 3.28, "#453b30", 0.22)
    for u in (0.36, 0.64):
        x, z = central.at(u, 0.34)
        for offset in (-0.12, 0.12):
            model.cylinder([x + offset, 2.88, z], 0.14, 0.2, 4.12, light, sides=10)
        central.box(model, u, 0.35, 6.37, [0.26, 3.1, 0.34], light)
    for u, top in (
        (0.21, 8.28),
        (0.28, 9.16),
        (0.43, 10.1),
        (0.5, 10.35),
        (0.57, 10.1),
        (0.72, 9.16),
        (0.79, 8.28),
    ):
        central.box(
            model, u, 0.19, (5.22 + top) / 2, [0.045, top - 5.22, 0.05], "#b4a483"
        )
    for level, width in ((6.3, 0.76), (7.65, 0.71), (8.65, 0.57), (9.5, 0.42)):
        central.box(
            model, 0.5, 0.19, level, [central.length * width, 0.044, 0.05], "#b4a483"
        )
    _circle(surface, central, 0.5, 12.46, 0.52, shadow, 0.16)
    for phase in (pi / 2, -pi / 2):
        star = [
            _line(
                central,
                0.5 + 0.37 * cos(phase + i * 2 * pi / 3) / central.length,
                12.46 + 0.37 * sin(phase + i * 2 * pi / 3),
                0.18,
            )
            for i in range(3)
        ]
        for a, b in zip(star, star[1:] + star[:1]):
            model.beam(a, b, 0.026, light, sides=6)
    for u in (0.47, 0.53):
        _arch(surface, central, u, 0.57, 14.54, 15.58, cream, 0.16)
        central.box(model, u, -0.03, 15.0, [0.53, 1.05, 0.32], cream)
    for left, right in ((0.015, 0.255), (0.745, 0.985)):
        bay = _Side(facade.at(left, 0.22), facade.at(right, 0.22))
        surface.prism(_rectangle(bay, 0, 1, 0, -2.75), -0.6, 12.45, cream, metal)
        for level in (
            0.55,
            1.15,
            2.11,
            3.08,
            3.95,
            4.8,
            6.25,
            7.37,
            10.08,
            10.45,
            11.55,
            12.35,
        ):
            bay.box(model, 0.5, 0.06, level, [bay.length + 0.12, 0.11, 0.26], light)
        for level in (11.26, 12.12):
            bay.box(model, 0.5, 0.08, level, [bay.length + 0.28, 0.18, 0.38], shadow)
        for u in (0.32, 0.68):
            _arch(surface, bay, u, 0.69, 1.47, 2.56, shadow, 0.11)
            _arch(surface, bay, u, 0.46, 1.48, 2.49, "#414240", 0.12)
        _circle(surface, bay, 0.5, 8.65, 1.04, light, 0.10)
        _circle(surface, bay, 0.5, 8.65, 0.85, "#4a5661", 0.12)
        for i in range(12):
            angle = i * pi / 6
            center = _line(bay, 0.5, 8.65, 0.16)
            edge = _line(
                bay,
                0.5 + 0.81 * cos(angle) / bay.length,
                8.65 + 0.81 * sin(angle),
                0.16,
            )
            model.beam(center, edge, 0.05, light, sides=6)
        bay.box(model, 0.5, -0.8, 12.52, [bay.length + 0.6, 0.25, 4.1], metal)
    for j in range(4):
        central.box(
            model,
            0.5,
            0.45 + j * 0.28,
            0.82 - j * 0.17,
            [central.length * 0.9, 0.2, 0.9],
            shadow,
        )
    # The cupola is set well back from the street gable.
    x, z = front.at(0.50, -15.0)
    model.cylinder([x, 12.5, z], 4.05, 4.05, 1.8, blue, sides=16)
    levels = [
        (13.4, 4.12),
        (14.23, 3.97),
        (15.03, 3.55),
        (15.72, 2.94),
        (16.25, 2.14),
        (16.59, 1.18),
        (16.74, 0.19),
    ]
    for (low, bottom), (high, top) in itertools.pairwise(levels):
        model.cylinder(
            [x, (low + high) / 2, z], top, bottom, high - low, blue, sides=24
        )
    for i in range(12):
        a = i * pi / 6
        xx, zz = x + 4.05 * cos(a), z + 4.05 * sin(a)
        model.cylinder([xx, 12.77, zz], 0.19, 0.19, 0.75, "#435560", sides=8)
        rib = [
            [x + (r + 0.025) * cos(a), y, z + (r + 0.025) * sin(a)] for y, r in levels
        ]
        for p, q in itertools.pairwise(rib):
            model.beam(p, q, 0.034, "#839199", sides=6)
    model.cylinder([x, 17.0, z], 0.09, 0.16, 0.6, "#767370", sides=10)
    # The fence fronts the Pylimo Street forecourt.
    fence = _Side(frame["anchors"]["fence_nw"], frame["anchors"]["fence_se"])
    fence.box(model, 0.5, 0, 0.28, [fence.length, 0.60, 0.28], "#c1bbb0")
    for level in (0.64, 1.47):
        fence.box(model, 0.5, 0.012, level, [fence.length, 0.046, 0.044], "#607883")
    for i in range(73):
        u = i / 72
        model.beam(
            _line(fence, u, 0.57, 0.025),
            _line(fence, u, 1.61, 0.025),
            0.016,
            "#607883",
            sides=6,
        )
    surface.finish(model)


def paneriai_chapel(model, frame):
    surface = _Surfaces()
    yellow, trim, tile = "#deb860", "#e8e4d4", "#b94f31"
    anchors = frame["anchors"]
    entrance = _Side(anchors["front_west"], anchors["front_east"])
    ring = frame["ring"]
    surface.prism(ring, -0.9, 4.5, yellow, tile)
    _pitched(surface, Polygon(ring), 4.5, 2.55, tile)
    for side in _sides(ring):
        side.box(model, 0.5, 0.07, 4.36, [side.length, 0.17, 0.24], trim)
        side.box(model, 0.5, 0.05, 0.31, [side.length, 0.4, 0.15], "#a4997d")
        if side.length > 3.1 and abs(side.nx) > 0.7:
            _arch(surface, side, 0.65, 0.89, 1.83, 2.76, "#55392a", 0.06)
    # The entrance bay carries two receding Baroque belfry stages.
    tower_rings = [
        (_rectangle(entrance, -0.18, 1.18, 0, -3.32), 0, 8.95, 6.95, 1.35),
        (_rectangle(entrance, -0.05, 1.05, -0.34, -2.97), 8.95, 11.83, 10.5, 0.94),
    ]
    for ring, low, high, spring, width in tower_rings:
        surface.prism(ring, low, high, yellow, tile)
        for side in _sides(ring):
            _arch(surface, side, 0.5, width + 0.24, spring - 1.6, spring, trim, 0.08)
            _arch(
                surface, side, 0.5, width, spring - 1.55, spring - 0.04, "#55352c", 0.11
            )
            for u in (0.1, 0.9):
                side.box(
                    model, u, 0.10, (low + high) / 2, [0.23, high - low, 0.22], trim
                )
            for level in (low + 0.19, high - 0.38, high - 0.18):
                side.box(
                    model, 0.5, 0.12, level, [side.length + 0.22, 0.15, 0.33], trim
                )
            cornice = [
                _line(side, i / 12, high + 0.33 * sin(i * pi / 12) ** 2, 0.14)
                for i in range(13)
            ]
            for a, b in itertools.pairwise(cornice):
                model.beam(a, b, 0.12, trim)
    _arch(surface, entrance, 0.5, 1.5, 0.16, 2.54, trim, 0.1)
    _arch(surface, entrance, 0.5, 1.14, 0.19, 2.47, "#4e4236", 0.12)
    x, z = entrance.at(0.5, -1.65)
    model.cylinder(
        [x, 12.12, z], 0.79, 1.58, 0.65, tile, sides=8, yaw=entrance.yaw + pi / 8
    )
    model.cylinder([x, 12.62, z], 0.17, 0.79, 0.43, tile, sides=8)
    model.cylinder([x, 13.07, z], 0.035, 0.25, 0.58, tile, sides=8)
    model.beam([x, 13.3, z], [x, 14.48, z], 0.035, "#473d35")
    model.beam(
        _line(entrance, 0.31, 14.08, -1.65),
        _line(entrance, 0.69, 14.08, -1.65),
        0.034,
        "#473d35",
    )
    surface.finish(model)


def airport_arrivals(model, frame):
    surface = _Surfaces()
    stone, trim, roof = "#c0b292", "#ddd2b6", "#726958"
    front = _Side(frame["anchors"]["south"], frame["anchors"]["north"])
    central = _Side(front.at(0.376, 8.45), front.at(0.624, 8.45))
    modern = Polygon(frame["ring"], frame["courtyards"]).difference(
        Polygon(_rectangle(front, -0.012, 1.012, 13, -17))
    )
    # The OSM multipolygon includes airside additions beyond the historic halls.
    shapes = (modern,) if modern.geom_type == "Polygon" else modern.geoms
    for polygon in shapes:
        if polygon.area < 3:
            continue
        for side in _sides(polygon.exterior.coords):
            surface.wall(side, 0, 1, -0.8, 11, "#8c938f")
            _glazing(
                surface,
                side,
                5.5,
                10.4,
                2,
                4.2,
                palette=("#51646a", "#62767b", "#72858a"),
            )
        # Preserve both open courtyards in the relation.
        for triangle in constrained_delaunay_triangles(polygon).geoms:
            surface.face(
                "#777c78", [(x, 11, z) for x, z in list(triangle.exterior.coords)[:3]]
            )
    for start, end in ((0, 0.371), (0.629, 1)):
        wing = _rectangle(front, start, end, 0.3, -17.05)
        surface.prism(wing, -0.9, 10.15, stone, roof)
        _pitched(surface, Polygon(wing), 10.15, 1.65, roof)
        wall = _Side(front.at(start, 0.3), front.at(end, 0.3))
        for level in (0.45, 4.9, 9.82, 10.18):
            wall.box(model, 0.5, 0.13, level, [wall.length, 0.29, 0.26], trim)
        for i in range(8):
            u = (i + 0.5) / 8
            for low in (1.7, 6.0):
                _window(surface, wall, u, 1.38, low, 2.14)
    main_ring = _rectangle(central, 0, 1, 0, -25.5)
    surface.prism(main_ring, -0.95, 15.2, stone, roof)
    _gable(surface, model, central, 15.2, 4.65, 25.5, stone, roof, trim)
    for u in (0.025, 0.975):
        central.box(model, u, 0.26, 7.65, [0.58, 15.3, 0.56], trim)
    for level in (0.4, 5.25, 13.87, 15.05):
        central.box(model, 0.5, 0.21, level, [central.length, 0.31, 0.4], trim)
    for i in range(7):
        u = (i + 0.65) / 7.3
        _arch(surface, central, u, 2.07, 5.4, 11.58, trim, 0.08)
        _arch(surface, central, u, 1.58, 5.57, 11.47, "#485559", 0.12)
        for level in (7.12, 9.24, 10.68):
            central.box(model, u, 0.15, level, [1.58, 0.08, 0.08], "#9c9480")
        central.box(model, u, 0.16, 8.52, [0.075, 5.9, 0.08], "#9c9480")
        _arch(surface, central, u, 2.26, 0.05, 2.87, "#504d43", 0.12)
    _circle(surface, central, 0.5, 16.75, 0.65, "#797464", 0.10)
    _circle(surface, central, 0.5, 16.75, 0.47, "#c7bfaa", 0.13)
    # The projecting slab and columns form a shaded public entrance.
    central.box(model, 0.5, 2.05, 4.25, [central.length * 0.93, 0.53, 4.3], trim)
    for i in range(8):
        u = 0.067 + i * 0.866 / 7
        x, z = central.at(u, 3.54)
        model.cylinder([x, 1.97, z], 0.25, 0.34, 4.1, trim, sides=12)
    x, z = central.at(0.5, -17.1)
    model.cylinder([x, 19.5, z], 2.08, 2.26, 1.55, trim, sides=12)
    model.cylinder([x, 20.72, z], 1.51, 2.13, 0.97, "#70776e", sides=16)
    model.cylinder([x, 21.37, z], 0.55, 1.52, 0.36, "#70776e", sides=16)
    surface.finish(model)


def pramogu_arena(model, frame):
    surface = _Surfaces()
    shell, roof = "#606467", "#8d9090"
    ring = frame["ring"]
    surface.prism(ring, -1.5, 11.6, shell, roof)
    for side in _sides(ring):
        if side.length < 5:
            continue
        side.box(model, 0.5, 0.035, 11.6, [side.length, 0.16, 0.17], "#969c9b")
        surface.wall(side, 0, 1, 0.42, 2.86, "#303537", 0.035)
        _glazing(
            surface,
            side,
            0.32,
            2.75,
            1,
            3.2,
            edge=0.04,
            offset=0.06,
            palette=("#27373d", "#34464b", "#3c4c51"),
        )
        divisions = round(side.length / 5)
        for i in range(1, divisions):
            u = i / divisions
            surface.wall(
                side,
                u - 0.018 / side.length,
                u + 0.018 / side.length,
                2.9,
                11.5,
                "#484c4e",
                0.04,
            )
        for level in (3, 5.4, 8.4):
            side.box(model, 0.5, 0.033, level, [side.length, 0.041, 0.045], "#4d5152")
    face = _Side(frame["anchors"]["east"], frame["anchors"]["west"])
    for u in (0.42, 0.87):
        face.box(model, u, 0.26, 2.79, [5.8, 0.31, 1.8], "#dad9d1")
        _glazing(
            surface,
            _Side(face.at(u - 0.046, 0.08), face.at(u + 0.046, 0.08)),
            0.18,
            2.65,
            1,
            1.2,
            offset=0.09,
            palette=("#36474c", "#61747a", "#6f8080"),
        )
    _arena_sign(model, face)
    surface.finish(model)


def _arena_sign(model, face):
    # This sign is part of the observed building frontage.
    glyphs = {
        "P": (((0, 0), (0, 1), (0.8, 1), (0.95, 0.82), (0.8, 0.57), (0, 0.57)),),
        "R": (
            ((0, 0), (0, 1), (0.8, 1), (0.95, 0.82), (0.8, 0.57), (0, 0.57)),
            ((0.44, 0.57), (0.96, 0)),
        ),
        "A": (((0, 0), (0.48, 1), (0.96, 0)), ((0.22, 0.45), (0.74, 0.45))),
        "M": (((0, 0), (0, 1), (0.48, 0.48), (0.96, 1), (0.96, 0)),),
        "O": (
            (
                (0.12, 0),
                (0.84, 0),
                (0.96, 0.14),
                (0.96, 0.86),
                (0.84, 1),
                (0.12, 1),
                (0, 0.86),
                (0, 0.14),
                (0.12, 0),
            ),
        ),
        "G": (
            (
                (0.96, 0.84),
                (0.84, 1),
                (0.12, 1),
                (0, 0.84),
                (0, 0.14),
                (0.12, 0),
                (0.84, 0),
                (0.96, 0.14),
                (0.96, 0.46),
                (0.52, 0.46),
            ),
        ),
        "Ų": (
            ((0, 1), (0, 0.16), (0.13, 0), (0.86, 0), (0.96, 0.16), (0.96, 1)),
            ((0.58, 0), (0.48, -0.19), (0.66, -0.24)),
        ),
        "E": (((0.96, 1), (0, 1), (0, 0), (0.96, 0)), ((0, 0.53), (0.78, 0.53))),
        "N": (((0, 0), (0, 1), (0.96, 0), (0.96, 1)),),
    }
    for i, character in enumerate("PRAMOGŲ ARENA"):
        for stroke in glyphs.get(character, ()):
            points = [
                _line(
                    face,
                    0.24 - (i * 1.13 + u * 0.86) / face.length,
                    9.16 + v * 1.2,
                    0.085,
                )
                for u, v in stroke
            ]
            for a, b in itertools.pairwise(points):
                model.beam(a, b, 0.077, "#508dc5", sides=6)


RECIPES = {
    "choral_synagogue": choral_synagogue,
    "paneriai_chapel": paneriai_chapel,
    "airport_arrivals": airport_arrivals,
    "pramogu_arena": pramogu_arena,
}
