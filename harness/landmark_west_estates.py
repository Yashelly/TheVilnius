"""Panel clinic and printing complex, with wings clipped to the mapped sites."""

from shapely import constrained_delaunay_triangles, get_parts
from shapely.affinity import rotate
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from .landmark_next import _Surfaces, _glazing, _sides


def _roof_and_walls(s, site, low, top, stone, roof):
    for triangle in constrained_delaunay_triangles(site).geoms:
        s.face(roof, [(x, top, z) for x, z in list(orient(triangle, sign=-1).exterior.coords)[:-1]])
    for boundary in [site.exterior, *site.interiors]:
        for side in _sides(boundary.coords):
            s.wall(side, 0, 1, low, top, stone)
            if side.length > 1:
                s.wall(side, 0, 1, top - .29, top, "#cecbc1", .04)


def _local_wing(site, degrees, bounds):
    mask = rotate(box(*bounds), degrees, origin=(0, 0))
    return max(get_parts(site.intersection(mask)), key=lambda g: g.area)


def karoliniskes_clinic(model, frame):
    """Two tall parallel ranges above a connected low wing and enclosed lightwell."""
    site = Polygon(frame["ring"], frame["courtyards"])
    if len(site.interiors) != 1:
        raise ValueError("Check the clinic lightwell")
    s = _Surfaces()
    brick, stone, slate = "#a57562", "#d0c3b1", "#646873"
    top, podium = frame["height"], 9.5
    _roof_and_walls(s, site, -1.5, podium, stone, slate)
    # Metres in the building's axes, estimated from ORT10LT. The lightwell remains open.
    south = _local_wing(site, 16, (6, -8.9, 20.25, 52))
    north = _local_wing(site, 16, (-16.4, -66, -2.05, -11.2))
    limits = [(site, 0, podium, 3), (south, podium, top, 4), (north, podium, top, 4)]
    for block, low, high, floors in limits:
        if low:
            _roof_and_walls(s, block, low, high, stone, slate)
        for side in _sides(block.exterior.coords):
            if side.length < 4.5:
                continue
            n = max(1, round(side.length / 3.35))
            for j in range(n):
                if j % 4 in (0, 1):
                    s.wall(side, j/n, (j+1)/n, low, high-.41, brick, .02)
            for i in range(floors):
                sill = low + i * (high-low) / floors + .87
                for j in range(n):
                    a, b = (j+.15)/n, (j+.85)/n
                    s.wall(side, a, b, sill, sill+1.79, "#53646b" if (j+i)%3 else "#667c83", .055)
                    s.wall(side, a, b, sill+1.38, sill+1.46, "#e0d9ce", .09)
                    s.wall(side, (j+.47)/n, (j+.5)/n, sill, sill+1.4, "#e0d9ce", .085)
                s.wall(side, 0, 1, sill-.29, sill-.20, "#b2a797", .08)
    # Main entrance faces the approach between the two wings.
    front = max(_sides(south.exterior.coords), key=lambda a: -a.nx * a.length)
    front.box(model, .55, .28, 1.63, [7, 3.25, .71], "#354955")
    front.box(model, .55, 1.64, 3.64, [10.8, .83, 3.92], "#e1dace")
    for dx in (-4.65, 4.65):
        front.box(model, .55+dx/front.length, 2.98, 1.64, [.21, 3.28, .21], "#8f8580")
    # Rooflight housings follow the long axis of each high range.
    for block in (south, north):
        wall = max(_sides(block.exterior.coords), key=lambda a:a.length)
        for i in range(5):
            wall.box(model, (i+1)/6, -5, top+.24, [1.32, .48, 1.1], "#bdb8ae")
    s.finish(model)


def press_palace(model, frame):
    """The tall editorial slab occupies the southeastern wing of a low printing works."""
    site = Polygon(frame["ring"], frame["courtyards"])
    if len(site.interiors) != 2:
        raise ValueError("Check the Press Palace courtyard outlines")
    s = _Surfaces()
    top, low = frame["height"], 10.1
    stone, slate = "#c5beb0", "#747580"
    _roof_and_walls(s, site, -1.5, low, "#b19c84", slate)
    for side in _sides(site.exterior.coords):
        if side.length > 6:
            _glazing(s, side, .58, 4.1, 1, 3.1)
            s.wall(side, 0, 1, 6.34, 7.65, "#49565a", .06)
            for i in range(1, int(side.length/3)):
                at = i/int(side.length/3)
                s.wall(side, at, at+.085/side.length, 6.33, 7.67, stone, .09)
    # The OSM level count applies to the tallest wing only.
    slab = _local_wing(site, 21.47, (4.4, 9.0, 33.35, 47.24))
    # Keep the glazed elevation just inside the irregular outline. A few nearly
    # collinear survey points on the outside wall must not turn it into end bays.
    if len(slab.exterior.coords) != 5:
        raise ValueError("Check the two continuous Press Palace elevations")
    _roof_and_walls(s, slab, low, top, stone, "#858384")
    sides = _sides(slab.exterior.coords)
    for wall in sides:
        if wall.length < 15:
            continue
        if wall.length > 34:
            s.wall(wall, .08, .89, low, top-1.6, "#455b66", .045)
            for i in range(17):
                y = low + i * (top-low-1.6)/17
                s.wall(wall, .08, .89, y, y+1.04, "#847e75", .08)
            for i in range(15):
                wall.box(model, .08 + .81*i/14, .21, (top+low-.8)/2,
                         [.63, top-low-.8, .64], "#d4cfc3")
        else:
            s.wall(wall, .21, .29, low, top-2, "#48585d", .07)
            for i in range(8):
                f = .32 + .02*i
                s.wall(wall, f, f+.005, low, top-.4, "#a19888", .025)
            for i in range(17):
                y = low + i * (top-low-1.5)/17
                s.wall(wall, .51, .87, y+.51, y+1.98, "#655f59", .085)
                s.wall(wall, .5, .88, y+.27, y+.52, "#e0dcd2", .16)
    core = max(sides, key=lambda a:a.length)
    core.box(model, .27, -8.2, top+.77, [10.8, 1.54, 6.1], "#aaa69e")
    for i in range(4):
        core.box(model, .56+i*.095, -8.1, top+.58, [2.4, 1.16, 3.8], "#d2cec5")
    s.finish(model)
