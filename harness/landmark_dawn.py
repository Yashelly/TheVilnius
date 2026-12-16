"""Vilnius landmarks around the last surviving city gate and four district centres."""

from itertools import pairwise
from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import split

from .landmark_brick_gothic import vertex
from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment
from .landmark_next import _glazing, _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def gate_of_dawn(model, frame):
    anchors = frame["anchors"]
    north = _Side(anchors["chapel_w"], anchors["chapel_e"])
    south = _Side(anchors["tower_e"], anchors["tower_w"])
    blue, ivory, gold = "#a9c5cc", "#f0e9d8", "#d4a84e"
    stone, slate = "#d4cbb7", "#666762"
    surface = _Surfaces()

    # Both mapped portals share a continuous opening under the chapel and tower.
    def arch_profile(side):
        half = 2.45 / side.length
        return (
            [(0, -2), (0.5 - half, -2)]
            + [(0.5 - half * cos(i * pi / 20), 2.3 + 2.25 * sin(i * pi / 20)) for i in range(21)]
            + [(0.5 + half, -2), (1, -2)]
        )

    profiles = [arch_profile(side) for side in (north, south)]
    for side, profile, top, color in zip((north, south), profiles, (11.4, 14), (blue, stone)):
        for (u, y), (v, h) in pairwise(profile):
            surface.face(
                color, [vertex(side, u, y), vertex(side, v, h), vertex(side, v, top), vertex(side, u, top)]
            )
    for i, ((u, y), (v, h)) in enumerate(pairwise(profiles[0])):
        p, q = profiles[1][-1 - i], profiles[1][-2 - i]
        surface.face(
            "#9b917f", [vertex(north, u, y), vertex(north, v, h), vertex(south, *q), vertex(south, *p)]
        )
    for u in (0, 1):
        surface.face(
            stone,
            [
                vertex(north, u, -2),
                vertex(south, 1 - u, -2),
                vertex(south, 1 - u, 14),
                vertex(north, u, 11.4),
            ],
        )
    tower = frame["part_rings"]["tower"]
    surface.roof(tower, 13.8, slate)
    for side in _sides(tower):
        surface.wall(side, 0, 1, 11.4, 14, stone)
        surface.wall(side, 0, 1, 13.65, 14, ivory, 0.07)
    for u in (0, 1):
        surface.face(
            slate,
            [
                vertex(north, u, 11.4),
                vertex(north, u, 11.4, -5.7),
                vertex(north, 0.5, 13.15, -5.7),
                vertex(north, 0.5, 13.15),
            ],
        )
    # East stair gallery fits the extension outside the two portal jambs.
    gallery = [anchors[k] for k in ("gallery_nw", "gallery_ne", "gallery_se", "gallery_sw")]
    surface.prism(gallery, -1.7, 9.3, ivory, slate)
    _pitched(surface, Polygon(gallery), 9.3, 1.8, slate)
    for u, w in ((0.17, 1.24), (0.50, 2.52), (0.83, 1.24)):
        spring = 9.28 if u == 0.5 else 8.46
        _arch(surface, north, u, w + 0.24, 5.75, spring, ivory, 0.08)
        _arch(surface, north, u, w, 5.94, spring, "#4c5150", 0.12)
        for div in (-0.27, 0.27):
            north.box(model, u + div * w / north.length, 0.16, 7.77, [0.055, 3.55, 0.055], ivory)
        north.box(model, u, 0.16, 8.35, [w, 0.07, 0.07], ivory)
    # The gold frame, dark ground and inclined head read through the wider central window.
    _arch(surface, north, 0.50, 1.12, 6.43, 7.72, gold, 0.19)
    _arch(surface, north, 0.50, 0.89, 6.56, 7.66, "#74502e", 0.21)
    _arch(surface, north, 0.49, 0.43, 7.21, 7.58, "#dfb967", 0.24)
    _arch(surface, north, 0.492, 0.22, 7.28, 7.52, "#785031", 0.26)
    surface.face(
        "#c9a754",
        [
            vertex(north, u, y, 0.25)
            for u, y in ((0.467, 6.65), (0.478, 7.17), (0.499, 7.33), (0.522, 7.0), (0.539, 6.65))
        ],
    )
    for u in (0.31, 0.69):
        # Paired iron lamps flank the chapel balcony above the passage.
        x, z = north.at(u, 0.56)
        north.box(model, u, 0.37, 5.72, [0.08, 0.08, 0.56], "#42423d")
        _cap(surface, x, z, [(0.06, 5.6), (0.18, 5.85), (0.12, 6.12)], "#626058", 4)
        north.box(model, u, 0.55, 6.17, [0.27, 0.1, 0.27], "#403e38")
    north.box(model, 0.5, 0.28, 5.73, [north.length * 0.90, 0.17, 0.71], ivory)
    for i in range(25):
        north.box(model, 0.085 + i * 0.83 / 24, 0.56, 6.04, [0.045, 0.50, 0.045], "#55584d")
    north.box(model, 0.5, 0.56, 6.29, [north.length * 0.86, 0.06, 0.06], "#4e5048")
    for u in (0.045, 0.315, 0.685, 0.955):
        north.box(model, u, 0.14, 8.36, [0.34, 4.84, 0.32], ivory)
        north.box(model, u, 0.18, 10.75, [0.53, 0.28, 0.40], ivory)
    for h in (5.62, 10.98, 11.42):
        north.box(model, 0.5, 0.12, h, [north.length + 0.35, 0.22, 0.46], ivory)
    _pediment(surface, north, 0.5, north.length + 0.45, 11.46, 1.96, ivory, 0.12)
    _pediment(surface, north, 0.5, north.length - 0.77, 11.64, 1.47, blue, 0.15)
    for i in range(16):
        t = i * pi / 8
        model.beam(
            vertex(north, 0.5 + 0.28 * cos(t) / north.length, 12.13 + 0.22 * sin(t), 0.21),
            vertex(north, 0.5 + 0.69 * cos(t) / north.length, 12.13 + 0.49 * sin(t), 0.21),
            0.045,
            gold,
        )
    _pediment(surface, north, 0.5, 0.62, 11.99, 0.42, gold, 0.26)
    # Three-by-five gilt letterforms keep the chapel's Latin dedication visible at close range.
    glyphs = {
        "A": (2, 5, 7, 5, 5),
        "C": (3, 4, 4, 4, 3),
        "D": (6, 5, 5, 5, 6),
        "E": (7, 4, 6, 4, 7),
        "I": (7, 2, 2, 2, 7),
        "M": (5, 7, 7, 5, 5),
        "O": (2, 5, 5, 5, 2),
        "R": (6, 5, 6, 5, 5),
        "S": (3, 4, 2, 1, 6),
        "T": (7, 2, 2, 2, 2),
        " ": (0, 0, 0, 0, 0),
    }
    dedication = "MATER MISERICORDIAE"
    for index, letter in enumerate(dedication):
        for row, bits in enumerate(glyphs[letter]):
            for col in range(3):
                if bits & (4 >> col):
                    # From the old city the east jamb is to the viewer's left.
                    u = 0.5 + ((len(dedication) * 4 - 1) / 2 - 4 * index - col) * 0.052 / north.length
                    y = 11.29 - row * 0.043
                    surface.wall(
                        north,
                        u - 0.021 / north.length,
                        u + 0.021 / north.length,
                        y - 0.022,
                        y + 0.022,
                        gold,
                        0.17,
                    )
    x, z = north.at(0.5, -1.6)
    _cap(surface, x, z, [(0.36, 13), (0.36, 13.65), (0.45, 13.72), (0.10, 14.23)], slate, 8)
    _cross(model, x, z, 14.2, 0.73, north)
    # The outer defence has a corniced attic with arms between the griffins.
    for h in (10.72, 13.50, 13.93):
        south.box(model, 0.5, 0.13, h, [south.length + 0.32, 0.23, 0.49], ivory)
    for u in (0.11, 0.89):
        south.box(model, u, 0.075, 12.05, [0.32, 2.10, 0.24], ivory)
        _pediment(surface, south, u, 1.63, 12.9, 0.38, "#777269", 0.13)
        _arch(surface, south, u, 0.98, 11.02, 12.43, "#a69e8c", 0.12)
    # Round gunports and an icon niche puncture the curtain below the attic.
    for y, openings in ((9.46, (0.17, 0.50, 0.83)), (7.5, (0.14, 0.86)), (5.62, (0.18, 0.82))):
        for u in openings:
            for radius, color, depth in ((0.33, "#9c978a", 0.09), (0.22, "#45433d", 0.12)):
                surface.face(
                    color,
                    [
                        vertex(
                            south,
                            u + radius * cos(i * pi / 10) / south.length,
                            y + radius * sin(i * pi / 10),
                            depth,
                        )
                        for i in range(20)
                    ],
                )
    _arch(surface, south, 0.50, 1.78, 5.82, 7.53, ivory, 0.14)
    _arch(surface, south, 0.50, 1.48, 5.97, 7.46, "#8c8875", 0.18)
    south.box(model, 0.50, 0.20, 5.81, [2.10, 0.21, 0.33], ivory)
    surface.face(
        "#964f40",
        [
            vertex(south, u, y, 0.19)
            for u, y in ((0.435, 12.52), (0.565, 12.52), (0.555, 11.80), (0.50, 11.54), (0.445, 11.80))
        ],
    )
    for sign in (-1, 1):
        for a, b in [
            ((0.060, 11.96), (0.123, 12.24)),
            ((0.123, 12.24), (0.195, 12.71)),
            ((0.19, 12.71), (0.175, 12.27)),
            ((0.175, 12.27), (0.123, 12.24)),
            ((0.12, 12.17), (0.193, 11.81)),
            ((0.19, 11.82), (0.210, 11.53)),
            ((0.11, 12.10), (0.079, 11.62)),
            ((0.119, 12.24), (0.097, 12.48)),
            ((0.10, 12.45), (0.072, 12.44)),
        ]:
            model.beam(
                vertex(south, 0.5 + sign * a[0], a[1], 0.21),
                vertex(south, 0.5 + sign * b[0], b[1], 0.21),
                0.09,
                "#837e70",
            )
    for a, b in [
        ((0.462, 12.02), (0.516, 12.06)),
        ((0.516, 12.06), (0.527, 12.23)),
        ((0.467, 12.0), (0.451, 11.85)),
        ((0.511, 12.02), (0.54, 11.91)),
        ((0.486, 12.05), (0.488, 12.23)),
        ((0.488, 12.20), (0.509, 12.34)),
    ]:
        model.beam(vertex(south, *a, 0.23), vertex(south, *b, 0.23), 0.065, ivory)
    # Follow the wall east along Bazilijonų Street. Mitred joins keep the bends continuous.
    wall_path = LineString([anchors[f"wall_{index}"] for index in range(7)])
    parapet = wall_path.buffer(0.94, cap_style="flat", join_style="mitre")
    surface.prism(parapet.exterior.coords, -1.6, 5.85, "#ac9d86", "#956247")
    for start, end in pairwise(wall_path.coords):
        edge = _Side(start, end)
        for flank in (-1, 1):
            surface.face(
                "#9e6045",
                [
                    vertex(edge, 0, 5.78, flank * 1.04),
                    vertex(edge, 1, 5.78, flank * 1.04),
                    vertex(edge, 1, 6.18),
                    vertex(edge, 0, 6.18),
                ],
            )
    surface.finish(model)


def divine_providence(model, frame):
    s = _Surfaces()
    anchors = frame["anchors"]
    front = _Side(anchors["front_w"], anchors["front_e"])
    cream, tile, glass = "#e9ce8d", "#a74535", "#544d49"
    s.prism(frame["ring"], -1.6, 5.3, cream, tile)
    length = 21
    for u in (0, 1):
        s.face(
            tile,
            [
                vertex(front, u, 8),
                vertex(front, u, 8, -length),
                vertex(front, 0.5, 13.15, -length),
                vertex(front, 0.5, 13.15),
            ],
        )
    # The irregular polygon includes the entry porch, buttresses and polygonal apse.
    for side in _sides(frame["ring"]):
        if side.length < 4.1:
            continue
        s.wall(side, 0, 1, 0, 7.95, cream)
        if side.length < 5.3:
            continue
        count = max(1, round(side.length / 2.85))
        for i in range(count):
            u = (i + 0.5) / count
            for half, low, spring, tip, color, distance in (
                (0.83, 2.0, 5.5, 6.85, "#eee8d8", 0.08),
                (0.65, 2.16, 5.43, 6.54, glass, 0.12),
            ):
                delta = half / side.length
                s.face(
                    color,
                    [
                        vertex(side, f, y, distance)
                        for f, y in (
                            (u - delta, low),
                            (u + delta, low),
                            (u + delta, spring),
                            (u, tip),
                            (u - delta, spring),
                        )
                    ],
                )
            side.box(model, u, 0.16, 4.0, [0.07, 3.55, 0.09], "#aba99c")
    for d in (0, -length):
        s.wall(front, 0, 1, 4, 8, cream, d)
        _pediment(s, front, 0.5, front.length, 7.96, 5.24, "#f0e9d8", d + 0.04)
        _pediment(s, front, 0.5, front.length * 0.81, 7.94, 4.13, cream, d + 0.08)
    porch = _Side(anchors["porch_w"], anchors["porch_e"])
    s.wall(porch, 0, 1, -1.2, 5.6, cream, 0.08)
    _pediment(s, porch, 0.5, porch.length, 5.55, 2.1, "#eae5d8", 0.08)
    for u in (0, 1):
        s.face(
            tile,
            [
                vertex(porch, u, 5.6),
                vertex(porch, u, 5.6, -3.6),
                vertex(porch, 0.5, 7.68, -3.6),
                vertex(porch, 0.5, 7.68),
            ],
        )
    _arch(s, porch, 0.5, 2.5, -0.4, 2.85, "#eee9df", 0.15)
    _arch(s, porch, 0.5, 1.98, -0.4, 2.74, "#634c40", 0.20)
    _arch(s, porch, 0.5, 0.75, 5.11, 5.53, "#555754", 0.16)
    for u in (0.04, 0.96):
        x, z = front.at(u, -0.19)
        _cap(s, x, z, [(0.34, 7.85), (0.36, 8.85), (0.44, 8.93), (0.06, 10.05)], "#e5debd", 4)
    x, z = front.at(0.50, -9.6)
    _cap(s, x, z, [(0.47, 12.58), (0.53, 13.48), (0.53, 14.42), (0.62, 14.5), (0.04, 16.0)], tile, 6)
    _cross(model, x, z, 15.95, 0.72, front)
    s.finish(model)


def pikas(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    top = 14.4
    s.prism(ring, -1.5, top, "#874735", "#868587")
    roof = Polygon(ring).buffer(-5.4, join_style="mitre")
    s.prism(roof.exterior.coords, top, 20.5, "#555859", "#797a78")
    for wall in _sides(ring):
        if wall.length < 4:
            continue
        s.wall(wall, 0, 1, 0, 4.25, "#414a49", 0.05)
        _glazing(s, wall, 0.18, 4.17, 1, 2.35, 0.04, 0.08)
        s.wall(wall, 0, 1, 4.26, top - 0.12, "#593c35", 0.04)
        count = max(1, round(wall.length / 0.70))
        for i in range(count):
            u = (i + 0.5) / count
            half = 0.11 / wall.length
            s.wall(wall, u - half, u + half, 4.24, top, "#ae5540", 0.36)
            s.face(
                "#733e34",
                [
                    vertex(wall, u - half, 4.24, 0.05),
                    vertex(wall, u - half, 4.24, 0.36),
                    vertex(wall, u - half, top, 0.36),
                    vertex(wall, u - half, top, 0.05),
                ],
            )

        s.wall(wall, 0, 1, top - 0.18, top, "#753c32", 0.07)
    s.finish(model)


def antakalnis_school(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    stone, trim, tile = "#cac7b6", "#ede6cc", "#87685a"
    s.prism(ring, -1.4, 9.1, stone, tile)
    anchors = frame["anchors"]
    # The two tall wings project past the lower transverse classroom block.
    north = _Side(anchors["north_w"], anchors["north_e"])
    depth = 14
    central = [north.at(0), north.at(1), north.at(1, -depth), north.at(0, -depth)]
    _pitched(s, Polygon(central), 9.1, 3.9, tile)
    for end in ("west", "east"):
        wing = [anchors[end + suffix] for suffix in ("_nw", "_ne", "_se", "_sw")]
        s.prism(wing, 9.0, 12.35, stone, tile)
        _pitched(s, Polygon(wing), 12.35, 3.45, tile)
        for side in _sides(wing):
            _glazing(s, side, 9.2, 12.03, 1, 3.2, 0.22, 0.07)
            s.wall(side, 0, 1, 12.03, 12.35, trim, 0.08)
    for side in _sides(ring):
        if side.length > 5:
            _glazing(s, side, 0.7, 8.58, 2, 3.1, 0.20, 0.08, ("#606666", "#788583", "#8d9792", "#a4ada4"))
            s.wall(side, 0, 1, 8.65, 9.0, trim, 0.09)
    _arch(s, north, 0.5, 3.75, 2.9, 6.45, trim, 0.28)
    _arch(s, north, 0.5, 3.33, 3.05, 6.4, "#526571", 0.35)
    north.box(model, 0.5, 0.40, 5.94, [3.32, 0.16, 0.12], trim)
    north.box(model, 0.5, 0.40, 5.4, [0.15, 4.05, 0.12], trim)
    north.box(model, 0.5, 0.33, 1.35, [1.45, 2.7, 0.18], "#5a5147")
    x, z = frame["anchors"]["cupola"]
    _cap(
        s,
        x,
        z,
        [(1.03, 12.35), (0.80, 13.12), (0.74, 14.2), (0.92, 14.34), (0.31, 15.55), (0.20, 16.6)],
        "#64675f",
        8,
    )
    model.beam([x, 16.6, z], [x, 17.1, z], 0.05, "#514f45")
    s.finish(model)


def lazdynai_pool(model, frame):
    s = _Surfaces()
    s.prism(frame["ring"], -1.6, 3, "#a4a7a4", "#8d9277")
    terrace = frame["part_rings"]["terrace"]
    s.prism(terrace, 0.15, 4.9, "#627478", "#9b9d76")
    for side in _sides(terrace):
        if side.length > 5:
            _glazing(s, side, 0.15, 4.75, 1, 2.15, 0.035, 0.075)
    hall = Polygon(frame["part_rings"]["hall"])
    # The faceted roof slopes away from the pool hall's high central fold.
    crease = LineString([frame["anchors"]["ridge_w"], frame["anchors"]["ridge_e"]])

    def level(p):
        return max(10.3, 17 - Point(p).distance(crease) * 0.17)

    for index, piece in enumerate(split(hall, crease).geoms):
        color = "#d5d9d7" if index == 0 else "#e0e4df"
        for tri in constrained_delaunay_triangles(piece).geoms:
            s.face(color, [(x, level((x, z)), z) for x, z in list(tri.exterior.coords)[:3]])
    for side in _sides(hall.exterior.coords):
        a, b = side.a, side.b
        s.face(
            "#d9dcd7",
            [vertex(side, 0, 3), vertex(side, 1, 3), vertex(side, 1, level(b)), vertex(side, 0, level(a))],
        )
        if side.length > 6:
            _glazing(s, side, 4.9, 7.25, 1, 2.7, 0.045, 0.08)
            for h in (8.05, 8.79, 9.5, 10.20):
                s.wall(side, 0.025, 0.975, h, h + 0.23, "#707d7d", 0.07)
    s.finish(model)
