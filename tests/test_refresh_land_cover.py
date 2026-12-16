import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from harness.context import write_json
from harness.refresh_land_cover import refresh
from harness.street_atlas import store


class RefreshTests(unittest.TestCase):
    def test_standalone_preflight_without_missing_relations_does_not_read_country_file(self):
        from harness.context import BuildContext
        from harness.refresh_land_cover import prepare_context_fallback
        with tempfile.TemporaryDirectory() as cache:
            context = BuildContext({'bbox': [0, 0, 1, 1]}, cache, True)
            with patch('harness.land_cover._cover_polygons', return_value=iter([])):
                self.assertEqual(prepare_context_fallback(context), set())
            self.assertEqual(context.records, {})

    def test_external_city_does_not_implicitly_use_vilnius_extract(self):
        from harness.context import BuildContext
        from harness.refresh_land_cover import standalone_relation_source
        with tempfile.TemporaryDirectory() as cache:
            context = BuildContext({'bbox': [10, 10, 11, 11], '_directory': cache}, cache, True)
            self.assertIsNone(standalone_relation_source(context))

    def test_preserves_snapshot_layers_overlays_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as cache:
            path = Path(folder)
            overlay = {'id': 'courtyard-hole', 'properties': {'parcelCover': 'sand', 'cover': 'lawn'},
                       'geometry': {'type': 'Polygon', 'coordinates': []}}
            scene = {'bbox': [0, 0, 1, 1], 'buildings': {'features': []}, 'geography': {'features': []},
                     'land_cover': {'type': 'FeatureCollection', 'features': [overlay]},
                     'metrics': {'land_cover': {'old': True}, 'geography': {'keep': True}}, 'sources': [],
                     'terrain': {'sentinel': 123}}
            stored = store(path, 'detail-demo', scene)
            receipt = store(path, 'sources-demo', {'scene_sha256': stored['sha256'], 'inputs': []})
            atlas = {'version': 2, 'kind': 'street-atlas', 'other': {'keep': True}, 'details': [
                {'id': 'demo', 'title': 'Demo', 'bbox': scene['bbox'], 'scene': stored['file'],
                 'sha256': stored['sha256'], 'sources': receipt}]}
            write_json(path / 'scene.json', atlas)
            def calculate(context, buildings, geography):
                return {'type': 'FeatureCollection', 'features': [{'id': 'park', 'properties': {'cover': 'meadow'}}]}, {'new': True}
            with patch('harness.refresh_land_cover.build_land_cover', side_effect=calculate):
                result = refresh(path, cache)
                self.assertEqual(result['changed'], ['demo'])
                manifest = json.loads((path / 'scene.json').read_text())
                detail = manifest['details'][0]
                actual = json.loads((path / detail['scene']).read_text())
                self.assertEqual(actual['terrain'], scene['terrain'])
                self.assertEqual(actual['metrics']['geography'], scene['metrics']['geography'])
                self.assertEqual(actual['land_cover']['features'][-1], overlay)
                self.assertEqual(json.loads((path / detail['sources']['file']).read_text())['scene_sha256'], detail['sha256'])
                self.assertEqual(refresh(path, cache)['unchanged'], ['demo'])
                self.assertEqual(json.loads((path / 'scene.json').read_text()), manifest)
