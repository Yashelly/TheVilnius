"""Small public-art silhouettes in local metres. Dimensions are catalog estimates."""

from math import cos, sin, tau

BRONZE = "#686453"
STONE = "#a29a8d"


def bust(m, s):
    h = s["pedestal_m"]
    if s.get("column"):
        m.cylinder([0,h/2,0], .16,.19,h, "#8c9290")
    else:
        m.box([0,h/2,0], [.65,h,.57], STONE)
    m.sphere([0,h+.16,0], [.66,.38,.35], BRONZE)
    m.sphere([0,h+.5,0], [.31,.45,.32], BRONZE)
    if s.get("column"):
        m.sphere([0,h+.6,-.04], [.40,.34,.34], "#575349")


def mounted_group(m, s):
    m.box([0,1.25,0],[4.4,2.5,2.65], "#a78375")
    m.sphere([.45,4.14,-.38],[2.65,1.02,.86], BRONZE)
    for x in (-.43,1.30):
        for z in (-.69,-.12):
            m.beam([x,4,z],[x+.12,2.51,z],.13,BRONZE)
    m.beam([-.42,4.3,-.4],[-.9,5.08,-.4],.31,BRONZE)
    m.sphere([-1.07,5.12,-.4],[.88,.43,.42],BRONZE)
    for z in (-.54,-.27):
        m.beam([-.89,5.22,z],[-.83,5.51,z],.065,BRONZE)
    m.beam([1.62,4.32,-.4],[1.83,3.11,-.4],.13,BRONZE)
    for x in (-.91,-.52):
        m.beam([x,2.52,.62],[x+.03,3.78,.62],.15,BRONZE)
    m.cylinder([-.73,4.04,.62],.36,.49,1.25,BRONZE)
    m.sphere([-.78,4.97,.64],[.47,.60,.44],BRONZE)
    m.beam([-.99,4.52,.64],[-1.85,4.23,.84],.13,BRONZE)
    m.beam([-.44,4.49,.68],[-.14,3.87,.88],.13,BRONZE)
    m.beam([-.14,3.87,.88],[.97,4.29,.89],.053,"#948f77")


def throne(m, s):
    m.cylinder([0,.42,0],2.65,2.83,.84,STONE,48)
    m.box([0,2.35,-.53],[1.74,3.1,.56],STONE)
    m.box([0,1.53,.1],[1.63,1.4,1.45],STONE)
    m.cylinder([0,2.77,.16],.48,.76,1.92,STONE)
    m.sphere([0,3.99,.18],[.66,.79,.64],STONE)
    m.cylinder([0,4.34,.18],.39,.33,.31,STONE,10)
    for x in (-.52,.52):
        m.beam([x,3.32,.21],[x,2.75,.71],.19,STONE)
        m.beam([x*.68,2,.81],[x*.68,1.04,1.02],.22,STONE)
    m.beam([-.56,2.48,.73],[-.56,4.06,.73],.053,STONE)
    m.sphere([.54,3.01,.71],[.42,.42,.42],STONE)


def quay_arch(m, s):
    stations = [(-10,-5),(-8,1),(-6,5),(-3,8),(0,9),(3,8),(6,5),(8,1),(10,-5)]
    for (z,y),(nz,ny) in zip(stations,stations[1:]):
        m.beam([0,y,z],[0,ny,nz],.7,"#925339",20)
        m.sphere([0,ny,nz],[1.4,1.4,1.4],"#925339")


def basketball(m, s):
    for i in range(5):
        a = i*tau/5
        m.beam([1.2*cos(a),0,1.2*sin(a)], [1.50*cos(a),3.7,1.50*sin(a)], .33, STONE)
    m.sphere([0,4.1,0],[3.1,3.1,3.1],"#babfc0",32)


def swallows(m, s):
    m.cylinder([0,.33,0],1.2,1.4,.66,STONE)
    m.cylinder([0,2.16,0],.49,.76,3.02,BRONZE)
    m.sphere([0,4.05,0],[.67,.88,.68],BRONZE)
    m.beam([.25,3.4,0],[1.3,4.75,0],.22,BRONZE)
    # A rising arc of slender wings above the open hand.
    for i in range(7):
        a = i * .235
        x,y = 1.28+3.1*(1-cos(a)),4.70+2.7*sin(a)
        m.mesh([[x-.50,y+.17,-.21],[x,y,0],[x+.48,y+.17,.20],
                [x+.04,y-.12,.04],[x-.03,y+.02,-.24]],
               [[0,1,3],[1,2,3],[1,3,4]],BRONZE)


def leaning_cross(m, s):
    m.beam([-1.15,.06,0],[1.35,4.1,0],.16,"#595b57",4)
    m.beam([-.45,3.79,0],[1.98,2.31,0],.15,"#595b57",4)


def marker(m, s):
    form = s["recipe"]
    if form == "stone":
        m.sphere([0,.54,0],[1.36,1.15,.83],"#87857d",9)
    elif form == "stele":
        m.box([0,.91,0],[.82,1.82,.31],STONE)
    elif form == "cross":
        m.box([0,1.52,0],[.16,3.04,.16],"#68615a")
        m.box([0,2.18,0],[1.36,.16,.16],"#68615a")
    elif form == "wall_plaque":
        m.box(s["center_m"], [.48,.34,.06], "#786c59", yaw=s["yaw"])
    else:
        m.box([0,s["surface_offset_m"],0],[.46,.025,.46],"#bb9864")
        level = s["surface_offset_m"] + .019
        if s.get("footprints"):
            for x in (-.085,.085):
                m.sphere([x,level,0],[.088,.022,.23],"#665e50")
        else:
            m.cylinder([0,level,0],.13,.13,.012,"#876855",16)


def shabad(m, s):
    for x, scale, facing in [(-.47,1.0,1),(.48,.65,-1)]:
        def point(dx,y,z):
            return [x+dx*scale*facing,y*scale,z*scale]
        for z in (-.11,.11):
            m.beam(point(0,.70,z),point(.03,.07,z),.082*scale,BRONZE)
        m.cylinder(point(0,1.03,0),.21*scale,.28*scale,.82*scale,BRONZE)
        m.sphere(point(.04,1.63,0),[.31*scale,.40*scale,.32*scale],BRONZE)
        m.beam(point(.05,1.31,.16),point(.30,1.03,.15),.067*scale,BRONZE)
    m.cylinder([-.43,1.81,0],.22,.25,.055,BRONZE,16)
    m.cylinder([-.43,1.88,0],.156,.17,.13,BRONZE,16)
    m.beam([-.34,1.26,.15],[-.16,1.01,.18],.055,BRONZE)
    m.sphere([.31,.74,.08],[.31,.17,.15],BRONZE)
    m.sphere([.20,.84,.08],[.15,.16,.13],BRONZE)




def portrait(m, s):
    h = s["figure_m"]
    base = s.get("pedestal_m", .12)
    if s.get("lamp"):
        base = 1.12
        for x in (-.22,.22):
            m.beam([x,0,.24],[x,2.7,-.29],.042,BRONZE)
        for i in range(1,9):
            y=i*.30
            m.beam([-.22,y,.24-y*.196],[.22,y,.24-y*.196],.031,BRONZE)
    stone = s.get("finish", BRONZE)
    if not s.get("lamp"):
        m.box([0,base/2,0],[.75*h,base,.54*h],STONE)
    def at(x,y,z):
        return [h*x,base+h*y,h*z]
    seated = s.get("seated")
    for x in (-.09,.09):
        if seated:
            m.beam(at(x,.45,0),at(x,.36,.19),.08*h,stone)
        m.beam(at(x,.37,.19 if seated else 0),at(x,.04,.20 if seated else .03),.058*h,stone)
    if seated:
        m.box(at(0,.24,-.035),[h*.33,h*.46,h*.36],stone)
    m.cylinder(at(0,.52,0),.145*h,(.27 if s.get("gown") else .18)*h,.47*h,stone,10)
    m.sphere(at(0,.79,0),[.27*h,.23*h,.20*h],stone)
    m.sphere(at(0,.92,0),[.16*h,.21*h,.16*h],stone)
    for side in (-1,1):
        up = side==1 and s.get("lamp")
        m.beam(at(side*.14,.77,0),at(side*.22,1.08 if up else .52,.075),.047*h,stone)
    if s.get("lamp"):
        m.box(at(.22,1.19,.075),[.12*h,.18*h,.12*h],"#b8aa7b")
    if s.get("gown"):
        m.cylinder(at(0,.25,0),.15*h,.36*h,.43*h,stone,12)
        for side in (-1,1):
            m.beam(at(side*.14,.77,0),at(side*.27,.88,.03),.06*h,stone)
            m.beam(at(side*.27,.88,.03),at(side*.12,.91,.06),.05*h,stone)
        m.cylinder(at(0,1.015,0),.11*h,.085*h,.10*h,stone,8)


def portal(m, s):
    color = "#8c918d"
    m.box([0,.17,0],[2.65,.34,1.05],color)
    m.cylinder([0,.51,0],.36,.45,.69,color)
    for i in range(32):
        def rim(j):
            a=tau*j/32
            return [1.32*cos(a),1.87+1.32*sin(a),0]
        m.beam(rim(i),rim(i+1),.115,color)
    vertices=[[0,1.87,0]]+[rim(i) for i in range(32)]
    m.mesh(vertices, [[0,i+1,(i+1)%32+1] for i in range(32)],"#46595c")


def bench(m, s):
    for x in (-.69,.69):
        for z in (-.18,.18):
            m.beam([x,0,z],[x,.44,z],.05,BRONZE)
    m.box([0,.46,0],[1.89,.10,.53],BRONZE)
    m.box([0,.76,-.22],[1.89,.32,.08],BRONZE)
    m.sphere([1.04,.36,.10],[.42,.51,.15],BRONZE)
    m.sphere([1.04,.57,.10],[.30,.31,.14],BRONZE)
    m.beam([1.04,.60,.1],[.89,1.15,.1],.047,BRONZE)




def sacrifice(m, s):
    m.cylinder([0,.50,0],1.45,2.25,1.0,BRONZE,32)
    m.cylinder([0,1.50,0],.78,1.45,1.0,BRONZE,32)
    m.cylinder([0,2.0,0],.56,.82,.22,BRONZE,24)
    m.cylinder([0,3.8,0],.52,.83,3.4,BRONZE)
    m.sphere([0,6.12,0],[.64,.85,.67],BRONZE)
    for side in (-1,1):
        m.beam([side*.43,5.4,0],[side*.91,6.55,.02],.18,BRONZE)
        m.beam([side*.91,6.55,.02],[side*1.10,7.94,.08],.13,BRONZE)


def ballad(m, s):
    for x,z,h in [(-.68,.04,1.88),(0,-.18,2.14),(.67,.08,1.92)]:
        m.cylinder([x,h*.46,z],.41,.51,h*.91,BRONZE,6)
        m.sphere([x,h*.89,z],[.63,.67,.59],BRONZE,8)


def rider(m, s):
    m.box([0,.19,0],[3.25,.38,1.12],STONE)
    m.sphere([0,1.73,0],[2.26,.75,.66],BRONZE)
    for x in (-.70,.69):
        for z in (-.21,.21):
            m.beam([x,1.6,z],[x+.16,.39,z],.105,BRONZE)
    m.beam([-.64,1.85,0],[-1.02,2.62,0],.25,BRONZE)
    m.sphere([-1.18,2.6,0],[.66,.35,.32],BRONZE)
    m.beam([.91,1.88,0],[1.27,.99,0],.12,BRONZE)
    m.cylinder([.08,2.53,0],.22,.29,.88,BRONZE)
    m.sphere([.08,3.12,0],[.36,.44,.33],BRONZE)
    for side in (-1,1):
        m.beam([.08,2.13,side*.19],[.24,1.29,side*.34],.10,BRONZE)
        m.beam([-.04,2.81,side*.16],[-.50,2.47,side*.15],.08,BRONZE)




def granite_slab(m, s):
    m.box([0,.66,0],[1.12,1.32,.96],"#989989")
    profile=[[-1.28,1.96],[-1.16,1.44],[-.65,1.28],[.95,1.31],[1.14,1.57]]
    vertices=[[x,y,z] for z in (-.38,.38) for x,y in profile]
    n=len(profile)
    faces=[[0,i,i+1] for i in range(1,n-1)]+[[n,n+i+1,n+i] for i in range(1,n-1)]
    for i in range(n):
        j=(i+1)%n
        faces.extend([[i,j,i+n],[j,j+n,i+n]])
    m.mesh(vertices,faces,"#9d8476")


def fieldstone_cairn(m, s):
    for k in range(5):
        count=9-2*k
        for i in range(count):
            angle=tau*(i+.33*k)/count
            r=(4-k)*.28
            m.sphere([r*cos(angle),.25+k*.36,r*sin(angle)],
                     [.66,.52,.62],("#92887b","#817b71","#a3988a")[i%3],8)




def three_crosses(model, spec):
    """Three concrete crosses share a faceted plinth facing the Old Town."""
    from math import radians

    yaw = radians(spec["yaw_deg"])
    white, base = "#f4f3e8", "#deded4"

    def box(x, y, z, width, height, depth, color=white, turn=0):
        model.box([x*cos(yaw)+z*sin(yaw), y, z*cos(yaw)-x*sin(yaw)],
                  [width, height, depth], color, yaw+turn)

    box(0, .28, 0, 7.8, .56, 4.1, base)
    box(0, 1.15, -.38, 6.7, 1.65, 2.45)
    box(0, 2.65, -.62, 1.28, 3.75, 1.74)
    for side in (-1, 1):
        box(side*1.79, 2.22, -.21, 3.27, 3.16, 1.48, turn=side*.19)
    for x, z, height, arm_y, width in ((0,-.55,12,10.45,3.55),
                                        (-2.53,.20,9.3,7.88,2.52),
                                        (2.53,.20,9.3,7.88,2.52)):
        box(x, (height+3.33)/2, z, 1.0, height-3.33, .77)
        box(x, arm_y, z, width, .95, .77, turn=x*.069)

FORMS = {
    "three_crosses": three_crosses,
    "gediminas_group": mounted_group, "mindaugas_throne": throne, "quay_arch": quay_arch,
    "basketball": basketball, "swallows": swallows, "leaning_cross": leaning_cross,
    "bust": bust, "stone": marker, "stele": marker, "cross": marker, "wall_plaque": marker,
    "paving_tile": marker, "shabad": shabad, "portrait": portrait, "portal": portal,
    "guitar_bench": bench, "sacrifice": sacrifice, "ballad": ballad, "rider": rider,
    "granite_slab": granite_slab, "fieldstone_cairn": fieldstone_cairn,
}
