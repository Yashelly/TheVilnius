"""The five-entrance Ozo event arena, compiled in local metres."""

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Surfaces, _glazing, _sides


def arena_vilnius(model, frame):
    ring = frame["ring"]
    height = frame["height"]
    sides = _sides(ring)
    surfaces = _Surfaces()
    surfaces.prism(ring, -1.6, height * .63, "#344b57", "#676d70")
    # Set back the roof behind the high open screen at the public front.
    roof = Polygon(ring).buffer(-2.8, join_style="mitre")
    surfaces.prism(roof.exterior.coords, height * .62, height - 1.8, "#929ba3", "#9aa1a4")
    for side in sides:
        public = side.nz < -.3 or side.nx > .6
        if side.nx > .6 and side.nz < 0:
            # Eastern end: a glazed curved face framed by silver corner piers.
            surfaces.wall(side, 0, 1, .2, height - 1.4, "#3b4e59", .02)
            _glazing(surfaces, side, 1.2, height - 2.5, 5, 4.1, .018, .08)
            surfaces.wall(side, 0, 1, height - 2.5, height, "#a9b5bd", .09)
            surfaces.wall(side, 0, 1, 3.65, 4.45, "#9b9e91", .12)
        elif public:
            _glazing(surfaces, side, .8, height * .63, 3, 3.2, .025, .04)
            surfaces.wall(side, 0, 1, height * .63, height - 2.8, "#a9b5bd")
            # Narrow sky openings along the parapet and a continuous cap.
            surfaces.wall(side, 0, 1, height - .45, height, "#8d9ba4")
            bays = max(1, round(side.length / 3.6))
            for i in range(bays):
                width = min(.22, side.length / bays)
                side.box(model, (i + .5) / bays, 0, height - 1.6, [width, 2.5, .42], "#939fa7")
        else:
            surfaces.wall(side, 0, 1, 0, height - 1.5, "#a6abb0", .04)
            if side.length > 10:
                _glazing(surfaces, side, 5, 10, 1, 5.2, .12, .09)
    surfaces.finish(model)
    for position in frame["anchors"].values():
        point = Point(position)
        side = min((s for s in sides if s.length > 3), key=lambda s: LineString([s.a, s.b]).distance(point))
        at = LineString([side.a, side.b]).project(point, normalized=True)
        side.box(model, at, .13, 1.9, [5.1, 3.8, .38], "#253a44")
        side.box(model, at, .7, 3.95, [5.8, .24, 1.9], "#72818a")
        for shift in (-1.6, 0, 1.6):
            side.box(model, at + shift / side.length, .36, 1.8, [.13, 3.6, .13], "#bbc0bc")
