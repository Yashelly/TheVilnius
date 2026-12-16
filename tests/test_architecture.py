import json
import unittest
from math import dist

from shapely.geometry import Point, Polygon, shape
from shapely.ops import unary_union

from harness.architecture import Model, compile_architecture
from harness.context import ROOT, area


class ArchitectureTests(unittest.TestCase):
    def test_peter_paul_uses_the_same_recipe_and_camera_in_the_city(self):
        river, study = area("neris-riverfront"), area("peter-paul")
        owners = area("vilnius")["details"]
        self.assertIn("neris-riverfront", owners)
        self.assertNotIn("peter-paul", owners)
        self.assertEqual(river["architecture_file"], study["architecture_file"])
        models = json.loads((ROOT / "configs" / river["architecture_file"]).read_bytes())
        church, = [m for m in models if m["target"] == "building-osm-way-88534413"]
        self.assertEqual(church["recipe"], "peter_paul")
        self.assertEqual(len(set(church["osm_building_parts"].values())), 9)
        views = [v for v in river["landmarks"] if v["id"] == "peter-paul-church"]
        self.assertEqual(views, study["landmarks"])

    def test_existing_area_without_recipes(self):
        context = type("Area", (), {"config": area("abieju-tautu-east")})()
        self.assertEqual(compile_architecture(context, {}, {}), [])

    def test_invalid_mesh(self):
        with self.assertRaisesRegex(ValueError, "valid triangles"):
            Model().mesh([[0, 0, 0]], [[0, 1, 2]], "#ffffff")

    def test_stadium_paving_follows_terrain_around_mapped_basin(self):
        from harness.landmark_business_stadium import stadium_square

        basin = [(-5, -8), (5, -8), (5, 8), (-5, 8)]
        model = Model()
        stadium_square(model, {"anchors": {"sw": (-49, 25), "se": (56, 25)}, "ring": basin})
        paving = next(part for part in model.parts if part["color"] == "#c7c3ba")
        tiles = []
        for face in paving["faces"]:
            points = [(paving["vertices"][i][0], paving["vertices"][i][2]) for i in face]
            self.assertLess(max(dist(a, b) for a in points for b in points), 10)
            tiles.append(Polygon(points))
        self.assertTrue(unary_union(tiles).covers(Polygon(basin)))

    @unittest.skipUnless((ROOT / "generated/pilot/scene.json").exists(), "Build the pilot first.")
    def test_real_architecture(self):
        pilot = json.loads((ROOT / "generated/pilot/scene.json").read_text())
        config = area("pilot")
        catalog = json.loads((ROOT / "configs" / config["architecture_file"]).read_text())
        features = {f["id"]: f for layer in ("buildings", "geography") for f in pilot[layer]["features"]}
        models = {item["target"]: item for item in pilot["architecture"] if not item.get("overlay") and not item.get("monument")}
        self.assertEqual(set(models), {item["target"] for item in catalog})
        for item in catalog:
            target = item["target"]
            detail = models[target]
            center = shape(features[target]["geometry"]).centroid
            self.assertLess(center.distance(Point(*detail["origin"])), 1e-8, target)
            self.assertTrue(detail["parts"] and detail["sources"] and detail["evidence"], target)
            for url in detail["sources"]:
                self.assertTrue(url["url"].startswith("https://"))
            if item.get("centerline"):
                self.assertEqual(features[item["centerline"]]["geometry"]["type"], "LineString")
            if item["recipe"] == "europa":
                self.assertEqual(features[target]["properties"]["height_m"], 129)
                mast = [max(part["start"][1], part["end"][1])
                        for part in detail["parts"] if part["kind"] == "beam"]
                self.assertAlmostEqual(max(mast), 153)
            if item["recipe"] == "hotel":
                self.assertEqual(features[target]["properties"]["height_m"], 85.3)
                self.assertEqual(item["osm_building_parts"]["tower"], "47060494")
                roof = [v for part in detail["parts"] if part["kind"] == "mesh"
                        for v in part["vertices"] if v[1] == 85.3]
                self.assertGreater(len(roof), 3)
                self.assertLess(max(v[0] for v in roof) - min(v[0] for v in roof), 70)
        plaza = [f for f in features.values() if f["properties"].get("kind") == "plaza"]
        self.assertTrue(any(f["properties"]["name"] == "Cathedral Square" for f in plaza))
