"""Reconstruct three sites promoted by the December 2026 inventory review."""

from math import cos, pi, sin

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Surfaces, _glazing, _sides


def bfa_arena(model, frame):
    # A stretched air-supported envelope with transverse membrane seams.
    ring = Polygon(frame["ring"]).minimum_rotated_rectangle
    axis = max(_sides(ring.exterior.coords), key=lambda s: s.length)
    cx, cz = ring.centroid.coords[0]
    length = axis.length
    width = ring.area / length
    dx, dz = axis.dx / length, axis.dz / length
    surf = _Surfaces()

    def vertex(u, theta):
        end = max(0, 1 - abs(u) ** 4) ** 0.5
        a, b = length * u / 2, width * cos(theta) * end / 2
        return [cx + a * dx - b * dz, -0.5 + frame['height'] * sin(theta) * end, cz + a * dz + b * dx]

    for band in range(48):
        u, v = -cos(pi * band / 48), -cos(pi * (band + 1) / 48)
        for arc in range(20):
            a, b = pi * arc / 20, pi * (arc + 1) / 20
            surf.face('#e4e6e5' if (band // 2) % 2 else '#dcdedc',
                      [vertex(u, a), vertex(v, a), vertex(v, b), vertex(u, b)])
    surf.finish(model)
    for side in _sides(frame['ring']):
        if side.length < length * .8 and side.nz > 0:
            side.box(model, .55, -.7, 1.6, [5.0, 3.2, 4], '#d1d4d1')
            side.box(model, .55, 1.36, 1.25, [2.4, 2.5, .15], '#364345')
            side.box(model, .55, 1.45, 1.24, [.12, 2.45, .09], '#c8c8be')
            side.box(model, .55, 1.72, 2.72, [3.15, .16, 1.0], '#7a8382')


def castellan(model, frame):
    surf = _Surfaces()
    ring = frame['ring']
    long = max(_sides(ring), key=lambda s: s.length)
    width = Polygon(ring).area / long.length
    height = frame['height']
    surf.prism(ring, -3.2, height, '#e8e1cf', '#c17a51')
    # Four roof slopes meet a short ridge parallel to the long wall.
    corners = [long.at(0), long.at(1), long.at(1, -width), long.at(0, -width)]
    hip = width / (2 * long.length)
    ridge = [long.at(hip, -width/2), long.at(1-hip, -width/2)]
    eaves = [[x, height, z] for x, z in corners]
    p, q = [[x, height + 2.8, z] for x, z in ridge]
    for face in [[eaves[0], eaves[1], q, p], [eaves[1], eaves[2], q],
                 [eaves[2], eaves[3], p, q], [eaves[3], eaves[0], p]]:
        surf.face('#b76a49', face)
    for side in _sides(ring):
        bays = max(2, round(side.length / 4.7))
        for i in range(bays):
            mid = (i+.5)/bays
            for y in [1.5, 4.7]:
                side.box(model, mid, .05, y, [1.1, 1.55, .12], '#506067')
                side.box(model, mid, .13, y, [.09, 1.55, .08], '#d7d0bc')
        if side.length > 19 and side.nx < 0:
            length = side.length
            side.box(model, .5, 1.7, -1.4, [length, 4.5, 3.4], '#a89a87')
            side.box(model, .5, 1.7, .91, [length+.2, .22, 3.55], '#c7b9a2')
            side.box(model, .5, 3.3, 1.98, [length, .14, .26], '#e0d6bf')
            for j in range(1, int(length/.48)):
                side.box(model, j / int(length/.48), 3.3, 1.48, [.16,.9,.20], '#d7cdb8')
            for i in range(4):
                at = (i+.5)/4
                side.box(model, at, 3.46, -.41, [1.85, 2.5, .26], '#dfd6c6')
                side.box(model, at, 3.62, -.46, [1.15, 2.3, .15], '#625547')
            for end in (-1, 1):
                for step in range(17):
                    center = .5 + end * (.5 + (.5 + step) * .32 / length)
                    top = .98 - step * .19
                    side.box(model, center, 1.65, (top-3.0)/2, [.32, top+3, 2.35], '#b6ac99')
            for at in (.22,.73):
                side.box(model, at, -width*.5, height+2.6, [.56,2.4,.61], '#e3ded2')
                point = side.at(at+.11,-width*.24)
                side.box(model, at+.11,-width*.24,height+1.2,[1.36,1.42,1.4],'#a46143')
                x,z = point
                model.box([x,height+1.37,z], [1,.85,1.46], '#58636a', side.yaw)
                left, right = at+.11-.93/length, at+.11+.93/length
                a, b = side.at(left,-width*.24+.84), side.at(right,-width*.24+.84)
                c, d = side.at(left,-width*.24-.84), side.at(right,-width*.24-.84)
                p, q = side.at(at+.11,-width*.24+.84), side.at(at+.11,-width*.24-.84)
                surf.face('#9d583e', [(a[0],height+1.91,a[1]),(c[0],height+1.91,c[1]),
                                      (q[0],height+2.56,q[1]),(p[0],height+2.56,p[1])])
                surf.face('#ae6345', [(b[0],height+1.91,b[1]),(d[0],height+1.91,d[1]),
                                      (q[0],height+2.56,q[1]),(p[0],height+2.56,p[1])])
    surf.finish(model)


def taxi_park(model, frame):
    surf = _Surfaces()
    for name in ['garage', 'offices']:
        ring = frame['part_rings'][name]
        levels = int(frame['part_attributes'][name]['building:levels'])
        height = levels * 3.2
        surf.prism(ring, -2.0, height, '#c2b9a8', '#777a75')
        for side in _sides(ring):
            if side.length < 6:
                continue
            _glazing(surf, side, .4, height - .35, levels, 3.2, edge=.08,
                     palette=('#3d5157', '#4b6269', '#62777a', '#799093'))
            for level in range(1, levels + 1):
                y = 3.2 * level
                surf.wall(side, 0, 1, y - .38, y, '#d2c8b7', .09)
        if name == 'garage':
            deck = Polygon(ring)
            for lane in frame['roof_aisles']:
                deck = deck.difference(LineString(lane).buffer(2))
            xmin, zmin, xmax, zmax = deck.bounds
            for x in range(int(xmin)+2, int(xmax), 3):
                for z in range(int(zmin)+3, int(zmax), 13):
                    if deck.covers(Point(x, z).buffer(2.6)):
                        model.box([x, height+.04, z], [.12,.06,5], '#d4cda9')
    surf.finish(model)
