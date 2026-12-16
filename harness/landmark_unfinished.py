"""A weathered construction site and an original, low-poly floral portrait for its street wall."""
from math import cos, sin, tau

from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from .landmark_next import _Surfaces, _sides


def _portrait(surface, wall, left, width, top):
    # Local poster coordinates run left to right, down from the parapet.
    def patch(colour, level, *points):
        def xyz(x, y):
            a, b = wall.at(left - width*x/(100*wall.length), .12 + .023*level)
            return a, top - (top-.6)*y/300, b
        poly = Polygon(points)
        if not poly.is_valid:
            raise ValueError(f"Invalid painted patch: {points}")
        for tri in constrained_delaunay_triangles(poly).geoms:
            surface.face(colour, [xyz(x,y) for x,y in list(tri.exterior.coords)[:3]])

    def dot(colour, level, x, y, rx, ry):
        patch(colour, level, *((x+rx*cos(i*tau/8), y+ry*sin(i*tau/8)) for i in range(8)))

    ink, hair, shadow = "#161623", "#30212b", "#714139"
    linen, blue, red, gold = "#f4e3bf", "#3586bd", "#ae2539", "#f7b939"
    patch(ink, 0, (0,0),(100,0),(100,300),(0,300))
    patch("#25253a", 1, (0,12),(40,53),(10,154),(0,170))
    patch("#4e232f", 1, (16,300),(32,187),(88,151),(99,300))
    # Burgundy bodice, embroidered sleeve, sash and ribbon.
    patch("#86253c", 2, (18,237),(26,119),(53,92),(76,95),(99,130),(100,233),(65,252))
    patch(linen, 3, (20,116),(40,103),(37,173),(52,197),(36,218),(18,202),(9,155))
    patch("#c7afa1", 4, (17,170),(27,194),(40,207),(36,215),(21,201))
    for x,y in ((23,131),(27,147),(28,164),(32,183),(42,196)):
        patch(red, 5, (x-7,y),(x,y-6),(x+7,y),(x,y+6))
        dot(linen, 6, x,y,2,2)
    patch(gold, 4, (89,122),(98,123),(57,240),(48,237))
    patch(red, 3, (25,250),(100,230),(100,238),(27,261))
    patch(blue, 3, (39,230),(50,239),(21,300),(12,300))
    patch(gold, 3, (46,243),(57,242),(31,300),(22,300))
    # Hair, neck and planes of the face.
    patch(hair, 3, (30,60),(51,33),(83,43),(90,81),(80,124),(71,91),
          (51,147),(31,159),(37,117),(26,101))
    patch(shadow, 4, (51,86),(69,82),(76,105),(57,119),(47,107))
    patch("#dda27a", 5, (53,96),(67,91),(70,103),(58,112),(51,105))
    patch("#f0c495", 5, (41,64),(53,52),(73,54),(82,64),(79,83),(70,96),
          (57,97),(45,87),(40,76))
    patch("#bd785c", 6, (68,54),(81,62),(79,83),(70,95),(64,96),(72,83),(75,69))
    patch("#fff0c4", 6, (43,65),(55,55),(61,56),(53,68),(45,74))
    patch("#a96b58", 7, (61,69),(65,81),(58,81))
    for x in (51,70):
        patch(hair, 7, (x-7,69),(x-2,66),(x+6,68),(x+6,70),(x-2,68))
        patch(linen, 7, (x-6,73),(x,70),(x+5,73),(x,75))
        dot(ink, 8, x,72.5,2.1,2.1)
    patch("#982637", 7, (54,86),(61,84),(69,86),(63,89),(58,89))
    # A wreath of poppies, cornflowers and pale daisies.
    for i,(x,y) in enumerate(((24,67),(28,52),(35,41),(46,36),(60,33),(74,35),(86,43),(91,55))):
        dot("#536844", 6, x,y,9,10)
        colour = (red,blue,linen,"#cf3a39")[i%4]
        for j in range(5):
            dot(colour, 7, x+4.3*cos(j*tau/5),y+4.3*sin(j*tau/5),3.7,3.8)
        dot(gold, 8, x,y,2.7,2.7)
    for i in range(7):
        dot(gold, 6, 43+6*i,110+10*sin(i*.5),2,2.2)
    for i in range(5):
        dot((blue,gold,linen)[i%3],5,58+3*i,193-10*i,3,3.5)


def unfinished_centre(model, frame):
    params = frame["params"]
    top = params["height_m"]
    ring = frame["ring"]
    sides = _sides(ring)
    north = min(sides, key=lambda s: s.at(.5)[1] if s.length>9 and s.at(.5)[0]>0 else 1e4)
    if north.nz > -.85 or north.length < params["portrait_m"]:
        raise ValueError("Check the street corner against the mapped northern return")
    surf = _Surfaces()
    plaster, opening = "#b5b1a8", "#28252a"
    surf.prism(ring, -.75, top, plaster, "#797770")
    for side in sides:
        surf.wall(side, 0, 1, -.4, 1.1, "#77756e", .022)
        surf.wall(side, 0, 1, top-.21, top+.04, "#605f5e", .025)
        if side.length<3:
            continue
        glass = side.nz>.65 or side.nx>.8
        if glass:
            # Exposed curtain-wall rails, missing glazing and chipped lower panels.
            count = max(3,round(side.length/1.85))
            for col in range(count):
                x = col/count
                surf.wall(side,x,(col+1)/count,0,top-.24,"#35404a",.04)
                for row in range(6):
                    a, b = row*top/6, (row+1)*top/6
                    wear = (col*13+row*7)%17
                    tint = (opening if wear<3 else ("#496073","#597687","#445c6f")[wear%3])
                    surf.wall(side,x+.04/count,(col+.96)/count,a+.13,b-.12,tint,.085)
                    if wear in (2,6,9):
                        a1,a2=side.at(x+.05/count,.115),side.at((col+.86)/count,.115)
                        surf.face("#8f9da0",[(a1[0],a+.2,a1[1]),(a2[0],a+.2,a2[1]),(a1[0],a+1.8,a1[1])])
            for i in range(1,6):
                side.box(model,.5,.5,i*top/6,[side.length,.11,.15],"#393c40")
                for j in range(0,count,2):
                    side.box(model,(j+.5)/count,.31,i*top/6,[.1,.12,.65],"#393c40")
            continue
        bays = max(1,round(side.length/3.3))
        for col in range(bays):
            x = (col+.5)/bays
            if side is north and x*side.length>side.length-params["portrait_m"]-1:
                continue
            half = .57/side.length
            for row in range(6):
                y = row*top/6
                if row and (col+2*row)%5==0:
                    surf.wall(side,x-half,x+half,y+.4,y+2.6,"#968e80",.03)
                    continue
                surf.wall(side,x-half,x+half,y+.42,y+2.76,opening,.05)
                if row==0 and col%3:
                    surf.wall(side,x-half,x+half,y+.46,y+2.7,"#947453",.085)
                    surf.wall(side,x-half,x+half,y+1.1,y+1.25,"#664f38",.12)
                else:
                    surf.wall(side,x-half,x+half,y+1.61,y+1.74,"#807d77",.085)
        if side.nz<-.85 and side is not north:
            for j in range(bays+1):
                side.box(model,j/bays,0,top+1.12,[.17,2.24,.19],"#555651")
            side.box(model,.5,0,top+2.2,[side.length,.15,.3],"#62625d")
    _portrait(surf,north,1,params["portrait_m"],top)
    surf.finish(model)
