"""Original meshes for the Trinapolis church and Antakalnis manor."""

from shapely.geometry import Polygon

from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def trinapolis_church(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["north_front"], anchors["south_front"])
    surface = _Surfaces()
    plaster, trim, tile, metal = "#e5d7a8", "#f0e9d4", "#a14e38", "#33363a"
    nave = Polygon(frame["ring"]).minimum_rotated_rectangle
    surface.prism(nave.exterior.coords, -1.6, 12.6, plaster, tile)
    _pitched(surface, nave, 12.6, 6.7, tile)
    for side in _sides(nave.exterior.coords):
        if side.length > front.length + 2:
            for fraction in (0.23, 0.48, 0.73):
                _arch(surface, side, fraction, 1.65, 5.2, 9.1, "#60625a", 0.055)

    front.box(model, 0.5, -0.11, 12.42, [20.7, 0.52, 0.69], trim)
    front.box(model, 0.5, -0.11, 5.7, [20.7, 0.42, 0.65], trim)
    _arch(surface, front, 0.5, 3.1, -0.2, 4.65, "#69645b", 0.10)
    _arch(surface, front, 0.5, 2.45, 6.63, 10.1, "#565952", 0.10)
    _pediment(surface, front, 0.5, 4.7, 10.35, 1.25, trim, 0.20)
    _pediment(surface, front, 0.5, 10.2, 12.63, 5.4, trim, 0.13)
    _pediment(surface, front, 0.5, 8.9, 12.81, 4.48, plaster, 0.20)
    x, z = front.at(0.5, 0.25)
    model.sphere([x, 15.32, z], [0.63, 0.63, 0.12], "#5c5b52")
    x, z = front.at(0.5, -0.1)
    _cross(model, x, z, 17.93, 1.5, front)

    for fraction in (0.15, 0.85):
        x, z = front.at(fraction, -2.35)
        model.box([x, 8.7, z], [5.1, 8.0, 4.9], plaster, front.yaw)
        model.box([x, 12.63, z], [5.34, 0.44, 5.15], trim, front.yaw)
        model.box([x, 14.43, z], [4.23, 3.62, 4.3], plaster, front.yaw)
        model.box([x, 16.23, z], [4.4, 0.31, 4.45], trim, front.yaw)
        for offset in (-0.11, 0.11):
            front.box(model, fraction + offset, 0.20, 9.05, [0.38, 6.15, 0.40], trim)
        _arch(surface, front, fraction, 1.42, 6.84, 9.55, "#625c4e", 0.16)
        x_aperture, z_aperture = front.at(fraction, 0.16)
        model.sphere([x_aperture, 11.02, z_aperture], [0.43, 0.43, 0.16], "#5a574c")
        belfry = _Side(
            front.at(fraction - 0.098, -0.194), front.at(fraction + 0.098, -0.194)
        )
        _arch(surface, belfry, 0.5, 1.37, 13.22, 15.85, "#4f4f4a", 0.14)
        _cap(
            surface,
            x,
            z,
            [
                (2.32, 16.31),
                (2.24, 16.93),
                (1.84, 17.64),
                (1.17, 18.21),
                (0.53, 18.52),
                (0.43, 19.2),
                (0.62, 19.52),
                (0.66, 19.86),
                (0.37, 20.25),
                (0.08, 20.52),
            ],
            metal,
            16,
        )
        _cross(model, x, z, 20.49, 1.53, front)
    surface.finish(model)


def antakalnis_manor(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["front_north"], anchors["front_south"])
    surface = _Surfaces()
    timber, wood, roof, trim = "#685040", "#5a4031", "#777676", "#d9d4ba"
    outline = Polygon(frame["ring"])
    main = outline.minimum_rotated_rectangle
    core = [front.at(0), front.at(1), front.at(1, -15.9), front.at(0, -15.9)]
    surface.prism(outline.exterior.coords, -1.05, 3.65, timber, timber)

    # The roof changes pitch at the sill line above the two inset dormers.
    upper = [
        front.at(0.09, -2.0),
        front.at(0.91, -2.0),
        front.at(0.91, -13.9),
        front.at(0.09, -13.9),
    ]
    for index, (outer_a, inner_a) in enumerate(zip(core, upper)):
        outer_b, inner_b = core[(index + 1) % 4], upper[(index + 1) % 4]
        surface.face(
            roof,
            [
                (outer_a[0], 3.65, outer_a[1]),
                (outer_b[0], 3.65, outer_b[1]),
                (inner_b[0], 6.92, inner_b[1]),
                (inner_a[0], 6.92, inner_a[1]),
            ],
        )
    _pitched(surface, Polygon(upper), 6.92, 1.65, roof)

    for side in _sides(main.exterior.coords):
        for row in range(13):
            level = 0.79 + 0.21 * row
            surface.wall(side, 0, 1, level, level + 0.025, wood, 0.04)
        for index in range(round(side.length / 4)):
            count = round(side.length / 4)
            if count % 2 and index == count // 2:
                continue
            _window(surface, side, (index + 0.5) / count, 1.0, 1.11, 1.80)

    gable = _Side(front.at(0.32, 0.94), front.at(0.68, 0.94))
    surface.prism(
        [gable.a, gable.b, gable.at(1, -5.2), gable.at(0, -5.2)],
        3.53,
        6.9,
        timber,
        roof,
    )
    _pediment(surface, gable, 0.5, gable.length, 6.91, 2.23, timber, 0.055)
    for index in range(8):
        level = 7.0 + index * 0.24
        inset = (level - 6.91) / 4.46
        surface.wall(gable, inset, 1 - inset, level, level + 0.032, wood, 0.074)
    _pitched(
        surface,
        Polygon([gable.a, gable.b, gable.at(1, -5.2), gable.at(0, -5.2)]),
        6.95,
        2.15,
        roof,
    )
    for fraction in (0.26, 0.74):
        _window(surface, gable, fraction, 0.89, 4.68, 1.5)
    recessed_front = _Side(front.at(0, -0.49), front.at(1, -0.49))
    for fraction in (0.18, 0.82):
        front.box(model, fraction, -0.77, 5.12, [1.32, 1.92, 0.53], trim)
        _window(surface, recessed_front, fraction, 0.84, 4.56, 1.16)
    for fraction in (0.26, 0.75):
        front.box(model, fraction, -6.94, 8.45, [0.64, 1.75, 0.76], "#a49472")

    porch = _Side(front.at(0.388, 2.48), front.at(0.612, 2.48))
    porch_ring = [porch.a, porch.b, porch.at(1, -2.75), porch.at(0, -2.75)]
    _pitched(surface, Polygon(porch_ring), 3.15, 1.2, roof)
    _pediment(surface, porch, 0.5, porch.length, 3.15, 1.23, wood, 0.025)
    surface.wall(front, 0.43, 0.57, -0.1, 2.69, "#382b26", 0.105)
    for position in (0.03, 0.97):
        porch.box(model, position, 0, 1.62, [0.2, 3.23, 0.23], wood)
        ax, az = porch.at(position, 0.12)
        bx, bz = porch.at(0.5, 0.12)
        model.beam([ax, 2.65, az], [bx, 3.45, bz], 0.08, timber)
    surface.finish(model)


RECIPES = {"trinapolis_church": trinapolis_church, "antakalnis_manor": antakalnis_manor}
