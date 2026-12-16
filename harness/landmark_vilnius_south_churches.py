"""Two churches in the neighbourhoods south of central Vilnius."""

from .landmark_church_clubhouse import _cap, _cross, _gable
from .landmark_next import _Side, _Surfaces, _sides


def _walls(frame, eave, color):
    surfaces = _Surfaces()
    surfaces.prism(frame["ring"], -1.4, eave, color, "#91867e")
    for wall in _sides(frame["ring"]):
        if wall.length < 4:
            continue
        count = round(wall.length / 3)
        for i in range(count):
            u = (i + .5) / count
            surfaces.wall(wall, u-.53/wall.length, u+.53/wall.length, 2.7, eave-1.6, "#485665", .05)
        surfaces.wall(wall, 0, 1, eave-.6, eave, "#f3e8cd", .13)
    return surfaces


def st_stephen(model, frame):
    s = _walls(frame, 10.3, "#e4d7bf")
    nave = _Side((-14.8, -3.8), (13, 3.5))
    transept = _Side((4.3, -7.7), (-.4, 10))
    for side, half, rise in ((nave, 5.65, 14.6), (transept, 4.7, 14.2)):
        _gable(s, side, 0, side.length, half, 10.3, rise, "#af5441")
        for at in (0, 1):
            x, z = side.at(at)
            _cross(model, x, z, rise, 1.55, side)
    for x, z, r in ((-14.9,-4,2.38), (-15.8,-.4,1.4), (-14,-7.2,1.4), (12.1,3.4,3.8)):
        model.cylinder([x,10.43,z], r, r, .34, "#e6dac4")
        model.cylinder([x,11.53,z], .12, r+.18, 1.9, "#a74f39")
    s.finish(model)


def intercession(model, frame):
    s = _walls(frame, 8.6, "#e6e2d6")
    nave = _Side((-13,4.7), (15.5,-5.7))
    _gable(s, nave, 0, nave.length, 6.85, 8.6, 12.1, "#bcc9cf")
    for x, z, y, radius in ((-12.4,4.6,17.8,3), (10.4,-3.8,13.3,1.3)):
        model.cylinder([x,(y+8)/2,z], radius, radius, y-8, "#e5e3dd", 8)
        for h in (y-3.6, y-.3):
            model.cylinder([x,h,z], radius+.23, radius+.23, .42, "#f8f2de", 8)
        if radius > 2:
            for wall in _sides([(x-2.8,z-2.8),(x+2.8,z-2.8),(x+2.8,z+2.8),(x-2.8,z+2.8)]):
                wall.box(model, .5, 0, y-1.95, [1.56, 2.25, .48], "#505754")
        profile = [(radius*r, y+radius*h) for r,h in
                   ((.72,0),(1,.4),(1.05,.72),(.91,1.02),(.4,1.42),(.04,1.85))]
        _cap(s, x, z, profile, "#bca15d", 16)
        _cross(model, x, z, profile[-1][1], radius*.75, nave)
    s.finish(model)
