"""Open roadside shrine under a red gable at Užusienis."""

from .landmark_next import _Surfaces, _sides
from .landmark_church_clubhouse import _cross


def uzusienis_chapel(model, frame):
    surface = _Surfaces()
    ring = frame["ring"]
    sides = _sides(ring)
    if len(sides) != 4:
        raise ValueError("Expected the four mapped corners of the shelter")
    south = max(sides, key=lambda side: side.nz)
    north = min(sides, key=lambda side: side.nz)
    eave, peak = 2.92, 4.93
    metal, tile, paving = "#803631", "#be5041", "#ada398"
    surface.prism(ring, -.48, .11, "#8a837c", paving)

    def at(u, v, y):
        # The outward-facing walls run in opposite directions.
        a, b = south.at(u), north.at(1 - u)
        return a[0] + v * (b[0] - a[0]), y, a[1] + v * (b[1] - a[1])

    for end in (0, 1):
        a, b = at(end, 0, eave), at(end, 1, eave)
        surface.face(tile, [a, b, at(.5, 1, peak), at(.5, 0, peak)])
        model.beam(a, b, .11, metal)
        u = .07 if end == 0 else .93
        for v in (.04, .5, .96):
            model.beam(at(u, v, .09), at(u, v, eave + .24), .095, metal)
        for v in (0, .25, .5, .75, 1):
            model.beam(at(end, v, eave - .03), at(.5, v, peak - .03), .085, metal)
        model.beam(at(u, .04, .88), at(u, .96, .88), .045, metal)
        model.beam(at(u, .04, .88), at(.5 + (u - .5) * .34, .04, .88), .045, metal)
    model.beam(at(.5, 0, peak), at(.5, 1, peak), .09, metal)
    # Freestanding cross and altar visible through the open gable.
    x, _, z = at(.5, .68, 0)
    _cross(model, x, z, .1, 3.65, south)
    for level, size, color in ((.50, [1.50, .78, .65], "#836548"), (.95, [1.83, .14, .8], "#d9cec0")):
        model.box(at(.5, .53, level), size, color, south.yaw)
    surface.finish(model)
