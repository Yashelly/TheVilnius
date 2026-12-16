import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from harness.cli import validate_scene
from harness.context import BuildContext, ROOT, area


class HarnessTests(unittest.TestCase):
    def test_offline_snapshot(self):
        config = area("pilot")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample"
            path.write_bytes(b"fixture")
            context = BuildContext(config, directory, offline=True)
            with patch.object(context, "_download", side_effect=AssertionError("Unexpected network access")):
                context.fetch("sample", "https://example.org/source")
                self.assertEqual(context.records["sample"]["bytes"], 7)
                with self.assertRaises(FileNotFoundError):
                    context.fetch("missing", "https://example.org/missing")
                with self.assertRaises(ValueError):
                    context.fetch("sample", "https://example.org/different")
                path.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Checksum differs"):
                    context.fetch("sample", "https://example.org/source")

    def test_scene_contract(self):
        fixture = json.loads((ROOT / "tests/fixtures/scene.json").read_text())
        validate_scene(fixture)
        fixture["terrain"]["elevations"].pop()
        with self.assertRaisesRegex(ValueError, "grid dimensions"):
            validate_scene(fixture)

    def test_configured_areas(self):
        self.assertNotEqual(area("pilot")["bbox"], area("neighbor")["bbox"])
        views = [item["id"] for item in area("pilot")["landmarks"]]
        self.assertEqual(len(views), len(set(views)))
        self.assertLessEqual({"bridge", "europa", "cathedral", "lietuva", "opera", "gediminas",
                              "green-bridge", "mindaugas-bridge"}, set(views))
        streets = [view["id"] for view in area("pilot")["street_views"]]
        self.assertEqual(len(streets), len(set(streets)))
        self.assertLessEqual({"gedimino-street", "konstitucijos-street"}, set(streets))
