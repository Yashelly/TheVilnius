"""Street silhouettes for three Vilnius parishes, aligned to mapped building corners."""

from math import cos, pi, sin

from shapely.geometry import Polygon, box

from .gabled_hall import gabled_hall
from .landmark_church_clubhouse import _cap, _cross
from .landmark_museums import _arch, _pediment
from .landmark_next import _Side, _Surfaces, _sides


def _monastery(s, ring, walls, roof, eave=8.0, low=-1.6, storeys=2, glass="#4c5356", trim="#efe4cf"):
    """Plaster walls with a window per 3.4 m bay on each registered storey, a cornice band, and an irregular
    hipped roof over the whole ring (wings peak along their medial line). Wall colour, bay and window sizes are
    estimated; the storeys are the register's (2)."""
    from shapely.geometry import Polygon as _Polygon
    from .city_roofs import rise_for, Frame as _RoofFrame
    from .city_roofs import roof_mesh
    footprint = _Polygon(ring).buffer(0)
    rise = rise_for("hipped", eave / 0.64, _RoofFrame(footprint))
    rings, vertices, faces, top = roof_mesh(footprint, footprint, "hipped", eave + rise)
    storey = top / storeys
    for side in _sides(rings[0]):  # the cadastral ring has no courtyard
        s.wall(side, 0, 1, low, top, walls)
        s.wall(side, 0, 1, top - 0.45, top, trim, 0.06)
        bays = int(side.length // 3.4)
        if bays < 1:
            continue
        half = min(0.6, side.length / bays * 0.3) / side.length
        for level in range(storeys):
            sill = level * storey + storey * 0.32
            for bay in range(bays):
                u = (bay + 0.5) / bays
                s.wall(side, u - half, u + half, sill, sill + storey * 0.42, glass, 0.05)
    for a, b, c in faces:
        (ax, az, ay), (bx, bz, by), (cx, cz, cy) = vertices[a], vertices[b], vertices[c]
        points = [(ax, ay, az), (bx, by, bz), (cx, cy, cz)]
        if (bx - ax) * (cz - az) - (cx - ax) * (bz - az) > 0:
            points.reverse()  # face up in the model's frame, as _Surfaces.roof orients its triangles
        s.face(roof, points)


def twin_tower_church(model, frame):
    anchors = frame["anchors"]
    front = _Side(anchors["left"], anchors["right"])
    end = anchors["apse"]
    length = max(1, -(front.nx * (end[0]-front.a[0]) + front.nz * (end[1]-front.a[1])))
    philip = "cloister" in anchors
    wall, trim = ("#ae5142", "#f3dec4") if philip else ("#e8c3b9", "#f8eadd")
    tile, metal = ("#ac654d", "#626964") if philip else ("#aa6049", "#756b62")
    eave, peak = (18.2, 24.5) if philip else (14.3, 21.3)
    s = _Surfaces()
    if philip:
        # The cadastral feature includes the adjoining former monastery. The orthophoto (ORT10LT, 1.8 m per pixel)
        # shows pitched red tile roofs over its wings, so it carries an irregular hipped roof rather than a flat top
        # (detail seams follow-up 2; the shape follows the city proxy roof of the massing level).
        _monastery(s, frame["ring"], "#dccaa8", "#ac715f")
    def span(start, stop, inset=0):
        return [front.at(inset, -start), front.at(1-inset, -start),
                front.at(1-inset, -stop), front.at(inset, -stop)]
    body = span(0, length*.85, .17 if philip else 0)
    s.prism(body, -1.8, eave, wall, tile)
    ridge = [front.at(.5, 0), front.at(.5, -length*.85)]
    for a,b in [(body[0],body[3]),(body[1],body[2])]:
        s.face(tile, [(a[0],eave,a[1]),(b[0],eave,b[1]),
                      (ridge[1][0],peak,ridge[1][1]),(ridge[0][0],peak,ridge[0][1])])
        side = _Side(a,b)
        # Keep openings outside both long walls, irrespective of traversal direction.
        if (side.nx*(a[0]-ridge[0][0])+side.nz*(a[1]-ridge[0][1])) < 0:
            side = _Side(b,a)
        for i in range(5):
            _arch(s, side, (i+.5)/5, 2.25, eave*.43, eave*.77, "#52595a", .08)
    apse = span(length*.80, length, .22)
    if philip:
        apse = [front.at(.5+.28*cos(i*pi/12), -length*(.80+.20*sin(i*pi/12))) for i in range(13)]
    s.prism(apse, -1.6, eave*.76, wall, tile)
    if philip:
        x, z = front.at(.5, -length*.80)
        for a, b in zip(apse, apse[1:]):
            s.face(tile, [(a[0], eave*.76, a[1]), (b[0], eave*.76, b[1]), (x, eave, z)])
    for pos in (.14,.86):
        width = front.length*(.27 if philip else .24)
        for low, high, scale in [(0,eave,1),(eave,eave+5.0,.90),(eave+5.0,eave+10.5,.72)]:
            center = front.at(pos, -width/2)
            model.box([center[0],(low+high)/2,center[1]],[width*scale,high-low,width*scale],wall,front.yaw)
            model.box([center[0],high-.12,center[1]],[width*scale+.34,.44,width*scale+.34],trim,front.yaw)
            face = _Side(front.at(pos-width*scale/front.length/2, -(1-scale)*width/2),
                         front.at(pos+width*scale/front.length/2, -(1-scale)*width/2))
            if low:
                # The belfry openings wrap the corners and are visible from oblique approaches.
                for edge in (-1, 1):
                    u = pos + edge * width * scale / (2 * front.length)
                    flank = _Side(front.at(u, -width/2-width*scale/2), front.at(u, -width/2+width*scale/2))
                    if edge == -1:
                        flank = _Side(flank.b, flank.a)
                    _arch(s, flank, .5, width*scale*.43, low+.56, high-1.6, "#4c4845", .12)
                _arch(s,face,.5,width*scale*.43,low+.56,high-1.6,"#4c4845",.08)
            for u in (.10,.90):
                face.box(model,u,.12,(low+high)/2,[.38,high-low-.4,.31],trim)
        x,z=center
        cap=eave+10.5
        profile=[(width*.40,cap),(width*.42,cap+.55),(width*.22,cap+1.9),
                 (width*.23,cap+2.7),(width*.12,cap+3.4),(.05,cap+5.0)]
        if philip:
            profile = [(width*.40,cap),(width*.30,cap+.48),(width*.18,cap+.7),
                       (width*.17,cap+1.4),(.05,cap+1.8)]
        _cap(s,x,z,profile,metal,8)
        _cross(model,x,z,profile[-1][1],1.8,front)
    s.wall(front,.25,.75,-1.6,eave+.45,wall,.04)
    _pediment(s,front,.5,front.length*.51,eave,peak-eave+.8,wall,.1)
    _arch(s,front,.5,3.8,0,4.2,"#4d3e34",.18)
    _arch(s,front,.5,2.4,eave*.58,eave*.80,"#56595d",.18)
    for u in (.30,.365,.635,.70):
        front.box(model,u,.23,eave*.49,[.56,eave*.96,.46],trim)
    if philip:
        s.wall(front,.393,.607,eave,peak+1.0,wall,.31)
        _arch(s,front,.50,2.1,eave+.42,peak-.92,"#a35240",.40)
        _pediment(s,front,.50,front.length*.27,peak+.9,1.65,trim,.44)
        _pediment(s,front,.50,front.length*.21,peak+1.0,1.15,wall,.48)
        front.box(model,.50,.32,eave*.45,[5.6,.45,.65],trim)
    else:
        _pediment(s,front,.5,front.length*.54,eave+.20,peak-eave+1.05,trim,.34)
        _pediment(s,front,.5,front.length*.45,eave+.45,peak-eave+.25,wall,.40)
        x,z=front.at(.5,.53)
        model.sphere([x,peak-1.2,z],[1.0,1.0,1.0],"#524e4b")
        for u in (.33,.67):
            _arch(s,front,u,1.05,eave*.58,eave*.74,"#a89386",.47)
    for y in [6.8,eave-.15]:
        front.box(model,.5,.25,y,[front.length*.54,.5,.55],trim)
    s.finish(model)


def pilaite_chapel(model, frame):
    footprint = Polygon(frame["ring"])
    cut = frame["anchors"]["join"][1]
    west,min_z,east,max_z = footprint.bounds
    # The low long parish wing meets the wider chapel at its north end.
    for area, eave, ridge in [(box(west-1,cut,east+1,max_z+1),3.4,6.6),
                              (box(west-1,min_z-1,east+1,cut),4.3,8.0)]:
        part = footprint.intersection(area)
        if part.is_empty:
            continue
        p = gabled_hall(model, {"ring": list(part.minimum_rotated_rectangle.exterior.coords)},
                        eave,ridge,"#e3dbbf","#665f59")
        for v in (-.003,1.003):
            for i in range(4):
                u=(i+.5)/4
                model.mesh([p(u-.065,v,.85),p(u+.065,v,.85),p(u+.065,v,eave-.45),p(u-.065,v,eave-.45)],
                           [[0,1,2],[0,2,3]],"#5b6261")
    x,z=frame["anchors"]["cross"]
    model.beam([x,7.7,z],[x,9.5,z],.085,"#55534c")
    model.beam([x-.38,8.96,z],[x+.38,8.96,z],.07,"#55534c")
