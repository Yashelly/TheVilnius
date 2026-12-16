"""Compact belfry, chapel and industrial cross-wing. Coordinates in the local, south-positive building frame."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_vilnius_courtyard_churches import _hall


def _shell(frame, low, high):
    ring = frame["ring"]
    if not low <= Polygon(ring).area <= high:
        raise ValueError(f"Check the mapped footprint for {frame['id']}")
    return ring


def gable_belfry(model, frame):
    ring = _shell(frame, 240, 360)
    s = _Surfaces()
    plaster, trim, tile, timber = "#e7e2d6", "#faf3e1", "#a94e37", "#51403b"
    # The north edge is split at the ridge. Keep both ends of that edge.
    a = frame["anchors"]
    front = _Side(a["west"], a["east"])
    if not 11 < front.length < 13:
        raise ValueError("Check the nave width")
    nave = _hall(s, front, 17.25, front.length, 8.2, 11.6, plaster, tile)
    # Cut the tall hall out of the lower mapped wings to avoid coincident facades.
    wings = Polygon(ring).difference(Polygon(nave))
    for wing in getattr(wings, "geoms", (wings,)):
        if wing.area > 1:
            s.prism(list(wing.exterior.coords), -1.2, 5.3, plaster, "#695f59")
    _arch(s, front, .5, 1.95, -.2, 2.45, timber, .08)
    _arch(s, front, .5, 1.55, 4.3, 6.15, "#4b5450", .09)
    _arch(s, front, .5, 1.62, 8.7, 8.83, "#675e55", .10)
    for side in _sides(nave):
        side.box(model, .5, .04, 8.02, [side.length + .32, .36, .34], trim)
        if side.length > 15:
            for u in (.16, .38, .60, .82):
                side.box(model, u, .05, 5.69, [1.71, 2.58, .12], trim)
                side.box(model, u, .13, 5.69, [1.46, 2.32, .08], "#536062")
                side.box(model, u, .19, 5.69, [.08, 2.32, .06], trim)
                side.box(model, u, .19, 5.69, [1.46, .09, .06], trim)
    # A pale belfry and shorter dark lantern, both square in plan.
    box = [front.at(.30, -.15), front.at(.70, -.15),
           front.at(.70, -5.0), front.at(.30, -5.0)]
    s.prism(box, 9.0, 16.9, plaster, trim)
    for side in _sides(box):
        _arch(s, side, .5, 1.29, 12.35, 15.18, "#382f2a", .06)
        for u in (.11, .89):
            side.box(model, u, .07, 13.75, [.38, 5.95, .19], trim)
    for y, width, h, color in [(16.9, 5.35, .39, trim), (18.71, 3.68, 3.32, timber),
                                (19.9, 3.9, .18, "#362c2b"), (20.48, 4.24, .26, "#382f30")]:
        front.box(model, .5, -2.57, y, [width, h, width], color)
    x, z = front.at(.5, -2.57)
    model.cylinder([x, 21.11, z], .52, 2.98, 1.06, "#453b39", 4, front.yaw + pi/4)
    _cross(model, x, z, 21.56, 1.74, front)
    x, z = front.at(.5, -16.3)
    _cap(s, x, z, [(.46, 11.1), (.48, 12.4), (.08, 13.4)], timber, 8)
    _cross(model, x, z, 13.32, .97, front)
    s.finish(model)


def scalloped_chapel(model, frame):
    ring = _shell(frame, 50, 67)
    s = _Surfaces()
    cream, trim, dark, metal = "#ecd7ae", "#fff1ce", "#574237", "#627368"
    s.prism(ring, -1.25, .48, "#887665", "#86715b")
    s.prism(ring, .46, 5.65, cream, metal)
    front = _Side(frame["anchors"]["east"], frame["anchors"]["west"])
    _arch(s, front, .5, 2.06, .35, 2.54, trim, .08)
    _arch(s, front, .5, 1.72, .43, 2.54, dark, .11)
    for u in (.12, .88):
        _arch(s, front, u, .72, 1.06, 4.12, trim, .06)
        _arch(s, front, u, .38, 1.24, 4.12, dark, .1)
    for u in (.035, .23, .77, .965):
        front.box(model, u, .09, 2.98, [.22, 4.85, .21], trim)
        front.box(model, u, .09, 5.19, [.36, .22, .30], trim)
    _arch(s, front, .5, 1.48, 3.72, 4.52, trim, .09)
    _arch(s, front, .5, 1.12, 3.91, 4.52, "#413a34", .11)
    for side in _sides(ring):
        if side.length > 6:
            for u in (.2, .5, .8):
                _arch(s, side, u, .91, 1.02, 4.11, trim, .04)
                _arch(s, side, u, .55, 1.13, 4.11, "#514640", .08)
        for y in (.63, 5.42):
            side.box(model, .5, .06, y, [side.length, .18, .24], trim)
    for i in range(12):
        theta = i*pi/6
        x, z = 3.5*cos(theta), 3.5*sin(theta)
        dx, dz = -.96*sin(theta), .96*cos(theta)
        face = _Side((x-dx, z-dz), (x+dx, z+dz))
        _arch(s, face, .5, 1.88, 5.39, 5.88, trim, .04)
        _arch(s, face, .5, 1.28, 5.62, 5.88, "#ceb78d", .09)
        _arch(s, face, .5, .82, 5.66, 5.89, cream, .12)
    _cap(s, 0, 0, [(3.68, 5.57), (3.15, 6.22), (1.17, 7.61)], metal, 16)
    model.cylinder([0, 8.03, 0], 1.04, 1.04, 1.1, cream, 12)
    for i in range(8):
        t = i*pi/4
        model.box([1.04*cos(t), 8.07, 1.04*sin(t)], [.28, .76, .11], dark, -t+pi/2)
    _cap(s, 0, 0, [(1.02, 8.52), (1.31, 8.94), (1.39, 9.5), (1.15, 10.02),
                   (.47, 10.6), (.09, 11.18)], "#52695e", 16)
    _cross(model, 0, 0, 11.1, 1.23, front)
    s.finish(model)


def factory_cross_wing(model, frame):
    ring = _shell(frame, 2700, 3150)
    s = _Surfaces()
    # Full industrial bar and projecting cross-wing, with the market court left open.
    top = frame["height"]
    s.prism(ring, -1, top, "#a7856c", "#655f57")
    for side in _sides(ring):
        if side.length < 7:
            continue
        _glazing(s, side, .18, 4.0, 1, 3.5, .055, .05)
        _glazing(s, side, 4.05, top-.35, 2, 2.75, .19, .05)
        side.box(model, .5, .1, 4.12, [side.length, .26, .37], "#5c514b")
        side.box(model, .5, .06, top, [side.length+.1, .48, .24], "#997359")
    a = frame["anchors"]
    end = _Side(a["east"], a["west"])
    if not 16 < end.length < 18:
        raise ValueError("Check the factory cross-wing")
    rust = "#924d32"
    end.box(model, .5, -26.6, top+1.52, [17.36, 3.12, 53.55], rust)
    end.box(model, .5, -26.6, top+3.1, [16.82, .18, 53.05], "#484440")
    for u in (.22, .78):
        end.box(model, u, -26.6, top+3.28, [3.65, .21, 32], "#767773")
    for v in (-8.05, -45):
        end.box(model, .5, v, top+3.78, [5.5, 1.28, 5.8], "#8f8980")
    end.box(model, .5, .22, top*.62, [16.82, top*.81, .21], "#564139")
    for i in range(16):
        end.box(model, (i+.5)/16, .43, top*.72, [.41, top*.99, .42], rust)
    for u in (.02, .98):
        end.box(model, u, .2, top*.61, [.72, top*1.23, .62], rust)
    s.finish(model)
