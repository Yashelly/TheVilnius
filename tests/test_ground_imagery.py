import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from harness.ground_imagery import build_ground_imagery, edge_connected_white, plan, reproject_rows
from harness.scene_tiles import Frame


class GroundImageryTest(unittest.TestCase):
    def test_tiled_municipal_build_uses_same_cache_for_base(self):
        from harness import cli

        args = ["city", "build", "vilnius", "--tiles", "--offline",
                "--cache", "local-cache", "--output", "build-output"]
        with patch("sys.argv", args), patch.object(cli, "build"), \
                patch("harness.scene_tiles.export_command") as export, \
                patch("harness.base_layer.build_base") as base:
            cli.main()
        self.assertEqual(export.call_args.args[0].out, Path("build-output/vilnius-tiles"))
        options = base.call_args.args[0]
        self.assertEqual(options.bundle, export.call_args.args[0].out)
        self.assertEqual((options.city, options.cache, options.offline), ("vilnius", "local-cache", True))

    def test_only_edge_connected_white_is_marked_missing(self):
        white = np.zeros((10, 10), dtype=bool)
        white[0:4, 2:5] = True
        white[6:8, 6:8] = True  # a bright roof inside the coverage
        missing = edge_connected_white(white)
        self.assertTrue(missing[2, 3])
        self.assertFalse(missing[6, 6])
        self.assertFalse(missing[5, 5])

    def test_transparent_nodata_preserves_separate_white_roof(self):
        class FakeContext:
            def fetch(self, key, url):
                from urllib.parse import parse_qs, urlsplit
                width, height = map(int, parse_qs(urlsplit(url).query)['size'][0].split(','))
                pixels = np.full((height, width, 3), 80, dtype=np.uint8)
                pixels[:height // 3, :width // 3] = 255
                pixels[height // 2:height * 3 // 4, width // 2:width * 3 // 4] = 255
                path = Path(cache) / key
                path.parent.mkdir(parents=True, exist_ok=True)
                Image.fromarray(pixels).save(path, 'JPEG', quality=100, subsampling=0)
                return path
        with tempfile.TemporaryDirectory() as cache, tempfile.TemporaryDirectory() as out:
            result = build_ground_imagery(FakeContext(), Path(out), [0, 0, 1000, 1000], Frame([25.255, 54.7]),
                                          {'tile_m': 1000, 'tile_pixels': 64, 'overview_pixels': 64,
                                           'source_url': 'https://example.test/MapServer'})
            with Image.open(Path(out) / result['tiles'][0]['file']) as image:
                alpha = np.asarray(image.convert('RGBA'))[:, :, 3]
                self.assertEqual(alpha[4, 4], 0)
                self.assertEqual(alpha[alpha.shape[0] * 5 // 8, alpha.shape[1] * 5 // 8], 255)
            with Image.open(Path(out) / result['overview']['file']) as image:
                self.assertEqual(image.convert('RGBA').getpixel((4, 4))[3], 0)

    def test_windows_cover_rect_and_reproject_pixel_centres(self):
        frame = Frame([25.255, 54.7])
        requests = list(plan([-1000, -900, 1100, 1300], frame, tile_m=1100, pixels=32, source_url="https://example.test/MapServer"))
        self.assertEqual(len(requests), 4)
        self.assertEqual(requests[0]['rect'][2], requests[1]['rect'][0])
        self.assertEqual(requests[0]['rect'][3], requests[2]['rect'][1])
        request = requests[0]
        height, width = request['height'], request['width']
        values = np.broadcast_to(np.arange(height, dtype=np.uint8)[:, None, None], (height, width, 3)).copy()
        image = reproject_rows(Image.fromarray(values), request)
        output = np.asarray(image)
        self.assertEqual(image.size, (width, height))
        self.assertTrue(np.all(np.diff(output[:, 0, 0].astype(int)) >= 0))
        self.assertLessEqual(abs(int(output[0, 0, 0])), 1)
        self.assertLessEqual(abs(int(output[-1, 0, 0]) - (height - 1)), 1)

    def test_cached_source_produces_deterministic_hashed_tiles_and_overview(self):
        class FakeContext:
            def fetch(self, key, url):
                from urllib.parse import parse_qs, urlsplit
                width, height = map(int, parse_qs(urlsplit(url).query)['size'][0].split(','))
                path = Path(cache) / key
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    Image.new('RGB', (width, height), '#88996a').save(path, 'JPEG')
                return path
        with tempfile.TemporaryDirectory() as cache, tempfile.TemporaryDirectory() as out:
            frame = Frame([25.255, 54.7])
            args = (FakeContext(), Path(out), [-1000, -1000, 1000, 1000], frame,
                    {'tile_m': 1000, 'tile_pixels': 32, 'overview_pixels': 64, 'source_url': 'https://example.test/MapServer'})
            first = build_ground_imagery(*args)
            self.assertEqual(first, build_ground_imagery(*args))
            self.assertEqual(len(first['tiles']), 4)
            for entry in [first['overview'], *first['tiles']]:
                self.assertEqual(hashlib.sha256((Path(out) / entry['file']).read_bytes()).hexdigest(), entry['sha256'])
                self.assertEqual(entry['file'], 'ground-' + entry['sha256'][:16] + '.webp')
