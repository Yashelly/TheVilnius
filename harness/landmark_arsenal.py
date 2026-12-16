"""Reconstruct the pre-renovation New Arsenal exterior on its cadastral outline."""
from math import cos, pi, sin

from shapely.geometry import LineString, Point

from .landmark_next import _Side, _Surfaces, _sides
from .landmark_museums import _window


def new_arsenal(model, frame):
    anchors = frame["anchors"]
    outer = frame["ring"][:-1]

    def corner(key):
        return min(outer, key=lambda point: Point(point).distance(Point(anchors[key])))

    front = _Side(corner("front_south"), corner("front_north"))
    back = _Side(corner("back_south"), corner("back_north"))
    # Both sides face the Mindaugas square, west of the arsenal.
    eaves = [p for p in outer if p not in [front.a, front.b]]
    s = _Surfaces()
    top = frame["height"]
    cornice = top * .64
    s.prism(eaves, -1.6, cornice, "#ece5d1", "#af6447")
    for wall in _sides(eaves):
        s.wall(wall, 0, 1, -.65, .56, "#a9a698", .05)
        s.wall(wall, 0, 1, cornice-.34, cornice, "#f3eddf", .15)
        if Point(wall.at(.5)).distance(Point(back.at(.5))) < 1:
            continue
        bays = max(1, round(wall.length / 4.55))
        for i in range(bays):
            at = (i + .5) / bays
            for y in (1, 4.7):
                _window(s, wall, at, 1.24, y, 2.45)
            s.wall(wall, i/bays, i/bays+.36/wall.length, .56, cornice-.3, "#f4edde", .09)

    # The long wings bend gently along the castle wall. Pair the opposite
    # eaves at each mapped change of direction and taper the ridge at both hips.
    ends = [corner(name) for name in ("west_south", "east_south", "west_north", "east_north")]
    near, far = LineString([ends[0], back.a, back.b, ends[2]]), LineString(
        [ends[1], corner("east_bend_south"), corner("east_bend_north"), corner("east_bend_end"), ends[3]])
    stations = {0, 1, .05, .95}
    for line in (near, far):
        stations.update(line.project(Point(p), normalized=True) for p in line.coords)
    sections = []
    for t in sorted(stations):
        a, b = [line.interpolate(t, normalized=True).coords[0] for line in (near, far)]
        mid = ((a[0]+b[0])/2, cornice + (top-cornice)*min(1, t/.05, (1-t)/.05), (a[1]+b[1])/2)
        sections.append(((a[0],cornice,a[1]),mid,(b[0],cornice,b[1])))
    for a,b in zip(sections, sections[1:]):
        s.face("#a45436", [a[0],b[0],b[1],a[1]])
        s.face("#a95536", [a[1],b[1],b[2],a[2]])
    for t in (.12,.28,.46,.66,.82):
        a,b = [line.interpolate(t, normalized=True).coords[0] for line in (near, far)]
        x,z = ((a[0]+b[0])/2,(a[1]+b[1])/2)
        model.box([x,top+.34,z],[.82,1,.65],"#dfd5bd",yaw=front.yaw)
        model.box([x,top+.86,z],[1.04,.16,.89],"#afa798",yaw=front.yaw)

    # The six shafts flank a central masonry arch in two groups of three.
    width = front.length
    floor, cap = .68, cornice-.9
    for i in (0.055,.15,.245,.755,.85,.945):
        x,z = front.at(i,-.49)
        model.cylinder([x,(cap+floor)/2,z],.41,.52,cap-floor,"#eee9d9",20)
        model.cylinder([x,cap-.12,z],.60,.53,.27,"#f8f1db",20)
        front.box(model,i,-.49,cap+.05,[1.25,.17,1.22],"#f1e8d4")
    back.box(model,.5,0,2.4,[3.2,3.8,.22],"#504737")
    arch = 2.08
    spring = 3.48
    for side in (-1,1):
        centre = .5 + side*(arch+.36)/width
        front.box(model,centre,-.61,(floor+cap)/2,[.72,cap-floor,1.0],"#eee7d6")
    for i in range(20):
        lo,hi = pi*i/20,pi*(i+1)/20
        points = [(cos(angle)*arch, spring+sin(angle)*arch) for angle in (lo,hi)]
        points.extend([(points[1][0],cap),(points[0][0],cap)])
        s.face("#ede7d6",[(x,y,z) for dx,y in points for x,z in [front.at(.5+dx/width,-.10)]])
        a,b = points[:2]
        s.face("#d3cbbb",[(x,y,z) for (dx,y),depth in [(a,-.10),(b,-.10),(b,-1.12),(a,-1.12)]
                          for x,z in [front.at(.5+dx/width,depth)]])
    outline = [front.a,front.b,back.b,back.a]
    s.prism(outline, -1.0, floor, "#928f85", "#b3b0a7")
    s.prism(outline,cap+.09,cornice+.4,"#ebe3ce","#ad5f41")
    for y,h,span in ((cap+.25,.19,1.02),(cornice+.35,.22,1.02),(cornice+.96,1.08,.94),
                     (cornice+1.91,.83,.50)):
        front.box(model,.5,-.35,y,[span*width,h,.82],"#efe7d4")
    for i in range(4):
        front.box(model,.5,.5-i*.36,(i+1)*.085,[width+.85,(i+1)*.17,1.1],"#aaa79e")
    s.finish(model)


def old_arsenal(model, frame):
    """Two low, tiled wings following the west and north edges of the courtyard."""
    from .landmark_museums import _arch

    ring = frame["ring"]
    a = frame["anchors"]
    wall = _Side(a["start"], a["end"])
    width = abs((a["rear"][0]-wall.a[0])*wall.nx+(a["rear"][1]-wall.a[1])*wall.nz)
    height = frame["height"]
    eave = height*.66
    s = _Surfaces()
    pale = "#e5dcce"
    s.prism(ring,-1.7,eave,pale,"#b35f44")
    west_wing = wall.nx > .8
    for side in _sides(ring):
        s.wall(side,0,1,-1.35,.49,"#a09985",.035)
        s.wall(side,0,1,eave-.27,eave,"#eee4d4",.12)
        if side.length < 6:
            continue
        bays = max(1,round(side.length/4.0))
        toward_court=side.nx*wall.nx+side.nz*wall.nz > .8
        for i in range(bays):
            pos=(i+.5)/bays
            if west_wing or toward_court:
                _window(s,side,pos,.97,eave*.58,eave*.29)
                if toward_court and i == (bays-2 if west_wing else bays//2):
                    _arch(s,side,pos,2.77,.04,1.8,"#514a42",.12)
                else:
                    _window(s,side,pos,.85,.82,1.28)
            else:
                _arch(s,side,pos,.50,eave*.59,eave*.8,"#8d887b",.07)
    if west_wing:
        _arch(s,wall,.23,3.25,.04,2.16,"#cec5b6",.22)
        _arch(s,wall,.23,2.94,.04,2.16,"#384746",.25)
        s.wall(wall,.23-.05/wall.length,.23+.05/wall.length,.04,3.48,"#7e827a",.27)
    # Interpolate from the four primary cadastral corners. The thin exterior
    # buttresses on the northern wing retain their own footprint and low cap.
    rear = _Side(a["rear"],a["rear_end"])
    def roof_point(t, fraction, level):
        x,z=wall.at(t); x1,z1=rear.at(t)
        return (x+(x1-x)*fraction,level,z+(z1-z)*fraction)
    hip = .46*width/wall.length
    first,last = roof_point(hip,.5,height),roof_point(1-hip,.5,height)
    near0,near1=roof_point(0,0,eave),roof_point(1,0,eave)
    far0,far1=roof_point(0,1,eave),roof_point(1,1,eave)
    for color,points in (("#a95135",[near0,near1,last,first]),("#aa563a",[far0,far1,last,first]),
                         ("#a75b3b",[near0,far0,first]),("#ae5c3a",[near1,far1,last])):
        s.face(color,points)
    for t in ((.17,.54,.83) if west_wing else (.24,.65,.90)):
        x,_,z=roof_point(t,.52,height)
        model.box([x,height+.31,z],[.65,.83,.62],"#d6cbb9",wall.yaw)
        model.box([x,height+.76,z],[.80,.15,.75],"#998d7c",wall.yaw)
    if west_wing:
        for i in range(8):
            t=.14+.102*i
            s.face("#58727a",[roof_point(u,f,eave+(height-eave)*f*2+.055)
                               for u,f in ((t-.010,.12),(t+.010,.12),(t+.010,.22),(t-.010,.22))])
    s.finish(model)
