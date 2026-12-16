import math
import math
import tempfile
import unittest
from pathlib import Path

from shapely.geometry import LineString, Point

from harness.signal_supports import Frame
from harness.transit_match import Graph, Router, match_shape, psv_directions, psv_restriction, read_osm_graph, replace_shapes

FRAME = Frame(25.28, 54.69)


def ll(*xy):
    return [tuple(FRAME.back(p)) for p in xy]


def graph_of(ways, restrictions=()):
    """ways: (way id, [(node id, (x, y)), ...], forward, backward)."""
    graph = Graph(FRAME)
    for way, nodes, forward, backward in ways:
        graph.add_way(way, [n for n, _ in nodes], [FRAME.back(xy) for _, xy in nodes], forward, backward)
    for r in restrictions:
        graph.add_restriction(*r)
    return graph


def local_line(result):
    return LineString([FRAME.to(c[:2]) for c in result["geometry"]])


class AccessTests(unittest.TestCase):
    def test_public_service_access_and_direction(self):
        self.assertEqual(psv_directions({"highway": "busway"}), (True, True))
        self.assertEqual(psv_directions({"highway": "busway", "psv": "no", "bus": "no"}), (False, False))
        self.assertEqual(psv_directions({"highway": "primary", "access": "no", "psv": "yes"}), (True, True))
        self.assertEqual(psv_directions({"highway": "primary", "motor_vehicle": "no", "bus": "designated"}), (True, True))
        self.assertEqual(psv_directions({"highway": "residential", "oneway": "yes", "oneway:bus": "no"}), (True, True))
        self.assertEqual(psv_directions({"highway": "residential", "oneway": "yes"}), (True, False))
        self.assertEqual(psv_directions({"highway": "secondary", "oneway": "yes", "busway:left": "opposite_lane"}),
                         (True, True))
        self.assertEqual(psv_directions({"highway": "footway"}), (False, False))
        self.assertEqual(psv_directions({"highway": "pedestrian"}), (False, False))
        self.assertEqual(psv_directions({"highway": "pedestrian", "bus": "yes"}), (True, True))
        self.assertEqual(psv_directions({"highway": "motorway"}), (True, False))
        # Wires show that a route uses a yard closed to general traffic; an explicit psv=no still wins.
        yard = {"highway": "service", "service": "driveway", "access": "no", "trolley_wire": "yes"}
        self.assertEqual(psv_directions(yard), (True, True))
        self.assertEqual(psv_directions(yard | {"psv": "no"}), (False, False))
        loop = {"highway": "service", "service": "driveway", "motor_vehicle": "private", "oneway": "yes"}
        self.assertEqual(psv_directions(loop), (False, False))
        self.assertEqual(psv_directions(loop, opened=True), (True, False))

    def test_restrictions_that_bind_buses(self):
        self.assertEqual(psv_restriction({"type": "restriction", "restriction": "no_left_turn"}), "no")
        self.assertIsNone(psv_restriction({"type": "restriction", "restriction": "no_left_turn", "except": "psv"}))
        self.assertEqual(psv_restriction({"type": "restriction", "restriction:bus": "only_straight_on"}), "only")
        self.assertIsNone(psv_restriction({"type": "multipolygon"}))


class MatchTests(unittest.TestCase):
    def test_a_chord_across_a_bend_follows_the_street(self):
        # The street bends round a corner; the feed cuts it with a straight chord up to about 30 m off.
        graph = graph_of([(1, [(1, (-300, 0)), (2, (0, 0)), (3, (0, 300))], True, True)])
        result = match_shape(graph, ll((-300, 0), (-60, 0), (0, 60), (0, 300)))
        line = local_line(result)
        street = LineString([(-300, 0), (0, 0), (0, 300)])
        self.assertLess(line.hausdorff_distance(street), 1.0)
        self.assertGreater(result["max_deviation_m"], 20)
        self.assertEqual((result["breaks"], result["unmatched_m"], result["ways"]), (0, 0.0, [1]))
        self.assertEqual(result["evidence"], "Derived")

    def test_a_chord_farther_than_the_radius_is_bridged_by_the_network(self):
        # An interchange ramp the feed cuts 60 m off the road (beyond the 35 m candidate radius).
        graph = graph_of([(1, [(1, (-400, 0)), (2, (0, 0)), (3, (0, 400))], True, True)])
        result = match_shape(graph, ll((-400, 0), (-90, 0), (-5, 85), (0, 400)))
        self.assertEqual((result["breaks"], result["unmatched_m"]), (0, 0.0))
        self.assertLess(local_line(result).hausdorff_distance(LineString([(-400, 0), (0, 0), (0, 400)])), 1.0)
        self.assertGreater(result["max_deviation_m"], 40)  # the chord middle is about 44 m from the street

    def test_a_spike_to_a_stop_pole_does_not_become_a_u_turn(self):
        graph = graph_of([(1, [(1, (-300, 0)), (2, (300, 0))], True, True)])
        result = match_shape(graph, ll((-300, 0), (0, 0), (30, 6), (0, 0), (300, 0)))
        self.assertEqual(result["spikes_removed"], 1)
        self.assertAlmostEqual(result["matched_length_m"], 600, delta=1)
        # Past the stop and back to it, then on along a long leg.
        result = match_shape(graph, ll((-300, 0), (31, 0), (0, 0), (300, 0)))
        self.assertEqual(result["spikes_removed"], 1)
        self.assertAlmostEqual(result["matched_length_m"], 600, delta=1)

    def test_a_shape_leaving_the_graph_bounds_keeps_the_feed_and_is_counted_apart(self):
        graph = graph_of([(1, [(1, (-400, 0)), (2, (0, 0))], True, True)])
        graph.bounds = (*FRAME.back((-500, -100)), *FRAME.back((100, 100)))
        result = match_shape(graph, ll((-400, 0), (600, 0)))
        self.assertGreater(result["unmatched_m"], 450)
        self.assertAlmostEqual(result["unmatched_outside_m"], 500, delta=25)

    def test_one_way_streets_take_the_direction_of_travel(self):
        # Two one-way carriageways 12 m apart; the shape runs eastward 4 m from the westbound one.
        graph = graph_of([(10, [(1, (-300, 0)), (2, (300, 0))], True, False),
                          (20, [(3, (-300, 12)), (4, (300, 12))], False, True)])
        result = match_shape(graph, ll((-300, 8), (300, 8)))
        self.assertEqual(result["ways"], [10])
        self.assertLess(local_line(result).hausdorff_distance(LineString([(-300, 0), (300, 0)])), 1.0)

    def test_a_turn_ban_routes_round_the_block(self):
        # A banned left turn at node 2 from way 1 onto way 2: the route goes round the block via ways 3, 4 and 5
        # and joins way 2 at node 9.
        ways = [(1, [(1, (-200, 0)), (2, (0, 0))], True, True),
                (2, [(2, (0, 0)), (9, (0, 60)), (6, (0, 200))], True, True),
                (3, [(2, (0, 0)), (7, (60, 0))], True, True),
                (4, [(7, (60, 0)), (8, (60, 60))], True, True),
                (5, [(8, (60, 60)), (9, (0, 60))], True, True)]

        def route(router):
            edges = router.graph.edges
            start = next(i for i, e in enumerate(edges) if e[:3] == (1, 2, 1))
            goal = next(i for i, e in enumerate(edges) if e[:3] == (9, 6, 2))
            return router.route((start, 0.5), (goal, 0.5), 600)

        free = Router(graph_of(ways), {"uturn_penalty_m": 150.0})
        self.assertAlmostEqual(route(free)[0], 100 + 60 + 70, places=3)
        banned = Router(graph_of(ways, [(1, 2, 2, "no")]), {"uturn_penalty_m": 150.0})
        distance, edges = route(banned)
        self.assertAlmostEqual(distance, 100 + 60 + 60 + 60 + 70, places=3)
        self.assertEqual([banned.graph.edges[e][2] for e in edges], [3, 4, 5])

    def test_a_stretch_without_ways_keeps_the_feed_geometry(self):
        graph = graph_of([(1, [(1, (-400, 0)), (2, (-100, 0))], True, True),
                          (2, [(3, (100, 0)), (4, (400, 0))], True, True)])
        result = match_shape(graph, ll((-400, 1), (400, 1)))
        self.assertGreater(result["unmatched_m"], 100)
        self.assertEqual(result["breaks"], 1)
        self.assertLess(result["matched_share"], 1.0)
        self.assertLess(local_line(result).hausdorff_distance(LineString([(-400, 0), (400, 0)])), 40)


class OsmTests(unittest.TestCase):
    def test_reads_the_public_service_network_and_bus_restrictions(self):
        nodes = {1: (-100, 0), 2: (0, 0), 3: (100, 0), 4: (0, 100), 5: (0, -100)}
        xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<osm version="0.6">']
        for ref, xy in nodes.items():
            lon, lat = FRAME.back(xy)
            xml.append(f'<node id="{ref}" version="1" lat="{lat}" lon="{lon}"/>')

        def way(ref, refs, **tags):
            xml.append(f'<way id="{ref}" version="1">' + "".join(f'<nd ref="{r}"/>' for r in refs)
                       + "".join(f'<tag k="{k.replace("__", ":")}" v="{v}"/>' for k, v in tags.items()) + "</way>")

        way(10, [1, 2], highway="primary")
        way(11, [2, 3], highway="busway")
        way(12, [2, 4], highway="footway")
        way(13, [2, 5], highway="residential", oneway="yes", oneway__bus="no")
        way(14, [3, 4], highway="service", service="driveway", motor_vehicle="private")
        way(15, [4, 5], highway="service", access="no", trolley_wire="yes")
        xml.append('<relation id="90" version="1"><member type="way" ref="10" role="from"/>'
                   '<member type="node" ref="2" role="via"/><member type="way" ref="13" role="to"/>'
                   '<tag k="type" v="restriction"/><tag k="restriction" v="no_right_turn"/></relation>')
        xml.append('<relation id="91" version="1"><member type="way" ref="10" role="from"/>'
                   '<member type="node" ref="2" role="via"/><member type="way" ref="11" role="to"/>'
                   '<tag k="type" v="restriction"/><tag k="restriction" v="no_straight_on"/>'
                   '<tag k="except" v="psv"/></relation>')
        xml.append("</osm>")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.osm"
            path.write_text("\n".join(xml))
            graph = read_osm_graph(path, FRAME, (*FRAME.back((-500, -500)), *FRAME.back((500, 500))), open_ways=[14])
        self.assertEqual({e[2] for e in graph.edges}, {10, 11, 13, 14, 15})
        self.assertEqual(graph.opened, {"configuration": 1, "trolley wire": 1})
        self.assertEqual([w["id"] for w in graph.opened_ways["trolley wire"]], [15])
        self.assertEqual(graph.opened_ways["configuration"][0]["motor_vehicle"], "private")
        self.assertEqual(sum(e[2] == 13 for e in graph.edges), 2)
        self.assertFalse(graph.turn_allowed(10, 2, 13))
        self.assertTrue(graph.turn_allowed(10, 2, 11))


class ReplaceTests(unittest.TestCase):
    def test_matched_geometry_replaces_the_shape_and_stop_calls_follow(self):
        feed = [[25.28, 54.69, 0], [25.2846, 54.69, 296.0]]
        matched = {"s": dict(geometry=[[25.28, 54.69, 0], [25.282, 54.6901, 130.0], [25.2846, 54.69, 300.0]])}
        transit = dict(shapes={"s": feed, "other": feed}, stops={"a": ["A", 25.2801, 54.69], "b": ["B", 25.2845, 54.69]},
                       patterns=[dict(shape="s", stops=["a", "b"], matches=[[0, 0], [290, 0]]),
                                 dict(shape="other", stops=["a", "b"], matches="kept")])
        out = replace_shapes(transit, matched)
        # Shipped: the matched line's coordinates, metres measured again along it.
        self.assertEqual([c[:2] for c in out["shapes"]["s"]], [c[:2] for c in matched["s"]["geometry"]])
        self.assertEqual(out["shapes"]["other"], feed)
        self.assertEqual(out["patterns"][1]["matches"], "kept")
        self.assertGreater(out["patterns"][0]["matches"][1][0], 290)
        self.assertEqual(out["shapeEvidence"]["matched"], ["s"])
        self.assertIs(transit["shapes"]["s"], feed)

    def test_a_stop_passed_twice_keeps_the_pass_the_feed_had(self):
        # A loop: out along y=-5 and back along y=+5 past the same stop at x=0; the feed was snapped to the stop on
        # the way out (metre 300), the matched line passes it 5 m away both times.
        feed = [[*FRAME.back(xy), m] for xy, m in (((-300, 0), 0), ((0, 0), 300), ((300, 0), 600), ((300, 10), 610),
                                                   ((-300, 10), 1210))]
        geometry = [[*FRAME.back(xy), m] for xy, m in (((-300, -5), 0), ((300, -5), 600), ((300, 5), 610),
                                                       ((-300, 5), 1210))]
        stop = FRAME.back((0, 0))
        transit = dict(shapes={"s": feed}, stops={"a": ["A", *stop]},
                       patterns=[dict(shape="s", stops=["a"], matches=[[300.0, 0]])])
        out = replace_shapes(transit, {"s": dict(geometry=geometry)})
        self.assertAlmostEqual(out["patterns"][0]["matches"][0][0], 300.0, delta=1)


if __name__ == "__main__":
    unittest.main()


class PipelineTests(unittest.TestCase):
    def test_the_three_stages_run_through_the_registry(self):
        import json
        import zipfile
        from types import SimpleNamespace
        from harness.transit_match import TRANSIT
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            nodes = {1: (-300, 0), 2: (0, 0), 3: (0, 300)}
            xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<osm version="0.6">']
            for ref, xy in nodes.items():
                lon, lat = FRAME.back(xy)
                xml.append(f'<node id="{ref}" version="1" lat="{lat}" lon="{lon}"/>')
            xml.append('<way id="1" version="1"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="primary"/></way>')
            xml.append('<relation id="5" version="1"><member type="way" ref="1" role="from"/><member type="node" ref="2" '
                       'role="via"/><member type="way" ref="1" role="to"/><tag k="type" v="restriction"/>'
                       '<tag k="restriction" v="no_u_turn"/></relation>')
            xml.append("</osm>")
            (d / "city.osm").write_text("\n".join(xml))
            with zipfile.ZipFile(d / "gtfs.zip", "w") as z:
                z.writestr("routes.txt", "route_id,route_short_name,route_type\nT,12,800\nB,1,3\n")
                z.writestr("trips.txt", "route_id,service_id,trip_id,shape_id\nT,s,t1,ts\nB,s,b1,bs\n")
                rows = [f"ts,{lat},{lon},{i}\n" for i, (lon, lat) in enumerate(ll((-300, 2), (-60, 0), (0, 60), (0, 300)))]
                rows += [f"bs,{lat},{lon},{i}\n" for i, (lon, lat) in enumerate(ll((-300, 0), (0, 0)))]
                z.writestr("shapes.txt", "shape_id,shape_pt_lat,shape_pt_lon,shape_pt_sequence\n" + "".join(rows))
            (d / "inventory.json").write_text(json.dumps({"sources": {
                "osm": {"key": "city.osm", "url": "https://example.test/city.osm", "terms": "ODbL"},
                "gtfs": {"key": "gtfs.zip", "url": "https://example.test/gtfs.zip", "terms": "test"}}}))
            class Context:  # methods on the class, as BuildContext has them (the recorder patches the instance)
                config = {"id": "test", "inventory": "inventory.json", "_directory": str(d),
                          "bbox": [*FRAME.back((-500, -500)), *FRAME.back((500, 500))]}
                records = {}

                def reference(self, name):
                    return d / name

                def fetch(self, key, url):
                    return d / key

            context = Context()
            state = {}
            TRANSIT.run(context, state, SimpleNamespace(mode="trolleybus", shapes=None))
        self.assertEqual(state["feed"]["shapes"], 1)
        self.assertEqual(state["graph"]["edges"], 4)
        self.assertEqual(set(state["matched"]), {"ts"})
        self.assertEqual(state["matched"]["ts"]["routes"], ["12"])
        self.assertEqual(state["report"]["shapes"], 1)
        self.assertEqual(state["graph"]["restrictions"], 1)


class RegistryTests(unittest.TestCase):
    def test_area_builds_find_the_match_by_extract_and_feed_or_name_the_command(self):
        import json
        from types import SimpleNamespace
        from harness.stages import StageStore
        from harness.transit_match import city_sources, match_key, registry_matched
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "city.osm").write_text("osm v1")
            (d / "gtfs.zip").write_text("feed v1")
            (d / "inventory.json").write_text(json.dumps({"sources": {
                "osm": {"key": "city.osm", "url": "https://example.test/osm"},
                "gtfs": {"key": "gtfs.zip", "url": "https://example.test/gtfs"}}}))
            (d / "city.json").write_text(json.dumps({"id": "test", "inventory": "inventory.json",
                                                     "transit_match": {"open_ways": {"7": "loop"}}}))
            context = SimpleNamespace(config={"transit_match_city": "city.json"}, cache=d / "sources",
                                      reference=lambda name: d / name, fetch=lambda key, url: d / key)
            args = SimpleNamespace(stage_cache=d / "stages")
            with self.assertRaises(ValueError) as failure:
                registry_matched(context, args)
            self.assertIn("./city municipal transit-match test --mode all", str(failure.exception))
            key = match_key(*city_sources(context, json.loads((d / "city.json").read_text())))
            StageStore(d / "stages").publish("transit-match", key, {"key": key, "shapes": {"s": {}}, "feed": {}})
            self.assertEqual(registry_matched(context, args)["shapes"], {"s": {}})
            # A new edition of the feed is a different key: the old match is not used.
            (d / "gtfs.zip").write_text("feed v2")
            with self.assertRaises(ValueError):
                registry_matched(context, args)


class TimetableTests(unittest.TestCase):
    def test_a_city_or_area_naming_its_city_writes_the_matched_timetable(self):
        import json
        from types import SimpleNamespace
        from harness.stages import StageStore
        from harness.street_atlas import store
        from harness.transit_match import city_sources, match_key, match_timetable
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "city.osm").write_text("osm")
            (d / "gtfs.zip").write_text("feed")
            (d / "inventory.json").write_text(json.dumps({"sources": {
                "osm": {"key": "city.osm", "url": "https://example.test/osm"},
                "gtfs": {"key": "gtfs.zip", "url": "https://example.test/gtfs"}}}))
            (d / "city.json").write_text(json.dumps({"id": "test", "inventory": "inventory.json"}))
            feed = [[25.28, 54.69, 0], [25.2846, 54.69, 296.0]]
            out = d / "out"
            out.mkdir()
            written = store(out, "transit", dict(shapes={"s": feed}, stops={"a": ["A", 25.2801, 54.69]},
                                                 patterns=[dict(shape="s", stops=["a"], matches=[[6.0, 0]])]))
            plain = SimpleNamespace(config={}, cache=d, reference=lambda n: d / n, fetch=lambda k, u: d / k)
            self.assertEqual(match_timetable(plain, None, out, dict(written)), written)
            context = SimpleNamespace(config={"transit_match_city": "city.json"}, cache=d,
                                      reference=lambda n: d / n, fetch=lambda k, u: d / k)
            key = match_key(*city_sources(context, json.loads((d / "city.json").read_text())))
            geometry = [[25.28, 54.69, 0], [25.2846, 54.6901, 300.0]]
            StageStore(d / "stages").publish("transit-match", key, {"key": key, "shapes": {"s": {"geometry": geometry}}})
            result = match_timetable(context, SimpleNamespace(stage_cache=d / "stages"), out, dict(written))
            service = json.loads((out / result["file"]).read_text())
            self.assertEqual([c[:2] for c in service["shapes"]["s"]], [c[:2] for c in geometry])
            self.assertEqual(service["shapeEvidence"]["match_key"], key)
            self.assertFalse((out / written["file"]).exists())


class ExcursionTests(unittest.TestCase):
    def test_a_dip_into_a_driveway_and_back_is_cut_and_counted(self):
        from harness.transit_match import excursions, remove_excursions, reversals
        # Along the street, 7 m into a driveway and straight back, then on.
        path = [(0, 0), (40, 0), (40, 7), (40, 0.1), (100, 0)]
        self.assertTrue(reversals(path))
        self.assertEqual(len(excursions(path)), 1)
        cleaned, cut = remove_excursions(path)
        self.assertEqual(cut, 1)
        self.assertFalse(reversals(cleaned))
        self.assertEqual(cleaned[0], (0, 0))
        self.assertEqual(cleaned[-1], (100, 0))

    def test_a_turning_loop_longer_than_the_reach_is_kept(self):
        from harness.transit_match import remove_excursions
        loop = [(0, 0), (50, 0), (50, 40), (10, 40), (0, 0.5), (-60, 0)]
        self.assertEqual(remove_excursions(loop)[1], 0)

    def test_the_match_reports_its_excursions(self):
        graph = graph_of([(1, [(1, (-300, 0)), (2, (0, 0)), (3, (300, 0))], True, True),
                          (2, [(2, (0, 0)), (4, (0, 12))], True, True)])
        # The feed bends towards a stop pole beside the driveway's mouth.
        result = match_shape(graph, ll((-300, 0), (-20, 0), (0, 8), (20, 0), (300, 0)))
        self.assertIn("excursions_cut", result)
        from harness.transit_match import reversals
        self.assertFalse(reversals([FRAME.to(c[:2]) for c in result["geometry"]]))


class NestedExcursionTests(unittest.TestCase):
    def test_nested_dips_are_cut_until_none_is_left(self):
        from harness.transit_match import excursions, remove_excursions
        # A into a stop bay B, deeper into a driveway X and back to B, then back to A.
        path = [(0, 0), (30, 0), (30, 5), (30, 12), (30, 5.1), (30, 0.2), (80, 0)]
        cleaned, cut = remove_excursions(path)
        self.assertFalse(excursions(cleaned))
        self.assertGreaterEqual(cut, 1)
        self.assertEqual((cleaned[0], cleaned[-1]), ((0, 0), (80, 0)))


class ReversalRepairTests(unittest.TestCase):
    def test_a_dead_end_turn_mid_route_takes_the_feeds_loop(self):
        from harness.transit_match import repair_reversals, reversals
        # The feed loops round a bus station (100..140, 0..30); OSM has only a dead end into it, so the matched path
        # goes in to (120, 20) and straight back.
        feed = [(0, 0), (100, 0), (140, 0), (140, 40), (100, 40), (100, 0.5), (60, 0.5), (60, -100)]
        matched = [(0, 0), (100, 0), (120, 0), (120, 20), (120, 0.3), (100, 0.3), (60, 0.3), (60, -100)]
        path, stretches = repair_reversals(matched, feed)
        self.assertFalse([i for i in reversals(path)])
        self.assertEqual(len(stretches), 1)
        a, b = stretches[0]
        self.assertTrue(any(abs(x - 140) < 0.5 for x, _ in path[a:b + 1]))  # the loop's far side is in the path
        self.assertFalse([q for q in path if abs(q[0] - 120) < 0.5 and 5 < q[1] < 25])  # the dead end is gone

    def test_the_feed_stretch_joins_without_a_kink(self):
        from harness.transit_match import repair_reversals
        # The matched path runs 2.5 m beside the feed's line (the other carriageway's centre line) into the dead end.
        feed = [(0, 0), (100, 0), (140, 0), (140, 40), (100, 40), (100, 0.5), (0, 0.5), (0, -100)]
        matched = [(0, 2.5), (100, 2.5), (120, 2.5), (120, 20), (120, 3), (100, 3), (50, 3), (0, 3), (0, -100)]
        path, stretches = repair_reversals(matched, feed)
        self.assertEqual(len(stretches), 1)
        a, b = stretches[0]

        def turn(line, k):
            u = (line[k][0] - line[k - 1][0], line[k][1] - line[k - 1][1])
            v = (line[k + 1][0] - line[k][0], line[k + 1][1] - line[k][1])
            return abs(math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])))

        for k in (a, b):
            # No more turn at a join than the feed itself makes there (a join may fall on the route's own corner).
            own = max([turn(feed, f) for f in range(1, len(feed) - 1) if math.dist(feed[f], path[k]) < 5] or [0])
            self.assertLess(turn(path, k), own + 20, f"join at {path[k]}")
        self.assertIn((100, 3), path)  # rejoined where the way out meets the street, not at the shape's end

    def test_a_turn_the_feed_makes_too_is_left(self):
        from harness.transit_match import repair_reversals
        feed = [(0, 0), (200, 0), (120, 0.4), (120, -200)]
        path, stretches = repair_reversals(list(feed), feed)
        self.assertEqual(stretches, [])


class TerminusTailTests(unittest.TestCase):
    def test_a_tail_that_turns_back_past_the_last_stop_is_cut_to_it(self):
        # East to the last stop at x=300, then 20 m on into a dead end and straight back (the terminus turn).
        geometry = [[*FRAME.back(xy), m] for xy, m in (((0, 0), 0), ((300, 0), 300), ((320, 0), 320), ((320, 6), 326),
                                                       ((300, 6.5), 346.6))]
        feed = [[*FRAME.back(xy), m] for xy, m in (((0, 0), 0), ((300, 0), 300))]
        transit = dict(shapes={"s": feed}, stops={"a": ["A", *FRAME.back((2, 0))], "b": ["B", *FRAME.back((300, 0))]},
                       patterns=[dict(shape="s", stops=["a", "b"], matches=[[2, 0], [300, 0]])])
        out = replace_shapes(transit, {"s": dict(geometry=geometry)})
        self.assertAlmostEqual(out["shapes"]["s"][-1][2], 300, delta=1)
        self.assertEqual(out["shapeEvidence"]["tails_trimmed"], ["s"])
        self.assertAlmostEqual(out["patterns"][0]["matches"][1][0], 300, delta=1)

    def test_a_straight_tail_is_kept(self):
        geometry = [[*FRAME.back(xy), m] for xy, m in (((0, 0), 0), ((300, 0), 300), ((340, 0), 340))]
        transit = dict(shapes={"s": geometry}, stops={"a": ["A", *FRAME.back((0, 0))], "b": ["B", *FRAME.back((300, 0))]},
                       patterns=[dict(shape="s", stops=["a", "b"], matches=[[0, 0], [300, 0]])])
        out = replace_shapes(transit, {"s": dict(geometry=geometry)})
        self.assertAlmostEqual(out["shapes"]["s"][-1][2], 340, delta=1)


class ReversalGateTests(unittest.TestCase):
    def test_a_build_refuses_a_mid_route_fold_names_the_place_and_prints_an_exception(self):
        from harness.transit_match import after_repair, refuse_mid_route_folds
        matched = {"vilnius_bus_114_a-d": dict(mid_route_folds=[[25.27221, 54.63251]], reversals=1, retraces=0),
                   "vilnius_trol_10_a-b": dict(mid_route_folds=[], reversals=0, retraces=0,
                                               feed_stretches=[[100.0, 160.0]])}
        with self.assertRaises(ValueError) as caught:
            refuse_mid_route_folds(matched, "k")
        self.assertIn("54.6325 N 25.2722 E", str(caught.exception))
        report = after_repair(matched)
        self.assertEqual(report["by_mode"]["bus"]["mid_route_folds"], 1)
        self.assertEqual(report["by_mode"]["trol"]["feed_stretch_m"], 60.0)
        printed = []
        exception = dict(shapes=["vilnius_bus_114_a-d"], at=[25.27225, 54.63255], reason="the feed folds here",
                         date="2026-12-12", status="reviewed")
        refuse_mid_route_folds(matched, "k", [exception], log=printed.append)  # passes, and says so
        self.assertIn("excused", printed[0])
        with self.assertRaises(ValueError):  # another shape at the same place is not covered
            refuse_mid_route_folds(dict(matched, vilnius_bus_116_a=dict(mid_route_folds=[[25.27221, 54.63251]])),
                                   "k", [exception], log=printed.append)

    def test_a_u_turn_through_a_short_leg_is_a_reversal(self):
        from harness.transit_match import reversals
        self.assertEqual(len(reversals([(0, 0), (300, 0), (320, 0), (320, 6), (300, 6.5), (0, 7)])), 1)
        self.assertEqual(reversals([(0, 0), (100, 0), (140, 0), (140, 40), (100, 40)]), [])  # a 40 m loop is not


class ShippedShapeTests(unittest.TestCase):
    def test_the_shipped_line_stays_within_tolerance_adds_no_reversal_and_keeps_calls_in_order(self):
        from shapely.geometry import LineString
        from harness.transit_match import SHIP_TOLERANCE_M, retraces, reversals, ship_shape
        # A dense matched line: a straight run, a 10 m radius corner, and small wobble below the tolerance.
        pts = [(x, 0.05 * math.sin(x)) for x in range(0, 200)]
        pts += [(200 + 10 * math.sin(a / 20 * math.pi / 2), 10 - 10 * math.cos(a / 20 * math.pi / 2)) for a in range(1, 21)]
        pts += [(210, 10 + y) for y in range(1, 200)]
        geometry, m = [], 0.0
        for i, p in enumerate(pts):
            m += math.dist(p, pts[i - 1]) if i else 0
            geometry.append([*FRAME.back(p), round(m, 1)])
        shipped = ship_shape(geometry)
        self.assertLess(len(shipped), len(geometry) / 5)
        local = [FRAME.to(c[:2]) for c in shipped]
        # Within the tolerance plus half the rounding step (1e-5 degree: 0.55 m north-south).
        self.assertLessEqual(LineString(pts).hausdorff_distance(LineString(local)), SHIP_TOLERANCE_M + 0.6)
        self.assertEqual((reversals(local), retraces(local)), ([], []))
        self.assertEqual([c[2] for c in shipped], sorted(c[2] for c in shipped))
        stops = {"a": ["A", *FRAME.back((50, 0))], "b": ["B", *FRAME.back((210, 100))]}
        transit = dict(shapes={"s": geometry}, stops=stops,
                       patterns=[dict(shape="s", stops=["a", "b"], matches=[[50, 0], [305.7, 0]])])
        out = replace_shapes(transit, {"s": dict(geometry=geometry)})
        calls = [c[0] for c in out["patterns"][0]["matches"]]
        self.assertEqual(calls, sorted(calls))
        self.assertAlmostEqual(calls[1], 305.7, delta=1)
        self.assertEqual(out["shapeEvidence"]["tolerance_m"], SHIP_TOLERANCE_M)


class ShippedLoopTests(unittest.TestCase):
    def test_a_short_step_back_keeps_its_vertices_at_one_more_decimal(self):
        from harness.transit_match import SHIP_DIGITS, retraces, reversals, ship_shape
        # 18 m east, a 1.1 m step back to the north-west, then on north-east (bus 122 at 25.2737, 54.6624).
        pts = [(-30, 0), (-9.9, 1.2), (-0.2, 0.2), (18.2, 4.0), (17.3, 4.7), (19.6, 10.1), (40, 40)]
        geometry, m = [], 0.0
        for i, p in enumerate(pts):
            m += math.dist(p, pts[i - 1]) if i else 0
            geometry.append([*FRAME.back(p), round(m, 1)])
        shipped = [FRAME.to(c[:2]) for c in ship_shape(geometry)]
        self.assertEqual((len(reversals(shipped)), len(retraces(shipped))), (len(reversals(pts)), len(retraces(pts))))
        self.assertEqual(ship_shape.last["new_turns"], 0)


class FoldTests(unittest.TestCase):
    def test_a_roundabout_ring_is_a_turn_not_a_fold(self):
        from harness.transit_match import folds, reversals
        ring = [(0, -40), (0, 0)] + [(6.5 - 6.5 * math.cos(a / 12 * math.pi), 6.5 * math.sin(a / 12 * math.pi))
                                     for a in range(1, 19)] + [(30, -30)]
        self.assertTrue(reversals(ring))
        self.assertEqual(folds(ring), [])

    def test_an_overshoot_past_a_junction_is_cut_where_the_legs_meet(self):
        from harness.transit_match import apex_cut, mid_route_folds
        # Bus 2 a-b at 54.6431 N 25.2795 E: east 5.6 m past the corner, back with a 2.7 m offset, then north.
        path = [(-200, -60), (-12.4, -6.7), (3.0, -2.3), (-2.6, -2.4), (-2.7, 5.0), (-2.8, 17.6), (-2.9, 200)]
        self.assertTrue(mid_route_folds(path))
        cut, n, kept = apex_cut(path)
        self.assertEqual((n, kept, mid_route_folds(cut)), (1, [], []))
        self.assertNotIn((3.0, -2.3), cut)

    def test_a_long_stub_out_and_back_is_cut(self):
        from harness.transit_match import apex_cut, mid_route_folds
        # Bus 117 b1-a1 at 54.7035 N 25.1737 E: 31 m out and straight back, beyond the 60 m excursion reach.
        path = [(-80, -150), (-36.1, -67.6), (-12.3, -25.0), (2.9, 1.8), (-12.3, -25.0), (-22.9, -19.9), (-120, 30)]
        cut, n, kept = apex_cut(path)
        self.assertEqual((n, mid_route_folds(cut)), (1, []))

    def test_a_spike_with_a_stop_at_its_end_is_kept_and_listed(self):
        from harness.transit_match import apex_cut
        path = [(-80, -150), (-36.1, -67.6), (-12.3, -25.0), (2.9, 1.8), (-12.3, -25.0), (-22.9, -19.9), (-120, 30)]
        cut, n, kept = apex_cut(path, stops=[(3.5, 2.5)])
        self.assertEqual(n, 0)
        self.assertEqual(kept[0][2], "stop near the apex")

    def test_a_u_turn_at_a_median_opening_is_kept(self):
        from harness.transit_match import apex_cut
        # East on the north carriageway, turn through the median, west on the south one (7 m apart).
        path = [(-200, 3.5), (0, 3.5), (2, 0), (0, -3.5), (-200, -3.5)]
        median = lambda p, q: (p[1] > 0) != (q[1] > 0)  # the two carriageways are different one-way ways
        cut, n, kept = apex_cut(path, median=median)
        self.assertEqual((n, kept[0][2]), (0, "U-turn between the carriageways of a dual carriageway"))
        cut, n, kept = apex_cut(path)  # without it nothing is cut either: the legs never meet, no cut removes the fold
        self.assertEqual((n, kept), (0, []))


class LoopTests(unittest.TestCase):
    @staticmethod
    def ring_path(turns):
        # In from the south, round a 10 m ring `turns` extra times (entering and leaving at its south point), out east.
        ring = [(10 * math.sin(a / 12 * math.pi), 10 - 10 * math.cos(a / 12 * math.pi)) for a in range(0, 24 * turns + 7)]
        return [(0, -100), (0, -50)] + ring + [(100, 20)]

    def test_a_circle_the_matcher_adds_is_cut_to_one_pass(self):
        from harness.transit_match import cut_loops, loops
        path = self.ring_path(1)  # one circle more than the feed
        cleaned, record = cut_loops(path, feed=self.ring_path(0))
        self.assertEqual((record["cut"], record["allowed"], record["refused"]), (1, [], []))
        self.assertEqual(loops(cleaned), [])

    def test_a_circle_the_feed_makes_is_allowed(self):
        from harness.transit_match import cut_loops
        cleaned, record = cut_loops(self.ring_path(1), feed=self.ring_path(1))
        self.assertEqual((record["cut"], len(record["allowed"])), (0, 1))

    def test_a_circle_with_a_stop_the_feed_does_not_make_takes_the_feeds_line(self):
        from harness.transit_match import cut_loops, loops
        # Gervėčių st.: the matcher circles a block to reach a stop the feed passes straight.
        cleaned, record = cut_loops(self.ring_path(1), feed=self.ring_path(0), stops=[(-10.5, 10)])
        self.assertEqual((record["cut"], record["refused"]), (0, []))
        self.assertEqual(record["to_feed"][0][2], "circle with a stop, not in the feed")
        self.assertEqual(loops(cleaned), [])


class ForcedExceptionTests(unittest.TestCase):
    def test_at_a_recorded_exception_the_feeds_line_is_taken_though_it_folds(self):
        from harness.transit_match import mid_route_folds, repair_reversals
        # Grigiškių žiedas: the match runs down a dead end and back; the feed turns on the spot at the stop.
        matched = [(-200, 0), (0, 0), (0, 30), (0.5, 0.5), (200, 0)]
        # The feed runs into the square to the stop at (30, -30), turns on the spot and leaves east.
        feed = [(-200, -6), (0, -6), (30, -30), (2, -8), (200, -6)]
        self.assertTrue(mid_route_folds(matched))
        _, stretches = repair_reversals(matched, feed)
        self.assertEqual(stretches, [])  # the feed folds too: not taken on its own
        path, stretches = repair_reversals(matched, feed, forced=[(10, -10, 50)])
        self.assertEqual(len(stretches), 1)
        self.assertNotIn((0, 30), path)


class SparseFeedCircleTests(unittest.TestCase):
    def test_a_terminus_loop_in_a_sparse_feed_is_found(self):
        from harness.transit_match import cut_loops, loops
        # Skirgiškės (bus 120): south down the road, round the turning loop with its stop, south down the road again.
        matched = [(0, 200), (0, -20), (0, -60), (20, -70), (40, -40), (20, -15), (0, -20.5), (0, -300)]
        feed = [(0, 200), (0, -60), (25, -60), (35, -30), (0, -25), (0, -300)]  # only the loop's corners
        self.assertEqual(len(loops(matched)), 1)
        self.assertEqual(loops(feed, near=10.0), [])  # the vertices alone show no circle
        cleaned, record = cut_loops(matched, feed=feed, stops=[(38, -45)])
        self.assertEqual((record["found"], len(record["allowed"]), record["refused"], record["cut"]), (1, 1, [], 0))


class LoopRepairTests(unittest.TestCase):
    """The matcher folds alone where the feed drives a loop the graph does not have (crops 02, 05, 08 of
    fold-crops-13): the feed's loop is taken."""

    def test_an_overshoot_past_the_apex_is_not_taken_as_the_join(self):
        # Deivių st. (bus 52) and Fabriko st. (bus 51): east along the street, the feed loops round (150, -80) and comes
        # back west along the same street; the match runs 6 m past its last node and straight back.
        from harness.transit_match import mid_route_folds, repair_reversals
        feed = [(-300, 0), (0, 0), (150, 0), (150, -80), (120, -80), (120, 1.5), (-300, 1.5)]
        matched = [(-300, 0), (0, 0), (100, 0), (106, 0), (100, 1.2), (0, 1.2), (-300, 1.2)]
        self.assertTrue(mid_route_folds(matched))
        path, stretches = repair_reversals(matched, feed)
        self.assertEqual(mid_route_folds(path), [])
        self.assertEqual(len(stretches), 1)
        self.assertTrue(any(abs(x - 150) < 0.5 and y < -40 for x, y in path))  # the loop's far side

    def test_a_way_back_along_the_feeds_way_out_finds_the_feeds_way_back(self):
        # Įtraukties centras (bus 122): north up the street, the feed goes on 60 m to a turning loop and back down the
        # street 1.9 m to the side; the match turns back short of it, nearer the feed's way out than its way back.
        from harness.transit_match import mid_route_folds, progress_along, repair_reversals
        feed = [(0, -300), (0, 100), (-30, 130), (-60, 100), (-30, 70), (1.9, 60), (1.9, -300)]
        matched = [(0, -300), (0, 0), (0, 40), (0.4, 30)] + [(0.4, y) for y in range(10, -301, -20)]
        along, _ = progress_along(matched, LineString(feed))
        self.assertGreater(along[5], 400)  # the way back lies on the feed's way back, not its way out
        path, stretches = repair_reversals(matched, feed)
        self.assertEqual(mid_route_folds(path), [])
        self.assertTrue(any(abs(x + 60) < 0.5 for x, _ in path))


class OwedTurnTests(unittest.TestCase):
    def test_a_fold_at_a_node_the_feed_turns_at_is_owed_and_takes_the_feed_past_the_jog(self):
        # Bus 125 (crop 04): the match comes up the other carriageway, hooks back 4 m to the node, leaves east, jogs
        # 14 m off and rejoins. The feed turns 79 degrees at the node itself.
        from harness.transit_match import mid_route_folds, owed_and_spurs
        feed = [(0, -300), (0, 0), (300, 60)]
        matched = [(3.5, -300), (3.5, -1), (0, -3), (20, 1), (30, -8), (45, 4), (60, 12), (300, 60)]
        self.assertTrue(mid_route_folds(matched))
        path, owed, spurs, stretches = owed_and_spurs(matched, feed)
        self.assertEqual(mid_route_folds(path), [])
        self.assertEqual((len(owed), spurs), (1, []))
        x, y, matched_deg, feed_deg, feed_off = owed[0]
        self.assertGreater(matched_deg, 150)
        self.assertAlmostEqual(feed_deg, 79, delta=3)
        self.assertNotIn((30, -8), path)  # joined past the jog, not onto it

    def test_a_stop_by_the_apex_or_a_straight_feed_is_not_owed(self):
        from harness.transit_match import owed_and_spurs
        feed = [(0, -300), (0, 0), (300, 60)]
        matched = [(3.5, -300), (3.5, -1), (0, -3), (20, 1), (60, 12), (300, 60)]
        self.assertEqual(owed_and_spurs(matched, feed, stops=[(5, 5)])[1], [])
        straight = [(0, -300), (0, 300)]
        self.assertEqual(owed_and_spurs([(0, -300), (0, 0), (0.5, -8), (2, 300)], straight)[1], [])


class SpurTurnTests(unittest.TestCase):
    def test_a_feed_that_goes_up_a_spur_and_turns_at_the_pole_takes_the_feeds_line(self):
        # Balsių mokykla (crop 01): the match turns back at its last node; the feed goes on 45 m to the stop pole on
        # the same street, turns on the spot, and comes back 3 m to the side.
        from harness.transit_match import mid_route_folds, owed_and_spurs, refuse_mid_route_folds
        feed = [(-300, 0), (0, 0), (45, 0), (40, 3), (-300, 3)]
        matched = [(-300, 0), (0, 0), (5, 0), (0, 2.5), (-300, 2.5)]
        path, owed, spurs, stretches = owed_and_spurs(matched, feed, stops=[(46, 1)], stop_names=["Balsių mokykla"])
        self.assertEqual(owed, [])
        self.assertEqual(len(spurs), 1)
        x, y, past, stop, legs = spurs[0]
        self.assertAlmostEqual(legs, 3, delta=0.5)
        self.assertAlmostEqual(past, 40, delta=6)
        self.assertEqual(stop, "Balsių mokykla")
        self.assertTrue(any(x > 40 for x, _ in path))
        folds_left = [path[i] for i in mid_route_folds(path)]
        self.assertTrue(folds_left and all(math.dist(f, (x, y)) <= 5 for f in folds_left))
        # The gate excuses the spur's fold and prints it; a fold the matcher makes alone is still refused.
        lon, lat = FRAME.back((x, y))
        record = dict(mid_route_folds=[[lon, lat]], spur_turns=[[lon, lat, past, stop, legs]], owed_turns=[])
        printed = []
        refuse_mid_route_folds({"vilnius_bus_65_b-a": record}, "k", log=printed.append)
        self.assertTrue(any("spur turn on the spot" in p and "Balsių mokykla" in p and "legs 3.0 m apart" in p
                            for p in printed))
        alone = dict(mid_route_folds=[list(FRAME.back((500, 500)))])
        with self.assertRaises(ValueError):
            refuse_mid_route_folds({"vilnius_bus_65_b-a": record, "vilnius_bus_52_b-a": alone}, "k", log=printed.append)

    def test_a_loop_is_not_a_spur(self):
        from harness.transit_match import owed_and_spurs
        # The feed's way back runs 20 m from its way out: a loop, which must be driven (repair), not a spur.
        feed = [(-300, 0), (0, 0), (45, 0), (45, 20), (40, 20), (0, 20), (-300, 20)]
        matched = [(-300, 0), (0, 0), (5, 0), (0, 2.5), (-300, 2.5)]
        self.assertEqual(owed_and_spurs(matched, feed)[2], [])
