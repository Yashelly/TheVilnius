import json
import unittest

from harness.context import ROOT
from harness.geography import inherit_plaza_paving


class PlazaPavingTests(unittest.TestCase):
    def test_partial_walk_preserves_holes_and_distinct_surfaces(self):
        def ring(left, right, height):
            return [[left, 54.68-height], [right, 54.68-height], [right, 54.68+height],
                    [left, 54.68+height], [left, 54.68-height]]

        plaza = {"geometry": {"type": "Polygon", "coordinates": [
                    ring(25.281, 25.289, .001), ring(25.284, 25.286, .0005)]},
                 "properties": {"kind": "plaza", "surface": "paving_stones"}}
        line = {"type": "LineString", "coordinates": [[25.28, 54.68], [25.29, 54.68]]}
        paths = [{"geometry": line, "properties": {"kind": "path", "highway": "footway", **extra}}
                 for extra in [{}, {"surface": "sett"}, {"bridge": True}, {"footway": "crossing"}]]
        inherit_plaza_paving([plaza, *paths])
        spans = paths[0]["properties"]["plazaPavingSpans"]
        self.assertEqual(len(spans), 2)
        for actual, expected in zip(spans[0] + spans[1], [.1, .4, .6, .9]):
            self.assertAlmostEqual(actual, expected, places=4)
        for path in paths[1:]:
            self.assertNotIn("plazaPavingSpans", path["properties"])


    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").is_file(), "Build the pilot to validate paving.")
    def test_pilot_carries_the_square_plan_and_avenue_finishes(self):
        scene = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        config = json.loads((ROOT / "configs/vilnius-paving.json").read_text())
        features = [f["properties"] for f in scene["geography"]["features"]]
        square = next(p for p in features if p.get("osmType") == "relation" and p.get("osmId") == 5361117)
        self.assertEqual(square["pavingFinish"], config["plazas"]["5361117"])
        self.assertEqual({band["material"] for band in square["pavingFinish"]["bands"]},
                         {"grey-granite", "rose-granite"})
        lanes = [p for p in features if p.get("laneFinish") == "light-granite-setts"]
        self.assertEqual({str(p["osmId"]) for p in lanes}, set(config["light_sett_cycle_lane_ways"]))
        self.assertTrue(all(p["surface"] == "sett" and "lane" in p["cycleway"].values() for p in lanes))
        path = next(p for p in features if p.get("osmId") == 536651221)
        self.assertGreater(path["plazaPavingSpans"][0][1], 0.9)
