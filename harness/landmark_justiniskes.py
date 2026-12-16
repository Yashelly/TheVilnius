"""Build the covered trading rows at Justiniškės Market in local metres."""

from math import ceil, hypot

from shapely import constrained_delaunay_triangles, get_parts
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

from .landmark_next import _Surfaces, _glazing, _sides


def justiniskes_market(model, frame):
    footprint = Polygon(frame["ring"])
    origin = frame["anchors"]["roof_start"]
    end = frame["anchors"]["roof_end"]
    dx, dz = end[0] - origin[0], end[1] - origin[1]
    length = hypot(dx, dz)
    dx, dz = dx / length, dz / length
    # In the trading grid u measures across the roofs and v along their ridges.
    grid = affine_transform(footprint, [dz, -dx, dx, dz,
        -origin[0] * dz + origin[1] * dx, -origin[0] * dx - origin[1] * dz])

    def ground(u, v):
        return origin[0] + dz * u + dx * v, origin[1] - dx * u + dz * v

    def ring(poly):
        return [ground(u, v) for u, v in poly.exterior.coords]

    surfaces = _Surfaces()
    surfaces.prism(frame["ring"], -0.85, 0.12, "#aaa397", "#aba89a")
    ridge = frame["height"]
    pitch_width = 7.7
    _, north, _, south = grid.bounds
    covered = grid.intersection(box(0, north - 1, 3 * pitch_width, south + 1))
    for annex in get_parts(grid.difference(covered)):
        if annex.geom_type == "Polygon" and annex.area > 1:
            outline = ring(annex)
            surfaces.prism(outline, 0.12, 3, "#c2b9a7", "#9d9a8b")
            for side in _sides(outline):
                if side.length > 4:
                    _glazing(surfaces, side, .65, 2.65, 1, 2.5)

    for row in range(3):
        start = row * pitch_width
        middle = start + pitch_width / 2
        for lo, hi in [(start, middle), (middle, start + pitch_width)]:
            panel = covered.intersection(box(lo, north - 1, hi, south + 1))
            for triangle in constrained_delaunay_triangles(panel).geoms:
                face = []
                for u, v in list(orient(triangle, sign=-1).exterior.coords)[:-1]:
                    x, z = ground(u, v)
                    face.append((x, ridge - .32 * abs(u - middle), z))
                surfaces.face("#e1dfce", face)
                surfaces.face("#c9c7bc", [(x, y - .12, z) for x, y, z in reversed(face)])
        for slot in range(ceil((south - north) / 4.5)):
            along = north + slot * 4.5
            for u in (start + .2, start + pitch_width - .2):
                if covered.covers(Point(u, along)):
                    x, z = ground(u, along)
                    model.box([x, 1.76, z], [.15, 3.48, .15], "#c8c9bc")
            # Leave a pedestrian aisle alongside a run of alternating stalls and open counters.
            bay = box(start + 1.0, along + .35, start + 4.3, along + 4.0)
            if not covered.covers(bay):
                continue
            outline = ring(bay)
            if slot % 3:
                surfaces.prism(outline, .12, 2.85, "#d5cebd", "#aca898")
                for side in _sides(outline):
                    _glazing(surfaces, side, .8, 2.55, 1, 1.65)
                    band = ("#53776e", "#8d5744", "#ac8a50")[(row + slot) % 3]
                    surfaces.wall(side, .05, .95, 2.44, 2.72, band, .06)
            else:
                surfaces.prism(outline, .12, 1.05, "#947e64", "#aa947d")
                for i, color in enumerate(("#c98d4f", "#90a667", "#996758")):
                    crate = box(start + 1.35, along + .65 + i, start + 3.95, along + 1.45 + i)
                    surfaces.prism(ring(crate), 1.05, 1.27, "#9d8064", "#796444")
                    for col in range(6):
                        for depth in (0, 1):
                            u = start + 1.57 + .39 * col
                            v = along + .85 + i + .33 * depth
                            pile = box(u - .15, v - .11, u + .15, v + .11)
                            surfaces.prism(ring(pile), 1.27, 1.40, color, color)
    surfaces.finish(model)
