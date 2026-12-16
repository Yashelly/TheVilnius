"""Gameplay-scale model of the Angel of Užupis and its stone pedestal."""

from math import cos, radians, sin, tau


def uzupis_angel(model, spec):
    stone = "#c8c0ad"
    moulding = "#d9d0bc"
    bronze = "#5b594d"
    feathers = "#676456"
    gold = "#b19453"
    column_height = spec["column_height_m"]
    figure_scale = spec["figure_height_m"] / 4
    if column_height <= 1.4 or figure_scale <= 0:
        raise ValueError("The Angel needs a positive figure and a column above its mouldings")

    model.cylinder([0, .08, 0], .71, .76, .16, stone)
    model.cylinder([0, .27, 0], .54, .62, .22, moulding)
    model.cylinder([0, .53, 0], .36, .51, .30, stone)
    shaft_height = column_height - 1.20
    model.cylinder([0, .68 + shaft_height / 2, 0], .29, .36, shaft_height, stone)
    model.cylinder([0, column_height - .37, 0], .42, .30, .30, moulding)
    model.cylinder([0, column_height - .15, 0], .45, .45, .14, stone)
    model.cylinder([0, column_height - .04, 0], .37, .44, .08, moulding)

    angle = radians(spec["yaw_deg"])

    def point(x, y, z):
        return [figure_scale * (x * cos(angle) - z * sin(angle)),
                column_height + figure_scale * y,
                figure_scale * (x * sin(angle) + z * cos(angle))]

    def sphere(center, size, color, sides=16):
        model.sphere(point(*center), [dimension * figure_scale for dimension in size], color, sides)

    def beam(start, end, radius, color):
        model.beam(point(*start), point(*end), radius * figure_scale, color, 12)

    sphere((0, .35, 0), (.76, .72, .76), gold, 20)
    # The robe twists from a narrow ankle to a leaning torso. Adjacent ribs form folds.
    rings = [
        (-.12, .66, -.03, .14, .12),
        (-.21, .94, -.20, .25, .20),
        (-.22, 1.29, -.17, .39, .25),
        (-.10, 1.70, -.12, .34, .24),
        (.04, 2.10, 0, .24, .24),
        (.12, 2.48, .11, .33, .24),
        (.17, 2.70, .12, .34, .23),
        (.22, 2.81, .15, .16, .15),
    ]
    sides = 16
    robe = []
    for x, y, z, width, depth in rings:
        for i in range(sides):
            step = tau * i / sides
            fold = 1 if i % 2 == 0 else .86
            robe.append(point(x + width * fold * cos(step), y, z + depth * fold * sin(step)))
    faces = []
    for ring in range(len(rings) - 1):
        for i in range(sides):
            a = sides * ring + i
            b = sides * ring + (i + 1) % sides
            faces.extend([[a, a + sides, b], [b, a + sides, b + sides]])
    model.mesh(robe, faces, bronze)

    beam((.20, 2.73, .14), (.27, 2.94, .22), .115, bronze)
    sphere((.27, 3.03, .22), (.39, .49, .39), bronze)
    sphere((.25, 3.12, .12), (.48, .36, .42), feathers)
    sphere((.30, 3.04, .40), (.11, .10, .13), bronze)

    near_hand = (.36, 3.11, .70)
    far_hand = (.42, 3.32, 1.00)
    for shoulder, elbow, hand in [
        ((-.12, 2.66, .16), (-.21, 2.88, .53), near_hand),
        ((.43, 2.65, .14), (.64, 2.98, .62), far_hand),
    ]:
        beam(shoulder, elbow, .13, bronze)
        beam(elbow, hand, .094, bronze)
        sphere(hand, (.17, .19, .18), bronze)

    mouth = (.30, 3.06, .41)
    trumpet_neck = (.47, 3.48, 1.22)
    trumpet_bell = (.55, 3.66, 1.53)
    beam(mouth, trumpet_neck, .048, gold)
    beam(trumpet_neck, trumpet_bell, .083, gold)
    sphere(trumpet_bell, (.27, .21, .21), gold)

    # Overlapping feather blades leave a broken trailing silhouette under each wing.
    for side, spread, rise in [(-1, 1.08, .08), (1, 1.13, -.09)]:
        def wing(x, y, z):
            return point(side * x * spread, y + rise * x, z)

        root = [wing(.11, 2.54, -.02), wing(.56, 3.05, -.30)]
        model.beam(*root, .115 * figure_scale, bronze, 12)
        core = [wing(*v) for v in [(.11, 2.54, -.02), (.56, 3.17, -.32),
                                   (1.03, 3.57, -.52), (1.41, 3.49, -.62),
                                   (1.20, 3.00, -.50), (.48, 2.29, -.34)]]
        model.mesh(core, [[0, 1, 5], [1, 4, 5], [1, 2, 4], [2, 3, 4]], bronze)
        for i in range(7):
            root_x = .46 + .12 * i
            root_y = 2.92 + .081 * i
            tip_x = .60 + .16 * i
            tip_y = 1.85 + .25 * i
            blade = [wing(root_x - .09, root_y, -.37),
                     wing(root_x + .13, root_y + .04, -.44),
                     wing(tip_x, tip_y, -.60 - .04 * i),
                     wing(root_x + .10, (root_y + tip_y) / 2, -.51 - .02 * i)]
            model.mesh(blade, [[0, 1, 3], [0, 3, 2], [1, 2, 3]], feathers if i % 2 == 0 else bronze)
