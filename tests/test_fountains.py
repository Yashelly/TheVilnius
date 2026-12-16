import json
import tempfile
import unittest
from pathlib import Path

from harness.context import ROOT, area
from harness.fountains import catalog_features, compile_fountains, load_catalog


class FountainTests(unittest.TestCase):
    def setUp(self):
        self.catalog = {"version": 1, "osm_snapshot": "2026-12-04", "scenario_date": "2026-06-04", "fountains": [
            {"id": "basin-1", "name": "Mapped Basin", "geometry": {
                "type": "Polygon", "coordinates": [[[25.0, 54.0], [25.01, 54.0],
                    [25.01, 54.01], [25.0, 54.01], [25.0, 54.0]]]},
             "family": "basin_fountain", "water_pattern": "central_jet", "basin_material": "stone",
             "confidence": "mapped", "operational_status": "unverified",
             "attributes": {"observed": "mapped outline"}, "sources": ["https://example.test/1"],
             "review_view": True, "position": [25.003, 54.003]},
            {"id": "point-1", "name": "Point Fountain", "geometry": {
                "type": "Point", "coordinates": [25.02, 54.02]}, "radius_m": 3,
             "family": "fountain_point", "sources": ["https://example.test/2"]},
        ]}

    def test_collection_uses_one_site_feature_and_only_reviewed_views(self):
        features, views = catalog_features(self.catalog)
        self.assertEqual([f["properties"]["structure"] for f in features],
                         ["fountain-basin", "fountain-basin"])
        self.assertEqual(features[0]["id"], "basin-1")
        self.assertEqual(features[1]["properties"]["radius_m"], 3)
        self.assertEqual(features[1]["properties"]["kind"], "fountain")
        self.assertEqual(features[1]["properties"]["source_date"], "2026-12-04")
        self.assertEqual(features[0]["properties"]["operational_status"], "unverified")
        self.assertEqual(len(views), 1)
        self.assertEqual([views[0]["lon"], views[0]["lat"]], [25.003, 54.003])

    def test_scene_clip_keeps_only_intersecting_catalog_entries(self):
        features, views = catalog_features(self.catalog, [24.99, 53.99, 25.015, 54.015])
        self.assertEqual(len(features), 1)
        self.assertEqual(len(views), 1)

    def test_scene_clip_drops_edge_only_polygon_intersection(self):
        edge = {"id": "edge-only", "name": "Outside", "geometry": {
            "type": "Polygon", "coordinates": [[[24.99, 54], [25.0, 54], [25.0, 54.01],
                [24.99, 54.01], [24.99, 54]]]}}
        self.catalog["fountains"].append(edge)
        features, _ = catalog_features(self.catalog, [25.0, 53.99, 25.015, 54.015])
        self.assertNotIn("edge-only", [f["id"] for f in features])

    def test_duplicate_catalog_ids_fail(self):
        self.catalog["fountains"].append(self.catalog["fountains"][0])
        with self.assertRaisesRegex(ValueError, "duplicate fountain id"):
            catalog_features(self.catalog)

    def test_vilnius_catalog_keeps_full_city_coverage_and_reviewed_views(self):
        config = area("vilnius")
        catalog = load_catalog(ROOT / "configs" / config["fountains_file"])
        features, views = catalog_features(catalog)
        detail, _ = catalog_features(catalog, area("pilot")["bbox"])
        self.assertEqual(len(features), len(catalog["fountains"]))
        self.assertEqual(len(views), 5)
        self.assertLess(len(detail), len(features))
        self.assertTrue(any(f["geometry"]["coordinates"][0][0][0] < area("pilot")["bbox"][0]
                            for f in features if f["geometry"]["type"] == "Polygon"))


    def test_compile_adds_collection_views_and_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "catalog.json"
            path.write_text(json.dumps(self.catalog))

            class Context:
                config = {"fountains_file": "catalog.json"}

                @staticmethod
                def reference(_):
                    return path

            scene = {"bbox": [24.99, 53.99, 25.015, 54.015], "metrics": {}}
            compile_fountains(Context(), scene)
            self.assertEqual(scene["fountains"]["scenarioDate"], "2026-06-04")
            self.assertEqual(scene["metrics"]["fountains"]["scene_sites"], 1)
            self.assertEqual(len(scene["fountain_views"]), 1)



if __name__ == "__main__":
    unittest.main()
