"""Station hotel and culture centre by the Vilnia. Dimensions in local metres."""
from shapely.geometry import Polygon

from .landmark_next import _glazing, _sides, _Surfaces
from .landmark_museums import _pediment
from .residential import residential_roof


def panorama_station_hotel(model, frame):
    s = _Surfaces()
    top = frame["height"]
    sides = _sides(frame["ring"])
    front = max(sides, key=lambda a: a.length * a.nz)
    s.prism(frame["ring"], -1.5, top, "#824e43", "#615e5a")
    for wall in sides:
        if wall.length < 5:
            continue
        if wall.nz > .7:
            s.wall(wall, 0, 1, .2, 3.2, "#333b3d", .045)
            _glazing(s, wall, .27, 3.03, 1, 2.45, .035, .10, ("#436a6e", "#508487", "#5b9390"))
        else:
            _glazing(s, wall, .57, 2.95, 1, 3.5)
        if wall.length > 16:
            _glazing(s, wall, 3.34, top - .55, 6, 3.5, .095, .09,
                     ("#374b50", "#54656c", "#697b84", "#879293"))
            for level in range(1, 7):
                y = 3.34 + (level - 1) * (top - 3.89) / 6
                s.wall(wall, 0, 1, y + .30, y + .44, "#b7aaa0", .14)
        s.wall(wall, 0, 1, top - .24, top + .10, "#aba297", .03)
    front.box(model, .6, 1.21, 3.12, [12.5, .26, 2.85], "#46838a")
    for u in (-5.85, 5.85):
        front.box(model, .6 + u/front.length, 2.22, 1.5, [.14, 3, .14], "#425458")
    s.finish(model)


def national_culture_centre(model, frame):
    s = _Surfaces()
    site = Polygon(frame["ring"])
    # The connector is narrower than either parallel wing. Preserve both garden recesses.
    eaves = 8.45
    s.prism(frame["ring"], -1.3, eaves, "#dbbd8c", "#ac6149")
    residential_roof(model, site, eaves, frame["height"] - eaves, "#aa5641", gable=False)
    sides = _sides(frame["ring"])
    front = max(sides, key=lambda side: -side.nz * side.length)
    for side in sides:
        s.wall(side, 0, 1, eaves - .38, eaves, "#f2dfba", .06)
        if side.length < 3.5:
            continue
        s.wall(side, 0, 1, 4.12, 4.30, "#efd8b3", .06)
        count = round(side.length / 3.8)
        for i in range(count):
            at = (i + .5) / count
            for y in (2.12, 6.12):
                side.box(model, at, .05, y, [1.46, 2.16, .15], "#f2e3c9")
                side.box(model, at, .14, y, [1.19, 1.88, .07], "#526064")
                side.box(model, at, .19, y, [.07, 1.88, .07], "#ccc5b3")
    front.box(model, .5, .25, 1.65, [2.4, 3.3, .36], "#664f3c")
    _pediment(s, front, .5, 6.3, eaves, 1.25, "#eed7b2", .09)
    s.finish(model)
