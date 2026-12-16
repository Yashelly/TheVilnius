import math
import unittest

from shapely.geometry import Point

from harness.transit_junctions import (BODIES, DEFAULTS, envelope_ring, hermite, joins_directly, radius_profile,
                                       segment_runs, shape_hash, sweep_body)


class ShapeHashTests(unittest.TestCase):
    def test_the_hash_matches_the_games(self):
        # The same three points through the game's FNV-1a over little-endian int32 (Math.round): bfebf092.
        points = [[25.2798834, 54.690826, 0], [25.27990005, 54.69090015, 12.35], [-25.123456789, 54.5, 1234.55]]
        self.assertEqual(shape_hash(points), "bfebf092")


class ConnectorTests(unittest.TestCase):
    def test_a_right_angle_curve_of_twelve_metre_legs_reaches_ten_metres(self):
        pts = hermite((0, 0), (1, 0), (12, -12), (0, -1), 16.0, 16.0)
        self.assertLess(max(math.dist(a, b) for a, b in zip(pts, pts[1:])), 1.2)  # a 1 m polyline
        self.assertGreater(radius_profile(pts), 7.0)

    def test_the_game_joins_lanes_that_meet_straight(self):
        self.assertTrue(joins_directly([(0, 0), (10, 0)], [(10.1, 0), (20, 0.5)], DEFAULTS))
        self.assertFalse(joins_directly([(0, 0), (10, 0)], [(10, 1.6), (20, 1.6)], DEFAULTS))  # the deck's 1.6 m step
        self.assertFalse(joins_directly([(0, 0), (10, 0)], [(10, 0), (15, 5)], DEFAULTS))  # a 45 degree bend


class EnvelopeTests(unittest.TestCase):
    def test_the_ring_holds_every_corner_of_both_bodies(self):
        path = [(-30 + k, 0) for k in range(30)] + hermite((0, 0), (1, 0), (12, -12), (0, -1), 16.0, 16.0) \
            + [(12, -12 - k) for k in range(1, 20)]
        for body in (BODIES["rigid-12"], BODIES["articulated-18"]):
            samples = sweep_body(path, body)
            ring = envelope_ring(samples)
            corners = [q for pieces in samples for p in pieces if p.geom_type == "Polygon" for q in p.exterior.coords]
            self.assertFalse([q for q in corners if not ring.buffer(0.02).contains(Point(q))])
        # the articulated body sweeps wider than the rigid one in the same turn
        self.assertGreater(envelope_ring(sweep_body(path, BODIES["articulated-18"])).area,
                           envelope_ring(sweep_body(path, BODIES["rigid-12"])).area)


class SequenceTests(unittest.TestCase):
    def test_a_way_alongside_into_a_merge_is_dropped_so_the_path_connects(self):
        # Vilniaus g. (a: 1 -> 9) and the primary link (b: 5 -> 9) merge at node 9; the shape runs on a, then near b
        # for 15 m before the node, then on c (9 -> 20).
        a, b, c = (30572658, 1, 9, "forward"), (104020537, 5, 9, "forward"), (75381724, 9, 20, "forward")
        samples = [(m, a) for m in range(0, 40)] + [(m, b) for m in range(40, 55)] + [(m, c) for m in range(55, 90)]
        runs = segment_runs(samples)
        self.assertEqual([r[0] for r in runs], [a, c])

    def test_two_real_ways_that_do_not_meet_leave_a_gap(self):
        a, d = (1, 1, 2, "forward"), (2, 7, 8, "forward")
        runs = segment_runs([(m, a) for m in range(0, 40)] + [(m, d) for m in range(40, 80)])
        self.assertEqual([r[0] for r in runs], [a, None, d])


if __name__ == "__main__":
    unittest.main()
