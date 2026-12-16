"""Model the Gariūnai retail hall and rooftop parking deck."""

from math import cos, pi, sin

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Side, _Surfaces, _glazing, _sides


def gariunai_hall(model, frame):
    walls = _Surfaces()
    ring, roof = frame["ring"], frame["height"]
    sides = _sides(ring)
    walls.prism(ring, -2.5, roof, "#a9b5b9", "#b8b2a1")
    for side in sides:
        if side.length > 10:
            _glazing(walls, side, roof * .52, roof * .83, 2, 4.5, edge=.08)
            walls.wall(side, 0, 1, .05, 2.45, "#555d5b", .03)
            for i in range(round(side.length / 6)):
                side.box(model, (i + .5) / round(side.length / 6), .12, 1.15,
                         [.35, 2.8, .45], "#63716b")
        walls.wall(side, 0, 1, roof, roof + .72, "#b8bfc1")

    # A green circular hood and two exposed yellow escape stairs frame a doorway.
    for name in ("southwest", "south", "southeast", "east"):
        x, z = frame["anchors"][name]
        side = min(sides, key=lambda s: LineString([s.a, s.b]).distance(Point(x, z)))
        door = _Side([x, z], [x + side.dx / side.length, z + side.dz / side.length])
        door.box(model, 0, .35, 5.2, [7.6, 6.2, .5], "#41595e")
        for j in range(18):
            a, b = pi * j / 18, pi * (j + 1) / 18
            def rim(t, radius, depth):
                px, pz = door.at(radius * cos(t), depth)
                return [px, 3.5 + radius * sin(t), pz]
            walls.face("#146b55", [rim(a, 5.6, 1.8), rim(b, 5.6, 1.8),
                                    rim(b, 4.25, 1.8), rim(a, 4.25, 1.8)])
            walls.face("#217b63", [rim(a, 5.6, 0), rim(b, 5.6, 0),
                                    rim(b, 5.6, 1.8), rim(a, 5.6, 1.8)])
        door.box(model, 0, 2.1, 2.65, [8, .45, 4.2], "#abb0ab")
        for at in (-13, 13):
            for level in range(4):
                base = 1.0 + level * roof / 4
                door.box(model, at, .99, base, [4.1, .22, 2.25], "#7b8585")
                left, right = door.at(at - 1.9, 2), door.at(at + 1.9, 2)
                for first, last in ((left, right), (right, left)):
                    model.beam([first[0], base, first[1]],
                               [last[0], base + roof / 4, last[1]], .095, "#efb028")
            for edge in (-2.03, 2.03):
                door.box(model, at + edge, 2.04, roof / 2, [.22, roof + 2, .22], "#f2bd34")
            door.box(model, at, 1.15, roof + 1.2, [5.4, .55, 3.65], "#d9a83b")

    west, east = [frame["anchors"][name] for name in ("roof_west", "roof_east")]
    lantern = _Side(west, east)
    lantern.box(model, .5, 0, roof + 1.15, [lantern.length, 2.3, 5.8], "#536a70")
    for transverse in (-3.35, 3.35):
        eaves = [lantern.at(t, transverse) for t in (0, 1)]
        ridge = [lantern.at(t) for t in (0, 1)]
        walls.face("#788a96", [[p[0], roof + h, p[1]] for p, h in
                               [(eaves[0], 2.35), (eaves[1], 2.35), (ridge[1], 3.48), (ridge[0], 3.48)]])
    # Restrict estimated painted stalls to roof surface clear of mapped traffic aisles.
    free = Polygon(ring).buffer(-2)
    free = free.difference(LineString([west, east]).buffer(5))
    for line in frame["roof_aisles"]:
        free = free.difference(LineString(line).buffer(2.2))
    min_x, min_z, max_x, max_z = free.bounds
    for z in range(int(min_z), int(max_z), 7):
        for x in range(int(min_x), int(max_x), 3):
            stripe = LineString([(x, z-2.2), (x, z+2.2)])
            if free.covers(stripe):
                walls.face("#e3dcb3", [[x+d, roof+.035, z+e] for d,e in
                                           [(-.075,-2.2),(.075,-2.2),(.075,2.2),(-.075,2.2)]])
    walls.finish(model)
