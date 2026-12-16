"""Recognisable exterior details for the hospital chapel, manors and sports ground."""

from itertools import pairwise
from math import sin, pi

from shapely.geometry import Polygon

from .landmark_museums import _arch, _pediment, _window
from .landmark_next import _Side, _Surfaces, _sides
from .landmark_palaces import _pitched
from .landmark_vilnius_batch26 import _gable, _rectangle
from .landmark_vilnius_teresa import _footbridge_rails


def santaros_chapel(model, frame):
    surface = _Surfaces()
    ring = frame["ring"][:-1]
    wall, metal, trim = "#586365", "#a4afb1", "#3e4547"
    heights = (5.85, 2.65, 5.85, 2.65)
    top = [(x, y, z) for (x, z), y in zip(ring, heights)]
    for index, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
        next_index = (index + 1) % len(ring)
        surface.face(wall, [(a[0], -.6, a[1]), (b[0], -.6, b[1]), top[next_index], top[index]])
        for level in (.55, 1.05, 1.55, 2.05, 2.55):
            model.beam([a[0], level, a[1]], [b[0], level, b[1]], .027, trim, 4)
    for indices in ((1, 2, 0), (3, 0, 2)):
        surface.face(metal, [top[index] for index in indices])
        low, edge_a, edge_b = indices
        ridge = _Side(ring[edge_a], ring[edge_b])
        x, y, z = top[low]
        for seam in range(1, 12):
            xx, zz = ridge.at(seam / 12)
            model.beam([x, y + .02, z], [xx, 5.87, zz], .018, "#7b898c", 4)
    axis = _Side(ring[0], ring[2])
    arch = []
    for i in range(17):
        fraction = i / 16
        x, z = axis.at(.25 + .5 * fraction)
        arch.append([x, 5.86 + .94 * sin(pi * fraction), z])
    for a, b in pairwise(arch):
        model.beam(a, b, .067, trim)
    x, z = axis.at(.5)
    model.beam([x, 6.78, z], [x, 8.44, z], .027, trim)
    a, b = axis.at(.463), axis.at(.537)
    model.beam([a[0], 7.98, a[1]], [b[0], 7.98, b[1]], .025, trim)
    model.cylinder([x, 6.42, z], .11, .19, .23, "#796c56", 12)
    door = _Side(*[frame["anchors"][key] for key in ("door_left", "door_right")])
    surface.wall(door, .68, .93, .12, 2.24, "#2c3539", .035)
    surface.wall(door, .24, .38, 1.52, 1.92, "#c8d4d1", .035)
    surface.finish(model)


def puckoriai_manor(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    frontage = _Side(a["front_w"], a["front_e"])
    core = [a[key] for key in ("front_w", "front_e", "back_e", "back_w")]
    wall, trim, roof = "#5b4135", "#e7deca", "#705048"
    surface.prism(core, -.8, 3.85, wall, roof)
    _gable(surface, [core[1], core[2], core[3], core[0]], 3.85, 2.55, roof, wall)
    for side in _sides(core):
        for level in range(1, 16):
            surface.wall(side, .005, .995, level * .24, level * .24 + .018, "#745546", .025)
        count = round(side.length / 4.1)
        for i in range(count):
            u = (i + .5) / count
            if count > 4 and .35 < u < .65:
                continue
            _window(surface, side, u, 1.08, .95, 1.44)
    porch = _rectangle(frontage, .36, .64, 2.6, -.55)
    _gable(surface, porch, 3.72, 1.43, roof, wall)
    surface.roof(porch, 3.72, wall)
    porch_face = _Side(porch[0], porch[1])
    _arch(surface, porch_face, .5, .61, 3.95, 4.73, "#4f6e79", .035)
    for u in (.10, .33, .67, .90):
        x, z = porch_face.at(u)
        model.cylinder([x, 2.12, z], .15, .20, 3.12, trim, 16)
        model.box([x, .55, z], [.44, .18, .44], "#a49b88")
    for step in range(4):
        porch_face.box(model, .5, .52 - step * .15, .085 * step, [2.41, .18, .38], "#999483")
    surface.wall(frontage, .46, .54, .45, 2.65, "#392c25", .04)
    for u in (.22, .76):
        frontage.box(model, u, -3.2, 5.8, [.57, 2.2, .53], "#76665d")
        dormer = _rectangle(frontage, u - .034, u + .034, -.9, -3.35)
        surface.prism(dormer, 3.92, 4.93, wall, roof)
        _gable(surface, dormer, 4.93, .53, roof, wall)
        _window(surface, _Side(dormer[0], dormer[1]), .5, .82, 4.09, .66)
    surface.finish(model)


def pilaite_manor(model, frame):
    surface = _Surfaces()
    a = frame["anchors"]
    wall, trim, roof = "#c8bb91", "#d0c29c", "#65696b"
    north = _Side(a["northwest"], a["northeast"])
    outline = Polygon(frame["ring"]).simplify(.11, preserve_topology=True)
    surface.prism(outline.exterior.coords, -.95, 4.55, wall, roof)
    _pitched(surface, outline, 4.55, 1.65, roof)
    end = _rectangle(north, .74, 1, .02, -10.0)
    surface.prism(end, 3.7, 7.5, wall, roof)
    _gable(surface, end, 7.5, 1.65, roof, wall)
    end_front = _Side(end[0], end[1])
    end_front.box(model, .5, .045, 7.5, [end_front.length, .22, .31], trim)
    _arch(surface, end_front, .5, .24, 7.94, 8.51, "#594e43", .04)
    for u in (.20, .50, .80):
        _window(surface, end_front, u, .93, 5.48, 1.45)
    for side in _sides(outline.exterior.coords):
        side.box(model, .5, .06, 4.49, [side.length, .26, .24], trim)
        side.box(model, .5, .08, .55, [side.length, .21, .22], "#a89a7b")
        count = int(side.length / .44)
        for i in range(count):
            side.box(model, (i + .5) / count, .10, 4.22, [.17, .15, .22], trim)
        count = int(side.length / 2.65)
        for i in range(count):
            _window(surface, side, (i + .5) / count, .91, 1.02, 2.02)
    veranda = [a[key] for key in ("veranda_sw", "veranda_se", "veranda_ne", "veranda_nw")]
    surface.prism(veranda, -.3, 1.02, wall, trim)
    surface.prism(veranda, 1.02, 3.95, "#657064", "#755146")
    _pitched(surface, Polygon(veranda), 3.95, .76, "#755146")
    for side in _sides(veranda):
        for u in (.16, .39, .62, .85):
            _arch(surface, side, u, side.length * .094, 1.27, 3.66, "#52625e", .044)
    for u in (.16, .37, .56, .71, .91):
        level = 6.25 if u < .74 else 8.7
        north.box(model, u, -4.1, level, [.73, 1.22, .65], "#ac9d80")
        north.box(model, u, -4.1, level + .65, [.85, .12, .75], "#8d7e63")
    surface.finish(model)


def zalgiris_training_ground(model, frame):
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.0, .04, "#607052", "#6a8158")
    a = frame["anchors"]
    centreline = _Side(a["west_goal"], a["east_goal"])
    for u, direction in ((0, -1), (1, 1)):
        goal_top = []
        for offset in (-3.66, 3.66):
            x, z = centreline.at(u, offset)
            model.beam([x, .07, z], [x, 2.44, z], .058, "#c7c9bd")
            xx, zz = centreline.at(u + direction * .018, offset)
            model.beam([x, 2.44, z], [xx, .07, zz], .035, "#acb39f")
            goal_top.append([x, 2.44, z])
        model.beam(*goal_top, .058, "#c7c9bd")
    surface.finish(model)


def raiteliu_footbridge(model, frame):
    surface = _Surfaces()
    axis = _Side(*frame["line"])
    width = frame["carriageway_width_m"]
    deck = _rectangle(axis, 0, 1, -width / 2, width / 2)
    surface.prism(deck, -.31, .035, "#43484a", "#777d7c")
    _footbridge_rails(model, axis, width, "#45494b")
    for offset in (-width * .36, width * .36):
        axis.box(model, .5, offset, -.37, [axis.length, .20, .16], "#3f4345")
    surface.finish(model)


RECIPES = dict(santaros_chapel=santaros_chapel, puckoriai_manor=puckoriai_manor,
               pilaite_manor=pilaite_manor, zalgiris_training_ground=zalgiris_training_ground,
               raiteliu_footbridge=raiteliu_footbridge)
