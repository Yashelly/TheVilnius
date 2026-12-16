"""Exercise the three mapped profiles and shared manor catalogue without GIS access."""
import json
import unittest

from harness.architecture import Model, catalog_entries
from harness.context import ROOT
from harness.landmark_valley import factory_cross_wing, gable_belfry, scalloped_chapel


class ValleyTests(unittest.TestCase):
    def test_shared_manor(self):
        rows = json.loads((ROOT / "configs/vilnius-markuciai-manor-architecture.json").read_bytes())
        self.assertEqual(["markuciai_manor"], [r["recipe"] for r in catalog_entries(rows, "markuciai-manor")])
        self.assertEqual(["markuciai_manor", "scalloped_chapel"],
                         [r["recipe"] for r in catalog_entries(rows, "paupys-markuciai")])

    def test_silhouettes(self):
        for recipe, width, depth, peak in ((gable_belfry, 12, 25, 23.3),
                                           (scalloped_chapel, 7, 8, 12.33),
                                           (factory_cross_wing, 17, 170, 17.22)):
            with self.subTest(recipe=recipe.__name__):
                a, b = width / 2, depth / 2
                frame = dict(id="fixture", height=12.8, ring=[(-a,-b),(a,-b),(a,b),(-a,b)],
                             anchors=dict(west=(-a,-b), east=(a,-b)))
                model = Model()
                recipe(model, frame)
                self.assertLess(len(model.parts), 120)
                self.assertTrue(any(p["kind"] == "mesh" for p in model.parts))
                tips = [p["end"][1] for p in model.parts if p["kind"] == "beam"]
                tips += [p["center"][1] + p["size"][1]/2 for p in model.parts if p["kind"] == "box"]
                self.assertAlmostEqual(max(tips), peak)
                with self.assertRaisesRegex(ValueError, "footprint"):
                    recipe(Model(), dict(frame, ring=[(0,0),(1,0),(0,1)]))
