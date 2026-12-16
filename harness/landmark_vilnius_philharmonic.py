"""Reconstruct the Philharmonic, the Naujoji Vilnia church and Vilnius Outlet."""

from math import pi, sin

from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import LineString, Point, Polygon

from .landmark_museums import _arch
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def _gable(surface, outline, ridge, eave, rise, roof, wall):
    offsets = [(x - ridge.a[0]) * ridge.nx + (z - ridge.a[1]) * ridge.nz
               for x, z in outline.exterior.coords]
    reach = max(abs(offset) for offset in offsets)

    def level(x, z):
        offset = (x - ridge.a[0]) * ridge.nx + (z - ridge.a[1]) * ridge.nz
        return eave + rise * max(0, 1 - abs(offset) / reach)

    for sign in (-1, 1):
        half = Polygon([ridge.at(-2), ridge.at(3), ridge.at(3, reach * sign * 2),
                        ridge.at(-2, reach * sign * 2)])
        for tri in constrained_delaunay_triangles(outline.intersection(half)).geoms:
            surface.face(roof, [(x, level(x, z), z) for x, z in list(tri.exterior.coords)[:3]])
    for side in _sides(outline.exterior.coords):
        # Split gable infill wherever the ridge crosses an end wall.
        split = LineString([side.a, side.b]).intersection(LineString([ridge.at(-2), ridge.at(3)]))
        segments = [(side.a, side.b)]
        if isinstance(split, Point) and not split.is_empty:
            cross = (split.x, split.y)
            segments = [(side.a, cross), (cross, side.b)]
        for a, b in segments:
            surface.face(wall, [(a[0], eave, a[1]), (b[0], eave, b[1]),
                                (b[0], level(*b), b[1]), (a[0], level(*a), a[1])])


def naujoji_orthodox(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    walls, band, roof = "#ad784b", "#c49766", "#416b51"
    outline = Polygon(frame["ring"])
    nave = outline.intersection(Polygon([a[f"nave{i}"] for i in range(4)]))
    porch = outline.intersection(Polygon([a[f"porch{i}"] for i in range(4)]))
    apse = outline.difference(nave.union(porch))
    surface.prism(nave.exterior.coords, -.8, 4.65, walls, roof)
    surface.prism(porch.exterior.coords, -.8, 3.65, walls, roof)
    for part in get_parts(apse):
        if part.area > .08:
            surface.prism(part.exterior.coords, -.8, 3.8, walls, roof)
            _pitched(surface, part, 3.8, 1.15, roof)
    axis = _Side(a["entry"], a["altar"])
    _gable(surface, nave, axis, 4.65, 2.15, roof, walls)
    _gable(surface, porch, axis, 3.65, 1.28, roof, walls)
    for side in _sides(outline.exterior.coords):
        surface.wall(side, 0, 1, -.4, .35, "#8d928a", .04)
        for low in (.9, 3.0):
            surface.wall(side, 0, 1, low, low + .14, band, .055)
        for i in range(1, 11):
            low = .36 + i * .235
            surface.wall(side, 0, 1, low, low + .028, "#795b42", .022)
        if side.length > 10:
            for fraction in (.18, .39, .6, .81):
                half = .51 / side.length
                surface.wall(side, fraction-half, fraction+half, 1.08, 3.37, "#e5ded0", .09)
                surface.wall(side, fraction-half*.72, fraction+half*.72, 1.21, 3.24, "#656e67", .12)
                surface.wall(side, fraction-.055/side.length, fraction+.055/side.length,
                             1.17, 3.28, "#ddd9ce", .14)
    x, z = a["tower"]
    for floor, radius, length, color in ((7.45, 1.49, 2.74, walls),
                                         (8.85, 1.61, .22, roof),
                                         (9.64, 1.34, 1.45, walls)):
        model.cylinder([x, floor, z], radius, radius, length, color, 8)
    crown = [(10.29, 1.35), (10.62, 1.53), (11.03, 1.42), (11.40, 1.06),
             (11.69, .46), (11.85, .12)]
    for (low, bottom), (high, top) in zip(crown, crown[1:]):
        model.cylinder([x, (low+high)/2, z], top, bottom, high-low, roof, 12)
    model.beam([x, 11.83, z], [x, 13.05, z], .055, "#73684a")
    for low, length, tilt in ((12.74, .38, 0), (12.50, .72, 0), (12.22, .45, .16)):
        left, right = axis.at(0, -length/2), axis.at(0, length/2)
        model.beam([x + left[0] - axis.a[0], low - tilt, z + left[1] - axis.a[1]],
                   [x + right[0] - axis.a[0], low + tilt, z + right[1] - axis.a[1]],
                   .045, "#73684a")
    door = min(_sides(outline.exterior.coords),
               key=lambda side: LineString([side.a, side.b]).distance(Point(a["entry"])))
    surface.wall(door, .15, .85, .42, 2.92, "#553a2d", .085)
    for i in range(3):
        door.box(model, .5, .26 + i * .26, .4 - i * .13, [3, .15, .48], "#8d7560")
    surface.finish(model)


def philharmonic(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    a = frame["anchors"]
    plaster, molding, tile = "#d8c6a9", "#eee1ca", "#a46d58"
    eave = 16.4
    surface.prism(outline.exterior.coords, -1.2, eave, plaster, tile)
    for name in ("hall", "rear", "north", "south", "foyer"):
        survey = Polygon([a[f"{name}{i}"] for i in range(4)])
        for part in get_parts(outline.intersection(survey)):
            if part.area > 1:
                _pitched(surface, part, eave + .025, 3.5 if name == "hall" else 2.6, tile)

    front = Point(a["front"])
    for side in _sides(outline.exterior.coords):
        if side.length < 2:
            continue
        facing_street = LineString([side.a, side.b]).distance(front) < 23 and side.nx > .2
        for low in (.45, 4.3, 8.25, 12.35, 15.92, 16.23):
            surface.wall(side, 0, 1, low, low + .17, molding, .32 if facing_street else .085)
        if not facing_street:
            _glazing(surface, side, .8, 15.9, 4, 3.1, edge=.25, offset=.06)
            continue
        bays = max(1, round(side.length / 2.8))
        for band in range(6):
            low = .66 + band * .55
            surface.wall(side, 0, 1, low, low + .08, "#ae9e85", .035)
        for i in range(bays):
            fraction = (i + .5) / bays
            ground_arch = side.length > 16 and i == round(bays * .22)
            for low, spring, width in ((.95, 2.87, 1.5), (4.92, 6.7, 1.46),
                                       (8.81, 10.64, 1.51), (12.85, 14.15, 1.25)):
                if ground_arch and low < 1:
                    width, low, spring = 2.38, .06, 3.05
                _arch(surface, side, fraction, width, low, spring, molding, .12)
                _arch(surface, side, fraction, width-.29, low+.15, spring-.12, "#596568", .15)
                side.box(model, fraction, .15, low-.06, [width+.24,.13,.26], "#c6b499")
            start = i / bays
            surface.wall(side, start, start + min(.19/side.length, .45/bays), 4.4, eave,
                         molding, .19)
        if side.length > 9:
            half = min(.43, 6.3 / side.length)
            left = side.at(.5-half, .77)
            right = side.at(.5+half, .77)
            apex = side.at(.5, .77)
            peak = eave + (2.05 if side.length > 16 else 1.6)
            triangle = [(left[0], eave, left[1]), (right[0], eave, right[1]), (apex[0], peak, apex[1])]
            surface.face(molding, triangle)
            for p, q in zip(triangle, triangle[1:] + triangle[:1]):
                model.beam(p, q, .21, "#e5d6b9")
            back = side.at(.5, -2.0)
            for p in (triangle[0], triangle[1]):
                surface.face(tile, [p, triangle[2], (back[0], peak - .35, back[1])])
            side.box(model, .5, .45, eave - .09,
                     [2 * half * side.length + .62, .28, 1.13], molding)
    # The short dark crest crowns the recessed central facade.
    facade = _Side(a["main_s"], a["main_n"])
    facade.box(model, .5, -3.65, 17.12, [facade.length*.50,1.52,2.7], "#887c70")
    for index in range(10):
        start = .25 + .05 * index
        end = start + .05
        low = 17.85
        h0 = low + 1.42 * sin(pi * index / 10)
        h1 = low + 1.42 * sin(pi * (index+1) / 10)
        p, q = facade.at(start, -2.3), facade.at(end, -2.3)
        r, t = facade.at(start, -5.0), facade.at(end, -5.0)
        surface.face("#777571", [(p[0],low,p[1]),(q[0],low,q[1]),(q[0],h1,q[1]),(p[0],h0,p[1])])
        surface.face("#777571", [(p[0],h0,p[1]),(q[0],h1,q[1]),(t[0],h1,t[1]),(r[0],h0,r[1])])
    for f in (.35, .65):
        facade.box(model, f, -2.7, 18.25, [1.1, 2.6, 2.7], "#ac8170")
    surface.finish(model)


def vilnius_outlet(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    outline = Polygon(frame["ring"])
    top = 27.3
    surface.prism(frame["ring"], -3, top, "#c2c3bd", "#505654")
    for side in _sides(frame["ring"]):
        public_front = side.nx > .4
        surface.wall(side, 0, 1, -.4, 4.1, "#777c78", .05)
        for base in (9.8, 13.6, 17.4):
            surface.wall(side, 0, 1, base, base+2.9, "#456572", .07)
        if public_front:
            _glazing(surface, side, 6.3, 21, 3, 3.85, edge=.035, offset=.12)
            surface.wall(side, 0, 1, 19.9, 24.7, "#d7d8d0", .2)
        for bay in range(1, round(side.length / 4.25)):
            fraction = bay / round(side.length / 4.25)
            surface.wall(side, fraction, fraction+.08/side.length, 20, top,
                         "#747b78", .22 if public_front else .085)
    # Raised plant rooms, PV fields and the row of sculpted rooflights.
    axis = _Side(a["roof_n"], a["roof_s"])
    for fraction, offset, length, width, height in ((.25,-14,44,31,2.4),
                                                   (.34,43,24,24,2.75),
                                                   (.72,13,22,10,1.3)):
        axis.box(model, fraction, offset, top+height/2, [length,height,width], "#626967")
    inset = outline.buffer(-2.2)
    for f0, f1, o0, o1, level in ((.04,.18,-29,13,0), (.19,.33,-26,5,2.45),
                                  (.39,.45,-41,18,0), (.46,.82,-43,3,0),
                                  (.86,.96,-50,21,0)):
        for i in range(round(axis.length * (f1-f0) / 4)):
            f = f0 + (i+.5) * 4 / axis.length
            for j in range(round((o1-o0) / 4)):
                offset = o0 + (j+.5) * 4
                x, z = axis.at(f, offset)
                if inset.covers(Point(x, z)):
                    axis.box(model, f, offset, top+level+.10, [3.4,.15,3.55], "#323e49")
    for fraction in (.54, .571, .604, .648, .706, .728, .78):
        offset = 32
        for i in range(9):
            def curve(j, along):
                x, z = axis.at(fraction + along/axis.length, offset + (j/9-.5)*12)
                return (x, top+.35 + 1.75*sin(pi*j/9), z)
            surface.face("#e4e6db", [curve(i,-2.05), curve(i+1,-2.05),
                                      curve(i+1,2.05), curve(i,2.05)])
            model.beam(curve(i,-2.05), curve(i+1,-2.05), .055, "#a9b5b2")
    # The east entrance is seen from the parking deck.
    entrance = _Side(a["entry_n"], a["entry_s"])
    surface.wall(entrance, 0, 1, 6, 20, "#294858", .34)
    for i in range(24):
        u = i/24
        surface.wall(entrance, u+.001, u+.040, 6.1, 12.6, "#437891" if i%4 else "#33667f", .41)
        surface.wall(entrance, u+.001, u+.040, 13, 19.8, "#336a83" if i%3 else "#477c90", .41)
        entrance.box(model, u, .52, 13, [.12, 14, .21], "#293f4d")
    for f in (.15, .81):
        entrance.box(model, f, .63, 8.44, [8, 4.86, .48], "#25424b")
        entrance.box(model, f, .85, 10.91, [8.6, .28, 1.49], "#d9dcd5")
        for d in (-2.8, 0, 2.8):
            entrance.box(model, f+d/entrance.length, .92, 8.4, [.12, 4.7, .14], "#99b2b4")
    entrance.box(model, .5, 2.2, 20.25, [entrance.length, .65, 5.2], "#e4e4db")
    for i in range(7):
        a0, a1 = entrance.at((i+.5)/7, .35), entrance.at((i+.5)/7, 4.68)
        model.beam([a0[0], 24.7, a0[1]], [a1[0], 20.5, a1[1]], .082, "#c2ccc9", 5)
    for f in (.06, .94):
        entrance.box(model, f, 3.8, 13.2, [.52,13.2,.52], "#d3d5ce")
    surface.finish(model)


def vilnius_outlet_parking(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    concrete, finish = "#b9b9af", "#858881"
    deck = 5.85
    surface.prism(frame["ring"], deck-.40, deck, concrete, finish)
    for wall in _sides(frame["ring"]):
        surface.wall(wall, 0, 1, deck, deck+.72, concrete)
        if wall.length < 5:
            continue
        bays = max(1, round(wall.length / 6))
        for i in range(bays):
            wall.box(model, (i+.5) / bays, -.25, 2.50, [.48,5.75,.48], concrete)
    a = frame["anchors"]
    # Repeated shallow vaults over the west side of the upper deck.
    cover = _Side(a["cover_n"], a["cover_s"])
    for i in range(4):
        for j in range(8):
            def vault(step, offset):
                x, z = cover.at(i/4 + step/32, offset)
                return [x, deck+4.4+1.4*sin(pi*step/8), z]
            surface.face("#426fa1" if j < 4 else "#345a83",
                         [vault(j,-10), vault(j,10), vault(j+1,10), vault(j+1,-10)])
            for edge in (-10, 10):
                model.beam(vault(j,edge), vault(j+1,edge), .09, "#b0bdc4", 5)
    for i in range(5):
        for edge in (-9.8, 9.8):
            cover.box(model, i/4, edge, deck+2.2, [.32,4.4,.32], "#727e88")
        cover.box(model, i/4, 0, deck+4.38, [.29,.25,20.2], "#afbec4")
    drive = _Side(a["parking_n"], a["parking_s"])
    for row in (-18, -12, 4, 10, 25, 31):
        for i in range(29):
            start = drive.at(.04 + i*2.7/drive.length, row)
            end = drive.at(.04 + i*2.7/drive.length, row+4.4)
            if outline.covers(LineString([start, end])):
                model.beam([start[0],deck+.025,start[1]], [end[0],deck+.025,end[1]],
                           .055, "#e7e6db", 4)
    for i in range(3):
        drive.box(model, .20 + i*.27, 24, deck+.55, [2.4,1.10,3.8], "#acafa9")
    surface.finish(model)


RECIPES = {
    "naujoji_orthodox": naujoji_orthodox,
    "philharmonic": philharmonic,
    "vilnius_outlet": vilnius_outlet,
    "vilnius_outlet_parking": vilnius_outlet_parking,
}
