"""Two Vilnius public sports buildings with different roof and street profiles."""

from shapely.geometry import Polygon, box

from .landmark_next import _Surfaces, _sides, _glazing


def fabijoniskes_pool(model, frame):
    s = _Surfaces()
    footprint = Polygon(frame["ring"])
    s.prism(frame["ring"], -1.5, 6.4, "#b4b1a7", "#858582")
    split = frame["anchors"]["roof_seam"][0]
    hall = footprint.intersection(box(-200,-200,split,200))
    s.prism(hall.exterior.coords,6.3,8.6,"#8d908b","#777b78")
    for wall in _sides(frame["ring"]):
        if wall.length > 10 and (wall.nz < -.6 or wall.nx < -.7):
            _glazing(s,wall,.45,5.9,1,2.5,edge=.035)
        elif wall.length>8:
            s.wall(wall,0,1,5.6,6.0,"#727976",.06)
    for x,z in [frame["anchors"][k] for k in ("plant_north","plant_south")]:
        model.box([x,7.0,z],[4.3,1.2,2.1],"#a4a69e")
    s.finish(model)


def zirmunai_palace(model, frame):
    s = _Surfaces()
    s.prism(frame["ring"],-2,7.5,"#5a6668","#999891")
    for side in _sides(frame["ring"]):
        if side.length>3:
            _glazing(s,side,.4,6.8,2,3.0,edge=.055)
    # Terrace and auditorium rectangles are traced on the aerial roof, in local metres.
    a=frame["anchors"]
    for prefix,height,color in [("theatre",19.8,"#c6c5bd"),("fly",30,"#cecdc6"),("gym",12.7,"#b5b4ac")]:
        ring=[a[f"{prefix}_{corner}"] for corner in ("nw","ne","se","sw")]
        s.prism(ring,7.45,height,color,"#888984")
        for side in _sides(ring):
            s.wall(side,0,1,height-.55,height-.1,"#e2dfd3",.12)
            if prefix=="theatre":
                _glazing(s,side,8.1,10.6,1,3.2,edge=.16)
            if prefix=="fly" and side.length>12:
                for u in (.08,.92):
                    side.box(model,u,.45,(height+7.5)/2,[1.15,height-7.5,1.1],"#dddad1")
    s.finish(model)
