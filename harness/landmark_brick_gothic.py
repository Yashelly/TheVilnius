"""Vilnius brick Gothic silhouettes from mapped axes and exterior photographs."""

from math import sin, pi

from .landmark_church_clubhouse import _cap, _cross
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_museums import _arch


BRICK = "#ab513a"
EDGE = "#ce7853"
GLASS = "#443f42"
TILE = "#97533e"


def vertex(side, fraction, height, offset=0):
    x, z = side.at(fraction, offset)
    return (x, height, z)


def lancet(surface, side, center, width, sill, spring, tip, color=GLASS, offset=.08):
    """Pointed opening with a projecting pair of curved masonry ribs."""
    half = width / (2 * side.length)
    for sign in (-1, 1):
        outline = [(center + sign * half, sill), (center + sign * half, spring)]
        for i in range(1, 9):
            t = i / 8
            outline.append((center + sign * half * (1 - t**1.65), spring + (tip-spring)*t))
        surface.face(color, [vertex(side, center, sill, offset)] +
                     [vertex(side, u, y, offset) for u, y in outline])
        for (u,y),(v,h) in zip(outline, outline[1:]):
            surface.face(EDGE, [vertex(side,u,y,offset+.08), vertex(side,v,h,offset+.08),
                                vertex(side,v+sign*.16/side.length,h+.12,offset+.08),
                                vertex(side,u+sign*.16/side.length,y+.12,offset+.08)])


def nave(surface, side, length, eave, peak, color=BRICK):
    for u in (0, 1):
        surface.face(color, [vertex(side,u,-1.3),vertex(side,u,-1.3,-length),
                             vertex(side,u,eave,-length),vertex(side,u,eave)])
        surface.face(TILE, [vertex(side,u,eave),vertex(side,u,eave,-length),
                            vertex(side,.5,peak,-length),vertex(side,.5,peak)])
    for d in (0,-length):
        surface.face(color,[vertex(side,0,-1.3,d),vertex(side,1,-1.3,d),vertex(side,1,eave,d),
                            vertex(side,.5,peak,d),vertex(side,0,eave,d)])


def pinnacle(model, surface, side, u, offset, base, height, radius):
    x,z = side.at(u,offset)
    _cap(surface,x,z,[(radius,base),(radius*.82,base+.5),(radius*.55,base+height*.48),
                      (radius*.10,base+height)],BRICK,8)
    for i in range(1,5):
        h=base+height*i/6
        r=radius*(1-i/6)
        _cap(surface,x,z,[(r,h),(r+.12,h+.08),(r*.85,h+.32)],EDGE,8)
    model.beam([x,base+height,z],[x,base+height+.8,z],.05,"#514d43")


def st_anne(model, frame):
    anchors=frame["anchors"]
    side=_Side(anchors["south"],anchors["north"])
    s=_Surfaces()
    nave(s,side,21,11.1,16.3)
    # The polygon also contains the narrow enclosure joining the freestanding bell tower.
    s.prism(frame["ring"],-1.6,2.1,BRICK,TILE)
    east=side.at(.5,-27.5)
    apse=[side.at(.14,-19.5),side.at(.86,-19.5),side.at(.86,-24),
          side.at(.68,-27.5),side.at(.32,-27.5),side.at(.14,-24)]
    s.prism(apse,-1.4,9.3,BRICK,TILE)
    for a,b in zip(apse,apse[1:]+apse[:1]):
        s.face(TILE,[(a[0],9.3,a[1]),(b[0],9.3,b[1]),(east[0],12,east[1]+.3)])
    # Three portals, tall recessed glazing and curving ribs constitute the west front.
    s.wall(side,.03,.97,0,13.3,BRICK,.15)
    for u in (.25,.5,.75):
        _arch(s,side,u,side.length*(.21 if u==.5 else .155),0,2.05,"#46332c",.26)
    side.box(model,.5,.34,4.35,[side.length,.38,.55],EDGE)
    for u,w in ((.27,.14),(.50,.29),(.73,.14)):
        lancet(s,side,u,w*side.length,5.1,10.6,13.7,GLASS,.32)
        for delta in (-.22,.22):
            side.box(model,u+delta*w,.54,8.45,[.14,6.6,.24],EDGE)
        # Interlaced ogees branch above the main glazing.
        for sign in (-1,1):
            rib=[vertex(side,u+sign*w*(.46*(1-t)+.115*sin(2*pi*t)),
                        8.7+5.25*t,.49) for t in (i/10 for i in range(11))]
            for a,b in zip(rib,rib[1:]):model.beam(a,b,.12,EDGE,sides=5)
    for u in (.16,.365,.635,.84):
        side.box(model,u,.48,8.8,[.37,8.4,.60],BRICK)
        side.box(model,u,.80,8.9,[.16,8.6,.21],EDGE)
        pinnacle(model,s,side,u,.50,12.95,2.4,.28)
    for u in (.07,.50,.93):
        central = u == .5
        r= .64 if central else 1.12
        h=19.8 if central else 18.4
        low=14.2 if central else .1
        x,z=side.at(u,.03)
        _cap(s,x,z,[(r,low),(r*.98,h-4.9),(r*1.10,h-4.7),(r*.86,h-4.45),
                    (r*.82,h),(r,h+.35)],BRICK,8)
        lancet(s,side,u,r*.75,h-4.05,h-1.1,h-.38,GLASS,r*1.04)
        if not central:
            for delta in (-.58,.58):
                side.box(model,u+delta*r/side.length,r*.80,8.3,[.22,8,.35],EDGE)
            for level in (4.5,12.9):
                _cap(s,x,z,[(r*.98,level),(r*1.10,level+.12),(r*1.10,level+.35)],EDGE,8)
        pinnacle(model,s,side,u,.03,h+.35,4.15 if central else 3.35,r*.66)
        if not central:
            for v in (-.7,.7):
                pinnacle(model,s,side,u+v*r/side.length,.12,h+.20,1.9,.27)
    for u in (.20,.35,.65,.80):
        pinnacle(model,s,side,u,.14,13.05,3.3,.44)
    for sign in (-1,1):
        # Paired ogees sweep in toward the central spire above the great window.
        path=[vertex(side,.5+sign*(.39*(1-t)+.043*sin(2*pi*t)),12.5+5.25*t,.56)
              for t in (i/14 for i in range(15))]
        for a,b in zip(path,path[1:]):model.beam(a,b,.19,EDGE,sides=5)
    for u in (0,1):
        flank=_Side(side.at(u,-21),side.at(u,0)) if u==0 else _Side(side.at(u,0),side.at(u,-21))
        for i in range(4):
            lancet(s,flank,(i+.5)/4,2.6,2.6,7.8,10.25)
            flank.box(model,i/4,.22,5.1,[.65,10.2,.65],BRICK)
    # The square neo-Gothic belfry stands south of the nave across an open gap.
    cx,cz=anchors["campanile"]
    b=_Side((cx-side.dx*.245,cz-side.dz*.245),(cx+side.dx*.245,cz+side.dz*.245))
    depth=b.length
    ring=[b.at(0,depth/2),b.at(1,depth/2),b.at(1,-depth/2),b.at(0,-depth/2)]
    s.prism(ring,-1.0,12.9,BRICK,TILE)
    for f in _sides(ring):
        a=f.a
        f.box(model,.5,.05,12.9,[f.length+.35,.48,.52],EDGE)
        lancet(s,f,.5,3.35,6.05,9.6,11.7,GLASS,.32)
        lancet(s,f,.5,2.3,0,2.5,4.5,"#48362e",.32)
        x,z=a
        _cap(s,x,z,[(.62,13),(.44,16.2),(.05,17.1)],BRICK,4)
    _cap(s,cx,cz,[(2.5,13),(1.6,14.8),(1.15,15.2),(1.15,18.3),(.06,21.5)],BRICK,8)
    _cross(model,cx,cz,21.5,1.2,b)
    s.finish(model)


def casimir(model, frame):
    a=frame["anchors"]
    front=_Side(a["left"],a["right"])
    s=_Surfaces()
    s.prism(frame["ring"],-1.6,7.8,BRICK,TILE)
    nave(s,front,43,9.8,15.9)
    transept=_Side(front.at(-.15,-19),front.at(-.15,-28))
    nave(s,transept,front.length*1.30,9.6,14.4)
    x,z=front.at(.50,-2.5)
    width=5.8
    for low,high,scale in [(0,13.5,1.0),(13.5,19.5,.87),(19.5,23,.78)]:
        model.box([x,(low+high)/2,z],[width*scale,high-low,width*scale],BRICK,front.yaw)
        model.box([x,high,z],[width*scale+.30,.32,width*scale+.30],EDGE,front.yaw)
        face=_Side(front.at(.5-width*scale/front.length/2,-2.5+width*scale/2),
                   front.at(.5+width*scale/front.length/2,-2.5+width*scale/2))
        lancet(s,face,.5,width*.47,low+.35,high-2.0,high-.6)
    _cap(s,x,z,[(3.1,23),(2.0,24),(.08,33.6)],"#605b55",8)
    _cross(model,x,z,33.6,1.7,front)
    for u in (.14,.86):
        lancet(s,front,u,1.6,2.1,5.4,7.2)
    for u in (0,1):
        f=_Side(front.at(u,-42),front.at(u,0)) if not u else _Side(front.at(u,0),front.at(u,-42))
        for i in range(7):
            lancet(s,f,(i+.5)/7,1.9,2,6.3,8.6)
            f.box(model,i/7,.12,3.9,[.56,7.8,.65],BRICK)
    s.finish(model)


def bernardine_nave(model,frame):
    """The larger church behind St Anne, with its contrasting stepped front."""
    a=frame["anchors"]
    front=_Side(a["south"],a["north"])
    s=_Surfaces()
    s.prism(frame["ring"],-1.6,8.5,"#c4a99b",TILE)
    nave(s,front,37,15,24,"#b98775")
    lancet(s,front,.5,6.6,4.2,9.0,12.4,GLASS)
    for lower,upper,half in [(14.7,17.4,.48),(17.4,20.0,.37),(20.0,22.0,.235),(22,24,.13)]:
        s.wall(front,.5-half,.5+half,lower,upper,"#be654a",.22)
        front.box(model,.5,.28,lower,[2*half*front.length+.35,.36,.56],"#eed6b8")
        count=round(half*12)
        for i in range(count):
            u=.5-half+(i+.5)*2*half/count
            lancet(s,front,u,1.05,lower+.18,upper-.64,upper-.2,"#e2c7af",.33)
    for u in (.02,.98):
        x,z=front.at(u,-1)
        _cap(s,x,z,[(1.05,0),(1.05,20.9),(.96,21.5),(.05,23.8)],BRICK,8)
    s.finish(model)
