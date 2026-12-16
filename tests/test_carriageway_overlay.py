"""Road overlay checks at the westbound Trakų Vokė fork."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from harness.carriageway_gate import carriageway_gate


class CarriagewayOverlay(unittest.TestCase):
    def measure(self, remove=()):
        sample = json.loads((Path(__file__).parent / 'fixtures/voke-junction.json').read_bytes())
        with TemporaryDirectory() as work:
            folder = Path(work)
            column, row = sample['cell']
            (folder/'scene.json').write_text(json.dumps(dict(origin=sample['origin'],
                tiles=[dict(column=column, row=row, file='tile.json')])))
            roads = [f for f in sample['roads'] if f['id'] not in remove]
            (folder/'tile.json').write_text(json.dumps(dict(geography=roads)))
            (folder/'transit-match-test.json').write_text(json.dumps(
                dict(shapes={'westbound': dict(geometry=sample['route'])})))
            return carriageway_gate(folder, folder)

    def test_exact_fork_stays_covered(self):
        self.assertEqual(self.measure()['leaves_with_gaps'], 0)

    def test_removing_both_branches_still_fails(self):
        result = self.measure(['osm-way-440441418-road-0','osm-way-1137246516-road-0','osm-way-440465418-road-0'])
        self.assertEqual(result['failing'], ['-19,17'])
        self.assertGreater(result['leaves']['-19,17']['transit_m'], 75)
