import json
import tempfile
import unittest
from pathlib import Path

from harness import opening


class OpeningTest(unittest.TestCase):
    def test_part_top_and_inside(self):
        self.assertEqual(opening.part_top({"kind": "beam", "start": [0, 2, 0], "end": [0, 9, 0]}), 9)
        self.assertEqual(opening.part_top({"kind": "box", "center": [0, 5, 0], "size": [1, 4, 1]}), 7)
        self.assertEqual(opening.part_top({"kind": "mesh", "vertices": [[0, 1, 0], [0, 30, 0]], "faces": []}), 30)
        square = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        self.assertTrue(opening.inside((0, 0), square))
        self.assertFalse(opening.inside((2, 0), square))

    def test_chunk_keys_in_front_of_the_eye(self):
        index = {"chunk_size_m": 2000, "chunks": [
            {"key": "0,0", "bbox": [0, 0, 2000, 2000], "m1": {"file": "a"}, "m2": {"file": "b"}},
            {"key": "4,0", "bbox": [8000, 0, 10000, 2000], "m1": {"file": "a"}, "m2": {"file": "b"}},
            {"key": "-6,0", "bbox": [-12000, 0, -10000, 2000], "m1": {"file": "a"}, "m2": {"file": "b"}}]}
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "massing.json"
            path.write_text(json.dumps(index))
            frame = opening.Frame(25.0, 54.0)
            eye = frame.lonlat(-500, -1000)
            look = frame.lonlat(1000, -1000)  # looking east
            keys = opening.chunk_keys(path, {"camera": {"eye": list(eye), "look_at": list(look)}}, (25.0, 54.0))
        self.assertEqual(keys["m1"], ["0,0"])
        self.assertEqual(keys["m2"], ["0,0", "4,0"])

    def test_greetings_from_the_city_configuration(self):
        config = json.loads((opening.ROOT / "configs" / "vilnius.json").read_text())
        table = opening.greeting_table(config)
        self.assertEqual([g["text"] for g in table["greetings"]], ["Labas rytas", "Laba diena", "Labas vakaras"])
        self.assertEqual(config["opening"]["prefer"][0], "gediminas")


if __name__ == "__main__":
    unittest.main()


class OpeningPackageTest(unittest.TestCase):
    def test_crop_lattice_keeps_the_values_under_the_box(self):
        terrain = {"bbox": [0.0, 0.0, 4.0, 4.0], "columns": 5, "rows": 5, "elevations": list(range(25)),
                   "lattice": {"column": 10, "row": 20, "kind": "city"}}
        cut = opening.crop_lattice(terrain, [1.0, 1.0, 2.0, 2.0])
        self.assertEqual((cut["columns"], cut["rows"]), (2, 2))
        self.assertEqual(cut["bbox"], [1.0, 1.0, 2.0, 2.0])
        # Row 0 is north (lat 4): rows 2-3 (lat 2 and 1), columns 1-2.
        self.assertEqual(cut["elevations"], [11, 12, 16, 17])
        self.assertEqual(cut["lattice"], {"column": 11, "row": 22, "kind": "city"})

    def test_touches_and_sun_side(self):
        self.assertTrue(opening.touches({"type": "Point", "coordinates": [1, 1]}, [0, 0, 2, 2]))
        self.assertFalse(opening.touches({"type": "LineString", "coordinates": [[3, 3], [4, 4]]}, [0, 0, 2, 2]))
        from datetime import datetime, timezone
        # Vilnius at 12:00 UTC in December: the sun stands in the south-south-west.
        az = opening.sun_azimuth(datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc), 54.7, 25.255)
        self.assertTrue(180 < az < 230, az)


class OpeningFrameTest(unittest.TestCase):
    def test_projection_and_reasons(self):
        import numpy as np
        from harness import opening_frame as of
        f, r, u = of.basis(0.0, 0.0)  # looking north (-z), level
        self.assertTrue(np.allclose(f, [0, 0, -1]) and np.allclose(r, [1, 0, 0]) and np.allclose(u, [0, 1, 0]))
        p = of.project(np.array([0.0, 0.0, -100.0]), np.zeros(3), f, r, u, 0.4, 0.6)
        self.assertEqual(p, (0.0, 0.0))
        self.assertIsNone(of.project(np.array([0.0, 0.0, 100.0]), np.zeros(3), f, r, u, 0.4, 0.6))
        good = {"city_share": 0.4, "inside": True, "visible": 1.0, "behind_building": 0.0, "frame_share": 0.3}
        self.assertEqual(of.reasons(good), [])
        bad = {**good, "city_share": 0.1, "inside": False}
        self.assertEqual(len(of.reasons(bad)), 2)
        self.assertGreater(of.quality(good), of.quality(bad))


class RippleShotTest(unittest.TestCase):
    def test_closeup_rules(self):
        from harness import opening_frame as of
        good = {"inside": True, "frame_share": 0.62, "sky_behind": 1.0, "visible": 1.0}
        self.assertEqual(of.closeup_reasons(good), [])
        self.assertEqual(len(of.closeup_reasons({**good, "sky_behind": 0.3, "frame_share": 0.2})), 2)
        lm = {"top": 30.0, "ground": 0.0, "r": 45.0}
        self.assertEqual(of.close_radius(lm), 13.5)  # wide walls do not widen the close-up
        self.assertLess(of.END_CITY_MIN, of.CITY_SHARE_MIN)
