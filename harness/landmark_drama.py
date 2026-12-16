"""Vilnius National Drama Theatre's auditorium, Gediminas Avenue wing and entrance."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_next import _Side, _Surfaces, _sides


def _panelled(surface, ring, low, high, wall, rib, band, rib_spacing):
    """Walls with vertical panel ribs and a band at the top and bottom, so a blank mass reads as a facade."""
    surface.prism(ring, low, high, wall, "#5b5f62")
    for side in _sides(ring):
        if side.length < 3:
            continue
        ribs = max(1, round(side.length / rib_spacing))
        for i in range(1, ribs):
            surface.wall(side, i / ribs - .18 / side.length, i / ribs + .18 / side.length, max(low, 0), high - .9, rib, .05)
        surface.wall(side, 0, 1, high - .9, high, band, .07)
        surface.wall(side, 0, 1, max(low, 0), max(low, 0) + .6, band, .06)


def _parapet(surface, ring, level, color="#e6e4dc"):
    # The pale coping that outlines every roof in the orthophoto.
    for side in _sides(ring):
        surface.wall(side, 0, 1, level, level + .55, color, -.01)
        surface.wall(side, 0, 1, level, level + .55, color, -.35)


def drama_auditorium(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    height = frame["height"]
    low_top = height * .63
    _panelled(surface, ring, -1.5, low_top, "#d8d0c1", "#e4ddd0", "#efe9dd", 3.6)
    _parapet(surface, ring, low_top)
    # The upper stage and service mass is inset from the irregular perimeter.
    upper = Polygon(ring).buffer(-5.4, join_style="mitre")
    pieces = upper.geoms if upper.geom_type == "MultiPolygon" else [upper]
    lower_roof = Polygon(ring)
    for piece in pieces:
        if piece.area > 30:
            coords = list(piece.exterior.coords)
            _panelled(surface, coords, low_top, height, "#c9c1b2", "#d6cfc1", "#e9e3d6", 2.4)
            _parapet(surface, coords, height)
            lower_roof = lower_roof.difference(piece.buffer(1.0, join_style="mitre"))
    # A row of small square rooflights along the middle of the lower roof, as the orthophoto shows them.
    middle = Polygon(ring).buffer(-2.4, join_style="mitre").boundary
    inside = lower_roof.buffer(-.4)
    steps = int(middle.length // 4.2)
    for i in range(steps):
        point = middle.interpolate(i * 4.2 + 2.1)
        x, z = point.x, point.y
        if inside.contains(Polygon([(x - .65, z - .65), (x + .65, z - .65), (x + .65, z + .65), (x - .65, z + .65)])):
            surface.face("#dfe3e2", [(x - .65, low_top + .3, z - .65), (x + .65, low_top + .3, z - .65),
                                     (x + .65, low_top + .3, z + .65), (x - .65, low_top + .3, z + .65)])
    surface.finish(model)


def _muse(surface, model, front, fraction, stature, lean):
    # Three forward-leaning, hooded figures with broad folded skirts and gold masks.
    layers = [(0, .54, .38, 0), (1.3, .32, .25, .17),
              (2, .37, .25, .4), (2.43, .29, .22, .59), (2.65, .12, .13, .57)]
    vertices = []
    for high, radius, depth, out in layers:
        row = []
        for j in range(12):
            angle = j * pi / 6
            fold = 1.16 if j % 2 else .89
            x, z = front.at(fraction + (lean * high / 2.65 + fold * radius * cos(angle)) / front.length,
                            .55 + fold * depth * sin(angle) + out)
            row.append((x, 3.45 + high * stature, z))
        vertices.append(row)
    for lower, upper in zip(vertices, vertices[1:]):
        for j in range(12):
            k = (j + 1) % 12
            surface.face(("#39383d", "#514e52", "#444249")[j % 3],
                         [lower[j], lower[k], upper[k], upper[j]])
    x, z = front.at(fraction + lean / front.length, 1.33)
    model.sphere([x, 3.45 + 2.42 * stature, z], [.27, .38, .20], "#d6ae5e")
    for sign in (-1, 1):
        a = front.at(fraction + (lean + sign * .24) / front.length, .98)
        b = front.at(fraction + (lean + sign * .66) / front.length, .69)
        model.beam([a[0], 3.45 + 2.03 * stature, a[1]],
                   [b[0], 3.45 + 1.26 * stature, b[1]], .095, "#3d3d41")


def drama_entrance(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    surface.prism(ring, -1.4, 10.1, "#e1cba5", "#777470")
    for side in _sides(ring):
        bays = int(side.length / 2.0)
        if not bays:
            continue
        side.box(model, .5, .08, 3.27, [side.length, .25, .29], "#eee3cb")
        side.box(model, .5, .10, 6.69, [side.length, .21, .29], "#f1e4c9")
        side.box(model, .5, .09, 9.91, [side.length, .33, .39], "#ede2cd")
        for i in range(bays):
            pos = (i + .5) / bays
            for y, h in ((1.55, 2.83), (5.0, 1.95), (8.08, 1.64)):
                side.box(model, pos, .045, y, [1.12, h, .12], "#f6ead5")
                side.box(model, pos, .112, y, [.88, h-.21, .05], "#48565c")
            # Rounded tops above the upper windows.
            points = [side.at(pos + .56 * cos(j*pi/8) / side.length, .12) for j in range(9)]
            surface.face("#f4e3bf", [(x, 8.86 + .56*sin(j*pi/8), z) for j,(x,z) in enumerate(points)])
            points = [side.at(pos + .44 * cos(j*pi/8) / side.length, .14) for j in range(9)]
            surface.face("#48565c", [(x, 8.86 + .44*sin(j*pi/8), z) for j,(x,z) in enumerate(points)])

    anchors = frame["anchors"]
    front = _Side(anchors["west_jamb"], anchors["east_jamb"])
    front.box(model, .5, -4.1, 1.68, [front.length, 3.36, 8.2], "#526064")
    front.box(model, .5, 1.65, .04, [front.length, .14, 3.3], "#b9b7ac")
    for i in range(7):
        pos = (i+.5)/7
        front.box(model, pos, .035, 1.56, [front.length/7-.08, 2.83, .10], "#788790")
        front.box(model, pos, .098, .29, [front.length/7-.1, .14, .025], "#b0ae9c")
        front.box(model, pos, .098, 2.67, [front.length/7-.1, .23, .025], "#8f9996")
        front.box(model, i/7, .093, 1.55, [.055, 2.96, .09], "#aaa79c")
        front.box(model, pos, .10, 1.6, [.035, .46, .06], "#bcb9a9")
    front.box(model, .5, -.60, 3.27, [front.length, .32, 3.05], "#474349")
    # Undulating copper bands return around the three figures above the glass entrance.
    for band in range(3):
        for i in range(36):
            strip = []
            for t, edge in ((i/36,0), ((i+1)/36,0), ((i+1)/36,1), (i/36,1)):
                wave = .22*cos(t*8*pi) + .16*sin(t*14*pi)
                x,z = front.at(t, .57 + .25*sin(t*10*pi) + band*.08)
                strip.append((x, 3.38 + band*.32 + wave + edge*.38,z))
            surface.face(("#49474c","#545157","#413f45")[band],strip)
    for fraction, stature, lean in ((.37,.94,-.25),(.49,1.02,-.10),(.62,1.13,.20)):
        _muse(surface,model,front,fraction,stature,lean)
    surface.finish(model)
