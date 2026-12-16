"""St Vladimir cemetery church. Dimensions inferred from the mapped plan and 2017 photos."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_church_clubhouse import _cross
from .landmark_next import _Surfaces, _sides
from .landmark_palaces import _pitched


def _arch(surface, side, u, width, base, spring, color, depth):
    radius = width / 2
    fraction = radius / side.length
    surface.wall(side, u - fraction, u + fraction, base, spring, color, depth)
    points = []
    for i in range(13):
        angle = pi * i / 12
        x, z = side.at(u + cos(angle) * fraction, depth)
        points.append((x, spring + radius * sin(angle), z))
    surface.face(color, points)


def silo_church(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    sides = _sides(ring)
    # The projecting south entrance determines the belfry's width and bearing.
    front = max(sides, key=lambda side: side.at(.5)[1])
    if not 4 < front.length < 8:
        raise ValueError("Check the church entrance against its mapped projection")
    brick, stone, eaves = "#ceb088", "#aaa395", "#735d4d"
    glass, slate, spire = "#353438", "#655352", "#925847"
    surface.prism(ring, -.65, 5.55, brick, slate)
    _pitched(surface, Polygon(ring), 5.55, 1.53, slate)
    for side in sides:
        side.box(model, .5, .04, .20, [side.length, .51, .16], "#786e62")
        side.box(model, .5, .04, 5.45, [side.length, .21, .22], eaves)
        if side.length < 8:
            continue
        for u in (.07, .93):
            side.box(model, u, .06, 2.85, [.68, 5.14, .21], stone)
        for u in (.28, .72):
            _arch(surface, side, u, 1.45, 1.82, 3.64, "#b08e69", .045)
            _arch(surface, side, u, 1.12, 1.96, 3.64, glass, .09)
            side.box(model, u, .13, 3, [.07, 2.45, .08], "#201f21")
            side.box(model, u, .13, 3.45, [1.12, .07, .09], "#201f21")
        side.box(model, .5, .09, 1.12, [side.length * .67, .94, .19], stone)
        for i in range(6):
            side.box(model, .23 + i * .108, .21, 1.12, [.71, .66, .08], "#514d4d")

    tower = [front.a, front.b, front.at(1, -4.95), front.at(0, -4.95)]
    surface.prism(tower, -.45, 8.88, brick, slate)
    front.box(model, .5, .17, 1.59, [2.41, 3.18, .24], "#977555")
    front.box(model, .5, .31, 1.51, [2.07, 2.99, .09], "#42332c")
    front.box(model, .5, .37, 1.51, [.08, 2.99, .06], "#281f1e")
    for step in range(3):
        front.box(model, .5, .42 + step * .34, .10 - step * .12, [2.65, .21, .36], stone)

    cx, cz = front.at(.5, -2.475)
    apex = (cx, 14.54, cz)
    for side in _sides(tower):
        for level, depth, color in ((5.12, .26, eaves), (5.45, .40, brick), (6.28, .29, eaves),
                                    (6.52, .33, brick), (8.85, .27, eaves)):
            side.box(model, .5, .05, level, [side.length + .17, .18, depth], color)
        for u in (.08, .92):
            side.box(model, u, .06, 7.72, [.49, 2.4, .18], "#bb9c78")
        _arch(surface, side, .5, 2.27, 6.62, 7.42, "#332f2c", .08)
        a, b = side.a, side.b
        x, z = side.at(.5, .10)
        surface.face(brick, [(a[0], 8.9, a[1]), (b[0], 8.9, b[1]), (x, 9.69, z)])
        surface.face(spire, [(a[0], 8.88, a[1]), (b[0], 8.88, b[1]), apex])
        model.beam([a[0], 8.88, a[1]], apex, .056, "#674338")
    _cross(model, cx, cz, 14.49, .99, front)
    surface.finish(model)
