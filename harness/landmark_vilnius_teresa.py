"""Exterior models for the Carmelite church and three district buildings."""

from shapely import get_parts
from shapely.geometry import LineString, Polygon
from shapely.ops import split

from .landmark_brick_gothic import vertex
from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def _rectangle(side, left, right, near, far):
    return [side.at(left, near), side.at(right, near), side.at(right, far), side.at(left, far)]


def _gable(surface, side, left, right, near, far, eave, peak, color, gable_color):
    front_left, front_right, back_right, back_left = _rectangle(side, left, right, near, far)
    middle = (left + right) / 2
    front_ridge, back_ridge = side.at(middle, near), side.at(middle, far)

    def at(point, height):
        return point[0], height, point[1]

    for edge in ((front_left, back_left), (front_right, back_right)):
        surface.face(color, [at(edge[0], eave), at(edge[1], eave),
                             at(back_ridge, peak), at(front_ridge, peak)])
    for a, b, apex in ((front_left, front_right, front_ridge), (back_left, back_right, back_ridge)):
        surface.face(gable_color, [at(a, eave), at(b, eave), at(apex, peak)])


def st_teresa(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["front_w"], anchors["front_e"])
    surface = _Surfaces()
    plaster, sandstone, ivory = "#cfab91", "#ad9d88", "#e7d5b9"
    slate, marble = "#737777", "#464549"
    footprint = Polygon(frame["ring"])
    surface.prism(footprint.exterior.coords, -3, 10.1, plaster, slate)
    _pitched(surface, footprint, 10.1, 2.45, "#9d5a48")
    nave = _rectangle(front, .22, .78, -.36, -44.25)
    surface.prism(nave, 10.1, 15.4, plaster, "#9d5a48")
    _gable(surface, front, .22, .78, -.36, -44.25, 15.4, 20.25, "#9d5a48", plaster)
    for side in _sides(nave):
        if side.length > 30:
            for index in range(7):
                _arch(surface, side, (index + .5) / 7, 1.65, 11.55, 13.6, "#665850", .04)
    x, z = anchors["dome"]
    _cap(surface, x, z, [(4.05, 17.8), (4.38, 19.8), (3.85, 21.3),
                         (2.86, 22.5), (1.58, 23.2), (.15, 23.45)], "#686d6e", 24)
    facade_plinth = _rectangle(front, 0, 1, 0, -4.25)
    surface.prism(facade_plinth, -3, 12.85, plaster, slate)
    # The portal and lower window share one tall central marble-edged recess.
    surface.wall(front, 0, 1, -3, 3.2, sandstone, .025)
    surface.wall(front, 0, 1, 3.2, 13.1, plaster, .07)
    surface.wall(front, .21, .79, 13.1, 22.25, plaster, .08)
    for fraction in (.19, .81):
        front.box(model, fraction, .15, 3.05, [front.length * .4, .29, .45], ivory)
    for level, width in ((12.95, 1.06), (13.55, 1.04), (21.95, .63), (22.52, .66)):
        front.box(model, .5, .15, level, [front.length * width, .29, .45], ivory)
    for left, right, low, high in ((.035, .965, 3.3, 12.75), (.245, .755, 13.7, 21.8)):
        for fraction in (left, left + .06, right - .06, right):
            for height, length, width in (((low + high) / 2, high - low, .49),
                                          (low + .22, .41, .70), (high - .20, .43, .73)):
                front.box(model, fraction, .22, height, [width, length, .32], ivory)
    _arch(surface, front, .5, 5.85, 1.32, 8.53, sandstone, .14)
    _arch(surface, front, .5, 4.9, 1.32, 8.37, "#99816b", .18)
    _arch(surface, front, .5, 2.93, 1.32, 4.63, marble, .22)
    _arch(surface, front, .5, 1.51, 6.24, 7.98, marble, .22)
    front.box(model, .5, .29, 5.4, [3.15, .29, .53], ivory)
    for fraction in (.40, .60):
        front.box(model, fraction, .28, 3.13, [.23, 3.38, .44], marble)
    for fraction in (.17, .83):
        _arch(surface, front, fraction, 1.49, 5.75, 7.7, sandstone, .17)
        _arch(surface, front, fraction, 1.03, 6, 7.53, "#8d7766", .21)
        x, z = front.at(fraction, .27)
        model.sphere([x, 6.81, z], [.43, 1.48, .35], ivory, sides=8)
        front.box(model, fraction, .22, 10.68, [1.32, 1.33, .10], ivory)
        front.box(model, fraction, .28, 10.68, [1.0, 1.01, .08], marble)
    _arch(surface, front, .5, 4.32, 15.06, 19.25, sandstone, .16)
    _arch(surface, front, .5, 3.04, 15.45, 18.91, marble, .21)
    front.box(model, .5, .25, 17.12, [2.98, .075, .06], "#786d61")
    for d in (-.43, .43):
        front.box(model, .5 + d / front.length, .25, 17.25, [.075, 3.60, .06], "#786d61")
    for offset in (-1, 1):
        for i in range(12):
            u = i / 12
            v = (i + 1) / 12
            a, b = .5 + offset * (.29 - .085 * u), .5 + offset * (.29 - .085 * v)
            y, h = 13.6 + 4.23 * u ** .83, 13.6 + 4.23 * v ** .83
            surface.face(plaster, [vertex(front, a, 13.6, .09), vertex(front, b, 13.6, .09),
                                   vertex(front, b, h, .09), vertex(front, a, y, .09)])
            model.beam(vertex(front, a, y, .16), vertex(front, b, h, .16), .105, ivory)
        for fraction, height in ((.5 + offset * .42, 13.55), (.5 + offset * .355, 13.55),
                                 (.5 + offset * .30, 22.4)):
            x, z = front.at(fraction, .17)
            _cap(surface, x, z, [(.35, height), (.27, height + .6), (.065, height + 1.99)],
                 sandstone, 4)
    _pediment(surface, front, .5, front.length * .66, 22.31, 4.05, ivory, .22)
    _pediment(surface, front, .5, front.length * .54, 22.63, 2.97, sandstone, .24)
    x, z = front.at(.5, .26)
    model.sphere([x, 23.58, z], [1.27, .99, .21], ivory)
    _cross(model, x, z, 26.1, 1.35, front)
    for step in range(5):
        front.box(model, .5, .45 + step * .24, 1.02 - step * .19,
                  [4.5 + step * .14, .3, .56], sandstone)
    surface.finish(model)


def pavilnys_church(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["front_s"], anchors["front_n"])
    surface = _Surfaces()
    timber, trim, roof = "#a76c47", "#76503b", "#674f47"
    outline = Polygon(frame["ring"])
    surface.prism(outline.exterior.coords, -1.6, .68, "#a29b90", "#a29b90")
    surface.prism(outline.exterior.coords, .68, 4.2, timber, roof)
    _pitched(surface, outline, 4.2, 1.5, roof)
    nave = _rectangle(front, .13, .87, -.57, -17.9)
    surface.prism(nave, 4.2, 6.35, timber, roof)
    _gable(surface, front, .13, .87, -.57, -17.9, 6.35, 9.24, roof, timber)
    for side in _sides(outline.exterior.coords):
        if side.length < 2:
            continue
        bays = max(1, round(side.length / 2.7))
        _glazing(surface, side, 1.78, 3.65, 1, 2.7, edge=.33, palette=("#5a5348", "#665e52"))
        for index in range(bays * 7):
            fraction = (index + .5) / (bays * 7)
            surface.wall(side, fraction, fraction + .025 / side.length, .7, 4.2, trim, .008)
    surface.wall(front, .25, .75, .7, 4.3, trim, .02)
    _arch(surface, front, .5, 1.4, .75, 2.69, "#453535", .07)
    for fraction in (.25, .75):
        front.box(model, fraction, .88, 2.05, [.2, 3.4, .2], trim)
        model.beam(vertex(front, fraction, 2.7, .88),
                   vertex(front, fraction + (.08 if fraction < .5 else -.08), 3.26, .88), .08, trim)
    _gable(surface, front, .20, .80, 1.15, -.20, 3.22, 4.36, roof, timber)
    for width, low, high in ((.41, 5.5, 11.1), (.34, 13.08, 14.45)):
        half = width / 2
        ring = _rectangle(front, .5 - half, .5 + half, -.65, -.65 - width * front.length)
        surface.prism(ring, low, high, timber, roof)
    for u in (.335, .665):
        for offset in (-.79, -3.1):
            front.box(model, u, offset, 12.05, [.24, 2.04, .26], trim)
    x, z = front.at(.5, -2.0)
    model.cylinder([x, 12.06, z], .25, .48, .7, "#554a42", 12)
    _cap(surface, x, z, [(1.82, 14.2), (1.57, 14.64), (.59, 15.24), (.14, 16.25)], roof, 8)
    _cross(model, x, z, 16.2, .95, front)
    for h in (10.96, 13.13):
        front.box(model, .5, -2.0, h, [3.10, .22, 3.10], roof)
    x, z = front.at(.5, -14.1)
    _cap(surface, x, z, [(.7, 9.1), (.68, 10.28), (.76, 10.45), (.13, 11.42)], roof, 4)
    _cross(model, x, z, 11.41, .60, front)
    surface.finish(model)


def banginis_retail(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    cream, roof, fascia = "#ccc7b7", "#848583", "#656261"
    surface.prism(outline.exterior.coords, -2, 8.75, cream, roof)
    for side in _sides(outline.exterior.coords):
        if side.length < 4:
            continue
        surface.wall(side, 0, 1, .2, 1.05, "#8e8d86", .035)
        surface.wall(side, 0, 1, 7.78, 8.87, fascia, .08)
        if side.nz > .30 or side.nx > .45:
            _glazing(surface, side, .65, 5.07, 1, 5.2, edge=.09, offset=.075)
            surface.wall(side, .025, .975, 5.06, 6.85, "#dfd9cf", .13)
        for index in range(max(1, round(side.length / 9))):
            fraction = (index + .5) / max(1, round(side.length / 9))
            if side.nz < -.30:
                side.box(model, fraction, .1, 3.0, [.11, 6, .22], "#b0ada3")
    for left, right, color in (("entrance_a", "entrance_b", "#a85644"),
                               ("entrance_c", "entrance_d", "#776260")):
        side = _Side(frame["anchors"][left], frame["anchors"][right])
        side.box(model, .5, .93, 5.02, [side.length, .65, 2.22], color)
        for fraction in (.08, .92):
            side.box(model, fraction, 1.55, 2.34, [.22, 4.68, .22], fascia)
    ridge = _Side(frame["anchors"]["roof_n"], frame["anchors"]["roof_s"])
    for f in (.15, .37, .59, .81):
        ridge.box(model, f, 0, 9.05, [4.8, .65, 7.1], "#a3a4a4")
    surface.finish(model)


def agricultural_data_centre(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(.22, preserve_topology=True)
    split_side = frame["anchors"]["roof_step"]
    north, south = split_side[1] - .65, split_side[1] + .65
    first = LineString([(-frame["width"], north), (frame["width"], north)])
    second = LineString([(-frame["width"], south), (frame["width"], south)])
    slabs = [wing for part in get_parts(split(outline, first)) for wing in get_parts(split(part, second))]
    concrete, band, roof = "#c5beb0", "#aaa699", "#77746f"
    for slab in slabs:
        top = 14.8 if slab.centroid.y < north else 11.4
        surface.prism(slab.exterior.coords, -7, top, concrete, roof)
    for side in _sides(outline.exterior.coords):
        if side.length < 2.4:
            continue
        top = 14.8 if side.at(.5)[1] < north else 11.4
        count = round((top + 2.3) / 3.15)
        surface.wall(side, 0, 1, top - .58, top + .1, band, .08)
        _glazing(surface, side, -2.3, top - .8, count, 3.1, edge=.11, offset=.065,
                 palette=("#424744", "#54584f", "#62665c"))
        for index in range(1, max(1, round(side.length / 5.9))):
            frac = index / round(side.length / 5.9)
            side.box(model, frac, .17, (top - 2.6) / 2, [.52, top + 2.6, .46], concrete)
    entrance = _Side(frame["anchors"]["entry_s"], frame["anchors"]["entry_n"])
    for fraction in (.08, .92):
        entrance.box(model, fraction, 1.03, 1.65, [.52, 4.9, .52], concrete)
    entrance.box(model, .5, 1.0, 4.15, [entrance.length, .55, 2.2], band)
    surface.finish(model)


def communications_bridge(model, frame):
    surface = _Surfaces()
    axis = _Side(*frame["line"])
    width = frame["carriageway_width_m"]
    deck = _rectangle(axis, 0, 1, -width / 2, width / 2)
    surface.prism(deck, 5.85, 6.35, "#8b8b83", "#888d86")
    # Keep the utility span visually separate from the closed Bukčių footbridge.
    for offset in (-1.5, 1.5):
        model.beam(vertex(axis, 0, 7.12, offset), vertex(axis, 1, 7.12, offset), .50, "#7b827a")
        for i in range(1, 12):
            axis.box(model, i / 12, offset, 6.52, [.28, .4, .45], "#777c75")
    for fraction in (0, .34, .68, 1):
        axis.box(model, fraction, 0, 1.93, [1.35, 7.85, width * .74], "#a39d8b")
        axis.box(model, fraction, 0, 5.62, [1.85, .45, width + .25], "#9d9787")
    surface.finish(model)


def _footbridge_rails(model, axis, width, material):
    for offset in (-width * .465, width * .465):
        for level in (.48, .98):
            model.beam(vertex(axis, 0, level, offset), vertex(axis, 1, level, offset), .042, material, 6)
        count = round(axis.length / 1.55)
        for i in range(count + 1):
            fraction = i / count
            model.beam(vertex(axis, fraction, 0, offset), vertex(axis, fraction, 1, offset), .048, material, 6)


def raguva_footbridge(model, frame):
    surface = _Surfaces()
    axis = _Side(*frame["line"])
    width = frame["carriageway_width_m"]
    deck = _rectangle(axis, 0, 1, -width / 2, width / 2)
    surface.prism(deck, -.26, .04, "#746453", "#9d8a70")
    _footbridge_rails(model, axis, width, "#665a4d")
    for fraction in (.06, .94):
        axis.box(model, fraction, 0, -.81, [.58, 1.1, width + .10], "#948c7b")
    surface.finish(model)


def grigiskes_dam(model, frame):
    surface = _Surfaces()
    axis = _Side(*frame["line"])
    width = frame["carriageway_width_m"]
    deck = _rectangle(axis, 0, 1, -width / 2, width / 2)
    surface.prism(deck, -.35, .04, "#9d9787", "#686863")
    crest = _rectangle(axis, .08, .92, -4.18, -.35)
    surface.prism(crest, -6.5, -.43, "#8d8677", "#a49b88")
    for fraction in (.14, .32, .5, .68, .86):
        axis.box(model, fraction, -3.2, -3.34, [.75, 5.85, 2.45], "#a19a83")
    _footbridge_rails(model, axis, width, "#555d56")
    surface.finish(model)
