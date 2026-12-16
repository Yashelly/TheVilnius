"""Pilaitė parish church, small market canopies, district mall and rail station."""

from math import atan2, cos, hypot, pi, sin

from shapely.geometry import LineString, Point, Polygon

from .landmark_next import _Surfaces, _sides


def st_joseph(model, frame):
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.6, 6.1, "#dcdad3", "#aaa9a1")
    a = frame["anchors"]
    x0,z0 = a["north_west"]
    x1,z1 = a["south_east"]
    middle = (x0+x1)/2
    for z in (z0,z1):
        surface.face("#dddcd6", [(x0,6,z),(x1,6,z),(middle,29.3,z)])
    for side in (x0,x1):
        surface.face("#e1e2db", [(side,6,z0),(side,6,z1),(middle,29.3,z1),(middle,29.3,z0)])
        for i in range(1,7):
            z = z0+(z1-z0)*i/7
            model.beam([side,6.1,z],[middle,29.34,z],.18,"#9ca8a4",sides=4)
    tx,tz = a["tower"]
    for low, high, width, end_width, color in [(0,33,3.8,2.9,"#d4d3ca"),(33,38.2,2.9,2.55,"#686764"),
                                                  (38.2,44,2.55,1.0,"#cecec7")]:
        model.cylinder([tx,(low+high)/2,tz],end_width*.70,width*.70,high-low,color,4,pi/4)
    model.beam([tx,43.8,tz],[tx,47.0,tz],.15,"#5e605c")
    model.beam([tx-1,45.9,tz],[tx+1,45.9,tz],.14,"#5e605c")
    for x in (middle-2.8, middle+2.8):
        model.box([x,1.7,z0-.08],[2.5,3.4,.18],"#595952")
    surface.finish(model)


def mandarinas(model, frame):
    surface = _Surfaces()
    outline = Polygon(frame["ring"])
    sides = _sides(outline.exterior.coords)
    entrance = Point(frame["anchors"]["entrance"])
    front = min((s for s in sides if s.length > 20),
                key=lambda s: LineString([s.a,s.b]).distance(entrance))
    surface.prism(frame["ring"], -1, 9.4, "#999895", "#878887")
    # The long strip of bright cladding wraps from Ateities Street to the entrance forecourt.
    for side in sides:
        if side.nx < -.15 or side is front:
            surface.wall(side, 0, 1, 3.4, 9.1, "#a64b45", .05)
        if side is front:
            surface.wall(side, .05,.90,1.05,8.0,"#49555a",.09)
            for i in range(1,16):
                surface.wall(side, i*.053+.03,i*.053+.034,1.05,7.95,"#898781",.13)
            for y in (3.4,6.1,8.0):
                side.box(model,.48,.42,y,[side.length*.90,.44,.95],"#af3e3a")
    # The secondary plant deck and the low rooflight follow the aerial image.
    a=frame["anchors"]
    x,z=a["rooflight"]
    width,depth=21,13
    model.box([x,9.6,z],[width,.42,depth],"#a4a4a0",front.yaw)
    for dx,dz in ((-1,-1),(1,-1),(1,1),(-1,1)):
        sx=dx*width/2;sz=dz*depth/2
        px=x+sx*cos(front.yaw)+sz*sin(front.yaw)
        pz=z-sx*sin(front.yaw)+sz*cos(front.yaw)
        model.beam([px,9.9,pz],[x,11.9,z],.16,"#b7b7b2")
    for i in range(3):
        model.box([a["plant"][0]+i*2.5,10.15,a["plant"][1]], [1.65,1.5,3.2],"#b8b8b1",front.yaw)
    surface.finish(model)


def market_canopy(model, frame):
    surface = _Surfaces()
    ring=frame["ring"]
    surface.prism(ring, 2.72, 2.97, "#706e64", "#929187")
    for x,z in ring[:-1]:
        model.box([x,1.30,z],[.16,2.85,.16],"#625e54")
    wall=max(_sides(ring),key=lambda s:s.length)
    for at in (.25,.75):
        wall.box(model, at, -1.3, .92, [wall.length*.43,.24,1.1],"#8e775d")
    surface.finish(model)


def passenger_station(model, frame):
    surface = _Surfaces()
    ring=frame["ring"]
    surface.prism(ring,-1.2,6.9,"#9d4944","#797c7b")
    # Two higher rectangles flank the lower central link on the aerial photograph.
    roof = Polygon(ring).buffer(-.24)
    platform_edge = max(_sides(ring), key=lambda side: side.length)
    ux, uz = cos(platform_edge.yaw), -sin(platform_edge.yaw)
    if ux < 0:
        ux, uz = -ux, -uz
    positions = [x*ux + z*uz for x,z in ring]
    start, length = min(positions), max(positions)-min(positions)
    for begin, end, top in ((.12,.31,7.55),(.55,.97,7.9)):
        points = [((start + part*length)*ux - t*uz, (start + part*length)*uz + t*ux)
                  for part,t in ((begin,-60),(end,-60),(end,60),(begin,60))]
        block = roof.intersection(Polygon(points))
        surface.prism(block.exterior.coords, 6.85, top, "#c8c6b8", "#827f79")
    for side in _sides(ring):
        if side.length < 3:
            continue
        surface.wall(side,0,1,.05,.6,"#a4a5a1",.04)
        surface.wall(side,0,1,6.46,6.9,"#d1d0c8",.07)
        bays=max(1,round(side.length/3.2))
        for i in range(bays):
            at=(i+.5)/bays
            if side.nz<-.25:
                surface.wall(side,at-.34/bays,at+.34/bays,3.1,5.9,"#59686e",.05)
            else:
                surface.wall(side,at-.19/bays,at+.19/bays,1.8,5.9,"#5b6264",.05)
        if side.length>12 and side.nz>.5:
            side.box(model,.5,.75,3.2,[min(7.5,side.length*.6),.32,1.8],"#cdcec8")
    surface.finish(model)
