"""Model the modernist villa on Pamėnkalnio and apartment block on Tauro."""
from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_next import _Side, _Surfaces, _sides


def _casement(surfaces, wall, at, width, low, height, panes=2):
    half = width / (2 * wall.length)
    surfaces.wall(wall, at-half, at+half, low, low+height, "#dddcd5", .055)
    gap = .09 / wall.length
    for i in range(panes):
        a = at - half + i * 2 * half / panes
        b = a + 2 * half / panes
        surfaces.wall(wall, a+gap/2, b-gap/2, low+.09, low+height-.09, "#505e66", .075)


def pamenkalnis_villa(model, frame):
    surfaces = _Surfaces()
    ring, h = frame["ring"], frame["height"]
    outline = Polygon(ring).simplify(.22)
    front_edge = max(_sides(outline.exterior.coords), key=lambda side: side.length)
    # The registered envelope includes the projecting bay. Recess the main facade
    # inside it to leave the adjacent mapped footway and trees outside the shell.
    setback = 2.48
    front = _Side(front_edge.at(0, -setback), front_edge.at(1, -setback))
    cut = Polygon([front.at(-1), front.at(2), front.at(2, 20), front.at(-1, 20)])
    body = outline.difference(cut)
    surfaces.prism(body.exterior.coords, -2.2, .38, "#a29c90", "#aeaaa0")
    shoulder = Polygon([front.at(.66, 4), front.at(2, 4),
                        front.at(2, -40), front.at(.66, -40)])
    for part, roof in [(body.difference(shoulder), h), (body.intersection(shoulder), h-.90)]:
        surfaces.prism(part.exterior.coords, .38, roof, "#c8c3b4", "#827f76")
    for wall in _sides(body.exterior.coords):
        if wall.nx * front.nx + wall.nz * front.nz > .98 or wall.length < 3:
            continue
        bays = max(1, round(wall.length/4))
        for index in range(bays):
            for floor in range(2):
                _casement(surfaces, wall, (index+.5)/bays, 1.5, .82+floor*2.7, 1.65)
    # The Villa photograph shows the lower left shoulder, high curved bay and sheltered right porch.
    front.box(model, .16, .83, 3.08, [5.15,.22,2.1], "#97978c")
    front.box(model, .03, .87, 1.62, [.34,2.88,1.96], "#cec9ba")
    front.box(model, .10, 1.80, .72, [2.78,.97,.23], "#c9c4b8")
    front.box(model, .22, .09, 1.40, [1.35,2.14,.12], "#484841")
    front.box(model, .80, .58, 2.92, [5.7,5.25,1.4], "#c1baaa")
    front.box(model, .80, .61, 5.57, [5.85,.16,1.53], "#8d8a80")
    _casement(surfaces, _Side(front.at(.65,1.3), front.at(.95,1.3)), .50, 1.9, 1.13, 1.68)
    center = .50
    radius = 2.54
    bay = [front.at(center + radius*cos(i*pi/16)/front.length, radius*sin(i*pi/16))
           for i in range(17)]
    surfaces.prism(bay, .32, h+.88, "#d0cabd", "#8d8980")
    # Place the casements on the curved surface rather than on a flat tangent behind it.
    for index in (5,8,11):
        wall = _Side(bay[index+1],bay[index-1])
        _casement(surfaces, wall, .5, .81, h-1.10, 1.36, 1)
    wall = _Side(bay[10], bay[6])
    detail = _Side(wall.at(0,.15), wall.at(1,.15))
    _casement(surfaces, detail, .5, 1.67, .98, 1.67, 2)
    _casement(surfaces, front, .27, 1.03, h-1.70, .83, 1)
    surfaces.finish(model)


def professors_house(model, frame):
    surfaces = _Surfaces()
    ring, height = frame["ring"], frame["height"]
    walls = _sides(Polygon(ring).simplify(.22).exterior.coords)
    front = min(walls, key=lambda side: side.nx)
    surfaces.prism(ring, -2, .55, "#99978c", "#aca898")
    surfaces.prism(ring, .55, height, "#d5d3c7", "#878880")
    for wall in walls:
        wall.box(model, .5, .035, height-.025, [wall.length,.16,.17], "#9e9d90")
        if wall is front:
            continue
        count = max(2,round(wall.length/3.95))
        for i in range(count):
            for floor in range(4):
                _casement(surfaces, wall,(i+.5)/count, 1.48,.88+floor*height/4,1.66)
    for floor in range(4):
        base = floor * height / 4
        # The contrast between paired end windows and the upper horizontal bands
        # is visible in the heritage archive photograph of the street elevation.
        for at in (.065,.94):
            _casement(surfaces,front,at,1.37,base+.80,1.68)
        for i in range(6):
            at=.21+i*.113
            if floor:
                surfaces.wall(front, at-.06, at+.06,base+.72,base+2.55,"#a4a49a",.035)
            _casement(surfaces,front,at,2.04,base+.79,1.72)
        if floor:
            for at in (.25,.74):
                front.box(model,at,.63,base+.58,[3.19,.20,1.34],"#a4a196")
                front.box(model,at,1.24,base+1.12,[3.19,.89,.16],"#c0bbab")
                for sign in (-1,1):
                    front.box(model,at+sign*1.52/front.length,.63,base+1.12,[.15,.89,1.27],"#b8b5a9")
    surfaces.finish(model)
