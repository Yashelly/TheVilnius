import json
from types import SimpleNamespace
import unittest

from harness.vilnius_lawns import municipal_lawns


class MowingAreaTest(unittest.TestCase):
    def context(self, ids):
        legend = {"field1": "TIPAS", "field2": "ZONA", "uniqueValueInfos": [
            {"value": "18,1", "label": "Veja"}, {"value": "18,9", "label": "Pieva (1-2 kartai)"}]}
        rows = [{"geometry": {"type": "Polygon", "coordinates": [[[25, 54], [25.1, 54], [25, 54.1], [25, 54]]]},
                 "properties": {"OBJECTID": i, "TIPAS": 18, "ZONA": zone}} for i, zone in [(2, 9), (1, 1)]]
        def fetch(key, url):
            if key.endswith("legend.json"):
                value = {"drawingInfo": {"renderer": legend}}
            elif key.endswith("ids.json"):
                value = {"objectIds": ids}
            else:
                value = {"features": rows}
            return SimpleNamespace(read_text=lambda: json.dumps(value))
        return SimpleNamespace(bbox=(25, 54, 25.1, 54.1), fetch=fetch)

    def test_paired_legend_and_stable_order(self):
        features = municipal_lawns(self.context([2, 1]))
        self.assertEqual(["vilnius-mowing-1", "vilnius-mowing-2"], [f["id"] for f in features])
        self.assertEqual(["lawn", "meadow"], [f["properties"]["cover"] for f in features])

    def test_incomplete_geometry_page(self):
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            municipal_lawns(self.context([1, 2, 3]))
