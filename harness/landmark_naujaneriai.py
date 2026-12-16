"""Footprint-fitted, gameplay-scale model of the mapped manor house at Kryziokai."""

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Surfaces, _sides
from .landmark_palaces import _pitched


def kryziokai_manor(model, frame):
    """Model the reported 1934 manor house: raised stone base, steep roof, corner entry."""
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.08, preserve_topology=True)
    sides = [side for side in _sides(outline.exterior.coords) if side.length > 1.4]
    if len(sides) < 4:
        raise ValueError("Kryziokai manor needs a mapped building outline with four sides.")

    # The mapped outline fixes the plan. Heights and the roof are conservative visual estimates.
    estimated_height = float(frame.get("height") or 10.5)
    eave = max(6.4, min(8.2, estimated_height * 0.62))
    roof_rise = max(3.0, min(4.3, estimated_height - eave))
    stone = "#77746c"
    plaster = "#d8cbb8"
    trim = "#eee5d7"
    roof = "#754d43"

    surface.prism(outline.exterior.coords, -0.75, eave, plaster, roof)
    # Broad exposed rubble-stone basement records the raised, sloping-site character.
    for side in sides:
        surface.wall(side, 0, 1, -0.68, 0.72, stone, 0.12)
        surface.wall(side, 0, 1, 0.68, 0.88, trim, 0.10)
    _pitched(surface, outline, eave, roof_rise, roof)

    # Projecting front bay is aimed toward the explicit view anchor supplied by the catalog.
    # Its off-centre position and gabled crown make the silhouette readable at city scale.
    front_hint = frame["anchors"]["show_front"]
    front = min((side for side in sides if side.length > 8),
                key=lambda side: LineString([side.a, side.b]).distance(Point(front_hint)))
    bays = max(2, min(7, round(front.length / 2.7)))

    for side in sides:
        if side.length < 2.0:
            continue
        is_front = side is front
        for height, thickness in ((2.65, 0.13), (eave - 0.22, 0.22)):
            surface.wall(side, 0, 1, height, height + thickness, trim, 0.10)
        count = bays if is_front else max(1, round(side.length / 3.0))
        for index in range(count):
            at = (index + 0.5) / count
            width = min(1.42, side.length / count * 0.53)
            # Dark vertical windows with light lintels and sills, repeated on every elevation.
            for bottom in (1.05, 4.00):
                height = 1.72 if bottom < 2 else 1.83
                surface.wall(side, at - width / side.length / 2, at + width / side.length / 2,
                             bottom, bottom + height, "#45494a", 0.055)
                surface.wall(side, at - width / side.length * .62, at + width / side.length * .62,
                             bottom + height, bottom + height + .12, trim, 0.11)
                surface.wall(side, at - width / side.length * .62, at + width / side.length * .62,
                             bottom - .14, bottom, trim, 0.09)
            if is_front:
                # Subtle crossbars maintain legibility at normal gameplay distance.
                surface.wall(side, at - .05 / side.length, at + .05 / side.length, 1.05, 6.05, trim, .08)
                for level in (1.88, 4.91):
                    surface.wall(side, at - width / side.length / 2, at + width / side.length / 2,
                                 level, level + .07, trim, .08)

    # Keep offsets in the facade frame so the projecting bay, balcony and stair
    # follow the mapped bearing in both horizontal axes.
    u = .36
    width = min(front.length * .34, 4.2)
    span = width / (2 * front.length)
    front.box(model, u, .30, eave / 2, [width, eave, .68], plaster)
    front.box(model, u, .66, 1.52, [1.36, 2.38, .11], "#574237")
    front.box(model, u, .65, 4.77, [1.62, 2.25, .12], "#464b4f")
    front.box(model, u, 1.16, 3.54, [width, .22, 1.38], stone)
    front.box(model, u, 1.80, 4.42, [width, .10, .10], trim)
    for i in range(9):
        front.box(model, u + (i / 4 - 1) * span, 1.8, 4.02, [.08, .87, .08], trim)
    for sign in (-1, 1):
        front.box(model, u + span * sign, 1.2, 4.42, [.10, .10, 1.23], trim)
    for i in range(4):
        h = .60 - .15 * i
        front.box(model, u, .82 + i * .34, h / 2, [2.4, h, .35], stone)

    def point(v, y, depth):
        x, z = front.at(v, depth)
        return x, y, z

    apex = point(u, eave + 2.15, .66)
    back = point(u, eave + 2.15, -3.4)
    left, right = (point(u + sign * span, eave, .66) for sign in (-1, 1))
    surface.face(plaster, [left, right, apex])
    for edge, sign in ((left, -1), (right, 1)):
        surface.face(roof, [edge, apex, back, point(u + sign * span, eave, -3.4)])
        model.beam(edge, apex, .10, trim)
    front.box(model, u, .69, eave + .78, [.68, .74, .10], "#414748")
    model.sphere(point(u, eave + 1.12, .70), [.68, .62, .68], "#414748", 12)
    surface.finish(model)
