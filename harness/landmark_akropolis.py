"""Vilnius Akropolis retail hall, freestanding sign frame and covered shopping arcade."""

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Side, _Surfaces, _glazing, _sides


def akropolis_hall(model, frame):
    surface = _Surfaces()
    roof = frame["height"]
    ring = frame["ring"]
    anchors = frame["anchors"]
    surface.prism(ring, -2.5, roof, "#854c3b", "#d0ccc0")
    # The expanded eastern hall has a darker membrane visible in the orthophoto.
    eastern = Polygon([anchors[k] for k in ("seam_north", "north_corner", "east_corner",
                                             "south_corner", "seam_south")]).intersection(Polygon(ring))
    surface.roof(eastern.exterior.coords, roof + .05, "#8d9090")
    sides = _sides(ring)
    for wall in sides:
        surface.wall(wall, 0, 1, .2, 1.0, "#b5b4ac", .08)
        surface.wall(wall, 0, 1, roof - .45, roof + .12, "#bebbb1", .10)
        if wall.length > 10:
            surface.wall(wall, 0, 1, 2.8, 3.2, "#c2b9a6", .05)
            # Fine horizontal joints in the brick-coloured exterior panels.
            for course in range(6, int(roof), 2):
                surface.wall(wall, 0, 1, course, course + .09, "#77483b", .035)
        if wall.nx < -.15 and wall.nz < -.4:
            surface.wall(wall, 0, 1, .3, 5.4, "#81949a", .06)
            _glazing(surface, wall, .35, 5.4, 2, 3.0, .025, .09)
    for label, coords in anchors.items():
        if not label.startswith("entrance_"):
            continue
        position = Point(coords)
        wall = min(sides, key=lambda face: LineString([face.a, face.b]).distance(position))
        door = _Side(coords, [coords[0] + wall.dx, coords[1] + wall.dz])
        door.box(model, 0, .6, 2.1, [7.6, 4.2, 1.4], "#38525a")
        for along in (-2.5, 0, 2.5):
            door.box(model, along / door.length, 1.32, 1.95, [.16, 3.9, .15], "#b9b4a0")
        door.box(model, 0, 1.0, 4.35, [8.8, .55, 3.1], "#a3523b")
    front = _Side(anchors["front_west"], anchors["front_east"])
    for along, inset in ((.09, 21), (.24, 21), (.32, 63), (.55, 62), (.72, 94), (.88, 34)):
        front.box(model, along, -inset, roof + .65, [5.4, 1.3, 3.3], "#a3a29b")
    office = _Side(anchors["office_west"], anchors["office_east"])
    office_ring = [office.at(0), office.at(1), office.at(1, -14), office.at(0, -14)]
    surface.prism(office_ring, roof, roof + 10, "#9d5949", "#a9a9a0")
    for wall in _sides(office_ring):
        if wall.length > 20:
            _glazing(surface, wall, roof + .6, roof + 9.5, 3, 4.3, .035, .06)
    for at in (.02, .38, .77):
        office.box(model, at, .1, roof + 5.4, [1.1, 11.6, 1.1], "#a84d39")

    # Open steel sign gantry spanning the arrival lane by the west end of the arcade.
    gantry = _Side(anchors["gantry_road"], anchors["gantry_wall"])
    for at in (.04, .96):
        x, z = gantry.at(at)
        model.cylinder([x, 4.75, z], .78, .83, 9.5, "#a9a9a3")
    for depth in (-.85, .85):
        for h in (9, 12.8):
            gantry.box(model, .5, depth, h, [gantry.length, .22, .21], "#c9c8c0")
        for bay in range(10):
            a, b = gantry.at(bay / 10, depth), gantry.at((bay + 1) / 10, depth)
            model.beam([a[0], 9, a[1]], [b[0], 12.8, b[1]], .11, "#b9bdbb")
            model.beam([a[0], 12.8, a[1]], [b[0], 9, b[1]], .10, "#b9bdbb")
    # Keep the frame open. The thin muted red line is a distant colour cue, without lettering.
    gantry.box(model, .5, 0, 11.25, [gantry.length * .77, .44, 1.45], "#ab443b")
    for i in range(10):
        left = gantry.at(i / 10, -.84)
        right = gantry.at((i+1) / 10, .84)
        model.beam([left[0], 12.78, left[1]], [right[0], 12.78, right[1]], .095, "#9d9f9e", 4)
    for i in range(11):
        gantry.box(model, i / 10, 0, 12.8, [.21, .22, 1.85], "#bbbdb8")
    surface.finish(model)


def akropolis_arcade(model, frame):
    roof = frame["height"]
    surface = _Surfaces()
    surface.prism(frame["ring"], roof - 1.05, roof, "#a39782", "#c5c2b9")
    outer = _Side(frame["anchors"]["outer_west"], frame["anchors"]["outer_east"])
    for i in range(17):
        at = (i + .4) / 17
        outer.box(model, at, -.75, roof / 2 - .8, [1.12, roof + .25, 1.15], "#dfcba9")
        outer.box(model, at, -.75, roof - 1.18, [2.05, .70, 2.05], "#b9aa94")
    surface.finish(model)
