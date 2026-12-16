"""Shared low-poly hound form. Place and scale each member in local metres."""

from math import cos, pi, radians, sin


def hound_group(model, spec):
    width, height, depth = spec["plinth_m"]
    if min(width, height, depth) <= 0 or not spec["members"]:
        raise ValueError("A hound ensemble needs a positive plinth and at least one member")
    model.box([0, height / 2, 0], [width, height, depth], "#a3a29b")
    for member in spec["members"]:
        x, z = member["offset_m"]
        scale = member["scale"]
        if scale <= 0 or abs(x) > width / 2 or abs(z) > depth / 2:
            raise ValueError("Hound size or placement outside plinth")
        angle = radians(member["yaw_deg"])
        def point(u, y, v):
            return [x + scale * (u * cos(angle) - v * sin(angle)), height + y * scale,
                    z + scale * (u * sin(angle) + v * cos(angle))]

        def profile(stations, color):
            vertices, faces = [], []
            sides = 10
            for u, y, ry, rz in stations:
                for i in range(sides):
                    t = 2*pi*i/sides
                    vertices.append(point(u, y + ry*cos(t), rz*sin(t)))
            for ring in range(len(stations) - 1):
                for i in range(sides):
                    a, b = sides*ring + i, sides*ring + (i+1) % sides
                    faces.extend([[a, b, a+sides], [b, b+sides, a+sides]])
            end = len(vertices) - sides
            for i in range(1, sides-1):
                faces.extend([[0, i+1, i], [end, end+i, end+i+1]])
            model.mesh(vertices, faces, color)

        bronze = "#4b514c"
        profile([(-.52,.53,.08,.08), (-.43,.53,.17,.13), (-.25,.55,.16,.13),
                 (-.05,.53,.15,.13), (.17,.53,.21,.15), (.28,.57,.17,.13),
                 (.33,.69,.14,.12), (.39,.77,.13,.105)], bronze)
        profile([(.29,.80,.08,.08), (.36,.83,.14,.13), (.48,.83,.13,.125),
                 (.54,.79,.09,.10), (.70,.80,.066,.081), (.73,.805,.045,.065)], bronze)
        for side in (-1, 1):
            shift = .045 * side
            for hip, knee, heel, paw in [
                ((.21,.48), (.19,.28), (.21+shift,.065), (.25+shift,.025)),
                ((-.38,.48), (-.32,.30), (-.46+shift,.14), (-.44+shift,.026)),
            ]:
                leg = [point(u,y,.095*side) for u,y in (hip,knee,heel,paw)]
                for a,b,r in zip(leg,leg[1:],(.061,.039,.028)):
                    model.beam(a,b,r*scale,bronze)
                model.sphere(leg[-1], [.11*scale,.052*scale,.075*scale], bronze)
            model.sphere(point(.38,.754,.115*side), [.133*scale,.222*scale,.061*scale], "#404641")
        tail = [point(-.44,.59,0),point(-.62,.57,.03),point(-.81,.61,.09),point(-.91,.65,.14)]
        for a,b,r in zip(tail,tail[1:],(.036,.024,.014)):
            model.beam(a,b,r*scale,bronze)
