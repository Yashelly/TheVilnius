"""District landmarks aligned to observed roof footprints and public exterior views."""

from itertools import pairwise
from math import ceil

from shapely.geometry import Point, Polygon

from .landmark_museums import _roof
from .landmark_next import _glazing, _Side, _sides, _Surfaces


def czech_embassy(model, frame):
    anchors = frame["anchors"]
    front = [anchors[f"p{i}"] for i in (7, 8, 9, 10, 11)]
    wing = [anchors[f"p{i}"] for i in (0, 1, 2, 3, 4, 5, 6, 7, 11)]
    s = _Surfaces()
    s.prism(front, -1.2, 3.2, "#688083", "#aba69b")
    s.prism(front, 3.2, 6.85, "#e8e4d7", "#a8a69e")
    for wall in _sides(front):
        if wall.length > 4:
            _glazing(s, wall, 3.4, 6.55, 1, 2.4, 0.11, 0.08)
            _glazing(s, wall, -0.35, 3.25, 1, 2.5, 0.025, 0.08)
    s.prism(wing, 2.8, 6.55, "#a57f55", "#a49d90")
    for wall in _sides(wing):
        if wall.length > 4:
            n = max(1, round(wall.length / 2.5))
            for i in range(n):
                s.wall(
                    wall, (i + 0.17) / n, (i + 0.80) / n, 3.3, 5.83, "#526669", 0.035
                )
                x, z = wall.at((i + 0.5) / n, -0.45)
                model.box([x, 1.3, z], [0.34, 3.1, 0.34], "#a4a39b")
    raised = [anchors[f"p{i}"] for i in (2, 3, 4, 5, 6)]
    s.prism(raised, 6.55, 8.65, "#a07e59", "#a09b91")
    s.finish(model)


def mada_structure(model, frame):
    # The latest site photographs show stacked slabs and exposed perimeter columns.
    # Footprints cover two connected sections of the reconstruction.
    s = _Surfaces()
    ring = frame["ring"]
    outline = Polygon(ring).simplify(0.60, preserve_topology=True)
    heights = (
        (0.45, 4.6, 8.8) if "concourse" in frame["anchors"] else (0.45, 4.6, 8.8, 13.0)
    )
    for h in heights:
        s.prism(ring, h - 0.36, h, "#999c98", "#bbbcb3")
    for wall in _sides(outline.exterior.coords):
        n = max(1, ceil(wall.length / 8))
        for i in range(n):
            x, z = wall.at(i / n, -0.5)
            model.box(
                [x, (heights[-1] + 0.5) / 2, z],
                [0.5, heights[-1] + 0.5, 0.5],
                "#b8b8b0",
                wall.yaw,
            )
        if wall.length > 12:
            s.wall(
                wall, 0.08, 0.92, heights[-1] - 1.2, heights[-1] - 0.5, "#5a6670", 0.08
            )
    # Perimeter scaffolding and regular inner supports keep the open shell legible.
    for side in sorted(_sides(outline.exterior.coords), key=lambda side: -side.length)[
        :2
    ]:
        bays = max(1, round(side.length / 6))
        for i in range(bays):
            u, v = (i + 0.06) / bays, (i + 0.94) / bays
            a, b = side.at(u, 0.44), side.at(v, 0.44)
            low, high = heights[-2] + 0.2, heights[-1] - 0.4
            model.beam([a[0], low, a[1]], [b[0], high, b[1]], 0.095, "#87908e", 6)
            model.beam([a[0], high, a[1]], [b[0], low, b[1]], 0.095, "#87908e", 6)
    xmin, zmin, xmax, zmax = outline.bounds
    for x in range(round(xmin) + 6, round(xmax), 9):
        for z in range(round(zmin) + 6, round(zmax), 9):
            if outline.contains(Point(x, z)):
                model.box([x, heights[-1] / 2, z], [0.55, heights[-1], 0.55], "#999e98")
    if "core" in frame["anchors"]:
        x, z = frame["anchors"]["core"]
        model.box([x, 7.2, z], [7.8, 14.4, 9.3], "#a4a6a0")
    s.finish(model)


def paneriai_station(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    a = frame["anchors"]
    main = [a[f"p{i}"] for i in (2, 3, 4, 5, 7, 8, 9)]
    s.prism(ring, -1.3, 3.2, "#e2cb98", "#736c62")
    s.prism(main, 3.2, 6.65, "#e9dcb6", "#716d63")
    _roof(s, main, 6.65, 2.15, "#625d57")
    for wall in _sides(ring):
        if wall.length > 4:
            n = max(1, round(wall.length / 3.5))
            for i in range(n):
                s.wall(
                    wall, (i + 0.28) / n, (i + 0.65) / n, 0.55, 2.50, "#5d655e", 0.05
                )
    for wall in _sides(main):
        if wall.length > 5:
            n = max(1, round(wall.length / 4.5))
            for i in range(n):
                s.wall(wall, (i + 0.2) / n, (i + 0.7) / n, 3.75, 5.95, "#f0e9ce", 0.07)
                s.wall(
                    wall, (i + 0.25) / n, (i + 0.65) / n, 3.88, 5.82, "#67706a", 0.09
                )
        s.wall(wall, 0, 1, 6.4, 6.72, "#c9ba99", 0.1)
    s.finish(model)


def parko_stadium(model, frame):
    s = _Surfaces()
    poly = Polygon(frame["ring"])
    s.prism(frame["ring"], -0.28, 0.06, "#7f8064", "#899169")
    inner = poly.buffer(-3.1)
    s.roof(list(inner.exterior.coords), 0.075, "#829065")
    # Weathered grass around the two goal mouths appears pale in overhead imagery.
    # Slightly raised local patches reduce intersections with the triangulated terrain.
    # End goals follow the two curved ends of the mapped grass oval.
    rect = list(poly.minimum_rotated_rectangle.exterior.coords)
    for a, b in pairwise(rect):
        edge = _Side(a, b)
        if (
            edge.length
            > max(poly.bounds[2] - poly.bounds[0], poly.bounds[3] - poly.bounds[1])
            * 0.8
        ):
            continue
        x, z = edge.at(0.5)
        cx, cz = poly.centroid.coords[0]
        anchor = _Side((x, z), (cx, cz))
        x, z = anchor.at(0.25)
        worn = [
            anchor.at(0.22, -4.5),
            anchor.at(0.33, -3.4),
            anchor.at(0.35, 3.7),
            anchor.at(0.22, 4.5),
        ]
        s.roof(worn, 0.23, "#a29b71")
        for side in (-1, 1):
            xx, zz = x + side * 3.65 * anchor.nx, z + side * 3.65 * anchor.nz
            model.beam([xx, 0.08, zz], [xx, 2.48, zz], 0.065, "#dfdfc9")
        model.beam(
            [x - 3.65 * anchor.nx, 2.48, z - 3.65 * anchor.nz],
            [x + 3.65 * anchor.nx, 2.48, z + 3.65 * anchor.nz],
            0.065,
            "#dfdfc9",
        )
    s.finish(model)
