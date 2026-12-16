"""Model the Kudirka memorial at its mapped point, in local metres."""

from math import cos, pi, sin

from .landmark_next import _Surfaces


def kudirka_memorial(model, frame):
    surface = _Surfaces()
    # Two tapered granite piers flank a recessed inscription panel and open crown.
    def pier(x0, x1, top0, top1):
        bottom = [(x0, .4, -.49), (x1, .4, -.49), (x1, .4, .49), (x0, .4, .49)]
        top = [(top0, 12.5, -.49), (top1, 12.5, -.49), (top1, 12.5, .49), (top0, 12.5, .49)]
        for i in range(4):
            j = (i + 1) % 4
            surface.face("#505555" if i % 2 == 0 else "#414746", [bottom[i], bottom[j], top[j], top[i]])
        surface.face("#747a77", top)

    model.cylinder([0, .12, .5], 5.2, 5.3, .24, "#825952", sides=48)
    # The rose-granite bank rises behind the figure, with a central projecting step.
    for i in range(48):
        points = []
        for j in (i, i + 1):
            t = 2 * pi * j / 48
            x, z = 3.85 * cos(t), 3.10 * sin(t)
            points.append((x, .70 - .135 * z, z + .3))
        a, b = points
        surface.face("#9b716a", [(0, .70, .3), b, a])
        surface.face("#835f59", [a, b, (b[0], .22, b[2]), (a[0], .22, a[2])])
    model.box([0, .43, 2.45], [1.50, .58, 2.25], "#a07870")
    pier(-1.85, -.48, -.82, -.44)
    pier(.48, 1.85, .44, .82)
    model.box([0, 9.5, 0], [1.52, 1.12, .98], "#575b58")
    model.box([0, 10.37, 0], [.45, 3.9, .64], "#444b4c")
    model.box([0, 4.7, -.16], [.96, 8.3, .19], "#3e5050")
    for row in range(24):
        model.box([0, 2.45 + row * .235, -.052], [.64 - (row % 3) * .056, .038, .017], "#96a19b")
    surface.finish(model)

    # A standing bronze figure in a long coat, facing the avenue.
    bronze = "#597069"
    for side in (-1, 1):
        x = side * .24
        model.sphere([x, .80, 2.23], [.32, .20, .58], "#49534d")
        model.beam([x, .84, 2.13], [side*.18, 2.18, 2.03], .14, bronze)
        model.beam([side*.38, 3.50, 2.0], [side*.48, 2.97, 2.02], .125, bronze)
        model.beam([side*.48, 2.97, 2.02], [side*.45, 2.48, 2.13], .103, bronze)
        model.sphere([side*.45, 2.40, 2.13], [.17, .24, .17], bronze)

    coat = _Surfaces()
    rings = []
    for y, rx, rz in [(1.87,.52,.33), (2.19,.50,.31), (2.89,.36,.25),
                       (3.40,.44,.28), (3.63,.37,.22), (3.72,.17,.15)]:
        rings.append([(rx*cos(i*pi/6), y, 2.01 + rz*sin(i*pi/6)) for i in range(12)])
    for lower, upper in zip(rings, rings[1:]):
        for i in range(12):
            j = (i+1) % 12
            coat.face(bronze, [lower[j], lower[i], upper[i], upper[j]])
    for side in (-1, 1):
        coat.face("#71827b", [(side*.16,3.69,2.14), (side*.30,3.47,2.22),
                              (side*.19,3.40,2.26), (0,3.11,2.30)])
    coat.finish(model)
    model.sphere([0, 3.99, 2.04], [.45, .60, .43], "#63716a")
    model.sphere([0, 4.18, 2.00], [.47, .28, .45], "#444f48")
    model.sphere([0, 3.98, 2.25], [.115,.16,.12], "#64716a")
