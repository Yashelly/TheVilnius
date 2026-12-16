"""Mapped curved slab and adjoining five-storey frontage at the roundabout."""
from .landmark_next import _Surfaces, _sides, _glazing


def _shell(model, frame, floors):
    top = frame["height"]
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.5, top, "#b6a58e", "#616571")
    sides = _sides(frame["ring"])
    for side in sides:
        surface.wall(side, 0, 1, top-.38, top+.04, "#cec8b9", .07)
        if side.length < 2.4:
            continue
        _glazing(surface, side, 3.45, top-.53, floors-1, 3.1, .17, .05,
                 ("#486176", "#637788", "#8d9ba4"))
        _glazing(surface, side, .4, 3.37, 1, 2.8)
        if side.length < 6 or abs(side.nx)<.42:
            continue
        for level in range(1, floors):
            base = level*top/floors
            side.box(model, .48, .54, base+.06, [2.77,.16,1.22], "#bbb7ae")
            side.box(model, .48, 1.10, base+.56, [2.7,.91,.11], "#774d44")
            side.box(model, .48, 1.10, base+1.06, [2.74,.07,.12], "#413c39")
    surface.finish(model)
    return sides


def velga_tower(model, frame):
    _shell(model, frame, 14)
    for x, z in ((.1,-13), (-1,-5), (.7,5), (4.6,14)):
        model.box([x, frame["height"]+.61, z], [3.8,1.22,2.4], "#c8cbcb", yaw=.55)


def velga_wing(model, frame):
    sides = _shell(model, frame, 5)
    street = max(sides, key=lambda a:a.length*(a.nz-a.nx))
    if street.length < 27:
        raise ValueError("Check the Velga frontage against the mapped wing")
    street.box(model, .5, .15, 2.32, [street.length*.88,2.86,.34], "#3e505e")
    street.box(model, .5, .49, 3.82, [street.length*.92,.42,1.18], "#e1e0d9")
    street.box(model, .71, 1.4, 3.67, [6.8,.21,2.93], "#d9d8d1")
    for i in range(7):
        h = (7-i)*.16
        street.box(model, .71, .35+i*.38, h/2, [6.15,h,.4], "#c6c1b6")
    street.box(model, .34, 1.65, 1.01, [13,.2,3.54], "#aca295")
    street.box(model, .34, 3.34, 2.04, [13,.10,.10], "#6f4235")
    for i in range(9):
        street.box(model, .34+(i-4)*1.6/street.length, 3.34, 1.51, [.12,1.06,.12], "#6f4235")
