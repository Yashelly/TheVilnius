import unittest
from math import hypot

from shapely.geometry import Polygon

from harness.architecture import Model
from harness.landmark_facades import diagonal_office, panel_hotel


class FacadeTests(unittest.TestCase):
    def test_punched_windows_repeat_without_tilting_the_roof(self):
        frame = {"ring": [(0, 0), (37, 0), (37, 37), (0, 37), (0, 0)],
                 "height": 32, "floors": 10, "params": {"lobby_m": 2.4, "bays": 12,
                 "angle_deg": 38, "stone": "#404046", "glass": ["#99aabb"]}}
        model = Model()
        diagonal_office(model, frame)
        pane, = [p for p in model.parts if p["color"] == "#99aabb"]
        self.assertEqual(len(pane["vertices"]), 4 * 12 * 9 * 3 * 4)
        vertices = pane["vertices"]
        for i in range(0, len(vertices), 4):
            a, b, _, d = vertices[i:i+4]
            u, v = [x-y for x, y in zip(b, a)], [x-y for x, y in zip(d, a)]
            self.assertAlmostEqual(sum(x*y for x, y in zip(u, v)), 0, places=3)
            self.assertGreater(abs(u[1]), .4)
            self.assertGreater(hypot(v[0], v[2]), .2)
            self.assertGreater(min(x[1] for x in vertices[i:i+4]), 2.4)
            self.assertLess(max(x[1] for x in vertices[i:i+4]), 32)

    def test_lobby_and_roof_follow_reversed_l_plan(self):
        ring = [(0, 0), (15, 0), (15, 25), (26, 25), (26, 40), (0, 40), (0, 0)]
        frame = {"height": 22.4, "floors": 7, "params": {
            "lobby_m": 3.85, "bay_m": 3.15, "cladding": "#edeef0", "accent": "#cb3e41"}}
        for outline in (ring, ring[::-1]):
            model = Model()
            panel_hotel(model, dict(frame, ring=outline))
            self.assertIn("#cb3e41", {p["color"] for p in model.parts})
            roof, = [p for p in model.parts if p["color"] == "#6c7174"]
            triangle_area = sum(Polygon([(roof["vertices"][i][0], roof["vertices"][i][2])
                                         for i in face]).area for face in roof["faces"])
            self.assertAlmostEqual(triangle_area, Polygon(ring).area)
            self.assertTrue(all(y == 22.4 for x, y, z in roof["vertices"]))

    def test_painted_return_and_open_top(self):
        from harness.landmark_unfinished import unfinished_centre
        ring = [(-19,15),(-17,-14),(4,-17),(5,-15),(16,-17),(19,7),(8,17),(-19,15)]
        frame = {"ring": ring, "params": {"height_m": 21.6, "portrait_m": 6.4}}
        model = Model()
        unfinished_centre(model, frame)
        pane, = [p for p in model.parts if p["color"] == "#f0c495"]
        self.assertTrue(all(x>4 and z<-14 and 0<y<21.6 for x,y,z in pane["vertices"]))
        self.assertTrue(any(p["kind"]=="box" and p["center"][1]>21.6 for p in model.parts))
        self.assertIn("#947453", {p["color"] for p in model.parts})
        frame["params"]["portrait_m"] = 20
        with self.assertRaisesRegex(ValueError, "northern return"):
            unfinished_centre(Model(),frame)
