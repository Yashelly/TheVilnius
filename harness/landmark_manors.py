"""Public elevations of Sapieha Palace and the Tuskulėnai manor court."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def _rectangle(a, b):
    x, z = a
    u, v = b
    return [(x, z), (u, z), (u, v), (x, v)]


def _cornice(surface, side, height, color):
    for drop, depth in ((0.48, 0.12), (0.21, 0.22)):
        surface.wall(side, 0, 1, height - drop, height - drop + 0.14, color, depth)


def _gallery(surface, side, eave):
    # Build the lower arcade in relief. Its recessed wall catches the light behind
    # the piers, while the upper gallery reads as a row of dark glazed fanlights.
    for bay in range(4):
        centre = (bay + 0.5) / 4
        width = side.length / 4 * 0.78
        half = width / 2
        left = centre - half / side.length
        right = centre + half / side.length
        spring = 2.85
        surface.wall(side, bay / 4, (bay + 1) / 4, -0.35, 5.85, "#ac9683", -1.65)
        _window(surface, _Side(side.at(0, -1.7), side.at(1, -1.7)), centre, 1.24, 0.38, 2.18)
        surface.wall(side, bay / 4, left, -0.4, 5.85, "#d4c2aa")
        surface.wall(side, right, (bay + 1) / 4, -0.4, 5.85, "#d4c2aa")
        for fraction in (left, right):
            surface.face(
                "#b5a28d",
                [
                    _along(side, fraction, depth, height)
                    for depth, height in ((0, -0.4), (-1.65, -0.4), (-1.65, spring), (0, spring))
                ],
            )
        previous = None
        for i in range(15):
            angle = pi * (1 - i / 14)
            u = centre + half * cos(angle) / side.length
            y = spring + half * sin(angle)
            if previous:
                pu, py = previous
                surface.face(
                    "#d4c2aa",
                    [
                        _along(side, pu, 0, py),
                        _along(side, u, 0, y),
                        _along(side, u, 0, 5.86),
                        _along(side, pu, 0, 5.86),
                    ],
                )
                surface.face(
                    "#b5a28d",
                    [
                        _along(side, pu, 0, py),
                        _along(side, u, 0, y),
                        _along(side, u, -1.65, y),
                        _along(side, pu, -1.65, py),
                    ],
                )
            previous = u, y
        surface.wall(side, bay / 4, (bay + 1) / 4, 5.85, eave, "#d4c2aa")
        _arch(surface, side, centre, width + 0.48, 6.14, 10.36, "#c2af9c", 0.07)
        _arch(surface, side, centre, width, 6.2, 10.36, "#46535a", 0.11)
        for dx in (-0.26, 0, 0.26):
            x = centre + dx * width / side.length
            surface.wall(
                side, x - 0.04 / side.length, x + 0.04 / side.length, 6.2, 10.71, "#b8a78d", 0.14
            )
        for y in (8.18, 10.26):
            surface.wall(side, left, right, y, y + 0.1, "#ac9e88", 0.15)
        surface.wall(side, bay / 4, bay / 4 + 0.4 / side.length, 0, eave - 0.3, "#c3b39f", 0.12)
    _cornice(surface, side, eave, "#b8a996")


def sapieha_palace(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    plaster, roof = "#d5c6b4", "#a7644d"
    eave = frame["height"] * 0.62
    main = _rectangle(a["main_nw"], a["main_se"])
    surface.roof(main, eave, roof)
    _pitched(surface, Polygon(main), eave, 5.0, roof)

    # The recessed open arcade below tall glazed arches runs between the end pavilions.
    for side in _sides(main):
        if abs(side.nz) > 0.9:
            left = min(a["gallery_w"][0], a["gallery_e"][0])
            right = max(a["gallery_w"][0], a["gallery_e"][0])
            start, end = sorted(((left - side.a[0]) / side.dx, (right - side.a[0]) / side.dx))
            surface.wall(side, 0, start, -2, eave, plaster)
            surface.wall(side, end, 1, -2, eave, plaster)
            gallery = _Side(side.at(start), side.at(end))
            _gallery(surface, gallery, eave)
            for i in range(4):
                at = (i + 0.5) / 4
                x, z = gallery.at(at, -1.6)
                model.box([x, eave + 1.15, z], [1.2, 1.35, 1.95], plaster)
                _pediment(surface, gallery, at, 1.65, eave + 1.8, 0.72, roof, -0.65)
        else:
            surface.wall(side, 0, 1, -2, eave, plaster)
            for i in range(5):
                at = (i + 0.5) / 5
                _window(surface, side, at, 1.3, 1.05, 2.4)
                _window(surface, side, at, 1.5, 6.6, 3.8)
            _cornice(surface, side, eave, "#b8a996")

    for corner in ("nw", "sw", "ne", "se"):
        ring = _rectangle(a[corner + "_a"], a[corner + "_b"])
        top = frame["height"] * 0.815
        surface.prism(ring, -1.7, top, plaster, roof)
        _pitched(surface, Polygon(ring), top, frame["height"] - top, roof)
        for side in _sides(ring):
            _cornice(surface, side, top, "#b5a590")
            for at in (0.09, 0.91):
                side.box(model, at, 0.065, top * 0.47, [0.38, top * 0.89, 0.19], "#c1af98")
                side.box(model, at, 0.13, top * 0.90, [0.62, 0.28, 0.26], "#ae9b84")
            for level in (0.64, 5.75, top - 3.13):
                surface.wall(side, 0, 1, level, level + 0.13, "#c1b09c", 0.09)
            for bottom, h, w in ((0.9, 2.5, 1.7), (7.2, 3.15, 1.75), (top - 2.7, 0.95, 1.2)):
                _window(surface, side, 0.5, w, bottom, h)
            _pediment(surface, side, 0.5, 2.8, 10.75, 0.65, "#c1af99", 0.14)

    # Round east stair volume is explicit in the mapped perimeter and aerial roof plan.
    x, z = a["rotunda"]
    radius = 4.25
    model.cylinder([x, 4.0, z], radius, radius, 10, "#d7c8b7", 32)
    model.cylinder([x, 10.4, z], 0.55, radius + 0.18, 2.85, "#727673", 32)
    for i in range(6):
        angle = i * pi / 3
        model.box(
            [x + radius * cos(angle), 5.0, z + radius * sin(angle)],
            [1.05, 2.1, 0.12],
            "#4c5153",
            pi / 2 - angle,
        )
    surface.finish(model)


def _along(side, x, setback, height):
    u, v = side.at(x, setback)
    return (u, height, v)


def tuskulenai_manor(model, frame):
    surf = _Surfaces()
    ring = Polygon(frame["ring"]).minimum_rotated_rectangle.exterior.coords
    sides = _sides(ring)
    # The two-storey main block is flanked by lower strips along the river and garden.
    river = max(sides, key=lambda s: s.nx)
    garden = min(sides, key=lambda s: s.nx)
    inner = [river.at(0, -2.7), river.at(1, -2.7), garden.at(0, -2.7), garden.at(1, -2.7)]
    ivory, zinc = "#e2dbcb", "#727b77"
    surf.prism(ring, -1.8, 4.75, ivory, zinc)
    _pitched(surf, Polygon(ring), 4.75, 1, zinc)
    surf.prism(inner, 4.8, 9.25, ivory, zinc)
    _pitched(surf, Polygon(inner), 9.25, 2.5, zinc)
    for side in sides:
        _cornice(surf, side, 4.74, "#bcb6a6")
        count = 5 if abs(side.nx) > 0.6 else 3
        for i in range(count):
            at = (i + 0.5) / count
            _arch(surf, side, at, 1.17, 0.65, 2.84, "#5a6260", 0.075)
            _window(surf, side, at, 1.11, 0.6, 2.15)
    for side in (river, garden):
        width = 4.8
        porch = [
            side.at(0.5 + d / side.length, setback)
            for d, setback in (
                (-width / 2, -3.0),
                (width / 2, -3.0),
                (width / 2, 0.15),
                (-width / 2, 0.15),
            )
        ]
        surf.prism(porch, 4.9, 8.5, ivory, zinc)
        _pediment(surf, side, 0.5, width + 0.55, 8.45, 1.03, "#bdb5a5", 0.25)
        _pediment(surf, side, 0.5, width - 0.45, 8.56, 0.63, "#e1dac6", 0.26)
        front = _Side(
            side.at(0.5 - width / 2 / side.length, 0.18),
            side.at(0.5 + width / 2 / side.length, 0.18),
        )
        for at in (0.22, 0.5, 0.78):
            _window(surf, front, at, 0.68, 5.25, 2.36)
        for sign in (-1, 1):
            at = 0.5 + sign * width * 0.42 / side.length
            x, z = side.at(at, 0.38)
            model.cylinder([x, 2.4, z], 0.20, 0.24, 4.8, ivory, 14)
            model.cylinder([x, 4.65, z], 0.29, 0.29, 0.2, "#c4bdab", 14)
        side.box(model, 0.5, 0.20, 4.85, [width + 0.48, 0.24, 1.12], "#bab39e")
        for i in range(13):
            at = 0.5 + width * (i / 12 - 0.5) / side.length
            model.beam(_along(side, at, 0.74, 4.98), _along(side, at, 0.74, 5.69), 0.034, "#575b55")
        model.beam(
            _along(side, 0.5 - width / 2 / side.length, 0.74, 5.69),
            _along(side, 0.5 + width / 2 / side.length, 0.74, 5.69),
            0.05,
            "#575b55",
        )
    surf.finish(model)


def tuskulenai_officina(model, frame):
    surf = _Surfaces()
    ring = frame["ring"]
    shell = Polygon(ring)
    eave = frame["height"] * 0.73
    surf.prism(ring, -1.5, eave, "#d6ceba", "#737b77")
    _pitched(surf, shell, eave, 2.4, "#737b77")
    for side in _sides(ring):
        if side.length < 2.1:
            continue
        _cornice(surf, side, eave, "#b3a995")
        if side.length > 12:
            for i in range(round(side.length / 2.75)):
                at = (i + 0.5) / round(side.length / 2.75)
                _window(surf, side, at, 1.04, 0.78, 2.43)
            for i in range(4):
                y = 3.63 + i * 0.27
                surf.wall(side, 0, 1, y, y + 0.045, "#c2b9a2", 0.07)
        elif abs(side.nx) > 0.7 and side.length > 5:
            _pediment(surf, side, 0.5, side.length + 0.22, eave, 1.75, "#b7ac99", 0.1)
            _pediment(surf, side, 0.5, side.length - 0.86, eave + 0.15, 1.22, "#d8cebb", 0.11)
            for at in (0.27, 0.73):
                _arch(surf, side, at, 1.75, 0.1, 3.45, "#b8b09e", 0.06)
            _arch(surf, side, 0.27, 1.51, 0.1, 3.4, "#676456", 0.09)
    surf.finish(model)
