import json
import unittest

from harness.context import ROOT, area
from harness.monuments import compile_monuments


class MonumentTests(unittest.TestCase):
    def setUp(self):
        self.config = area("neighbor")
        self.work = self.config["monuments"][0]
        self.point = {"id": self.work["target"], "geometry": {"type": "Point", "coordinates": [25.29354, 54.68610]},
                      "properties": {"public_art": "sculpture"}}

    def compile(self, *features):
        return compile_monuments(self.config, {"features": list(features)})

    def test_group_reuses_figure_and_keeps_unreviewed_candidate(self):
        other = dict(self.point, id="osm-node-1-memorial-0")
        models, views, counts = self.compile(self.point, other)
        self.assertEqual(counts, {"mapped_points": 2, "modeled_points": 1, "awaiting_review": 1})
        original = models[0]
        self.assertEqual(original["origin"], self.point["geometry"]["coordinates"])
        self.assertEqual(views[0]["id"], self.work["id"])
        self.work["members"].pop()
        reduced = self.compile(self.point)[0][0]
        self.assertEqual((len(original["parts"]) - 1) * 2, (len(reduced["parts"]) - 1) * 3)
        self.assertTrue(original["monument"]["observed"] and original["evidence"])

    def test_missing_target_and_duplicate_fail(self):
        with self.assertRaisesRegex(ValueError, "missing mapped point"):
            self.compile()
        self.config["monuments"].append(self.work)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            self.compile(self.point)

    def test_wall_plaque_requires_nearby_mapped_support(self):
        self.work.update(recipe="wall_plaque", wall_target="building-1", center_m=[0, 1.8, 0], yaw=0)
        with self.assertRaisesRegex(ValueError, "plaque support"):
            compile_monuments(self.config, {"features": [self.point]}, {"features": []})

    def test_deck_model_matches_built_bridge_and_has_both_visible_ends(self):
        path = ROOT / "generated/pilot/scene.json"
        if not path.exists():
            self.skipTest("Build the pilot first.")
        scene = json.loads(path.read_text())
        config = area("pilot")
        models, views, metrics = compile_monuments(config, scene["geography"])
        self.assertEqual(views, scene["monument_views"])
        self.assertEqual(metrics, scene["metrics"]["monuments"])
        self.assertEqual(models, [item for item in scene["architecture"] if "monument" in item])
        spear = next(item for item in models if item.get("monument_deck"))
        levels = [v[1] for part in spear["parts"] for v in part.get("vertices", [])]
        self.assertLess(min(levels), 0)
        self.assertGreater(max(levels), 10)
        spec = next(item for item in config["monuments"] if "deck_outline" in item)
        spec["deck_outline"] = spec["target"]
        with self.assertRaisesRegex(ValueError, "matching bridge deck"):
            compile_monuments(config, scene["geography"])
