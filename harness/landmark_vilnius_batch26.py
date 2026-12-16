"""Heritage and sports landmarks with mapped outlines and documented exterior cues."""

from itertools import pairwise

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from .landmark_museums import _arch, _pediment, _roof, _window
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def _rectangle(side, start, end, front, back):
    return [side.at(start, front), side.at(end, front),
            side.at(end, back), side.at(start, back)]


def _gable(surface, ring, eave, rise, roof, wall):
    front, right, right_back, left_back = ring
    x, z = _Side(front, right).at(.5)
    xx, zz = _Side(right_back, left_back).at(.5)
    ridge, ridge_back = (x, eave + rise, z), (xx, eave + rise, zz)
    a, b, c, d = [(x, eave, z) for x, z in ring]
    surface.face(wall, [a, b, ridge])
    surface.face(wall, [c, d, ridge_back])
    surface.face(roof, [a, ridge, ridge_back, d])
    surface.face(roof, [ridge, b, c, ridge_back])


def traku_voke_chapel(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["east"], a["west"])
    wall, trim, roof = "#e7e1d3", "#f0ede2", "#47484a"
    nave = [a[key] for key in ("west", "east", "rear_east", "rear_west")]
    surface.prism(nave, -1.5, 6.8, wall, roof)
    _gable(surface, nave, 6.8, 2.45, roof, wall)
    porch = _rectangle(front, .28, .72, 4.65, -.10)
    surface.prism(porch, -.4, 4.33, wall, roof)
    _pitched(surface, Polygon(porch), 4.33, .85, roof)
    door = _Side(porch[0], porch[1])
    points = [(-.98, .13), (.98, .13), (.98, 2.3), (.83, 2.73),
              (.49, 3.13), (0, 3.55), (-.49, 3.13), (-.83, 2.73), (-.98, 2.3)]
    facade = [(x, y, z) for dx, y in points for x, z in [door.at(.5 + dx / door.length, .035)]]
    surface.face("#4e4235", facade)
    for side in _sides(nave):
        side.box(model, .5, .10, 6.83, [side.length, .20, .30], trim)
        side.box(model, .5, .05, .26, [side.length, .48, .18], "#a69f8e")
        if side.length > 10:
            for u in (.24, .51, .77):
                _arch(surface, side, u, .91, 2.25, 4.43, "#6d6c64", .025)
    for u, depth, h in ((.04, .1, 7.15), (.96, .1, 7.15), (.28, 4.62, 4.82), (.72, 4.62, 4.82)):
        x, z = front.at(u, depth)
        model.box([x, h / 2, z], [.76, h, .8], wall, yaw=front.yaw)
        model.box([x, h, z], [1.01, .20, .99], trim, yaw=front.yaw)
        model.cylinder([x, h + .55, z], .23, .32, .91, trim, 8)
        model.cylinder([x, h + 1.075, z], .14, .14, .24, trim, 8)
    x, z = front.at(.5)
    model.beam([x, 9.02, z], [x, 10.36, z], .044, "#383936")
    x1, z1 = front.at(.455)
    x2, z2 = front.at(.545)
    model.beam([x1, 9.98, z1], [x2, 9.98, z2], .036, "#383936")
    _arch(surface, front, .5, .60, 7.40, 7.92, "#484641", .04)
    surface.finish(model)


def umiastowski_palace(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(.22, preserve_topology=True)
    wall, trim, tiles = "#ded8bc", "#eee6cc", "#a75943"
    eave = 9.25
    surface.prism(outline.exterior.coords, -1.15, eave, wall, tiles)
    _roof(surface, outline.exterior.coords, eave, 3.4, tiles)
    for side in _sides(outline.exterior.coords):
        if side.length < 2:
            continue
        for height, depth in ((.28, .22), (3.77, .23), (8.95, .36), (9.21, .22)):
            side.box(model, .5, .105, height, [side.length, depth, .27], trim)
        for h in (.84, 1.52, 2.2, 2.89):
            surface.wall(side, 0, 1, h, h + .036, "#bdb698", .018)
        count = max(1, round(side.length / 3.30))
        for index in range(count):
            u = (index + .5) / count
            _window(surface, side, u, 1.11, 4.87, 2.5)
            _window(surface, side, u, 1.02, .87, 2.28)
    a = frame["anchors"]
    front = _Side(a["street_east"], a["street_west"])
    for u in (.19, .60):
        width = 8.15
        fraction = width / front.length / 2
        cross_roof = _rectangle(front, u - fraction, u + fraction, .23, -5.15)
        _gable(surface, cross_roof, 9.12, 2.82, tiles, wall)
        _pediment(surface, front, u, width, 9.13, 2.83, trim, .28)
        _pediment(surface, front, u, width - .9, 9.28, 2.24, wall, .32)
        for shield in (u - .034, u + .034):
            x, z = front.at(shield, .42)
            model.box([x, 10.2, z], [.53, .69, .16], "#ab9f81", yaw=front.yaw)
        front.box(model, u, .68, 4.09, [4.1, .27, 1.25], trim)
        front.box(model, u, 1.25, 4.65, [4.1, .73, .11], "#b9b19b")
    x, z = a["corner"]
    model.cylinder([x - .35, 5.85, z + .37], .19, .23, 1.17, "#56564c", 7)
    model.cylinder([x - .36, 6.59, z + .39], .12, .13, .25, "#56564c", 8)
    surface.finish(model)


def seb_arena(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    ring = frame["ring"]
    wall, roof = "#30333b", "#4b525b"
    surface.prism(ring, -1.4, 10.6, wall, roof)
    tall_block = Polygon()
    if a:
        front = _Side(a["glass_start"], a["glass_end"])
        block = _rectangle(front, 0, 1, 0, -16)
        surface.prism(block, -.10, 19.25, "#37393f", "#3b4148")
        _glazing(surface, front, .2, 18.95, 6, 2.1, .07, .16)
        columns = round(front.length / 2.1)
        for i in range(columns + 1):
            front.box(model, i / columns, .20, 9.65, [.22, 19.3, .19], "#313338")
        front.box(model, .87, .83, 5.0, [front.length * .22, .40, 1.9], "#383a42")
        front.box(model, .87, 1.03, 2.71, [front.length * .21, .25, 2.1], "#50515a")
        tall_block = Polygon(block).buffer(1.9)
    footprint = Polygon(ring).buffer(-2.2)
    minx, minz, maxx, maxz = footprint.bounds
    for x in range(round(minx), round(maxx), 7):
        for z in range(round(minz), round(maxz), 8):
            point = Point(x, z)
            if footprint.contains(point) and not tall_block.contains(point):
                model.box([x, 10.72, z], [1.35, .29, .72], "#9aa7ad")
    surface.finish(model)


def university_stadium(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    a = frame["anchors"]
    axis = _Side(a["south_arc"], a["north_arc"])
    # The outer fence remains mapped. The running oval proportions are read from the site plan.
    oval = LineString([axis.a, axis.b])
    surface.prism(outline.exterior.coords, -.65, .025, "#75836c", "#747e63")
    rings = [oval.buffer(radius, quad_segs=18) for radius in (35, 34, 33.85, 29.35, 29.2)]
    for (outer, inner), color in zip(pairwise(rings), ("#9d654d", "#ded0b3", "#9d654d", "#e0d1b3")):
        for triangle in constrained_delaunay_triangles(outer.difference(inner)).geoms:
            points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
            surface.face(color, [(x, .11, z) for x, z in points])
    surface.roof(rings[-1].exterior.coords, .10, "#718a58")
    field = _rectangle(axis, -.04, 1.04, 24.5, -24.5)
    surface.roof(field, .13, "#81975b")
    for side in _sides(field):
        side.box(model, .5, 0, .15, [side.length, .022, .13], "#e4e6d5")
    axis.box(model, .5, 0, .15, [.13, .022, 49], "#e4e6d5")
    for u in (-.04, 1.04):
        left, right = axis.at(u, 3.66), axis.at(u, -3.66)
        for x, z in (left, right):
            model.beam([x, .10, z], [x, 2.53, z], .064, "#e4e6d5")
        model.beam([left[0], 2.53, left[1]], [right[0], 2.53, right[1]], .065, "#e4e6d5")
    surface.finish(model)


def tyzenhauz_hospital(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    wall, trim, roof = "#bcaa94", "#d0c0a6", "#686763"
    surface.prism(frame["ring"], -1.25, 12.25, wall, roof)
    _roof(surface, outline.exterior.coords, 12.25, 2.1, roof)
    for side in _sides(frame["ring"]):
        if side.length < 1:
            continue
        for h, thickness in ((.37, .28), (3.68, .21), (8.13, .26), (11.98, .42)):
            side.box(model, .5, .10, h, [side.length, thickness, .29], trim)
        count = max(1, round(side.length / 3.65))
        for index in range(count):
            u = (index + .5) / count
            width = min(side.length * .59, 1.42)
            _arch(surface, side, u, width, .9, 2.38, "#7b7166", .039)
            _window(surface, side, u, width, 4.49, 2.62)
            _window(surface, side, u, width, 8.96, 1.78)
            for low, high in ((4.49, 7.11), (8.96, 10.74)):
                surface.wall(side, u - width / side.length / 2, u + width / side.length / 2,
                             low, high, "#887d6e", .111)
    surface.finish(model)


RECIPES = {
    "traku_voke_chapel": traku_voke_chapel,
    "umiastowski_palace": umiastowski_palace,
    "seb_arena": seb_arena,
    "university_stadium": university_stadium,
    "tyzenhauz_hospital": tyzenhauz_hospital,
}
