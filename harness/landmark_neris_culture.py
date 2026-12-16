"""Public buildings along the Neris and their district counterparts."""

import itertools

from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from .gabled_hall import gabled_hall
from .landmark_next import _glazing, _Side, _sides, _Surfaces


def _plane(a, b, d):
    """Project unit-plan positions onto three surveyed or mapped corners."""

    def point(u, v, height):
        return [
            a[0] + (b[0] - a[0]) * u + (d[0] - a[0]) * v,
            height,
            a[1] + (b[1] - a[1]) * u + (d[1] - a[1]) * v,
        ]

    return point


def _quad(p, u0, v0, u1, v1):
    return [
        (x, z) for x, _, z in (p(u0, v0, 0), p(u1, v0, 0), p(u1, v1, 0), p(u0, v1, 0))
    ]


def sports_palace(model, frame):
    """The cable roof rises toward the river and rolls forward over the curtain wall."""
    a = frame["anchors"]
    p = _plane(a["front_west"], a["front_east"], a["rear_west"])
    s = _Surfaces()
    concrete, sidewall, glass = "#b4b1a6", "#9d9c93", "#56696e"
    s.prism(frame["ring"], -1.5, 0.24, "#98968c", "#a8a69e")
    s.prism(_quad(p, 0.005, 0.042, 0.995, 1), 0.18, 6, "#757872", "#a19f96")
    # Constant-width curved fascia seen from the river. Its lower edge sweeps back.
    profile = [
        (-0.048, 28.7),
        (-0.052, 27.2),
        (-0.047, 25),
        (-0.034, 22.5),
        (-0.011, 20.2),
        (0.026, 18.3),
        (0.060, 17.1),
    ]
    for (v, h), (w, k) in itertools.pairwise(profile):
        s.face(concrete, [p(0, v, h), p(1, v, h), p(1, w, k), p(0, w, k)])
    roof = [
        (-0.048, 28.7),
        (0, 26.8),
        (0.09, 23.1),
        (0.2, 19.5),
        (0.32, 16.9),
        (0.45, 15.2),
        (0.59, 14.4),
        (0.73, 14.25),
        (0.86, 14.65),
        (1, 15.9),
    ]
    for (v, h), (w, k) in itertools.pairwise(roof):
        s.face("#92928b", [p(0, v, h), p(0, w, k), p(1, w, k), p(1, v, h)])

    def roof_level(v):
        return next(
            h + (k - h) * (v - v0) / (v1 - v0)
            for (v0, h), (v1, k) in itertools.pairwise(roof)
            if v0 <= v <= v1
        )

    # Concave lower outline tucks behind the rolled lip and opens above the foyer.
    cheek = Polygon(
        [
            *roof,
            (1, 7.1),
            (0.29, 7.1),
            (0.19, 9.3),
            (0.060, 17.1),
            *reversed(profile[:-1]),
        ]
    )
    for u, inner in ((0, 0.014), (1, 0.986)):
        for triangle in constrained_delaunay_triangles(cheek).geoms:
            s.face(
                sidewall, [p(u, v, h) for v, h in list(triangle.exterior.coords)[:3]]
            )
        for i in range(19):
            v = 0.24 + 0.69 * i / 18
            h = roof_level(v)
            visible = u - 0.0019 if u == 0 else u + 0.0019
            s.face(
                "#515653",
                [
                    p(visible, v, 7.55),
                    p(visible, v + 0.019, 7.55),
                    p(visible, v + 0.019, h - 0.62),
                    p(visible, v, h - 0.5),
                ],
            )
        for i in range(5):
            v = 0.04 + i * 0.028
            pos = p(u - 0.0017 if u == 0 else u + 0.0017, v, roof_level(v) - 2.5)
            model.sphere(pos, [0.42, 1.05, 1.05], "#444a46")
        support = [(0.20, 10.15), (0.298, 7.2), (0.023, 1.0), (-0.012, 1.0)]
        for pos in (u, inner):
            s.face(concrete, [p(pos, v, h) for v, h in support])
        for (v, h), (w, k) in itertools.pairwise([*support, support[0]]):
            s.face(concrete, [p(u, v, h), p(inner, v, h), p(inner, w, k), p(u, w, k)])
    frontwall = _quad(p, 0, 0.059, 1, 0.060)
    s.prism(frontwall, 1.3, 17.05, glass, glass)
    for i in range(25):
        u = (i + 0.5) / 25
        model.beam(p(u, 0.057, 1.5), p(u, 0.057, 17.05), 0.13, "#999d98", 6)
    for h in (5.6, 9.3, 13.1):
        s.face(
            "#c3c0b5",
            [
                p(0, 0.055, h),
                p(1, 0.055, h),
                p(1, 0.055, h + 0.32),
                p(0, 0.055, h + 0.32),
            ],
        )
    s.prism(_quad(p, -0.023, 0.015, 1.025, 0.11), 5.4, 6.15, concrete, concrete)
    for i in range(7):
        model.beam(p(i / 6, 0.018, 1.3), p(i / 6, 0.018, 5.4), 0.25, concrete, 8)
    s.face(sidewall, [p(0, 1, 6), p(1, 1, 6), p(1, 1, 15.9), p(0, 1, 15.9)])
    s.finish(model)


def cup_store(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    p = _plane(a["west"], a["east"], a["back"])
    s.prism(frame["ring"], -1.7, 12.6, "#d7d2c2", "#92938e")
    for edge in _sides(frame["ring"]):
        if edge.length > 4:
            for h in (1, 5.7, 10):
                _glazing(s, edge, h, h + 2.35, 1, 3.8, edge=0.035)
    # The upper department store steps inward above long glazed shop floors.
    for rect, low, high in [
        ((0.025, 0.09, 0.75, 0.91), 12.5, 17.2),
        ((0.08, 0.22, 0.71, 0.83), 17.1, 21.6),
    ]:
        ring = _quad(p, *rect)
        s.prism(ring, low, high, "#d8ceb6", "#8c8f89")
        for side in _sides(ring):
            s.wall(side, 0, 1, high - 1.1, high - 0.6, "#575d59", 0.10)
            if low < 15:
                _glazing(s, side, low + 0.05, high - 0.6, 1, 3.2, edge=0.04)
    # The upper river-facing block has a break of dark glazing between two large cream panels.
    for lo, hi in ((0.10, 0.33), (0.43, 0.69)):
        s.face(
            "#dbc59f",
            [
                p(lo, 0.215, 17.4),
                p(hi, 0.215, 17.4),
                p(hi, 0.215, 21.13),
                p(lo, 0.215, 21.13),
            ],
        )
    s.face(
        "#59696a",
        [
            p(0.345, 0.21, 16.9),
            p(0.422, 0.21, 16.9),
            p(0.422, 0.21, 21.42),
            p(0.345, 0.21, 21.42),
        ],
    )
    s.prism(_quad(p, 0.045, 0.112, 0.735, 0.184), 16.6, 17.05, "#a39c89", "#aaa592")
    # Simple freestanding letters identify the department store from the bridge.
    for i, strokes in enumerate(
        [
            [(1, 1), (0.2, 1), (0, 0.75), (0, 0.24), (0.22, 0), (1, 0)],
            [(0, 1), (0, 0.17), (0.17, 0), (0.83, 0), (1, 0.17), (1, 1)],
            [(0, 0), (0, 1), (0.79, 1), (1, 0.81), (1, 0.61), (0.8, 0.5), (0, 0.5)],
        ]
    ):
        for (u, y), (v, h) in itertools.pairwise(strokes):
            model.beam(
                p(0.113 + i * 0.022 + u * 0.016, 0.212, 18.55 + y * 1.72),
                p(0.113 + i * 0.022 + v * 0.016, 0.212, 18.55 + h * 1.72),
                0.16,
                "#853d39",
                8,
            )
    for i in range(6):
        s.prism(
            _quad(p, 0.16 + i * 0.081, 0.47, 0.195 + i * 0.081, 0.59),
            21.6,
            22.4,
            "#afb1a7",
            "#b8bbb2",
        )
    s.finish(model)


def medical_library(model, frame):
    a = frame["anchors"]
    p = _plane(a["left"], a["right"], a["yard"])
    s = _Surfaces()
    s.prism(frame["ring"], -1.8, 10.4, "#b7a792", "#8e8981")
    for side in _sides(frame["ring"]):
        if side.length > 6:
            _glazing(s, side, 0.7, 9.85, 3, 3.25, 0.25)
            s.wall(side, 0, 1, 9.85, 10.45, "#d2c6af", 0.12)
    # The north street front has a shallow six-column upper loggia and three entrances.
    s.prism(_quad(p, 0.245, -0.218, 0.755, 0.035), 3.7, 4.15, "#c3b59f", "#d3c7b1")
    for i in range(6):
        x, _y, z = p(0.259 + i * 0.096, -0.194, 7)
        model.cylinder([x, 7, z], 0.41, 0.48, 5.95, "#d0c0a3", 12)
        model.box([x, 10.02, z], [1.14, 0.36, 1.16], "#d2c4ac")
    for u in (0.40, 0.50, 0.60):
        s.face(
            "#594e40",
            [
                p(u - 0.035, -0.173, 0),
                p(u + 0.035, -0.173, 0),
                p(u + 0.035, -0.173, 2.4),
                p(u, -0.173, 3.05),
                p(u - 0.035, -0.173, 2.4),
            ],
        )
    s.prism(_quad(p, 0.22, -0.235, 0.78, 0.08), 10.02, 10.86, "#cbbc9f", "#948c7e")
    s.finish(model)


def nordika(model, frame):
    s = _Surfaces()
    s.prism(frame["ring"], -1.8, 8.2, "#acaba4", "#7b7973")
    a = frame["anchors"]
    edge = _Side(a["north"], a["south"])
    for start, end in ((0.04, 0.29), (0.52, 0.96)):
        s.wall(edge, start, end, 0.35, 5.6, "#445760", 0.12)
        s.wall(edge, start, end, 5.4, 7.95, "#c9b88c", 0.16)
        s.wall(edge, start, end, 7.65, 8.35, "#454949", 0.20)
        for i in range(15):
            u = start + (end - start) * (i + 0.5) / 15
            edge.box(model, u, 0.17, 2.95, [0.15, 5.6, 0.18], "#bec2ba")
    for u in (0.17, 0.27, 0.68, 0.77):
        edge.box(model, u, 0.45, 6.3, [5.7, 12.6, 1.2], "#424645")
        edge.box(model, u, 1.12, 8.6, [4.7, 5.8, 0.22], "#cbba8e")
        edge.box(model, u, 1.27, 9.4, [4.1, 1.35, 0.17], "#7e302b")
    for u in (0.25, 0.74):
        edge.box(model, u, 1.1, 5.65, [22, 0.55, 2.3], "#464a46")
    for k in ("plant1", "plant2", "plant3"):
        x, z = a[k]
        model.box([x, 8.8, z], [7.2, 1.25, 2.6], "#bfc1b6", edge.yaw)
    s.finish(model)


def seminary(model, frame):
    a = frame["anchors"]
    ring = frame["ring"]
    yard = [a[f"court{i}"] for i in range(6)]
    shell = Polygon(ring, [yard])
    s = _Surfaces()
    # The open courtyard is a real hole in the mapped institution footprint.
    for tri in constrained_delaunay_triangles(shell).geoms:
        pts = list(tri.exterior.coords)[:3]
        s.face("#65645d", [(x, 10.0, z) for x, z in pts])
    for outline in [ring, yard]:
        for side in _sides(outline):
            s.wall(side, 0, 1, -1.3, 10.0, "#a56044")
            if side.length > 5 and (side.a[1] + side.b[1]) / 2 < a["north"][1]:
                _glazing(s, side, 0.85, 9.55, 3, 3.3, 0.25)
    p = _plane(a["west"], a["east"], a["north"])
    # Successive masonry wings rise toward the daylit cross tower at the southern end.
    for rect, h in [
        ((0, 0, 1, 1), 12.6),
        ((0.14, 0, 0.86, 0.75), 15.1),
        ((0.27, 0, 0.73, 0.60), 17.1),
    ]:
        rr = _quad(p, *rect)
        s.prism(rr, 9.96, h, "#ae654a", "#7f6d5f")
    s.prism(_quad(p, 0.27, -0.015, 0.73, 0.61), 17.08, 19.05, "#677f86", "#95a3a1")
    s.prism(_quad(p, 0.453, -0.018, 0.554, 0.018), 0.23, 18.98, "#75888b", "#839598")
    for h in range(1, 20):
        s.face(
            "#bdc6c1",
            [
                p(0.453, -0.022, h),
                p(0.554, -0.022, h),
                p(0.554, -0.022, h + 0.07),
                p(0.453, -0.022, h + 0.07),
            ],
        )
    for v in (-0.06, 0.68):
        s.face("#f2e7cb", [p(0.19, v, 18.9), p(0.81, v, 18.9), p(0.5, v, 21.1)])
    for u in (0.19, 0.81):
        s.face(
            "#8e8982",
            [
                p(u, -0.06, 18.9),
                p(u, 0.68, 18.9),
                p(0.5, 0.68, 21.1),
                p(0.5, -0.06, 21.1),
            ],
        )
    model.beam(p(0.5, 0.13, 20.8), p(0.5, 0.13, 25.1), 0.115, "#d1d1c5")
    model.beam(p(0.415, 0.13, 24), p(0.585, 0.13, 24), 0.115, "#d1d1c5")
    s.finish(model)


def parish_chapel(model, frame):
    a = frame["anchors"]
    s = _Surfaces()
    s.prism(frame["ring"], -1.2, 5.7, "#c8bd90", "#84837b")
    for side in _sides(frame["ring"]):
        if side.length > 3:
            _glazing(s, side, 0.95, 5.35, 2, 2.8, 0.19)
    for suffix in ("a", "b"):
        p = _plane(a["left" + suffix], a["right" + suffix], a["rear" + suffix])
        for u in (0, 1):
            s.face(
                "#67675f", [p(u, 0, 5.7), p(u, 1, 5.7), p(0.5, 1, 7.7), p(0.5, 0, 7.7)]
            )
        s.face("#c8bd90", [p(0, 0, 5.7), p(1, 0, 5.7), p(0.5, 0, 7.7)])
    p = _plane(a["left"], a["right"], a["back"])
    s.prism(_quad(p, 0, 0, 1, 1), 2.5, 9.4, "#514b43", "#66615b")
    for side in _sides(_quad(p, 0, 0, 1, 1)):
        _glazing(s, side, 4.8, 9.25, 3, 1.25, 0.09)
    for u in (0, 1):
        s.face(
            "#68645b",
            [
                p(u, -0.09, 9.4),
                p(u, 1.08, 9.4),
                p(0.5, 1.08, 10.95),
                p(0.5, -0.09, 10.95),
            ],
        )
    model.beam(p(0.5, 0.25, 10.8), p(0.5, 0.25, 12.65), 0.073, "#c2b9a2")
    model.beam(p(0.42, 0.25, 12.1), p(0.58, 0.25, 12.1), 0.073, "#c2b9a2")
    s.finish(model)


def memorial_museum(model, frame):
    a = frame["anchors"]
    p = _plane(a["entry"], a["left"], a["right"])
    s = _Surfaces()
    # The roof rises to the corner over the doors, facing the museum path.
    for u, v in [(1, 0), (0, 1)]:

        def face_point(fraction, h, offset=0, u=u, v=v):
            return p(u * fraction - v * offset, v * fraction - u * offset, h)

        s.face(
            "#d1cdb9",
            [
                face_point(0, -1),
                face_point(1, -1),
                face_point(1, 2.95),
                face_point(0, 8.4),
            ],
        )
        s.face(
            "#494946",
            [
                face_point(0, 0.3, 0.012),
                face_point(0.30, 0.3, 0.012),
                face_point(0.30, 2.85, 0.012),
                face_point(0, 2.85, 0.012),
            ],
        )
        s.face(
            "#52534d",
            [
                face_point(0.07, 4, 0.013),
                face_point(0.40, 4, 0.013),
                face_point(0.40, 5.95, 0.013),
                face_point(0.07, 7.88, 0.013),
            ],
        )
        for f in (0.17, 0.28):
            model.beam(
                face_point(f, 4, 0.018),
                face_point(f, 8.28 - 5.8 * f, 0.018),
                0.055,
                "#a3a294",
            )
        model.beam(
            face_point(0.14, 0.4, 0.018),
            face_point(0.14, 2.85, 0.018),
            0.056,
            "#a3a294",
        )
    for end in [(1, 0), (0, 1)]:
        s.face("#c7c4ae", [p(*end, -1), p(1, 1, -1), p(1, 1, 7.65), p(*end, 2.95)])
        s.face("#936959", [p(*end, 2.95), p(1, 1, 7.65), p(0, 0, 8.4)])
    s.prism(_quad(p, -0.04, -0.04, 0.36, 0.36), 2.85, 3.15, "#504e48", "#68645c")
    for i in range(3):
        q = -0.16 + i * 0.037
        s.prism(_quad(p, q, q, 0.38, 0.38), -0.3, 0.14 * (i + 1), "#a6a296", "#b0ada3")
    x, z = frame["anchors"]["sign"]
    model.box([x, 1.04, z], [0.55, 2.08, 0.47], "#6b6b66")
    model.box([x, 1.62, z], [1.5, 1.1, 0.48], "#686964")
    s.finish(model)


def pavilnys_shelter(model, frame):
    gabled_hall(model, frame, 2.65, 3.65, "#c1ac89", "#976d56")
    s = _Surfaces()
    front = max(
        _sides(frame["ring"]),
        key=lambda e: (
            e.nz * frame["anchors"]["track"][1] + e.nx * frame["anchors"]["track"][0]
        ),
    )
    s.wall(front, 0.11, 0.89, 0.1, 2.32, "#675d50", 0.04)
    front.box(model, 0.5, 0.15, 0.55, [front.length * 0.66, 0.23, 0.49], "#8c775d")
    s.finish(model)


RECIPES = {
    fn.__name__: fn
    for fn in (
        sports_palace,
        cup_store,
        medical_library,
        nordika,
        seminary,
        parish_chapel,
        memorial_museum,
        pavilnys_shelter,
    )
}
