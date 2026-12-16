import json
import math
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree as ET

from shapely.geometry import Polygon, shape, box

from harness.architecture import Model
from harness.geography_osm import _clip_feature, build_vectors
from harness.context import ROOT, area
from harness.landmark_vilnius_ozas import vingis_track
from harness.landmark_vilnius_south_churches import intercession, st_stephen
from harness.landmark_vingis import song_stage


class CentralLandmarksTest(unittest.TestCase):
    def test_seam_preserves_only_the_reviewed_span(self):
        points = {"1":(25.26, 54.68), "2":(25.27, 54.68)}
        ways = {i: ET.fromstring(f'<way id="{i}"><nd ref="1"/><nd ref="2"/>'
                                 '<tag k="highway" v="primary"/><tag k="bridge" v="yes"/></way>')
                for i in ("12", "13")}
        context = SimpleNamespace(bbox=[25.265,54.67,25.28,54.69],
                                  config={"atlas_join":{"whole_bridge_ways":["12"]}})
        with patch("harness.geography_osm.area_document", return_value=(points, ways, {}, {i: (ET.Element("node", id=i), {}) for i in points})):
            result, _ = build_vectors(context)
        features = {v["id"]: shape(v["geometry"]) for v in result["features"]}
        self.assertAlmostEqual(features["osm-way-12-bridge-0"].bounds[0], 25.26)
        self.assertAlmostEqual(features["osm-way-13-bridge-0"].bounds[0], 25.265)
        self.assertTrue(_clip_feature(box(2, 2, 3, 3), box(0, 0, 1, 1), True).is_empty)

    def test_four_freestanding_banks_face_the_track(self):
        config = area("vingis-stadium")
        spec = json.loads((ROOT / "configs" / config["architecture_file"]).read_text())[0]
        lon, lat = 25.2300576, 54.68579
        anchors = {k: ((x-lon)*111320*math.cos(math.radians(lat)), (lat-y)*111132)
                   for k, (x, y) in spec["anchors"].items()}
        model = Model()
        vingis_track(model, {"anchors": anchors})
        shafts = [p for p in model.parts if p["kind"] == "cylinder" and p["height"] > 20]
        lamps = [p for p in model.parts if p.get("illumination") == "cool wash" and p["color"] == "#eef5ff"]
        self.assertEqual(len(shafts), 4)
        self.assertEqual(len(lamps), 40)
        lit_meshes = {p["color"] for p in model.parts if p["kind"] == "mesh" and p.get("illumination") == "cool wash"}
        self.assertTrue({"#638155", "#b66550", "#ae634f"} <= lit_meshes)
        self.assertFalse(any("illumination" in p for p in shafts))
        self.assertEqual(len({(p["center"][0] > 0, p["center"][2] > 0) for p in shafts}), 4)
        for pole in shafts:
            x, _, z = pole["center"]
            bank = [p["center"] for p in lamps if math.dist((x, z), p["center"][::2]) < 3]
            self.assertEqual(len(bank), 10)
            self.assertTrue(all(y > 23 and x*(a-x) + z*(b-z) < 0 for a, y, b in bank))
            self.assertGreater(min(math.dist((x, z), anchors[end]) for end in ("north", "south")), 44)

    def test_stage_and_church_silhouettes(self):
        ring = list(Polygon([(-13, -5), (13, -5), (13, 5), (-13, 5)]).exterior.coords)
        for key, recipe in (("vingis-paths", song_stage), ("station-west", st_stephen),
                            ("rasos-west", intercession)):
            config = area(key)
            spec, = json.loads((ROOT / "configs" / config["architecture_file"]).read_text())
            self.assertEqual(spec["recipe"], recipe.__name__)
            heights = config["building_overrides"][spec["target"]]
            model = Model()
            recipe(model, {"ring": ring, "height": heights["height_m"]})
            beams = [p for p in model.parts if p["kind"] == "beam"]
            crown = max(p[key][1] for p in beams for key in ("start", "end"))
            self.assertAlmostEqual(crown, heights.get("top_height_m", heights["height_m"]))
            if recipe is song_stage:
                arch = [p for p in beams if p["radius"] == .79]
                self.assertEqual(len(arch), 36)
                self.assertGreater(arch[17]["end"][1], arch[0]["start"][1]+15)
                for a, b in zip(arch, arch[1:]):
                    self.assertEqual(a["end"], b["start"])
