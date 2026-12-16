"""The cemetery church, the first Calvary chapel, and the Vingis footbridge."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_museums import _arch
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_vilnius_courtyard_churches import _hall


def sorrows_chapel(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    side = _Side(a["left"], a["right"])
    wall, tile = "#e7dec7", "#a95d43"
    s.prism(frame["ring"], -0.8, 2.85, wall, tile)
    _hall(s, side, 9.0, side.length, 3.65, 5.85, wall, tile)
    for edge in _sides(frame["ring"]):
        s.wall(edge,0,1,.05,.38,"#b6aa95",.04)
        if edge.length>6:
            _arch(s,edge,.49,.95,1.14,2.38,"#706d65",.07)
    side.box(model,.5,.08,2.40,[.13,2.38,.13],"#faf5e8")
    side.box(model,.5,.08,2.85,[1.36,.14,.13],"#faf5e8")
    s.finish(model)


def euphrosyne(model, frame):
    s = _Surfaces()
    a = frame["anchors"]
    wall, trim, copper = "#e6dec1", "#efe9db", "#804d44"
    s.prism(frame["ring"],-1.0,4.35,wall,"#706e62")
    for side in _sides(Polygon(frame["ring"]).simplify(.25).exterior.coords):
        if side.length>3.1:
            _arch(s,side,.5,1.1,.95,2.7,"#545850",.06)
    for key,radius,base in (("rotunda",6.4,6.6),("sanctuary",4.45,5.25)):
        x,z=a[key]
        model.cylinder([x,base*.5,z],radius,radius,base,wall,32)
        model.cylinder([x,base-.17,z],radius+.2,radius+.2,.35,trim,32)
        for k in range(8):
            angle=k*pi/4
            side=_Side((x+radius*cos(angle-.18),z+radius*sin(angle-.18)),
                       (x+radius*cos(angle+.18),z+radius*sin(angle+.18)))
            _arch(s,side,.5,1.4,1.0,base-1.8,"#64706a",.13)
        for k in range(10):
            t,u=pi/2*k/10,pi/2*(k+1)/10
            model.cylinder([x,base+.5*radius*(sin(t)+sin(u)),z],radius*cos(u),radius*cos(t),radius*(sin(u)-sin(t)),copper,32)
        top=base+radius
        model.cylinder([x,top+.30,z],.23,.38,.61,"#867d60",12)
        model.beam([x,top+.44,z],[x,top+1.66,z],.065,"#c4ac75")
        model.beam([x-.38,top+1.28,z],[x+.38,top+1.28,z],.055,"#c4ac75")
    x,z=a["bell"]
    model.box([x,4.6,z],[4.12,9.2,4.12],wall)
    for angle in range(4):
        t=angle*pi/2
        side=_Side((x+2.94*cos(t-pi/4),z+2.94*sin(t-pi/4)),
                   (x+2.94*cos(t+pi/4),z+2.94*sin(t+pi/4)))
        _arch(s,side,.5,1.65,6.0,7.85,"#454b45",.07)
    model.cylinder([x,10.36,z],.25,2.8,2.35,copper,8)
    model.beam([x,11.44,z],[x,12.76,z],.065,"#c4ac75")
    model.beam([x-.39,12.35,z],[x+.39,12.35,z],.055,"#c4ac75")
    s.finish(model)


def vingis_cable_bridge(model, frame):
    a=frame["anchors"]
    axis=_Side(a["west"],a["east"])
    # The long water span starts at the western abutment; shorter approach spans
    # continue onto the floodplain east of the reinforced-concrete mast.
    mast=.58
    axis.box(model,.5,0,-.17,[axis.length,.36,6.5],"#8c8981")
    for offset in (-3.19,3.19):
        for h in (.49,1.22):
            p=axis.at(0,offset);q=axis.at(1,offset)
            model.beam([p[0],h,p[1]],[q[0],h,q[1]],.07,"#aea294")
        axis.box(model,.5,offset,-1.2,[axis.length,2.25,.25],"#79685e")
        for j in range(91):
            axis.box(model,j/90,offset,.62,[.075,1.24,.075],"#958d80")
    axis.box(model,mast,0,18.0,[2.3,39.0,1.7],"#cbc7b9")
    x,z=axis.at(mast)
    for t,h in ((.09,36.8),(.31,29.3),(.81,29.3),(.968,36.8)):
        p,q=axis.at(t)
        model.beam([x,h,z],[p,.36,q],.15,"#979c98",8)
