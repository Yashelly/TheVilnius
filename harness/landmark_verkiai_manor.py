"""Recognizable, footprint-fitted exterior models for Verkiai's paired offices."""

from shapely.geometry import Polygon

from .landmark_next import _Side, _sides, _Surfaces
from .landmark_palaces import _pitched


def _band(surface, side, height, color, depth=0.16):
    surface.wall(side, 0, 1, height, height + 0.18, color, depth)


def _office(model, frame, eastern=False):
    """Use real mapped walls for elevations and the outline for the roof."""
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    rectangle = outline.minimum_rotated_rectangle
    dimensions = sorted({
        round(_Side(a, b).length, 3) for a, b in zip(list(rectangle.exterior.coords),
                                                     list(rectangle.exterior.coords)[1:])
    }, reverse=True)
    # A quiet Classicist volume; estimates scale from the mapped dimensions.
    width, depth = dimensions[:2]
    sides = _sides(outline.exterior.coords)
    long_facades = [side for side in sides
                    if abs(side.nx) > 0.68 and side.length > depth * 0.48]
    floors = frame.get("floors") or 2
    eave = 7.2 if floors >= 2 else max(5.8, frame.get("height", 9) * 0.68)
    wall = "#d8c98f" if eastern else "#ddd0a0"
    trim, roof = "#eee8d7", "#aaa9a1"
    surface.prism(frame["ring"], -0.5, eave, wall, roof)
    _pitched(surface, outline, eave, 3.2, roof)

    # Both offices present the paired courtyard facades. Restrained window rhythm,
    # floor band and pilaster strips keep the elevation legible at gameplay scale.
    for side in sides:
        if side.length < 2.3:
            continue
        front = side in long_facades
        bays = max(1, round(side.length / 2.8))
        for i in range(bays):
            at = (i + 0.5) / bays
            if front:
                # Tall, pale architraves, dark inset openings.
                surface.wall(side, at - 0.24 / bays, at + 0.24 / bays,
                             1.0, 3.0, "#696b63", 0.045)
                surface.wall(side, at - 0.20 / bays, at + 0.20 / bays,
                             4.0, 6.35, "#696b63", 0.045)
                for level, h in ((0.82, 0.16), (3.42, 0.15), (6.65, 0.18)):
                    surface.wall(side, at - 0.27 / bays, at + 0.27 / bays,
                                 level, level + h, trim, 0.12)
            else:
                surface.wall(side, at - 0.15 / bays, at + 0.15 / bays,
                             1.0, 3.05, "#696b63", 0.045)
                surface.wall(side, at - 0.15 / bays, at + 0.15 / bays,
                             4.0, 6.3, "#696b63", 0.045)
        if front:
            # Shallow pilasters aligned to the bay rhythm.
            count = max(4, round(side.length / 3.0))
            for i in range(count + 1):
                surface.wall(side, i / count - 0.012, i / count + 0.012,
                             0.2, 6.75, trim, 0.19)
        _band(surface, side, 3.55, trim, 0.15)
        _band(surface, side, eave - 0.25, trim, 0.18)

    # Mid-façade Ionic portico faces the shared elliptic court. The east office
    # is the east-side building (court lies west); the west office faces east.
    court_normal_x = -1 if eastern else 1
    side = max(long_facades,
               key=lambda side: (court_normal_x * side.nx > .6, -abs(side.at(.5)[1])))
    # The east wing has the deeper 19th-century entrance treatment.
    projection = 1.05 if eastern else 0.75
    span = min(9.0, width * 0.36, side.length * .86)
    center = 0.5
    for i in range(4):
        at = center + (i - 1.5) * span * 0.28 / side.length
        x, z = side.at(at, projection)
        model.cylinder([x, 3.0, z], 0.27, 0.32, 6.0, trim, 16)
        model.cylinder([x, 5.95, z], 0.39, 0.39, 0.22, trim, 16)
        model.cylinder([x, 0.22, z], 0.43, 0.43, 0.32, trim, 16)
    x1, z1 = side.at(center - span * 0.5 / side.length, projection)
    x2, z2 = side.at(center + span * 0.5 / side.length, projection)
    surface.wall(side, center - span * 0.5 / side.length,
                 center + span * 0.5 / side.length, 6.1, 6.5, trim, projection)
    surface.face(trim, [(x1, 6.5, z1), (x2, 6.5, z2),
                        (side.at(center, projection)[0], 8.15 if eastern else 7.65,
                         side.at(center, projection)[1])])
    # Connect the pediment to the wall with a shallow canopy.
    x, z = side.at(.5, projection / 2)
    model.box([x, 6.26, z], [span, .3, projection + .28], trim, yaw=side.yaw)
    surface.wall(side, center - 0.055, center + 0.055, 0.1, 3.0,
                 "#514f49", 0.075)
    surface.finish(model)


def verkiai_eastern_office(model, frame):
    _office(model, frame, eastern=True)


def verkiai_western_office(model, frame):
    _office(model, frame, eastern=False)


def verkiai_round_annex(model, frame):
    """Mapped round volume adjoining the east wing. Function unknown."""
    s = _Surfaces()
    ring = frame["ring"]
    s.prism(ring, -.8, 6.8, "#e0d7b7", "#d9d9cf")
    for wall in _sides(ring):
        s.wall(wall, .16, .84, 1.15, 5.86, "#67808b", .04)
        s.wall(wall, 0, 1, 6.38, 6.83, "#f6f1dc", .14)
    s.finish(model)
    r = min(frame["width"], frame["depth"]) / 2
    model.cylinder([0, 7.24, 0], r * .8, r + .12, 1.1, "#dcdcd7", 24)


RECIPES = {
    "verkiai_round_annex": verkiai_round_annex,
    "verkiai_eastern_office": verkiai_eastern_office,
    "verkiai_western_office": verkiai_western_office,
}
