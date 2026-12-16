"""The stepped Gedimino Avenue cooperative and two palace frontages."""

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon

from .landmark_manors import _cornice
from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Surfaces, _sides
from .landmark_palaces import _pitched


def cooperative(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(.22)
    pivot = tuple(frame["anchors"]["tower_corner"])
    # Above the street floors the terraces recede from the Gedimino–Jakšto corner.
    for index, scale in enumerate((1, 1, 1, .84, .70, .56, .48)):
        height = 4.1 + index * 3.65
        floor = affinity.scale(outline, xfact=scale, yfact=scale, origin=pivot)
        rounded = floor.buffer(-.85).buffer(.85, quad_segs=5)
        if index == 0:
            surface.prism(rounded.exterior.coords, -1.6, .86, "#685c52", "#67615a")
        glass = rounded.buffer(-.50)
        surface.prism(glass.exterior.coords, height - 3.25, height-.9, "#545852", "#645e59")
        surface.prism(rounded.exterior.coords, height-1.42, height+.45, "#9a8072", "#79736c")
        for side in _sides(glass.exterior.coords):
            if side.length > 4:
                bays = round(side.length / 2)
                for i in range(1, bays):
                    surface.wall(side, i/bays-.035/side.length, i/bays+.035/side.length,
                                 height-3.18, height-1.45, "#887d70", .03)
    top = affinity.scale(outline, xfact=.39, yfact=.39, origin=pivot)
    surface.prism(top.exterior.coords, 26.4, 29.8, "#9a8275", "#716b65")
    surface.finish(model)


def _palace(model, frame, library):
    surface = _Surfaces()
    ring = frame["ring"]
    anchors = frame["anchors"]
    plaster = "#d3b99e" if library else "#e4d7b4"
    roof = "#716969" if library else "#b67e63"
    eaves = 11.6 if library else 8.6
    surface.prism(ring, -1.25, eaves, plaster, roof)
    # Each roof range follows its own mapped axis around the court or street bend.
    for prefix in ("west", "centre", "east"):
        points = [anchors[f"{prefix}{i}"] for i in range(4)]
        _pitched(surface, Polygon(points), eaves, 2.45 if library else 2.0, roof)
    sides = _sides(Polygon(ring).simplify(.15).exterior.coords)
    front = min((side for side in sides if side.length > 8),
                key=lambda side: LineString([side.a, side.b]).distance(Point(anchors["front"])))
    for side in sides:
        if side.length < 2:
            continue
        _cornice(surface, side, eaves, "#e5d9c7")
        surface.wall(side, 0, 1, .12, .70, "#afa498", .04)
        bays = max(1, round(side.length / 3.6))
        for i in range(bays):
            at = (i+.5)/bays
            _window(surface, side, at, 1.32, 1.05, 2)
            _window(surface, side, at, 1.4, eaves-3.5, 2.32)
            if side == front and not library:
                _pediment(surface, side, at, 1.8, 3.22, .45, "#f1e7d4", .17)
    if library:
        for i in range(4):
            at = .5+(i-1.5)*.11
            x, z = front.at(at, 1.35)
            model.cylinder([x, eaves*.51, z], .34, .42, eaves-.98, "#e9dfcc")
        front.box(model, .5, .76, eaves-.28, [front.length*.51,.75,2.1], "#e1d4bc")
        for i in range(12):
            front.box(model, .29+i*.038, 1.64, eaves+.34, [.19,.66,.19], "#e6dac6")
        front.box(model,.5,1.64,eaves+.75,[front.length*.49,.16,.28],"#dfd2bd")
    else:
        _arch(surface, front, .52, 2.7, -.1, 2.65, "#544f46", .13)
        for shift in (-4.65,-2.05,2.05,4.65):
            x,z = front.at(.52+shift/front.length,.06)
            model.cylinder([x,4.2,z],.41,.48,7.7,"#f1e7d2")
        _pediment(surface, front, .52, 11.5, eaves-.15, 2.13, "#e9dfc9", .20)
    surface.finish(model)


def lopacinski_palace(model, frame):
    _palace(model, frame, library=False)


def tyszkiewicz_library(model, frame):
    _palace(model, frame, library=True)
