"""Roofless choir tiers at the north end of the Dainų slėnis performance floor."""

from shapely.geometry import Polygon, box

from .landmark_next import _Surfaces


def dainu_choir_stand(model, frame):
    outline = Polygon(frame["ring"])
    west, north, east, south = outline.bounds
    height = frame["height"]
    surfaces = _Surfaces()
    # Each step owns a slice of the mapped footprint. The curved outside
    # edge follows the outline, with the highest tier towards the north.
    for index in range(10):
        front = south - (south - north) * index / 10
        back = south - (south - north) * (index + 1) / 10
        tier = outline.intersection(box(west, back, east, front))
        polygons = [tier] if tier.geom_type == "Polygon" else tier.geoms
        for polygon in polygons:
            if polygon.area < .1:
                continue
            top = height * (index + 1) / 10
            surfaces.prism(list(polygon.exterior.coords)[:-1], -.35, top, "#77756e", "#c5a989")
    surfaces.finish(model)
