"""Road bridge exteriors fitted to mapped deck outlines and roadway axes."""

from math import atan2, hypot

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import split

from .landmark_bridge import _deck_skin, _pavilion_top, _pavilion_wall


class RoadDeck:
    def __init__(self, model, frame):
        self.model = model
        (x0, z0), (x1, z1) = frame["line"][0], frame["line"][-1]
        self.origin = (x0, z0)
        self.length = hypot(x1 - x0, z1 - z0)
        self.ux, self.uz = (x1 - x0) / self.length, (z1 - z0) / self.length
        self.yaw = -atan2(self.uz, self.ux)
        self.half_road = frame["carriageway_width_m"] / 2
        self.outline = Polygon([
            ((x - x0) * self.ux + (z - z0) * self.uz, -(x - x0) * self.uz + (z - z0) * self.ux)
            for x, z in frame["ring"]
        ])

        # The surveyed traffic way is off-centre, especially on Green Bridge.
        self.center = (self.edge(self.length / 2, -1) + self.edge(self.length / 2, 1)) / 2
        self.openings = frame.get("stair_openings", [])
        self.split_paths = frame.get("split_paths", {})

    def station(self, point):
        dx, dz = point[0] - self.origin[0], point[1] - self.origin[1]
        return dx * self.ux + dz * self.uz, dz * self.ux - dx * self.uz

    def local(self, run, lateral):
        return (self.origin[0] + run * self.ux - lateral * self.uz,
                self.origin[1] + run * self.uz + lateral * self.ux)

    def point(self, run, lateral, height):
        x, z = self.local(run, lateral)
        return [x, height, z]

    def edge(self, run, side):
        low, high = self.outline.bounds[1], self.outline.bounds[3]
        cut = self.outline.intersection(LineString([(run, low - 1), (run, high + 1)]))
        return cut.bounds[1 if side < 0 else 3] - side * 0.26

    def surface(self, lanes, fascia, rail):
        skin = len(self.model.parts)
        _deck_skin(self.model, self.outline, self.local, surface="#505459", fascia=fascia)
        self.model.parts[skin]["street_finish"] = "asphalt"
        for side in (-1, 1):
            # Clip both pavements to the complete mapped outline, including the plazas at the ends.
            lo, hi = sorted((self.center + side * self.half_road, side * 60))
            walkway = self.outline.intersection(box(-10, lo, self.length + 10, hi))
            polygon = Polygon([self.local(s, t) for s, t in walkway.exterior.coords])
            _pavilion_wall(self.model, polygon, 0, 0.16, "#9d9993")
            if side in self.split_paths:
                start, end, cycle_side = self.split_paths[side]
                points = [(start[0] - 3, start[1]), start]
                curb = self.center + side * self.half_road
                # Flare the side path around the kerbside poles and arch hangers.
                # At the two bank seams the full width still matches the approach.
                sockets = [(start[0] + 1, curb)]
                for i in range(1, 21):
                    s = self.length * i / 21
                    outer = self.edge(s, side) + side * 0.26
                    reserve = 1.55 * min(1, s / 7, (self.length - s) / 7)
                    sockets.append((s, curb + side * reserve))
                    points.append((s, (outer + curb + side * reserve) / 2))
                sockets.append((end[0] - 1, curb))
                verge = walkway.intersection(Polygon(sockets))
                self.pave(verge, "concrete")
                walkway = walkway.difference(verge)
                points.extend([end, (end[0] + 3, end[1])])
                divider = LineString(points)
                for region in split(walkway, divider).geoms:
                    point = region.representative_point()
                    axis = divider.interpolate(divider.project(point))
                    cycling = (point.y - axis.y) * cycle_side > 0
                    self.pave(region, "cyclePavers" if cycling else "pavement")
                stripe = walkway.intersection(divider.buffer(0.045, cap_style="flat"))
                polygon = Polygon([self.local(s, t) for s, t in stripe.exterior.coords])
                _pavilion_top(self.model, polygon, 0.175, "#dfdfd8")
            else:
                self.pave(walkway, "pavement")
            count = round(self.length / 2.4)
            last = None
            openings = [(s - radius, s + radius) for s, t, radius in self.openings if t * side > 0]
            stations = {1 + (self.length - 2) * i / count for i in range(count + 1)}
            stations.update(s for interval in openings for s in interval)
            for run in sorted(stations):
                if any(a < run < b for a, b in openings):
                    continue
                lateral = self.edge(run, side)
                self.model.box(self.point(run, lateral, 0.67), [0.12, 1.04, 0.12], rail, self.yaw)
                if last and not any(last[0] <= a and run >= b for a, b in openings):
                    for height in (0.50, 0.83, 1.17):
                        self.model.beam(self.point(*last, height), self.point(run, lateral, height),
                                        0.065, rail, sides=6)
                last = (run, lateral)
        # Paint lies on the asphalt. Raised box markings cast long false bands in low sun.
        vertices, faces = [], []
        for lane in range(1, lanes):
            lateral = self.center + self.half_road * (2 * lane / lanes - 1)
            for run in range(2, int(self.length) - 3, 9):
                first = len(vertices)
                vertices.extend(self.point(run + ds, lateral + dt, 0.023)
                                for ds, dt in ((0, -0.065), (0, 0.065), (3, 0.065), (3, -0.065)))
                faces.extend([[first, first + 1, first + 2], [first, first + 2, first + 3]])
        self.model.mesh(vertices, faces, "#e5e5dd")
        self.model.parts[-1]["street_finish"] = "marking"
        for run in (1.7, self.length - 1.7):
            low, high = self.edge(run, -1), self.edge(run, 1)
            self.model.box(self.point(run, (low + high) / 2, -4.25), [2.4, 6.3, high - low],
                           "#aaa595", self.yaw)

    def pave(self, region, finish):
        polygon = Polygon([self.local(s, t) for s, t in region.exterior.coords])
        swatch = {"pavement": "#abb0af", "cyclePavers": "#a57166", "concrete": "#a4a6a4"}[finish]
        _pavilion_top(self.model, polygon, 0.16, swatch)
        self.model.parts[-1]["street_finish"] = finish

    def rib(self, side, lateral, height, thickness, width, color, inset=0):
        """A continuous steel web with a rectangular section along a curved longitudinal profile."""
        vertices, faces = [], []
        for i in range(33):
            t = i / 32
            s, top = inset + (self.length - 2 * inset) * t, height(t)
            cross = self.center + side * lateral(t)
            corners = [self.point(s, cross + dz, top + dy) for dz, dy in
                       [(-width/2, 0), (width/2, 0), (width/2, -thickness), (-width/2, -thickness)]]
            for k in range(4):
                vertices.extend([corners[k], corners[(k + 1) % 4]])
            if i:
                for k in range(4):
                    a = 8 * (i - 1) + 2 * k
                    faces.extend([[a, a + 1, a + 9], [a, a + 9, a + 8]])
        last = len(vertices) - 8
        faces.extend([[0, 4, 2], [0, 6, 4], [last, last + 2, last + 4], [last, last + 4, last + 6]])
        self.model.mesh(vertices, faces, color)


def lazdynai_bridge(model, frame):
    """Four-span motorway crossing, widened beside the original concrete bridge."""
    deck = RoadDeck(model, frame)
    deck.surface(8, "#8c9191", "#777d7c")
    for side in (-1, 1):
        for fraction in (.32, .91):
            deck.rib(side, lambda _: deck.half_road * fraction, lambda _: -.15,
                     1.65, .48, "#777e7a")
    # Two short end spans and a long clear opening across the channel.
    for fraction in (.16, .33, .85):
        run = deck.length * fraction
        model.box(deck.point(run, deck.center, -2.35),
                  [2.4, 1.65, 2 * deck.half_road + 1.8], "#aaa99c", deck.yaw)
        for side in (-1, 1):
            model.box(deck.point(run, deck.center + side * deck.half_road * .65, -10),
                      [2.5, 15, 4], "#aca99d", deck.yaw)
    for i in range(1, 24):
        run = (i - .5) * deck.length / 23
        model.box(deck.point(run, deck.center, .52), [deck.length / 23 - .12, .98, .5],
                  "#aaa99f", deck.yaw)


def green_bridge(model, frame):
    deck = RoadDeck(model, frame)
    green, metal, stone = "#375b50", "#343e40", "#aa9081"
    deck.surface(5, green, green)
    for side in (-1, 1):
        deck.rib(side, lambda t: deck.half_road + 2.45, lambda t: -1.05 - 4.7 * (2 * t - 1)**2,
                 1.00, 0.65, green)
        for fraction in (0.045, 0.955):
            s = deck.length * fraction
            lateral = deck.edge(s, side) - side * 1.4
            model.box(deck.point(s, lateral, 0.35), [3.6, 0.44, 2.8], stone, deck.yaw)
            # Three courses of dressed granite below the projecting cap.
            for course, tint in enumerate(("#a58e82", "#ab9489", "#a89387")):
                model.box(deck.point(s, lateral, 0.715 + course * 0.40),
                          [3.22, 0.394, 2.45], tint, deck.yaw)
            model.box(deck.point(s, lateral, 1.79), [3.38, 0.17, 2.58], "#967c70", deck.yaw)
        # Steel spandrels transfer the deck load to the shallow rib below it.
        for i in range(1, 16):
            t = i / 16
            arch = -1.05 - 4.7 * (2 * t - 1)**2
            if arch < -1.36:
                lateral = deck.center + side * (deck.half_road + 2.45)
                model.box(deck.point(deck.length * t, lateral, (arch - 1.32) / 2),
                          [0.27, -1.32 - arch, 0.41], green, deck.yaw)
        # Paired contact wires above the two travel directions.
        for spacing in (-0.28, 0.28):
            lateral = deck.center + side * deck.half_road * 0.52 + spacing
            model.beam(deck.point(0, lateral, 5.9), deck.point(deck.length, lateral, 5.9),
                       0.027, metal, sides=4)


def mindaugas_bridge(model, frame):
    deck = RoadDeck(model, frame)
    deck.surface(3, "#e1e2d7", "#77888c")
    # The steel arches rise from the embankments below the roadway. Slender rods carry the deck.
    def arch_height(t):
        return 9.0 - 15.8 * (2 * t - 1)**2

    for side in (-1, 1):
        # The arch feet spread outward toward the embankments.
        def lateral(t):
            return deck.half_road + 0.72 + 6.3 * (2 * t - 1)**10
        deck.rib(side, lateral, arch_height, 1.65, 0.86, "#b2bebf", inset=8)
        for s in (8, deck.length - 8):
            cross = deck.center + side * lateral(0)
            model.box(deck.point(s, cross, -8.45), [3.4, 1.8, 2.4], "#aaa89e", deck.yaw)
        # Narrow joint covers articulate the steel box rib in the contractor's side view.
        for i in range(2, 32, 3):
            t = i / 32
            s = 8 + (deck.length - 16) * t
            cross = deck.center + side * lateral(t)
            model.box(deck.point(s, cross, arch_height(t) - 0.82), [0.105, 1.67, 0.88],
                      "#89989b", deck.yaw)
        for i in range(5, 28, 2):
            t = i / 32
            top = arch_height(t) - 1.55
            if top > 0.3:
                model.beam(deck.point(8 + (deck.length - 16) * t, deck.center + side * lateral(t), 0.18),
                           deck.point(8 + (deck.length - 16) * t, deck.center + side * lateral(t), top), 0.07, "#69797d")


def fit_road_deck(frame, deck_feature, features, local, geographic):
    """Fit the bank strips and stair openings to this deck in its own metre frame."""
    deck = RoadDeck(None, frame)
    target = deck_feature["id"]
    ring = deck_feature["geometry"]["coordinates"][0]
    axis = deck_feature["properties"]["deck_axis"]
    ends = [axis[0], axis[-1]]
    anchors = list(ends)
    mouths = []
    stations = [(deck.station(point), tuple(coord)) for point, coord in zip(frame["ring"], ring)]
    for run in (0, deck.length):
        mouth = sorted((t, coord) for (s, t), coord in stations if abs(s - run) < 1.5)
        mouths.append(mouth)

    def edge_at(t, bank):
        cross = LineString([(s, t) for s in (-5, deck.length + 5)])
        section = deck.outline.intersection(cross)
        run = section.bounds[0 if bank == 0 else 2]
        return geographic(deck.local(run, t))

    walk_nodes = set()
    for f in features:
        p = f["properties"]
        if p.get("deck_outline_id") == target and p.get("highway") in {"path", "footway", "cycleway"}:
            coords = f["geometry"]["coordinates"]
            walk_nodes.update([tuple(coords[0]), tuple(coords[-1])])
            if p.get("segregated") == "yes" and p.get("foot") == p.get("bicycle") == "designated":
                first, last = map(deck.station, local([coords[0], coords[-1]]))
                side = 1 if first[1] > deck.center else -1
                cycle_side = 1 if first[0] > last[0] else -1
                ends_at = []
                for bank, mouth in enumerate(mouths):
                    rim = mouth[-1 if side > 0 else 0][1]
                    curb = edge_at(deck.center + deck.half_road * side, bank)
                    a, b = map(deck.station, local([rim, curb]))
                    ends_at.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
                frame.setdefault("split_paths", {})[side] = (*ends_at, cycle_side)
        stair = p.get("deck_stair", {})
        if stair.get("target") == target:
            coords = f["geometry"]["coordinates"]
            route = local(coords if stair["top_at_start"] else coords[::-1])
            # Both mapped flights have a node on the outer edge between the flat landing and steps.
            rim = next(i for i, pt in enumerate(route) if i and deck.outline.boundary.distance(Point(deck.station(pt))) < 0.02)
            s, t = deck.station(route[rim])
            frame.setdefault("stair_openings", []).append((s, t, p.get("width", 2) / 2 + 0.12))
            stair["landing_end"] = rim

    # At a transverse crossing the bridge footway may end at an interior node
    # of the crossing. Fit the outward branch at the same end of the paved bay.
    walk_branches = {}
    left, right = deck.center - deck.half_road, deck.center + deck.half_road
    for bank, mouth in enumerate(mouths):
        nodes = {coord for _, coord in mouth} | {tuple(ends[bank])}
        for f in features:
            p = f["properties"]
            if (f["geometry"]["type"] != "LineString" or p["kind"] not in {"road", "path"}
                    or p.get("tunnel") or p.get("indoor")):
                continue
            coords = f["geometry"]["coordinates"]
            for pos, index, neighbor in (("start", 0, 1), ("end", -1, -2)):
                endpoint = tuple(coords[index])
                if endpoint not in nodes:
                    continue
                key = pos + "_deck_join"
                if p.get(key, {}).get("target") == target:
                    # Sample inland of the coarse terrain cell on the river edge.
                    route = LineString(local(coords if index == 0 else coords[::-1]))
                    anchors[bank] = geographic(route.interpolate(min(8, route.length)).coords[0])
                    p[key]["edge"] = [edge_at(left, bank), edge_at(right, bank)]
                elif p["kind"] == "path":
                    (s, t), (sn, tn) = map(deck.station, local([endpoint, coords[neighbor]]))
                    alignment = (sn - s) * (1 if bank else -1) / (hypot(sn - s, tn - t) or 1)
                    if p.get("footway") == "crossing" and alignment < 0.4:
                        continue
                    p[key] = {"target": target, "rise_m": 0.16}
                    if alignment > 0.4:
                        side = -1 if t < deck.center else 1
                        score = (endpoint in walk_nodes, alignment)
                        if (bank, side) not in walk_branches or score > walk_branches[bank, side][0]:
                            walk_branches[bank, side] = (score, p[key])

    for (bank, side), (_, join) in walk_branches.items():
        mouth = mouths[bank]
        join["edge"] = ([mouth[0][1], edge_at(left, bank)] if side < 0 else
                        [edge_at(right, bank), mouth[-1][1]])
    for bank, endpoint in enumerate(frame["line"][::len(frame["line"]) - 1]):
        if anchor := frame["anchors"].get(f"bank_sample_{bank}"):
            if hypot(anchor[0] - endpoint[0], anchor[1] - endpoint[1]) > 40:
                raise ValueError(f"Bank elevation sample for {target} is more than 40 m from its deck end.")
            anchors[bank] = geographic(anchor)
    deck_feature["properties"]["bank_samples"] = anchors


def zverynas_bridge(model, frame):
    """Historic steel arches on granite river piers."""
    deck = RoadDeck(model, frame)
    steel, granite = "#515955", "#8c8376"
    deck.surface(2, steel, "#373d38")
    spans = (0, .22, .50, .78, 1)
    for fraction in spans[1:-1]:
        run = deck.length * fraction
        model.box(deck.point(run, deck.center, -3.50), [2.4, 6.7, 9.5], granite, deck.yaw)
        model.box(deck.point(run, deck.center, -1.65), [2.7, .45, 9.8], "#71685d", deck.yaw)
    for begin, end in zip(spans, spans[1:]):
        for side in (-1, 1):
            lateral = deck.center + side * 4.1
            previous = None
            for index in range(13):
                t = index / 12
                run = deck.length * (begin + (end - begin) * t)
                lower = deck.point(run, lateral, -1.6 + 1.15 * 4 * t * (1 - t))
                if previous is not None:
                    model.beam(previous, lower, .13, steel, sides=6)
                if index % 2 == 0:
                    model.beam(deck.point(run, lateral, -.15), lower, .058, steel, sides=6)
                previous = lower


def liubarto_bridge(model, frame):
    """Continuous steel-girder deck with broad concrete pier caps."""
    deck = RoadDeck(model, frame)
    steel = "#767975"
    deck.surface(4, steel, "#656762")
    for side in (-1, 1):
        for fraction in (.43, .90):
            deck.rib(side, lambda _: deck.half_road * fraction, lambda _: -.20, 1.42, .42, steel)
    for fraction in (.15, .41, .67, .87):
        run = deck.length * fraction
        model.box(deck.point(run, deck.center, -2.05), [2.1, 1.35, 14.0], "#9c968a", deck.yaw)
        for side in (-1, 1):
            model.box(deck.point(run, deck.center + side * 3.8, -5.35), [2.1, 5.8, 2.85],
                      "#a6a092", deck.yaw)
