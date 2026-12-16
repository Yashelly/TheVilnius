import json
import unittest

from shapely.geometry import Point, box, shape

from harness.cli import validate_scene
from harness.context import ROOT, digest


class PilotSceneTests(unittest.TestCase):
    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").is_file(), "Build the pilot to validate real data.")
    def test_pilot_evidence(self):
        directory = ROOT / "generated/pilot"
        scene = json.loads((directory / "scene.json").read_text())
        manifest = json.loads((directory / "sources.json").read_text())
        self.assertEqual(manifest["scene_sha256"], digest(directory / "scene.json"))
        validate_scene(scene)
        bounds = box(*scene["bbox"])
        features = scene["buildings"]["features"]
        geometries = {item["id"]: shape(item["geometry"]) for item in features}
        self.assertTrue(all(g.is_valid and g.intersects(bounds) for g in geometries.values()))

        for landmark in scene["landmarks"]:
            point = Point(landmark["lon"], landmark["lat"])
            if landmark.get("osm_bridge_way"):
                crossing = [f for f in scene["geography"]["features"]
                            if f["properties"].get("osmId") == int(landmark["osm_bridge_outline"])]
                self.assertTrue(any(shape(f["geometry"]).covers(point) for f in crossing), landmark["name"])
            else:
                host = landmark.get("host_building")
                expected_name = host["name"] if host else landmark["name"]
                matches = [f for f in features if f["properties"]["name"] == expected_name]
                self.assertEqual(len(matches), 1, landmark["name"])
                if host:
                    self.assertEqual(matches[0]["id"], host["id"])
                    self.assertIn(host["id"], {m["target"] for m in scene["architecture"]})
                self.assertTrue(geometries[matches[0]["id"]].covers(point), landmark["name"])
            if "approach" in landmark:
                eye = Point(landmark["approach"]["eye"])
                self.assertFalse(any(footprint.covers(eye) for footprint in geometries.values()))
                paths = [f for f in scene["geography"]["features"] if f["properties"]["kind"] == "path"]
                self.assertTrue(any(shape(f["geometry"]).distance(eye) < 1e-7 for f in paths))
        for item in features:
            p = item["properties"]
            self.assertTrue(p["height_source"] and p["footprint_source"])
            if p.get("roof_shape"):
                self.assertTrue(p.get("roof_source"), item["id"])
        evidence = scene["metrics"]["geography"]
        self.assertGreaterEqual(evidence["landmarkBridgeFeatureCount"], 2)
        self.assertGreaterEqual(evidence["landmarkBridgeApproachCount"], 2)
