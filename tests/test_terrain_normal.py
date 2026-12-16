import base64
import unittest

import numpy as np

from harness.geography_lidar import PROJECT, _detail_height, _detail_normal


class TerrainNormal(unittest.TestCase):
    def test_slope_encodes_world_components(self):
        bbox = [25.289, 54.686, 25.291, 54.688]
        x, y = PROJECT.transform([bbox[0], bbox[2]], [bbox[1], bbox[3]])
        xs = np.arange(np.floor(min(x) / 2) * 2 - 20, np.ceil(max(x) / 2) * 2 + 20, 2)
        ys = np.arange(np.floor(min(y) / 2) * 2 - 20, np.ceil(max(y) / 2) * 2 + 20, 2)
        ground = np.broadcast_to((xs - xs[0]) * .5, (len(ys), len(xs))).copy()
        data = dict(west_east=xs, north_south=ys, ground=ground, gaps=np.zeros_like(ground))
        patch = _detail_normal(data, bbox, dict(bbox=bbox, width=16, height=16, fade_m=10),
                               dict(headerDates=['2019-06-10']))
        values = np.frombuffer(base64.b64decode(patch['rg8']), np.uint8).reshape(16, 16, 2)
        self.assertEqual(len(base64.b64decode(patch['rg8'])), 16 * 16 * 2)
        self.assertLess(float(values[8, 8, 0]), 80)  # ground rises east; normal points west
        self.assertAlmostEqual(int(values[8, 8, 1]), 128, delta=3)
        self.assertEqual(patch['within10mOfGroundReturn'], 1.0)
        heights = _detail_height(data, dict(bbox=bbox, width=16, height=16, fade_m=10),
                                 dict(headerDates=['2019-06-10']))
        samples = np.frombuffer(base64.b64decode(heights['heights_i16le']), dtype='<i2').reshape(16, 16)
        self.assertGreater(samples[8, -1], samples[8, 0])
        self.assertAlmostEqual(float(samples.min()) / 100 + heights['origin_m'], float(ground.min()), delta=15)


if __name__ == '__main__':
    unittest.main()
