"""Public elevations around Gedimino Avenue and Lukiškės Square."""

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_palaces import _courtyard_gallery


def _street(sides, frame):
    point = Point(frame["anchors"]["avenue"])
    return min(
        (side for side in sides if side.length > 6),
        key=lambda side: LineString([side.a, side.b]).distance(point),
    )


def _envelope(surface, frame, eave, rise, wall, roof):
    polygon = Polygon(frame["ring"], frame["courtyards"]).simplify(0.22)
    sides = _sides(polygon.exterior.coords)
    for hole in polygon.interiors:
        sides.extend(_Side(side.b, side.a) for side in _sides(hole.coords))
    for side in sides:
        surface.wall(side, 0, 1, -2, eave, wall)
    inset = polygon.buffer(-3.2, join_style="mitre")
    for tri in constrained_delaunay_triangles(polygon.difference(inset)).geoms:
        surface.face(
            roof,
            [
                (
                    x,
                    eave
                    + (rise if inset.boundary.distance(Point(x, z)) < 0.001 else 0),
                    z,
                )
                for x, z in list(tri.exterior.coords)[:3]
            ],
        )
    for tri in constrained_delaunay_triangles(inset).geoms:
        surface.face(
            roof, [(x, eave + rise, z) for x, z in list(tri.exterior.coords)[:3]]
        )
    return sides


def land_bank(model, frame):
    surface = _Surfaces()
    eave = 14.2
    sides = _envelope(surface, frame, eave, 1.65, "#bfb591", "#9d9a8b")
    front = _street(sides, frame)
    for side in sides:
        if side.length < 2:
            continue
        surface.wall(side, 0, 1, -0.6, 1.45, "#9e8580", 0.04)
        bays = max(1, round(side.length / 3.65))
        for i in range(bays):
            at = (i + 0.5) / bays
            _window(surface, side, at, 1.35, 2.0, 2.75)
            if side == front or side.nx > 0.8:
                _arch(surface, side, at, 1.97, 7.05, 10.97, "#e5dcc3", 0.12)
                _arch(surface, side, at, 1.55, 7.22, 10.87, "#586063", 0.15)
                surface.wall(
                    side,
                    at - 0.05 / side.length,
                    at + 0.05 / side.length,
                    7.22,
                    11.5,
                    "#a29e8d",
                    0.16,
                )
                surface.wall(
                    side,
                    at - 0.66 / side.length,
                    at + 0.66 / side.length,
                    10.05,
                    10.14,
                    "#d7d0bc",
                    0.16,
                )
                _window(surface, side, at, 0.68, 0.26, 0.67)
            else:
                _window(surface, side, at, 1.45, 7, 3.6)
        if side == front or side.nx > 0.8:
            # Incised horizontal joints and vertical piers read at street distance.
            for j in range(8):
                y = 1.64 + j * 0.46
                surface.wall(side, 0, 1, y, y + 0.07, "#a89980", 0.025)
            for i in range(bays):
                u = i / bays
                surface.wall(
                    side, u, u + 0.48 / side.length, 6.12, 12.41, "#e0d6b3", 0.21
                )
                side.box(
                    model,
                    u + 0.24 / side.length,
                    0.14,
                    11.98,
                    [0.82, 0.38, 0.55],
                    "#d4c8aa",
                )
        for y in (5.72, 6.05, 12.35, 13.78):
            surface.wall(side, 0, 1, y, y + 0.22, "#e3d6af", 0.14)
    # The raised balustrade and its squat masonry posts terminate the avenue elevation.
    front.box(model, 0.5, 0.1, eave + 1.23, [front.length, 0.22, 0.45], "#d9cdb2")
    for i in range(47):
        broad = i % 5 == 0
        front.box(
            model,
            (i + 0.5) / 47,
            0.12,
            eave + 0.58,
            [(0.72 if broad else 0.17), 1.18, (0.62 if broad else 0.28)],
            "#d5c9ab",
        )
    surface.finish(model)


def constitutional_court(model, frame):
    surface = _Surfaces()
    sides = _envelope(surface, frame, 12.5, 0.48, "#e9e7de", "#a9a9a2")
    front = _street(sides, frame)
    for side in sides:
        if side.length < 2:
            continue
        count = max(1, round(side.length / 3.2))
        for i in range(count):
            at = (i + 0.5) / count
            if side == front:
                surface.wall(
                    side,
                    at - 0.58 / side.length,
                    at + 0.58 / side.length,
                    5.2,
                    10.9,
                    "#53646b",
                    0.06,
                )
                surface.wall(
                    side,
                    at - 0.58 / side.length,
                    at + 0.58 / side.length,
                    7.9,
                    8.13,
                    "#bcbab2",
                    0.09,
                )
            else:
                for floor in range(3):
                    _window(surface, side, at, 1.16, 1 + floor * 3.67, 1.95)
        surface.wall(side, 0, 1, 12.15, 12.54, "#f5f2e9", 0.12)
    # Real openings look into the recessed wall under the projecting street block.
    surface.wall(front, 0, 1, -0.2, 4.65, "#888b86", 0.03)
    _courtyard_gallery(surface, front, 4, -0.35, 4.72)
    surface.finish(model)


def appeal_palace(model, frame):
    surface = _Surfaces()
    eave = 15.1
    sides = _envelope(surface, frame, eave, 2.45, "#cecaba", "#827b77")
    front = _street(sides, frame)
    for side in sides:
        if side.length < 2:
            continue
        if side.nz < -0.7 or side.nx > 0.7:
            for j in range(8):
                y = 1.08 + j * 0.44
                surface.wall(side, 0, 1, y, y + 0.08, "#a59f92", 0.035)
        surface.wall(side, 0, 1, -1.5, 1.15, "#9d9690", 0.05)
        for y in (4.72, 9.17, 14.74):
            surface.wall(side, 0, 1, y, y + 0.25, "#e4e0ce", 0.12)
        bays = 5 if side == front else max(1, round(side.length / 3.75))
        for i in range(bays):
            at = (i + 0.5) / bays
            for y in (1.52, 5.63, 10.2):
                _window(surface, side, at, 1.38, y, 2.65)
            if side == front:
                _pediment(surface, side, at, 2.35, 8.4, 0.76, "#e3dfcf", 0.19)
                if i < bays - 1:
                    side.box(
                        model, (i + 1) / bays, 0.24, 9.9, [0.54, 9.7, 0.51], "#e1ddc9"
                    )
    for i in range(6):
        at = 0.015 + 0.97 * i / 5
        front.box(model, at, 0.28, 10.05, [0.70, 9.78, 0.65], "#dcd7c3")
        front.box(model, at, 0.31, 14.61, [1.03, 0.49, 0.78], "#e6e2d5")
    front.box(model, 0.5, 0.18, eave, [front.length + 1.1, 0.38, 0.95], "#ddd9c9")
    _arch(surface, front, 0.5, 2.6, 0, 2.5, "#4e4943", 0.2)
    _pediment(
        surface, front, 0.5, front.length + 1.2, eave + 0.18, 3.8, "#e4dfd1", 0.35
    )
    _pediment(
        surface, front, 0.5, front.length - 0.55, eave + 0.55, 2.9, "#c8bfaa", 0.42
    )
    x, z = front.at(0.5, -2)
    model.beam([x, eave + 3.0, z], [x, eave + 7, z], 0.05, "#807b72")
    surface.finish(model)
