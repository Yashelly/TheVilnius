"""Preserve distinctive silhouettes and check catalogue ownership at the city edge."""

import json
import unittest

from harness.architecture import Model
from harness.context import ROOT, area
from harness.landmark_antaviliai import antaviliai_chapel
from harness.landmark_naujaneriai import kryziokai_manor
from harness.landmark_uzusienis import uzusienis_chapel


class GardenBelt(unittest.TestCase):
    def test_shelter_stays_open_below_the_gable(self):
        ring = [(3.6, -4.2), (4.2, 3.6), (-3.6, 4.2), (-4.2, -3.6)]
        for points in (ring, ring[::-1]):
            model = Model()
            uzusienis_chapel(model, dict(ring=points))
            mesh = [v for part in model.parts for v in part.get("vertices", [])]
            self.assertTrue(all(y < .2 or y > 2.8 for _, y, _ in mesh))
            ridge = {(x, z) for x, y, z in mesh if y > 4}
            self.assertEqual(len(ridge), 2)
            self.assertTrue(all(abs(x) < .5 and abs(z) > 3.8 for x, z in ridge))
            posts = [p for p in model.parts if p["kind"] == "beam" and p["start"][1] < .15]
            self.assertGreaterEqual(len(posts), 6)

    def test_cemetery_chapel_has_one_centered_peak(self):
        model = Model()
        ring = [(3.6, 1.9), (-2.2, 3.4), (-3.6, -1.9), (2.2, -3.4)]
        antaviliai_chapel(model, dict(ring=ring, anchors={"entry": [0, 2.5]}))
        high = [(x, z) for p in model.parts for x, y, z in p.get("vertices", []) if y > 8]
        self.assertEqual(len(high), 4)
        self.assertTrue(all(abs(x) + abs(z) < .01 for x, z in high))

    def test_manor_steps_meet_the_facade_from_below(self):
        model = Model()
        ring = [(4.9, -9.4), (9, 1.8), (5.4, 3.1), (6.5, 6.1), (-4.1, 9.8), (-9.2, -4.4)]
        kryziokai_manor(model, dict(ring=ring, anchors={"show_front": [0, -10]}))
        steps = [p for p in model.parts if p["kind"] == "box" and p["size"][2] == .35]
        self.assertEqual(len(steps), 4)
        for upper, lower in zip(steps, steps[1:]):
            self.assertLess(lower["center"][1], upper["center"][1])
            self.assertLess(lower["center"][2], upper["center"][2])

    def test_each_local_roof_is_owned_once(self):
        folder = ROOT / "configs"
        families = json.loads((folder / "vilnius-garden-belt-building-fabric.json").read_bytes())["areas"]
        city = area("vilnius")["details"]
        seen = set()
        for key in families:
            self.assertEqual(1, city.count(key), key)
            config = area(key)
            self.assertIn("roof_plans_file" if key != "antaviliai-chapel" else "architecture_file", config)
            if path := config.get("roof_plans_file"):
                plans = json.loads((folder / path).read_bytes())["buildings"]
                self.assertFalse(seen.intersection(plans))
                seen.update(plans)
                self.assertTrue(all(key in v["evidence"] for v in plans.values()))
