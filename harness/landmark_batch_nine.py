"""Vilnius skyline, neighborhood halls, markets and a school athletics oval."""

import itertools
from math import ceil

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon

from .gabled_hall import _envelope, gabled_hall
from .landmark_museums import _window
from .landmark_next import _glazing, _sides, _Surfaces
from .landmark_palaces import _pitched


def artery(model, frame):
    surface = _Surfaces()
    p = frame["anchors"]
    base = [p[f"p{i}"] for i in range(25)]
    surface.prism(base, -1.1, 4.3, "#426577", "#657983")
    # Separate north tower and south podium meet across a lower glazed galleria.
    volumes = [
        ([0, 1, 2, 21, 23, 24], [84, 72, 69, 74, 81, 80], "#558696"),
        (
            [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20],
            [
                20,
                19,
                17,
                18,
                16,
                18,
                19,
                18,
                17,
                20,
                18,
                19,
                18,
                17,
                18,
                19,
                22,
                24,
                21,
            ],
            "#718a95",
        ),
    ]
    for indices, levels, color in volumes:
        ring = [base[i] for i in indices]
        polygon = Polygon(ring)
        cx, cz = polygon.centroid.coords[0]
        flare = 1.10 if max(levels) > 40 else 1.035
        top = [
            (cx + (x - cx) * flare, y, cz + (z - cz) * flare)
            for (x, z), y in zip(ring, levels)
        ]
        for i, (x, z) in enumerate(ring):
            j = (i + 1) % len(ring)
            u, v = ring[j]

            def facepoint(
                t, fraction, low_a=(x, z), low_b=(u, v), high_a=top[i], high_b=top[j]
            ):
                a = (
                    (1 - t) * low_a[0] + t * low_b[0],
                    4.3,
                    (1 - t) * low_a[1] + t * low_b[1],
                )
                b = [(1 - t) * high_a[k] + t * high_b[k] for k in range(3)]
                return [a[k] + (b[k] - a[k]) * fraction for k in range(3)]

            facet = (
                ("#4e758b", "#588499", "#83a4b2", "#718fa4")[i % 4]
                if max(levels) > 40
                else color
            )
            surface.face(
                facet,
                [facepoint(0, 0), facepoint(1, 0), facepoint(1, 1), facepoint(0, 1)],
            )
            bays = max(1, round(LineString([(x, z), (u, v)]).length / 2.5))
            for bay in range(1, bays):
                t = bay / bays
                model.beam(facepoint(t, 0), facepoint(t, 1), 0.072, "#a4bac0", 4)
            storeys = round((min(levels[i], levels[j]) - 4.3) / 4)
            for k in range(1, storeys):
                h = 4.3 + k * 4
                model.beam(
                    facepoint(0, (h - 4.3) / (levels[i] - 4.3)),
                    facepoint(1, (h - 4.3) / (levels[j] - 4.3)),
                    0.092,
                    "#425e68",
                    4,
                )
            model.beam(top[i], top[j], 0.17, "#c0c6c5", 4)
        # Triangulate the irregular roof without spanning the podium's setbacks.
        positions = dict(zip(map(tuple, ring), top))
        for triangle in constrained_delaunay_triangles(polygon).geoms:
            surface.face(
                "#65777d", [positions[xy] for xy in list(triangle.exterior.coords)[:3]]
            )
    surface.finish(model)


def choiseul(model, frame):
    s = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.22)
    ring = outline.exterior.coords
    s.prism(ring, -1.1, 7.3, "#e5d5ba", "#ab765a")
    mansard = outline.buffer(-1.35, join_style="mitre")
    for tri in constrained_delaunay_triangles(outline.difference(mansard)).geoms:
        s.face(
            "#ab654e",
            [
                (x, 9.5 if mansard.boundary.distance(Point(x, z)) < 0.01 else 7.3, z)
                for x, z in list(tri.exterior.coords)[:3]
            ],
        )
    _pitched(s, mansard, 9.5, 1.3, "#a6634e")
    front = Point(frame["anchors"]["portico"])
    sides = _sides(ring)
    facade = min(
        (side for side in sides if side.length > 6),
        key=lambda side: LineString([side.a, side.b]).distance(front),
    )
    for side in sides:
        if side.length < 3:
            continue
        s.wall(side, 0, 1, 6.98, 7.3, "#f1e4ce", 0.08)
        count = max(1, round(side.length / 3.5))
        for i in range(count):
            for floor in (1, 4.35):
                _window(s, side, (i + 0.5) / count, 1.08, floor, 1.55)
    for t in (0.11, 0.37, 0.63, 0.89):
        x, z = facade.at(t, 1.65)
        model.cylinder([x, 3.55, z], 0.25, 0.34, 6.5, "#eee2cb", 12)
        facade.box(model, t, 1.65, 6.82, [0.81, 0.3, 0.81], "#f1e7d4")
    facade.box(model, 0.5, 1, 7.1, [facade.length, 0.64, 2.1], "#eee3cb")
    for d in (0.1, 2.05):
        pts = [facade.at(t, d) for t in (0, 1, 0.5)]
        s.face("#e5d6bb", [(x, y, z) for (x, z), y in zip(pts, (7.42, 7.42, 9.63))])
    for t in (0, 1):
        a, b = facade.at(t, 2.05), facade.at(0.5, 2.05)
        model.beam([a[0], 7.45, a[1]], [b[0], 9.66, b[1]], 0.16, "#f2e7d2", 4)
        a1, b1 = facade.at(t, 0), facade.at(0.5, 0)
        s.face(
            "#a7654e",
            [
                (a[0], 7.52, a[1]),
                (b[0], 9.72, b[1]),
                (b1[0], 9.72, b1[1]),
                (a1[0], 7.52, a1[1]),
            ],
        )
    s.finish(model)


def ateities(model, frame):
    p = [frame["anchors"][f"p{i}"] for i in range(6)]
    corner = [p[1][k] + p[3][k] - p[2][k] for k in (0, 1)]
    # The long hall and short cross-wing use separate gables over the mapped L.
    for ring, eave, peak in (
        ([p[1], p[2], p[3], corner], 4.6, 7.7),
        ([p[0], p[5], p[4], corner], 4.45, 7.05),
    ):
        gabled_hall(model, {"ring": ring + [ring[0]]}, eave, peak, "#aa7760", "#646d70")
    s = _Surfaces()
    for side in _sides(frame["ring"]):
        count = max(1, int(side.length / 4.2))
        for i in range(count):
            at = (i + 0.5) / count
            _window(s, side, at, 1.18, 1.1, 1.7)
    s.finish(model)


def pupa(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    s.prism(ring, -1.2, 9.0, "#aba99d", "#c0c1b6")
    for side in _sides(ring):
        s.wall(side, 0, 1, 8.85, 9.25, "#dad9cc", 0.045)
        if side.length < 6:
            continue
        if side.nx < -0.65 or side.nz > 0.65:
            s.wall(side, 0, 1, 0.1, 6.95, "#3d5158", 0.035)
            _glazing(s, side, 0.25, 6.9, 2, 2.9, 0.038, 0.07)
            s.wall(side, 0, 1, 6.8, 8.85, "#e2dfd2", 0.12)
            if side.nx < -0.2 and side.nz > 0.2:
                side.box(
                    model, 0.5, 0.5, 2.52, [side.length * 0.76, 2.04, 1.3], "#b65147"
                )
                s.wall(side, 0.135, 0.865, 1.72, 2.95, "#56686a", 1.17)
        else:
            s.wall(side, 0, 1, 1.6, 2.0, "#96968e", 0.02)
    # The green open sign stands above the west-facing shopping entrance.
    front = max(
        (side for side in _sides(ring) if side.nx < -0.65), key=lambda side: side.length
    )
    for position in (0.40, 0.46, 0.53, 0.60):
        front.box(model, position, -0.4, 9.78, [0.13, 1.46, 0.13], "#77976a")
    glyphs = (
        ((0, 0), (0, 1), (0.85, 1), (0.95, 0.83), (0.85, 0.55), (0, 0.55)),
        ((0, 1), (0, 0.13), (0.15, 0), (0.82, 0), (0.95, 0.13), (0.95, 1)),
        ((0, 0), (0, 1), (0.85, 1), (0.95, 0.83), (0.85, 0.55), (0, 0.55)),
        ((0, 0), (0.47, 1), (0.96, 0)),
    )
    for index, glyph in enumerate(glyphs):

        def letter_point(u, v, index=index):
            x, z = front.at(0.5 - ((index - 2) * 1.95 + u * 1.6) / front.length, -0.36)
            return [x, 9.78 + v * 2.35, z]

        for a, b in itertools.pairwise(glyph):
            model.beam(letter_point(*a), letter_point(*b), 0.116, "#729b52", 5)
        if index == 3:
            model.beam(
                letter_point(0.21, 0.42), letter_point(0.76, 0.42), 0.116, "#729b52", 5
            )
    for x, z, w, d in (
        (-6, -9, 6.2, 3.7),
        (1, -9, 4.0, 3.1),
        (8, 1, 6.2, 4.1),
        (7, 13, 4, 3),
    ):
        model.box([x, 9.7, z], [w, 1.4, d], "#969b94")
        for dx in (-0.22, 0.22):
            model.cylinder([x + w * dx, 10.48, z], 0.86, 0.86, 0.18, "#66716b", 10)
    s.finish(model)


def school_oval(model, frame):
    s = _Surfaces()
    # Exclude the narrow access spur from the athletics surface.
    polygon = Polygon([frame["anchors"][f"p{i}"] for i in range(2, 24)])
    turf = polygon.buffer(-3.1, join_style="round")
    # Adjacent surfaces share their border and terrain samples on uneven ground.
    for patch, color in ((polygon.difference(turf), "#a58872"), (turf, "#86946b")):
        for tri in constrained_delaunay_triangles(patch).geoms:
            s.face(color, [(x, 0.18, z) for x, z in list(tri.exterior.coords)[:3]])
    s.finish(model)


def market(model, frame, parallel_roofs=False):
    s = _Surfaces()
    ring = frame["ring"]
    s.prism(ring, -0.25, 2.75, "#9d9687", "#87939a")
    for side in _sides(ring):
        if side.length < 3:
            continue
        bays = max(1, round(side.length / 3.6))
        for i in range(bays):
            s.wall(
                side, (i + 0.07) / bays, (i + 0.93) / bays, 0.6, 2.44, "#657074", 0.04
            )
        s.wall(side, 0, 1, 2.5, 2.82, "#c6cbbe", 0.06)
    outline = Polygon(ring)
    if parallel_roofs:
        point = _envelope(frame)
        for row in range(3):
            start, ridge, end = row / 3, (row + 0.5) / 3, (row + 1) / 3
            for a, b, low, high, color in (
                (start, ridge, 2.8, 3.54, "#6b7b91"),
                (ridge, end, 3.54, 2.8, "#ced0bd"),
            ):
                s.face(
                    color,
                    [
                        point(0, a, low),
                        point(1, a, low),
                        point(1, b, high),
                        point(0, b, high),
                    ],
                )
    else:
        _pitched(s, outline, 2.8, 0.74, "#859599")
    anchors = frame["anchors"]
    for row in range(len(anchors) // 2):
        a = anchors[f"start{row}"]
        b = anchors[f"end{row}"]
        length = LineString([a, b]).length
        nx, nz = -(b[1] - a[1]) / length, (b[0] - a[0]) / length
        for sign in (-1, 1):
            x, z = nx * sign * 1.65, nz * sign * 1.65
            s.face(
                "#b6c0b9",
                [
                    (a[0] + x, 2.5, a[1] + z),
                    (b[0] + x, 2.5, b[1] + z),
                    (b[0], 3.02, b[1]),
                    (a[0], 3.02, a[1]),
                ],
            )
            for i in range(ceil(length / 4) + 1):
                t = i / ceil(length / 4)
                cx, cz = (
                    a[0] + (b[0] - a[0]) * t + x * 0.85,
                    a[1] + (b[1] - a[1]) * t + z * 0.85,
                )
                model.box([cx, 1.22, cz], [0.13, 2.5, 0.13], "#787e70")
    s.finish(model)


def striped_market(model, frame):
    market(model, frame, parallel_roofs=True)


RECIPES = {
    "striped_market": striped_market,
    "artery": artery,
    "choiseul": choiseul,
    "ateities": ateities,
    "pupa": pupa,
    "school_oval": school_oval,
    "market_pavilion": market,
}
