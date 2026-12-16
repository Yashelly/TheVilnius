"""The narrow red suspension footbridge across the Vokė in Grigiškės."""

from math import atan2, hypot


def grigiskes_footbridge(model, frame):
    a, b = frame["line"][0], frame["line"][-1]
    dx, dz = b[0] - a[0], b[1] - a[1]
    length = hypot(dx, dz)
    dx, dz = dx / length, dz / length
    yaw = -atan2(dz, dx)
    def p(s, t, y):
        return [a[0] + dx*s - dz*t, y, a[1] + dz*s + dx*t]

    half = frame["carriageway_width_m"] / 2
    def sag(s):
        return -.17 * (1-(2*s/length-1)**2)
    def cable(s):
        return 1.03 + 2.85 * (2*s/length-1)**2

    count = round(length/.24)
    for i in range(count):
        s = (i + .5) * length/count
        colour = ("#a56251", "#a86455", "#9e5e50")[i % 3]
        model.box(p(s,0,sag(s)+.05), [length/count-.012, .13, 2*half], colour, yaw)
    for side in (-1, 1):
        t = side*half
        for i in range(12):
            start,end=i*length/12,(i+1)*length/12
            for y in (.16,.65,.98):
                model.beam(p(start,t,sag(start)+y),p(end,t,sag(end)+y),.055,"#995646",4)
            model.beam(p(start,t,cable(start)), p(end,t,cable(end)), .032, "#4d4a43")
            model.beam(p(start,t,sag(start)+.02),p(start,t,sag(start)+1.03),.058,"#944c42",4)
            model.beam(p(start,t,sag(start)+.96),p(start,t,cable(start)+.015),.018,"#514842")
        for s, outward in ((0,-1), (length,1)):
            model.beam(p(s,t*1.16,-.25),p(s,t*1.16,4.0),.085,"#303735",6)
            model.beam(p(s+outward*1.06,t*1.72,-.1),p(s,t*1.16,3.8),.065,"#323a39",6)
            model.beam(p(s,t,3.87),p(s+outward*3.1,t*1.42,.12),.04,"#4c4841")
    for s, outward in ((0, -1), (length, 1)):
        end = s + outward * 4
        lift = frame["deck_lift_m"]
        model.mesh([p(s, -half, .05), p(s, half, .05), p(end, half, -lift), p(end, -half, -lift),
                    p(s, -half, -lift), p(s, half, -lift)],
                   [[0, 1, 2], [0, 2, 3], [0, 3, 4], [1, 5, 2]], "#9a907f")
    for s in (0,length):
        model.beam(p(s,-half*1.16,3.85),p(s,half*1.16,3.85),.09,"#343b39",4)
