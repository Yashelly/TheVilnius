import json
from pathlib import Path
import unittest

from shapely.geometry import Point, box

from harness.fountain_inventory import _catalog_row, _family, _inactive, _named_point_duplicates


class FountainInventoryTests(unittest.TestCase):
    def test_excludes_inactive_indoor_and_drinking_fountains(self):
        excluded = [
            {"amenity": "fountain", "disused": "yes"},
            {"amenity": "fountain", "indoor": "yes"},
            {"amenity": "fountain", "construction": "yes"},
            {"amenity": "fountain", "fountain": "drinking"},
            {"amenity": "fountain", "type": "drinking"},
            {"amenity": "fountain", "drinking_water": "yes"},
            {"amenity": "fountain", "disused:amenity": "yes"},
        ]
        for tags in excluded:
            with self.subTest(tags=tags):
                self.assertTrue(_inactive(tags))

    def test_generic_label_is_english_and_original_local_name_is_preserved(self):
        row = _catalog_row("node/123", Point(25, 54), {"amenity": "fountain", "name": "Fontanas"})
        self.assertEqual(row["name"], "Fountain candidate node 123")
        self.assertEqual(row["attributes"]["original_name"], "Fontanas")
        self.assertEqual(row["operational_status"], "unverified")

    def test_maps_observed_recognized_fountain_forms(self):
        self.assertEqual(_family({"fountain": "splash_pad"}, Point(0, 0)), "splash_pad")
        self.assertEqual(_family({"fountain": "waterfall"}, Point(0, 0)), "artificial_waterfall")
        self.assertEqual(_family({"fountain": "nozzle"}, Point(0, 0)), "nozzle")
        self.assertEqual(_family({"artwork_type": "sculpture"}, Point(0, 0)), "sculptural_fountain")
        self.assertEqual(_family({}, box(0, 0, 1, 1)), "mapped_fountain_candidate")

    def test_point_dedup_requires_containment_and_matching_original_name(self):
        polygon = box(0, 0, 2, 2)
        rows = {
            "way/1": (polygon, {"name": "Fountain"}),
            "node/2": (Point(1, 1), {"name": "Fountain"}),
            "node/3": (Point(1, 1), {"name": "Named jet"}),
            "node/4": (Point(3, 3), {"name": "Fountain"}),
            "node/5": (Point(1, 1), {"amenity": "fountain"}),
        }
        self.assertEqual(_named_point_duplicates(rows), {"node/2": ("way/1", "Fountain")})

    def test_vilnius_profile_uses_exact_reviewed_osm_ids(self):
        root = Path(__file__).resolve().parents[1]
        profile = json.loads((root / "configs/vilnius-fountain-profile.json").read_text())
        self.assertEqual(profile["scenario_date"], "2026-06-04")
        self.assertEqual(set(profile["overrides"]), {
            "way/111866534", "way/602249083", "way/455031319",
            "node/2479779508", "way/1495119551", "node/14020257456", "node/1801388021",
        })
        self.assertTrue(all(row["operation_status"] == "unverified" for row in profile["overrides"].values()))
        self.assertEqual({key for key, row in profile["overrides"].items() if row.get("review_view")}, {
            "way/111866534", "way/602249083", "way/455031319", "node/2479779508", "way/1495119551",
        })
        self.assertIn("way/319997719", profile["exclusions"])


if __name__ == "__main__":
    unittest.main()
