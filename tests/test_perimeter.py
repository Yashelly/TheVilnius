import unittest

from shapely.geometry import Polygon

from harness.architecture import Model
from harness.landmark_perimeter import glazed_highrise, panel_point_block, perimeter_bays


class PerimeterTests(unittest.TestCase):
    def setUp(self):
        params = dict(wall="#ddccaa", roof="#334455", trim="#efeeee", bay_m=3.5,
                      glass="#456775", lights=3, mullion="#544342", balcony="#ffcc66",
                      end_wall="#666666", shade="#464646", panes=["#224466", "#446677"],
                      rail="#dddddd", podium_rows=2, infill="#cc9966")
        self.frame = dict(ring=[(-12,-8),(12,-8),(12,8),(-12,8),(-12,-8)],
                          height=36, floors=12, params=params)

    def test_roof_follows_site_in_either_direction(self):
        for recipe in (glazed_highrise, panel_point_block, perimeter_bays):
            for direction in (1, -1):
                m = Model()
                recipe(m, dict(self.frame, ring=self.frame["ring"][::direction]))
                roof, = [p for p in m.parts if p["color"] == "#334455"]
                faces = [[roof["vertices"][i] for i in f] for f in roof["faces"]]
                self.assertAlmostEqual(sum(Polygon([(x,z) for x,y,z in f]).area for f in faces
                                           if all(y == 36 for x,y,z in f)), 384)
                self.assertLess(len(roof["vertices"]), 50)
                if recipe == panel_point_block:
                    self.assertEqual([p["color"] for p in m.parts if p.get("illumination") == "window"],
                                     [self.frame["params"]["glass"]])
                    self.assertEqual(sum(p["color"] == "#ffcc66" for p in m.parts), 66)

    def test_clinic_entrance_and_invalid_plans(self):
        m = Model()
        perimeter_bays(m, dict(self.frame, anchors={"entrance": [0,8]}))
        self.assertIn("#cc9966", {p["color"] for p in m.parts})
        for change in (dict(courtyards=[[]]), dict(floors=0), dict(height=10)):
            with self.assertRaises(ValueError):
                perimeter_bays(Model(), dict(self.frame, **change))
