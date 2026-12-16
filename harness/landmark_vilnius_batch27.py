"""Model the Teresa chapel, Lojoteka coach-house wing and airport departures hall."""

from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from .landmark_church_clubhouse import _cross
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_vilnius_teresa import _gable


def tuskulenai_teresa(model, frame):
    surface = _Surfaces()
    ivory, stone, tile = "#e3d8bf", "#b7ad94", "#8b503b"
    ring = frame["ring"]
    front = _Side(frame["anchors"]["portal_w"], frame["anchors"]["portal_e"])
    surface.prism(ring, -.55, 2.67, ivory, tile)
    _gable(surface, front, -.07, 1.07, .19, -3.64, 2.68, 3.9, tile, ivory)
    surface.wall(front, .28, .72, .24, 2.24, "#3d3026", .084)
    for position in (.19, .81):
        front.box(model, position, .13, 1.36, [.28, 2.2, .28], stone)
        front.box(model, position, .17, 2.43, [.46, .18, .41], ivory)
    front.box(model, .5, .15, 2.54, [front.length * .96, .19, .4], ivory)
    front.box(model, .5, .47, .12, [front.length * .90, .24, .93], stone)
    x, z = front.at(.5, -2.35)
    tower = [(x-.33, z-.32), (x+.33, z-.32), (x+.33, z+.32), (x-.33, z+.32)]
    surface.prism(tower, 3.69, 4.65, ivory, ivory)
    for side in _sides(tower):
        surface.wall(side, .25, .75, 4.02, 4.50, "#413931", .007)
    for a, b in zip(tower, tower[1:] + tower[:1]):
        surface.face(tile, [(a[0], 4.65, a[1]), (b[0], 4.65, b[1]), (x, 5.03, z)])
    _cross(model, x, z, 5.0, .61, front)
    surface.finish(model)


def lojoteka(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    dark, plaster, glass = "#3e4547", "#d0ccc1", "#617887"
    north = _Side(frame["anchors"]["court_w"], frame["anchors"]["court_e"])
    surface.prism(ring, -1.6, 5.45, plaster, dark)
    for eave, ridge in ((0, -5.8), (-11.9, -5.8)):
        points = [(*north.at(0, eave), 5.45), (*north.at(1, eave), 5.45),
                  (*north.at(1, ridge), 7.7), (*north.at(0, ridge), 7.7)]
        surface.face(dark, [(x, y, z) for x, z, y in points])
    for end in (0, 1):
        points = [(*north.at(end, 0), 5.45), (*north.at(end, -11.9), 5.45),
                  (*north.at(end, -5.8), 7.7)]
        surface.face(plaster, [(x, y, z) for x, z, y in points])
    _glazing(surface, north, .03, 3.63, 1, 2.1, edge=.08, offset=.075)
    _glazing(surface, north, 3.74, 5.35, 1, 1.65, edge=.07, offset=.07)
    north.box(model, .5, .093, 3.62, [north.length, .22, .18], dark)
    for fraction in (.15, .41, .66, .89):
        north.box(model, fraction, .11, 1.65, [.32, 3.3, .19], plaster)
    # Continuous skylight faces the church and is divided by dark metal ribs.
    for index in range(14):
        left, right = .05 + index * .064, .108 + index * .064
        points = [
            (*north.at(left, -1.32), 5.98),
            (*north.at(right, -1.32), 5.98),
            (*north.at(right, -4.58), 7.22),
            (*north.at(left, -4.58), 7.22),
        ]
        surface.face(glass, [(x, y, z) for x, z, y in points])
    surface.finish(model)


def airport_departures(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    xmin, zmin, xmax, zmax = outline.bounds
    ridge = (xmin + xmax) / 2
    silver, dark, roof = "#c2c6c7", "#383f44", "#b8bdbe"

    def height(x):
        return 12.6 - .067 * abs(x - ridge) + .022 * (x - ridge)

    for side in _sides(outline.exterior.coords):
        split = (ridge - side.a[0]) / side.dx if side.dx else -1
        bounds = [0, split, 1] if 0 < split < 1 else [0, 1]
        for start, end in zip(bounds, bounds[1:]):
            a, b = side.at(start), side.at(end)
            surface.face(silver, [(a[0], -2.4, a[1]), (b[0], -2.4, b[1]),
                                  (b[0], height(b[0]), b[1]), (a[0], height(a[0]), a[1])])
        if side.length > 10:
            _glazing(surface, side, .27, min(height(side.a[0]), height(side.b[0])) - 1.15,
                   2, 2.95, edge=.14, offset=.065,
                   palette=(dark, "#50636e", "#647a86", "#80949d"))

    def cover(polygon, color, raise_by=0):
        for triangle in constrained_delaunay_triangles(polygon).geoms:
            points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
            surface.face(color, [(x, height(x) + raise_by, z) for x, z in points])

    # The broad wing has two shallow planes and long, grouped photovoltaic strips.
    for a, b in ((xmin - 1, ridge), (ridge, xmax + 1)):
        cover(outline.intersection(box(a, zmin - 1, b, zmax + 1)), roof)
    panel = outline.buffer(-2.2)
    for col in range(8):
        x1 = xmin + 4 + col * (xmax - xmin - 8) / 8
        x2 = x1 + (xmax - xmin - 9) / 8 - 1.8
        for row in range(24):
            if row in {5, 6, 15, 16} or col in {3, 4}:
                continue
            z1 = zmin + 4 + row * (zmax - zmin - 8) / 24
            rack = panel.intersection(box(x1, z1, x2, z1 + 1.95))
            # Split the racks at the ridge as well, so panels stay on the roof planes.
            for a, b in ((xmin - 1, ridge), (ridge, xmax + 1)):
                cover(rack.intersection(box(a, zmin - 1, b, zmax + 1)), "#414f5d", .065)
    entrance = _Side(frame["anchors"]["entry_s"], frame["anchors"]["entry_n"])
    _glazing(surface, entrance, .06, 3.4, 1, 3.1, edge=.07, offset=.14,
             palette=("#3a515f", "#465d69", "#607682", "#77919e"))
    # Above the glazed ground floor the landside front is a field of tall dark glass fins between silver panels
    # (photographs of 2025-08-12 and 2026-06-01, Commons): narrow vertical strips, not storey bands.
    # The fins stop 0.3 m under the local shell top (the roof falls from 8.7 to 7.6 m along this front), so none
    # stands above the roof (Codex review 2026-12-16).
    fins = max(8, round(entrance.length / 1.7))
    for k in range(fins):
        t0 = (k + .32) / fins
        t1 = t0 + .36 / fins
        top = min(height(entrance.at(t0)[0]), height(entrance.at(t1)[0])) - .3
        if top > 4.5:
            surface.wall(entrance, t0, t1, 3.7, top, "#26343b", .16)
    # Projecting wing at the west entrance, tapered towards the drop-off.
    a, b = entrance.at(0), entrance.at(1)
    c, d = entrance.at(1, 6.7), entrance.at(0, 2.8)
    # Between the shell top and the wing's inner edge (9.0 m rising to 12.2 m) the front continues as a silver
    # screen, faced on both sides, so the wing never floats over the roof (Derived: the photographs show the wing
    # springing from the facade).
    steps = 12
    for k in range(steps):
        t0, t1 = k / steps, (k + 1) / steps
        p0, p1 = entrance.at(t0), entrance.at(t1)
        w0, w1 = 9.0 + 3.2 * t0, 9.0 + 3.2 * t1
        quad = [(p0[0], height(p0[0]), p0[1]), (p1[0], height(p1[0]), p1[1]), (p1[0], w1, p1[1]), (p0[0], w0, p0[1])]
        surface.face(silver, quad)
        surface.face(roof, quad[::-1])
    # The wing reads light from the approach (the white inclined plane of the photographs); dark soffit below.
    for color, lift in ((dark, 0), ("#e4e6e6", .33)):
        surface.face(color, [(a[0], 9.0 + lift, a[1]), (b[0], 12.2 + lift, b[1]),
                             (c[0], 12.3 + lift, c[1]), (d[0], 8.92 + lift, d[1])])
    model.beam([d[0], 9.1, d[1]], [c[0], 12.45, c[1]], .25, dark)
    surface.finish(model)


RECIPES = {
    "tuskulenai_teresa": tuskulenai_teresa,
    "lojoteka": lojoteka,
    "airport_departures": airport_departures,
}
