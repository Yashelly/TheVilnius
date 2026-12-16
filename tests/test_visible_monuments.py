import json
import math
import unittest
from pathlib import Path

from shapely.geometry import Point

from harness.scene_tiles import Frame, terrain_weld_sampler
from harness.visible_monuments import DEFAULT_CONFIG, _panel_openings, apply


class VisibleMonumentTests(unittest.TestCase):
    def setUp(self):
        self.wall, self.pipe = json.loads(Path(DEFAULT_CONFIG).read_text())

    def scene(self, bounds, features=()):
        return {
            "bbox": bounds,
            "geography": {"features": list(features)},
            "terrain": {"bbox": bounds, "columns": 2, "rows": 2, "elevations": [103, 104, 96, 95]},
        }

    def test_wall_is_grounded_curved_pierced_and_idempotent(self):
        scene = self.scene([25.2615, 54.69635, 25.26575, 54.7002])
        result, = apply(scene, window=self.wall["window"])
        self.assertEqual([result], apply(scene, window=self.wall["window"]))
        self.assertEqual(len(scene["geography"]["features"]), 1)
        self.assertEqual(len(scene["monument_views"]), 1)
        feature, = scene["geography"]["features"]
        self.assertEqual(feature["geometry"]["coordinates"], result["origin"])
        self.assertEqual(feature["properties"]["osmType"], "way")
        self.assertEqual(result["monument"]["cutout_panels"], 10)
        self.assertGreater(result["monument"]["mapped_length_m"], 60)
        self.assertLess(result["monument"]["mapped_length_m"], 70)
        by_color = {part["color"]: part for part in result["parts"]}
        self.assertIn(self.wall["reveal"], by_color)
        self.assertTrue(all(band["color"] in by_color for band in self.wall["bands"]))
        frame = Frame(result["origin"])
        sample = terrain_weld_sampler(scene["terrain"], None, frame)
        for x, level, z in by_color[self.wall["cap"]]["vertices"]:
            ground = sample(*frame.unproject(x, z)) - sample(*result["origin"])
            self.assertAlmostEqual(level - ground, self.wall["height_m"], delta=.04)
        self.assertLess(sum(len(part["vertices"]) for part in result["parts"]), 20_000)

    def test_cutouts_connect_hands_and_keep_separate_feet(self):
        openings = _panel_openings(63, 50, 5)
        self.assertEqual(len(openings.geoms), 10)
        spacing = (63 - .68) / 50
        first_centre = .34 + .5 * spacing
        self.assertTrue(openings.contains(Point(first_centre, 1.77)))
        self.assertTrue(openings.contains(Point(first_centre + spacing / 2, .79)))
        self.assertFalse(openings.contains(Point(first_centre - .015, .35)))
        self.assertTrue(openings.contains(Point(first_centre - .14, .35)))

    def test_pipe_reuses_mapped_target_and_grounds_both_legs(self):
        origin = [25.2844621, 54.6911997]
        point = {"type": "Feature", "id": self.pipe["target"],
                 "geometry": {"type": "Point", "coordinates": origin}, "properties": {"kind": "memorial"}}
        scene = self.scene([25.284, 54.69095, 25.285, 54.6915], [point])
        scene["architecture"] = [{"target": self.pipe["target"], "parts": []}, {"target": "unrelated"}]
        scene["monument_views"] = [{"id": self.pipe["id"]}, {"id": "unrelated"}]
        result, = apply(scene, window="pilot")
        self.assertEqual(scene["geography"]["features"], [point])
        self.assertEqual([a["target"] for a in scene["architecture"]], ["unrelated", self.pipe["target"]])
        self.assertEqual([v["id"] for v in scene["monument_views"]], ["unrelated", self.pipe["id"]])
        self.assertEqual(result["origin"], origin)
        frame = Frame(origin)
        sample = terrain_weld_sampler(scene["terrain"], None, frame)
        datum = sample(*origin)
        footprint = [frame.project(*p) for p in result["monument"]["support_locations"]]
        vertices = [v for part in result["parts"] for v in part["vertices"]]
        for ground, (x, z) in zip(result["monument"]["support_elevations_m"], footprint):
            y = min(v[1] for v in vertices if math.hypot(v[0] - x, v[2] - z) < .75)
            self.assertAlmostEqual(y + datum, ground - .25, places=3)
        self.assertGreater(footprint[0][1], footprint[1][1])
        self.assertGreater(max(v[1] for v in vertices) + datum - min(result["monument"]["support_elevations_m"]), 13.8)
        self.assertTrue(all(part["kind"] == "mesh" for part in result["parts"]))
        self.assertIn(self.pipe["joint"], {part["color"] for part in result["parts"]})

    def test_unrelated_window_is_unchanged(self):
        scene = self.scene([25.1, 54.65, 25.12, 54.67])
        self.assertEqual(apply(scene, window="neighbor"), [])
        self.assertNotIn("architecture", scene)
