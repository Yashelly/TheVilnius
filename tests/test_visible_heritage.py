import copy
import json
from pathlib import Path
import tempfile
import unittest

from harness.visible_heritage import apply, footprint_digest


class VisibleHeritageTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.catalog = Path(cache.name) / "heritage.json"
        footprint = {
            "type": "Polygon",
            "coordinates": [[[25.1, 54.6], [25.101, 54.6], [25.101, 54.601],
                             [25.1, 54.601], [25.1, 54.6]]],
        }
        self.fixture = {
            "id": "test-block",
            "geometry": footprint,
            "properties": {"height_m": 12.8, "height_status": "Synthetic",
                           "fabric": {"family": "hall", "roof": "gabled"}},
        }
        self.scene = {"buildings": {"features": [self.fixture]}}
        self.plan = {"finish": "felt", "color": "#666c72", "runs": [],
                     "source": {"url": "https://example.com/ortho"}}
        self.record = {
            "window": "owner",
            "footprint_sha256": footprint_digest(footprint),
            "height": {"height_m": 7.4, "height_status": "Derived",
                       "height_source": "https://example.com/source", "height_method": "Mesh height"},
            "roof": {"form": "flat", "plan": self.plan},
        }
        self.catalog.write_text(json.dumps({"schema": 1, "buildings": {"test-block": self.record}}))

    def test_owner_application_is_idempotent(self):
        before = copy.deepcopy(self.scene)
        self.assertFalse(any(apply(self.scene, self.catalog, window="neighbor").values()))
        self.assertEqual(self.scene, before)

        self.assertEqual(apply(self.scene, self.catalog, window="owner"), {
            "heights": ["test-block"], "roof_plans": ["test-block"], "models": [],
        })
        props = self.fixture["properties"]
        self.assertEqual(props["height_m"], 7.4)
        self.assertEqual(props["fabric"]["roof"], "flat")
        self.assertEqual(props["roof_plan"], self.plan)
        self.assertEqual(self.fixture["geometry"], before["buildings"]["features"][0]["geometry"])
        after = copy.deepcopy(self.scene)
        self.assertFalse(any(apply(self.scene, self.catalog, window="owner").values()))
        self.assertEqual(self.scene, after)

    def test_catalog_rejects_stale_geometry_without_changing_scene(self):
        self.fixture["geometry"]["coordinates"][0][1][0] += .0001
        before = copy.deepcopy(self.scene)
        with self.assertRaisesRegex(ValueError, "Heritage footprint changed"):
            apply(self.scene, self.catalog, window="owner")
        self.assertEqual(self.scene, before)

    def test_different_authoritative_height_is_preserved(self):
        self.fixture["properties"].update(height_m=9.6, height_status="Observed")
        before = copy.deepcopy(self.scene)
        with self.assertRaisesRegex(ValueError, "A different source already supplies the height"):
            apply(self.scene, self.catalog, window="owner")
        self.assertEqual(self.scene, before)
