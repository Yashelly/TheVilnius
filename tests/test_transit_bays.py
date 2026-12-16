import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "derive-transit-bays.py"
spec = importlib.util.spec_from_file_location("derive_transit_bays", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class TransitBayTests(unittest.TestCase):
    def setUp(self):
        self.transit = {"shapes": {"s": [[0, 0, 0], [1, 0, 100]], "no-terminal": [[0, 0, 0], [1, 0, 30]]},
                        "patterns": [{"shape": "s", "stops": ["a", "b"], "matches": [[0, 0], [90, 0]]}]}
        self.evidence = {"segments": [
            {"shapeId": "s", "fromM": 40, "toM": 80, "drawnWidthM": 13,
             "widthStatus": "observed", "lanes": 4, "streetSpaceClearanceM": 3.4},
            {"shapeId": "s", "fromM": 10, "toM": 35, "drawnWidthM": 14,
             "widthStatus": "derived", "lanes": 4, "streetSpaceClearanceM": 3.4},
            {"shapeId": "s", "fromM": 10, "toM": 35, "drawnWidthM": 20,
             "widthStatus": "estimated", "lanes": 6, "streetSpaceClearanceM": 5},
            {"shapeId": "no-terminal", "fromM": 2, "toM": 28, "drawnWidthM": 20,
             "widthStatus": "observed", "lanes": 6, "streetSpaceClearanceM": 5}]}

    def test_requires_full_width_and_street_space_evidence(self):
        result = module.certified_ranges(self.transit, self.evidence)
        self.assertEqual(result, {"s": [[16.5, 28.5, 12.0], [46.5, 73.5, 12.0]]})

    def test_deterministic_order_and_ignores_unknown_shape(self):
        self.evidence["segments"].append({"shapeId": "missing", "fromM": 1, "toM": 20,
            "drawnWidthM": 30, "widthStatus": "observed", "lanes": 8, "streetSpaceClearanceM": 8})
        self.assertEqual(module.certified_ranges(self.transit, self.evidence),
                         module.certified_ranges(self.transit, self.evidence))

    def test_tiled_lane_count_and_body_clearance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scene.json").write_text(json.dumps({"origin": [0, 0], "tiles": [{"file": "road.json"}]}))
            self.transit["shapes"]["s"][1][0] = 100 / 111320
            road = {"properties": {"osmId": 99, "lanes": 4, "width": 13, "kind": "road", "highway": "secondary"},
                    "geometry": {"type": "LineString", "coordinates": [[-.001, 0], [.002, 0]]}}
            def certify():
                (root / "road.json").write_text(json.dumps({"geography": [road]}))
                return module.certified_ranges(self.transit, module.road_evidence(self.transit, root))
            self.assertEqual(certify(), {"s": [[6.5, 90, 12.0]]})
            # A large numerical width at the wrong place cannot certify the footprint.
            road["geometry"]["coordinates"] = [[-.001, .0002], [.002, .0002]]
            self.assertEqual(certify(), {})
            road["geometry"]["coordinates"] = [[-.001, 0], [.002, 0]]
            road["properties"]["lanes"] = 2
            self.assertEqual(certify(), {})
            road["properties"].update(lanes=4, cycleway={"right": "lane"})
            self.assertEqual(certify(), {})

    def test_digest_is_exact_input_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            transit_path = Path(tmp) / "transit.json"
            evidence_path = Path(tmp) / "evidence.json"
            raw = json.dumps(self.transit, separators=(",", ":")).encode()
            transit_path.write_bytes(raw)
            evidence_path.write_text(json.dumps(self.evidence))
            self.assertEqual(module.derive(transit_path, evidence_path)["transitSha256"], hashlib.sha256(raw).hexdigest())



class QueueGeometryTests(unittest.TestCase):
    def setUp(self):
        self.transit = {"shapes": {"s": [[0, 0, 0], [100, 0, 100]]},
                        "patterns": [{"shape": "s", "matches": [[0, 0], [100, 0]]}]}
        self.road = {"geometry": {"type": "LineString", "coordinates": [[0, 0], [100, 0]]},
                     "properties": {"kind": "road", "highway": "secondary", "width": 6.4,
                                    "lanes": 2, "motorDirections": [True, False]}}

    def slots(self, *extra):
        roads, crossings = [], []
        module.queue_roads([self.road, *extra], lambda p: p, roads, crossings)
        return module.terminal_spaces(self.transit, roads, crossings, lambda p: p)["approaches"].get("0", [])

    def test_loop_uses_only_connected_service_geometry_and_avoids_crossings(self):
        from shapely import LineString, Point
        transit = {"trips": [["a", "1", "bus", None, 0, [0, 0, 100, 100], 1],
                             ["b", "1", "bus", None, 1, [500, 500, 600, 600], 1]],
                   "patterns": [{"shape": "a", "stops": ["A","B"], "matches": [[0,0],[20,0]]},
                                {"shape": "b", "stops": ["C","D"], "matches": [[100,0],[150,0]]}],
                   "shapes": {"a": [[0,0,0],[120,0,120]], "b": [[120,0,0],[270,0,150]]}}
        config = [{"arrival":"B","departure":"C","serviceWays":[10]}]
        roads = [(LineString([(0,0),(270,0)]),3.5,10)]
        derive = lambda: module.terminal_loops(transit, config, roads, [Point(120,0)], lambda v:v[:2])
        link = derive()["0:1"]
        self.assertEqual(link["path"][-1], [220,0,200])
        self.assertTrue(all(abs(m-100) > limit/2+2 for m,limit in link["spaces"]))
        config[0]["serviceWays"] = []
        self.assertEqual(derive(), {})
        config[0]["serviceWays"] = [10]
        transit["shapes"]["b"][0][0] += 1
        self.assertEqual(derive(), {})

    def test_public_approaches_require_direction_and_may_not_supply_stands(self):
        from shapely import LineString
        transit = {"trips": [["a", "1", "bus", None, 0, [0, 0, 100, 100], 1],
                             ["b", "1", "bus", None, 1, [500, 500, 600, 600], 1]],
                   "patterns": [{"shape": "a", "stops": ["A","B"], "matches": [[0,0],[20,0]]},
                                {"shape": "b", "stops": ["C","D"], "matches": [[100,0],[150,0]]}],
                   "shapes": {"a": [[0,0,0],[120,0,120]], "b": [[120,0,0],[270,0,150]]}}
        spec = {"arrival":"B","departure":"C","serviceWays":[10],"accessWays":[11],
                "unnumberedAccess":["Street"],"waitingSection":[[80,0],[160,0]]}
        roads = [(LineString([(60,0),(180,0)]),3.5,10)]
        entry = (LineString([(20,0),(60,0)]),11,None)
        exit_link = (LineString([(180,0),(220,0)]),None,"Street")
        def derive(links):
            return module.terminal_loops(transit, [spec], roads, [], lambda v:v[:2], links)
        loop = derive([entry,exit_link])["0:1"]
        self.assertTrue(all(71 <= m <= 129 for m, _ in loop["spaces"]))
        self.assertEqual(derive([(entry[0].reverse(),11,None),exit_link]), {})
        self.assertEqual(derive([entry,(exit_link[0],None,"Other street")]), {})
        self.assertEqual(derive([entry,(exit_link[0],35,"Street")]), {})
        self.assertEqual(derive([entry]), {})

    def test_siding_must_follow_verified_ways_and_rejoin_downstream(self):
        from shapely import LineString
        points = [[0,0],[30,0],[100,0],[150,0]]
        via = [[30,0],[50,15],[90,15],[100,0]]
        siding = {"ways":[77],"via":via,"waitingSection":via[1:3]}
        roads = [(LineString(via),3.5,77)]
        def paths():
            return list(module.loop_paths(points, {"sidings":[siding]}, roads, lambda p:p))
        self.assertEqual(paths()[1][0], [[0,0],*via,[150,0]])
        siding["ways"] = [78]
        self.assertEqual(len(paths()),1)
        siding["ways"] = [77]
        siding["via"] = via[::-1]
        self.assertEqual(len(paths()),1)
        siding["via"] = [[30,0],[80,8],[100,0]]
        self.assertEqual(len(paths()),1)

    def test_same_direction_and_complete_width_required(self):
        self.assertIn([88, 18, -1.55], self.slots())
        for directions in ([True, True], [False, True], [False, False], None):
            self.road["properties"]["motorDirections"] = directions
            self.assertFalse(any(row[2] < 0 for row in self.slots()))
            if directions == [True, True]:
                self.assertIn([88, 18, 1.55], self.slots())
            if directions == [False, True]:
                self.assertEqual(self.slots(), [])
        self.road["properties"].update(motorDirections=[True, False], width=5.9)
        self.assertFalse(any(row[2] < 0 for row in self.slots()))
        self.road["properties"].update(width=6.4, cycleway={"left": "lane"})
        self.assertEqual(self.slots(), [])

    def test_crossing_rejects_body_end_and_prior_stop_protects_passenger_service(self):
        cross = {"geometry": {"type": "LineString", "coordinates": [[96, -4], [96, 4]]},
                 "properties": {"kind": "crossing"}}
        self.assertFalse(any(row[0] == 88 for row in self.slots(cross)))
        self.assertTrue(self.slots(cross))
        self.transit["patterns"][0]["matches"][0][0] = 81
        self.assertEqual(self.slots(), [])


if __name__ == "__main__":
    unittest.main()
