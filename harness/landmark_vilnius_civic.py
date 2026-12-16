"""Street and roof cues of three Vilnius civic and commercial buildings."""

from math import cos, pi, sin

from shapely.geometry import Polygon

from .landmark_next import _Side, _Surfaces, _glazing, _sides
from .landmark_palaces import _pitched


def data_agency(model, frame):
    s=_Surfaces()
    a=frame["anchors"]
    historic=_Side(a["east"],a["join"])
    modern=_Side(a["join"],a["west"])
    s.prism(frame["ring"],-1.6,14.7,"#c6c4b8","#888885")
    for front,height,depth in [(historic,19.5,15),(modern,15.4,11)]:
        corners=[front.at(0),front.at(1),front.at(1,-depth),front.at(0,-depth)]
        s.prism(corners,-1.6,height,"#ddd9ca","#9c9b95")
        if front is historic:
            _pitched(s,Polygon(corners),height,2.7,"#928582")
            for y in (4.2,14.6,19.5):
                front.box(model,.5,.16,y,[front.length+.42,.37,.7],"#ece6d6")
            for i in range(8):
                for floor in range(5):
                    u=(i+.5)/8
                    s.wall(front,u-.031,u+.031,.6+3.75*floor,3.0+3.75*floor,"#505256",.12)
            front.box(model,.5,.64,19.78,[front.length*.79,.58,1.9],"#c0b9a8")
        else:
            for i in range(12):
                u=(i+.5)/12
                s.wall(front,u-.029,u+.029,1.2,14.1,"#465054",.12)
                for y in (4.5,8,11.4):
                    front.box(model,u,.22,y,[front.length*.062,.34,.45],"#b8b9b4")
                front.box(model,i/12,.29,8,[.34,14,.86],"#efeee7")
    s.finish(model)


def pilaite_school(model,frame):
    s=_Surfaces()
    ring=frame["ring"]
    s.prism(ring,-1.5,14.4,"#c4c0b5","#656564")
    for f in _sides(Polygon(ring).simplify(.9).exterior.coords):
        if f.length<8:continue
        n=max(2,round(f.length/6.6))
        for storey in range(4):
            for i in range(n):
                base=(i+.5)/n
                half=(.38 if storey==0 or i%4!=3 else .22)/n
                s.wall(f,base-half,base+half,.8+storey*3.48,3.0+storey*3.48,
                       ("#696363","#7a7874","#675a4f")[(i+storey)%3],.09)
                f.box(model,base,.12,1.9+storey*3.48,[.12,2.2,.19],"#514c49")
    # The sports hall's roof is an occupied terrace recessed behind the eastern classroom ring.
    a=frame["anchors"]
    terrace=[a[k] for k in ("nw","ne","se","sw")]
    s.prism(terrace,14.42,14.55,"#a4a49a","#ac9f7d")
    for f in _sides(terrace):
        f.box(model,.5,0,15.13,[f.length,1.15,.22],"#aba99c")
    for x,z in terrace[:2]:
        model.box([x,15.18,z],[1.3,1.45,1.3],"#8d8c83")
    s.finish(model)


def pasilaiciai(model,frame):
    s=_Surfaces()
    s.prism(frame["ring"],-1.5,8.0,"#787c7a","#bdbcb4")
    a=frame['anchors']
    front=_Side(a['east'],a['west'])
    _glazing(s,front,0,5.25,1,3.8,.045)
    front.box(model,.48,.56,5.65,[front.length*.94,.55,1.8],"#414748")
    for f in _sides(frame["ring"]):
        if f.length>8:f.box(model,.5,.02,8.02,[f.length,.35,.32],"#e3e1d8")
    # Arrays on the main roof leave clear bands around the service plants.
    for u0,u1,start,end in ((.09,.39,11,45),(.45,.88,23,48),(.09,.86,51,60)):
        for y in range(start,end,2):
            x,z=front.at((u0+u1)/2,-y)
            model.box([x,8.24,z],[front.length*(u1-u0),.24,1.35],"#555b60",front.yaw)
    for u in (.48,.60,.74):
        for d in (9,14):
            x,z=front.at(u,-d)
            model.box([x,8.65,z],[2.5,1.3,2.1],"#8c8d85",front.yaw)
    s.finish(model)


def school_field(model,frame):
    """Marked grass pitch with open goals, scaled to the mapped touchlines."""
    s=_Surfaces()
    a=frame["anchors"]
    end1,end2=_Side(a["a"],a["b"]),_Side(a["d"],a["c"])
    def point(u,v,y):
        x,z=end1.at(v)
        xx,zz=end2.at(v)
        return [x+(xx-x)*u,y,z+(zz-z)*u]
    def mark(u, v, uu, vv):
        # Small segments follow the height grid under the playing surface.
        steps = max(1, round(20 * max(abs(uu-u), abs(vv-v))))
        for i in range(steps):
            def along(t):
                return point(u+(uu-u)*t, v+(vv-v)*t, .23)
            model.beam(along(i/steps), along((i+1)/steps), .115, "#edeada", sides=4)

    def surface(color, u, v, uu, vv, height):
        s.face(color, [point(u,v,height), point(uu,v,height),
                       point(uu,vv,height), point(u,vv,height)])

    for i in range(20):
        for j in range(10):
            surface("#658150", i/20, j/10, (i+1)/20, (j+1)/10, .09)
    if "track" in a:
        # Keep the running surface outside the grass footprint on both bends.
        length = ((end2.a[0]-end1.a[0])**2 + (end2.a[1]-end1.a[1])**2)**.5
        ratio = end1.length / length
        for i in range(20):
            for v, vv in ((-.08,0), (1,1.08)):
                surface("#b56553", i/20, v, (i+1)/20, vv, .06)
        for center, direction in ((1.0,1.0),(0.0,-1.0)):
            for i in range(24):
                t, tt = i*pi/24, (i+1)*pi/24
                v, vv = .5+.58*cos(t), .5+.58*cos(tt)
                s.face("#b56553", [point(center,v,.06),
                                   point(center+direction*.58*ratio*sin(t),v,.06),
                                   point(center+direction*.58*ratio*sin(tt),vv,.06),
                                   point(center,vv,.06)])
    for u in (.025,.5,.975):mark(u,.035,u,.965)
    for v in (.035,.965):mark(.025,v,.975,v)
    for u,sign in ((.025,1),(.975,-1)):
        lim=u+sign*.16
        mark(lim,.24,lim,.76)
        for v in (.24,.76):mark(u,v,lim,v)
        for v in (.43,.57):
            model.beam(point(u,v,.12),point(u,v,2.42),.095,"#deded3")
            model.beam(point(u,v,2.42),point(u-sign*.02,v,.12),.065,"#bdbeb5")
        model.beam(point(u,.43,2.42),point(u,.57,2.42),.095,"#deded3")
    for i in range(32):
        t=i*2*pi/32;end=(i+1)*2*pi/32
        mark(.5+.086*cos(t),.5+.14*sin(t),.5+.086*cos(end),.5+.14*sin(end))
    s.finish(model)
