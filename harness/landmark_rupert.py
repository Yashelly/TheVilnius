"""Timber-clad Rupert residency studios and gallery at Valakampiai."""

from .landmark_next import _Surfaces


def rupert_centre(model, frame):
    surfaces = _Surfaces()
    nw, ne, se = (frame["anchors"][corner] for corner in ("north_west", "north_east", "south_east"))

    def vertex(u, v, height):
        return (nw[0] + u * (ne[0] - nw[0]) + v * (se[0] - ne[0]), height,
                nw[1] + u * (ne[1] - nw[1]) + v * (se[1] - ne[1]))

    def face(color, *points):
        surfaces.face(color, [vertex(*p) for p in points])

    def panel(color, start, end, bottom, top):
        face(color, (*start, bottom), (*end, bottom), (*end, top), (*start, top))

    timber, shaded, boards = "#bda387", "#947c65", "#a68e75"
    glass, mullion, roof = "#526369", "#484b47", "#a9a7a0"
    surfaces.prism(frame["ring"], -1.6, 4.65, timber, "#87847b")

    # Vertical lower-storey slats and slit windows run below the studio bays.
    for u, end in ((-.002, .874), (1.002, 1)):
        for i in range(round(85 * end)):
            v = i / 85
            panel(boards, (u, v), (u, v + .0027), -.1, 4.6)
        for i in range(7):
            v = (.05 + i * .128) * end
            panel(glass, (u * 1.002 - .001, v), (u * 1.002 - .001, v + .027), .12, 4.05)

    # Close the upper corridor between two rows of private studios.
    for u in (.38, .52):
        panel(timber, (u, .015), (u, .878), 4.64, 7.3)
    for v in (.015, .878):
        panel(timber, (.38, v), (.52, v), 4.64, 7.3)
    face(roof, (.38, .015, 7.3), (.52, .015, 7.3), (.52, .878, 7.3), (.38, .878, 7.3))

    # Aerial roof stripes terminate on alternate sides of the central service spine.
    for edge, start, end in ((0, .065, .874), (1, .0, 1)):
        spine = .455
        increment = (end - start) / 4
        for i in range(4):
            near = start + i * increment
            far = near + increment * .68
            height = 10.1
            base = 4.64
            for v in (near, far):
                face(timber, (edge, v, base), (spine, v, base),
                     (spine, v, 7.4), (edge, v, height))
                for board in range(1, 21):
                    t = board / 22
                    u = edge + (spine - edge) * t
                    exposed_v = v - .0007 if v == near else v + .0007
                    panel(boards, (u, exposed_v), (u + .0013, exposed_v), base, height - 2.7 * t)
            face(roof, (edge, near, height), (edge, far, height),
                 (spine, far, 7.4), (spine, near, 7.4))
            panel(timber, (edge, near), (edge, far), base, height)
            outside = edge + (.0018 if edge else -.0018)
            panel(mullion, (outside, near + .012), (outside, far - .012), 4.91, height - .24)
            outside += .001 if edge else -.001
            panel(glass, (outside, near + .018), (outside, far - .018), 5.06, height - .38)
            panel(mullion, (outside, near + .018), (outside, far - .018), 6.75, 6.84)
            # Recessed flat terraces between the projecting glazed studio ends.
            if i < 3:
                panel(glass, ((edge + spine) / 2, far), ((edge + spine) / 2, near + increment), base, 7.15)
    # The wider entrance end and its single tall opening overlook the former turning loop.
    panel(timber, (.455, 1), (1, 1), 4.63, 8.3)
    face(roof, (.455, 1, 8.3), (1, 1, 8.3), (1, .94, 8.45), (.455, .94, 8.45))
    panel(glass, (.70, 1.002), (.775, 1.002), .05, 7.67)
    panel(mullion, (.70, 1.003), (.775, 1.003), 3.65, 3.94)
    # Broad north gallery glass and a timber-sided stair/ramp visible from the garden.
    panel(glass, (.015, -.002), (.978, -.002), .1, 4.43)
    for i in range(12):
        u = .025 + i * .082
        panel(mullion, (u, -.003), (u + .005, -.003), .1, 4.44)
    for u in (.433, .514):
        face(timber, (u, -.004, 4.48), (u, -.33, .09),
             (u, -.33, .98), (u, -.004, 5.45))
    face(shaded, (.433, -.004, 4.48), (.514, -.004, 4.48),
         (.514, -.33, .09), (.433, -.33, .09))
    surfaces.finish(model)
