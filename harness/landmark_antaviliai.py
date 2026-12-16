"""Weathered Gothic Revival cemetery chapel at Antaviliai."""

from shapely.geometry import Point, Polygon

from .landmark_next import _Surfaces, _sides


def _lancet(surface, side, u, width, sill, spring, tip, depth, colour):
    half = width / (2 * side.length)
    surface.wall(side, u - half, u + half, sill, spring, colour, depth)
    points = []
    for v, y in ((u - half, spring), (u - half * .78, spring + .45 * (tip - spring)),
                 (u, tip), (u + half * .78, spring + .45 * (tip - spring)), (u + half, spring)):
        x, z = side.at(v, depth)
        points.append((x, y, z))
    surface.face(colour, points)


def antaviliai_chapel(model, frame):
    ring = frame["ring"]
    center = Polygon(ring).centroid
    sides = _sides(ring)
    if len(sides) != 4:
        raise ValueError("Expected the square cemetery chapel")
    entry = Point(frame["anchors"]["entry"])
    facade = min(sides, key=lambda side: Point(side.at(.5)).distance(entry))
    rear = max(sides, key=lambda side: Point(side.at(.5)).distance(entry))
    plaster, brick, stone, slate = "#b59874", "#8d4b37", "#938575", "#494948"
    s = _Surfaces()
    eave, peak = 7.65, 8.86
    s.prism(ring, -.55, eave, plaster, slate)
    for side in sides:
        side.box(model, .5, .04, .14, [side.length, .36, .12], stone)
        side.box(model, .5, .05, eave - .12, [side.length, .18, .16], "#5e554d")
        for u in (.045, .955):
            side.box(model, u, .075, 3.77, [.41, 7.49, .21], stone)
            for i, width in enumerate((.31, .23, .36, .22, .14)):
                side.box(model, u, .19, .45 + i * .30, [width, .27, .04], brick)
            _lancet(s, side, u, .26, 4.6, 6.05, 6.59, .19, "#614535")
        if side is facade:
            _lancet(s, side, .5, 2.8, .12, 2.56, 4.14, .06, stone)
            _lancet(s, side, .5, 2.30, .12, 2.49, 3.86, .09, brick)
            _lancet(s, side, .5, 1.98, .12, 2.44, 3.62, .13, "#64442d")
            side.box(model, .5, .15, 1.37, [.06, 2.52, .06], "#412e25")
            side.box(model, .5, .14, 2.6, [2.12, .13, .08], "#c39973")
            _lancet(s, side, .5, .65, 4.58, 5.79, 6.27, .09, brick)
        elif side is not rear:
            _lancet(s, side, .5, 3.5, 2.41, 4.96, 6.42, .04, brick)
            _lancet(s, side, .5, 3.21, 2.52, 4.88, 6.22, .065, stone)
            for u in (.374, .5, .626):
                _lancet(s, side, u, .57, 2.62, 4.8, 5.47, .09, "#46372f")
        s.face(slate, [(side.a[0], eave, side.a[1]), (side.b[0], eave, side.b[1]),
                       (center.x, peak, center.y)])
    s.finish(model)
