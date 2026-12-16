"""Near-ground class maps (harness/near_ground.py, docs/NEAR-GROUND.md) on a small synthetic bundle."""
import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from harness.near_ground import Frame, build_near_ground, decode, load_config

ORIGIN = [25.25, 54.70]


def lonlat(frame, x, z):
    return [frame.lon0 + x / frame.mlon, frame.lat0 - z / 111132.0]


def square(frame, x0, z0, x1, z1):
    ring = [lonlat(frame, x, z) for x, z in [(x0, z0), (x1, z0), (x1, z1), (x0, z1), (x0, z0)]]
    return {"type": "Polygon", "coordinates": [ring]}


def make_bundle(root, shadow_scene=False, courtyard_scene=False, runway_id=None):
    frame = Frame(ORIGIN)
    root = Path(root)
    # Orthophoto (2 m pixels over x, z in [-100, 600]): west half bright green (grass), east half mid grey (asphalt).
    # The shadow scene: all grass, a 20 m building at x, z 200-250 with its cast shadow (a dark neutral strip to the
    # west-north-west, as the sun at 120 degrees and 50 degrees would cast it) and an isolated grey patch in the lawn.
    image = np.zeros((350, 350, 3), np.uint8)
    image[:, :175] = (96, 140, 70)
    image[:, 175:] = (95, 97, 100)
    if courtyard_scene:
        # A dense ring of 15 m blocks around a 20 x 20 m courtyard (x, z 220-240) that is dark in the photo.
        image[:] = (96, 140, 70)
        image[160:170, 160:170] = (40, 42, 46)
    if shadow_scene:
        image[:] = (96, 140, 70)
        image[143:175, 128:150] = (66, 68, 70)     # shadow: x 156-200, z 186-250 (pixel = (v + 100) / 2)
        image[50:60, 50:60] = (98, 100, 102)       # isolated grey 20 x 20 m at x, z 0-20
    if runway_id:
        image[:, 248:252] = (240, 240, 235)        # a photographed 8 m white line at x 396-404 on the grey half
    buffer = BytesIO()
    Image.fromarray(image).save(buffer, "WEBP", lossless=True)
    data = buffer.getvalue()
    name = "ground-test.webp"
    (root / name).write_bytes(data)
    imagery = {"source": {"name": "test", "url": "https://example.invalid", "license": "CC BY 4.0", "map_credit": "test"},
               "tiles": [{"file": name, "rect": [-100, -100, 600, 600], "sha256": hashlib.sha256(data).hexdigest()}]}
    base = {"rect": [-1000, -1000, 1000, 1000], "landuse": [], "green": []}
    (root / "base-test.json").write_text(json.dumps(base))
    west, north = lonlat(frame, 0, 0)
    east, south = lonlat(frame, 500, 500)
    tile = {"version": 3, "column": 0, "row": 0, "bbox": [west, south, east, north],
            "buildings": ([{"geometry": square(frame, 200, 200, 250, 250), "properties": {"height_m": 20}}] if shadow_scene
                          else [{"geometry": square(frame, x0, z0, x1, z1), "properties": {"height_m": 15}}
                                for x0, z0, x1, z1 in [(180, 180, 280, 220), (180, 240, 280, 280), (180, 220, 220, 240), (240, 220, 280, 240)]]
                          if courtyard_scene else [{"geometry": square(frame, 400, 400, 450, 450)}]),
            "geography": [],
            "land_cover": [{"id": "vilnius-mowing-1", "order": 1, "properties": {"cover": "lawn"},
                            "geometry": square(frame, 300, 100, 340, 140)}]
                          + ([{"id": runway_id, "order": 0, "properties": {"cover": "asphalt"},
                               "geometry": square(frame, 360, 0, 440, 380)}] if runway_id else [])}
    (root / "tile-0-0.json").write_text(json.dumps(tile))
    manifest = {"version": 3, "origin": ORIGIN, "tile_size_m": 500,
                "base": {"file": "base-test.json", "built": {"date": "2026-12-10"}, "ground_imagery": imagery},
                "tiles": [{"column": 0, "row": 0, "file": "tile-0-0.json", "bbox": tile["bbox"]}]}
    (root / "scene.json").write_text(json.dumps(manifest))
    return frame


class NearGroundTest(unittest.TestCase):
    def test_a_shaded_courtyard_without_sunlit_ground_takes_the_dense_prior(self):
        config, ids = load_config()
        with tempfile.TemporaryDirectory() as directory:
            make_bundle(directory, courtyard_scene=True)
            build_near_ground(directory, log=lambda *_: None)
            out = Path(directory) / "near-ground"
            entry = json.loads((out / "index.json").read_text())["tiles"]["0,0"]
            cls, status, _, _ = decode((out / entry["file"]).read_bytes())
            cell = lambda x, z: (int((z + 2) // 2), int((x + 2) // 2))
            self.assertEqual(int(cls[cell(230, 230)]), ids[config["shadow_priors"]["dense_block"]["class"]])
            self.assertEqual(int(status[cell(230, 230)]), 3)
            self.assertTrue(any(c["fill"] == "prior: dense_block" for c in entry["fill"]["courtyard_list"]))
            # Outside the ring the lawn is still lawn.
            self.assertEqual(int(cls[cell(100, 100)]), ids["lawn"])


    def test_shadows_and_isolated_grey_decide_no_hard_surface(self):
        config, ids = load_config()
        with tempfile.TemporaryDirectory() as directory:
            make_bundle(directory, shadow_scene=True)
            build_near_ground(directory, log=lambda *_: None)
            out = Path(directory) / "near-ground"
            index = json.loads((out / "index.json").read_text())
            entry = index["tiles"]["0,0"]
            cls, status, _, _ = decode((out / entry["file"]).read_bytes())
            cell = lambda x, z: (int((z + 2) // 2), int((x + 2) // 2))
            hard = {ids["asphalt_yard"], ids["concrete"], ids["paving"]}
            for x, z in [(170, 210), (185, 230), (195, 245)]:      # in the cast shadow
                self.assertNotIn(int(cls[cell(x, z)]), hard, (x, z))
            self.assertNotIn(int(cls[cell(10, 10)]), hard)          # the isolated grey patch
            self.assertEqual(entry["shadow"]["derived_paved_in_shadow"], 0)


    def test_classes_status_and_byte_identical_rebuild(self):
        config, ids = load_config()
        with tempfile.TemporaryDirectory() as directory:
            make_bundle(directory)
            build_near_ground(directory, log=lambda *_: None)
            out = Path(directory) / "near-ground"
            first = {p.name: p.read_bytes() for p in sorted(out.iterdir())}
            index = json.loads((out / "index.json").read_text())
            entry = index["tiles"]["0,0"]
            cls, status, tint, head = decode((out / entry["file"]).read_bytes())
            self.assertEqual(head["n"], 252)
            self.assertEqual(head["cell_m"], 2)
            cell = lambda x, z: (int((z + 2) // 2), int((x + 2) // 2))
            # Orthophoto-derived classes (derived) on either half.
            self.assertEqual(cls[cell(100, 300)], ids["lawn"])
            self.assertEqual(status[cell(100, 300)], 2)
            self.assertEqual(cls[cell(400, 300)], ids["asphalt_yard"])
            # A mapped municipal lawn parcel on the grey half wins and is observed.
            self.assertEqual(cls[cell(320, 120)], ids["lawn"])
            self.assertEqual(status[cell(320, 120)], 1)
            # Under a building: reserved, holding the nearest ground class.
            self.assertEqual(status[cell(425, 425)], 0)
            self.assertNotEqual(cls[cell(425, 425)], 0)
            # Tint near 1 where the photo matches the reference closely enough to stay within the encoding.
            self.assertTrue((tint >= 0).all() and tint.shape == (63, 63, 3))
            self.assertIn("orthophoto", index["sources"])
            # Rebuild from the same bundle: the same files, byte for byte.
            build_near_ground(directory, log=lambda *_: None)
            second = {p.name: p.read_bytes() for p in sorted(out.iterdir())}
            self.assertEqual(first, second)

    def test_photographed_airfield_paint_stays_out_of_the_tone(self):
        # The same white line on the same asphalt: on an airfield surface it does not brighten the tone, elsewhere it does.
        def tone(runway_id):
            with tempfile.TemporaryDirectory() as directory:
                make_bundle(directory, runway_id=runway_id)
                build_near_ground(directory, log=lambda *_: None)
                out = Path(directory) / "near-ground"
                entry = json.loads((out / "index.json").read_text())["tiles"]["0,0"]
                _, _, tint, _ = decode((out / entry["file"]).read_bytes())
                row = 200 // 8
                return int(tint[row, (400 + 2) // 8].mean()), int(tint[row, (376 + 2) // 8].mean())
        on_line, beside = tone("airfield-way-1")
        self.assertLessEqual(abs(on_line - beside), 2)
        mapped_line, mapped_beside = tone("osm-way-1-cover")
        self.assertGreater(mapped_line - mapped_beside, 5)

    def test_rejects_a_changed_orthophoto(self):
        with tempfile.TemporaryDirectory() as directory:
            make_bundle(directory)
            path = Path(directory) / "ground-test.webp"
            path.write_bytes(path.read_bytes() + b"x")
            with self.assertRaises(ValueError):
                build_near_ground(directory, log=lambda *_: None)


if __name__ == "__main__":
    unittest.main()
