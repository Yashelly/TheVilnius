from copy import deepcopy
import unittest

from harness.visible_ruins import apply, load_catalog


def footprint(target, **extra):
    return {"id": target, "type": "Feature", "geometry": {
        "type": "Polygon",
        "coordinates": [[[25, 54], [25.00028, 54], [25.00028, 54.00012],
                         [25, 54.00012], [25, 54]]]},
        "properties": {"building_type": "ruins", "height_m": 9.6, "height_status": "Synthetic",
                       "activity": {"condition": "ruined", "date": "2026-03-19", "use": "unknown",
                                    "conditionEvidence": "Mapped lifecycle tag",
                                    "source": "https://www.openstreetmap.org/way/1", "premises": []},
                       **extra}}


def detail(*features):
    return {"bbox": [24.99, 53.99, 25.01, 54.01], "buildings": {"features": list(features)},
            "architecture": []}


class VisibleRuinsTest(unittest.TestCase):
    def test_mapper_preserves_feature_and_builds_bounded_roofless_masonry(self):
        target = footprint("building-osm-way-1")
        scene = detail(target)
        before = deepcopy(target)
        self.assertEqual(apply(scene), {target["id"]: "mapped_ruin"})
        self.assertEqual(target, before)
        model, = scene["architecture"]
        self.assertEqual(model["target"], target["id"])
        self.assertIn("synthetic visual proxy", model["evidence"])
        self.assertTrue(model["parts"])
        vertices = [point for part in model["parts"] for point in part["vertices"]]
        self.assertLess(max(v[1] for v in vertices), 2)
        self.assertLess(max(abs(v[0]) for v in vertices), 10)
        self.assertLess(max(abs(v[2]) for v in vertices), 7)
        apply(scene)
        self.assertEqual(scene["architecture"], [model])

    def test_status_age_premises_architecture_and_roof_prevent_changes(self):
        features = [footprint(x) for x in ("abandoned", "old", "occupied", "landmark", "roof", "resident")]
        features[0]["properties"]["activity"]["condition"] = "abandoned"
        features[1]["properties"]["activity"]["date"] = "2024-01-01"
        features[2]["properties"]["activity"]["premises"] = [{"name": "Business"}]
        features[4]["properties"]["roof_plan"] = {"finish": "tile"}
        features[5]["properties"]["activity"]["use"] = "residential"
        scene = detail(*features)
        landmark = {"target": "landmark", "parts": ["preserved"]}
        scene["architecture"].append(landmark)
        self.assertEqual(apply(scene), {"abandoned": "mapped_only", "old": "mapped_only",
                                       "occupied": "premises", "landmark": "existing_architecture",
                                       "roof": "protected_roof_or_heritage", "resident": "mapped_only"})
        self.assertEqual(scene["architecture"], [landmark])

    def test_dormant_shell_preserves_ordinary_geometry_and_roof(self):
        target = footprint("building-osm-way-2", building_type="yes",
                           fabric={"family": "hall", "roof": "flat"}, buildingLight={"profile": "dark"})
        target["properties"]["activity"].update(condition="abandoned", use="industrial")
        scene = detail(target)
        before = deepcopy(target)
        self.assertEqual(apply(scene), {target["id"]: "dormant"})
        self.assertEqual(target["properties"].pop("vacant_treatment"), "dormant")
        self.assertEqual(target, before)
        self.assertEqual(scene["architecture"], [])
        target["properties"]["activity"]["use"] = "residential"
        self.assertEqual(apply(scene), {target["id"]: "mapped_only"})

    def test_documented_roof_damage_preserves_partial_roof(self):
        target = footprint("building-osm-way-324554690")
        target["properties"]["activity"]["condition"] = "abandoned"
        scene = detail(target)
        catalog = load_catalog()
        self.assertEqual(apply(scene, catalog=catalog), {target["id"]: "roof_damage"})
        model, = scene["architecture"]
        self.assertTrue(any(part["kind"] == "beam" for part in model["parts"]))
        roof = next(part for part in model["parts"] if part["color"] == catalog["sites"][target["id"]]["roof"])
        self.assertGreater(len(roof["faces"]), 2)
        self.assertGreater(len(model["sources"]), 1)


if __name__ == "__main__":
    unittest.main()
