"""Repeated room bays and diagonal punched windows on mapped building outlines."""
from math import cos, radians, sin
from shapely.geometry import Polygon

from .landmark_next import _Surfaces, _sides


def diagonal_office(model, frame):
    """Dark stone cube with individually tilted window frames, not a tilted storey."""
    params = frame["params"]
    top, base = frame["height"], params["lobby_m"]
    rows, columns = frame["floors"] - 1, params["bays"]
    angle = radians(params["angle_deg"])
    surf = _Surfaces()
    ring = frame["ring"]
    surf.prism(ring, -.8, base, "#475860", "#3b4146")
    surf.prism(ring, base, top, params["stone"], "#555960")
    pitch = (top - base) / rows
    for side in _sides(ring):
        bay = side.length / columns
        surf.wall(side, 0, 1, top-.22, top+.04, "#292930", .025)
        for i in range(columns):
            surf.wall(side, i/columns, (i+.06)/columns, 0, base, "#24272b", .035)
        # A local 2-D rotation keeps all four sides of each pane orthogonal.
        # Increasing distance along the outward-facing wall reads right to left.
        def pane(x, y, width, bottom, upper, depth, colour):
            corners = []
            for u, v in ((-width,bottom),(width,bottom),(width,upper),(-width,upper)):
                a, b = side.at((x + u*cos(angle) - v*sin(angle))/side.length, depth)
                corners.append((a, y + u*sin(angle) + v*cos(angle), b))
            surf.face(colour, corners)

        scale = min(bay/3.08, pitch/3.25)
        for row in range(rows):
            y = base + (row+.5)*pitch
            for i in range(columns):
                x = (i+.5)*bay
                pane(x, y, .49*scale, -1.51*scale, 1.51*scale, .04, "#191e25")
                glass = params["glass"][(i+2*row) % len(params["glass"])]
                for lo, hi in ((-1.42,-.45),(-.36,.18),(.27,1.42)):
                    pane(x, y, .416*scale, lo*scale, hi*scale, .085, glass)
    surf.finish(model)


def panel_hotel(model, frame):
    """Light L-shaped hotel, recessed lobby, red vertical reveals and screened plant."""
    params = frame["params"]
    ring = frame["ring"]
    surface = _Surfaces()
    top, lobby = frame["height"], params["lobby_m"]
    levels = frame["floors"] - 1
    step = (top-lobby-1.1)/levels
    side_list = _sides(ring)
    street = max(side_list, key=lambda s: s.length)
    surface.prism(ring, -.9, lobby, "#364650", "#505356")
    surface.prism(ring, lobby, top, params["cladding"], "#6c7174")
    for side in side_list:
        n = max(2, round(side.length / params["bay_m"]))
        surface.wall(side, 0, 1, top-.16, top+.04, "#45494e", .03)
        surface.wall(side, 0, 1, lobby-.43, lobby, "#292f38", .09)
        for col in range(n):
            start = col/n
            surface.wall(side, start, (col+.09)/n, -.1, lobby-.4, "#242833", .13)
            surface.wall(side, (col+.12)/n, (col+.96)/n, .32, lobby-.64, "#57727c", .025)
            for floor in range(levels):
                bottom = lobby + floor*step + .31
                upper = lobby + (floor+1)*step - .28
                surface.wall(side, (col+.06)/n, (col+.96)/n, bottom, upper, "#969ea0", .04)
                surface.wall(side, (col+.1)/n, (col+.49)/n, bottom, upper, "#283541", .075)
                surface.wall(side, (col+.14)/n, (col+.45)/n, bottom+.1, upper-.08, "#445964", .105)
                if (col+floor*3) % 7 in (0, 4) and side.length>18:
                    surface.wall(side, (col+.78)/n, (col+.94)/n, bottom, upper, params["accent"], .12)
    street.box(model, .33, .85, lobby-.61, [6.8,.26,2.1], "#272f38")
    # Keep equipment inside the street wing, clear of the inner elbow.
    for fraction, length, depth, height in ((.33,10.5,5.1,1.55),(.65,5,3.8,1.05)):
        screen = [(street.at(fraction+u*length/street.length, -6.5+v*depth))
                  for u,v in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))]
        if not Polygon(ring).contains(Polygon(screen)):
            raise ValueError("Roof equipment lies outside the mapped wing")
        surface.prism(screen,top,top+height,"#555e61","#a1aaac")
        for side in _sides(screen):
            for i in range(1,4):
                base = top + height*i/4
                surface.wall(side,0,1,base,base+.075,"#333d43",.025)
    surface.finish(model)
