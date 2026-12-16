"""Vilnius ceremonial buildings and the reused retail hall at Ogmios Miestas."""

from math import cos, pi, sin

from shapely import get_parts
from shapely.geometry import Polygon, box

from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def wedding_palace(model, frame):
    surface = _Surfaces()
    plan = Polygon(frame["ring"])
    pale, roof = "#e7e1d3", "#73716e"
    surface.prism(frame["ring"], -1.6, 8.3, pale, roof)
    # The roof changes level around the central processional axis.
    for bounds, top in [((-30, -40, -4, -10), 12), ((3, -19, 30, -6), 13),
                        ((3, 10, 30, 40), 13.8), ((-30, 8, -4, 40), 10.1)]:
        wing = plan.intersection(box(*bounds))
        for part in get_parts(wing):
            if part.area > .01:
                surface.prism(part.exterior.coords, 8.28, top, pale, roof)
    for side in _sides(plan.exterior.coords):
        if side.length > 3.5:
            surface.wall(side, .05, .95, .65, 2.85, "#5a605b", .035)
    x, z = frame["anchors"]["entry"]
    model.box([x, 5.2, z+.12], [5.4, 3.15, .26], "#454f4d")
    model.box([x, 7.24, z+.53], [6.8, .7, 1.4], pale)
    # Rounded end piers flank the stair and project beyond the recessed glass.
    for dx, dz, radius, high in ((4.7,3.8,1.3,13.8),(-4.3,1.1,.95,10.1)):
        model.cylinder([x+dx,high/2-.2,z+dz],radius,radius,high+.4,pale,sides=28)
    for dx in (-2.3,-1.15,0,1.15,2.3):
        model.box([x+dx,5.25,z+.29],[.1,3.1,.12],pale)
    for step in range(22):
        height = 3.65 * (22-step)/22
        model.box([x, height/2-.15, z+step*.65+.3], [6.4, height+.3, .67], "#a29f95")
        for edge in (-3.35, 3.35):
            model.box([x+edge, height/2+.34, z+step*.65+.3], [.42, height+1.24, .69], pale)
    surface.finish(model)


def don_bosco(model, frame):
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.5, 6.4, "#eeeae1", "#777668")
    a = frame["anchors"]
    side = _Side(a["west"], a["east"])
    # The high nave roof sweeps down towards the curved outer wall.
    def point(u, depth, h):
        x,z = side.at(u, depth)
        return (x,h,z)
    for i in range(16):
        d, e = i/16, (i+1)/16
        h, k = (8.3+6.6*cos(v*pi/2) for v in (d,e))
        surface.face("#5c5653", [point(0,-d*16,h),point(1,-d*16,h),
                                 point(1,-e*16,k),point(0,-e*16,k)])
        for end in (0,1):
            surface.face("#f1ece2",[point(end,-d*16,6.35),point(end,-e*16,6.35),
                                     point(end,-e*16,k),point(end,-d*16,h)])
    surface.wall(side,0,1,6.4,14.85,"#e8e4d9")
    # The tall inset to the right of the circular lights marks the nave entrance.
    surface.wall(side,.76,.83,6.42,12.65,"#575d60",.07)
    for idx in (.27,.44):
        x,z = side.at(idx,.05)
        disc = [(x+1.33*cos(t*pi/16)*side.dx/side.length, 7.9+1.33*sin(t*pi/16),
                 z+1.33*cos(t*pi/16)*side.dz/side.length) for t in range(32)]
        surface.face("#465459",disc)
    x,z = a["tower"]
    model.box([x,10,z],[2.65,22,3.2],"#e5e3d9",side.yaw)
    for offset in (-1.24,1.24):
        model.box([x+offset,18.55,z],[.2,2,1.65],"#555757")
    model.box([x,22.4,z],[.16,4.2,.16],"#484643")
    model.box([x,23,z],[1.55,.14,.16],"#484643")
    surface.finish(model)


def rasos_chapel(model, frame):
    surface = _Surfaces()
    ring=frame["ring"]
    brick,stone="#aa614d","#d6b8a2"
    surface.prism(ring,-1.2,7.0,brick,"#705f59")
    _pitched(surface, Polygon(ring),7,3.6,"#605853")
    for side in _sides(ring):
        if side.length<5:continue
        bays=max(1,round(side.length/3.5))
        for i in range(bays):
            u=(i+.5)/bays
            pts=[side.at(u+dx/side.length,.07) for dx in (-.72,.72,.72,0,-.72)]
            surface.face("#605554",[(x,y,z) for (x,z),y in zip(pts,(1.6,1.6,4.6,6,4.6))])
            side.box(model,i/bays,.16,3.6,[.43,7.4,.7],stone)
    x,z=frame["anchors"]["spire"]
    model.box([x,9.3,z],[4.4,6.2,4.4],brick)
    for face in _sides([(x-2.2,z-2.2),(x+2.2,z-2.2),(x+2.2,z+2.2),(x-2.2,z+2.2)]):
        for half, colour, offset in ((1.24,stone,.03),(.92,"#4f4847",.06)):
            profile=[(-half,8.35),(half,8.35),(half,10.4),(0,11.95),(-half,10.4)]
            opening=[]
            for dx,height in profile:
                px,pz=face.at(.5+dx/face.length,offset)
                opening.append((px,height,pz))
            surface.face(colour,opening)
        face.box(model,.5,.08,8.1,[4.6,.32,.5],stone)
    model.cylinder([x,15.2,z],.05,3,6.2,"#494549",4,pi/4)
    for dx in (-2,2):
        for dz in (-2,2):
            model.cylinder([x+dx,12.85,z+dz],.04,.45,2.4,"#635b5a",4)
    model.beam([x,17.9,z],[x,19.5,z],.08,"#494449")
    model.beam([x-.38,19,z],[x+.38,19,z],.07,"#494449")
    surface.finish(model)


def outlet_park(model,frame):
    surface = _Surfaces()
    surface.prism(frame["ring"],-1.6,8.2,"#58585a","#686967")
    a=frame["anchors"]
    facade=_Side(a["east"],a["west"])
    _glazing(surface,facade,.45,4.85,1,5.4,.045)
    # Mapped entrance positions on the parking frontage, with the percentage motif.
    for u in (.12,.45,.87):
        facade.box(model,u,.5,4.55,[9,.43,1.6],"#dedbd0")
    sign=.45
    facade.box(model,sign,.19,6.8,[17.5,2.4,.42],"#393a39")
    def stroke(left, bottom, right, top, color, radius=.095):
        x,z=facade.at(sign+left/facade.length,.48)
        xx,zz=facade.at(sign+right/facade.length,.48)
        model.beam([x,bottom,z],[xx,top,zz],radius,color,sides=6)
    # Wordmark drawn from plain geometric strokes, arranged for the street observer.
    letters={"O":[(0,0,0,1),(0,1,.65,1),(.65,1,.65,0),(.65,0,0,0)],
             "U":[(0,1,0,0),(0,0,.65,0),(.65,0,.65,1)],
             "T":[(0,1,.7,1),(.35,1,.35,0)],"L":[(0,1,0,0),(0,0,.65,0)],
             "E":[(0,0,0,1),(0,1,.65,1),(0,.5,.55,.5),(0,0,.65,0)],
             "P":[(0,0,0,1),(0,1,.65,1),(.65,1,.65,.5),(.65,.5,0,.5)],
             "A":[(0,0,.35,1),(.35,1,.7,0),(.16,.42,.54,.42)],
             "R":[(0,0,0,1),(0,1,.65,1),(.65,1,.65,.5),(.65,.5,0,.5),(.27,.5,.68,0)],
             "K":[(0,0,0,1),(0,.45,.7,1),(0,.45,.7,0)]}
    for index,letter in enumerate("OUTLET PARK"):
        for l,b,r,t in letters.get(letter,[]):
            origin=5.5-index*1.14
            stroke(origin-l,6.1+1.23*b,origin-r,6.1+1.23*t,"#edeae1")
    stroke(7.5,6.05,6.5,7.55,"#e4554b",.16)
    stroke(7.55,7.36,7.5,7.4,"#e4554b",.23)
    stroke(6.48,6.23,6.43,6.27,"#e4554b",.23)
    for u in (.66,.76,.87):
        for depth in range(13,86,11):
            facade.box(model,u,-depth,8.47,[2.3,.55,4.4],"#a4b2b4")
    surface.finish(model)
