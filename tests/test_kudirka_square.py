import json
import unittest

from shapely.geometry import Point, shape

from harness.context import ROOT


@unittest.skipUnless((ROOT / "generated/pilot/scene.json").exists(), "Build the pilot first.")
class KudirkaSquareTests(unittest.TestCase):
    def test_surface_and_roofs_at_the_reported_block(self):
        scene = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        buildings = {f["id"]: f for f in scene["buildings"]["features"]}
        garage = "building-grpk-1488fda8-b046-4b35-a17a-bfba7fdc4319"
        self.assertNotIn(garage, buildings)
        self.assertIn(garage, {f["id"] for f in scene["metrics"]["buildings"]["subsurface_footprints"]})
        for kiosk in ("686a6297-e130-460a-b45d-915bcfafd2af", "c5bd29f4-d4d0-40f1-a80c-b60055192841"):
            self.assertIn("building-grpk-" + kiosk, buildings)
        target = "osm-node-283241379-memorial-0"
        model = next(m for m in scene["architecture"] if m["target"] == target)
        location = Point(model["origin"])
        self.assertFalse(any(shape(f["geometry"]).covers(location) for f in buildings.values()))
        self.assertTrue(any(f["properties"]["cover"] == "paving" and shape(f["geometry"]).covers(location)
                            for f in scene["land_cover"]["features"]))
        g9 = buildings["building-grpk-6e23b88e-edd4-4a39-874e-abdd2ea1e6c9"]
        self.assertTrue(any(r["kind"] == "vault" for r in g9["properties"]["roof_plan"]["runs"]))
