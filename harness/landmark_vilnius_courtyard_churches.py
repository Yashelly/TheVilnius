"""Vilnius courtyard churches and the Alexander Nevsky district skyline."""

from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon

from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment
from .landmark_next import _Side, _sides, _Surfaces


def _hall(s, front, depth, width, eave, peak, wall, roof):
    half = width / (2 * front.length)
    left, right = 0.5 - half, 0.5 + half
    ring = [
        front.at(left),
        front.at(right),
        front.at(right, -depth),
        front.at(left, -depth),
    ]
    s.prism(ring, -0.9, eave, wall, roof)
    ridge = [front.at(0.5), front.at(0.5, -depth)]
    for a, b in ((ring[0], ring[3]), (ring[1], ring[2])):
        s.face(
            roof,
            [
                (a[0], eave, a[1]),
                (b[0], eave, b[1]),
                (ridge[1][0], peak, ridge[1][1]),
                (ridge[0][0], peak, ridge[0][1]),
            ],
        )
    _pediment(s, front, 0.5, width, eave, peak - eave, wall, 0.02)
    rear = _Side(ring[2], ring[3])
    _pediment(s, rear, 0.5, width, eave, peak - eave, wall, 0.02)
    return ring


def _base(s, frame, church_outline):
    # The central cadastral records include low convent ranges joined to the church.
    boundary = Polygon(frame["ring"], frame.get("interior_rings", []))
    boundary = boundary.difference(Polygon(church_outline))
    roof_top = boundary.buffer(-2, join_style="mitre")
    for patch, raised in ((boundary.difference(roof_top), False), (roof_top, True)):
        for triangle in constrained_delaunay_triangles(patch).geoms:
            points = []
            for x, z in list(triangle.exterior.coords)[:3]:
                ridge = raised or roof_top.boundary.distance(Point(x, z)) < 0.001
                points.append((x, 8.4 if ridge else 6.0, z))
            s.face("#ac735a", points)
    walls = _sides(frame["ring"])
    for hole in frame.get("interior_rings", []):
        walls.extend(_Side(side.b, side.a) for side in _sides(hole))
    for wall in walls:
        s.wall(wall, 0, 1, -1.6, 6.0, "#d5c4ad")
        if wall.length > 6:
            count = max(1, round(wall.length / 3.8))
            for i in range(count):
                s.wall(
                    wall,
                    (i + 0.30) / count,
                    (i + 0.68) / count,
                    1.8,
                    3.6,
                    "#696967",
                    0.045,
                )


def _depth(front, end):
    return -(front.nx * (end[0] - front.a[0]) + front.nz * (end[1] - front.a[1]))


def st_george(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    depth = _depth(front, a["end"])
    wall, trim, tile = "#d5c8ac", "#efe4c9", "#a35e49"
    footprint = [a[f"p{i}"] for i in range(27)]
    _base(s, frame, footprint)
    s.prism(footprint, -1.0, 12.6, wall, trim)
    _hall(s, front, depth * 0.75, front.length * 1.35, 13.4, 19.8, wall, tile)
    apse = _Side(front.at(0.09, -depth * 0.70), front.at(0.91, -depth * 0.70))
    _hall(s, apse, depth * 0.30, apse.length, 12.8, 17.8, wall, tile)
    for side in _sides(footprint):
        if side.length > 8:
            count = max(1, round(side.length / 5.2))
            for i in range(count):
                _arch(s, side, (i + 0.5) / count, 1.75, 7.3, 10.1, "#586466", 0.10)
    # Three diminishing bays and curved shoulders form the towerless western screen.
    for width, bottom, top, setback in [
        (1.13, 0, 13.8, 0.34),
        (0.88, 13.8, 17.1, 0.28),
        (0.56, 17.1, 20.2, 0.22),
    ]:
        front.box(
            model,
            0.5,
            setback,
            (bottom + top) / 2,
            [front.length * width, top - bottom, 0.8],
            wall,
        )
        front.box(
            model,
            0.5,
            setback + 0.10,
            top,
            [front.length * width + 0.5, 0.4, 1.05],
            trim,
        )
        for u in (-0.41, 0.41):
            front.box(
                model,
                0.5 + u * width,
                0.92,
                (bottom + top) / 2,
                [0.64, top - bottom, 0.62],
                trim,
            )
    # Projecting columns support a broken pediment and a shallower entrance porch.
    for u in (-0.02, 0.10, 0.26, 0.74, 0.90, 1.02):
        x, z = front.at(u, 1.03)
        model.cylinder([x, 6.78, z], 0.27, 0.33, 13.45, "#cfbc9d", 12)
        front.box(model, u, 1.04, 13.43, [0.85, 0.58, 0.86], trim)
    _pediment(s, front, 0.5, front.length * 0.92, 13.88, 2.4, trim, 1.4)
    _pediment(s, front, 0.5, front.length * 0.74, 14.04, 1.65, wall, 1.47)
    for u in (0.19, 0.81):
        front.box(model, u, 0.60, 17.35, [0.90, 1.8, 0.72], trim)
    front.box(model, 0.5, 1.20, 2.60, [front.length * 0.76, 5.2, 2.65], wall)
    front.box(model, 0.5, 1.26, 5.32, [front.length * 0.88, 0.42, 3.04], trim)
    for u in (0.19, 0.28, 0.72, 0.81):
        x, z = front.at(u, 2.67)
        model.cylinder([x, 2.54, z], 0.18, 0.24, 5.08, trim, 12)
    _arch(s, front, 0.5, 1.95, 0, 3.10, "#4f473c", 2.57)
    _arch(s, front, 0.5, 2.1, 8.2, 10.6, "#657175", 1.01)
    _arch(s, front, 0.5, 1.35, 17.3, 18.3, "#657175", 1.00)
    _pediment(s, front, 0.5, front.length * 0.56, 20.2, 1.35, wall, 0.9)
    x, z = front.at(0.5, 0.46)
    _cross(model, x, z, 21.5, 1.4, front)
    s.finish(model)


def holy_cross(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    depth = _depth(front, a["end"])
    _base(s, frame, [a[f"p{i}"] for i in range(8)])
    tile, wall, trim = "#a85240", "#d9a782", "#efdfc5"
    _hall(s, front, depth, front.length, 9.2, 13.1, wall, tile)
    # The two slim belfries grow out of the flat front above a separate lean-to porch.
    front.box(model, 0.5, 0.05, 6.6, [front.length, 13.2, 1.05], wall)
    for u in (0.17, 0.83):
        width = front.length * 0.28
        front.box(model, u, 0, 14.7, [width, 5.3, width], trim)
        face = _Side(
            front.at(u - width / 2 / front.length, width / 2),
            front.at(u + width / 2 / front.length, width / 2),
        )
        _arch(s, face, 0.5, width * 0.47, 12.6, 15.0, "#4e4b46", 0.05)
        for x in (0.12, 0.88):
            face.box(model, x, 0.04, 14.7, [0.24, 4.7, 0.32], wall)
        x, z = front.at(u)
        _cap(
            s,
            x,
            z,
            [
                (width * 0.70, 17.3),
                (width * 0.67, 17.7),
                (width * 0.40, 18.1),
                (width * 0.42, 18.7),
                (width * 0.23, 19.5),
                (0.12, 20.1),
            ],
            "#956450",
            8,
        )
        _cross(model, x, z, 20.1, 1.45, front)
    _pediment(s, front, 0.5, front.length * 0.42, 13.1, 1.25, trim, 0.62)
    _arch(s, front, 0.5, 1.6, 8.0, 10.6, "#7f7061", 0.61)
    front.box(model, 0.5, 1.8, 2.8, [front.length * 1.02, 5.6, 3.6], "#e6d3ac")
    for off, y in [(3.7, 5.45), (0.02, 6.95)]:
        a0, a1 = front.at(-0.035, off), front.at(1.035, off)
        if off > 3:
            porch = [(a0[0], y, a0[1]), (a1[0], y, a1[1])]
        else:
            s.face(tile, [*porch, (a1[0], y, a1[1]), (a0[0], y, a0[1])])
    for u in (0.17, 0.5, 0.83):
        front.box(
            model,
            u,
            3.64,
            1.65 if u == 0.5 else 3.5,
            [1.35, 3.3 if u == 0.5 else 1.0, 0.10],
            "#554c40",
        )
    s.finish(model)


def vardan_chapel(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    depth = _depth(front, a["end"])
    ring = [a[f"p{i}"] for i in range(13)]
    s.prism(ring, -1.2, 3.45, "#e8e4d7", "#6d706a")
    _hall(s, front, depth * 0.69, front.length, 3.75, 5.35, "#e9e5d8", "#696f69")
    for u in (0.04, 0.96):
        front.box(model, u, 0.14, 1.85, [0.34, 3.7, 0.35], "#e0dbcc")
    front.box(model, 0.5, 0.08, 1.22, [1.40, 2.45, 0.16], "#51483c")
    front.box(model, 0.5, 0.10, 2.57, [2.1, 0.30, 0.32], "#b8b2a1")
    x, z = front.at(0.5, 0.15)
    _cross(model, x, z, 3.42, 1.14, front)
    s.finish(model)


def nevsky_church(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    wall, trim, roof = "#ceb078", "#e6cc98", "#666b67"
    s.prism(frame["ring"], -1.6, 5.4, wall, roof)
    transept = _Side(a["south_left"], a["south_right"])
    _hall(
        s,
        transept,
        _depth(transept, a["north"]),
        transept.length,
        7.1,
        10.5,
        wall,
        roof,
    )
    _hall(s, front, _depth(front, a["drum"]), front.length, 7.4, 10.1, wall, roof)
    for side in _sides(frame["ring"]):
        if side.length >= 4:
            n = max(1, round(side.length / 3.5))
            for j in range(n):
                _arch(s, side, (j + 0.5) / n, 1.33, 1.7, 3.55, "#595b57", 0.08)
    x, z = a["drum"]
    model.cylinder([x, 12.3, z], 4.6, 4.6, 7.2, wall, 24)
    for i in range(12):
        angle = i * pi / 6
        xx, zz = x + 4.57 * cos(angle), z + 4.57 * sin(angle)
        model.box([xx, 12.7, zz], [1.35, 3.6, 0.24], "#595955", pi / 2 - angle)
    _cap(
        s,
        x,
        z,
        [
            (4.75, 15.9),
            (5.05, 16.8),
            (5.16, 18.3),
            (4.65, 20.2),
            (3.25, 22.0),
            (1.3, 23.1),
            (0.38, 23.8),
        ],
        "#66726b",
        24,
    )
    _cross(model, x, z, 23.8, 2.4, front)
    x, z = a["bell"]
    model.box([x, 8.5, z], [5.3, 5.6, 5.3], wall, front.yaw)
    model.box([x, 12.3, z], [5.5, 0.4, 5.5], trim, front.yaw)
    _cap(
        s,
        x,
        z,
        [
            (2.9, 11.3),
            (2.6, 12.4),
            (1.7, 13.1),
            (1.55, 14.1),
            (0.4, 18.2),
            (0.72, 18.8),
            (0.42, 19.6),
            (0.1, 20.2),
        ],
        roof,
        8,
    )
    _cross(model, x, z, 20.2, 1.5, front)
    for side in _sides(
        [front.at(0.1, -2), front.at(0.9, -2), front.at(0.9, 2), front.at(0.1, 2)]
    ):
        _arch(s, side, 0.5, 1.13, 7.7, 9.3, "#535655", 0.08)
    s.finish(model)
