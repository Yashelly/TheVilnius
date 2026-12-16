import json
import unittest

from shapely.geometry import LineString, Point, shape

from harness.context import ROOT


class RoadBridgeTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").exists(), "Build the pilot first.")
    def test_both_banks_deck_members_and_steps(self):
        scene = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        features = scene["geography"]["features"]
        by_id = {f["id"]: f for f in features}
        models = {model["target"] for model in scene["architecture"]}
        bridges = {
            "391284473": ({"168255991", "530515767", "1274710885", "1274710887"},
                          {"747130530", "38169084"}),
            "407497120": ({"386060652", "807872956", "807872957"}, {"215799226", "24571624"}),
        }
        for outline, (members, approaches) in bridges.items():
            target = f"osm-way-{outline}-bridge-0"
            self.assertIn(target, models)
            deck = by_id[target]
            axis = deck["properties"]["deck_axis"]
            # The Mindaugas roadway extends 0.28 m past its independently mapped deck edge.
            self.assertTrue(shape(deck["geometry"]).buffer(5e-6).covers(LineString(axis)))
            samples = deck["properties"]["bank_samples"]
            self.assertTrue(all(a != b for a, b in zip(samples, (axis[0], axis[-1]))))
            self.assertTrue(all(shape(deck["geometry"]).disjoint(Point(a)) for a in samples))
            fitted_walks = set()
            join_locations, connected_ids = [], set()
            self.assertEqual({str(f["properties"]["osmId"]) for f in features if
                              f["properties"].get("deck_outline_id") == target}, members)
            for feature in features:
                for side, index in (("start", 0), ("end", -1)):
                    join = feature["properties"].get(f"{side}_deck_join", {})
                    if join.get("target") != target:
                        continue
                    if feature["properties"]["kind"] == "path":
                        self.assertEqual(join["rise_m"], 0.16)
                        self.assertNotIn("width_m", join)
                        if "edge" in join:
                            fitted_walks.add(str(feature["properties"]["osmId"]))
                            for corner in join["edge"]:
                                self.assertLess(shape(deck["geometry"]).boundary.distance(Point(corner)), 1e-8)
                        continue
                    self.assertEqual(feature["properties"]["kind"], "road")
                    self.assertEqual(len(join["edge"]), 2)
                    connected_ids.add(str(feature["properties"]["osmId"]))
                    join_locations.append(feature["geometry"]["coordinates"][index])
                    self.assertEqual(join["width_m"], deck["properties"]["carriageway_width_m"])
            expected = ({"1274710884", "1274710886", "1084592642", "263331385"} if outline == "391284473"
                        else {"807872954", "807872955", "807872958", "807872959"})
            self.assertEqual(fitted_walks, expected)
            self.assertEqual(connected_ids, approaches)
            self.assertCountEqual(join_locations, [axis[0], axis[-1]])

        stairs = [f for f in features if f["properties"].get("deck_stair")]
        self.assertCountEqual([f["properties"]["deck_stair"]["steps"] for f in stairs], [25, 51])
        for feature in stairs:
            stair = feature["properties"]["deck_stair"]
            coords = feature["geometry"]["coordinates"]
            outline = shape(by_id[stair["target"]]["geometry"])
            landing = coords if stair["top_at_start"] else coords[::-1]
            self.assertLess(outline.boundary.distance(Point(landing[stair["landing_end"]])), 1e-8)
            self.assertTrue(outline.covers(Point(coords[0 if stair["top_at_start"] else -1])))
            self.assertFalse(outline.covers(Point(coords[-1 if stair["top_at_start"] else 0])))

        deck = shape(by_id["osm-way-407497120-bridge-0"]["geometry"])
        lamps = [f["properties"] for f in scene["street_lighting"]["features"]
                 if deck.covers(shape(f["geometry"]))]
        self.assertEqual(sum(p["style"] == "pendant" for p in lamps), 8)
        for p in lamps:
            if not p.get("constructionId"):
                self.assertEqual(p["style"], "unresolved-mount")
                self.assertEqual(p["heads"], [])
