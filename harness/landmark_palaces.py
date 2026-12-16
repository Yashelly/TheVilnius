"""The Liejyklos museum wing and the reconstructed grand-ducal residence."""

from math import cos, pi, sin

from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from .landmark_museums import _arch, _window
from .landmark_next import _Side, _Surfaces, _sides


def _pitched(surface, outline, eave, rise, color):
    # Orient the ridge along the longest side of the minimum bounding rectangle.
    rect = list(outline.minimum_rotated_rectangle.exterior.coords)
    a, b = max(zip(rect, rect[1:]), key=lambda edge: LineString(edge).length)
    axis = _Side(a, b)
    half_width = outline.area / axis.length / 2
    # Inset the outline to form a narrow ridge plate for irregular wings.
    inset = outline.buffer(-max(.1, half_width * .83), join_style="mitre")
    if inset.is_empty:
        # Narrow dormers and concave wings need a smaller setback.
        inset = outline.buffer(-min(.05, half_width * .1), join_style="mitre")
    if inset.is_empty:
        surface.roof(outline.exterior.coords, eave, color)
        return
    for tri in constrained_delaunay_triangles(outline.difference(inset)).geoms:
        surface.face(color, [(x, eave + (rise if inset.boundary.distance(Point(x,z)) < .001 else 0), z)
                             for x,z in list(tri.exterior.coords)[:3]])
    for island in get_parts(inset):
        surface.roof(island.exterior.coords, eave + rise, color)


def radvila_south(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"]).simplify(.22, preserve_topology=True)
    wall = frame["height"]
    cream = "#d9c2a4"
    ivory = "#eee1ce"
    surface.prism(outline.exterior.coords, -1.6, wall, cream, "#737c7c")
    _pitched(surface, outline, wall, 2.45, "#737e7e")
    front = Point(frame["anchors"]["show_front"])
    sides = _sides(outline.exterior.coords)
    main = min((s for s in sides if s.length > 10),
               key=lambda s: LineString([s.a, s.b]).distance(front))
    for side in sides:
        if side.length < 2:
            continue
        surface.wall(side, 0, 1, .05, .6, "#a99c8b", .035)
        surface.wall(side, 0, 1, wall-.46, wall-.2, ivory, .1)
        bays = max(1, round(side.length / 4))
        for i in range(bays):
            at = (i+.5) / bays
            _window(surface, side, at, 1.36, .86, 1.55)
            _arch(surface, side, at, 1.95, 3.2, 6.72, ivory, .075)
            _arch(surface, side, at, 1.65, 3.4, 6.65, "#544847", .1)
            surface.wall(side, at-.055/side.length, at+.055/side.length, 3.4, 7.1, "#9d8070", .14)
            surface.wall(side, at-.83/side.length, at+.83/side.length, 6, 6.1, "#9d8070", .14)
            _arch(surface, side, at, 1.08, 7.98, 8.44, "#67605a", .06)
            pilaster = i/bays
            surface.wall(side, pilaster, pilaster+.20/side.length, .65, wall-.5, ivory, .09)
    # Curved central attic with the lower scrolls returning to the cornice.
    profile = [(-.5,0),(-.5,.4),(-.37,.48),(-.31,.8),(-.28,1.52),(-.22,1.55)]
    profile += [(.22*cos(i*pi/12),1.52+1.3*sin(i*pi/12)) for i in range(12,-1,-1)]
    profile += [(.28,1.52),(.31,.8),(.37,.48),(.5,.4),(.5,0)]
    previous = None
    for frac, rise in profile:
        x,z = main.at(.5+frac*min(11,main.length*.9)/main.length,.15)
        if previous:
            px,pz,py=previous
            surface.face(cream,[(px,wall,pz),(x,wall,z),(x,wall+rise,z),(px,wall+py,pz)])
            model.beam([px,wall+py,pz],[x,wall+rise,z],.085,ivory)
        previous=x,z,rise
    for fraction, rise in ((.22, .45), (.5, 2.82), (.78, .45)):
        x, z = main.at(fraction, .14)
        model.cylinder([x, wall + rise + .15, z], .18, .24, .3, ivory)
        model.sphere([x, wall + rise + .44, z], [.32, .62, .32], ivory)
    surface.finish(model)


def _courtyard_gallery(surface, side, bays, low, top):
    # Recessed wall behind a projecting two-level arcade; open arch below its spandrel.
    panel = side.length / bays
    radius = min(panel * .42, (top-low) * .32)
    spring = top - radius - .34
    for i in range(bays):
        centre = (i + .5) / bays
        pier = .5 / bays - radius / side.length
        surface.wall(side, i / bays, i / bays + pier, low, top, "#ebe5d6", 1.22)
        surface.wall(side, (i+1)/bays - pier, (i+1)/bays, low, top, "#ebe5d6", 1.22)
        last = None
        for j in range(13):
            angle = pi * (1 - j/12)
            u = centre + radius*cos(angle)/side.length
            x, z = side.at(u, 1.22)
            y = spring + radius*sin(angle)
            if last:
                a,b,c = last
                surface.face("#e7e1d1", [(a,b,c),(x,y,z),(x,top,z),(a,top,c)])
            last=x,y,z
    a,b,c,d = side.at(0),side.at(1),side.at(1,1.3),side.at(0,1.3)
    surface.face("#bdb9ac", [(x,top,z) for x,z in (a,b,c,d)])
    surface.wall(side,0,1,top,top+.15,"#d1c9b8",1.3)


def _ducal_wall(surface, outline, height, arcades=False):
    for side in _sides(outline.exterior.coords):
        if side.length < 3.1:
            continue
        for y in (height*.37, height*.71, height-.35):
            surface.wall(side,0,1,y,y+.16,"#d4c9b8",.07)
        bays=max(1,round(side.length/3.6))
        if arcades and side.nz < -.6:
            for level in range(2):
                _courtyard_gallery(surface, side, bays, level*height/3, (level+1)*height/3)
        for i in range(bays):
            at=(i+.5)/bays
            for row in range(3):
                low=(row+.16)*height/3
                if arcades and side.nz < -.6 and row < 2:
                    _arch(surface,side,at,2.4,low,low+height*.14,"#7a7469",.08)
                else:
                    _window(surface,side,at,1.25,low, height*.16)


def grand_dukes(model, frame):
    surface = _Surfaces()
    base = Polygon(frame["ring"])
    parts = {k:Polygon(r) for k,r in frame["part_rings"].items()}
    # Leave the cadastral open court at grade and model only above-ground wings.
    unassigned = base.difference(unary_union([poly for key,poly in parts.items()
                                             if "min_height" not in frame["part_attributes"][key]]))
    for wing in get_parts(unassigned):
        if wing.geom_type != "Polygon" or wing.area < 1:
            continue
        for tri in constrained_delaunay_triangles(wing).geoms:
            surface.face("#777c7d", [(x, 12.4, z) for x, z in list(tri.exterior.coords)[:3]])
        for boundary in (wing.exterior, *wing.interiors):
            for side in _sides(boundary.coords):
                surface.wall(side, 0, 1, -1.2, 12.4, "#ede8d9")
        _ducal_wall(surface,wing,12.4)
    for name, outline in parts.items():
        tags=frame["part_attributes"][name]
        top=float(tags["height"])
        low=float(tags.get("min_height","0").split()[0])
        if name.startswith("tower_top"):
            c=outline.centroid
            radius=(outline.area/pi)**.5
            profile = [(0, 1), (.35, .9), (.7, .54), (1, .20)] if name == "tower_top_dome" else [(0, 1), (1, .42)]
            for (f0,r0),(f1,r1) in zip(profile,profile[1:]):
                model.cylinder([c.x,low+(f0+f1)*(top-low)/2,c.y], max(.05, radius*r1),radius*r0,
                               (top-low)*(f1-f0),"#67706c",16)
            continue
        shaped=tags.get("roof:shape") in {"hipped","gabled","pyramidal"}
        rise= min(3.2,(top-low)*.58) if shaped else .3
        ring=outline.exterior.coords
        surface.prism(ring,low if low else -1.2,top-rise,"#ece7dc","#747979")
        if shaped:
            _pitched(surface,outline,top-rise,rise,"#676e71")
        if low==0:
            _ducal_wall(surface,outline,top-rise,name=="south")
    surface.finish(model)
