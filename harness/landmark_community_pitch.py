"""Fit a small community football pitch and its equipment to four mapped corners."""

from math import cos, pi, sin

from .landmark_next import _Side, _Surfaces


def community_football_pitch(model, frame):
    corners = frame["anchors"]
    north = _Side(corners["northwest"], corners["northeast"])
    south = _Side(corners["southwest"], corners["southeast"])
    surface = _Surfaces()

    def point(u, v, height):
        x1, z1 = north.at(u)
        x2, z2 = south.at(u)
        return [x1 + v*(x2-x1), height, z1 + v*(z2-z1)]

    def stripe(a,b):
        model.beam(point(*a,.075), point(*b,.075), .065, "#ecebd9", sides=4)

    surface.prism(frame["ring"], -.45, .05, "#537448", "#628555")
    for v in (.04,.96):
        stripe((.022,v),(.978,v))
    for u in (.022,.5,.978):
        stripe((u,.04),(u,.96))
    for i in range(32):
        a,b = i * 2*pi/32, (i+1) * 2*pi/32
        stripe((.5+.072*cos(a), .5+.148*sin(a)), (.5+.072*cos(b), .5+.148*sin(b)))
    for u, sign in ((.022,1),(.978,-1)):
        line = u+sign*.115
        stripe((line,.30),(line,.70))
        for v in (.30,.70):
            stripe((u,v),(line,v))
        # The opening-day photographs show striped mini-goals and green ball nets.
        for v in (.425,.575):
            for band in range(8):
                model.beam(point(u,v,band*.25), point(u,v,(band+1)*.25),
                           .085, ("#e0dbd2","#b93d39")[band%2])
            model.beam(point(u,v,2), point(u-sign*.02,v,.08), .055, "#b0b4a9")
        for band in range(12):
            model.beam(point(u,.425+.15*band/12,2), point(u,.425+.15*(band+1)/12,2),
                       .085, ("#e0dbd2","#b93d39")[band%2])
        end = u-sign*.022
        for v in (.12,.5,.88):
            model.beam(point(end,v,0),point(end,v,4.35),.075,"#53594e")
        for row in range(9):
            h = .2+row*.5
            model.beam(point(end,.12,h),point(end,.88,h),.022,"#547459", sides=4)
        for col in range(24):
            v = .12+.76*col/23
            model.beam(point(end,v,.2),point(end,v,4.2),.019,"#547459", sides=4)
    surface.finish(model)
