"""Three angular wings around a glazed atrium at the MKIC library."""

from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon

from .landmark_next import _Surfaces, _sides


def mkic_lobe(model, frame):
    # Approximate roof divisions from ORT10LT, in east/south metres relative
    # to the mapped centroid. Preserve the vertices of the surveyed perimeter.
    ground = Polygon(frame["ring"])
    surface = _Surfaces()
    stone, roof = "#d1cabb", "#ece9df"
    glass, trim = "#50778a", "#596167"
    surface.prism(frame["ring"], -1.2, 5.4, glass, "#7298a7")
    for wall in _sides(frame["ring"]):
        if wall.length > 3:
            for i in range(round(wall.length / 2)):
                f = (i + .5) / round(wall.length / 2)
                surface.wall(wall, f - .05/wall.length, f + .05/wall.length, 0, 5.45, trim, .04)
    masks = [
        (15.5, [(-42, -39), (-18, -36), (4, -.4), (-11, 28), (-42, 28)]),
        (12.8, [(6, -33), (54, -33), (54, -2), (5, -4)]),
        (10.4, [(1, 28), (10, 7), (35, 7), (35, 36), (0, 36)]),
    ]
    for height, mask in masks:
        island = ground.intersection(Polygon(mask))
        inset = island.buffer(-2.2, join_style="mitre")
        for wall in _sides(island.exterior.coords):
            surface.wall(wall, 0, 1, 5.4, height - 1.5, stone)
            if wall.length > 8 and wall.nz < .45:
                surface.wall(wall, .07, .93, 6, 7.72, glass, .055)
                surface.wall(wall, .07, .93, 7.72, 7.94, trim, .07)
        for tri in constrained_delaunay_triangles(island.difference(inset)).geoms:
            surface.face(stone, [(x, height if inset.boundary.distance(Point(x, z)) < .001 else height - 1.5, z)
                                 for x, z in list(tri.exterior.coords)[:3]])
        surface.roof(inset.exterior.coords, height, roof)
        for wall in _sides(inset.exterior.coords):
            surface.wall(wall, 0, 1, height, height + .33, "#bcbab1")
    for x in (4, 7, 10, 13, 16):
        model.box([x, 5.53, 1.2], [.17, .24, 10], trim)
    for z in (-3.8, 1.2, 6.2):
        model.box([10, 5.53, z], [12.1, .24, .17], trim)
    surface.finish(model)


RECIPES = {"mkic_lobe": mkic_lobe}
