import unittest
from types import SimpleNamespace

from shapely.geometry import box, mapping

from harness.building_fabric import assign_fabric, family_for
from harness.context import ROOT


class BuildingFabricTests(unittest.TestCase):
    def test_build_keeps_recorded_roof_and_excludes_reviewed_target(self):
        def feature(key, roof):
            return dict(id=key, geometry=mapping(box(25.2761, 54.7010, 25.2762, 54.7011)),
                        properties=dict(height_m=6.4, footprint_area_m2=72, roof_shape=roof))

        features = [feature("mapped", "flat"), feature("estimate", None), feature("reviewed", None)]
        config = {"id": "snipiskes", "building_fabric_file": "vilnius-building-fabric.json"}
        ctx = SimpleNamespace(config=config, reference=lambda name: ROOT / "configs" / name)
        counts = assign_fabric(ctx, {"features": features}, [{"target": "reviewed"}])
        mapped, estimated, reviewed = (f["properties"] for f in features)
        self.assertEqual(counts, {"timber": 2})
        self.assertEqual(mapped["fabric"]["roof"], "flat")
        self.assertEqual(estimated["fabric"]["roof"], "gabled")
        self.assertIsNone(estimated["roof_shape"])
        self.assertNotIn("fabric", reviewed)

    def test_use_and_scale_refine_district_family(self):
        self.assertEqual(family_for("estate", "apartments", 16, 750), "panel")
        self.assertEqual(family_for("estate", "garages", 4, 750), "service")
        self.assertEqual(family_for("historic", "carport", 3, 16), "canopy")
        self.assertEqual(family_for("market", "warehouse", 9, 650), "hall")

    def test_homes_in_an_office_quarter_are_not_curtain_walls(self):
        self.assertEqual(family_for("office", "apartments", 74, 540), "plaster")
        self.assertEqual(family_for("office", "dormitory", 51, 600), "plaster")
        self.assertEqual(family_for("office", "yes", 57, 800), "office")
        self.assertEqual(family_for("mixed", "hotel", 57.6, 1976), "office")
        self.assertEqual(family_for("historic", "hotel", 12, 900), "plaster")
        self.assertEqual(family_for("office", "apartments", 9, 300), "brick")  # small homes keep the district fallback
