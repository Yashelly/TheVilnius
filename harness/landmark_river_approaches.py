"""Buildings on the two approaches to the Žirmūnai bridges."""

from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from .landmark_next import _Side, _Surfaces, _sides
from .landmark_vilnius_courtyard_churches import _hall


def white_mansion(model, frame):
    """Two perpendicular ranges, a dormer and the little metal porch canopy."""
    s = _Surfaces()
    walls, slate, trim = "#e3d8bf", "#495260", "#f7edd6"
    sides = _sides(frame["ring"])
    end = max(sides, key=lambda a: a.length if a.nz < -.8 else 0)
    cross = max(sides, key=lambda a: a.length if a.nx > .8 and a.length < 8 else 0)
    if not (12 < end.length < 14 and 6 < cross.length < 7):
        raise ValueError("Check the two White Mansion roof ranges against the map")
    _hall(s, end, 14.55, end.length, 4.3, 8.45, walls, slate)
    _hall(s, cross, 15.58, cross.length, 4.48, 7.65, walls, slate)
    for side in sides:
        if side.length < 5:
            continue
        count = round(side.length / 3.9)
        s.wall(side, 0, 1, .05, .49, "#9b988e", .045)
        s.wall(side, 0, 1, 4.13, 4.34, trim, .09)
        for i in range(count):
            at = (i + .5) / count
            is_door = side.nx > .8 and side.length > 10 and i == count // 2
            side.box(model, at, .06, 2.03, [1.32, 1.94, .13], trim)
            side.box(model, at, .15, 1.55 if is_door else 2.03,
                     [1.07, 2.56 if is_door else 1.54, .08], "#4a4940" if is_door else "#53616a")
            side.box(model, at, .21, 2.03, [.07, 1.54, .05], "#918677")
            if is_door:
                side.box(model, at, .62, 3.22, [2.28, .12, 1.28], slate)
                side.box(model, at, .61, .26, [2.25, .48, 1.36], "#a69f95")
        if side is cross or side is end:
            side.box(model, .5, .10, 5.51, [.77, 1.22, .13], "#565f68")
        if side.length > 14 and abs(side.nx) > .8:
            side.box(model, .48, -1.78, 5.18, [2.18, 1.70, 2.06], walls)
            side.box(model, .48, -.73, 5.5, [1.75, .88, .08], "#525b66")
            side.box(model, .48, -1.88, 6.09, [2.54, .17, 2.65], slate)
    for at in (.26, .71):
        end.box(model, .43, -at * 14.5, 8.04, [.86, 1.68, .75], walls)
        end.box(model, .43, -at * 14.5, 8.92, [1.03, .14, .92], slate)
    s.finish(model)


def district_offices(model, frame):
    """A pale grid of fins above the shaded entrance, retaining the open court."""
    s = _Surfaces()
    site = Polygon(frame["ring"], frame["courtyards"])
    if len(site.interiors) != 1:
        raise ValueError("Check the Rinktinės courtyard")
    top = frame["height"]
    trim, panel = "#dbd8cb", "#b4a58c"
    for t in constrained_delaunay_triangles(site).geoms:
        s.face("#706e68", [(x, top, z) for x, z in list(orient(t, sign=-1).exterior.coords)[:-1]])
    for ring in [site.exterior, *site.interiors]:
        for side in _sides(ring.coords):
            s.wall(side, 0, 1, -1.5, top, trim)
            s.wall(side, 0, 1, top - .38, top + .14, "#9b9b91", .045)
    for side in _sides(site.exterior.coords):
        if side.length < 8:
            continue
        long = side.length > 35
        n = max(2, round(side.length / (2.38 if long else 3.36)))
        s.wall(side, .01, .99, .28, 3.56, "#575e62", .035)
        s.wall(side, .005, .995, 3.72, top - .48, panel, .04)
        for i in range(n):
            pos = (i + .5) / n
            side.box(model, i/n, .11, (top+3.28)/2, [.32, top-4.1, .38], trim)
            if i % 2 == 0:
                side.box(model, pos, .24, 1.83, [.51, 3.83, .68], trim)
            for floor in range(4):
                y = 4.18 + floor * 3.12
                s.wall(side, (i+.14)/n, (i+.86)/n, y, y+1.92,
                       "#728791" if (i+floor)%4 else "#556c7a", .095)
        if long:
            side.box(model, .5, .32, 3.59, [side.length, .31, .75], trim)
            if side.nz > .8:
                side.box(model, .33, .78, 3.38, [6.8, .26, 1.8], "#525d63")
                for i in range(4):
                    side.box(model, .33, .3+i*.32, .36-i*.09, [6, .7-i*.18, .46], "#a19f96")
    s.finish(model)
