"""Vilnius Business Stadium buildings and the pedestrian square facing Central."""

from math import cos, pi, sin

from .landmark_next import _Side, _Surfaces, _sides


def business_central(model, frame):
    anchors = frame["anchors"]
    south = _Side(anchors["sw"], anchors["se"])
    depth = 49.0
    surf = _Surfaces()

    def xy(u, v):
        return south.at(u, v * depth)

    def tower(lo, hi, floors, mirror):
        # The south edge bows back into each wing. Per-floor offsets open the terraces
        # on the square and leave the canyon between the two towers open above the atrium.
        for level in range(floors):
            fraction = level / (floors - 1)
            y = level * 3.9
            inset = 0.035 * fraction
            def perimeter(overhang):
                left = lo + inset - overhang * 0.010
                right = hi - inset + overhang * 0.010
                front = []
                for i in range(13):
                    t = i / 12
                    bend = sin(pi*t) * (0.055 + 0.080*fraction)
                    inner = (t if not mirror else 1-t)
                    v = 0.035 + bend + fraction * (0.025+0.12*inner) - overhang*(0.050+0.020*inner)
                    front.append(xy(left+(right-left)*t, v))
                return front + [xy(right, .95+overhang*.012), xy(left, .95+overhang*.012)]
            glass = perimeter(0)
            lip = perimeter(1)
            surf.prism(glass, y-.08, y+3.68, "#526675", "#70808a")
            for side in _sides(glass):
                count = max(1, round(side.length / 1.65))
                for i in range(count):
                    surf.wall(side, i/count, (i+0.91)/count, y+.21, y+3.50,
                              ("#596e7c", "#647a87", "#748690")[i%3], .025)
                    surf.wall(side, i/count, (i+0.06)/count, y+.13, y+3.54, "#354654", .045)
            # A continuous fascia rolls upward at the outside corner. The inner
            # end pulls back in plan and reveals the planted terrace below.
            rise = [0.2 + 1.15 * fraction * ((i/12 if mirror else 1-i/12)**2)
                    for i in range(13)] + [0.16, 0.16]
            for i, a in enumerate(lip):
                j=(i+1)%len(lip)
                b=lip[j]
                surf.face("#ece8e1", [(a[0],y+3.28+rise[i],a[1]),(b[0],y+3.28+rise[j],b[1]),
                                      (b[0],y+3.96+rise[j],b[1]),(a[0],y+3.96+rise[i],a[1])])
                g,h=glass[i],glass[j]
                surf.face("#c2a57d", [(a[0],y+3.28+rise[i],a[1]),(b[0],y+3.28+rise[j],b[1]),
                                      (h[0],y+3.33,h[1]),(g[0],y+3.33,g[1])])
                surf.face("#c9c7bc", [(a[0],y+3.96+rise[i],a[1]),(b[0],y+3.96+rise[j],b[1]),
                                      (h[0],y+3.93,h[1]),(g[0],y+3.93,g[1])])
            # Pale slab edge over a recessed warm soffit, prominent from the public forecourt.
            surf.roof(glass, y+3.93, "#a7ada9")
            if level in (2,4,6,floors-1):
                for i in range(1,12):
                    t=i/12
                    x,z = lip[i]
                    x2,z2 = glass[i]
                    if i%3:
                        model.box([(x+x2)/2,y+4.07,(z+z2)/2], [1.35,.29,.80], "#69775b", south.yaw)
            if level==floors-1:
                for t in (.32,.48,.69):
                    x,z=xy(lo+(hi-lo)*t,.66)
                    model.box([x,y+4.55,z],[3.3,1.2,2.4],"#888d89",south.yaw)

    tower(.012,.505,8,False)
    tower(.635,.988,9,True)
    # A two-storey glazed atrium and a fifth-level link span different depths of the recess.
    for a,b,lo,hi in ((.28,.72,0,7.6),(.37,.63,15.6,19.5)):
        # The fifth-floor link widens and sweeps into each terrace, with a pale
        # soffit visible from the square. Glazing sits back from the curved lip.
        if lo:
            lip = []
            glazing = []
            for i in range(19):
                t = i / 18
                u = .447 + .254 * t
                front = a - .26 * (2*t - 1)**2 - .09 * t
                lip.append(xy(u, front - .03))
                glazing.append(xy(u, front))
            return_edge = [xy(.701,b), xy(.447,b)]
            surf.prism(lip + return_edge, lo - .65, lo + .12, "#d4c2a8", "#ddd8ce")
            for i in range(1, len(lip)-1):
                surf.face("#dec9ad", [(x,lo-.65,z) for x,z in (lip[0],lip[i],lip[i+1])])
            ring = glazing + return_edge
        else:
            ring=[xy(.47,a),xy(.67,a),xy(.67,b),xy(.47,b)]
        surf.prism(ring,lo,hi,"#6e8591","#c8ced0")
        for side in _sides(ring):
            surf.wall(side,0,1,hi-.26,hi,"#e8e4de",.04)
            surf.wall(side,0,1,lo,lo+.31,"#dbd8d0",.04)
            bays=max(1,round(side.length/1.65))
            for i in range(bays):
                surf.wall(side,i/bays,(i+.05)/bays,lo+.3,hi-.2,"#384957",.05)
    surf.finish(model)


def business_office(model, frame):
    name = frame["id"]
    west = name.endswith("488934055")
    north = name.endswith("739265539")
    surf = _Surfaces()
    ring = frame["ring"]
    top = 29.5 if north or west else 31
    surf.prism(ring,-1.2,top,"#455058","#686e70")
    # West's dark grid frames a tall glazed break. North uses staggered warm metal fins.
    # North East's elevations read horizontally around the corner.
    for side in _sides(ring):
        bays=max(1,round(side.length/(2.4 if north else 3.6)))
        for row in range(8):
            low=top*row/8
            for i in range(bays):
                edge=0.11 if west else 0.035
                glass=("#647985","#72838b","#556a76")[(i//4+row//3)%3]
                if west and .43<i/bays<.66:glass="#91a2a9"
                surf.wall(side,(i+edge)/bays,(i+1-edge)/bays,low+.25,low+top/8-.33,glass,.045)
                if north:
                    a=(i+.02)/bays if row%2 else (i+.65)/bays
                    surf.wall(side,a,a+.29/bays,low+.12,low+top/8-.08,
                              ("#b68755","#90704c","#b1946c")[(i+row)%3],.12)
            if not (north or west):
                surf.wall(side,0,1,low+.09,low+.27,"#b8bdba",.075)
    surf.finish(model)


def stadium_square(model, frame):
    a=frame["anchors"]
    front=_Side(a["sw"],a["se"])
    surf=_Surfaces()
    def xy(u,v):
        return front.at(u,v)
    def patch(x0,x1,d0,d1,y,color):
        corners=[xy(x0,d0),xy(x1,d0),xy(x1,d1),xy(x0,d1)]
        surf.roof(corners,y,color)
    # Geography models follow terrain per vertex. Tile the paving so a single
    # large triangle cannot bridge over the fountain or bury the steps.
    for column in range(15):
        u = column / 15
        for row in range(8):
            v = row * 49 / 8
            top = (row + 1) * 49 / 8
            patch(u, (column + 1) / 15, v, top, .09, "#c7c3ba")
            if column:
                patch(u, u + .0018, v, top, .11, "#aaa79e")
            if row:
                patch(u, (column + 1) / 15, v, v + .11, .11, "#aaa79e")
    # The mapped fountain basin and water jets are owned by the dedicated fountain layer.
    for u,v,ru,rv in ((.105,13.8,.081,5.2),(.115,33,.075,6),(.85,13,.065,4.6),(.87,36,.084,5.0)):
        ring=[xy(u+ru*cos(i*pi/16),v+rv*sin(i*pi/16)) for i in range(32)]
        surf.prism(ring,.13,.61,"#c6c0b5","#758365")
        # Young multi-stem trees and low shrubs occupy the planted islands in
        # the completed plaza. Their positions and canopy sizes are estimated.
        for offset in (-.42, .38):
            x,z = xy(u + offset * ru, v + offset * rv)
            for dx,dz,height in ((-.62,.32,4.1),(.48,.52,4.7),(.18,-.60,3.8)):
                model.beam([x,.62,z], [x+dx,height,z+dz], .07, "#76685b", 6)
                model.sphere([x+dx,height+.45,z+dz], [1.65,2.1,1.42], "#728453", 8)
            model.sphere([x+1,.89,z-.7], [2.4,.74,1.6], "#626f46", 8)
        for j in range(7):
            x,z=ring[j+4];x2,z2=ring[j+5]
            model.beam([x,.69,z],[x2,.69,z2],.18,"#aa8b69",6)
    # Shallow concentric steps around the plaza's open gathering space.
    for j in range(4):
        r=9.6+j*1.05
        arc=[xy(.67+cos(t*pi/40)*r/front.length,5.8+sin(t*pi/40)*r) for t in range(4,36)]
        inner=[xy(.67+cos(t*pi/40)*(r-.95)/front.length,5.8+sin(t*pi/40)*(r-.95)) for t in reversed(range(4,36))]
        surf.prism(arc+inner,.12,.27+j*.20,"#a8a398","#ded6c9")
    surf.finish(model)
