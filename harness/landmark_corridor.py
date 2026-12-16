"""Model the first power station and the Green House in the central district."""

from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import split

from .landmark_next import _Surfaces, _sides


def _pitched_roof(surfaces, ring, eaves, rise, color):
    outline = Polygon(ring)
    axis = max(_sides(outline.minimum_rotated_rectangle.exterior.coords), key=lambda s: s.length)
    cx, cz = outline.centroid.coords[0]
    dx, dz = axis.dx / axis.length, axis.dz / axis.length
    ridge = LineString([(cx - dx * 100, cz - dz * 100), (cx + dx * 100, cz + dz * 100)])
    width = max(ridge.distance(Point(x, z)) for x, z in ring)
    def height(x, z):
        return eaves + rise * (1 - abs((x - cx) * dz - (z - cz) * dx) / width)
    for half in split(outline, ridge).geoms:
        for triangle in constrained_delaunay_triangles(half).geoms:
            surfaces.face(color, [(x, height(x, z), z) for x, z in list(triangle.exterior.coords)[:3]])
        for side in _sides(half.exterior.coords):
            a, b = side.a, side.b
            surfaces.face(color, [(a[0], eaves, a[1]), (b[0], eaves, b[1]),
                                  (b[0], height(*b), b[1]), (a[0], height(*a), a[1])])


def green_house(model, frame):
    surfaces = _Surfaces()
    ring = frame["ring"]
    surfaces.prism(ring, -1.6, .75, "#8b8880", "#88877d")
    surfaces.prism(ring, .75, 4.1, "#426955", "#466a58")
    sides = _sides(ring)
    porch = max((s for s in sides if s.nz > 0), key=lambda s: s.length)
    for side in sides:
        for board in range(17):
            low = .85 + board * .19
            surfaces.wall(side, 0, 1, low, low + .025, "#355849", .02)
        bays = int(side.length / 2.8)
        for i in range(bays):
            mid = (i + .5) / bays
            if side is porch and abs(mid - .75) < .20:
                continue
            side.box(model, mid, .05, 2.48, [1.32, 1.64, .14], "#e7e1ca")
            side.box(model, mid, .13, 2.48, [1.06, 1.39, .07], "#495d63")
            side.box(model, mid, .19, 2.48, [.09, 1.4, .06], "#dedcc7")
            side.box(model, mid, .19, 2.72, [1.08, .08, .06], "#dedcc7")
    _pitched_roof(surfaces, ring, 4.1, 2.8, "#727b7a")
    porch.box(model, .73, .08, 1.84, [1.1, 2.18, .16], "#243e35")
    porch.box(model, .73, .82, .68, [2.4, .25, 1.7], "#b4b1a2")
    for step in range(4):
        top = .66 - .17 * step
        porch.box(model, .73, 1.77 + .3 * step, top / 2, [1.65, top, .31], "#aba69b")
    porch.box(model, .73, .9, 3.17, [2.75, .24, 2], "#677970")
    for dx in [-1, 1]:
        porch.box(model, .73 + dx / porch.length, 1.54, 1.93, [.12, 2.35, .12], "#446752")
    surfaces.finish(model)


def energy_hall(model, frame):
    surfaces = _Surfaces()
    ring = frame["ring"]
    height = frame["height"]
    # The low glazed lobby occupies the Rinktinės end of the mapped outline.
    # Split across the hall axis behind its mapped exterior door.
    door = Point(frame["anchors"]["entrance"])
    axis = max(_sides(ring), key=lambda side: side.length)
    ux, uz = axis.dx / axis.length, axis.dz / axis.length
    if ux < 0:
        ux, uz = -ux, -uz
    x, z = door.x - 8 * ux, door.y - 8 * uz
    cut = LineString([(x - 80 * uz, z + 80 * ux), (x + 80 * uz, z - 80 * ux)])
    sections = sorted(split(Polygon(ring), cut).geoms, key=lambda section: section.distance(door))
    lobby, hall = sections[0], max(sections[1:], key=lambda section: section.area)
    lobby_ring = lobby.exterior.coords
    surfaces.prism(lobby_ring, -1.4, 4.4, "#455965", "#666868")
    for side in _sides(lobby_ring):
        bays = max(1, round(side.length / 2.2))
        for i in range(bays):
            surfaces.wall(side, (i + .035) / bays, (i + .965) / bays, .28, 4.15, "#7896a3", .03)
        side.box(model, .5, .08, 4.36, [side.length, .36, .34], "#535c60")
    surfaces.prism(hall.exterior.coords, -1.5, height, "#e1dbc7", "#797d78")
    for side in _sides(hall.exterior.coords):
        bays = round(side.length / 4.2)
        for i in range(bays):
            mid = (i + .5) / bays
            side.box(model, mid, .10, height * .48, [2.3, height * .75, .21], "#5c5147")
            for row in range(1, 5):
                side.box(model, mid, .24, height * (.1 + row * .145), [2.3, .11, .08], "#a79576")
            side.box(model, mid, .24, height * .48, [.1, height * .75, .08], "#a79576")
        side.box(model, .5, .04, height - .12, [side.length, .36, .44], "#f2ead8")
        if side.length > 9:
            side.box(model, .5, -.18, height + .5, [side.length, .85, .13], "#8d9c9b")
    # Roof-mounted small wind generator, visible from Rinktinės Street.
    model.cylinder([-2, height + 1.5, -2], .11, .19, 3, "#a9afaa")
    for j in range(3):
        angle = j * 2 * pi / 3
        model.beam([-2, height + 3, -2], [-2 + cos(angle) * 2.1, height + 3 + sin(angle) * 2.1, -2],
                   .085, "#c8ceca")
    surfaces.finish(model)


def power_station_offices(model, frame):
    s = _Surfaces()
    ring = frame["ring"]
    height = 9.6
    s.prism(ring, -1.8, height, "#e8dfcb", "#615e5b")
    for side in _sides(ring):
        side.box(model, .5, .10, height - .18, [side.length, .4, .46], "#eee9dc")
        bays = int(side.length / 3.1)
        for i in range(bays):
            for level in range(3):
                y = 1.8 + level * 2.98
                side.box(model, (i + .5) / bays, .12, y, [1.35, 1.82, .16], "#eee9da")
                side.box(model, (i + .5) / bays, .22, y, [1.05, 1.58, .08], "#576064")
    _pitched_roof(s, ring, height, 1.65, "#6b6361")
    if "electra" in frame["anchors"]:
        x, z = frame["anchors"]["electra"]
        stone = "#eae3d5"
        model.box([x, 11.6, z], [3.7, 5.2, 3.7], stone, .76)
        for corner_x in (-1.35, 1.35):
            for corner_z in (-1.35, 1.35):
                px = x + corner_x * cos(.76) + corner_z * sin(.76)
                pz = z - corner_x * sin(.76) + corner_z * cos(.76)
                model.cylinder([px, 12.32, pz], .25, .31, 3.64, "#f5f0e2", 12)
        model.box([x, 14.28, z], [4.15, .36, 4.15], "#f6efe3", .76)
        model.cylinder([x, 14.99, z], 1.05, 1.85, 1.1, stone, 8)
        bronze = "#4e5954"
        model.cylinder([x, 16.23, z], .38, .78, 1.58, bronze, 12)
        model.sphere([x, 17.4, z], [.83, 1.26, .62], bronze)
        model.sphere([x, 18.21, z], [.57, .64, .52], bronze)
        model.beam([x, 17.64, z], [x - .85, 18.52, z + .16], .14, bronze)
        model.beam([x - .85, 18.52, z + .16], [x - .85, 18.96, z + .16], .08, bronze)
        model.sphere([x - .85, 19.1, z + .16], [.3, .36, .3], "#daceaa")
    s.finish(model)


CORRIDOR_RECIPES = dict(energy_hall=energy_hall, power_station_offices=power_station_offices, green_house=green_house)
