"""Public exterior of the Calvary church in Verkiai."""

from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_vilnius_courtyard_churches import _depth, _hall


def _tower(model, surfaces, front, fraction, wall, trim):
    center = front.at(fraction, -2.55)
    for lower, upper, width in ((0, 10.1, 5.35), (10.1, 19.7, 4.9),
                                (19.7, 27.1, 4.25), (27.1, 32.8, 3.45)):
        half = width / (2 * front.length)
        corners = [
            front.at(fraction - half, -2.55 + width / 2),
            front.at(fraction + half, -2.55 + width / 2),
            front.at(fraction + half, -2.55 - width / 2),
            front.at(fraction - half, -2.55 - width / 2),
        ]
        surfaces.prism(corners, lower - 0.1, upper, wall, trim)
        for side in _sides(corners):
            for edge in (0.10, 0.90):
                side.box(model, edge, 0.06, (lower + upper) / 2,
                         [0.46, upper - lower - 0.45, 0.30], trim)
            surfaces.wall(side, 0, 1, upper - 0.72, upper - 0.50, trim, 0.18)
            surfaces.wall(side, 0, 1, upper - 0.25, upper + 0.06, trim, 0.28)
            if lower > 0:
                _arch(surfaces, side, 0.5, width * 0.44, lower + 1.28, upper - 1.32,
                      "#6b594f", 0.05)
    _cap(surfaces, *center, [(2.25, 32.86), (1.87, 33.25), (1.25, 33.7),
                             (0.92, 34.18), (0.82, 34.62), (0.51, 35.20),
                             (0.48, 35.86), (0.21, 36.12), (0.08, 36.42)],
         "#514c46", 8)
    _cross(model, *center, 36.42, 1.08, front)


def calvary_church(model, frame):
    surfaces = _Surfaces()
    anchors = frame["anchors"]
    front = _Side(anchors["left"], anchors["right"])
    depth = _depth(front, anchors["end"])
    wall, trim, tile = "#ded8cc", "#f0e9dc", "#a24e37"
    ring = frame["ring"]
    surfaces.prism(ring, -1.6, 1.0, "#8d8478", trim)
    surfaces.prism(ring, 1.0, 8.25, wall, tile)

    # The long nave rises above the lower side aisles and crosses the short transept.
    nave_front = _Side(front.at(0, -2.35), front.at(1, -2.35))
    _hall(surfaces, nave_front, depth * 0.93 - 2.35, front.length * 0.73, 16.3, 21.7, wall, tile)
    rear = _Side(front.at(0.82, -depth * 0.91), front.at(0.18, -depth * 0.91))
    _hall(surfaces, rear, depth * 0.078, rear.length, 15.9, 20.25, wall, tile)
    for side in _sides(ring):
        if side.length > 4:
            surfaces.wall(side, 0, 1, 7.98, 8.32, trim, 0.09)
    spine_edges = (_Side(front.at(0.865, -2.35), front.at(0.865, -depth * 0.91)),
                   _Side(front.at(0.135, -depth * 0.91), front.at(0.135, -2.35)))
    for side in spine_edges:
        for index in range(4):
            _arch(surfaces, side, 0.15 + index * 0.22, 1.8, 11.6, 15.1,
                  "#63574c", 0.04)
    for edge, sign in ((0.865, 1), (0.135, -1)):
        high = edge + sign * 0.006
        low = 1 if sign == 1 else 0
        points = [(front.at(high, -2.4), 11.30), (front.at(low, -2.4), 8.25),
                  (front.at(low, -depth * 0.91), 8.25), (front.at(high, -depth * 0.91), 11.30)]
        surfaces.face(tile, [(x, y, z) for (x, z), y in points])

    south, north = anchors["transept_south"], anchors["transept_north"]
    for end, other in ((south, north), (north, south)):
        span = _Side(end, other)
        center_x, center_z = span.at(0, -2.95 if end == south else 2.95)
        transverse = _Side((center_x + front.nx * 3.1, center_z + front.nz * 3.1),
                           (center_x - front.nx * 3.1, center_z - front.nz * 3.1))
        if end == north:
            transverse = _Side(transverse.b, transverse.a)
        _hall(surfaces, transverse, span.length * 0.31, transverse.length,
              12.30, 16.25, wall, tile)

    for fraction in (0.15, 0.85):
        _tower(model, surfaces, front, fraction, wall, trim)
    front.box(model, 0.5, -1.06, 10.9, [front.length * 0.46, 22.2, 2.83], wall)
    front.box(model, 0.5, -0.05, 23.6, [front.length * 0.37, 3.1, 0.73], wall)
    _pediment(surfaces, front, 0.5, front.length * 0.39, 25.15, 1.55, trim, 0.42)
    for level in (9.94, 19.48, 22.01):
        surfaces.wall(front, 0.266, 0.734, level, level + 0.39, trim, 0.51)
    for bay in (0.32, 0.68):
        front.box(model, bay, 0.47, 10.4, [0.61, 20.72, 0.26], trim)
    for width, bottom, top in ((2.8, 0.2, 4.3), (2.43, 10.9, 17.45), (1.36, 22.4, 24.2)):
        _arch(surfaces, front, 0.5, width + 0.3, bottom, top + 0.13, trim, 0.49)
        _arch(surfaces, front, 0.5, width, bottom, top, "#634c3d", 0.52)
    surfaces.finish(model)
