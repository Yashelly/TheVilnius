"""The preserved deportation train and exhibition canopy at Naujoji Vilnia station."""

import math


def memorial_train(model, frame):
    ring = frame["ring"]
    edges = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(ring, ring[1:])]
    dx, dz = max(edges, key=lambda e: math.hypot(*e))
    length = math.hypot(dx, dz)
    orientation = 1 if dx > 0 else -1
    dx, dz = dx * orientation / length, dz * orientation / length
    half_width = max(abs(-x * dz + z * dx) for x, z in ring)
    yaw = -math.atan2(dz, dx)

    def point(u, v, h):
        return [u * dx - v * dz, h, u * dz + v * dx]

    def box(u, v, h, long, wide, high, color):
        model.box(point(u, v, h), [long, high, wide], color, yaw)

    def beam(a, b, radius, color, sides=8):
        model.beam(point(*a), point(*b), radius, color, sides)

    def wheels(axles, radius):
        for axle in axles:
            for sign in (-1, 1):
                beam((axle, sign * .72, radius + .22), (axle, sign * .88, radius + .22),
                     radius, "#333535", 16)

    # A short length of isolated display track rests on the rectangular exhibition base.
    box(0, 0, .04, length, half_width * 2, .08, "#90877b")
    for u in range(-18, 19):
        box(u, 0, .12, .23, 2.45, .13, "#65564b")
    for v in (-.76, .76):
        box(0, v, .21, length - 1, .10, .11, "#696765")

    for u in (-12.7, -3.1):
        wheels([u - 3.15, u + 3.15], .43)
        box(u, 0, 1.02, 8.95, 2.55, .30, "#363336")
        box(u, 0, 2.35, 8.8, 2.64, 2.35, "#955745")
        box(u, 0, 3.59, 9.05, 2.81, .22, "#837a71")
        box(u, 0, 3.74, 8.98, 1.85, .12, "#90847a")
        for sign in (-1, 1):
            v = sign * 1.33
            for post in (-4.2, -2.05, 2.05, 4.2):
                box(u + post, v, 2.34, .095, .08, 2.25, "#654239")
            for h in (1.62, 2.07, 2.52, 2.97):
                box(u, v, h, 8.68, .035, .034, "#754636")
            box(u, v + sign * .035, 2.28, 1.94, .08, 2.12, "#764431")
            box(u, v + sign * .09, 3.33, 2.35, .10, .10, "#584038")
            for offset in (-3.06, 3.03):
                box(u + offset, v + sign * .04, 2.91, .61, .10, .53, "#3c3631")

    # The tender sits between the second freight wagon and the engine's enclosed cab.
    wheels([3.06, 5.32], .43)
    box(4.2, 0, 1.05, 4.01, 2.42, .38, "#383838")
    box(4.2, 0, 1.91, 3.85, 2.34, 1.46, "#393d3b")
    wheels([7.5, 9.95, 12.35], .75)
    wheels([15.49], .43)
    box(11.62, 0, 1.21, 10.85, 2.36, .34, "#333737")
    box(7.98, 0, 2.51, 2.69, 2.48, 2.30, "#323c3a")
    box(7.98, 0, 3.76, 2.99, 2.77, .23, "#343635")
    for sign in (-1, 1):
        box(7.99, sign * 1.25, 2.98, 1.3, .06, .87, "#82918d")
        beam((7.5, sign * .94, .78), (12.36, sign * .94, .78), .11, "#9d7567")
    beam((9.25, 0, 2.43), (16.15, 0, 2.43), .91, "#38403e", 20)
    beam((15.98, 0, 2.43), (16.32, 0, 2.43), .93, "#252a2a", 20)
    for u in (10.45, 12.56):
        model.sphere(point(u, 0, 3.32), [.7, .60, .70], "#383e3c")
    model.cylinder(point(15.27, 0, 3.60), .33, .24, .81, "#292f2f")
    model.cylinder(point(15.27, 0, 4.01), .40, .34, .13, "#343837")
    box(16.46, 0, 1.29, .26, 2.71, .35, "#7d4336")

    for step in range(5):
        h = .18 * (step + 1)
        box(-3.1, 3.02 - step * .27, h, 1.34, .32, .10, "#aaa9a1")
    for u in (-3.78, -2.42):
        beam((u, 3.07, .13), (u, 3.07, 1.13), .04, "#adaea6")
        beam((u, 3.07, 1.13), (u, 1.72, 1.99), .04, "#adaea6")

    # Thin mullions and glazing edges keep the rolling stock visible under the canopy.
    half_length = length / 2 - .18
    span = half_width - .15
    for i in range(8):
        u = -half_length + i * (2 * half_length / 7)
        for v in (-span, span):
            box(u, v, 2.66, .22, .21, 5.32, "#805343")
            box(u, v, .12, .37, .36, .18, "#8c8375")
        box(u, 0, 5.37, .24, 2 * span + .2, .25, "#885846")
    for v in (-span, span):
        box(0, v, 5.26, 2 * half_length, .15, .16, "#785446")
        box(0, v, 2.35, 2 * half_length, .055, .065, "#9ba9a4")
        for i in range(14):
            u = -half_length + (i + .5) * 2 * half_length / 14
            box(u, v, 3.79, .04, .045, 2.87, "#9faea9")
    for v in (-span / 2, span / 2):
        box(0, v, 5.18, 2 * half_length, .065, .065, "#9eaaa5")
