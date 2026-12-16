"""Parametric fabric domes, roof monitors and clock-front offices on mapped sites."""
from math import cos, pi, sin

from shapely.geometry import LineString, Point, Polygon

from .gabled_hall import _envelope
from .landmark_next import _Surfaces, _sides


def air_dome(model, frame):
    """Continuous pressurised winter membrane with rounded corners and welded gores."""
    ring, top, p = frame["ring"], frame["height"], frame["params"]
    site = Polygon(ring)
    if frame.get("courtyards") or site.area < .96*site.minimum_rotated_rectangle.area:
        raise ValueError("Air dome requires a rectangular pitch")
    loc = _envelope(frame)
    surface = _Surfaces()
    surface.prism(ring, -p["skirt_m"], .38, p["base"], p["base"])
    # Rectangular horizontal cross sections approach a rounded crown. Preserve
    # the long centre ridge and round the end caps more tightly than the sides.
    perimeter = []
    for i in range(4):
        for j in range(12):
            t = j/12
            perimeter.append(((t,0),(1,t),(1-t,1),(0,1-t))[i])

    def band(angle):
        r = cos(angle)
        level = .37 + (top-.37)*sin(angle)
        return [loc(.5+(x-.5)*(.48+.52*r), .5+(z-.5)*r, level) for x,z in perimeter]

    previous = band(0)
    for row in range(1,11):
        current = band(row*pi/20)
        for i in range(len(previous)):
            j = (i+1) % len(previous)
            vertices = [previous[i],current[i],current[j],previous[j]]
            if row == 10 and (i//12)%2:
                vertices.pop(2)
            surface.face(p["fabric"][i%2], vertices)
        previous = current
    surface.finish(model)


def _front(sides, point):
    return min(sides, key=lambda s: LineString([s.a, s.b]).distance(Point(point)))


def factory_hall(model, frame):
    """Stepped industrial hall with a glazed entrance and daylight strips."""
    p, top, ring = frame["params"], frame["height"], frame["ring"]
    if frame.get("courtyards"):
        raise ValueError("Industrial roof cannot span an open court")
    surface = _Surfaces()
    surface.prism(ring, -p["skirt_m"], top, p["wall"], p["roof"])
    sides = _sides(ring)
    front = _front(sides, frame["anchors"]["front"])
    for side in sides:
        surface.wall(side, 0, 1, top-.28, top+.04, p["edge"], .05)
        for i in range(1,round(side.length/8)):
            u = 8*i/side.length
            surface.wall(side, u-.001, u+.001, 0, top-.3, p["edge"], .03)
    # Facade coordinates are normalised along a single mapped frontage.
    a,b = p["accent_span"]
    front.box(model,(a+b)/2,.23,top/2,[(b-a)*front.length,top-.25,.56],p["accent"])
    for y in (top*.36,top*.65):
        surface.wall(front,.56,.99,y,y+1.62,p["glass"],.14)
    left,right = p["entrance_span"]
    surface.wall(front,left,right,0,top-.6,p["glass"],.28)
    for i in range(8):
        u = left+(right-left)*i/7
        front.box(model,u,.38,top/2,[.17,top,.26],p["edge"])
    front.box(model,(left+right)/2,1.3,top-.36,[(right-left)*front.length+1,.48,2.7],p["edge"])
    outline = Polygon(ring)
    for row in p["roof_rows"]:
        start, end = [frame["anchors"][n] for n in row["axis"]]
        for j in range(row["count"]):
            line = LineString([start,end])
            lo = (j+.5-.5*row["fill"])/row["count"]
            hi = (j+.5+.5*row["fill"])/row["count"]
            sub = LineString([line.interpolate(u,normalized=True) for u in (lo,hi)])
            patch = sub.buffer(row["width_m"]/2, cap_style="flat")
            if not outline.covers(patch):
                raise ValueError("Roof row exceeds mapped outline")
            surface.prism(list(patch.exterior.coords),top,top+row["rise_m"],p["edge"],p["sky"])
    surface.finish(model)


def clock_office(model, frame):
    """Ribbon windows, a contrasting stair strip and an analogue clock on a return."""
    p, top, ring = frame["params"], frame["height"], frame["ring"]
    rows = frame["floors"]
    if frame.get("courtyards") or not rows or rows < 2:
        raise ValueError("Office needs a solid footprint and mapped floors")
    surf = _Surfaces()
    surf.prism(ring,-p["skirt_m"],top,p["wall"],p["roof"])
    sides = _sides(ring)
    clock = _front(sides,frame["anchors"]["clock"])
    if clock.length < 9:
        raise ValueError("Clock return too narrow")
    for s in sides:
        surf.wall(s,0,1,top-.34,top+.05,p["edge"],.055)
        if s.length < 6:
            continue
        if s is clock:
            surf.wall(s,.75,1,0,top,p["accent"],.12)
            continue
        n = max(2,round(s.length/3))
        for row in range(rows):
            y=(row+.21)*top/rows
            for i in range(n):
                surf.wall(s,(i+.05)/n,(i+.95)/n,y,y+top/rows*.61,p["glass"],.08)
        if s.length>30:
            s.box(model,.1,.25,top/2,[4.1,top+.32,.63],p["accent"])
    radius = min(2.4, clock.length*.21)
    def mark(angle, distance):
        x,z = clock.at(.36+sin(angle)*distance/clock.length,.21)
        return [x,top*.74+cos(angle)*distance,z]
    for i in range(12):
        angle=i*pi/6
        model.beam(mark(angle,radius*.8),mark(angle,radius),.085,p["face"],sides=5)
    for angle, length in ((-pi/3,.55),(pi/3,.77)):
        model.beam(mark(angle,0),mark(angle,radius*length),.105,p["face"],sides=6)
    surf.finish(model)
