import math
import unittest

from harness.signal_supports import Frame
from harness.transit_sweep import BODIES, circle_radius, min_radius, min_turn_radius, swept_width, sweep

FRAME = Frame(25.28, 54.69)
BBOX = (*FRAME.back((-500, -500)), *FRAME.back((500, 500)))


def ll(points):
    return [FRAME.back(p) for p in points]


def arc(cx, cy, r, a0, a1, n=24):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)))
            for k in range(n + 1)]


def road(key, way, points, width, status="estimated", lanes=1, **props):
    return dict(type="Feature", id=key, geometry=dict(type="LineString", coordinates=ll(points)),
                properties=dict(kind="road", osmId=way, width=width, widthStatus=status, lanes=lanes,
                                **({"highway": "primary_link"} | props)))


def matched(ways, points):
    return dict(ways=ways, geometry=[[*FRAME.back(p), 0] for p in points])


class ModelTests(unittest.TestCase):
    def test_swept_width_narrows_with_radius_and_the_articulated_body_sweeps_wider(self):
        rigid = [swept_width(r, BODIES["rigid-12"]) for r in (10, 15, 25, 60, 500)]
        bendy = [swept_width(r, BODIES["articulated-18"]) for r in (10, 15, 25, 60, 500)]
        self.assertEqual(rigid, sorted(rigid, reverse=True))
        self.assertTrue(all(b >= a for a, b in zip(rigid, bendy)))
        self.assertAlmostEqual(rigid[-1], 2.55, delta=0.1)

    def test_bodies_turn_within_about_the_eu_annulus(self):
        # Outer front corner on 12.5 m: the inner wheel path should not fall far inside 5.3 m (EU turning annulus).
        for name, body in BODIES.items():
            half, wheelbase = body["width_m"] / 2, body["wheelbase_m"]
            rear = math.sqrt(12.5 ** 2 - (wheelbase + body["front_overhang_m"]) ** 2) - half
            inner = rear
            if body.get("trailer_m"):
                inner = math.sqrt(math.hypot(rear, body["hitch_m"]) ** 2 - body["trailer_m"] ** 2)
            self.assertGreater(inner - half, 5.3 - 1.0, name)

    def test_radius_of_a_circle_and_of_a_bend(self):
        self.assertAlmostEqual(circle_radius((0, 10), (10, 0), (0, -10)), 10.0)
        self.assertEqual(circle_radius((0, 0), (1, 0), (2, 0)), math.inf)
        self.assertAlmostEqual(min_radius(arc(0, 0, 20, 0, 90), probe=5), 20.0, delta=0.3)


class SweepTests(unittest.TestCase):
    def test_a_tight_link_with_an_estimated_width_is_widened_to_the_swept_path(self):
        link = arc(0, 0, 15, 180, 270)
        features = [road("link", 1, link, 4.0)]
        report = sweep(features, {"s": matched([1], link)}, BBOX)
        p = features[0]["properties"]
        expected = swept_width(15, BODIES["articulated-18"]) + 0.5
        self.assertAlmostEqual(p["width"], expected, delta=0.3)
        self.assertEqual((p["widthStatus"], p["widthBeforeSweep"]), ("swept", 4.0))
        self.assertIn("articulated-18", p["widthEvidence"])
        self.assertEqual((report["widened"], report["ways_used"]), (1, 1))

    def test_observed_widths_straight_ways_and_unused_ways_are_left_alone(self):
        link = arc(0, 0, 15, 180, 270)
        features = [road("observed", 1, link, 4.0, status="observed"),
                    road("straight", 2, [(-200, 50), (200, 50)], 4.0),
                    road("unused", 3, arc(0, 100, 15, 0, 90), 4.0)]
        report = sweep(features, {"s": matched([1, 2], link)}, BBOX)
        props = {f["id"]: f["properties"] for f in features}
        self.assertEqual(props["observed"]["width"], 4.0)
        self.assertGreater(props["observed"]["sweptWidthShort_m"], 2)
        self.assertEqual(props["straight"]["width"], 4.0)
        self.assertEqual(props["unused"]["width"], 4.0)
        self.assertEqual((report["widened"], report["observed_kept"]), (0, 1))

    def test_a_right_angle_turn_at_a_junction_is_recorded(self):
        # Three ways meet at the origin; the matched route turns from the westward arm into the northward one.
        features = [road("w", 1, [(-200, 0), (0, 0)], 7.0, highway="secondary"),
                    road("n", 2, [(0, 0), (0, 200)], 7.0, highway="secondary"),
                    road("e", 3, [(0, 0), (200, 0)], 7.0, highway="secondary")]
        path = [(-200, 0), (0, 0), (0, 200)]
        report = sweep(features, {"s": matched([1, 2], path)}, BBOX)
        (turn,) = [f for f in features if f["properties"]["kind"] == "transitTurn"]
        p = turn["properties"]
        self.assertEqual(report["turns"], 1)
        self.assertAlmostEqual(p["turnAngle_deg"], 90, delta=1)
        self.assertAlmostEqual(p["mappedRadius_m"], 7.1, delta=0.2)  # the mapped corner, probed 10 m either side
        # The body cannot steer tighter than its built-for circle: the turn uses that radius.
        self.assertAlmostEqual(p["turnRadius_m"], min_turn_radius(BODIES["articulated-18"]), delta=0.1)
        self.assertAlmostEqual(p["sweptWidth_m"], p["outerRadius_m"] - p["innerRadius_m"], delta=0.02)
        self.assertAlmostEqual(p["outerRadius_m"], 12.5, delta=0.05)
        x, y = FRAME.to(turn["geometry"]["coordinates"])
        self.assertLess(math.hypot(x, y), 0.5)
        # The circle is tangent to both arms: its centre is inside the turn (west and north arms: x < 0, y > 0),
        # at the radius from each arm.
        cx, cy = FRAME.to(p["turnCentre"])
        self.assertAlmostEqual(-cx, p["turnRadius_m"], delta=0.2)
        self.assertAlmostEqual(cy, p["turnRadius_m"], delta=0.2)

    def test_straight_through_a_junction_is_not_a_turn(self):
        features = [road("w", 1, [(-200, 0), (0, 0)], 7.0), road("n", 2, [(0, 0), (0, 200)], 7.0),
                    road("e", 3, [(0, 0), (200, 0)], 7.0)]
        report = sweep(features, {"s": matched([1, 3], [(-200, 0), (0, 0), (200, 0)])}, BBOX)
        self.assertEqual(report["turns"], 0)


if __name__ == "__main__":
    unittest.main()


def square(x0, y0, x1, y1):
    return dict(type="Feature", id=f"b{x0}{y0}", properties={},
                geometry=dict(type="Polygon", coordinates=[ll([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)])]))


class GroundTests(unittest.TestCase):
    def corner(self):
        return [road("w", 1, [(-200, 0), (0, 0)], 7.0, highway="secondary"),
                road("n", 2, [(0, 0), (0, 200)], 7.0, highway="secondary"),
                road("e", 3, [(0, 0), (200, 0)], 7.0, highway="secondary")]

    def test_a_turn_sector_that_would_cut_a_building_keeps_the_mapped_corner(self):
        features = self.corner()
        # A building on the inner corner of the left turn (north-west), half a metre behind both kerbs.
        report = sweep(features, {"s": matched([1, 2], [(-200, 0), (0, 0), (0, 200)])}, BBOX,
                       buildings=[square(-15, 4, -4, 15)])
        (turn,) = [f["properties"] for f in features if f["properties"]["kind"] == "transitTurn"]
        self.assertFalse(turn["resolved"])
        self.assertEqual(turn["unresolvedReason"], "building footprint")
        self.assertFalse([f for f in features if f["properties"]["kind"] == "transitSweep"])
        self.assertEqual((report["turns"], report["turns_resolved"]), (1, 0))
        self.assertEqual(report["unresolved"][0]["kind"], "turn")

    def test_a_clear_corner_gets_its_sector_and_reports_the_pavement_and_heads_it_takes(self):
        features = self.corner()
        features.append(dict(type="Feature", id="kerb-path", properties=dict(kind="path", highway="footway", width=2.0),
                             geometry=dict(type="LineString", coordinates=ll([(-60, 5), (-5, 5), (-5, 60)]))))
        features.append(dict(type="Feature", id="municipal-signal-x", properties=dict(kind="signal"),
                             geometry=dict(type="Point", coordinates=FRAME.back((-6, 6)))))
        report = sweep(features, {"s": matched([1, 2], [(-200, 0), (0, 0), (0, 200)])}, BBOX,
                       buildings=[square(100, 100, 130, 130)])
        (sector,) = [f for f in features if f["properties"]["kind"] == "transitSweep"]
        self.assertEqual(sector["properties"]["turn"], "transit-turn-0.0-0.0")
        # The ring keeps the arc's own samples: the outer ones lie on outerRadius_m from turnCentre.
        sp = sector["properties"]
        centre = FRAME.to(sp["turnCentre"])
        ring = [FRAME.to(c) for c in sector["geometry"]["coordinates"][0]][:-1]  # without the closing point
        on_outer = [xy for xy in ring if abs(math.dist(xy, centre) - sp["outerRadius_m"]) < 0.05]
        on_inner = [xy for xy in ring if abs(math.dist(xy, centre) - sp["innerRadius_m"]) < 0.05]
        self.assertEqual((len(on_outer), len(on_inner)), (17, 17))
        self.assertGreater(report["taken"]["turns"]["pavement"], 10)
        self.assertEqual(report["heads_inside"], ["municipal-signal-x"])
        self.assertEqual(report["unresolved"], [])

    def test_a_widening_that_would_cut_a_building_is_not_made(self):
        link = arc(0, 0, 15, 180, 270)
        features = [road("link", 1, link, 4.0)]
        # A building on the outside of the bend, its corner 0.3 m beyond the mapped edge (radius 17 m).
        report = sweep(features, {"s": matched([1], link)}, BBOX, buildings=[square(-16, -16, -12.2, -12.2)])
        p = features[0]["properties"]
        self.assertEqual(p["width"], 4.0)
        self.assertEqual(p["sweepUnresolved"], "building footprint")
        self.assertGreater(p["sweptWidthShort_m"], 1)
        self.assertEqual((report["widened"], report["unresolved"][0]["kind"]), (0, "way"))
