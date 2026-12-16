import unittest

from harness.architecture import Model
from harness.landmark_halls import air_dome, clock_office, factory_hall


class HallTests(unittest.TestCase):
    def setUp(self):
        palette = dict.fromkeys(("wall", "roof", "glass", "edge", "base", "sky", "accent", "face"), "#ababab")
        self.frame = dict(ring=[(-55,-35),(55,-35),(55,35),(-55,35),(-55,-35)], height=19, floors=5,
                          params=dict(palette, skirt_m=2, fabric=["#f1f1f1","#f2f2f2"],
                                      accent_span=[.01,.31], entrance_span=[.33,.52],
                                      roof_rows=[dict(axis=["start","end"], count=3, width_m=4, rise_m=1, fill=.8)]),
                          anchors=dict(front=[0,35],clock=[55,0],start=[-49,0],end=[49,0]))

    def test_dome_fits_and_reaches_the_stated_peak(self):
        for ring in (self.frame["ring"], self.frame["ring"][::-1]):
            model = Model()
            air_dome(model,dict(self.frame,ring=ring))
            points = [v for part in model.parts for v in part["vertices"]]
            self.assertEqual(max(y for x,y,z in points),19)
            self.assertTrue(all(abs(x)<=55 and abs(z)<=35 for x,y,z in points))

    def test_factory_rejects_roof_row_past_the_site(self):
        model = Model()
        factory_hall(model,self.frame)
        self.assertEqual(max(y for p in model.parts for x,y,z in p.get("vertices",[])),20)
        self.frame["anchors"]["end"]=[95,0]
        with self.assertRaisesRegex(ValueError,"exceeds"):
            factory_hall(Model(),self.frame)

    def test_clock_has_ticks_and_two_hands(self):
        model = Model()
        clock_office(model,self.frame)
        self.assertEqual(sum(p["kind"]=="beam" for p in model.parts),14)
        for recipe in (air_dome,clock_office,factory_hall):
            with self.assertRaises(ValueError):
                recipe(Model(),dict(self.frame,courtyards=[[]]))
