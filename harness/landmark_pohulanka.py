"""Vilnius theatre, parish, rail and pedestrian structures from mapped sites."""

from math import atan2, cos, hypot, pi, sin

from shapely.geometry import Polygon

from .landmark_museums import _arch, _window
from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def old_theatre(model, frame):
    surface = _Surfaces()
    cream, trim, tile = "#e0d9c8", "#f0e9d8", "#ae5b43"
    outline = Polygon(frame["ring"])
    surface.prism(frame["ring"], -1.5, 11.6, cream, tile)
    _pitched(surface, outline, 11.6, 4.1, tile)
    anchors = frame["anchors"]
    front = _Side(anchors["east"], anchors["west"])

    def wing(left, right, near, far, eave, rise):
        ring = [front.at(left, -near), front.at(right, -near),
                front.at(right, -far), front.at(left, -far)]
        surface.prism(ring, 11.55, eave, cream, tile)
        _pitched(surface, Polygon(ring), eave, rise, tile)
        return ring

    wing(.14, .86, 2, 14, 14.5, 3.8)
    wing(.10, .90, 14, 36, 14.8, 4.0)
    tower = wing(.13, .87, 34, 43, 21.3, 2.8)
    for side in _sides(tower):
        side.box(model, .5, .15, 20.65, [side.length+.4, .45, .55], trim)
        for j in range(max(1, round(side.length/3.2))):
            u = (j+.5)/max(1, round(side.length/3.2))
            _arch(surface, side, u, .82, 18.5, 19.5, "#867b69", .06)
    for side in _sides(frame["ring"]):
        if side.length < 4:
            continue
        side.box(model, .5, .11, 4.15, [side.length, .22, .35], trim)
        for j in range(max(1, round(side.length/3.8))):
            u = (j+.5)/max(1, round(side.length/3.8))
            _arch(surface, side, u, 1.15, .55, 2.65, "#514a41", .06)
            _window(surface, side, u, 1.12, 6, 2.1)
    # The central bay rises above two low wings. Its cornice follows a shallow arch.
    front.box(model, .5, .24, 8.15, [front.length*.53, 14.4, .9], cream)
    for j in range(16):
        u, v = j/16, (j+1)/16
        xa, za = front.at(.23+.54*u, .8)
        xb, zb = front.at(.23+.54*v, .8)
        ya, yb = (14.4+1.85*sin(t*pi)**2 for t in (u,v))
        surface.face(cream, [(xa,13,za),(xb,13,zb),(xb,yb,zb),(xa,ya,za)])
        model.beam([xa,ya,za],[xb,yb,zb],.19,trim)
    for u in (.38,.5,.62):
        _arch(surface, front, u, 2.25, .02, 2.65, "#403d38", .77)
        _window(surface, _Side(front.at(.26,.65),front.at(.74,.65)), (u-.26)/.48, 1.25, 6.35, 2)
    front.box(model,.5,1.05,4.35,[front.length*.45,.45,2.4],trim)
    front.box(model,.5,1.92,5.05,[front.length*.44,.95,.25],"#a98877")
    # The street porch projects beyond the pilasters; its arcade supports the balcony.
    porch = _Side(front.at(.26,2.1),front.at(.74,2.1))
    porch.box(model,.5,0,2.0,[porch.length,4,.28],cream)
    for u in (.19,.5,.81):
        _arch(surface,porch,u,2.4,.15,2.5,"#373633",.18)
    for u in (.12,.22,.78,.88):
        front.box(model,u,.17,10.05,[.66,.86,.27],"#aa9f8d")
    for j in range(3):
        front.box(model,.40+j*.10,.82,11.55,[1.45,1.35,.2],"#665d52")
    for j in range(5):
        front.box(model,.5,2+j*.45,.72-j*.14,[front.length*.46,.22,.52],"#aaa394")
    surface.finish(model)


def rasu_apostolic(model, frame):
    surface = _Surfaces()
    wall, roof = "#ddb9a8", "#554e51"
    surface.prism(frame["ring"], -1.4, 5.2, wall, roof)
    a = frame["anchors"]
    ring = [a[k] for k in ("nw","ne","se","sw")]
    surface.prism(ring, 5.1, 7.1, wall, roof)
    _pitched(surface, Polygon(ring), 7.1, 4.85, roof)
    x,z = Polygon(ring).centroid.coords[0]
    model.box([x,12.35,z],[2.5,1.5,2.5],"#5c6468")
    model.cylinder([x,13.4,z],0,2.1,1.05,"#4c4749",4,pi/4)
    for side in _sides(ring):
        surface.wall(side,.39,.61,.8,6.85,"#454b52",.10)
        for u in (.16,.26,.74,.84):
            surface.wall(side,u-.018,u+.018,5.25,6.8,"#55515a",.09)
        side.box(model,.5,.18,4.5,[side.length*.23,.17,.4],"#a99386")
    surface.finish(model)


def airport_lift(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    axis = _Side(a["south"], a["north"])
    def point(u, off, h):
        x,z = axis.at(u,off)
        return [x,h,z]
    # The platform shelter, lift and elevated terminal access meet at three different levels.
    surface.prism(frame["ring"], -.45, .2, "#a29b90", "#c5bdb0")
    # The rail operator's platform photograph places the waiting edge between the
    # track and the lift. The track is mapped; the platform length is estimated.
    rail = _Side(a["track_south"], a["track_north"])
    rail.box(model, .5, -2.95, .18, [rail.length, .42, 2.7], "#b9b1a2")
    rail.box(model, .5, -1.84, .405, [rail.length, .035, .18], "#d9c371")
    tower = [axis.at(u,d) for u,d in ((.40,-1.7),(.91,-1.7),(.91,2.1),(.40,2.1))]
    surface.prism(tower, .2, 10.8, "#728a92", "#959ba0")
    for side in _sides(tower):
        _glazing(surface,side,.4,10.7,4,1.6,.035)
        for j in range(4):
            side.box(model,j/3,.12,5.45,[.14,10.9,.18],"#c5cecb")
    for j in range(12):
        t,k = j*pi/12,(j+1)*pi/12
        surface.face("#9babad",[point(.4,.2+1.95*cos(t),10.8+1.75*sin(t)),
                                point(.91,.2+1.95*cos(t),10.8+1.75*sin(t)),
                                point(.91,.2+1.95*cos(k),10.8+1.75*sin(k)),
                                point(.4,.2+1.95*cos(k),10.8+1.75*sin(k))])
    axis.box(model,.22,.15,3.2,[axis.length*.56,.27,5.15],"#c8d0ce")
    for u in (.0,.29):
        for d in (-2.1,2.1):
            model.beam(point(u,d,.1),point(u,d,3.23),.095,"#94918b")
    walkway=_Side(a["lift"],a["terminal"])
    walkway.box(model,.5,0,6.3,[walkway.length,.45,3.0],"#8e928c")
    for d in (-1.42,1.42):
        walkway.box(model,.5,d,7.3,[walkway.length,.14,.12],"#b8c2c3")
        for j in range(10):
            walkway.box(model,j/9,d,6.82,[.1,1.05,.11],"#9fa9aa")
    surface.finish(model)


def voke_platform(model, frame):
    surface = _Surfaces()
    surface.prism(frame["ring"], -.55, .28, "#8f8980", "#afa99b")
    for edge in _sides(frame["ring"]):
        if edge.length > 10:
            edge.box(model,.5,-.17,.30,[edge.length,.045,.15],"#d4c595")
    edge = max(_sides(frame["ring"]), key=lambda side: side.length)
    edge.box(model,.51,-1.15,.85,[2.1,.15,.55],"#786958")
    for u in (.49,.53):
        edge.box(model,u,-1.15,.55,[.16,.5,.45],"#635f59")
    surface.finish(model)


def necktie_bridge(model, frame):
    a,b = frame["line"][0],frame["line"][-1]
    dx,dz = b[0]-a[0], b[1]-a[1]
    length = hypot(dx,dz)
    dx,dz = dx/length,dz/length
    yaw = -atan2(dz,dx)
    def p(s,t,h):
        return [a[0]+s*dx-t*dz,h,a[1]+s*dz+t*dx]
    yellow="#e0b727"
    half=frame["carriageway_width_m"]/2
    model.box(p(length/2,0,.03),[length,.32,half*2],"#90897a",yaw)
    colors=("#a8594b","#33577b","#88749b","#a48e65","#687887","#a33b50","#474e50")
    cloth=_Surfaces()
    for side in (-half,half):
        for h in (.18,1.12,3.75):
            model.beam(p(0,side,h),p(length,side,h),.11,yellow,4)
        for j in range(13):
            s=length*j/12
            model.beam(p(s,side,.18),p(s,side,3.75),.10,yellow,4)
            if j<12:
                model.beam(p(s,side,.18 if j%2==0 else 3.75),
                           p(length*(j+1)/12,side,3.75 if j%2==0 else .18),.13,yellow,4)
        # Sparse clusters stand in for the changing public collection.
        for j in range(88):
            s=.8+(length-1.6)*(j+.22*sin(j*4))/88
            y=1.65+.25*sin(j*1.7)
            t=side*1.04
            cloth.face(colors[(j*3+int(side>0))%len(colors)],
                       [p(s-.08,t,y),p(s+.1,t,y),p(s+.15,t+.04,y-.61),
                        p(s+.04,t+.04,y-.79),p(s-.10,t,y-.63)])
    for j in range(13):
        s=length*j/12
        model.beam(p(s,-half,3.75),p(s,half,3.75),.09,yellow,4)
    cloth.finish(model)
