"""Trakų Vokė. Local axes in metres, z points south along the long façade."""

from shapely.geometry import Polygon, box

from .landmark_museums import _window
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_palaces import _pitched


def voke_palace(model, frame):
    surface = _Surfaces()
    ivory, stucco, base = "#f3e8cd", "#d9b677", "#b8ab9e"
    slate, glass = "#646272", "#464e57"
    plan = Polygon(frame["ring"])
    # The semicircular bays face the park. Keep the west recess in shadow.
    surface.prism(frame["ring"], -1.7, 1.05, base, base)
    for lower, upper in ((-32, -15.1), (15.1, 32), (-15.1, 15.1)):
        outline = plan.intersection(box(-16, lower, 19, upper))
        middle = lower < 0 < upper
        cornice = 8.15 if middle else 6.7
        ring = list(outline.exterior.coords)
        surface.prism(ring, 1.05, cornice, stucco, slate)
        for side in _sides(ring):
            if abs(side.dz) < .001 and abs(abs(side.a[1]) - 15.1) < .001:
                continue
            surface.wall(side, 0, 1, 1.03, 1.32, ivory, .04)
            surface.wall(side, 0, 1, cornice - .46, cornice, ivory, .12)
            if side.length < 2:
                if side.a[0] > 9:
                    surface.wall(side, .14, .86, 2, 5, glass, .04)
                continue
            if middle and side.a[0] < -12 and side.b[0] < -12:
                continue
            bays = max(1, round(side.length / 3.75))
            for i in range(bays):
                _window(surface, side, (i + .5) / bays, 1.18, 1.89, 3.02)
                if middle:
                    surface.wall(side, (i + .34) / bays, (i + .66) / bays, 5.86, 6.82, glass, .05)
        _pitched(surface, outline, cornice, 2.45 if middle else 2.1, slate)

    front = _Side((-12.83, 11.3), (-12.83, -11.3))
    for sign in (-1, 1):
        for z in (5.8, 9.0):
            _window(surface, front, .5 - sign * z / 22.6, 1.42, 2, 3.52)
    surface.wall(front, .315, .685, 1, 7.18, "#776856", .18)
    surface.wall(front, .446, .554, 1, 5.22, glass, .24)
    for z in (-4.2, -1.48, 1.48, 4.2):
        model.cylinder([-13.12, 4.16, z], .32, .4, 5.84, ivory, sides=12)
        for y in (1.32, 7.05):
            model.box([-13.12, y, z], [.96, .44, .96], ivory)
    model.box([-13.03, 7.59, 0], [1.32, .76, 9.9], ivory)
    for i in range(5):
        model.box([-13.35 - .42 * i, 1.1 - i * .235, 0], [1.11, .26, 10.1], base)

    # Low belvedere with a separate hipped cap above the central roof.
    tower = box(-9.85, -4.04, -1.84, 4.04)
    ring = list(tower.exterior.coords)
    surface.prism(ring, 8.22, 12.35, stucco, slate)
    for side in _sides(ring):
        surface.wall(side, 0, 1, 12, 12.42, ivory, .15)
        for f in (.22, .5, .78):
            _window(surface, side, f, .98, 10.66, 1.03)
    _pitched(surface, tower, 12.4, 1.45, "#555462")
    for x in (-5.8, 4.85):
        for z in (-16.45, 16.45):
            model.box([x, 8.42, z], [.86, 2.4, .87], ivory)
            model.box([x, 9.65, z], [1.06, .23, 1.03], base)
    surface.finish(model)
