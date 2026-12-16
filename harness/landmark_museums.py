"""Public street elevations of the former Tarbut Gymnasium and the Aukų museum wing."""
from math import cos, pi, sin

from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Side, _Surfaces, _sides


def _arch(s, side, at, width, foot, spring, color, offset):
    """Fill the rectangular opening and its semicircular fanlight as one face."""
    half = width / 2
    points = [(-half, foot), (half, foot)]
    points += [(half * cos(i * pi / 12), spring + half * sin(i * pi / 12)) for i in range(13)]
    vertices = []
    for dx, y in points:
        x, z = side.at(at + dx / side.length, offset)
        vertices.append((x, y, z))
    s.face(color, vertices)


def _pediment(s, side, at, width, low, rise, color, offset):
    points = []
    for dx, y in [(-width / 2, low), (width / 2, low), (0, low + rise)]:
        x, z = side.at(at + dx / side.length, offset)
        points.append((x, y, z))
    s.face(color, points)


def _roof(s, ring, height, rise, color):
    outline = Polygon(ring)
    inner = outline.buffer(-2, join_style="mitre")
    if inner.geom_type != "Polygon" or inner.is_empty:
        s.roof(ring, height, color)
        return
    for tri in constrained_delaunay_triangles(outline.difference(inner)).geoms:
        s.face(color, [(x, height + (rise if inner.boundary.distance(Point(x, z)) < .001 else 0), z)
                       for x, z in list(tri.exterior.coords)[:3]])
    s.roof(inner.exterior.coords, height + rise, color)


def _window(s, side, at, w, low, h):
    for width, bottom, top, color, offset in [
        (w + .28, low - .12, low + h + .16, "#e1ddce", .065),
        (w, low, low + h, "#485159", .086),
        (.065, low, low + h, "#a59b87", .1),
        (w, low + h * .65, low + h * .65 + .07, "#b2aa98", .101),
        (w + .45, low - .16, low, "#d4cfbe", .12),
    ]:
        s.wall(side, at - width / (2 * side.length), at + width / (2 * side.length),
               bottom, top, color, offset)


def tarbut(model, frame):
    ring, h = frame["ring"], frame["height"]
    sides, surf = _sides(ring), _Surfaces()
    surf.prism(ring, -1.5, h, "#baa17d", "#8e8580")
    _roof(surf, ring, h, 1.65, "#888785")
    # Two collinear cadastral edges make up the west street frontage.
    frontage = [s for s in sides if s.nx < -.97 and s.length > 7]
    endpoints = [p for side in frontage for p in (side.a, side.b)]
    street = _Side(max(endpoints, key=lambda p:p[1]), min(endpoints, key=lambda p:p[1]))
    for side in sides:
        if side in frontage or side.length < 3.2:
            continue
        bays = max(1, round(side.length / 3.6))
        for i in range(bays):
            for floor in range(4):
                _window(surf, side, (i + .5) / bays, 1.15, .65 + floor * h / 4, h / 4 * .63)
    surf.wall(street, 0, 1, -.65, h * .25, "#caad8c", .04)
    for at in (.02, .22, .49, .78, .98):
        for j in range(18):
            width = (.53 if j % 2 else .75) / street.length
            surf.wall(street, at-width/2, at+width/2, h*.26+j*h*.04, h*.26+(j+1)*h*.04, "#ddd6c4", .11)
    for idx in range(9):
        at = (idx + .5) / 9
        door = idx in (0, 8)
        width = 2.45 if idx == 0 else 1.56
        foot = .02 if door else .66
        _arch(surf, street, at, width+.24, foot-.08, h*.17, "#d7c6af", .135)
        _arch(surf, street, at, width, foot, h*.17, "#4d4744" if door else "#585c61", .15)
        for floor in (1, 2, 3):
            y = floor*h/4+.37
            _window(surf, street, at, 1.4, y, h*.17)
            if floor==2:
                _pediment(surf, street, at, 1.86, y+h*.17+.16, .43, "#d4cebe", .13)
        if idx in (0,8):
            for y in (h*.28,h*.53):
                street.box(model,at,.46,y,[2.65,.18,1.05],"#d4cfc1")
                for k in range(7):
                    street.box(model,at+(k-3)*.33/street.length,.91,y+.37,[.105,.62,.12],"#e3ddd1")
                street.box(model,at,.91,y+.72,[2.65,.15,.2],"#e3ddd1")
    for y in (h*.25, h-.25, h):
        street.box(model,.5,.13,y,[street.length,.22,.52],"#ded8c9")
    _pediment(surf, street, .50, 7.8, h+.10, .95, "#c8bcaa", .23)
    surf.finish(model)


def court_wing(model, frame):
    ring, h = frame["ring"], frame["height"]
    surf, sides = _Surfaces(), _sides(ring)
    surf.prism(ring, -1.8, 1.18, "#928d84", "#aba499")
    surf.prism(ring, 1.18, h, "#d0cfc4", "#87847e")
    _roof(surf, ring, h, 1.7, "#898982")
    anchor = Point(frame["anchors"]["museum"])
    wings = [s for s in sides if s.nx < -.9 and s.length > 6]
    portal = min(wings, key=lambda s:LineString([s.a, s.b]).distance(anchor))
    line = LineString([portal.a, portal.b])
    at = max(2.8/portal.length, min(1-2.8/portal.length, line.project(anchor)/portal.length))
    for side in sides:
        if side.length < 2.3:
            continue
        public = side.nx < -.9 or side.nz < -.9
        if public:
            for j in range(9):
                surf.wall(side,0,1,1.20+j*.36,1.27+j*.36,"#b8b6ad",.04)
            for y in (4.48, 8.67, h-.33, h-.04):
                side.box(model,.5,.14,y,[side.length,.18,.44],"#e7e4d8")
        bays = max(1,round(side.length/3.15))
        for i in range(bays):
            mid=(i+.5)/bays
            for floor in range(3):
                if floor==0 and side is portal and abs(mid-at)*side.length<3:continue
                y=1.44+floor*(h-1.6)/3
                _window(surf,side,mid, min(1.38,side.length/bays*.72),y,2.13)
                if public and floor==1:
                    _pediment(surf,side,mid,1.85,y+2.35,.35,"#e4e0d5",.15)
    _arch(surf, portal, at, 2.36, -.22, 3.05, "#eeeae0", .14)
    _arch(surf, portal, at, 1.85, -.2, 3.04, "#443c34", .18)
    # Recessed paired timber leaves below the arched fanlight.
    portal.box(model, at, .22, 1.53, [1.71, 3.08, .10], "#695446")
    for offset in (-.43, .43):
        for level, height in ((.6, .69), (1.84, 1.4)):
            portal.box(model, at + offset / portal.length, .29, level,
                       [.61, height, .06], "#514237")
        portal.box(model, at + offset / portal.length, .30, 2.85, [.61, .24, .08], "#85705c")
    portal.box(model, at, .25, 3.02, [1.84, .13, .18], "#85715d")
    portal.box(model, at, 1.40, .045, [3.95, .18, 2.88], "#aca99d")
    for k in (-1,1):
        frac=at+k*1.52/portal.length
        portal.box(model,frac,.39,.61,[.82,1.33,.75],"#c4c0b5")
        x,z=portal.at(frac,.41)
        model.cylinder([x,2.60,z],.29,.35,2.74,"#e5e2d9",14)
        portal.box(model,frac,.42,4.0,[.82,.23,.81],"#dedbd0")
    portal.box(model,at,.38,4.32,[4.34,.52,.9],"#d8d5ca")
    _pediment(surf,portal,at,4.75,4.58,.89,"#a8a69e",.82)
    _pediment(surf,portal,at,4.06,4.66,.63,"#e3e1d7",.835)
    surf.finish(model)
