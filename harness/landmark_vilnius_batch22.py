"""Source-led landmark models for Viršuliškės, Žvėrynas and the Town Hall square."""

from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import Point, Polygon

from .landmark_museums import _arch, _window
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def matulaitis_church(model, frame):
    surface = _Surfaces()
    anchors = frame["anchors"]
    pale = "#d5d0c0"
    concrete = "#a9a69a"
    dark = "#444b50"
    surface.prism(frame["ring"], -1.6, 4.1, pale, dark)
    north = _Side(anchors["north_west"], anchors["north_east"])

    def section(at, offset, level):
        x, z = north.at(at, offset)
        return x, level, z

    # Two folds of the north roof, a narrow crown, and the tall south window wall.
    profile = [(0.3, 4.15), (-2.35, 7.0), (-3.95, 10.1), (-5.85, 10.9),
               (-7.35, 13.95), (-9.45, 18.4), (-11.6, 18.65),
               (-19.5, 17.65), (-19.5, 4.1)]
    roof_palette = (dark, "#596468", dark, "#586368", dark, "#41474b", "#4b5155", pale)
    end_start, end_stop = 0.02, 0.98
    for i, (start, end) in enumerate(zip(profile, profile[1:])):
        surface.face(roof_palette[i], [section(end_start, *start), section(end_stop, *start),
                                       section(end_stop, *end), section(end_start, *end)])
    for at in (end_start, end_stop):
        # The lower low-rise volume closes the end under this sloping nave.
        for start, end in zip(profile, profile[1:]):
            surface.face(pale, [section(at, start[0], 4.1), section(at, *start),
                                section(at, *end), section(at, end[0], 4.1)])

    for index in range(7):
        at = 0.067 + index * 0.146
        for fin in (
            ((-9.35, 19.7), (-5.80, 19.2), (-5.80, 11.55), (-6.68, 13.25)),
            ((-6.0, 11.55), (-2.5, 11.6), (-2.5, 7.05), (-3.35, 7.62)),
        ):
            lo, hi = at - 0.0085, at + 0.0085
            for edge in (lo, hi):
                surface.face(concrete, [section(edge, *point) for point in fin])
            for start, end in zip(fin, (*fin[1:], fin[0])):
                surface.face(concrete, [section(lo, *start), section(hi, *start),
                                        section(hi, *end), section(lo, *end)])
    south = _Side(north.at(0.98, -19.5), north.at(0.02, -19.5))
    for index in range(10):
        at = 0.15 + index * 0.076
        half = 0.58 / south.length
        surface.wall(south, at - half, at + half, 5.2, 15.5, "#4e646e", 0.035)
        for level in (7.2, 9.2, 11.2, 13.2):
            surface.wall(south, at - half, at + half, level, level + 0.07, "#a9b5b4", 0.055)
    west = _Side(north.at(0.02, -19.5), north.at(0.02, 0))
    surface.wall(west, 0.43, 0.69, 3.7, 15.8, "#45494a", 0.065)
    for level in (6.1, 8.3, 10.5, 12.7, 14.9):
        surface.wall(west, 0.44, 0.68, level, level + 0.075, "#a7aaa2", 0.085)
    door = anchors["entrance"]
    model.box([door[0], 1.28, door[1]], [0.26, 2.56, 2.55], "#4d4c43")
    cross = 0.972
    model.beam(section(cross, -14.2, 17.1), section(cross, -14.2, 22.65), 0.16, "#4f4a44")
    model.beam(section(cross, -15.23, 21.52), section(cross, -13.17, 21.52), 0.15, "#4f4a44")
    surface.finish(model)


def panorama(model, frame):
    surface = _Surfaces()
    anchors = frame["anchors"]
    ring = frame["ring"]
    outline = Polygon(ring)
    height = frame["height"]
    roof, base, trim = "#62645f", "#5a5345", "#b69866"
    surface.prism(ring, -2.0, height, base, roof)
    peak = Point(anchors["glazed_corner"])
    entrance = Point(anchors["south_entrance"])
    sides = _sides(ring)
    sign = min((side for side in sides if side.length > 13 and side.nz > 0),
               key=lambda side: Point(side.at(0.5)).distance(peak))
    for side in sides:
        center = Point(side.at(0.5))
        atrium = center.distance(peak) < 33 or center.distance(entrance) < 18
        if atrium:
            surface.wall(side, 0, 1, 0.1, height + 1.15, "#303f46", 0.055)
            _glazing(surface, side, 0.2, height + 0.9, 6, 2.45, 0.035, 0.08)
            surface.wall(side, 0, 1, height + 0.9, height + 1.28, "#bbc3bc", 0.15)
            continue
        surface.wall(side, 0, 1, 0.15, 3.95, "#3d484b", 0.08)
        _glazing(surface, side, 0.25, 3.92, 1, 3.1, 0.075, 0.11)
        for level in (4.15, height - 4.6, height - 2.9, height - 1.15):
            surface.wall(side, 0, 1, level, level + 0.55, trim, 0.21)
        if side.nz > 0.25:
            _glazing(surface, side, 6.2, 9.1, 1, 3.6, 0.10, 0.11)

    strokes = {
        "P": [(0, 0), (0, 1), (0.75, 1), (0.75, 0.55), (0, 0.55)],
        "A": [(0, 0), (0.38, 1), (0.75, 0)],
        "N": [(0, 0), (0, 1), (0.75, 0), (0.75, 1)],
        "O": [(0.08, 0), (0, 0.14), (0, 0.86), (0.08, 1), (0.67, 1),
              (0.75, 0.86), (0.75, 0.14), (0.67, 0), (0.08, 0)],
        "R": [(0, 0), (0, 1), (0.75, 1), (0.75, 0.55), (0, 0.55), (0.75, 0)],
        "M": [(0, 0), (0, 1), (0.38, 0.42), (0.75, 1), (0.75, 0)],
    }
    word = "PANORAMA"
    spacing = min(2.35, sign.length / 9)
    for index, letter in enumerate(word):
        path = strokes[letter]
        segments = list(zip(path, path[1:]))
        if letter == "A":
            segments.append(((0.15, 0.38), (0.61, 0.38)))

        def position(u, v):
            at = 0.5 + (3.9 - index - u) * spacing / sign.length
            x, z = sign.at(at, 0.28)
            return x, height - 1.53 + 2.15 * v, z

        for a, b in segments:
            model.beam(position(*a), position(*b), 0.145, "#eeeeea", 6)

    for name in ("lantern_west", "lantern_east", "lantern_south", "lantern_centre", "lantern_corner"):
        start, end = anchors[name + "_a"], anchors[name + "_b"]
        axis = _Side(start, end)
        width = 8.0 if name in {"lantern_centre", "lantern_corner"} else 4.4
        for direction in (-1, 1):
            a, b = axis.at(0, width * direction), axis.at(1, width * direction)
            surface.face("#738d8f", [(a[0], height + 0.1, a[1]), (b[0], height + 0.1, b[1]),
                                    (end[0], height + 2.1, end[1]), (start[0], height + 2.1, start[1])])
            for i in range(8):
                at = i / 7
                x, z = axis.at(at, width * direction)
                u, v = axis.at(at)
                model.beam([x, height + 0.13, z], [u, height + 2.14, v], 0.13, "#a0aca5")
        model.beam([start[0], height + 2.14, start[1]], [end[0], height + 2.14, end[1]], 0.17, "#9fa8a1")
    for pos_name, (x, z) in anchors.items():
        if pos_name.startswith("plant_") and outline.buffer(-3).covers(Point(x, z)):
            model.box([x, height + 0.7, z], [4.1, 1.4, 2.4], "#a3a39b")
            model.box([x + 2.0, height + 0.39, z + 1.9], [0.65, 0.7, 5.0], "#9b9f99")
    surface.finish(model)


def varnelis_museum(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"], frame["courtyards"])
    anchors = frame["anchors"]
    west = _Side(anchors["street_south"], anchors["street_north"])

    def piece(lo, hi, depth):
        return Polygon([west.at(lo, 1), west.at(hi, 1), west.at(hi, -depth), west.at(lo, -depth)])

    street_range = piece(-0.15, 1.1, 14)
    wings = outline.difference(street_range)
    blue = "#a5adb3"
    cream = "#ded0b8"
    roof = "#9c513d"
    for volume in get_parts(wings):
        if volume.area < 1:
            continue
        for side in _sides(volume.exterior.coords):
            surface.wall(side, 0, 1, -1.3, 8.7, cream)
        for court in volume.interiors:
            for side in _sides(court.coords):
                surface.wall(side, 0, 1, -1.3, 8.7, cream)
        for tri in constrained_delaunay_triangles(volume).geoms:
            surface.face(roof, [(x, 8.7, z) for x, z in list(tri.exterior.coords)[:3]])
        _pitched(surface, volume, 8.72, 2.9, roof)

    for lo, hi, eave, rise, wall, bays in (
        (-0.07, 0.66, 8.5, 4.25, cream, 6),
        (0.66, 1.0, 10.0, 5.4, blue, 3),
    ):
        for front in get_parts(outline.intersection(piece(lo, hi, 14))):
            if front.area < 1:
                continue
            surface.prism(front.exterior.coords, -1.3, eave, wall, roof)
            _pitched(surface, front, eave, rise, roof)
        for level in (0.55, eave - 0.42):
            surface.wall(west, lo, hi, level, level + 0.23, "#ece5d7", 0.22)
        for i in range(bays):
            at = lo + (hi - lo) * (i + 0.5) / bays
            if (lo < 0 and i in {0, 1, 5}) or (lo > 0 and i == 1):
                _arch(surface, west, at, 1.52, 0.2, 2.48, "#665044", 0.24)
            else:
                _window(surface, west, at, 1.15, 0.97, 1.52)
            _window(surface, west, at, 1.20, 4.07, 1.55)
            if lo > 0:
                _window(surface, west, at, 0.92, 7.2, 1.26)
    surface.finish(model)


RECIPES = dict(matulaitis_church=matulaitis_church, panorama=panorama, varnelis_museum=varnelis_museum)
