"""Reconstruct the phased Domus Pro retail and office complex in Pašilaičiai."""

from .landmark_next import _Side, _Surfaces, _glazing, _sides


def domus_retail(model, frame):
    surface = _Surfaces()
    points = frame["anchors"]
    roof = frame["height"]
    surface.prism(frame["ring"], -2, roof, "#46484a", "#79797a")
    road = _Side(points["road_north"], points["entry"])
    front = _Side(points["entry"], points["court"])
    wing = _Side(points["court"], points["office"])
    for wall in _sides(frame["ring"]):
        surface.wall(wall, 0, 1, roof - .28, roof + .12, "#a9aaab", .06)

    # The red screen wraps the road corner and repeats in bays around the car park.
    for side, bays in ((road, 6), (front, 6), (wing, 4)):
        _glazing(surface, side, .25, 3.0, 1, 2.4, .024, .09)
        for i in range(bays):
            centre = (i + .5) / bays
            width = .59 * side.length / bays
            for row, color in enumerate(("#922d34", "#a13539", "#982d32")):
                side.box(model, centre, .31, 3.30 + 1.65 * row, [width, 1.53, .52], color)
            for margin in (-1, 1):
                side.box(model, centre + margin * width / (2 * side.length), .41,
                         5.05, [.27, 5.7, .66], "#b5b4ac")
        side.box(model, .5, .76, 2.9, [side.length, .22, 1.8], "#696c6d")

    # The entrance occupies two perpendicular facades under an open sign crown.
    for side, at, width in ((front, .14, front.length * .28), (road, .91, road.length * .18)):
        for y, h, color in ((5.9, 6.05, "#a52f35"), (9.3, .46, "#d5d0c5"),
                            (12.45, .35, "#333a40")):
            side.box(model, at, .47, y, [width, h, .9], color)
        for i in range(9):
            pos = at + (i / 8 - .5) * width / side.length
            side.box(model, pos, .46, 10.9, [.22, 3.1, .6], "#62686b")
        side.box(model, at, .60, 11.0, [width * .80, 1.7, .35], "#d9d4c4")

    # Two steps along the fitness centre between the storefronts and the office.
    for start, end, depth, extra in ((.02, .55, 17.5, 1.1), (.56, .99, 18.5, 2.5)):
        ring = [wing.at(start), wing.at(end), wing.at(end, -depth), wing.at(start, -depth)]
        surface.prism(ring, roof-.1, roof+extra, "#575b5c", "#74777a")
    _glazing(surface, wing, 2.9, 8.6, 2, 2.3, .045, .18)
    # Rows of photovoltaic modules occupy the northeastern half of the main hall.
    for block, count in ((.09, 9), (.54, 8)):
        for row in range(5):
            for col in range(count):
                pos = block + col * .039
                road.box(model, pos, -6.8-row*3.1, roof+.20,
                         [road.length*.035, .24, 2.82], "#3f505b")
    for pos, inset in ((.20, 25), (.53, 26), (.80, 8), (.66, 43)):
        road.box(model, pos, -inset, roof+.65, [3.8, 1.3, 2.4], "#c1c1b9")
    surface.finish(model)


def domus_office(model, frame):
    height = frame["height"]
    surface = _Surfaces()
    surface.prism(frame["ring"], -1.6, height, "#41474b", "#737677")
    for side in _sides(frame["ring"]):
        if side.length > 7:
            _glazing(surface, side, .35, height-.6, 6, 1.65, .025, .09,
                     palette=("#3a4b56", "#435863", "#586973", "#6e8185"))
            count = round(side.length / 1.65)
            for col in range(count):
                side.box(model, (col+.5)/count, .16, height/2, [.12, height+.3, .32], "#abb0ab")
        side.box(model, .5, .13, height-.12, [side.length, .37, .33], "#bac1bd")
    long = max(_sides(frame["ring"]), key=lambda wall: wall.length)
    long.box(model, .52, -7, height+1.15, [long.length*.59, 2.3, 7], "#4d5355")
    for pos in (.27,.44,.60):
        long.box(model, pos, -13.1, height+.66, [2.4, 1.32, 2.2], "#bebeb4")
    surface.finish(model)
