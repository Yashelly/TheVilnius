"""Model the brick shopping court and open canopies in Šeškinė."""
from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from .landmark_next import _Side, _Surfaces, _glazing, _sides


def seskine_brick_wing(model, frame):
    surface = _Surfaces()
    brick = "#995747"
    roof = frame["height"]
    footprint = Polygon(frame["ring"], frame["courtyards"])
    for triangle in constrained_delaunay_triangles(footprint).geoms:
        points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
        surface.face("#777370", [(x, roof, z) for x, z in points])
    sides = _sides(footprint.exterior.coords)
    for hole in footprint.interiors:
        points = list(orient(Polygon(hole), sign=-1).exterior.coords)
        sides.extend(_Side(a, b) for a, b in zip(points, points[1:]) if a != b)
    for side in sides:
        surface.wall(side, 0, 1, -2.0, roof + .27, brick)
        surface.wall(side, 0, 1, roof + .18, roof + .27, "#8d8982", .025)
        if side.length >= 5:
            _glazing(surface, side, .58, min(3.2, roof - .4), 1, 3.1, .10, .032)
            surface.wall(side, 0, 1, 3.22, 3.41, "#9a8d7e", .045)
        if side.length >= 9 and roof >= 8:
            _glazing(surface, side, roof - 2.85, roof - .95, 1, 3.3, .15, .034)

    anchors = frame["anchors"]
    for first, last in (("roof_northwest", "roof_northeast"), ("roof_southwest", "roof_southeast")):
        if first not in anchors:
            continue
        axis = _Side(anchors[first], anchors[last])
        inset = footprint.buffer(-.4)
        band = Polygon([axis.at(0, -3), axis.at(1, -3), axis.at(1, 3), axis.at(0, 3)])
        for patch in get_parts(inset.intersection(band)):
            if patch.geom_type == "Polygon":
                surface.prism(patch.exterior.coords, roof - .05, roof + .72, brick, "#5c5b57")
    surface.finish(model)


def seskine_market_canopy(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    if "ridge_west" not in frame["anchors"]:
        # The flower market follows the turning street along its mapped kiosk row.
        surface.prism(outline.exterior.coords, -.65, 2.68, "#626569", "#b2b1a9")
        for side in _sides(outline.exterior.coords):
            if side.length >= 3:
                _glazing(surface, side, .55, 2.32, 1, 2.4, .14, .035)
        surface.finish(model)
        return

    anchors = frame["anchors"]
    axis = _Side(anchors["ridge_west"], anchors["ridge_east"])
    eave = 2.55
    # The covered rows flank a trading aisle. Their widths and rises are estimated.
    for low, high, color in ((-6.1, .05, "#84918a"), (.05, 7.7, "#9a9b91")):
        ridge = (low + high) / 2
        for start, end in ((low, ridge), (ridge, high)):
            strip = Polygon([axis.at(-.15, start), axis.at(1.15, start),
                             axis.at(1.15, end), axis.at(-.15, end)])
            for triangle in constrained_delaunay_triangles(outline.intersection(strip)).geoms:
                points = list(orient(triangle, sign=-1).exterior.coords)[:-1]
                roof = [(x, eave + .84 * (1 - abs((x - axis.a[0]) * axis.nx +
                                                  (z - axis.a[1]) * axis.nz - ridge) /
                                            ((high - low) / 2)), z) for x, z in points]
                surface.face(color, roof)
        # Slender edge posts and verge beams follow the clipped canopy, including its stepped ends.
        eave_area = outline.buffer(-.12)
        for offset in (low + .26, high - .26):
            positions = [axis.at(i/20, offset) for i in range(21)]
            keep = [pt for pt in positions if eave_area.covers(Point(pt))]
            if len(keep) < 2:
                continue
            for x, z in keep[:-1:4] + [keep[-1]]:
                model.box([x, eave/2, z], [.13, eave, .13], "#555d58", yaw=axis.yaw)
            for a, b in zip(keep, keep[1:]):
                if outline.covers(LineString([a, b])):
                    model.beam([a[0], eave, a[1]], [b[0], eave, b[1]], .095, "#ced0bc", 4)
        counter_area = outline.buffer(-.85)
        for offset in (low + .53, high - .53):
            for i in range(10):
                fraction = (i + .5) / 10
                x, z = axis.at(fraction, offset)
                if counter_area.covers(Point(x, z)):
                    model.box([x, 1.16, z], [.12, 2.86, .12], "#5c5f58", yaw=axis.yaw)
                    model.box([x, .48, z], [axis.length * .052, .96, .68], "#d3a238", yaw=axis.yaw)
    surface.finish(model)
