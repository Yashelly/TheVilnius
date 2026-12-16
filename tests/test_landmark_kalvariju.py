import unittest

from harness.architecture import Model
from harness.landmark_kalvariju import RECIPES


def frame(params=None, width=28.0, depth=14.0):
    ring = [[-width / 2, -depth / 2], [width / 2, -depth / 2], [width / 2, depth / 2], [-width / 2, depth / 2],
            [-width / 2, -depth / 2]]
    return dict(ring=ring, id="building-test", height=8, anchors={}, params=params or {})


def heights(parts):
    return [v[1] for part in parts for v in part["vertices"]]


class KalvarijuMarketTest(unittest.TestCase):
    def build(self, name, params=None, **size):
        model = Model()
        RECIPES[name](model, frame(params, **size))
        return model.parts

    def test_pyramid_apex_sits_at_eave_plus_rise(self):
        parts = self.build("kalvariju_pyramids", {"eave_m": 4.0, "rise_m": 3.0}, width=13, depth=13)
        self.assertAlmostEqual(max(heights(parts)), 7.0)

    def test_pyramid_grid_has_one_apex_per_module(self):
        parts = self.build("kalvariju_pyramids", {"cols": 2, "rows": 2, "eave_m": 4.2, "rise_m": 3.4}, width=28, depth=28)
        apexes = {(round(v[0], 3), round(v[2], 3)) for part in parts for v in part["vertices"] if abs(v[1] - 7.6) < 1e-6}
        self.assertEqual(len(apexes), 4)

    def test_glazed_hall_ridge_runs_along_the_long_side(self):
        parts = self.build("kalvariju_glazed_hall", {"eave_m": 4.2, "ridge_m": 5.4}, width=40, depth=10)
        ridge = [v for part in parts for v in part["vertices"] if abs(v[1] - 5.4) < 1e-6]
        self.assertTrue(ridge)
        self.assertTrue(all(abs(v[2]) < 1e-6 for v in ridge))
        colours = {part["color"] for part in parts}
        self.assertIn("#9db0bb", colours)
        self.assertIn("#eef0ef", colours)

    def test_hall_and_kiosks_stay_within_their_heights(self):
        self.assertAlmostEqual(max(heights(self.build("kalvariju_hall", {"eave_m": 5.2, "ridge_m": 8.2}, width=60, depth=18))), 8.2)
        kiosk = self.build("kalvariju_kiosks", {"height_m": 3.0}, width=20, depth=5)
        self.assertAlmostEqual(max(heights(kiosk)), 3.0)
        self.assertGreaterEqual(min(heights(kiosk)), -0.2)


class DramaAuditoriumTest(unittest.TestCase):
    def test_auditorium_has_a_dark_roof_copings_and_rooflights(self):
        from harness.landmark_drama import drama_auditorium
        model = Model()
        drama_auditorium(model, frame(width=70, depth=60))
        colours = {part["color"] for part in model.parts}
        self.assertTrue({"#5b5f62", "#e6e4dc", "#dfe3e2"} <= colours)
        self.assertAlmostEqual(max(heights(model.parts)), 8 + .55)


if __name__ == "__main__":
    unittest.main()
