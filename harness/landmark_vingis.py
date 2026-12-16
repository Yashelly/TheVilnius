"""First hothouse and boiler house at the Vingis Botanical Garden."""

from .gabled_hall import gabled_hall


def vingis_hothouse(model, frame):
    eave, peak = 1.65, 3.2
    p = gabled_hall(model, frame, eave, peak, "#b0c1ba", "#9ebbb9")
    for v in (0, 1):
        for i in range(13):
            u = i / 12
            model.beam(p(u, v, eave), p(u, .5, peak + .025), .045, "#625a50")
            model.beam(p(u, v, .54), p(u, v, eave), .05, "#756354")
        model.mesh([p(0, v, -.66), p(1, v, -.66), p(1, v, .72), p(0, v, .72)],
                   [[0, 1, 2], [0, 2, 3]], "#a89982")
        for t in (0, .50):
            model.beam(p(0, v + (.5-v)*t, eave+(peak-eave)*t),
                       p(1, v + (.5-v)*t, eave+(peak-eave)*t), .045, "#786d55")
    model.beam(p(0, .5, peak+.025), p(1, .5, peak+.025), .06, "#69665a")


def vingis_boiler_house(model, frame):
    p = gabled_hall(model, frame, 3.15, 5.85, "#c8b090", "#797c76")
    for v in (0, 1):
        lip = -.003 if v == 0 else 1.003
        for u, w, low, high in ((.27,.13,.0,2.4),(.72,.12,.87,2.15)):
            model.mesh([p(u-w/2, lip, low), p(u+w/2, lip, low), p(u+w/2, lip, high), p(u-w/2, lip, high)],
                       [[0,1,2],[0,2,3]], "#435456")
    # Brick chimney, with a projecting cap and two courses visible from the path.
    for y, h, width, colour in ((3.85,8.0,.95,"#b5a083"), (6.36,.18,1.15,"#90816e"),
                                (7.80,.24,1.19,"#928573")):
        model.box(p(.12,.49,y), [width,h,width],colour)


def song_stage(model, frame):
    """A suspended shell between a high front arch and a low curved back wall."""
    from .landmark_next import _Surfaces

    s = _Surfaces()
    s.prism(frame["ring"], -1.6, .48, "#908d88", "#c5c2ba")

    def point(t, depth, y):
        # Local along-stage distance and depth relative to the two arch feet.
        return (-5 + .991 * depth - .134 * t, y, -1 + .134 * depth + .991 * t)

    def shell(t, u):
        rise = 1 - t * t
        return point(t * 43, rise * (37 * u - 21),
                     6.8 + rise * (frame["height"] - 6.8) * u * u)

    for i in range(36):
        a, b = i / 18 - 1, (i + 1) / 18 - 1
        for j in range(9):
            u, v = j / 9, (j + 1) / 9
            color = "#c7d3dd" if i % 2 else "#b8c8d7"
            s.face(color, [shell(a, u), shell(b, u), shell(b, v), shell(a, v)])
        for end, radius in ((0, .46), (1, .79)):
            model.beam(shell(a, end), shell(b, end), radius, "#f3eee1")
        s.face("#756e64", [shell(a, 0), shell(b, 0),
                           point(43*b, -21*(1-b*b), .4), point(43*a, -21*(1-a*a), .4)])
        # Concrete choir terraces. The front follows the concave edge of the stage.
        def step(t, j, h):
            return point(t * (42 + j*.65), -18*(1-t*t) + j*2.35, 6.6 - h*.49)

        for j in range(12):
            s.face("#dedbd2", [step(a,j,j), step(b,j,j), step(b,j+1,j), step(a,j+1,j)])
            s.face("#8f8b82", [step(a,j+1,j), step(b,j+1,j), step(b,j+1,j+1), step(a,j+1,j+1)])
    for side in (-1, 1):
        model.beam(point(side*43, 0, .25), shell(side, 1), 1.35, "#e7e4da")
        model.beam(point(side*48, 28, .65), shell(side, 1), .65, "#edeae2")
    s.finish(model)
