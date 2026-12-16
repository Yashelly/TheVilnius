"""Public exteriors along the pilgrim route, Old Town and the Neris."""

from math import hypot

from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon

from .landmark_museums import _arch, _window
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_palaces import _pitched
from .landmark_vilnius_courtyard_churches import _hall


def calvary_second(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    wall, trim = "#e9e5d9", "#d0ccc0"
    ring = frame["ring"]
    s.prism(ring, -1.0, 0.62, "#aaa293", trim)
    s.prism(ring, 0.62, 3.65, wall, trim)
    _hall(s, front, 4.9, front.length, 3.70, 5.65, wall, "#a45d4d")
    for side in _sides(ring):
        s.wall(side, 0, 1, 3.49, 3.73, trim, 0.16)
    _arch(s, front, 0.5, 2.26, 0.05, 2.18, trim, 0.11)
    _arch(s, front, 0.5, 1.94, 0.05, 2.13, "#484139", 0.13)
    for i in range(-3, 4):
        front.box(model, 0.5 + 0.24 * i / front.length, 0.16, 1.38, [0.045, 2.52, 0.045], "#252824")
    x, z = front.at(0.5, -0.25)
    model.beam([x, 5.57, z], [x, 6.43, z], 0.034, "#545751")
    model.beam([x-0.21, 6.17, z], [x+0.21, 6.17, z], 0.034, "#545751")
    s.finish(model)


def faustina_house(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    front = _Side(a["left"], a["right"])
    wall, roof, trim = "#847670", "#81564a", "#ddd4c5"
    outline = Polygon(frame["ring"]).simplify(0.16)
    s.prism(frame["ring"], -0.85, 3.18, wall, roof)
    _pitched(s, outline, 3.18, 1.85, roof)
    _hall(s, front, 10.1, front.length, 3.72, 6.63, wall, roof)
    for side in _sides(frame["ring"]):
        if side.length > 3.5:
            count = max(1, round(side.length / 3.1))
            for i in range(count):
                _window(s, side, (i+0.5)/count, 1.10, 0.95, 1.56)
        s.wall(side, 0, 1, 0.04, 0.47, "#a49b92", 0.04)
    _window(s, front, 0.5, 1.22, 4.05, 1.14)
    for end in (0.03, 0.97):
        x, z = front.at(end, 0.09)
        u, v = front.at(0.5, 0.09)
        model.beam([x, 3.76, z], [u, 6.65, v], 0.082, trim, 4)
        x, z = front.at((end+0.5)/2, 0.09)
        model.beam([x, 4.21, z], [u, 5.69, v], 0.06, trim, 4)
    s.finish(model)


def arts_printing_house(model, frame):
    s = _Surfaces()
    poly = Polygon(frame["ring"], frame.get("courtyards", [])).simplify(0.15)
    s.prism(poly.exterior.coords, -0.9, 8.6, "#e1d7bc", "#a25e45")
    # Successive roof contours follow the narrow courtyard wings through their turns.
    roof = poly
    for setback in (1.3, 2.8, 4.4, 6.0):
        inner = poly.buffer(-setback, join_style="mitre")
        for tri in constrained_delaunay_triangles(roof.difference(inner)).geoms:
            s.face("#a25840", [(x, 8.6 + min(3.0, poly.boundary.distance(Point(x, z))*0.5), z)
                               for x, z in list(tri.exterior.coords)[:3]])
        roof = inner
        if roof.is_empty:
            break
    for tri in constrained_delaunay_triangles(roof).geoms:
        s.face("#a25840", [(x, 11.6, z) for x, z in list(tri.exterior.coords)[:3]])
    for side in _sides(poly.exterior.coords):
        if side.length < 3.4:
            continue
        bays = max(1, round(side.length/3.6))
        for i in range(bays):
            for low in (0.86, 3.52, 6.30):
                _window(s, side, (i+0.5)/bays, 1.56, low, 1.70)
        s.wall(side, 0, 1, 8.33, 8.6, "#d4c9ae", 0.1)
    s.finish(model)


def printing_link(model, frame):
    s = _Surfaces()
    s.prism(frame["ring"], 3.45, 5.94, "#aaba70", "#716f64")
    for side in _sides(frame["ring"]):
        if side.length > 3:
            for i in range(3):
                s.wall(side, (i+.12)/3, (i+.88)/3, 3.94, 5.47, "#526567", 0.035)
    s.finish(model)


def gimbutiene_bridge(model, frame):
    """Continuous deck and shallow laminated timber arch below, bank to bank."""
    a = frame["anchors"]
    span = _Side(a["west"], a["east"])
    half_width = hypot(a["edge"][0]-a["east"][0], a["edge"][1]-a["east"][1])
    s = _Surfaces()

    def point(t, across, y):
        x, z = span.at(t, across)
        return [x, y, z]

    def deck(v):
        return 0.58 * 4*v*(1-v)

    def arch(v):
        return -5.3 + 4*v*(1-v)*5.05

    for j in range(24):
        t, u = j/24, (j+1)/24
        s.face("#a79d88", [point(t, -half_width, deck(t)), point(u, -half_width, deck(u)),
                             point(u, half_width, deck(u)), point(t, half_width, deck(t))])
        for edge in (-half_width, half_width):
            s.face("#bd9668", [point(t, edge, deck(t)), point(u, edge, deck(u)),
                                point(u, edge, deck(u)-0.58), point(t, edge, deck(t)-0.58)])
            model.beam(point(t, edge, deck(t)+1.2), point(u, edge, deck(u)+1.2), 0.08, "#8d8472")
            for k in range(3):
                v = t+(u-t)*k/3
                model.beam(point(v, edge, deck(v)), point(v, edge, deck(v)+1.2), 0.045, "#847c6a")
            model.beam(point(t, edge*0.88, arch(t)), point(u, edge*0.88, arch(u)), 0.60, "#a57950", 8)
            if j%2==0:
                model.beam(point(t, edge*.88, arch(t)), point(t, edge*.88, deck(t)), .17, "#9d805e")
    s.finish(model)
