import json
import tempfile
import unittest
from pathlib import Path

from harness import street_names as sn

TAGS = {"name": "Gedimino prospektas", "name:en": "Gediminas Avenue"}


class RuleTests(unittest.TestCase):
    def test_local_is_the_default_and_keeps_the_source_name(self):
        self.assertEqual(sn.street_name(TAGS), "Gedimino prospektas")
        self.assertEqual(sn.street_name({"name:en": "Only English"}), "Only English")
        self.assertEqual(sn.street_name({"int_name": "Int"}), "Int")
        self.assertIsNone(sn.street_name({}))

    def test_english_prefers_name_en(self):
        self.assertEqual(sn.street_name(TAGS, "en"), "Gediminas Avenue")
        self.assertEqual(sn.street_name({"name": "Local only"}, "en"), "Local only")

    def test_unknown_rule_is_an_error(self):
        with self.assertRaises(ValueError):
            sn.check_rule("fr")
        self.assertEqual(sn.check_rule(None), "local")


class BundleTests(unittest.TestCase):
    def test_apply_rewrites_roads_and_leaves_the_rest(self):
        with tempfile.TemporaryDirectory() as directory:
            road = lambda name, osm: {"properties": {"kind": "road", "name": name, "osmId": osm}}
            tile = {"geography": [road("Gediminas Avenue", 1), road("Same g.", 2), road("Lost", 3),
                                  {"properties": {"kind": "platform", "name": "Stop", "osmId": 1}}]}
            path = Path(directory, "tile-0-0-x.json")
            path.write_text(json.dumps(tile))
            tags = {"1": TAGS, "2": {"name": "Same g."}}
            counts = sn.apply_to_bundle(directory, "local", tags)
            self.assertEqual((counts["changed"], counts["kept"], counts["unknown"]), (1, 1, 1))
            names = [f["properties"]["name"] for f in json.loads(path.read_text())["geography"]]
            self.assertEqual(names, ["Gedimino prospektas", "Same g.", "Lost", "Stop"])


if __name__ == "__main__":
    unittest.main()
