import json
from pathlib import Path
import tempfile
import unittest
import subprocess
import sys

from harness.scene_tiles import Frame
from harness.terrain_audit import audit


class TerrainAudit(unittest.TestCase):
    def test_detects_neighbour_mismatch(self):
        frame = Frame([25, 54], 500)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            tiles = []
            for col, height in ((0, 100), (1, 103)):
                west, north = frame.unproject(col * 500, 0)
                east, south = frame.unproject((col + 1) * 500, 500)
                terrain = dict(bbox=[west, south, east, north], columns=2, rows=2, elevations=[height] * 4)
                name = f'tile-{col}.json'
                (path / name).write_text(json.dumps(dict(terrain=terrain)))
                tiles.append(dict(column=col, row=0, file=name))
            (path / 'scene.json').write_text(json.dumps(dict(origin=[25,54], tile_size_m=500, tiles=tiles)))
            result = audit(path, spacing=100)
            self.assertEqual(result['adjacent_pairs'], 1)
            self.assertEqual(result['seam_samples'], 6)
            self.assertEqual(result['tile_seam_over_1cm'], 6)
            self.assertAlmostEqual(result['max_tile_seam_m'], 3)
            run = subprocess.run([sys.executable, '-m', 'harness.terrain_audit', str(path)],
                                 capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)


if __name__ == '__main__':
    unittest.main()
