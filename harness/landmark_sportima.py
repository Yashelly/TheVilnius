"""Sportima's steel football hall and northern service wings."""

from .landmark_next import _Surfaces, _sides


def sportima(model, frame):
    surface = _Surfaces()
    nw, ne, sw = (frame["anchors"][key] for key in ("nw", "ne", "sw"))
    crown = frame["height"]
    eave = 6.8
    front = 0

    def point(u, v, y):
        return [nw[0] + u*(ne[0]-nw[0]) + v*(sw[0]-nw[0]), y,
                nw[1] + u*(ne[1]-nw[1]) + v*(sw[1]-nw[1])]

    def face(color, *coords):
        surface.face(color, [point(*coord) for coord in coords])

    def arch(u):
        return eave + (crown-eave) * 4*u*(1-u)

    def end_panel(v, a, b, low, high, color):
        face(color, (a,v,low), (b,v,low), (b,v,high), (a,v,high))

    # Ribbed roof, arched steel fascia and translucent end screens.
    for i in range(40):
        a, b = i/40, (i+1)/40
        h, k = arch(a), arch(b)
        face('#636866', (a,front,h),(b,front,k),(b,1,k),(a,1,h))
        for end in (front,1):
            face('#d8deda', (a,end,h),(b,end,k),(b,end,k-1),(a,end,h-1))
            face('#507079', (a,end,-1.7),(b,end,-1.7),(b,end,k-1),(a,end,h-1))
            offset = end + (.001 if end == 1 else -.001)
            end_panel(offset,a,a+.0018,0,h-.95,'#bdc9c6')
            for level in (4,8,12,16,20):
                if min(h,k)-1 > level+.13:
                    end_panel(offset,a,b,level,level+.13,'#a8b7b7')

    # A continuous window ribbon sits behind the inclined frame feet.
    for west in (True,False):
        foot = 0 if west else 1
        wall = .018 if west else .982
        for low,high,color in ((-1.7,1,'#878b84'),(1,3.8,'#cecfca'),
                               (3.8,6.1,'#466573'),(6.1,eave,'#c6cbca')):
            face(color,(wall,front,low),(wall,1,low),(wall,1,high),(wall,front,high))
        for i in range(11):
            v = front+(1-front-.012)*i/10
            width = .010
            top = .042 if west else .958
            for z in (v,v+width):
                face('#c2c8c4',(foot,z,-1.3),(wall,z,-1.3),(top,z,arch(top)-.38),(top,z,arch(top)-.03))
            face('#d7dad4',(foot,v,-1.3),(foot,v+width,-1.3),
                 (top,v+width,arch(top)-.03),(top,v,arch(top)-.03))

    surface.finish(model)


def sportima_wings(model, frame):
    """The two blue wings and their recessed connector share one mapped outline."""
    surface = _Surfaces()
    ring = frame["ring"]
    top = frame["height"]
    surface.prism(ring, -1.7, top, '#e3e1d6', '#d2d0c3')
    for side in _sides(ring):
        if side.length > 85:
            continue  # Common wall with the hall.
        if abs(side.nx) > .75:
            surface.wall(side, 0, 1, -.25, top, '#326384', .035)
        else:
            surface.wall(side, 0, 1, top-1.05, top-.28, '#3c6279', .035)
            bays = max(1, round(side.length / 2.3))
            for i in range(bays):
                surface.wall(side, (i+.07)/bays, (i+.93)/bays, .65, 3.2, '#576e71', .04)
            surface.wall(side, 0, 1, top-.21, top, '#bdbfb9', .04)
    for x,z in frame["anchors"].values():
        model.box([x,top+.33,z], [1.3,.66,1.9], '#a3a6a2')
    surface.finish(model)
