import copy
import json
import math
from pathlib import Path
import unittest

import numpy as np

from harness import far_traffic as ft

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs/vilnius-far-traffic.json").read_text())
ORIGIN = [25.0, 54.7]
FRAME = ft.Frame(ORIGIN)


def lonlat(x, z):
    return [ORIGIN[0] + x / FRAME.metres_lon, ORIGIN[1] - z / ft.METRES_LAT]


def profile(minutes_at_8=17):
    weekly = [[0.0] * 24 for _ in range(7)]
    for day in weekly:
        day[8] = 1.0
        day[13] = 0.5
        day[17] = 1.0
    minutes = [[17] * 24 for _ in range(7)]
    for day in minutes:
        day[8] = minutes_at_8
    return dict(weekly=weekly, speedReference=dict(freeKmh=35, travelMinutes10KmWeekly=minutes), detectors=[],
                behaviour=dict(ambientDemand={}))


def corridor():
    """A primary road west to east (vertices 1..4, 300 m apart), a residential side street from vertex 3, and a
    service road beside vertex 1. The primary is two-way with 3 lanes each way; its last section has one lane each way and a signal at its east end."""
    xy = {1: (0, 0), 2: (300, 0), 3: (600, 0), 4: (900, 0), 5: (600, 300), 6: (0, 40), 7: (40, 40), 8: (150, 0)}
    graph = dict(vertices=[[v, lonlat(*p)] for v, p in xy.items()],
                 ways=[[10, 7, 7, [1, 8, 2, 3]], [11, 4, 4, [3, 4]], [12, 7, 7, [3, 5]], [13, 7, 7, [6, 7]]])
    roads = {10: dict(highway="primary", lanes=6, trafficRole="through", name="Main"),
             11: dict(highway="primary", lanes=2, trafficRole="through", name="Main"),
             12: dict(highway="residential", trafficRole="local-through", name="Side"),
             13: dict(highway="service", trafficRole="local-access")}
    return graph, roads, [lonlat(905, 0)]


def config(**changes):
    c = copy.deepcopy(CONFIG)
    c["trips"].update(origins=40, iterations=2)
    c.update(changes)
    return c


class RoadLinkTests(unittest.TestCase):
    def test_links_split_at_junctions_with_lanes_signals_and_directions(self):
        graph, roads, signals = corridor()
        net = ft.road_links(graph, roads, signals, ORIGIN, config())
        links = net["links"]
        # Way 10 is one link per direction (vertex 8 and 2 are not junctions), ways 11 and 12 two each.
        self.assertEqual(len(net["segments"]), 3)
        self.assertEqual(len(links), 6)
        main = [l for l in links if net["segments"][l["segment"]]["way"] == 10]
        self.assertEqual({l["lanes"] for l in main}, {3})
        self.assertAlmostEqual(main[0]["length"], 600, delta=1)
        last = next(l for l in links if net["segments"][l["segment"]]["way"] == 11 and not l["reverse"])
        self.assertTrue(last["signal"])
        primary = CONFIG["classes"]["primary"]
        self.assertEqual(last["capacity"], min(primary["laneCapacity"], CONFIG["signalSaturation"] * primary["greenShare"]))
        self.assertEqual(main[0]["capacity"], 3 * primary["laneCapacity"])
        # The service road only carries trip ends.
        self.assertEqual(len(net["carriers"]), 1)
        self.assertNotIn("service", {l["kind"] for l in links})

    def test_a_way_cut_twice_at_one_point_is_joined_again(self):
        # The atlas cut one bridge at a hairline gap in the city boundary: two cut vertices 1 mm apart.
        graph = dict(vertices=[[1, lonlat(0, 0)], [-5, lonlat(50, 0)], [-6, lonlat(50.001, 0)], [2, lonlat(100, 0)],
                               [-7, lonlat(400, 0)]],
                     ways=[[20, 7, 7, [1, -5]], [20, 7, 7, [-6, 2]], [21, 7, 7, [2, -7]]])
        roads = {20: dict(highway="secondary", trafficRole="through", bridge=True),
                 21: dict(highway="secondary", trafficRole="through")}
        self.assertEqual(ft.join_cut_vertices({-5: (50, 0), -6: (50.001, 0), -7: (400, 0)}), {-5: -6})
        net = ft.road_links(graph, roads, [], ORIGIN, config())
        ends = {(l["a"], l["b"]) for l in net["links"]}
        self.assertIn((1, -6), ends)
        self.assertIn((-6, 2), ends)

    def test_demand_scale_matches_the_flow(self):
        self.assertEqual(ft.demand_scale("through", "primary"), 1.0)
        self.assertEqual(ft.demand_scale("local-through", "residential"), .45)
        self.assertEqual(ft.demand_scale("local-access", "service"), .008)
        self.assertEqual(ft.demand_scale("restricted-access", "residential"), 0.0)
        self.assertEqual(ft.demand_scale("local-access", "residential", {"localAccess": .12}), .12)


# Homes at the west end (vertex 1), work beyond the one-lane end (vertex 4), on a 300 m grid.
ACTIVITY = dict(origin=ORIGIN, cell_m=300, cells=[[0, 0, 50000, 0], [3, 0, 0, 50000]])


class BakeTests(unittest.TestCase):
    def bake(self, minutes_at_8=17, activity=ACTIVITY, **changes):
        graph, roads, signals = corridor()
        c = config(**changes)
        c["classes"]["residential"]["laneCapacity"] = 5000  # keep the side street out of the way of the bottleneck
        net = ft.road_links(graph, roads, signals, ORIGIN, c)
        net["origin"] = ORIGIN
        return ft.bake(net, profile(minutes_at_8), c, log=lambda *_: None, activity=activity)

    def test_an_empty_hour_is_free_and_fields_stay_in_range(self):
        table = self.bake(minutes_at_8=34, nightFloorShare=0.0)
        f = table["fields"]
        self.assertTrue(np.all(f["speedRatio"][2] == 1))
        self.assertTrue(np.all(f["congestion"][2] == 0))
        self.assertTrue(np.all(f["queue"][2] == 0))
        for field in ("speedRatio", "queue"):
            self.assertTrue(np.all((f[field] >= 0) & (f[field] <= 1)))
        self.assertTrue(np.all(f["density"] <= CONFIG["jamDensity"] + 1e-6))
        self.assertTrue(np.all((f["congestion"] >= 0) & (f["congestion"] <= 3)))

    def test_the_peak_is_fitted_to_tomtom_and_a_full_bottleneck_spills_upstream(self):
        # TomTom's 100 minutes for 10 km at 08:00 is 0.17 of the free speed: the signalled one-lane end is the
        # bottleneck of the commute, fills and spills into the main road before it.
        table = self.bake(minutes_at_8=100)
        stats, f, net = table["stats"], table["fields"], table["net"]
        self.assertAlmostEqual(stats["achieved"][8], stats["target"][8], delta=.01)
        last = next(i for i, l in enumerate(net["links"]) if net["segments"][l["segment"]]["way"] == 11 and not l["reverse"])
        feeder = next(i for i, l in enumerate(net["links"])
                      if net["segments"][l["segment"]]["way"] == 10 and not l["reverse"])
        self.assertGreater(f["queue"][8][last], .99)
        self.assertGreater(f["queue"][8][feeder], 0)
        self.assertGreaterEqual(f["congestion"][8][last], 2)
        self.assertGreaterEqual(stats["spilled_links"][8], 1)
        # The opposite direction of the main road does not feed the bottleneck and gets no spilled queue.
        back = next(i for i, l in enumerate(net["links"]) if net["segments"][l["segment"]]["way"] == 10 and l["reverse"])
        self.assertEqual(f["queue"][8][back], 0)

    def test_the_night_floor_keeps_a_thin_stream(self):
        table = self.bake(minutes_at_8=34, nightFloorShare=0.04)
        net, v = table["net"], table["fields"]["volume"]
        east = next(i for i, l in enumerate(net["links"]) if net["segments"][l["segment"]]["way"] == 10 and not l["reverse"])
        # The profile is empty at 02:00; the main road keeps 4 % of its 08:00 volume, and no link exceeds that share.
        self.assertAlmostEqual(v[2][east] / v[8][east], 0.04, delta=.002)
        self.assertTrue(np.all(v[2] <= 0.04 * v[8] * 1.01 + 1e-6))

    def test_commutes_run_home_to_work_in_the_morning_and_back_in_the_evening(self):
        table = self.bake(minutes_at_8=34)
        net, v = table["net"], table["fields"]["volume"]
        east = next(i for i, l in enumerate(net["links"]) if net["segments"][l["segment"]]["way"] == 10 and not l["reverse"])
        west = next(i for i, l in enumerate(net["links"]) if net["segments"][l["segment"]]["way"] == 10 and l["reverse"])
        self.assertGreater(v[8][east], 2 * v[8][west])
        self.assertGreater(v[17][west], 2 * v[17][east])

    def test_the_detector_shape_keeps_the_profile(self):
        table = self.bake(minutes_at_8=34, hourlyShape="detectors")
        self.assertEqual(table["stats"]["multiplier"][13], .5)


class FileTests(unittest.TestCase):
    def test_round_trip_and_determinism(self):
        graph, roads, signals = corridor()
        c = config()
        net = ft.road_links(graph, roads, signals, ORIGIN, c)
        net["origin"] = ORIGIN
        table = ft.bake(net, profile(34), c, log=lambda *_: None, activity=ACTIVITY)
        data, order = ft.encode(table, dict(city="test"))
        again, _ = ft.encode(table, dict(city="test"))
        self.assertEqual(data, again)
        d = ft.decode(data)
        self.assertEqual(d["header"]["version"], ft.VERSION)
        self.assertEqual(d["header"]["city"], "test")
        self.assertEqual(len(d["segment"]), len(net["links"]))
        for k, old in enumerate(order):
            link = net["links"][old]
            self.assertEqual(ft.CLASS_ORDER[d["kind"][k]], link["kind"])
            self.assertEqual(d["lanes"][k], link["lanes"])
            self.assertEqual(d["signal"][k], link["signal"])
            seg = net["segments"][link["segment"]]["points"]
            stored = d["points"][d["segment"][k]]
            self.assertLess(math.dist(stored[0], seg[0]), 1.0)
            self.assertLess(math.dist(stored[-1], seg[-1]), 1.0)
            self.assertEqual(bool(d["reverse"][k]), link["reverse"])
            for field in ("speedRatio", "queue"):
                self.assertTrue(np.allclose(d[field][:, k], table["fields"][field][:, old], atol=.5 / 255 + 1e-6))
            root = lambda k: np.sqrt(np.asarray(k, float) / ft.DENSITY_FULL)
            self.assertTrue(np.allclose(root(d["density"][:, k]), root(table["fields"]["density"][:, old]),
                                        atol=.5 / 255 + 1e-6))
            self.assertTrue(np.array_equal(d["congestion"][:, k], table["fields"]["congestion"][:, old]))
        with self.assertRaises(ValueError):
            ft.decode(b"XXXX" + data[4:])


if __name__ == "__main__":
    unittest.main()


class LinesTests(unittest.TestCase):
    def test_centreline_file_selects_far_links_and_cuts_short_pieces(self):
        from harness import far_traffic_lines as fl
        graph, roads, signals = corridor()
        c = config()
        net = ft.road_links(graph, roads, signals, ORIGIN, c)
        net["origin"] = ORIGIN
        table = ft.bake(net, profile(60), c, log=lambda *_: None, activity=ACTIVITY)
        data, _ = ft.encode(table, dict(city="test"))
        d = ft.decode(data)
        lines = fl.decode_lines(fl.encode_lines(d, "abc"))
        self.assertEqual(lines["header"]["table_sha256"], "abc")
        drawn = set(int(i) for i in lines["links"])
        for i in range(len(d["kind"])):
            far = d["kind"][i] <= ft.CLASS_ORDER.index("tertiary") or d["congestion"][:, i].max() >= 2
            self.assertEqual(i in drawn, bool(far))
        pieces = lines["pieces"]
        lengths = np.hypot(pieces["x1"].astype(float) - pieces["x0"], pieces["z1"].astype(float) - pieces["z0"])
        self.assertTrue(np.all(lengths <= fl.PIECE_M + 1.5))
        # Pieces of a link cover it end to end, in travel order.
        for n in range(len(lines["links"])):
            mine = np.nonzero(pieces["link"] == n)[0]
            self.assertAlmostEqual(float(pieces["offset"][mine[0]]), 0.0)
            self.assertAlmostEqual(float(pieces["offset"][mine[-1]] + lengths[mine[-1]]), float(lines["lengths"][n]), delta=2)
