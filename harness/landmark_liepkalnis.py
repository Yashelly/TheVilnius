"""Reconstruct the Liepkalnis football ground in pitch-aligned metres."""

from math import atan2, cos, hypot, pi, sin

from .landmark_next import _Surfaces


def liepkalnis_stadium(model, frame):
    anchors = frame["anchors"]
    cx, cz = anchors["centre"]
    dx, dz = anchors["south_goal"][0] - cx, anchors["south_goal"][1] - cz
    length = hypot(dx, dz)
    dx, dz = dx / length, dz / length
    east_x, east_z = dz, -dx
    width = ((anchors["east_touch"][0] - cx) * east_x
             + (anchors["east_touch"][1] - cz) * east_z)
    surfaces = _Surfaces()

    def point(u, v, h):
        return [cx + dx * u + east_x * v, h, cz + dz * u + east_z * v]

    def panel(u0, u1, v0, v1, height, color):
        surfaces.face(color, [point(u, v, height) for u, v in
                              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]])

    def line(u0, v0, u1, v1, thick=.17):
        du, dv = u1 - u0, v1 - v0
        scale = thick / (2 * hypot(du, dv))
        left, forward = dv * scale, -du * scale
        surfaces.face("#eef0d7", [point(u, v, .052) for u, v in
                      [(u0+left, v0+forward), (u1+left, v1+forward),
                       (u1-left, v1-forward), (u0-left, v0-forward)]])

    def arc(u0, radius, start, end):
        for i in range(48):
            a = start + (end - start) * i / 48
            b = start + (end - start) * (i + 1) / 48
            line(u0 + radius * cos(a), radius * sin(a),
                 u0 + radius * cos(b), radius * sin(b))

    panel(-length-3.5, length+3.5, -width-3, width+3, -.01, "#49714f")
    for strip in range(12):
        start = -length + strip * length / 6
        panel(start, start + length / 6, -width, width, .015, ("#487a50", "#497c51")[strip % 2])
    for side in (-1, 1):
        goal = side * length
        line(goal, -width, goal, width)
        line(-length, side * width, length, side * width)
        for depth, half_width in [(16.5, 20.16), (5.5, 9.16)]:
            edge = goal - side * depth
            line(edge, -half_width, edge, half_width)
            for sign in (-1, 1):
                line(goal, sign * half_width, edge, sign * half_width)
        spot = goal - side * 11
        panel(spot-.14, spot+.14, -.14, .14, .052, "#eef0d7")
        angle = pi if side == 1 else 0
        arc(spot, 9.15, angle-.91, angle+.91)
        for v in [-3.66, 3.66]:
            model.beam(point(goal, v, 0), point(goal, v, 2.44), .075, "#e5e5db")
            model.beam(point(goal, v, 2.44), point(goal+side*1.6, v, .15), .055, "#d5d7cf")
        model.beam(point(goal, -3.66, 2.44), point(goal, 3.66, 2.44), .075, "#f1f0e2")
    line(0, -width, 0, width)
    arc(0, 9.15, 0, 2*pi)

    # Club sections follow the long eastern touchline and the southern goal.
    def stand(transform, span, rows, sections, palette):
        for row in range(rows):
            near, far = row * .82, (row + 1) * .82
            level = .65 + row * .46
            for section in range(sections):
                a, b = -span / 2 + section * span / sections, -span / 2 + (section + 1) * span / sections
                def quad(along_a, along_b, d0, d1, h0, h1, color):
                    coords = [(along_a, d0, h0), (along_b, d0, h0),
                              (along_b, d1, h1), (along_a, d1, h1)]
                    surfaces.face(color, [point(*transform(x, y), h) for x, y, h in coords])
                quad(a, b, near, far, level, level, "#acaaa0")
                quad(a, b, near, near, level - .46, level, "#85857d")
                color = palette[section % len(palette)]
                quad(a+.60, b-.60, near+.22, far-.07, level+.15, level+.15, color)
                quad(a+.60, b-.60, far-.07, far-.07, level+.15, level+.41, color)
    stand(lambda u, depth: (u, width+4+depth), 2*length+3, 10, 5, ("#ba6054", "#d9b746"))
    stand(lambda v, depth: (length+4+depth, v), 2*width, 12, 3, ("#aaa7a0", "#b2a29a"))
    stand(lambda u, depth: (u, -width-3.5-depth), 2*length*.77, 7, 4, ("#749777", "#bad0b2"))
    # Roof and columns on the western touchline.
    cover = length*.79
    panel(-cover, cover, -width-11, -width-3.5, 6, "#899094")
    for index in range(8):
        u = -cover + 2*cover*index/7
        model.beam(point(u, -width-10.7, 0), point(u, -width-10.7, 6), .15, "#727a78")

    for u in (-length-5, length+5):
        for v in (-width-6, width+7):
            model.beam(point(u, v, 0), point(u, v, 18), .24, "#a2a3a0")
            model.box(point(u, v, 18), [3.4, 1.2, .4], "#656a65", yaw=-atan2(dz, dx))
            for lamp in (-1, 0, 1):
                model.sphere(point(u+lamp, v, 18.1), [.63, .6, .63], "#dddcc4")
    surfaces.finish(model)


def stadium_west_block(model, frame):
    """The mapped service wing at the rear of the covered touchline terrace."""
    from .landmark_next import _glazing, _sides
    surfaces = _Surfaces()
    surfaces.prism(frame["ring"], -1.6, 4.7, "#b8b8b0", "#828a8a")
    for side in _sides(frame["ring"]):
        if side.length > 6:
            _glazing(surfaces, side, 1.1, 3.5, 1, 3.1)
    surfaces.finish(model)
