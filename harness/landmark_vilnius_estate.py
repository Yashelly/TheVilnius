"""Public exteriors at Grigiškės parish, Trakų Vokė estate and three district sites."""

from math import cos, pi, sin

from shapely.geometry import Polygon, box

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def holy_spirit(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.24)
    ring = outline.exterior.coords
    x, z = outline.centroid.coords[0]
    surface.prism(ring, -1.3, 10.1, "#e5ded2", "#665e5c")
    for wall in _sides(ring):
        surface.face(
            "#615756",
            [(wall.a[0], 10.1, wall.a[1]), (wall.b[0], 10.1, wall.b[1]), (x, 21.6, z)],
        )
        corner = wall.at(0)
        model.beam([corner[0], 10.12, corner[1]], [x, 21.62, z], 0.085, "#6f6260")
        for u in (0.12, 0.88):
            surface.wall(wall, u - 0.053, u + 0.053, 0.02, 9.91, "#485055", 0.06)
            surface.wall(wall, u - 0.053, u + 0.053, 3.5, 3.64, "#916a60", 0.08)
        if wall.nx < -0.97:
            surface.wall(wall, 0.25, 0.75, 0.02, 2.8, "#4e4844", 0.08)
            surface.wall(wall, 0.49, 0.51, 0.02, 2.8, "#a09c91", 0.11)
    model.cylinder([x, 21.2, z], 1.13, 1.43, 2.1, "#b8a89b", 8, pi / 8)
    for i in range(8):
        t = i * pi / 4
        model.box(
            [x + 1.23 * cos(t), 21.25, z + 1.23 * sin(t)],
            [0.68, 1.01, 0.22],
            "#493e38",
            pi / 2 - t,
        )
    model.cylinder([x, 23.7, z], 0.13, 1.19, 3.8, "#9f6550", 8, pi / 8)
    model.beam([x, 25.5, z], [x, 27.8, z], 0.075, "#775c47")
    model.beam([x, 27.12, z - 0.63], [x, 27.12, z + 0.63], 0.075, "#775c47")
    surface.finish(model)


def estonian_embassy(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    main = Polygon([a[s] for s in ("nw", "ne", "se", "sw")])
    surface.prism(frame["ring"], -1.2, 4.2, "#899b99", "#848984")
    surface.prism(main.exterior.coords, -0.65, 10.7, "#93a1ac", "#899395")
    for side in _sides(main.exterior.coords):
        if side.nz > 0.7:
            _glazing(
                surface,
                side,
                0.25,
                10.5,
                3,
                2.25,
                0.014,
                0.08,
                palette=("#43676b", "#507677", "#638484", "#779592"),
            )
        else:
            count = 6 if side.length > 18 else 2
            for i in range(count):
                at = (i + 0.5) / count
                width = 0.30 if side.length > 18 else 0.25
                for level in range(3):
                    base = (0.42 if level == 0 else 0.7) + 3.36 * level
                    height = 2.1 if level == 0 else 1.22
                    surface.wall(
                        side,
                        at - width / count,
                        at + width / count,
                        base,
                        base + height,
                        "#536a78",
                        0.05,
                    )
                    surface.wall(
                        side,
                        at - width / count,
                        at + width / count,
                        base,
                        base + 0.085,
                        "#ccd1c9",
                        0.08,
                    )
            if side.nz < -0.7:
                side.box(model, 0.50, 0.78, 2.95, [4.1, 0.20, 1.55], "#697680")
                surface.wall(side, 0.44, 0.56, 0.05, 2.84, "#405360", 0.08)
        surface.wall(side, 0, 1, 10.52, 10.76, "#82909a", 0.09)
    surface.finish(model)


def virsuliskiu_store(model, frame):
    surface = _Surfaces()
    sides = _sides(Polygon(frame["ring"]).simplify(0.20).exterior.coords)
    surface.prism(frame["ring"], -1.3, 6.2, "#b7b9b8", "#70726e")
    grouping = [frame["anchors"][k] for k in ("nw", "ne", "se", "sw")]
    surface.prism(grouping, 6.15, 8.3, "#a3a5a2", "#606564")
    for side in sides:
        if side.length > 12 and (side.nz > 0.8 or side.nx < -0.82):
            _glazing(surface, side, 0.65, 4.9, 1, 3.3, 0.04)
            side.box(model, 0.5, 0.5, 5.25, [side.length, 0.29, 1.15], "#c0c3c0")
            if side.nz > 0.8:
                side.box(model, 0.56, 0.13, 4.22, [6.7, 0.73, 0.28], "#476991")
                side.box(model, 0.70, 0.14, 4.22, [1.43, 0.73, 0.29], "#bd4658")
    surface.finish(model)


def geniu_market(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(0.12)
    sides = _sides(outline.exterior.coords)
    roof = "#716669" if frame.get("anchors", {}).get("dark_roof") else "#9a9990"
    surface.prism(outline.exterior.coords, -0.65, 3.0, "#a59b8c", roof)
    _pitched(surface, outline, 3, 1.13, roof)
    for side in sides:
        if side.length > 3.5:
            count = max(1, round(side.length / 3.2))
            for i in range(count):
                at = (i + 0.5) / count
                surface.wall(
                    side,
                    at - 0.34 / count,
                    at + 0.34 / count,
                    0.9,
                    2.48,
                    "#666763",
                    0.05,
                )
            side.box(model, 0.5, 0.54, 2.8, [side.length, 0.20, 1.2], "#9c8b7b")
    anchors = frame["anchors"]
    if "dark_roof" in anchors:
        # Fixed canopy rows on the market parcel were traced from the overhead view.
        for key, color in (
            ("east", "#92766b"),
            ("cross", "#8e9291"),
            ("south", "#956f5c"),
            ("central", "#b4b1a4"),
        ):
            canopy = Polygon([anchors[key + "_" + c] for c in ("nw", "ne", "se", "sw")])
            surface.prism(canopy.exterior.coords, 2.4, 2.64, color, color)
            _pitched(surface, canopy, 2.64, 0.52, color)
            for side in sorted(_sides(canopy.exterior.coords), key=lambda s: s.length)[
                -2:
            ]:
                count = max(2, round(side.length / 3.2))
                for i in range(count):
                    side.box(
                        model,
                        (i + 0.2) / count,
                        -0.20,
                        1.18,
                        [0.15, 2.5, 0.15],
                        "#696861",
                    )
    surface.finish(model)


def _mansard(surface, model, section, eave, peak):
    """Fold a metal mansard through two slopes and place round attic dormers on long faces."""
    walls = "#d2cfc0"
    upper = "#a3a9a8"
    surface.prism(section.exterior.coords, -1.25, eave, walls, upper)
    inset = section.buffer(-0.85, join_style="mitre")
    for side in _sides(section.exterior.coords):
        a, b = side.a, side.b
        ax, az = side.at(0, -0.85)
        bx, bz = side.at(1, -0.85)
        surface.face(
            upper,
            [
                (a[0], eave, a[1]),
                (b[0], eave, b[1]),
                (bx, peak - 1.0, bz),
                (ax, peak - 1.0, az),
            ],
        )
        surface.wall(side, 0, 1, eave - 0.27, eave, "#efeadc", 0.13)
        count = max(1, round(side.length / 4.5))
        for i in range(count):
            at = (i + 0.5) / count
            _arch(surface, side, at, 1.38, 0.8, min(eave - 1.4, 2.75), "#eae6d8", 0.07)
            _arch(surface, side, at, 1.1, 0.90, min(eave - 1.45, 2.68), "#757c76", 0.09)
            if i % 2 == count % 2 and side.length > 9.0:
                x, z = side.at(at, -0.42)
                model.box([x, eave + 0.73, z], [1.33, 1.5, 0.9], "#dfdcd0", side.yaw)
                _arch(surface, side, at, 0.77, eave + 0.3, eave + 0.9, "#545b58", 0.055)
                _pediment(surface, side, at, 1.75, eave + 1.55, 0.55, "#e1ded1", 0.06)
        for u in (0.04, 0.96):
            side.box(model, u, 0.12, eave * 0.50, [0.43, eave, 0.32], "#eee7d6")
    _pitched(surface, inset, peak - 1, 1, upper)


def traku_stables(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    left, north, right, south = outline.bounds
    # The mapped H has two full-width end ranges and a longitudinal connection.
    a = frame["anchors"]
    for lower, upper in [
        (north - 1, a["north_joint"][1]),
        (a["north_joint"][1], a["south_joint"][1]),
        (a["south_joint"][1], south + 1),
    ]:
        range_outline = outline.intersection(box(left - 1, lower, right + 1, upper))
        _mansard(surface, model, range_outline.minimum_rotated_rectangle, 4.25, 7.3)
    central = Polygon([a[k] for k in ("nw", "ne", "se", "sw")])
    _mansard(surface, model, central, 8.25, 11.1)
    for side in _sides(central.exterior.coords):
        if abs(side.nx) > 0.9:
            for at in (0.20, 0.50, 0.80):
                _arch(surface, side, at, 1.36, 5.10, 6.65, "#f2ede1", 0.09)
                _arch(surface, side, at, 1.08, 5.26, 6.56, "#74796f", 0.12)
            side.box(model, 0.50, 0.17, 4.6, [side.length, 0.31, 0.52], "#efeadb")
    surface.finish(model)
