"""Street elevation of the Small Theatre auditorium in the former Bristol Hotel."""
from math import cos, pi, sin

from shapely.geometry import Point, Polygon

from .landmark_museums import _arch, _pediment, _roof, _window
from .landmark_next import _Side, _Surfaces, _sides


def small_theatre(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["west"], anchors["east"])
    ring = frame["ring"]
    height = frame["height"]
    surface = _Surfaces()
    plaster, stone = "#ddc5ad", "#e7dfd0"
    # The hotel and auditorium share this registry footprint. Leave an open
    # carriage passage below the auditorium, including its curved soffit.
    passage = Polygon([front.at(u, d) for u, d in ((.33,2),(.67,2),(.67,-39),(.33,-39))])
    base = Polygon(ring).difference(passage)
    for part in getattr(base, "geoms", [base]):
        surface.prism(part.exterior.coords, -1.6, 4.12, "#a89d90", plaster)
    surface.prism(ring, 4.12, 13.80, plaster, "#838586")
    auditorium = Polygon([front.at(u, d) for u, d in ((-.02,1),(1.02,1),(1.02,-7),(-.02,-7))])
    upper = Polygon(ring).difference(auditorium)
    for part in getattr(upper, "geoms", [upper]):
        surface.prism(part.exterior.coords, 13.80, height, plaster, "#898682")
        _roof(surface, part.exterior.coords, height, .96, "#777873")
    central_bay = passage.buffer(5)
    for wall in _sides(ring):
        if wall.length < 2:
            continue
        if not auditorium.covers(Point(*wall.at(.5))):
            surface.wall(wall, 0, 1, height-.32, height+.05, stone, .14)
        # Entire width of the recessed bay is composed independently below.
        count = max(1, round(wall.length / 3.4))
        for i in range(count):
            at = (i+.5) / count
            x, z = wall.at(at)
            if central_bay.covers(Point(x,z)) and wall.nz < -.7:
                continue
            for floor in range(1,4):
                _window(surface,wall,at,1.30,floor*height/4+.48,2.1)
            if wall.nz < -.7:
                surface.wall(wall,at-1.10/wall.length,at+1.10/wall.length,.25,3.04,"#53595a",.09)
                _pediment(surface,wall,at,1.9,height*.5+2.55,.40,stone,.15)
    for left,right in ((0,.33),(.67,1)):
        surface.wall(front,left,right,-.5,4.12,"#aa978a",.10)
    radius = .17 * front.length
    for i in range(16):
        lo,hi = pi*i/16,pi*(i+1)/16
        points=[(.5+radius*cos(a)/front.length,3.18+.86*sin(a)) for a in (lo,hi)]
        wallpoints=points+[(points[1][0],4.12),(points[0][0],4.12)]
        surface.face(stone,[(x,y,z) for u,y in wallpoints for x,z in [front.at(u,.10)]])
        a,b=points
        surface.face("#9e9285",[(x,y,z) for (u,y),d in ((a,.10),(b,.10),(b,-14),(a,-14))
                                for x,z in [front.at(u,d)]])
    for u in (.12,.88):
        _arch(surface,front,u,1.65,.18,2.55,"#533f36",.15)
    for u,w,spring in ((.12,1.5,8.0),(.5,3.17,10.22),(.88,1.5,8.0)):
        _arch(surface,front,u,w+.24,4.46,spring,stone,.10)
        _arch(surface,front,u,w,4.52,spring,"#476267",.13)
        for i in range(1,8):
            dx = w*(i/8-.5)
            top = spring + ((w/2)**2-dx**2)**.5
            v = u+dx/front.length
            surface.wall(front,v-.0018,v+.0018,4.52,top,"#758784",.145)
        for i in range(1,round((spring-4.52)/.48)):
            y=4.52+.48*i
            surface.wall(front,u-w/2/front.length,u+w/2/front.length,y,y+.035,"#7c8984",.15)
    for u in (.222,.319,.681,.778):
        x,z=front.at(u,.35)
        model.cylinder([x,8.40,z],.28,.34,7.68,stone,16)
        model.cylinder([x,4.50,z],.41,.4,.24,stone,16)
        model.cylinder([x,12.27,z],.46,.32,.38,"#e8dfd0",16)
        front.box(model,u,.35,12.54,[.96,.14,.94],stone)
    for u in (.257,.737):
        x,z=front.at(u,.52)
        model.cylinder([x,5.02,z],.14,.24,.93,stone,12)
        model.sphere([x,5.61,z],[.29,.50,.23],stone)
        model.sphere([x,5.95,z],[.21,.25,.20],stone)
    western_flank = _Side(anchors["flank"],anchors["west"])
    _balcony(model,western_flank,.84,height*.53)
    for u in (.73,.97):
        for i in range(16):
            western_flank.box(model,u,.1,4.35+i*.77,[.62,.65,.27],stone)
    for y,h,depth in ((4.31,.27,.39),(12.71,.30,.48),(13.20,.69,.38),(13.72,.24,.63)):
        front.box(model,.5,.20,y,[front.length,h,depth],stone)
    # Ribbed, gently vaulted metal cap over the auditorium's central bay.
    for i in range(12):
        a,b=[pi*j/12 for j in (i,i+1)]
        surface.face("#767e83",[(x,13.83+1.52*sin(t),z)
                                for u,t in ((0,a),(1,a),(1,b),(0,b))
                                for x,z in [front.at(u,-2.05+2.05*cos(t))]])
    surface.finish(model)


def _balcony(model, front, pos, level):
    """The paired flanking bays have a rounded balustrade on the second floor."""
    x,z = front.at(pos,.10)
    model.cylinder([x,level,z],1.27,1.10,.23,"#d1c5ae",20)
    model.cylinder([x,level+.89,z],1.35,1.34,.12,"#e3d6c1",20)
    for i in range(9):
        angle=i*pi/8
        u=pos+1.23*cos(angle)/front.length
        x,z=front.at(u,.10+1.23*sin(angle))
        model.cylinder([x,level+.46,z],.085,.11,.73,"#e1d7c6",8)


def bristol_east(model, frame):
    surface = _Surfaces()
    ring=frame["ring"]
    height=frame["height"]
    surface.prism(ring,-1.25,height,"#d4b8a0","#858882")
    _roof(surface,ring,height,1.10,"#81837f")
    avenue = _Side(frame["anchors"]["west"],frame["anchors"]["east"])
    for wall in _sides(ring):
        surface.wall(wall,0,1,height-.35,height+.04,"#e9dfcf",.16)
        bays=max(1,round(wall.length/3.6))
        if wall.length < 2.5:
            continue
        for i in range(bays):
            at=(i+.5)/bays
            for floor in range(1,4):
                _window(surface,wall,at,1.46,floor*height/4+.48,2.1)
            if wall.nz < -.7:
                _pediment(surface,wall,at,2.03,height*.5+2.61,.39,"#e9dfcf",.14)
                surface.wall(wall,at-1.42/wall.length,at+1.42/wall.length,.30,3.27,"#494a45",.06)
    _balcony(model,avenue,.08,height*.53)
    for at in (.01,.16):
        for i in range(16):
            avenue.box(model,at,.09,4.35+i*.77,[.62,.65,.27],"#e6d9c5")
    surface.finish(model)
