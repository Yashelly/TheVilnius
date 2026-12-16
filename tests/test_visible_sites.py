import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from shapely.geometry import LineString, Point, Polygon

from harness.architecture import Model
from harness.landmark_construction import FENCE, FENCE_POST
from harness.visible_sites import DEFAULT_CONFIG, _stadium_roof, _worksite_perimeter, apply, load_config


class VisibleSitesTest(unittest.TestCase):
    def setUp(self):
        self.outline = [[25, 54], [25.001, 54], [25.001, 54.001], [25, 54.001], [25, 54]]
        self.scene = dict(bbox=[24.99, 53.99, 25.01, 54.01],
                          buildings={"features": [self.building("host")]}, geography={"features": []})

    def building(self, target):
        return dict(id=target, geometry=dict(type="Polygon", coordinates=[self.outline]),
                    properties=dict(height_m=14, activity={"condition": "under construction"}))

    def write_config(self, **fields):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "sites.json"
        site = dict(targets=["host"], name="Mapped construction site", disposition="model",
                    params={"stage": "foundation"}, evidence="Dated test evidence.",
                    sources=[dict(name="Published stage", url="https://example.com/status")]) | fields
        path.write_text(json.dumps({"sites": [site]}))
        return path

    def test_apply_builds_once_on_the_same_footprint(self):
        config = self.write_config()
        self.assertEqual(apply(self.scene, config)["applied"], ["host"])
        building = self.scene["buildings"]["features"][0]
        self.assertEqual(building["geometry"]["coordinates"], [self.outline])
        self.assertEqual(building["properties"]["height_m"], 1.9)
        self.assertEqual(building["properties"]["buildingLight"], {"profile": "dark"})
        self.assertTrue(self.scene["architecture"][0]["parts"])
        once = deepcopy(self.scene)
        self.assertEqual(apply(self.scene, config)["retained"], ["host"])
        self.assertEqual(self.scene, once)

    def test_explicit_and_existing_protection(self):
        config = self.write_config()
        before = deepcopy(self.scene)
        self.assertEqual(apply(self.scene, config, protected_targets={"host"})["protected"], ["host"])
        self.assertEqual(self.scene, before)
        self.scene["architecture"] = [dict(target="host", evidence="An authored model.", parts=[])]
        before = deepcopy(self.scene)
        self.assertEqual(apply(self.scene, config)["protected"], ["host"])
        self.assertEqual(self.scene, before)

    def test_completion_updates_only_the_matched_host_with_stale_status(self):
        config = self.write_config(disposition="status", condition="complete", properties={"building_type": "retail"})
        host = self.scene["buildings"]["features"][0]
        host["properties"]["activity"]["premises"] = [{"name": "existing premise"}]
        self.scene["buildings"]["features"].append(self.building("other"))
        self.assertEqual(apply(self.scene, config)["corrected"], ["host"])
        self.assertEqual(host["properties"]["activity"]["condition"], "complete")
        self.assertEqual(host["properties"]["activity"]["premises"], [{"name": "existing premise"}])
        self.assertEqual(self.scene["buildings"]["features"][1], self.building("other"))
        self.assertNotIn("architecture", self.scene)
        self.assertEqual(apply(self.scene, config)["retained"], ["host"])

    def test_perimeter_leaves_a_crossing_open(self):
        model = Model()
        polygon = Polygon([(0, 0), (40, 0), (40, 40), (0, 40)])
        road = [(-5, 20), (45, 20)]
        geography = [dict(geometry=dict(type="LineString", coordinates=road),
                          properties=dict(kind="road", width=8))]
        _worksite_perimeter(model, polygon, geography, lambda coords: coords)
        self.assertEqual({p["color"] for p in model.parts}, {FENCE, FENCE_POST})
        for part in model.parts:
            for x, _, z in part["vertices"]:
                self.assertGreaterEqual(LineString(road).distance(Point(x, z)), 5.44)

    def test_stadium_covers_only_part_of_roof_and_preserves_playing_field(self):
        model = Model()
        ring = Polygon([(-75, -100), (75, -100), (75, 100), (-75, 100)],
                       [[(-50, -73), (50, -73), (50, 73), (-50, 73)]])
        params = load_config(DEFAULT_CONFIG)["building-osm-relation-21493267"]["params"]
        height = _stadium_roof(model, ring, params)
        self.assertLess(height, 25)
        deck = next(p for p in model.parts if p["color"] == "#969d9e")
        covered = sum(Polygon([(deck["vertices"][i][0], deck["vertices"][i][2]) for i in tri]).area
                      for tri in deck["faces"])
        self.assertGreater(covered, 0)
        self.assertLess(covered, ring.area * .65)
        field = Polygon(ring.interiors[0])
        for part in model.parts:
            self.assertTrue(all(not field.contains(Point(x, z)) for x, _, z in part["vertices"]))

    def test_curated_targets_are_members_of_the_reviewed_inventory(self):
        base = DEFAULT_CONFIG.parent.parent
        profile = json.loads(DEFAULT_CONFIG.read_text())
        sites = {s["site"]: set(s["members"]) for s in json.loads((base / profile["inventory"]).read_text())["sites"]}
        pilots = {s["target"] for s in json.loads((base / "configs/vilnius-construction-sites.json").read_text())}
        retained = {target for site in profile["sites"] if site["disposition"] == "existing" for target in site["targets"]}
        self.assertEqual(len(sites), 358)
        self.assertTrue(pilots <= retained)
        for row in profile["sites"]:
            self.assertTrue(set(row["targets"]) <= sites[row["site"]])


if __name__ == "__main__":
    unittest.main()
