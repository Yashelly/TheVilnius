import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from shapely.geometry import box, mapping

from harness.context import write_bytes
from harness.street_atlas import district_regions


class AtlasSources(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def regions(self, properties, **source):
        path = self.root / "districts.geojson"
        features = [dict(type="Feature", properties=p, geometry=mapping(box(0, 0, 1, 1))) for p in properties]
        path.write_text(json.dumps(dict(type="FeatureCollection", features=features)))
        return district_regions(path, source)

    def test_existing_district_codes_are_preserved(self):
        props = {"NR": "08", "OBJECTID": 3, "SENIUNIJA": "Example"}
        [(district, shape)] = self.regions([props])
        self.assertEqual(district, props)
        self.assertEqual(shape.area, 1)

    def test_alternate_identifier_requires_an_explicit_source_field(self):
        props = {"OBJECTID": 3, "SENIUNIJA": "Example"}
        with self.assertRaisesRegex(ValueError, "NR"):
            self.regions([props])
        [(district, _)] = self.regions([props], id_field="OBJECTID")
        self.assertEqual(district["NR"], 3)
        self.assertEqual(district["SENIUNIJA"], "Example")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.regions([props, props], id_field="OBJECTID")

    def test_rejects_service_error_pages_and_empty_layers(self):
        path = self.root / "districts.geojson"
        path.write_text("<html>Service unavailable</html>")
        with self.assertRaisesRegex(ValueError, "district GeoJSON"):
            district_regions(path, {})
        with self.assertRaisesRegex(ValueError, "Missing district features"):
            self.regions([])

    def test_binary_bundle_write_is_atomic_and_cleans_up_after_failure(self):
        path = self.root / "traffic" / "segment.bin"
        write_bytes(path, b"\x00\xfe")
        with self.assertRaises(TypeError):
            write_bytes(path, "invalid")
        self.assertEqual(path.read_bytes(), b"\x00\xfe")
        write_bytes(path, b"new")
        self.assertEqual(path.read_bytes(), b"new")
        self.assertEqual(list(path.parent.iterdir()), [path])
